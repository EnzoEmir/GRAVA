import random
from collections.abc import Iterator
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlmodel import Session, select

from app import sessoes
from app.banco import MODO_ALEATORIO, Resposta, Sessao
from app.estatisticas import calcular_estatisticas, resumo_por_material, zerar_historico
from app.materiais import CatalogoMateriais, MaterialCarregado, texto_da_questao
from app.reportes import criar_reporte, listar_reportes
from app.resumo import renderizar_resumo

rotas_api = APIRouter(prefix="/api")


class PedidoSessao(BaseModel):
    materiais: list[str]
    tipo: Literal["ambos", "multipla_escolha", "verdadeiro_falso"] = "ambos"
    quantidade: int | None = Field(default=None, ge=1)
    modo: Literal["aleatorio", "leitner"] = MODO_ALEATORIO


class PedidoResposta(BaseModel):
    questao_id: str
    resposta: StrictBool | StrictInt


class PedidoReporte(BaseModel):
    questao_id: str
    comentario: str = Field(default="", max_length=2000)


class PedidoZerarHistorico(BaseModel):
    confirmar: bool
    material_id: str | None = None


def obter_sessao_banco(request: Request) -> Iterator[Session]:
    with Session(request.app.state.motor) as sessao_banco:
        yield sessao_banco


def obter_catalogo(request: Request) -> CatalogoMateriais:
    return request.app.state.catalogo


def obter_gerador(request: Request) -> random.Random | None:
    return request.app.state.gerador


def obter_hoje() -> date:
    return date.today()


def descrever_material(material: MaterialCarregado, progresso: dict) -> dict:
    questoes = material.conteudo.questoes
    total_multipla_escolha = sum(questao.tipo == "multipla_escolha" for questao in questoes)
    return {
        "id": material.slug,
        "titulo": material.titulo,
        "origem": material.origem,
        "eh_exemplo": material.eh_exemplo,
        "total_questoes": len(questoes),
        "total_multipla_escolha": total_multipla_escolha,
        "total_verdadeiro_falso": len(questoes) - total_multipla_escolha,
        "total_topicos": len(material.conteudo.topicos),
        "avisos": material.avisos,
        "percentual_acerto": progresso["percentual_acerto"],
        "total_respostas": progresso["total_respostas"],
        "ultima_vez": progresso["ultima_vez"],
    }


def listar_materiais(sessao_banco: Session, catalogo: CatalogoMateriais) -> dict:
    progresso_por_material = resumo_por_material(sessao_banco, catalogo)
    return {
        "materiais": [
            descrever_material(material, progresso_por_material[material.slug]) for material in catalogo.validos.values()
        ],
        "invalidos": [
            {"id": invalido.slug, "origem": invalido.origem, "erros": invalido.erros} for invalido in catalogo.invalidos
        ],
    }


def descrever_sessao(sessao_banco: Session, catalogo: CatalogoMateriais, sessao: Sessao) -> dict:
    questoes = sessoes.questoes_sem_gabarito(catalogo, sessao)
    respondidas = sessao_banco.exec(select(Resposta.questao_id).where(Resposta.sessao_id == sessao.id)).all()
    return {
        "sessao_id": sessao.id,
        "modo": sessao.modo,
        "total": len(questoes),
        "questoes": questoes,
        "respondidas": list(respondidas),
    }


@rotas_api.get("/materiais")
def rota_listar_materiais(
    sessao_banco: Session = Depends(obter_sessao_banco), catalogo: CatalogoMateriais = Depends(obter_catalogo)
) -> dict:
    return listar_materiais(sessao_banco, catalogo)


@rotas_api.post("/materiais/recarregar")
def rota_recarregar_materiais(
    sessao_banco: Session = Depends(obter_sessao_banco), catalogo: CatalogoMateriais = Depends(obter_catalogo)
) -> dict:
    catalogo.recarregar()
    return listar_materiais(sessao_banco, catalogo)


