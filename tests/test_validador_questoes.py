import json

import pytest

from tests.fabrica_materiais import SLUG_PADRAO, criar_dados_questoes, criar_questao_verdadeiro_falso
from validador.questoes import validar_arquivo_questoes, validar_dados_questoes


def validar(dados, slug=SLUG_PADRAO):
    _, resultado = validar_dados_questoes(dados, slug)
    return resultado


def assert_erro_contem(resultado, *trechos):
    assert not resultado.valido, "era esperado um erro de validação"
    texto_erros = "\n".join(resultado.erros)
    for trecho in trechos:
        assert trecho in texto_erros, f"'{trecho}' não aparece nos erros:\n{texto_erros}"


@pytest.fixture
def dados():
    return criar_dados_questoes()


def questao(dados, numero):
    return dados["questoes"][numero - 1]


def test_material_valido_passa_sem_erros_nem_avisos(dados):
    arquivo, resultado = validar_dados_questoes(dados, SLUG_PADRAO)
    assert resultado.erros == []
    assert resultado.avisos == []
    assert arquivo is not None and len(arquivo.questoes) == 10


def test_arquivo_inexistente(tmp_path):
    _, resultado = validar_arquivo_questoes(tmp_path / "questoes.json", SLUG_PADRAO)
    assert_erro_contem(resultado, "não encontrado")


def test_json_invalido_informa_linha(tmp_path):
    caminho = tmp_path / "questoes.json"
    caminho.write_text('{\n  "versao_schema": 1,\n  "material": \n}', encoding="utf-8")
    _, resultado = validar_arquivo_questoes(caminho, SLUG_PADRAO)
    assert_erro_contem(resultado, "não é um JSON válido", "linha 4")


def test_arquivo_valido_em_disco(tmp_path, dados):
    caminho = tmp_path / "questoes.json"
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    _, resultado = validar_arquivo_questoes(caminho, SLUG_PADRAO)
    assert resultado.valido


def test_campo_obrigatorio_ausente_indica_a_questao(dados):
    del questao(dados, 2)["enunciado"]
    assert_erro_contem(validar(dados), "questão material-teste-q002", "campo 'enunciado'", "campo obrigatório ausente")


def test_campo_desconhecido(dados):
    questao(dados, 1)["dica"] = "não existe no schema"
    assert_erro_contem(validar(dados), "questão material-teste-q001", "campo 'dica'", "não reconhecido")


def test_tipo_de_questao_invalido(dados):
    questao(dados, 1)["tipo"] = "dissertativa"
    assert_erro_contem(validar(dados), "tipo de questão inválido")


def test_explicacao_de_alternativa_vazia(dados):
    questao(dados, 3)["alternativas"][1]["explicacao"] = "   "
    assert_erro_contem(
        validar(dados), "questão material-teste-q003", "alternativa b", "campo 'explicacao'", "não pode ser vazio"
    )


def test_material_id_diferente_da_pasta(dados):
    assert_erro_contem(validar(dados, slug="outra-pasta"), "material.id", "outra-pasta")


def test_slug_invalido(dados):
    dados["material"]["id"] = "Material_Teste"
    assert_erro_contem(validar(dados, slug="Material_Teste"), "não é um slug válido")


def test_ids_de_questao_repetidos(dados):
    questao(dados, 2)["id"] = questao(dados, 1)["id"]
    assert_erro_contem(validar(dados), "material-teste-q001", "mais de uma vez")


def test_id_de_questao_fora_do_formato(dados):
    questao(dados, 1)["id"] = "q1"
    assert_erro_contem(validar(dados), "questão q1", "fora do formato")


def test_id_de_questao_com_slug_de_outro_material(dados):
    questao(dados, 1)["id"] = "outro-material-q001"
    assert_erro_contem(validar(dados), "fora do formato")


def test_multipla_escolha_com_tres_alternativas(dados):
    questao(dados, 1)["alternativas"].pop()
    assert_erro_contem(validar(dados), "material-teste-q001", "tem 3 alternativas")


def test_multipla_escolha_sem_alternativa_correta(dados):
    questao(dados, 1)["alternativas"][0]["correta"] = False
    assert_erro_contem(validar(dados), "material-teste-q001", "tem 0 alternativas corretas")


def test_multipla_escolha_com_duas_corretas(dados):
    questao(dados, 1)["alternativas"][1]["correta"] = True
    assert_erro_contem(validar(dados), "material-teste-q001", "tem 2 alternativas corretas")


def test_ids_de_alternativa_repetidos(dados):
    questao(dados, 1)["alternativas"][1]["id"] = "a"
    assert_erro_contem(validar(dados), "material-teste-q001", "ID de alternativa 'a'")


def test_textos_de_alternativa_repetidos_ignorando_maiusculas_e_espacos(dados):
    alternativas = questao(dados, 1)["alternativas"]
    alternativas[0]["texto"] = "Camada de rede"
    alternativas[2]["texto"] = "  camada   DE rede "
    assert_erro_contem(validar(dados), "material-teste-q001", "mesmo texto")


