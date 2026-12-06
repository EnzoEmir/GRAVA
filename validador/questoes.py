import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from validador.modelos import (
    PADRAO_ID_TOPICO,
    TIPOS_QUESTAO,
    ArquivoQuestoes,
    QuestaoMultiplaEscolha,
)
from validador.resultado import ResultadoValidacao

PADRAO_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TOTAL_ALTERNATIVAS = 4
PROPORCAO_MULTIPLA_ESCOLHA_MINIMA = 0.55
PROPORCAO_MULTIPLA_ESCOLHA_MAXIMA = 0.85
ROTULO_IMPORTANCIA = {"alta": "alta", "media": "média", "baixa": "baixa"}

# O app embaralha as alternativas, então nenhuma pode depender da posição ou do conteúdo das outras.
PADROES_ALTERNATIVA_PROIBIDA = [
    re.compile(r"(?i)\b(?:todas|nenhuma|ambas)\s+(?:as\s+|das\s+)?(?:anteriores|acima)\b"),
    re.compile(
        r"(?i)\b(?:todas|nenhuma|ambas)\s+(?:as\s+|das\s+)?(?:alternativas|op[cç](?:ões|oes))"
        r"\s*(?:anteriores|acima|estão|estao|são|sao|corretas|incorretas|[.!]|$)"
    ),
    # Letras só em maiúsculas ou entre parênteses, porque "a" minúsculo é artigo em português.
    re.compile(
        r"(?i:\b(?:alternativas?|letras?|itens|item|op[cç](?:ão|ao|ões|oes)))"
        r"\s+(?:\(?[A-D]\)?|\([a-d]\))(?![\wÀ-ÿ])"
    ),
    re.compile(
        r"\b[A-D](?:\s*,\s*[A-D])*\s+(?:e|ou)\s+[A-D]\s+(?i:estão|estao|são|sao)\s+"
        r"(?i:corretas|incorretas|certas|erradas|verdadeiras|falsas)\b"
    ),
]

MENSAGENS_ERRO_ESQUEMA = {
    "missing": "campo obrigatório ausente",
    "extra_forbidden": "campo não reconhecido",
    "string_too_short": "o texto não pode ser vazio",
    "too_short": "a lista não pode ser vazia",
    "string_type": "deve ser um texto",
    "bool_type": "deve ser true ou false",
    "int_type": "deve ser um número inteiro",
    "int_parsing": "deve ser um número inteiro",
    "int_from_float": "deve ser um número inteiro",
    "greater_than_equal": "deve ser maior ou igual a {ge}",
    "literal_error": "valor inválido (esperado: {expected})",
    "union_tag_invalid": "tipo de questão inválido (use 'multipla_escolha' ou 'verdadeiro_falso')",
    "union_tag_not_found": "campo 'tipo' ausente",
    "date_parsing": "data inválida (use o formato AAAA-MM-DD)",
    "date_from_datetime_parsing": "data inválida (use o formato AAAA-MM-DD)",
    "date_type": "data inválida (use o formato AAAA-MM-DD)",
    "list_type": "deve ser uma lista",
    "model_type": "deve ser um objeto",
    "model_attributes_type": "deve ser um objeto",
    "dict_type": "deve ser um objeto",
}


