"""Gera materiais sintéticos válidos para os testes, que alteram só o que cada caso precisa."""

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
