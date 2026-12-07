"""Utilitários usados pelos comandos /estudar e /revisar do Claude Code."""

import argparse
import json
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

from validador.extracao import extrair_paginas
from validador.imagens import DPI_PADRAO, renderizar_paginas_pdf
from validador.paginas import FormatoNaoSuportado, contar_paginas
from validador.questoes import validar_arquivo_questoes
from validador.verificacao import ARQUIVOS_COM_HASH, calcular_hash

CAMPOS_DO_GABARITO = {"correta", "resposta_correta", "explicacao", "versao_corrigida"}
RESPOSTAS_VERDADEIRO = {"v", "verdadeiro", "true"}
RESPOSTAS_FALSO = {"f", "falso", "false"}
PADRAO_TITULO_SECAO_RESUMO = re.compile(r"^#{2,3}\s+(.+?)\s*(?:\{#[^}]*\})?\s*$", re.MULTILINE)


def pasta_temporaria_do_projeto() -> Path:
    pasta = Path(tempfile.gettempdir()) / "grava"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def gerar_questoes_cegas(dados_questoes: dict) -> dict:
    """Cópia das questões sem gabarito nem explicações, para o verificador responder às cegas."""
    return {
        "material": dados_questoes["material"],
        "topicos": [
            {"id": topico["id"], "nome": topico["nome"], "paginas": topico["paginas"]}
            for topico in dados_questoes["topicos"]
        ],
        "questoes": [_remover_campos_do_gabarito(questao) for questao in dados_questoes["questoes"]],
    }


def _remover_campos_do_gabarito(valor):
    if isinstance(valor, dict):
        return {chave: _remover_campos_do_gabarito(item) for chave, item in valor.items() if chave not in CAMPOS_DO_GABARITO}
    if isinstance(valor, list):
        return [_remover_campos_do_gabarito(item) for item in valor]
    return valor


def comparar_respostas_cegas(dados_questoes: dict, respostas_cegas: dict) -> list[dict]:
    """Compara as respostas dadas às cegas pelo verificador com o gabarito, questão por questão."""
    comparacao = []
    for questao in dados_questoes["questoes"]:
        resposta = respostas_cegas.get(questao["id"])
        if questao["tipo"] == "multipla_escolha":
            gabarito = next(alternativa["id"] for alternativa in questao["alternativas"] if alternativa["correta"])
            resposta_normalizada = str(resposta).strip().lower() if resposta is not None else None
        else:
            gabarito = "V" if questao["resposta_correta"] else "F"
            texto_resposta = str(resposta).strip().lower() if resposta is not None else ""
            resposta_normalizada = "V" if texto_resposta in RESPOSTAS_VERDADEIRO else "F" if texto_resposta in RESPOSTAS_FALSO else None
        comparacao.append(
            {
                "questao_id": questao["id"],
                "resposta_cega": resposta_normalizada,
                "gabarito": gabarito,
                "bateu": resposta_normalizada == gabarito,
            }
        )
    return comparacao


def gerar_modelo_rodada(pasta_material: Path, numero_rodada: int) -> str:
    """Esqueleto de uma rodada do verificacao.md, com os hashes atuais e uma linha por seção e por questão."""
    dados = json.loads((pasta_material / "questoes.json").read_text(encoding="utf-8"))
    texto_resumo = (pasta_material / "resumo.md").read_text(encoding="utf-8")
    linhas = [f"## Rodada {numero_rodada} — {date.today().isoformat()}", ""]
    for nome_arquivo in ARQUIVOS_COM_HASH:
        linhas.append(f"- Hash SHA-256 do {nome_arquivo}: `{calcular_hash(pasta_material / nome_arquivo)}`")
    linhas += [
        "",
        "### Resumo",
        "",
        "| Seção | Páginas conferidas | Resultado |",
        "|---|---|---|",
    ]
    linhas += [f"| {titulo} | | |" for titulo in PADRAO_TITULO_SECAO_RESUMO.findall(texto_resumo)]
    linhas += [
        "",
        "#### Problemas encontrados no resumo",
        "",
        "| Tipo | Trecho | Página do original | Correção sugerida |",
        "|---|---|---|---|",
        "",
        "### Questões",
        "",
        "| Questão | Resposta às cegas | Gabarito | Bateu | Status | Observação |",
        "|---|---|---|---|---|---|",
    ]
    linhas += [f"| {questao['id']} | | | | | |" for questao in dados["questoes"]]
    linhas += ["", "### Status geral: PREENCHER", ""]
    return "\n".join(linhas)


def _comando_paginas(opcoes) -> int:
    print(contar_paginas(opcoes.arquivo))
    return 0


def _comando_extrair(opcoes) -> int:
    resultado = extrair_paginas(opcoes.arquivo)
    pasta_saida = opcoes.saida or pasta_temporaria_do_projeto() / f"extracao-{opcoes.arquivo.stem}"
    pasta_saida.mkdir(parents=True, exist_ok=True)
    for arquivo_antigo in pasta_saida.glob("pagina-*.txt"):
        arquivo_antigo.unlink()
    for pagina in resultado.paginas:
        (pasta_saida / f"pagina-{pagina.numero:03d}.txt").write_text(pagina.texto, encoding="utf-8")
    print(f"{len(resultado.paginas)} página(s) extraída(s) para {pasta_saida}")
    for aviso in resultado.avisos:
        print(f"[AVISO] {aviso}")
    return 0


