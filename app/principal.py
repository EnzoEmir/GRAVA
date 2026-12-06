import random
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.engine import Engine

from app.api import rotas_api
from app.banco import criar_motor
from app.materiais import CatalogoMateriais
from app.sessoes import ErroDeSessao

PASTA_ESTATICO = Path(__file__).resolve().parent / "estatico"


def criar_app(
    catalogo: CatalogoMateriais | None = None,
    motor: Engine | None = None,
    gerador: random.Random | None = None,
) -> FastAPI:
    app = FastAPI(title="GRAVA", docs_url=None, redoc_url=None)
    app.state.catalogo = catalogo if catalogo is not None else CatalogoMateriais()
    app.state.motor = motor if motor is not None else criar_motor()
    app.state.gerador = gerador
    app.include_router(rotas_api)
    app.mount("/estatico", StaticFiles(directory=PASTA_ESTATICO), name="estatico")

    @app.get("/", include_in_schema=False)
    def pagina_inicial() -> FileResponse:
        return FileResponse(PASTA_ESTATICO / "index.html")

    @app.exception_handler(ErroDeSessao)
    def tratar_erro_de_sessao(_request: Request, erro: ErroDeSessao) -> JSONResponse:
        return JSONResponse(status_code=erro.codigo_http, content={"detail": erro.mensagem})

    return app
