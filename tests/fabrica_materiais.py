"""Gera materiais sintéticos válidos para os testes, que alteram só o que cada caso precisa."""

import copy
import json
from pathlib import Path

from pypdf import PdfWriter

from validador.verificacao import calcular_hash

SLUG_PADRAO = "material-teste"
TOTAL_PAGINAS_PADRAO = 4


def criar_alternativas(indice_correta: int = 0, prefixo: str = "Alternativa") -> list[dict]:
    return [
        {
            "id": letra,
            "texto": f"{prefixo} {letra}",
            "correta": posicao == indice_correta,
            "explicacao": f"Explicação da alternativa {letra}.",
        }
        for posicao, letra in enumerate("abcd")
    ]


def criar_questao_multipla_escolha(slug: str, numero: int, topico_id: str = "t01") -> dict:
    return {
        "id": f"{slug}-q{numero:03d}",
        "tipo": "multipla_escolha",
        "topico_id": topico_id,
        "paginas_referencia": [2],
        "enunciado": f"Enunciado da questão {numero}?",
        "alternativas": criar_alternativas(prefixo=f"Opção {numero}"),
    }


def criar_questao_verdadeiro_falso(slug: str, numero: int, topico_id: str = "t02", resposta_correta: bool = False) -> dict:
    questao = {
        "id": f"{slug}-q{numero:03d}",
        "tipo": "verdadeiro_falso",
        "topico_id": topico_id,
        "paginas_referencia": [3],
        "afirmacao": f"Afirmação da questão {numero}.",
        "resposta_correta": resposta_correta,
        "explicacao": f"Explicação da questão {numero}.",
    }
    if not resposta_correta:
        questao["versao_corrigida"] = f"Versão corrigida da questão {numero}."
    return questao


def criar_dados_questoes(slug: str = SLUG_PADRAO, total_paginas: int = TOTAL_PAGINAS_PADRAO) -> dict:
    """Material com 10 questões (7 de múltipla escolha e 3 de V ou F) e tópicos alta, média e baixa."""
    questoes = [criar_questao_multipla_escolha(slug, numero, "t01" if numero <= 5 else "t02") for numero in range(1, 8)]
    questoes += [
        criar_questao_verdadeiro_falso(slug, 8, "t02", resposta_correta=False),
        criar_questao_verdadeiro_falso(slug, 9, "t02", resposta_correta=True),
        criar_questao_verdadeiro_falso(slug, 10, "t01", resposta_correta=False),
    ]
    return {
        "versao_schema": 1,
        "material": {
            "id": slug,
            "titulo": "Material de Teste",
            "arquivo_original": "original.pdf",
            "idioma_original": "pt",
            "total_paginas": total_paginas,
            "processado_em": "2026-01-15",
        },
        "topicos": [
            {"id": "t01", "nome": "Tópico principal", "importancia": "alta", "paginas": [2]},
            {"id": "t02", "nome": "Tópico secundário", "importancia": "media", "paginas": [3]},
            {"id": "t03", "nome": "Detalhe menor", "importancia": "baixa", "paginas": [4]},
        ],
        "questoes": questoes,
    }


ROTULO_IMPORTANCIA = {"alta": "alta", "media": "média", "baixa": "baixa"}


def criar_pdf_em_branco(caminho: Path, total_paginas: int) -> None:
    escritor = PdfWriter()
    for _ in range(total_paginas):
        escritor.add_blank_page(width=595, height=842)
    with caminho.open("wb") as arquivo:
        escritor.write(arquivo)


