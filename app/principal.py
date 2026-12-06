import random

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Engine

from app.api import rotas_api
from app.banco import criar_motor
from app.materiais import CatalogoMateriais
from app.sessoes import ErroDeSessao


def criar_app(
    catalogo: CatalogoMateriais | None = None,
    motor: Engine | None = None,
    gerador: random.Random | None = None,
) -> FastAPI:
    app = FastAPI(title="GRAVA")
    app.state.catalogo = catalogo if catalogo is not None else CatalogoMateriais()
    app.state.motor = motor if motor is not None else criar_motor()
    app.state.gerador = gerador
    app.include_router(rotas_api)

    @app.exception_handler(ErroDeSessao)
    def tratar_erro_de_sessao(_request: Request, erro: ErroDeSessao) -> JSONResponse:
        return JSONResponse(status_code=erro.codigo_http, content={"detail": erro.mensagem})

    return app
