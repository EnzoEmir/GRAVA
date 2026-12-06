import re
import unicodedata
from dataclasses import dataclass

PADRAO_SEPARADOR_TABELA = re.compile(r"^\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?$")


@dataclass
class LinhaTabela:
    numero_linha: int
    celulas: list[str]


@dataclass
class TabelaMarkdown:
    cabecalho: list[str]
    linhas: list[LinhaTabela]

    def indice_coluna(self, rotulo: str) -> int | None:
        rotulo_normalizado = normalizar_rotulo(rotulo)
        for indice, titulo in enumerate(self.cabecalho):
            if normalizar_rotulo(titulo).startswith(rotulo_normalizado):
                return indice
        return None


def normalizar_rotulo(texto: str) -> str:
    """Minúsculas, sem acentos, sem marcação de ênfase e com espaços simples, para comparar rótulos."""
    sem_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acentos.replace("*", "").replace("`", "").casefold().split())


def ler_tabelas(texto: str) -> list[TabelaMarkdown]:
    linhas = texto.splitlines()
    tabelas = []
    posicao = 0
    while posicao < len(linhas) - 1:
        if _eh_linha_de_tabela(linhas[posicao]) and PADRAO_SEPARADOR_TABELA.match(linhas[posicao + 1].strip()):
            cabecalho = _dividir_celulas(linhas[posicao])
            corpo = []
            posicao += 2
            while posicao < len(linhas) and _eh_linha_de_tabela(linhas[posicao]):
                corpo.append(LinhaTabela(numero_linha=posicao + 1, celulas=_dividir_celulas(linhas[posicao])))
                posicao += 1
            tabelas.append(TabelaMarkdown(cabecalho=cabecalho, linhas=corpo))
        else:
            posicao += 1
    return tabelas


def _eh_linha_de_tabela(linha: str) -> bool:
    return linha.strip().startswith("|")


def _dividir_celulas(linha: str) -> list[str]:
    conteudo = linha.strip()
    if conteudo.startswith("|"):
        conteudo = conteudo[1:]
    if conteudo.endswith("|") and not conteudo.endswith("\\|"):
        conteudo = conteudo[:-1]
    return [celula.strip().replace("\\|", "|") for celula in re.split(r"(?<!\\)\|", conteudo)]