@rotas_api.get("/materiais/{material_id}/resumo")
def rota_resumo(material_id: str, catalogo: CatalogoMateriais = Depends(obter_catalogo)) -> dict:
    material = catalogo.obter(material_id)
    if material is None:
        raise HTTPException(status_code=404, detail="Material não encontrado.")
    return renderizar_resumo(material)


@rotas_api.post("/sessoes", status_code=201)
def rota_criar_sessao(
    pedido: PedidoSessao,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
    gerador: random.Random | None = Depends(obter_gerador),
    hoje: date = Depends(obter_hoje),
) -> dict:
    sessao = sessoes.montar_sessao(
        sessao_banco, catalogo, pedido.materiais, pedido.tipo, pedido.quantidade, pedido.modo, hoje, gerador
    )
    return descrever_sessao(sessao_banco, catalogo, sessao)


@rotas_api.get("/sessoes/{sessao_id}")
def rota_obter_sessao(
    sessao_id: int,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
) -> dict:
    return descrever_sessao(sessao_banco, catalogo, sessoes.obter_sessao(sessao_banco, sessao_id))


@rotas_api.post("/sessoes/{sessao_id}/respostas")
def rota_responder(
    sessao_id: int,
    pedido: PedidoResposta,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
    hoje: date = Depends(obter_hoje),
) -> dict:
    sessao = sessoes.obter_sessao(sessao_banco, sessao_id)
    return sessoes.responder(sessao_banco, catalogo, sessao, pedido.questao_id, pedido.resposta, hoje)


@rotas_api.get("/sessoes/{sessao_id}/resultado")
def rota_resultado(
    sessao_id: int,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
) -> dict:
    return sessoes.resultado_da_sessao(sessao_banco, catalogo, sessoes.obter_sessao(sessao_banco, sessao_id))


@rotas_api.post("/sessoes/{sessao_id}/refazer-erradas", status_code=201)
def rota_refazer_erradas(
    sessao_id: int,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
    gerador: random.Random | None = Depends(obter_gerador),
    hoje: date = Depends(obter_hoje),
) -> dict:
    sessao_original = sessoes.obter_sessao(sessao_banco, sessao_id)
    nova_sessao = sessoes.refazer_erradas(sessao_banco, catalogo, sessao_original, hoje, gerador)
    return descrever_sessao(sessao_banco, catalogo, nova_sessao)


@rotas_api.get("/estatisticas")
def rota_estatisticas(
    sessao_banco: Session = Depends(obter_sessao_banco), catalogo: CatalogoMateriais = Depends(obter_catalogo)
) -> dict:
    return calcular_estatisticas(sessao_banco, catalogo)


@rotas_api.post("/historico/zerar")
def rota_zerar_historico(pedido: PedidoZerarHistorico, sessao_banco: Session = Depends(obter_sessao_banco)) -> dict:
    if not pedido.confirmar:
        raise HTTPException(status_code=422, detail="Confirme para zerar o histórico.")
    return {"respostas_apagadas": zerar_historico(sessao_banco, pedido.material_id)}


@rotas_api.post("/reportes", status_code=201)
def rota_criar_reporte(
    pedido: PedidoReporte,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
) -> dict:
    localizada = catalogo.localizar_questao(pedido.questao_id)
    if localizada is None:
        raise HTTPException(status_code=404, detail="Questão não encontrada.")
    material, _ = localizada
    reporte = criar_reporte(sessao_banco, pedido.questao_id, material.slug, pedido.comentario)
    return {"id": reporte.id}


@rotas_api.get("/reportes")
def rota_listar_reportes(
    incluir_resolvidos: bool = False,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
) -> dict:
    reportes = []
    for reporte in listar_reportes(sessao_banco, incluir_resolvidos=incluir_resolvidos):
        localizada = catalogo.localizar_questao(reporte.questao_id)
        descricao = reporte.model_dump(mode="json")
        descricao["material_titulo"] = localizada[0].titulo if localizada else reporte.material_id
        descricao["questao_texto"] = texto_da_questao(localizada[1]) if localizada else None
        reportes.append(descricao)
    return {"reportes": reportes}
