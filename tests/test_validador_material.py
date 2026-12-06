import json

import pytest

from tests.fabrica_materiais import (
    criar_dados_questoes,
    criar_pasta_material,
    criar_pdf_em_branco,
    escrever_verificacao,
)
from validador.cobertura import formatar_paginas
from validador.material import validar_material


def assert_erro_contem(resultado, *trechos):
    assert not resultado.valido, "era esperado um erro de validação"
    texto_erros = "\n".join(resultado.erros)
    for trecho in trechos:
        assert trecho in texto_erros, f"'{trecho}' não aparece nos erros:\n{texto_erros}"


@pytest.fixture
def pasta(tmp_path):
    return criar_pasta_material(tmp_path)


def substituir_no_arquivo(caminho, texto_antigo, texto_novo):
    conteudo = caminho.read_text(encoding="utf-8")
    assert texto_antigo in conteudo
    caminho.write_text(conteudo.replace(texto_antigo, texto_novo, 1), encoding="utf-8")


def reescrever_questoes_e_reverificar(pasta, alterar):
    caminho = pasta / "questoes.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    alterar(dados)
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    escrever_verificacao(pasta)


def test_material_completo_e_valido(pasta):
    arquivo, resultado = validar_material(pasta)
    assert resultado.erros == []
    assert arquivo is not None


def test_pasta_inexistente(tmp_path):
    _, resultado = validar_material(tmp_path / "nao-existe")
    assert_erro_contem(resultado, "não existe")


def test_material_invalido_nao_e_devolvido(pasta):
    (pasta / "cobertura.md").unlink()
    arquivo, resultado = validar_material(pasta)
    assert arquivo is None
    assert not resultado.valido


def test_arquivo_original_ausente(pasta):
    (pasta / "original.pdf").unlink()
    assert_erro_contem(validar_material(pasta)[1], "original.pdf", "não está na pasta")


def test_total_de_paginas_diferente_do_pdf(pasta):
    criar_pdf_em_branco(pasta / "original.pdf", 6)
    assert_erro_contem(validar_material(pasta)[1], "total_paginas é 4", "tem 6 páginas")


def test_arquivo_original_corrompido(pasta):
    (pasta / "original.pdf").write_bytes(b"isto nao e um pdf")
    assert_erro_contem(validar_material(pasta)[1], "Não foi possível ler")


def test_arquivo_original_com_caminho_de_pasta(pasta):
    reescrever_questoes_e_reverificar(pasta, lambda dados: dados["material"].update(arquivo_original="../original.pdf"))
    assert_erro_contem(validar_material(pasta)[1], "sem pastas")


def test_cobertura_ausente(pasta):
    (pasta / "cobertura.md").unlink()
    assert_erro_contem(validar_material(pasta)[1], "cobertura.md não encontrado")