def validar_arquivo_questoes(caminho_questoes: Path, slug: str) -> tuple[ArquivoQuestoes | None, ResultadoValidacao]:
    resultado = ResultadoValidacao()
    if not caminho_questoes.is_file():
        resultado.erros.append(f"Arquivo questoes.json não encontrado em {caminho_questoes.parent}.")
        return None, resultado
    try:
        dados = json.loads(caminho_questoes.read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro_json:
        resultado.erros.append(
            f"questoes.json não é um JSON válido: {erro_json.msg} (linha {erro_json.lineno}, coluna {erro_json.colno})."
        )
        return None, resultado
    except UnicodeDecodeError:
        resultado.erros.append("questoes.json precisa estar codificado em UTF-8.")
        return None, resultado
    return validar_dados_questoes(dados, slug)


def validar_dados_questoes(dados: Any, slug: str) -> tuple[ArquivoQuestoes | None, ResultadoValidacao]:
    resultado = ResultadoValidacao()
    try:
        arquivo = ArquivoQuestoes.model_validate(dados)
    except ValidationError as erro_validacao:
        resultado.erros.extend(_formatar_erros_esquema(erro_validacao, dados))
        return None, resultado
    resultado.incorporar(verificar_regras_questoes(arquivo, slug))
    return arquivo, resultado


def verificar_regras_questoes(arquivo: ArquivoQuestoes, slug: str) -> ResultadoValidacao:
    resultado = ResultadoValidacao()
    erros = resultado.erros

    if not PADRAO_SLUG.match(slug):
        erros.append(
            f"O nome da pasta '{slug}' não é um slug válido: use letras minúsculas sem acento, números e hífens "
            "(ex.: introducao-redes)."
        )
    if arquivo.material.id != slug:
        erros.append(f"material.id é '{arquivo.material.id}', mas a pasta se chama '{slug}'. Os dois precisam ser iguais.")

    total_paginas = arquivo.material.total_paginas
    ids_topicos = [topico.id for topico in arquivo.topicos]
    for id_repetido in _repetidos(ids_topicos):
        erros.append(f"O ID de tópico '{id_repetido}' aparece mais de uma vez em 'topicos'.")
    for topico in arquivo.topicos:
        for pagina in _paginas_fora_do_documento(topico.paginas, total_paginas):
            erros.append(f"tópico {topico.id}: a página {pagina} não existe (o documento tem {total_paginas} páginas).")

    ids_questoes = [questao.id for questao in arquivo.questoes]
    for id_repetido in _repetidos(ids_questoes):
        erros.append(f"O ID de questão '{id_repetido}' aparece mais de uma vez. Cada questão precisa de um ID único.")

    padrao_id_questao = re.compile(rf"^{re.escape(slug)}-q\d{{3,}}$")
    for questao in arquivo.questoes:
        if not padrao_id_questao.match(questao.id):
            erros.append(f"questão {questao.id}: ID fora do formato '{slug}-qNNN' (ex.: {slug}-q001).")
        if questao.topico_id not in ids_topicos:
            erros.append(f"questão {questao.id}: o topico_id '{questao.topico_id}' não existe em 'topicos'.")
        for pagina in _paginas_fora_do_documento(questao.paginas_referencia, total_paginas):
            erros.append(
                f"questão {questao.id}: a página de referência {pagina} não existe "
                f"(o documento tem {total_paginas} páginas)."
            )
        if isinstance(questao, QuestaoMultiplaEscolha):
            erros.extend(_verificar_multipla_escolha(questao))
        elif not questao.resposta_correta and questao.versao_corrigida is None:
            erros.append(f"questão {questao.id}: a afirmação é falsa, então 'versao_corrigida' é obrigatória.")

    resultado.incorporar(_verificar_cobertura_dos_topicos(arquivo))
    resultado.avisos.extend(_avisar_proporcao_de_tipos(arquivo))
    return resultado


def _verificar_multipla_escolha(questao: QuestaoMultiplaEscolha) -> list[str]:
    erros = []
    alternativas = questao.alternativas
    if len(alternativas) != TOTAL_ALTERNATIVAS:
        erros.append(f"questão {questao.id}: tem {len(alternativas)} alternativas, mas precisa ter exatamente 4.")
    total_corretas = sum(alternativa.correta for alternativa in alternativas)
    if total_corretas != 1:
        erros.append(f"questão {questao.id}: tem {total_corretas} alternativas corretas, mas precisa ter exatamente 1.")
    for id_repetido in _repetidos([alternativa.id for alternativa in alternativas]):
        erros.append(f"questão {questao.id}: o ID de alternativa '{id_repetido}' aparece mais de uma vez.")
    for texto_repetido in _repetidos([_normalizar_texto(alternativa.texto) for alternativa in alternativas]):
        erros.append(f"questão {questao.id}: duas alternativas têm o mesmo texto ('{texto_repetido}').")
    for alternativa in alternativas:
        for padrao in PADROES_ALTERNATIVA_PROIBIDA:
            trecho_proibido = padrao.search(alternativa.texto)
            if trecho_proibido:
                erros.append(
                    f"questão {questao.id}, alternativa {alternativa.id}: o texto depende de outras alternativas "
                    f"('{trecho_proibido.group(0)}'). Isso não é permitido porque o app embaralha as alternativas."
                )
                break
    return erros


def _verificar_cobertura_dos_topicos(arquivo: ArquivoQuestoes) -> ResultadoValidacao:
    resultado = ResultadoValidacao()
    questoes_por_topico = Counter(questao.topico_id for questao in arquivo.questoes)
    for topico in arquivo.topicos:
        total_questoes = questoes_por_topico[topico.id]
        importancia = ROTULO_IMPORTANCIA[topico.importancia]
        if total_questoes and topico.motivo_sem_questao:
            resultado.erros.append(
                f"tópico {topico.id} ({topico.nome}): tem {total_questoes} questão(ões), então não pode ter "
                "'motivo_sem_questao'."
            )
        elif not total_questoes and topico.importancia in ("alta", "media"):
            if topico.motivo_sem_questao:
                resultado.avisos.append(
                    f"tópico {topico.id} ({topico.nome}, importância {importancia}) ficou sem questão. "
                    f"Motivo: {topico.motivo_sem_questao}"
                )
            else:
                resultado.erros.append(
                    f"tópico {topico.id} ({topico.nome}): tem importância {importancia} e nenhuma questão. "
                    "Crie pelo menos uma questão ou, se não for possível ter certeza do conteúdo, preencha "
                    "'motivo_sem_questao' com o motivo específico."
                )
    return resultado


def _avisar_proporcao_de_tipos(arquivo: ArquivoQuestoes) -> list[str]:
    if not arquivo.questoes:
        return []
    total_multipla_escolha = sum(isinstance(questao, QuestaoMultiplaEscolha) for questao in arquivo.questoes)
    proporcao = total_multipla_escolha / len(arquivo.questoes)
    if PROPORCAO_MULTIPLA_ESCOLHA_MINIMA <= proporcao <= PROPORCAO_MULTIPLA_ESCOLHA_MAXIMA:
        return []
    return [
        f"A proporção de tipos está em {proporcao:.0%} múltipla escolha e {1 - proporcao:.0%} verdadeiro ou falso; "
        "a referência é cerca de 70/30."
    ]


def _repetidos(valores: list[str]) -> list[str]:
    return [valor for valor, ocorrencias in Counter(valores).items() if ocorrencias > 1]


def _paginas_fora_do_documento(paginas: list[int], total_paginas: int) -> list[int]:
    return [pagina for pagina in paginas if pagina > total_paginas]


def _normalizar_texto(texto: str) -> str:
    return " ".join(texto.casefold().split())


def _formatar_erros_esquema(erro_validacao: ValidationError, dados: Any) -> list[str]:
    mensagens = []
    for detalhe in erro_validacao.errors():
        mensagem = MENSAGENS_ERRO_ESQUEMA.get(detalhe["type"], detalhe["msg"])
        contexto = detalhe.get("ctx") or {}
        if detalhe["type"] == "string_pattern_mismatch":
            if contexto.get("pattern") == PADRAO_ID_TOPICO:
                mensagem = "formato inválido (use t01, t02, ...)"
            else:
                mensagem = "formato inválido"
        else:
            try:
                mensagem = mensagem.format(**contexto)
            except (KeyError, IndexError):
                pass
        local = _descrever_local(detalhe["loc"], dados)
        mensagens.append(f"questoes.json, {local}: {mensagem}." if local else f"questoes.json: {mensagem}.")
    return mensagens


def _descrever_local(caminho_erro: tuple, dados: Any) -> str:
    """Traduz o caminho do erro do Pydantic para algo como 'questão x-q003, alternativa b, campo explicacao'."""
    partes = []
    no_atual = dados
    rotulos_listas = {"questoes": "questão", "topicos": "tópico", "alternativas": "alternativa"}
    posicao = 0
    while posicao < len(caminho_erro):
        chave = caminho_erro[posicao]
        proxima = caminho_erro[posicao + 1] if posicao + 1 < len(caminho_erro) else None
        if isinstance(chave, str) and chave in TIPOS_QUESTAO and not (isinstance(no_atual, dict) and chave in no_atual):
            posicao += 1
            continue
        if chave in rotulos_listas and isinstance(proxima, int):
            lista = no_atual.get(chave) if isinstance(no_atual, dict) else None
            item = lista[proxima] if isinstance(lista, list) and proxima < len(lista) else None
            identificador = item.get("id") if isinstance(item, dict) else None
            rotulo = rotulos_listas[chave]
            partes.append(f"{rotulo} {identificador}" if identificador else f"{rotulo} na posição {proxima + 1}")
            no_atual = item
            posicao += 2
            continue
        if isinstance(chave, int):
            partes.append(f"item {chave + 1}")
            no_atual = no_atual[chave] if isinstance(no_atual, list) and chave < len(no_atual) else None
        else:
            partes.append(f"campo '{chave}'")
            no_atual = no_atual.get(chave) if isinstance(no_atual, dict) else None
        posicao += 1
    return ", ".join(partes)
