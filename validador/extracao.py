from dataclasses import dataclass, field
from pathlib import Path

from validador.cobertura import formatar_paginas
from validador.paginas import FormatoNaoSuportado, dividir_em_paginas, extrair_texto_corrido

# Abaixo disso, a página provavelmente é imagem (escaneada, slide só com figura) e precisa ser lida visualmente.
MINIMO_CARACTERES_TEXTO_EXTRAIVEL = 20


@dataclass
class PaginaExtraida:
    numero: int
    texto: str
    elementos_visuais: int = 0


@dataclass
class ResultadoExtracao:
    paginas: list[PaginaExtraida]
    avisos: list[str] = field(default_factory=list)


def extrair_paginas(caminho_arquivo: Path) -> ResultadoExtracao:
    extensao = caminho_arquivo.suffix.lower()
    if extensao == ".pdf":
        resultado = _extrair_pdf(caminho_arquivo)
    elif extensao == ".pptx":
        resultado = _extrair_pptx(caminho_arquivo)
    elif extensao in (".txt", ".md", ".docx"):
        textos = dividir_em_paginas(extrair_texto_corrido(caminho_arquivo))
        resultado = ResultadoExtracao([PaginaExtraida(numero, texto) for numero, texto in enumerate(textos, start=1)])
        if extensao == ".docx":
            resultado.avisos.extend(_avisos_de_imagens_docx(caminho_arquivo))
    else:
        raise FormatoNaoSuportado(f"formato '{extensao}' não suportado")

    paginas_com_pouco_texto = [
        pagina.numero
        for pagina in resultado.paginas
        if len("".join(pagina.texto.split())) < MINIMO_CARACTERES_TEXTO_EXTRAIVEL
    ]
    if paginas_com_pouco_texto:
        resultado.avisos.append(
            f"Páginas com pouco ou nenhum texto extraível: {formatar_paginas(paginas_com_pouco_texto)}. "
            "Leia essas páginas como imagem (podem ser escaneadas, só com figuras ou realmente vazias)."
        )
    paginas_com_visuais = [pagina.numero for pagina in resultado.paginas if pagina.elementos_visuais]
    if paginas_com_visuais:
        resultado.avisos.append(
            f"Páginas com imagens, gráficos ou diagramas que a extração de texto não captura: "
            f"{formatar_paginas(paginas_com_visuais)}. Se forem importantes, exporte o arquivo para PDF e processe o PDF."
        )
    return resultado


def _extrair_pdf(caminho_arquivo: Path) -> ResultadoExtracao:
    from pypdf import PdfReader

    leitor = PdfReader(caminho_arquivo)
    return ResultadoExtracao(
        [
            PaginaExtraida(numero, pagina.extract_text() or "")
            for numero, pagina in enumerate(leitor.pages, start=1)
        ]
    )


def _extrair_pptx(caminho_arquivo: Path) -> ResultadoExtracao:
    from pptx import Presentation

    apresentacao = Presentation(str(caminho_arquivo))
    paginas = []
    for numero, slide in enumerate(apresentacao.slides, start=1):
        linhas: list[str] = []
        elementos_visuais = _coletar_formas(slide.shapes, linhas)
        if slide.has_notes_slide:
            notas = slide.notes_slide.notes_text_frame.text.strip()
            if notas:
                linhas.append(f"[Notas do apresentador] {notas}")
        paginas.append(PaginaExtraida(numero, "\n".join(linhas), elementos_visuais))
    return ResultadoExtracao(paginas)


def _coletar_formas(formas, linhas: list[str]) -> int:
    """Acumula o texto das formas em `linhas` e devolve quantos elementos visuais foram encontrados."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    tipos_de_forma_visual = (MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.LINKED_PICTURE, MSO_SHAPE_TYPE.CHART)
    elementos_visuais = 0
    for forma in formas:
        if forma.shape_type == MSO_SHAPE_TYPE.GROUP:
            elementos_visuais += _coletar_formas(forma.shapes, linhas)
        elif forma.has_text_frame:
            texto = forma.text_frame.text.strip()
            if texto:
                linhas.append(texto)
        elif getattr(forma, "has_table", False) and forma.has_table:
            for linha_tabela in forma.table.rows:
                linhas.append(" | ".join(celula.text.strip() for celula in linha_tabela.cells))
        # Quadros gráficos que não são tabela (SmartArt, gráficos, objetos) não têm texto acessível pela biblioteca.
        elif forma.shape_type in tipos_de_forma_visual or type(forma).__name__ == "GraphicFrame":
            elementos_visuais += 1
    return elementos_visuais


def _avisos_de_imagens_docx(caminho_arquivo: Path) -> list[str]:
    from docx import Document

    total_imagens = len(Document(str(caminho_arquivo)).inline_shapes)
    if not total_imagens:
        return []
    return [
        f"O documento tem {total_imagens} imagem(ns) que a extração de texto não captura. "
        "Se forem importantes, exporte o arquivo para PDF e processe o PDF."
    ]
