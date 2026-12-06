from datetime import date, datetime

import pytest
from sqlmodel import Session, select

from app.banco import EstadoLeitner, Resposta, Sessao
from tests.conftest import SLUG_EXEMPLO, SLUG_OUTRO_MATERIAL
from tests.fabrica_materiais import SLUG_PADRAO


def inserir_resposta(ambiente, questao_id, acertou, quando=datetime(2026, 3, 10, 9, 0)):
    # topico_id fixo de propósito: as estatísticas devem usar o tópico atual da questão, não o gravado.
    material_id = questao_id.rsplit("-q", 1)[0]
    with Session(ambiente.motor) as sessao_banco:
        sessao_banco.add(
            Resposta(
                questao_id=questao_id, material_id=material_id, topico_id="t01", tipo="multipla_escolha",
                resposta_dada="a", acertou=acertou, modo="aleatorio", respondida_em=quando,
            )
        )
        sessao_banco.merge(EstadoLeitner(questao_id=questao_id, material_id=material_id, caixa=1, proxima_revisao=date(2026, 3, 11)))
        sessao_banco.commit()


@pytest.fixture
def ambiente_com_respostas(ambiente):
    """material-teste: q001 (t01) 2 acertos; q006 (t02) 1 erro e 1 acerto; q007 (t02) 2 erros.
    outro-material: q001 (t01) 1 erro. Exemplo sem respostas."""
    dia_1, dia_2 = datetime(2026, 3, 9, 20, 0), datetime(2026, 3, 10, 8, 30)
    for questao_id, acertou, quando in [
        (f"{SLUG_PADRAO}-q001", True, dia_1),
        (f"{SLUG_PADRAO}-q001", True, dia_2),
        (f"{SLUG_PADRAO}-q006", False, dia_1),
        (f"{SLUG_PADRAO}-q006", True, dia_2),
        (f"{SLUG_PADRAO}-q007", False, dia_1),
        (f"{SLUG_PADRAO}-q007", False, dia_2),
        (f"{SLUG_OUTRO_MATERIAL}-q001", False, dia_1),
    ]:
        inserir_resposta(ambiente, questao_id, acertou, quando)
    return ambiente


def estatisticas(ambiente):
    return ambiente.cliente.get("/api/estatisticas").json()


def test_percentual_geral_e_por_material(ambiente_com_respostas):
    dados = estatisticas(ambiente_com_respostas)
    assert dados["geral"] == {"total_respostas": 7, "acertos": 3, "erros": 4, "percentual_acerto": 42.9}
    por_material = {item["material_id"]: item for item in dados["por_material"]}
    assert por_material[SLUG_PADRAO]["total_respostas"] == 6
    assert por_material[SLUG_PADRAO]["percentual_acerto"] == 50.0
    assert por_material[SLUG_PADRAO]["ultima_vez"] == "2026-03-10"
    assert por_material[SLUG_OUTRO_MATERIAL]["percentual_acerto"] == 0.0
    assert por_material[SLUG_EXEMPLO]["total_respostas"] == 0
    assert por_material[SLUG_EXEMPLO]["percentual_acerto"] is None
    assert por_material[SLUG_EXEMPLO]["ultima_vez"] is None


def test_percentual_por_topico_ordenado_do_pior_para_o_melhor(ambiente_com_respostas):
    topicos = estatisticas(ambiente_com_respostas)["por_topico"]
    resumo = [(item["material_id"], item["topico_id"], item["percentual_acerto"]) for item in topicos]
    assert resumo == [
        (SLUG_OUTRO_MATERIAL, "t01", 0.0),
        (SLUG_PADRAO, "t02", 25.0),
        (SLUG_PADRAO, "t01", 100.0),
    ]
    assert topicos[1]["topico_nome"] == "Tópico secundário"
    assert topicos[1]["material_titulo"] == "Material de Teste"
    assert topicos[1]["erros"] == 3


