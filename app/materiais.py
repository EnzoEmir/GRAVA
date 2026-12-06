from dataclasses import dataclass, field
from pathlib import Path

from validador.caminhos import PASTA_EXEMPLOS, PASTA_MATERIAIS, listar_pastas_de_materiais
from validador.material import validar_material
from validador.modelos import ArquivoQuestoes, Questao, QuestaoMultiplaEscolha, Topico

ORIGEM_MATERIAIS = "materiais"
ORIGEM_EXEMPLOS = "exemplos"


def texto_da_questao(questao: Questao) -> str:
    return questao.enunciado if isinstance(questao, QuestaoMultiplaEscolha) else questao.afirmacao


@dataclass
class MaterialCarregado:
    conteudo: ArquivoQuestoes
    pasta: Path
    origem: str
    avisos: list[str]
    questoes_por_id: dict[str, Questao] = field(init=False)
    topicos_por_id: dict[str, Topico] = field(init=False)

    def __post_init__(self) -> None:
        self.questoes_por_id = {questao.id: questao for questao in self.conteudo.questoes}
        self.topicos_por_id = {topico.id: topico for topico in self.conteudo.topicos}

    @property
    def slug(self) -> str:
        return self.conteudo.material.id

    @property
    def titulo(self) -> str:
        return self.conteudo.material.titulo

    @property
    def eh_exemplo(self) -> bool:
        return self.origem == ORIGEM_EXEMPLOS


@dataclass
class MaterialInvalido:
    slug: str
    pasta: Path
    origem: str
    erros: list[str]


class CatalogoMateriais:
    """Materiais lidos do disco. Os de materiais/ têm prioridade sobre exemplos/ quando o slug se repete."""

    def __init__(self, pastas_por_origem: dict[str, Path] | None = None) -> None:
        self.pastas_por_origem = pastas_por_origem or {
            ORIGEM_MATERIAIS: PASTA_MATERIAIS,
            ORIGEM_EXEMPLOS: PASTA_EXEMPLOS,
        }
        self.validos: dict[str, MaterialCarregado] = {}
        self.invalidos: list[MaterialInvalido] = []
        self.recarregar()

    def recarregar(self) -> None:
        validos: dict[str, MaterialCarregado] = {}
        invalidos: list[MaterialInvalido] = []
        for origem, pasta_base in self.pastas_por_origem.items():
            for pasta_material in listar_pastas_de_materiais(pasta_base):
                slug = pasta_material.name
                if slug in validos:
                    invalidos.append(
                        MaterialInvalido(
                            slug, pasta_material, origem, [f"Já existe outro material com o slug '{slug}' em {validos[slug].origem}/."]
                        )
                    )
                    continue
                conteudo, resultado = validar_material(pasta_material)
                if conteudo is None:
                    invalidos.append(MaterialInvalido(slug, pasta_material, origem, resultado.erros))
                else:
                    validos[slug] = MaterialCarregado(conteudo, pasta_material, origem, resultado.avisos)
        self.validos, self.invalidos = validos, invalidos

    def obter(self, slug: str) -> MaterialCarregado | None:
        return self.validos.get(slug)

    def localizar_questao(self, questao_id: str) -> tuple[MaterialCarregado, Questao] | None:
        for material in self.validos.values():
            questao = material.questoes_por_id.get(questao_id)
            if questao is not None:
                return material, questao
        return None
