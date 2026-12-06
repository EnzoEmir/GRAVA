import hashlib
import re
from pathlib import Path

from validador.markdown_tabelas import ler_tabelas, normalizar_rotulo
from validador.resultado import ResultadoValidacao

PADRAO_RODADA = re.compile(r"^##\s+Rodada\s+(\d+)\b.*$", re.MULTILINE)
PADRAO_STATUS_GERAL = re.compile(r"Status geral:\s*\**\s*(APROVADO|REPROVADO)\b")
ARQUIVOS_COM_HASH = ("questoes.json", "resumo.md")


def calcular_hash(caminho_arquivo: Path) -> str:
    # Quebras de linha normalizadas: o Git no Windows pode trocar LF por CRLF ao clonar o repositório.
    conteudo = caminho_arquivo.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(conteudo).hexdigest()


def validar_verificacao(pasta_material: Path, ids_questoes: list[str]) -> ResultadoValidacao:
    resultado = ResultadoValidacao()
    erros = resultado.erros
    caminho_verificacao = pasta_material / "verificacao.md"
    slug = pasta_material.name
    if not caminho_verificacao.is_file():
        erros.append("verificacao.md não encontrado: o material ainda não passou pela verificação de conteúdo.")
        return resultado

    texto = caminho_verificacao.read_text(encoding="utf-8")
    rodadas = list(PADRAO_RODADA.finditer(texto))
    if not rodadas:
        erros.append("verificacao.md: nenhuma rodada encontrada (título esperado: '## Rodada 1 — AAAA-MM-DD').")
        return resultado

    indice_ultima = max(range(len(rodadas)), key=lambda indice: int(rodadas[indice].group(1)))
    numero_rodada = rodadas[indice_ultima].group(1)
    fim_secao = rodadas[indice_ultima + 1].start() if indice_ultima + 1 < len(rodadas) else len(texto)
    secao = texto[rodadas[indice_ultima].start() : fim_secao]

    status_geral = PADRAO_STATUS_GERAL.search(secao)
    if status_geral is None:
        erros.append(f"verificacao.md: a rodada {numero_rodada} não tem a linha 'Status geral: APROVADO/REPROVADO'.")
    elif status_geral.group(1) != "APROVADO":
        erros.append(f"verificacao.md: a última rodada ({numero_rodada}) está REPROVADO.")

    for nome_arquivo in ARQUIVOS_COM_HASH:
        hash_registrado = re.search(rf"{re.escape(nome_arquivo)}[^`\n]*`([0-9a-fA-F]{{64}})`", secao)
        caminho_arquivo = pasta_material / nome_arquivo
        if hash_registrado is None:
            erros.append(f"verificacao.md: a rodada {numero_rodada} não registra o hash SHA-256 do {nome_arquivo}.")
        elif caminho_arquivo.is_file() and calcular_hash(caminho_arquivo) != hash_registrado.group(1).lower():
            erros.append(
                f"{nome_arquivo} foi alterado depois da verificação (rodada {numero_rodada}). O material voltou a ser "
                f"considerado não verificado: rode /revisar {slug}."
            )

    erros.extend(_verificar_status_das_questoes(secao, numero_rodada, ids_questoes))
    return resultado


def _verificar_status_das_questoes(secao: str, numero_rodada: str, ids_questoes: list[str]) -> list[str]:
    tabela_questoes = next(
        (
            tabela
            for tabela in ler_tabelas(secao)
            if tabela.cabecalho
            and normalizar_rotulo(tabela.cabecalho[0]).startswith("questao")
            and tabela.indice_coluna("status") is not None
        ),
        None,
    )
    if tabela_questoes is None:
        return [
            f"verificacao.md: a rodada {numero_rodada} não tem a tabela de questões "
            "(cabeçalho começando com 'Questão' e com a coluna 'Status')."
        ]

    indice_status = tabela_questoes.indice_coluna("status")
    status_por_questao = {}
    for linha in tabela_questoes.linhas:
        if linha.celulas and len(linha.celulas) > indice_status:
            id_questao = linha.celulas[0].strip("` ")
            status_por_questao[id_questao] = normalizar_rotulo(linha.celulas[indice_status])

    erros = []
    ausentes = [id_questao for id_questao in ids_questoes if id_questao not in status_por_questao]
    if ausentes:
        erros.append(f"verificacao.md: questões que não aparecem no relatório: {', '.join(ausentes)}.")
    for id_questao in ids_questoes:
        status = status_por_questao.get(id_questao)
        if status is not None and status != "ok":
            erros.append(f"verificacao.md: a questão {id_questao} está com status '{status}' (precisa ser 'ok').")
    return erros
