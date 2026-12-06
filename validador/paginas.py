from pathlib import Path

EXTENSOES_COM_PAGINAS = {".pdf", ".pptx"}
EXTENSOES_DE_TEXTO_CORRIDO = {".txt", ".md", ".docx"}
EXTENSOES_SUPORTADAS = EXTENSOES_COM_PAGINAS | EXTENSOES_DE_TEXTO_CORRIDO

# TXT, MD e DOCX não têm páginas fixas: a "página" é um bloco de até este número de caracteres,
# cortado em quebra de linha, para que a contagem seja sempre a mesma em qualquer sistema.
TAMANHO_BLOCO_CARACTERES = 3000


class FormatoNaoSuportado(ValueError):
    pass


def contar_paginas(caminho_arquivo: Path) -> int:
    extensao = caminho_arquivo.suffix.lower()
    if extensao == ".pdf":
        from pypdf import PdfReader

        return len(PdfReader(caminho_arquivo).pages)
    if extensao == ".pptx":
        from pptx import Presentation

        return len(Presentation(str(caminho_arquivo)).slides)
    if extensao in EXTENSOES_DE_TEXTO_CORRIDO:
        return len(dividir_em_paginas(extrair_texto_corrido(caminho_arquivo)))
    raise FormatoNaoSuportado(f"formato '{extensao}' não suportado")


def extrair_texto_corrido(caminho_arquivo: Path) -> str:
    extensao = caminho_arquivo.suffix.lower()
    if extensao in (".txt", ".md"):
        return caminho_arquivo.read_text(encoding="utf-8-sig")
    if extensao == ".docx":
        return _extrair_texto_docx(caminho_arquivo)
    raise FormatoNaoSuportado(f"formato '{extensao}' não tem texto corrido para dividir em páginas")


def dividir_em_paginas(texto: str) -> list[str]:
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").rstrip()
    paginas = []
    linhas_da_pagina: list[str] = []
    tamanho_da_pagina = 0
    for linha in texto.split("\n"):
        for trecho in _quebrar_linha_longa(linha):
            tamanho_com_trecho = tamanho_da_pagina + len(trecho) + (1 if linhas_da_pagina else 0)
            if linhas_da_pagina and tamanho_com_trecho > TAMANHO_BLOCO_CARACTERES:
                paginas.append("\n".join(linhas_da_pagina))
                linhas_da_pagina = [trecho]
                tamanho_da_pagina = len(trecho)
            else:
                linhas_da_pagina.append(trecho)
                tamanho_da_pagina = tamanho_com_trecho
    paginas.append("\n".join(linhas_da_pagina))
    return paginas


def _quebrar_linha_longa(linha: str) -> list[str]:
    trechos = []
    while len(linha) > TAMANHO_BLOCO_CARACTERES:
        posicao_corte = linha.rfind(" ", 0, TAMANHO_BLOCO_CARACTERES)
        if posicao_corte <= 0:
            posicao_corte = TAMANHO_BLOCO_CARACTERES
        trechos.append(linha[:posicao_corte])
        linha = linha[posicao_corte:]
    trechos.append(linha)
    return trechos


def _extrair_texto_docx(caminho_arquivo: Path) -> str:
    from docx import Document
    from docx.table import Table

    documento = Document(str(caminho_arquivo))
    linhas = []
    for bloco in documento.iter_inner_content():
        if isinstance(bloco, Table):
            for linha_tabela in bloco.rows:
                linhas.append(" | ".join(celula.text.strip() for celula in linha_tabela.cells))
        else:
            linhas.append(bloco.text)
    return "\n".join(linhas)
