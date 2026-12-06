from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime

from sqlmodel import Session, col, delete, select

from app.banco import EstadoLeitner, Resposta, Sessao
from app.materiais import CatalogoMateriais, MaterialCarregado, texto_da_questao
from validador.modelos import Questao

LIMITE_QUESTOES_MAIS_ERRADAS = 10


@dataclass
class Contagem:
    total: int = 0
    acertos: int = 0

    def registrar(self, acertou: bool) -> None:
        self.total += 1
        self.acertos += acertou

    @property
    def erros(self) -> int:
        return self.total - self.acertos

    @property
    def percentual(self) -> float | None:
        return round(100 * self.acertos / self.total, 1) if self.total else None

    def como_dict(self) -> dict:
        return {"total_respostas": self.total, "acertos": self.acertos, "erros": self.erros, "percentual_acerto": self.percentual}


def _respostas_de_questoes_existentes(
    sessao_banco: Session, catalogo: CatalogoMateriais
) -> list[tuple[Resposta, MaterialCarregado, Questao]]:
    """Respostas cujas questões ainda existem; o histórico de questões removidas fica no banco, mas não conta."""
    respostas_validas = []
    for resposta in sessao_banco.exec(select(Resposta).order_by(col(Resposta.id))):
        material = catalogo.obter(resposta.material_id)
        questao = material.questoes_por_id.get(resposta.questao_id) if material else None
        if questao is not None:
            respostas_validas.append((resposta, material, questao))
    return respostas_validas


def resumo_por_material(sessao_banco: Session, catalogo: CatalogoMateriais) -> dict[str, dict]:
    contagens: dict[str, Contagem] = defaultdict(Contagem)
    ultima_resposta: dict[str, datetime] = {}
    for resposta, material, _ in _respostas_de_questoes_existentes(sessao_banco, catalogo):
        contagens[material.slug].registrar(resposta.acertou)
        ultima_resposta[material.slug] = max(resposta.respondida_em, ultima_resposta.get(material.slug, resposta.respondida_em))
    return {
        slug: {
            **contagens[slug].como_dict(),
            "ultima_vez": ultima_resposta[slug].date().isoformat() if slug in ultima_resposta else None,
        }
        for slug in catalogo.validos
    }


def calcular_estatisticas(sessao_banco: Session, catalogo: CatalogoMateriais) -> dict:
    respostas = _respostas_de_questoes_existentes(sessao_banco, catalogo)
    geral = Contagem()
    por_topico: dict[tuple[str, str], Contagem] = defaultdict(Contagem)
    por_questao: dict[str, Contagem] = defaultdict(Contagem)
    por_dia: dict[date, Contagem] = defaultdict(Contagem)
    questoes_respondidas: dict[str, tuple[MaterialCarregado, Questao]] = {}

    for resposta, material, questao in respostas:
        geral.registrar(resposta.acertou)
        por_topico[(material.slug, questao.topico_id)].registrar(resposta.acertou)
        por_questao[questao.id].registrar(resposta.acertou)
        por_dia[resposta.respondida_em.date()].registrar(resposta.acertou)
        questoes_respondidas[questao.id] = (material, questao)

    resumo_materiais = resumo_por_material(sessao_banco, catalogo)
    estatisticas_materiais = [
        {"material_id": material.slug, "titulo": material.titulo, "eh_exemplo": material.eh_exemplo, **resumo_materiais[material.slug]}
        for material in catalogo.validos.values()
    ]

    estatisticas_topicos = []
    for (material_id, topico_id), contagem in por_topico.items():
        material = catalogo.obter(material_id)
        topico = material.topicos_por_id.get(topico_id)
        estatisticas_topicos.append(
            {
                "material_id": material_id,
                "material_titulo": material.titulo,
                "topico_id": topico_id,
                "topico_nome": topico.nome if topico else topico_id,
                **contagem.como_dict(),
            }
        )
    estatisticas_topicos.sort(key=lambda item: (item["percentual_acerto"], -item["erros"], item["topico_nome"]))

    questoes_mais_erradas = []
    for questao_id, contagem in por_questao.items():
        if not contagem.erros:
            continue
        material, questao = questoes_respondidas[questao_id]
        questoes_mais_erradas.append(
            {
                "questao_id": questao_id,
                "material_id": material.slug,
                "material_titulo": material.titulo,
                "topico_id": questao.topico_id,
                "topico_nome": material.topicos_por_id[questao.topico_id].nome,
                "texto": texto_da_questao(questao),
                **contagem.como_dict(),
            }
        )
    questoes_mais_erradas.sort(key=lambda item: (-item["erros"], item["percentual_acerto"], item["questao_id"]))

    return {
        "geral": geral.como_dict(),
        "por_material": estatisticas_materiais,
        "por_topico": estatisticas_topicos,
        "questoes_mais_erradas": questoes_mais_erradas[:LIMITE_QUESTOES_MAIS_ERRADAS],
        "por_dia": [{"dia": dia.isoformat(), **por_dia[dia].como_dict()} for dia in sorted(por_dia)],
    }


def zerar_historico(sessao_banco: Session, material_id: str | None = None) -> int:
    """Apaga respostas e estado do Leitner (de um material ou de todos) e devolve quantas respostas saíram."""
    filtro_respostas = select(Resposta)
    if material_id is not None:
        filtro_respostas = filtro_respostas.where(Resposta.material_id == material_id)
    total_apagadas = len(sessao_banco.exec(filtro_respostas).all())

    if material_id is None:
        sessao_banco.exec(delete(Resposta))
        sessao_banco.exec(delete(EstadoLeitner))
        sessao_banco.exec(delete(Sessao))
    else:
        sessao_banco.exec(delete(Resposta).where(col(Resposta.material_id) == material_id))
        sessao_banco.exec(delete(EstadoLeitner).where(col(EstadoLeitner.material_id) == material_id))
    sessao_banco.commit()
    return total_apagadas