def criar_texto_cobertura(dados: dict) -> str:
    topicos_por_pagina: dict[int, list[dict]] = {}
    for topico in dados["topicos"]:
        for pagina in topico["paginas"]:
            topicos_por_pagina.setdefault(pagina, []).append(topico)

    linhas = [
        f"# Cobertura: {dados['material']['titulo']}",
        "",
        "| Página | Tópicos/conceitos presentes | Importância |",
        "|---|---|---|",
    ]
    for pagina in range(1, dados["material"]["total_paginas"] + 1):
        topicos_da_pagina = topicos_por_pagina.get(pagina)
        if topicos_da_pagina:
            nomes = "; ".join(topico["nome"] for topico in topicos_da_pagina)
            importancia = ROTULO_IMPORTANCIA[topicos_da_pagina[0]["importancia"]]
        else:
            nomes, importancia = "Capa", "sem conteúdo"
        linhas.append(f"| {pagina} | {nomes} | {importancia} |")

    linhas += ["", "## Tópicos consolidados", "", "| ID | Tópico | Páginas | Importância |", "|---|---|---|---|"]
    for topico in dados["topicos"]:
        paginas = ", ".join(str(pagina) for pagina in topico["paginas"])
        linhas.append(f"| {topico['id']} | {topico['nome']} | {paginas} | {ROTULO_IMPORTANCIA[topico['importancia']]} |")
    return "\n".join(linhas) + "\n"


def criar_texto_resumo(dados: dict) -> str:
    secoes = [f"# {dados['material']['titulo']}", ""]
    for topico in dados["topicos"]:
        paginas = ", ".join(str(pagina) for pagina in topico["paginas"])
        secoes += [f"## {topico['nome']}", "", f"Explicação do tópico {topico['id']}. *(p. {paginas})*", ""]
    secoes += ["## Glossário", "", "- **Termo**: definição.", "", "## Pontos-chave para revisar", "", "- Ponto principal.", ""]
    return "\n".join(secoes)


def escrever_verificacao(
    pasta_material: Path,
    status_geral: str = "APROVADO",
    status_por_questao: dict[str, str] | None = None,
    rodadas_anteriores: str = "",
    numero_rodada: int = 1,
) -> None:
    """Escreve um verificacao.md com os hashes atuais dos arquivos da pasta."""
    status_por_questao = status_por_questao or {}
    dados = json.loads((pasta_material / "questoes.json").read_text(encoding="utf-8"))
    linhas = [
        f"## Rodada {numero_rodada} — 2026-01-15",
        "",
        f"- Hash SHA-256 do questoes.json: `{calcular_hash(pasta_material / 'questoes.json')}`",
        f"- Hash SHA-256 do resumo.md: `{calcular_hash(pasta_material / 'resumo.md')}`",
        "",
        "### Resumo",
        "",
        "Nenhum problema encontrado.",
        "",
        "### Questões",
        "",
        "| Questão | Resposta às cegas | Gabarito | Bateu | Status | Observação |",
        "|---|---|---|---|---|---|",
    ]
    for questao in dados["questoes"]:
        status = status_por_questao.get(questao["id"], "ok")
        linhas.append(f"| {questao['id']} | a | a | sim | {status} | |")
    linhas += ["", f"### Status geral: {status_geral}", ""]
    cabecalho = f"# Verificação de conteúdo: {dados['material']['titulo']}\n\n"
    (pasta_material / "verificacao.md").write_text(
        cabecalho + rodadas_anteriores + "\n".join(linhas), encoding="utf-8"
    )


def criar_pasta_material(pasta_pai: Path, dados: dict | None = None) -> Path:
    """Cria uma pasta de material completa e aprovada: original.pdf, cobertura, resumo, questões e verificação."""
    dados = copy.deepcopy(dados) if dados is not None else criar_dados_questoes()
    pasta_material = pasta_pai / dados["material"]["id"]
    pasta_material.mkdir(parents=True)
    criar_pdf_em_branco(pasta_material / "original.pdf", dados["material"]["total_paginas"])
    (pasta_material / "questoes.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    (pasta_material / "cobertura.md").write_text(criar_texto_cobertura(dados), encoding="utf-8")
    (pasta_material / "resumo.md").write_text(criar_texto_resumo(dados), encoding="utf-8")
    escrever_verificacao(pasta_material)
    return pasta_material
