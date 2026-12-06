from datetime import date

import pytest
from sqlalchemy import inspect
from sqlmodel import Session, select

from app.banco import MODO_ALEATORIO, EstadoLeitner, Reporte, Resposta, Sessao, criar_motor
from app.materiais import ORIGEM_EXEMPLOS, ORIGEM_MATERIAIS, CatalogoMateriais
from tests.fabrica_materiais import criar_dados_questoes, criar_pasta_material


def test_banco_e_pasta_sao_criados_automaticamente(tmp_path):
    caminho_banco = tmp_path / "dados" / "progresso.db"
    motor = criar_motor(caminho_banco)
    assert caminho_banco.is_file()
    assert {"sessao", "resposta", "estadoleitner", "reporte"} <= set(inspect(motor).get_table_names())


def test_criar_motor_de_novo_preserva_os_dados(tmp_path):
    caminho_banco = tmp_path / "progresso.db"
    with Session(criar_motor(caminho_banco)) as sessao_banco:
        sessao_banco.add(EstadoLeitner(questao_id="m-q001", material_id="m", caixa=3, proxima_revisao=date(2026, 1, 5)))
        sessao_banco.commit()
    with Session(criar_motor(caminho_banco)) as sessao_banco:
        estado = sessao_banco.get(EstadoLeitner, "m-q001")
        assert estado.caixa == 3 and estado.proxima_revisao == date(2026, 1, 5)


def test_sessao_guarda_itens_em_json_e_respostas_ficam_ligadas(tmp_path):
    motor = criar_motor(tmp_path / "progresso.db")
    itens = [{"questao_id": "m-q001", "material_id": "m", "ordem_alternativas": ["c", "a", "d", "b"]}]
    with Session(motor) as sessao_banco:
        sessao = Sessao(modo=MODO_ALEATORIO, materiais_ids=["m"], itens=itens)
        sessao_banco.add(sessao)
        sessao_banco.commit()
        sessao_banco.add(
            Resposta(
                questao_id="m-q001", material_id="m", topico_id="t01", tipo="multipla_escolha",
                resposta_dada="a", acertou=True, modo=MODO_ALEATORIO, sessao_id=sessao.id,
            )
        )
        sessao_banco.add(Reporte(questao_id="m-q001", material_id="m", comentario="Gabarito parece errado"))
        sessao_banco.commit()
        sessao_id = sessao.id

    with Session(motor) as sessao_banco:
        assert sessao_banco.get(Sessao, sessao_id).itens == itens
        resposta = sessao_banco.exec(select(Resposta)).one()
        assert resposta.sessao_id == sessao_id and resposta.respondida_em is not None
        reporte = sessao_banco.exec(select(Reporte)).one()
        assert reporte.resolvido is False and reporte.comentario == "Gabarito parece errado"


@pytest.fixture
def pastas(tmp_path):
    pastas_por_origem = {ORIGEM_MATERIAIS: tmp_path / "materiais", ORIGEM_EXEMPLOS: tmp_path / "exemplos"}
    for pasta in pastas_por_origem.values():
        pasta.mkdir()
    return pastas_por_origem


def test_catalogo_carrega_materiais_e_exemplos(pastas):
    criar_pasta_material(pastas[ORIGEM_MATERIAIS])
    criar_pasta_material(pastas[ORIGEM_EXEMPLOS], criar_dados_questoes(slug="exemplo-teste"))
    catalogo = CatalogoMateriais(pastas)
    assert set(catalogo.validos) == {"material-teste", "exemplo-teste"}
    assert not catalogo.obter("material-teste").eh_exemplo
    assert catalogo.obter("exemplo-teste").eh_exemplo
    assert catalogo.invalidos == []


def test_catalogo_separa_materiais_invalidos_com_motivo(pastas):
    pasta = criar_pasta_material(pastas[ORIGEM_MATERIAIS])
    (pasta / "resumo.md").unlink()
    catalogo = CatalogoMateriais(pastas)
    assert catalogo.validos == {}
    assert len(catalogo.invalidos) == 1
    invalido = catalogo.invalidos[0]
    assert invalido.slug == "material-teste"
    assert any("resumo.md não encontrado" in erro for erro in invalido.erros)


def test_catalogo_rejeita_slug_repetido_em_exemplos(pastas):
    criar_pasta_material(pastas[ORIGEM_MATERIAIS])
    criar_pasta_material(pastas[ORIGEM_EXEMPLOS])
    catalogo = CatalogoMateriais(pastas)
    assert catalogo.obter("material-teste").origem == ORIGEM_MATERIAIS
    assert catalogo.invalidos[0].origem == ORIGEM_EXEMPLOS
    assert "Já existe outro material" in catalogo.invalidos[0].erros[0]


def test_catalogo_guarda_avisos_do_validador(pastas):
    dados = criar_dados_questoes()
    dados["questoes"] = [questao for questao in dados["questoes"] if questao["topico_id"] != "t02"]
    dados["topicos"][1]["motivo_sem_questao"] = "As pp. 2 e 3 se contradizem."
    criar_pasta_material(pastas[ORIGEM_MATERIAIS], dados)
    material = CatalogoMateriais(pastas).obter("material-teste")
    assert any("As pp. 2 e 3 se contradizem." in aviso for aviso in material.avisos)


def test_recarregar_encontra_material_novo_e_some_com_o_removido(pastas):
    catalogo = CatalogoMateriais(pastas)
    assert catalogo.validos == {}
    pasta = criar_pasta_material(pastas[ORIGEM_MATERIAIS])
    catalogo.recarregar()
    assert "material-teste" in catalogo.validos
    (pasta / "questoes.json").unlink()
    catalogo.recarregar()
    assert "material-teste" not in catalogo.validos


def test_pastas_inexistentes_nao_quebram_o_catalogo(tmp_path):
    catalogo = CatalogoMateriais({ORIGEM_MATERIAIS: tmp_path / "nao-existe"})
    assert catalogo.validos == {} and catalogo.invalidos == []


def test_localizar_questao_e_indices(pastas):
    criar_pasta_material(pastas[ORIGEM_MATERIAIS])
    catalogo = CatalogoMateriais(pastas)
    material, questao = catalogo.localizar_questao("material-teste-q003")
    assert material.slug == "material-teste" and questao.id == "material-teste-q003"
    assert material.topicos_por_id["t01"].nome == "Tópico principal"
    assert catalogo.localizar_questao("material-teste-q999") is None
