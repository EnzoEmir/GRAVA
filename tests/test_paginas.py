import pytest
from docx import Document
from pptx import Presentation

from tests.fabrica_materiais import criar_pdf_em_branco
from validador.paginas import (
    TAMANHO_BLOCO_CARACTERES,
    FormatoNaoSuportado,
    contar_paginas,
    dividir_em_paginas,
    extrair_texto_corrido,
)


def criar_texto_com_linhas(total_linhas: int, tamanho_linha: int = 99) -> str:
    return "\n".join(f"{numero:04d} " + "x" * (tamanho_linha - 5) for numero in range(total_linhas))


def test_conta_paginas_de_pdf(tmp_path):
    caminho = tmp_path / "documento.pdf"
    criar_pdf_em_branco(caminho, 7)
    assert contar_paginas(caminho) == 7


def test_conta_slides_de_pptx(tmp_path):
    apresentacao = Presentation()
    for _ in range(5):
        apresentacao.slides.add_slide(apresentacao.slide_layouts[6])
    caminho = tmp_path / "slides.pptx"
    apresentacao.save(str(caminho))
    assert contar_paginas(caminho) == 5


def test_texto_curto_tem_uma_pagina():
    assert dividir_em_paginas("Uma linha só.") == ["Uma linha só."]


def test_texto_vazio_tem_uma_pagina():
    assert len(dividir_em_paginas("")) == 1


def test_texto_longo_e_dividido_em_blocos_sem_perder_conteudo():
    texto = criar_texto_com_linhas(70)
    paginas = dividir_em_paginas(texto)
    assert len(paginas) == 3
    assert all(len(pagina) <= TAMANHO_BLOCO_CARACTERES for pagina in paginas)
    assert "\n".join(paginas) == texto


def test_blocos_sao_cortados_em_quebra_de_linha():
    paginas = dividir_em_paginas(criar_texto_com_linhas(70))
    for pagina in paginas:
        assert all(len(linha) == 99 for linha in pagina.split("\n"))


def test_quebra_de_linha_do_windows_nao_muda_a_contagem():
    texto = criar_texto_com_linhas(70)
    assert len(dividir_em_paginas(texto.replace("\n", "\r\n"))) == len(dividir_em_paginas(texto))


def test_linha_maior_que_o_bloco_e_quebrada():
    palavras = " ".join(["palavra"] * 1000)
    paginas = dividir_em_paginas(palavras)
    assert len(paginas) == 3
    assert all(len(pagina) <= TAMANHO_BLOCO_CARACTERES for pagina in paginas)
    assert "".join(paginas) == palavras


@pytest.mark.parametrize("extensao", [".txt", ".md"])
def test_conta_paginas_de_texto_simples(tmp_path, extensao):
    caminho = tmp_path / f"texto{extensao}"
    caminho.write_text(criar_texto_com_linhas(70), encoding="utf-8")
    assert contar_paginas(caminho) == 3


def test_texto_com_bom_utf8_e_lido_sem_o_marcador(tmp_path):
    caminho = tmp_path / "texto.txt"
    caminho.write_bytes("﻿Conteúdo".encode("utf-8"))
    assert extrair_texto_corrido(caminho) == "Conteúdo"


def test_conta_paginas_de_docx_incluindo_tabelas(tmp_path):
    documento = Document()
    for numero in range(40):
        documento.add_paragraph(f"Parágrafo {numero} " + "y" * 90)
    tabela = documento.add_table(rows=1, cols=2)
    tabela.cell(0, 0).text = "Célula A"
    tabela.cell(0, 1).text = "Célula B"
    caminho = tmp_path / "documento.docx"
    documento.save(str(caminho))

    texto = extrair_texto_corrido(caminho)
    assert "Célula A | Célula B" in texto
    assert contar_paginas(caminho) == len(dividir_em_paginas(texto)) == 2


def test_formato_nao_suportado(tmp_path):
    caminho = tmp_path / "imagem.png"
    caminho.write_bytes(b"")
    with pytest.raises(FormatoNaoSuportado):
        contar_paginas(caminho)
