from collections import Counter
from pathlib import Path

from validador.markdown_tabelas import TabelaMarkdown, ler_tabelas, normalizar_rotulo
from validador.modelos import Topico
from validador.resultado import ResultadoValidacao

IMPORTANCIAS_PAGINA = {"alta", "media", "baixa", "sem conteudo"}


def validar_cobertura(caminho_cobertura: Path, total_paginas: int, topicos: list[Topico]) -> ResultadoValidacao:
    resultado = ResultadoValidacao()
    if not caminho_cobertura.is_file():
        resultado.erros.append(f"Arquivo cobertura.md não encontrado em {caminho_cobertura.parent}.")
        return resultado

    tabelas = ler_tabelas(caminho_cobertura.read_text(encoding="utf-8"))
    tabela_paginas = _primeira_tabela_com_coluna_inicial(tabelas, "pagina")
    tabela_topicos = _primeira_tabela_com_coluna_inicial(tabelas, "id")

    if tabela_paginas is None:
        resultado.erros.append(
            "cobertura.md: tabela de páginas não encontrada (cabeçalho esperado: '| Página | Tópicos | Importância |')."
        )
    else:
        resultado.erros.extend(_verificar_tabela_paginas(tabela_paginas, total_paginas))

    if tabela_topicos is None:
        resultado.erros.append(
            "cobertura.md: tabela de tópicos consolidados não encontrada "
            "(cabeçalho esperado: '| ID | Tópico | Páginas | Importância |')."
        )
    else:
        resultado.erros.extend(_verificar_tabela_topicos(tabela_topicos, topicos))
    return resultado


def _primeira_tabela_com_coluna_inicial(tabelas: list[TabelaMarkdown], rotulo: str) -> TabelaMarkdown | None:
    for tabela in tabelas:
        if tabela.cabecalho and normalizar_rotulo(tabela.cabecalho[0]).startswith(rotulo):
            return tabela
    return None


def _verificar_tabela_paginas(tabela: TabelaMarkdown, total_paginas: int) -> list[str]:
    erros = []
    ocorrencias_por_pagina: Counter[int] = Counter()
    for linha in tabela.linhas:
        local = f"cobertura.md, linha {linha.numero_linha}"
        if len(linha.celulas) < 3:
            erros.append(f"{local}: a linha precisa ter 3 colunas (página, tópicos, importância).")
            continue
        texto_pagina, topicos_da_pagina, importancia = linha.celulas[:3]
        if not texto_pagina.isdigit():
            erros.append(f"{local}: '{texto_pagina}' não é um número de página.")
            continue
        pagina = int(texto_pagina)
        ocorrencias_por_pagina[pagina] += 1
        if not topicos_da_pagina:
            erros.append(f"{local}: a página {pagina} está sem descrição dos tópicos.")
        if normalizar_rotulo(importancia) not in IMPORTANCIAS_PAGINA:
            erros.append(
                f"{local}: importância '{importancia}' inválida na página {pagina} "
                "(use alta, média, baixa ou sem conteúdo)."
            )

    paginas_esperadas = range(1, total_paginas + 1)
    faltando = [pagina for pagina in paginas_esperadas if pagina not in ocorrencias_por_pagina]
    repetidas = sorted(pagina for pagina, total in ocorrencias_por_pagina.items() if total > 1)
    inexistentes = sorted(pagina for pagina in ocorrencias_por_pagina if pagina not in paginas_esperadas)
    if faltando:
        erros.append(f"cobertura.md: faltam linhas para as páginas {formatar_paginas(faltando)}.")
    if repetidas:
        erros.append(f"cobertura.md: as páginas {formatar_paginas(repetidas)} aparecem mais de uma vez.")
    if inexistentes:
        erros.append(
            f"cobertura.md: as páginas {formatar_paginas(inexistentes)} não existem "
            f"(o documento tem {total_paginas} páginas)."
        )
    return erros


def _verificar_tabela_topicos(tabela: TabelaMarkdown, topicos: list[Topico]) -> list[str]:
    indice_importancia = tabela.indice_coluna("importancia")
    if indice_importancia is None:
        return ["cobertura.md: a tabela de tópicos consolidados não tem a coluna 'Importância'."]

    erros = []
    importancia_por_topico_cobertura = {}
    for linha in tabela.linhas:
        if len(linha.celulas) <= indice_importancia:
            erros.append(f"cobertura.md, linha {linha.numero_linha}: faltam colunas na tabela de tópicos.")
            continue
        importancia_por_topico_cobertura[linha.celulas[0]] = normalizar_rotulo(linha.celulas[indice_importancia])

    for topico in topicos:
        if topico.id not in importancia_por_topico_cobertura:
            erros.append(f"cobertura.md: o tópico {topico.id} ({topico.nome}) do questoes.json não aparece nos tópicos consolidados.")
        elif importancia_por_topico_cobertura[topico.id] != topico.importancia:
            erros.append(
                f"cobertura.md: o tópico {topico.id} tem importância '{importancia_por_topico_cobertura[topico.id]}' "
                f"no cobertura.md e '{topico.importancia}' no questoes.json."
            )
    ids_questoes_json = {topico.id for topico in topicos}
    for id_topico in importancia_por_topico_cobertura:
        if id_topico not in ids_questoes_json:
            erros.append(f"cobertura.md: o tópico {id_topico} não existe no questoes.json.")
    return erros


def formatar_paginas(paginas: list[int]) -> str:
    """Agrupa páginas consecutivas: [1, 2, 3, 5] vira '1–3, 5'."""
    intervalos = []
    for pagina in sorted(paginas):
        if intervalos and pagina == intervalos[-1][1] + 1:
            intervalos[-1][1] = pagina
        else:
            intervalos.append([pagina, pagina])
    return ", ".join(str(inicio) if inicio == fim else f"{inicio}–{fim}" for inicio, fim in intervalos)
