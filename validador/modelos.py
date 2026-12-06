from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints

PADRAO_ID_TOPICO = r"^t\d{2,}$"
TIPOS_QUESTAO = ("multipla_escolha", "verdadeiro_falso")
IMPORTANCIAS_TOPICO = ("alta", "media", "baixa")

TextoNaoVazio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
NumeroPagina = Annotated[int, Field(ge=1)]
ListaPaginas = Annotated[list[NumeroPagina], Field(min_length=1)]


class ModeloEstrito(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Material(ModeloEstrito):
    id: TextoNaoVazio
    titulo: TextoNaoVazio
    arquivo_original: TextoNaoVazio
    idioma_original: TextoNaoVazio
    total_paginas: Annotated[int, Field(ge=1)]
    processado_em: date


class Topico(ModeloEstrito):
    id: Annotated[str, StringConstraints(pattern=PADRAO_ID_TOPICO)]
    nome: TextoNaoVazio
    importancia: Literal["alta", "media", "baixa"]
    paginas: ListaPaginas
    motivo_sem_questao: TextoNaoVazio | None = None


class Alternativa(ModeloEstrito):
    id: TextoNaoVazio
    texto: TextoNaoVazio
    correta: StrictBool
    explicacao: TextoNaoVazio


class QuestaoBase(ModeloEstrito):
    id: TextoNaoVazio
    topico_id: TextoNaoVazio
    paginas_referencia: ListaPaginas


class QuestaoMultiplaEscolha(QuestaoBase):
    tipo: Literal["multipla_escolha"]
    enunciado: TextoNaoVazio
    alternativas: list[Alternativa]


class QuestaoVerdadeiroFalso(QuestaoBase):
    tipo: Literal["verdadeiro_falso"]
    afirmacao: TextoNaoVazio
    resposta_correta: StrictBool
    explicacao: TextoNaoVazio
    versao_corrigida: TextoNaoVazio | None = None


Questao = Annotated[QuestaoMultiplaEscolha | QuestaoVerdadeiroFalso, Field(discriminator="tipo")]


class ArquivoQuestoes(ModeloEstrito):
    versao_schema: Literal[1]
    material: Material
    topicos: Annotated[list[Topico], Field(min_length=1)]
    questoes: list[Questao]