def test_cobertura_sem_linha_de_uma_pagina(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| 3 | Tópico secundário | média |\n", "")
    assert_erro_contem(validar_material(pasta)[1], "faltam linhas para as páginas 3")


def test_cobertura_com_pagina_repetida(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| 3 | Tópico secundário | média |", "| 3 | Tópico secundário | média |\n| 3 | De novo | baixa |")
    assert_erro_contem(validar_material(pasta)[1], "páginas 3 aparecem mais de uma vez")


def test_cobertura_com_pagina_alem_do_documento(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| 4 | Detalhe menor | baixa |", "| 4 | Detalhe menor | baixa |\n| 5 | Extra | baixa |")
    assert_erro_contem(validar_material(pasta)[1], "páginas 5 não existem")


def test_cobertura_com_importancia_invalida(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| 3 | Tópico secundário | média |", "| 3 | Tópico secundário | urgente |")
    assert_erro_contem(validar_material(pasta)[1], "linha", "importância 'urgente' inválida")


def test_cobertura_com_numero_de_pagina_invalido(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| 3 | Tópico secundário |", "| três | Tópico secundário |")
    assert_erro_contem(validar_material(pasta)[1], "'três' não é um número de página")


def test_cobertura_sem_tabela_de_paginas(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| Página |", "| Folha |")
    assert_erro_contem(validar_material(pasta)[1], "tabela de páginas não encontrada")


def test_cobertura_sem_tabela_de_topicos(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| ID |", "| Código |")
    assert_erro_contem(validar_material(pasta)[1], "tabela de tópicos consolidados não encontrada")


def test_cobertura_sem_um_topico_do_questoes_json(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| t03 | Detalhe menor | 4 | baixa |\n", "")
    assert_erro_contem(validar_material(pasta)[1], "tópico t03", "não aparece nos tópicos consolidados")


def test_cobertura_com_topico_inexistente_no_questoes_json(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| t03 | Detalhe menor | 4 | baixa |", "| t03 | Detalhe menor | 4 | baixa |\n| t04 | Outro | 4 | baixa |")
    assert_erro_contem(validar_material(pasta)[1], "tópico t04 não existe no questoes.json")


def test_cobertura_com_importancia_de_topico_diferente(pasta):
    substituir_no_arquivo(pasta / "cobertura.md", "| t02 | Tópico secundário | 3 | média |", "| t02 | Tópico secundário | 3 | baixa |")
    assert_erro_contem(validar_material(pasta)[1], "tópico t02 tem importância 'baixa'")


def test_resumo_ausente(pasta):
    (pasta / "resumo.md").unlink()
    assert_erro_contem(validar_material(pasta)[1], "resumo.md não encontrado")


def test_resumo_vazio(pasta):
    (pasta / "resumo.md").write_text("  \n", encoding="utf-8")
    assert_erro_contem(validar_material(pasta)[1], "resumo.md está vazio")


@pytest.mark.parametrize("secao", ["Glossário", "Pontos-chave para revisar"])
def test_resumo_sem_secao_obrigatoria(pasta, secao):
    substituir_no_arquivo(pasta / "resumo.md", f"## {secao}", "## Outra seção")
    escrever_verificacao(pasta)
    assert_erro_contem(validar_material(pasta)[1], f"falta a seção '{secao}'")


def test_secao_obrigatoria_aceita_variacao_de_maiusculas_e_acento(pasta):
    substituir_no_arquivo(pasta / "resumo.md", "## Glossário", "### GLOSSARIO")
    escrever_verificacao(pasta)
    assert validar_material(pasta)[1].valido


def test_verificacao_ausente(pasta):
    (pasta / "verificacao.md").unlink()
    assert_erro_contem(validar_material(pasta)[1], "verificacao.md não encontrado")


def test_verificacao_reprovada(pasta):
    escrever_verificacao(pasta, status_geral="REPROVADO")
    assert_erro_contem(validar_material(pasta)[1], "última rodada (1) está REPROVADO")


def test_verificacao_sem_status_geral(pasta):
    substituir_no_arquivo(pasta / "verificacao.md", "### Status geral: APROVADO", "")
    assert_erro_contem(validar_material(pasta)[1], "não tem a linha 'Status geral")


def test_verificacao_sem_rodada(pasta):
    substituir_no_arquivo(pasta / "verificacao.md", "## Rodada 1", "## Conferência")
    assert_erro_contem(validar_material(pasta)[1], "nenhuma rodada encontrada")


def test_verificacao_sem_hash_registrado(pasta):
    substituir_no_arquivo(pasta / "verificacao.md", "- Hash SHA-256 do resumo.md:", "- Resumo conferido:")
    assert_erro_contem(validar_material(pasta)[1], "não registra o hash SHA-256 do resumo.md")


def test_questao_ausente_do_relatorio(pasta):
    substituir_no_arquivo(pasta / "verificacao.md", "| material-teste-q004 | a | a | sim | ok | |\n", "")
    assert_erro_contem(validar_material(pasta)[1], "não aparecem no relatório: material-teste-q004")


def test_questao_com_problema_no_relatorio(pasta):
    escrever_verificacao(pasta, status_por_questao={"material-teste-q005": "problema"})
    assert_erro_contem(validar_material(pasta)[1], "material-teste-q005", "status 'problema'")


def test_questoes_json_alterado_depois_da_verificacao(pasta):
    substituir_no_arquivo(pasta / "questoes.json", "Enunciado da questão 1?", "Enunciado alterado?")
    assert_erro_contem(
        validar_material(pasta)[1], "questoes.json foi alterado depois da verificação", "/revisar material-teste"
    )


def test_resumo_alterado_depois_da_verificacao(pasta):
    substituir_no_arquivo(pasta / "resumo.md", "Ponto principal.", "Ponto principal alterado.")
    resultado = validar_material(pasta)[1]
    assert_erro_contem(resultado, "resumo.md foi alterado depois da verificação", "/revisar material-teste")
    assert not any("questoes.json foi alterado" in erro for erro in resultado.erros)


def test_troca_de_quebra_de_linha_nao_invalida_a_verificacao(pasta):
    for nome_arquivo in ("resumo.md", "questoes.json"):
        caminho = pasta / nome_arquivo
        conteudo = caminho.read_bytes().replace(b"\r\n", b"\n")
        caminho.write_bytes(conteudo.replace(b"\n", b"\r\n"))
    assert validar_material(pasta)[1].valido


def test_vale_a_ultima_rodada_aprovada(pasta):
    conteudo_rodada_1 = (pasta / "verificacao.md").read_text(encoding="utf-8").split("\n", 2)[2]
    conteudo_rodada_1 = conteudo_rodada_1.replace("Status geral: APROVADO", "Status geral: REPROVADO")
    escrever_verificacao(pasta, rodadas_anteriores=conteudo_rodada_1 + "\n", numero_rodada=2)
    assert validar_material(pasta)[1].valido


def test_vale_a_ultima_rodada_reprovada(pasta):
    conteudo_rodada_1 = (pasta / "verificacao.md").read_text(encoding="utf-8").split("\n", 2)[2]
    escrever_verificacao(pasta, status_geral="REPROVADO", rodadas_anteriores=conteudo_rodada_1 + "\n", numero_rodada=2)
    assert_erro_contem(validar_material(pasta)[1], "última rodada (2) está REPROVADO")


def test_erros_das_questoes_aparecem_na_validacao_completa(tmp_path):
    dados = criar_dados_questoes()
    dados["questoes"][0]["alternativas"].pop()
    pasta = criar_pasta_material(tmp_path, dados)
    assert_erro_contem(validar_material(pasta)[1], "tem 3 alternativas")


def test_formatar_paginas_agrupa_intervalos():
    assert formatar_paginas([5, 1, 2, 3, 8, 9]) == "1–3, 5, 8–9"
