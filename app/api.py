import random
from collections.abc import Iterator
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlmodel import Session

from app import sessoes
from app.banco import MODO_ALEATORIO, Sessao
from app.materiais import CatalogoMateriais, MaterialCarregado

rotas_api = APIRouter(prefix="/api")


class PedidoSessao(BaseModel):
    materiais: list[str]
    tipo: Literal["ambos", "multipla_escolha", "verdadeiro_falso"] = "ambos"
    quantidade: int | None = Field(default=None, ge=1)
    modo: Literal["aleatorio", "leitner"] = MODO_ALEATORIO


class PedidoResposta(BaseModel):
    questao_id: str
    resposta: StrictBool | StrictInt


def obter_sessao_banco(request: Request) -> Iterator[Session]:
    with Session(request.app.state.motor) as sessao_banco:
        yield sessao_banco


def obter_catalogo(request: Request) -> CatalogoMateriais:
    return request.app.state.catalogo


def obter_gerador(request: Request) -> random.Random | None:
    return request.app.state.gerador


def obter_hoje() -> date:
    return date.today()


def descrever_material(material: MaterialCarregado) -> dict:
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
    }


def listar_materiais(catalogo: CatalogoMateriais) -> dict:
    return {
        "materiais": [descrever_material(material) for material in catalogo.validos.values()],
        "invalidos": [
            {"id": invalido.slug, "origem": invalido.origem, "erros": invalido.erros} for invalido in catalogo.invalidos
        ],
    }


def descrever_sessao(catalogo: CatalogoMateriais, sessao: Sessao) -> dict:
    questoes = sessoes.questoes_sem_gabarito(catalogo, sessao)
    return {"sessao_id": sessao.id, "modo": sessao.modo, "total": len(questoes), "questoes": questoes}


@rotas_api.get("/materiais")
def rota_listar_materiais(catalogo: CatalogoMateriais = Depends(obter_catalogo)) -> dict:
    return listar_materiais(catalogo)


@rotas_api.post("/materiais/recarregar")
def rota_recarregar_materiais(catalogo: CatalogoMateriais = Depends(obter_catalogo)) -> dict:
    catalogo.recarregar()
    return listar_materiais(catalogo)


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
    return descrever_sessao(catalogo, sessao)


@rotas_api.get("/sessoes/{sessao_id}")
def rota_obter_sessao(
    sessao_id: int,
    sessao_banco: Session = Depends(obter_sessao_banco),
    catalogo: CatalogoMateriais = Depends(obter_catalogo),
) -> dict:
    return descrever_sessao(catalogo, sessoes.obter_sessao(sessao_banco, sessao_id))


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
    return descrever_sessao(catalogo, nova_sessao)