@pytest.mark.parametrize(
    "texto_proibido",
    [
        "Todas as anteriores",
        "Nenhuma das anteriores.",
        "Todas as alternativas estão corretas",
        "Nenhuma das alternativas",
        "A e B estão corretas",
        "Apenas as alternativas A e C",
        "Igual à letra B",
        "A opção (c), mas com outra unidade",
    ],
)
def test_alternativa_que_depende_das_outras(dados, texto_proibido):
    questao(dados, 1)["alternativas"][3]["texto"] = texto_proibido
    assert_erro_contem(validar(dados), "material-teste-q001", "alternativa d", "embaralha")


@pytest.mark.parametrize(
    "texto_permitido",
    [
        "Todas as demais camadas dependem dela",
        "As vitaminas A e D",
        "A alternativa a ser escolhida pelo protocolo",
        "Todas as opções de cache ficam desativadas por padrão",
    ],
)
def test_textos_parecidos_mas_legitimos_sao_aceitos(dados, texto_permitido):
    questao(dados, 1)["alternativas"][3]["texto"] = texto_permitido
    assert validar(dados).valido


def test_verdadeiro_falso_falso_sem_versao_corrigida(dados):
    del questao(dados, 8)["versao_corrigida"]
    assert_erro_contem(validar(dados), "material-teste-q008", "versao_corrigida")


def test_verdadeiro_falso_verdadeiro_dispensa_versao_corrigida(dados):
    assert "versao_corrigida" not in questao(dados, 9)
    assert validar(dados).valido


def test_verdadeiro_falso_sem_explicacao(dados):
    questao(dados, 9)["explicacao"] = ""
    assert_erro_contem(validar(dados), "material-teste-q009", "campo 'explicacao'", "não pode ser vazio")


def test_resposta_correta_precisa_ser_booleano(dados):
    questao(dados, 9)["resposta_correta"] = "sim"
    assert_erro_contem(validar(dados), "material-teste-q009", "true ou false")


def test_topico_id_inexistente(dados):
    questao(dados, 1)["topico_id"] = "t99"
    assert_erro_contem(validar(dados), "material-teste-q001", "t99", "não existe")


def test_id_de_topico_fora_do_formato(dados):
    dados["topicos"][2]["id"] = "topico3"
    assert_erro_contem(validar(dados), "tópico topico3", "t01, t02")


def test_ids_de_topico_repetidos(dados):
    dados["topicos"][2]["id"] = "t02"
    assert_erro_contem(validar(dados), "tópico 't02'", "mais de uma vez")


def test_pagina_de_referencia_alem_do_documento(dados):
    questao(dados, 1)["paginas_referencia"] = [9]
    assert_erro_contem(validar(dados), "material-teste-q001", "página de referência 9")


def test_pagina_de_topico_alem_do_documento(dados):
    dados["topicos"][0]["paginas"] = [2, 7]
    assert_erro_contem(validar(dados), "tópico t01", "página 7")


def test_pagina_zero_e_invalida(dados):
    questao(dados, 1)["paginas_referencia"] = [0]
    assert_erro_contem(validar(dados), "material-teste-q001", "maior ou igual a 1")


def test_topico_alta_sem_questao_e_erro(dados):
    dados["questoes"] = [item for item in dados["questoes"] if item["topico_id"] != "t01"]
    assert_erro_contem(validar(dados), "tópico t01", "importância alta e nenhuma questão")


def test_topico_media_sem_questao_e_erro(dados):
    dados["questoes"] = [item for item in dados["questoes"] if item["topico_id"] != "t02"]
    assert_erro_contem(validar(dados), "tópico t02", "importância média e nenhuma questão")


def test_topico_sem_questao_com_motivo_passa_com_aviso(dados):
    dados["questoes"] = [item for item in dados["questoes"] if item["topico_id"] != "t02"]
    motivo = "O documento define o termo de formas diferentes nas pp. 2 e 3."
    dados["topicos"][1]["motivo_sem_questao"] = motivo
    resultado = validar(dados)
    assert resultado.valido
    assert any("t02" in aviso and motivo in aviso for aviso in resultado.avisos)


def test_motivo_sem_questao_vazio_nao_conta(dados):
    dados["questoes"] = [item for item in dados["questoes"] if item["topico_id"] != "t02"]
    dados["topicos"][1]["motivo_sem_questao"] = "  "
    assert_erro_contem(validar(dados), "campo 'motivo_sem_questao'", "não pode ser vazio")


def test_topico_com_questoes_nao_pode_ter_motivo(dados):
    dados["topicos"][0]["motivo_sem_questao"] = "Texto ambíguo."
    assert_erro_contem(validar(dados), "tópico t01", "não pode ter 'motivo_sem_questao'")


def test_topico_baixa_pode_ficar_sem_questao(dados):
    assert not any(item["topico_id"] == "t03" for item in dados["questoes"])
    assert validar(dados).valido


def test_proporcao_de_tipos_desbalanceada_gera_so_aviso(dados):
    dados["questoes"] += [criar_questao_verdadeiro_falso(SLUG_PADRAO, numero) for numero in range(11, 19)]
    resultado = validar(dados)
    assert resultado.valido
    assert any("proporção" in aviso for aviso in resultado.avisos)
