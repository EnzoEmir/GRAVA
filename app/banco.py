"""Banco SQLite que guarda só o progresso; as questões e os resumos ficam nos arquivos de materiais/."""

from datetime import date, datetime
from pathlib import Path

from pydantic import NaiveDatetime
from sqlalchemy import JSON, Column
from sqlalchemy.engine import Engine
from sqlmodel import Field, SQLModel, create_engine

from validador.caminhos import PASTA_RAIZ

CAMINHO_BANCO_PADRAO = PASTA_RAIZ / "dados" / "progresso.db"
MODO_ALEATORIO = "aleatorio"
MODO_LEITNER = "leitner"


def agora() -> datetime:
    # Hora local sem fuso: o app é de uso local, e "hoje" para o Leitner e as estatísticas é o dia do usuário.
    return datetime.now().replace(microsecond=0)


class Sessao(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    modo: str
    criada_em: NaiveDatetime = Field(default_factory=agora)
    materiais_ids: list[str] = Field(sa_column=Column(JSON, nullable=False))
    # Ordem das questões e, na múltipla escolha, a ordem embaralhada das alternativas. O navegador só
    # conhece a posição de cada alternativa, então nem o ID original dela chega antes da resposta.
    itens: list[dict] = Field(sa_column=Column(JSON, nullable=False))


class Resposta(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    questao_id: str = Field(index=True)
    material_id: str = Field(index=True)
    topico_id: str
    tipo: str
    resposta_dada: str
    acertou: bool
    modo: str
    sessao_id: int | None = Field(default=None, foreign_key="sessao.id", index=True)
    respondida_em: NaiveDatetime = Field(default_factory=agora, index=True)


class EstadoLeitner(SQLModel, table=True):
    questao_id: str = Field(primary_key=True)
    material_id: str = Field(index=True)
    caixa: int
    proxima_revisao: date
    atualizado_em: NaiveDatetime = Field(default_factory=agora)


class Reporte(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    questao_id: str = Field(index=True)
    material_id: str = Field(index=True)
    comentario: str = ""
    criado_em: NaiveDatetime = Field(default_factory=agora)
    resolvido: bool = False
    resolvido_em: NaiveDatetime | None = None
    nota_resolucao: str | None = None


def criar_motor(caminho_banco: Path = CAMINHO_BANCO_PADRAO) -> Engine:
    caminho_banco.parent.mkdir(parents=True, exist_ok=True)
    motor = create_engine(f"sqlite:///{caminho_banco}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(motor)
    return motor
