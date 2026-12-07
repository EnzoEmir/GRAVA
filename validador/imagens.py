"""Imagens das páginas de um PDF, para o /estudar e o verificador lerem tabelas, diagramas e slides."""

from pathlib import Path

import pypdfium2

from validador.paginas import FormatoNaoSuportado

DPI_PADRAO = 130
PONTOS_POR_POLEGADA = 72


def renderizar_paginas_pdf(caminho_pdf: Path, pasta_saida: Path, dpi: int = DPI_PADRAO) -> list[Path]:
    """Grava cada página como pagina-NNN.png, na mesma numeração do validador, e devolve os caminhos."""
    if caminho_pdf.suffix.lower() != ".pdf":
        raise FormatoNaoSuportado("só PDF pode ser convertido em imagens; exporte PPTX e DOCX para PDF")
    pasta_saida.mkdir(parents=True, exist_ok=True)
    for imagem_antiga in pasta_saida.glob("pagina-*.png"):
        imagem_antiga.unlink()

    caminhos_imagens = []
    documento = pypdfium2.PdfDocument(str(caminho_pdf))
    try:
        for indice_pagina in range(len(documento)):
            pagina = documento[indice_pagina]
            caminho_imagem = pasta_saida / f"pagina-{indice_pagina + 1:03d}.png"
            pagina.render(scale=dpi / PONTOS_POR_POLEGADA).to_pil().save(caminho_imagem)
            pagina.close()
            caminhos_imagens.append(caminho_imagem)
    finally:
        documento.close()
    return caminhos_imagens
