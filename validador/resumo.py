import re
from pathlib import Path

from validador.markdown_tabelas import normalizar_rotulo
from validador.resultado import ResultadoValidacao

SECOES_OBRIGATORIAS = ("Glossário", "Pontos-chave para revisar")
PADRAO_TITULO = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.MULTILINE)


def validar_resumo(caminho_resumo: Path) -> ResultadoValidacao:
    resultado = ResultadoValidacao()
    if not caminho_resumo.is_file():
        resultado.erros.append(f"Arquivo resumo.md não encontrado em {caminho_resumo.parent}.")
        return resultado
    texto = caminho_resumo.read_text(encoding="utf-8")
    if not texto.strip():
        resultado.erros.append("resumo.md está vazio.")
        return resultado
    titulos = {normalizar_rotulo(titulo) for titulo in PADRAO_TITULO.findall(texto)}
    for secao in SECOES_OBRIGATORIAS:
        if normalizar_rotulo(secao) not in titulos:
            resultado.erros.append(f"resumo.md: falta a seção '{secao}' (um título Markdown, ex.: '## {secao}').")
    return resultado
