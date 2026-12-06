import random
from datetime import date

from sqlmodel import Session, col, select

from app.banco import MODO_LEITNER, EstadoLeitner, Resposta, Sessao
from app.embaralhamento import embaralhar
from app.leitner import atualizar_estado_leitner, questao_pendente
from app.materiais import CatalogoMateriais, MaterialCarregado
from validador.modelos import Questao, QuestaoMultiplaEscolha

TIPO_AMBOS = "ambos"
RESPOSTA_VERDADEIRO = "verdadeiro"
RESPOSTA_FALSO = "falso"


class ErroDeSessao(Exception):
    codigo_http = 400

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class RequisicaoInvalida(ErroDeSessao):
    codigo_http = 422


class NaoEncontrado(ErroDeSessao):
    codigo_http = 404


class QuestaoIndisponivel(ErroDeSessao):
    codigo_http = 410


def montar_sessao(
    sessao_banco: Session,
    catalogo: CatalogoMateriais,
    materiais_ids: list[str],
    tipo: str,
    quantidade: int | None,
    modo: str,
    hoje: date,
    gerador: random.Random | None = None,
    questoes_restritas: set[str] | None = None,
) -> Sessao:
    materiais_ids = list(dict.fromkeys(materiais_ids))
    if not materiais_ids:
        raise RequisicaoInvalida("Selecione pelo menos um material.")
    desconhecidos = [material_id for material_id in materiais_ids if catalogo.obter(material_id) is None]
    if desconhecidos:
        raise NaoEncontrado(f"Material não encontrado: {', '.join(desconhecidos)}.")

    candidatas = [
        (material, questao)
        for material in (catalogo.obter(material_id) for material_id in materiais_ids)
        for questao in material.conteudo.questoes
        if (tipo == TIPO_AMBOS or questao.tipo == tipo)
        and (questoes_restritas is None or questao.id in questoes_restritas)
    ]
    # "Refazer as que errei" não passa pelo filtro do Leitner: as questões acabaram de ser respondidas
    # e só venceriam amanhã.
    if modo == MODO_LEITNER and questoes_restritas is None:
        ids_candidatas = [questao.id for _, questao in candidatas]
        estados = {
            estado.questao_id: estado
            for estado in sessao_banco.exec(select(EstadoLeitner).where(col(EstadoLeitner.questao_id).in_(ids_candidatas)))
        }
        candidatas = [(material, questao) for material, questao in candidatas if questao_pendente(estados.get(questao.id), hoje)]

    if not candidatas:
        if modo == MODO_LEITNER:
            raise RequisicaoInvalida("Nenhuma questão para revisar hoje nos materiais escolhidos.")
        raise RequisicaoInvalida("Nenhuma questão encontrada com esses filtros.")

    sorteadas = embaralhar(candidatas, gerador)
    if quantidade is not None:
        sorteadas = sorteadas[:quantidade]

    itens = [
        {
            "questao_id": questao.id,
            "material_id": material.slug,
            "ordem_alternativas": (
                embaralhar([alternativa.id for alternativa in questao.alternativas], gerador)
                if isinstance(questao, QuestaoMultiplaEscolha)
                else None
            ),
        }
        for material, questao in sorteadas
    ]
    sessao = Sessao(modo=modo, materiais_ids=materiais_ids, itens=itens)
    sessao_banco.add(sessao)
    sessao_banco.commit()
    sessao_banco.refresh(sessao)
    return sessao


def obter_sessao(sessao_banco: Session, sessao_id: int) -> Sessao:
    sessao = sessao_banco.get(Sessao, sessao_id)
    if sessao is None:
        raise NaoEncontrado("Sessão não encontrada.")
    return sessao


def questoes_sem_gabarito(catalogo: CatalogoMateriais, sessao: Sessao) -> list[dict]:
    """Questões da sessão como vão para o navegador antes da resposta: sem gabarito e sem explicações."""
    questoes = []
    for item in sessao.itens:
        localizada = _localizar_item(catalogo, item)
        if localizada is not None:
            questoes.append(_descrever_questao(*localizada, item))
    return questoes


def responder(
    sessao_banco: Session,
    catalogo: CatalogoMateriais,
    sessao: Sessao,
    questao_id: str,
    resposta: int | bool,
    hoje: date,
) -> dict:
    item = next((item for item in sessao.itens if item["questao_id"] == questao_id), None)
    if item is None:
        raise NaoEncontrado("Essa questão não faz parte desta sessão.")
    localizada = _localizar_item(catalogo, item)
    if localizada is None:
        raise QuestaoIndisponivel("Essa questão não existe mais (o material foi reprocessado ou removido).")
    material, questao = localizada

    resposta_anterior = sessao_banco.exec(
        select(Resposta).where(Resposta.sessao_id == sessao.id, Resposta.questao_id == questao_id)
    ).first()
    if resposta_anterior is not None:
        return montar_correcao(material, questao, item, resposta_anterior.resposta_dada, resposta_anterior.acertou)

    if isinstance(questao, QuestaoMultiplaEscolha):
        ordem_alternativas = item["ordem_alternativas"]
        if isinstance(resposta, bool) or not isinstance(resposta, int) or not 0 <= resposta < len(ordem_alternativas):
            raise RequisicaoInvalida("Resposta inválida: informe a posição de uma das alternativas.")
        resposta_dada = ordem_alternativas[resposta]
        acertou = next(alternativa for alternativa in questao.alternativas if alternativa.id == resposta_dada).correta
    else:
        if not isinstance(resposta, bool):
            raise RequisicaoInvalida("Resposta inválida: informe verdadeiro ou falso.")
        resposta_dada = RESPOSTA_VERDADEIRO if resposta else RESPOSTA_FALSO
        acertou = resposta == questao.resposta_correta

    sessao_banco.add(
        Resposta(
            questao_id=questao.id,
            material_id=material.slug,
            topico_id=questao.topico_id,
            tipo=questao.tipo,
            resposta_dada=resposta_dada,
            acertou=acertou,
            modo=sessao.modo,
            sessao_id=sessao.id,
        )
    )
    atualizar_estado_leitner(sessao_banco, questao.id, material.slug, acertou, hoje)
    sessao_banco.commit()
    return montar_correcao(material, questao, item, resposta_dada, acertou)