def _comando_imagens(opcoes) -> int:
    arquivo = opcoes.arquivo
    # Todo material tem um original.pdf: o nome da pasta evita misturar imagens de materiais diferentes.
    pasta_saida = opcoes.saida or pasta_temporaria_do_projeto() / f"imagens-{arquivo.resolve().parent.name}-{arquivo.stem}"
    try:
        caminhos_imagens = renderizar_paginas_pdf(arquivo, pasta_saida, opcoes.dpi)
    except FormatoNaoSuportado as erro:
        print(f"[ERRO] {erro}")
        return 1
    print(f"{len(caminhos_imagens)} página(s) em {pasta_saida} (pagina-001.png a pagina-{len(caminhos_imagens):03d}.png)")
    return 0


def _comando_hashes(opcoes) -> int:
    for nome_arquivo in ARQUIVOS_COM_HASH:
        print(f"- Hash SHA-256 do {nome_arquivo}: `{calcular_hash(opcoes.pasta_material / nome_arquivo)}`")
    return 0


def _comando_questoes_cegas(opcoes) -> int:
    pasta_material = opcoes.pasta_material
    arquivo, resultado = validar_arquivo_questoes(pasta_material / "questoes.json", pasta_material.name)
    if arquivo is None:
        print("O questoes.json é inválido; rode o validador e corrija antes:")
        for erro in resultado.erros:
            print(f"    - {erro}")
        return 1
    dados = json.loads((pasta_material / "questoes.json").read_text(encoding="utf-8"))
    caminho_saida = opcoes.saida or pasta_temporaria_do_projeto() / f"{pasta_material.name}-questoes-cegas.json"
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    caminho_saida.write_text(json.dumps(gerar_questoes_cegas(dados), ensure_ascii=False, indent=2), encoding="utf-8")
    print(caminho_saida)
    return 0


def _comando_comparar_respostas(opcoes) -> int:
    dados = json.loads((opcoes.pasta_material / "questoes.json").read_text(encoding="utf-8"))
    respostas_cegas = json.loads(opcoes.arquivo_respostas.read_text(encoding="utf-8"))
    comparacao = comparar_respostas_cegas(dados, respostas_cegas)
    print("| Questão | Resposta às cegas | Gabarito | Bateu |")
    print("|---|---|---|---|")
    for item in comparacao:
        resposta = item["resposta_cega"] or "(sem resposta)"
        print(f"| {item['questao_id']} | {resposta} | {item['gabarito']} | {'sim' if item['bateu'] else 'não'} |")
    divergentes = [item["questao_id"] for item in comparacao if not item["bateu"]]
    print(f"\n{len(comparacao) - len(divergentes)} de {len(comparacao)} bateram com o gabarito.")
    if divergentes:
        print(f"Divergentes (precisam de revisão): {', '.join(divergentes)}")
    return 0


def _comando_modelo_rodada(opcoes) -> int:
    print(gerar_modelo_rodada(opcoes.pasta_material, opcoes.rodada))
    return 0


def main(argumentos: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    analisador = argparse.ArgumentParser(prog="python -m validador.ferramentas", description=__doc__)
    subcomandos = analisador.add_subparsers(dest="comando", required=True)

    comando = subcomandos.add_parser("paginas", help="mostra o número de páginas do arquivo")
    comando.add_argument("arquivo", type=Path)
    comando.set_defaults(executar=_comando_paginas)

    comando = subcomandos.add_parser("extrair", help="extrai o texto de cada página para arquivos pagina-NNN.txt")
    comando.add_argument("arquivo", type=Path)
    comando.add_argument("--saida", type=Path, help="pasta de saída (padrão: pasta temporária do sistema)")
    comando.set_defaults(executar=_comando_extrair)

    comando = subcomandos.add_parser("imagens", help="grava a imagem de cada página do PDF em pagina-NNN.png")
    comando.add_argument("arquivo", type=Path)
    comando.add_argument("--saida", type=Path, help="pasta de saída (padrão: pasta temporária do sistema)")
    comando.add_argument("--dpi", type=int, default=DPI_PADRAO, help=f"resolução (padrão: {DPI_PADRAO}; use 200 para letras pequenas)")
    comando.set_defaults(executar=_comando_imagens)

    comando = subcomandos.add_parser("hashes", help="mostra o SHA-256 do questoes.json e do resumo.md")
    comando.add_argument("pasta_material", type=Path)
    comando.set_defaults(executar=_comando_hashes)

    comando = subcomandos.add_parser("questoes-cegas", help="gera as questões sem gabarito para o verificador")
    comando.add_argument("pasta_material", type=Path)
    comando.add_argument("--saida", type=Path, help="arquivo de saída (padrão: pasta temporária do sistema)")
    comando.set_defaults(executar=_comando_questoes_cegas)

    comando = subcomandos.add_parser(
        "comparar-respostas", help="compara as respostas às cegas do verificador com o gabarito"
    )
    comando.add_argument("pasta_material", type=Path)
    comando.add_argument("arquivo_respostas", type=Path, help='JSON: {"<id>": "b", "<id>": "V", ...}')
    comando.set_defaults(executar=_comando_comparar_respostas)

    comando = subcomandos.add_parser("modelo-rodada", help="mostra o esqueleto de uma rodada do verificacao.md")
    comando.add_argument("pasta_material", type=Path)
    comando.add_argument("--rodada", type=int, required=True)
    comando.set_defaults(executar=_comando_modelo_rodada)

    opcoes = analisador.parse_args(argumentos)
    return opcoes.executar(opcoes)


if __name__ == "__main__":
    sys.exit(main())