def test_topico_vem_da_questao_atual_e_nao_do_registro_antigo(ambiente_com_respostas):
    topicos = {(item["material_id"], item["topico_id"]) for item in estatisticas(ambiente_com_respostas)["por_topico"]}
    assert (SLUG_PADRAO, "t02") in topicos


def test_questoes_que_mais_errei(ambiente_com_respostas):
    questoes = estatisticas(ambiente_com_respostas)["questoes_mais_erradas"]
    assert [item["questao_id"] for item in questoes] == [
        f"{SLUG_PADRAO}-q007",
        f"{SLUG_OUTRO_MATERIAL}-q001",
        f"{SLUG_PADRAO}-q006",
    ]
    assert questoes[0]["erros"] == 2 and questoes[0]["texto"] == "Enunciado da questão 7?"


def test_evolucao_por_dia(ambiente_com_respostas):
    por_dia = estatisticas(ambiente_com_respostas)["por_dia"]
    assert por_dia == [
        {"dia": "2026-03-09", "total_respostas": 4, "acertos": 1, "erros": 3, "percentual_acerto": 25.0},
        {"dia": "2026-03-10", "total_respostas": 3, "acertos": 2, "erros": 1, "percentual_acerto": 66.7},
    ]


def test_respostas_de_questoes_removidas_nao_contam(ambiente_com_respostas):
    inserir_resposta(ambiente_com_respostas, f"{SLUG_PADRAO}-q999", False)
    inserir_resposta(ambiente_com_respostas, "material-apagado-q001", False)
    assert estatisticas(ambiente_com_respostas)["geral"]["total_respostas"] == 7


def test_estatisticas_sem_respostas(ambiente):
    dados = estatisticas(ambiente)
    assert dados["geral"]["percentual_acerto"] is None
    assert dados["por_topico"] == [] and dados["questoes_mais_erradas"] == [] and dados["por_dia"] == []


def test_lista_de_materiais_mostra_acerto_e_ultima_vez(ambiente_com_respostas):
    materiais = {item["id"]: item for item in ambiente_com_respostas.cliente.get("/api/materiais").json()["materiais"]}
    assert materiais[SLUG_PADRAO]["percentual_acerto"] == 50.0
    assert materiais[SLUG_PADRAO]["ultima_vez"] == "2026-03-10"
    assert materiais[SLUG_EXEMPLO]["percentual_acerto"] is None


def test_zerar_historico_de_um_material(ambiente_com_respostas):
    retorno = ambiente_com_respostas.cliente.post("/api/historico/zerar", json={"confirmar": True, "material_id": SLUG_PADRAO})
    assert retorno.json() == {"respostas_apagadas": 6}
    with Session(ambiente_com_respostas.motor) as sessao_banco:
        assert {resposta.material_id for resposta in sessao_banco.exec(select(Resposta))} == {SLUG_OUTRO_MATERIAL}
        assert {estado.material_id for estado in sessao_banco.exec(select(EstadoLeitner))} == {SLUG_OUTRO_MATERIAL}


def test_zerar_historico_geral(ambiente_com_respostas):
    ambiente_com_respostas.cliente.post("/api/sessoes", json={"materiais": [SLUG_PADRAO]})
    retorno = ambiente_com_respostas.cliente.post("/api/historico/zerar", json={"confirmar": True})
    assert retorno.json() == {"respostas_apagadas": 7}
    with Session(ambiente_com_respostas.motor) as sessao_banco:
        assert sessao_banco.exec(select(Resposta)).all() == []
        assert sessao_banco.exec(select(EstadoLeitner)).all() == []
        assert sessao_banco.exec(select(Sessao)).all() == []
    assert estatisticas(ambiente_com_respostas)["geral"]["total_respostas"] == 0


def test_zerar_historico_exige_confirmacao(ambiente_com_respostas):
    retorno = ambiente_com_respostas.cliente.post("/api/historico/zerar", json={"confirmar": False})
    assert retorno.status_code == 422
    assert estatisticas(ambiente_com_respostas)["geral"]["total_respostas"] == 7