def montar_correcao(material: MaterialCarregado, questao: Questao, item: dict, resposta_dada: str, acertou: bool) -> dict:
    correcao = _descrever_questao(material, questao, item)
    correcao["acertou"] = acertou
    if isinstance(questao, QuestaoMultiplaEscolha):
        alternativas_por_id = {alternativa.id: alternativa for alternativa in questao.alternativas}
        correcao["alternativas"] = []
        for posicao, alternativa_id in enumerate(item["ordem_alternativas"]):
            alternativa = alternativas_por_id[alternativa_id]
            correcao["alternativas"].append(
                {
                    "posicao": posicao,
                    "texto": alternativa.texto,
                    "correta": alternativa.correta,
                    "escolhida": alternativa_id == resposta_dada,
                    "explicacao": alternativa.explicacao,
                }
            )
            if alternativa.correta:
                correcao["posicao_correta"] = posicao
            if alternativa_id == resposta_dada:
                correcao["posicao_escolhida"] = posicao
    else:
        correcao["resposta_dada"] = resposta_dada == RESPOSTA_VERDADEIRO
        correcao["resposta_correta"] = questao.resposta_correta
        correcao["explicacao"] = questao.explicacao
        correcao["versao_corrigida"] = None if questao.resposta_correta else questao.versao_corrigida
    return correcao


def resultado_da_sessao(sessao_banco: Session, catalogo: CatalogoMateriais, sessao: Sessao) -> dict:
    itens_por_questao = {item["questao_id"]: item for item in sessao.itens}
    respostas = sessao_banco.exec(
        select(Resposta).where(Resposta.sessao_id == sessao.id).order_by(col(Resposta.id))
    ).all()
    total_acertos = sum(resposta.acertou for resposta in respostas)
    erradas = []
    for resposta in respostas:
        localizada = _localizar_item(catalogo, itens_por_questao[resposta.questao_id])
        if not resposta.acertou and localizada is not None:
            erradas.append(montar_correcao(*localizada, itens_por_questao[resposta.questao_id], resposta.resposta_dada, False))
    return {
        "sessao_id": sessao.id,
        "modo": sessao.modo,
        "total_questoes": len(sessao.itens),
        "total_respondidas": len(respostas),
        "total_acertos": total_acertos,
        "total_erros": len(respostas) - total_acertos,
        "percentual_acerto": round(100 * total_acertos / len(respostas), 1) if respostas else 0.0,
        "erradas": erradas,
    }


def refazer_erradas(
    sessao_banco: Session, catalogo: CatalogoMateriais, sessao: Sessao, hoje: date, gerador: random.Random | None = None
) -> Sessao:
    respostas_erradas = sessao_banco.exec(
        select(Resposta).where(Resposta.sessao_id == sessao.id, col(Resposta.acertou).is_(False))
    ).all()
    erradas_disponiveis = [
        resposta for resposta in respostas_erradas if catalogo.localizar_questao(resposta.questao_id) is not None
    ]
    if not erradas_disponiveis:
        raise RequisicaoInvalida("Não há questões erradas para refazer nesta sessão.")
    return montar_sessao(
        sessao_banco,
        catalogo,
        materiais_ids=[resposta.material_id for resposta in erradas_disponiveis],
        tipo=TIPO_AMBOS,
        quantidade=None,
        modo=sessao.modo,
        hoje=hoje,
        gerador=gerador,
        questoes_restritas={resposta.questao_id for resposta in erradas_disponiveis},
    )


def _localizar_item(catalogo: CatalogoMateriais, item: dict) -> tuple[MaterialCarregado, Questao] | None:
    material = catalogo.obter(item["material_id"])
    if material is None:
        return None
    questao = material.questoes_por_id.get(item["questao_id"])
    if questao is None:
        return None
    # Se o material foi reprocessado e uma alternativa mudou, a ordem guardada na sessão não vale mais.
    if isinstance(questao, QuestaoMultiplaEscolha) and sorted(item["ordem_alternativas"] or []) != sorted(
        alternativa.id for alternativa in questao.alternativas
    ):
        return None
    return material, questao


def _descrever_questao(material: MaterialCarregado, questao: Questao, item: dict) -> dict:
    topico = material.topicos_por_id[questao.topico_id]
    descricao = {
        "questao_id": questao.id,
        "tipo": questao.tipo,
        "material_id": material.slug,
        "material_titulo": material.titulo,
        "topico_id": topico.id,
        "topico_nome": topico.nome,
        "paginas_referencia": questao.paginas_referencia,
    }
    if isinstance(questao, QuestaoMultiplaEscolha):
        alternativas_por_id = {alternativa.id: alternativa for alternativa in questao.alternativas}
        descricao["enunciado"] = questao.enunciado
        descricao["alternativas"] = [
            {"posicao": posicao, "texto": alternativas_por_id[alternativa_id].texto}
            for posicao, alternativa_id in enumerate(item["ordem_alternativas"])
        ]
    else:
        descricao["afirmacao"] = questao.afirmacao
    return descricao
