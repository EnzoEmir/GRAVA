from dataclasses import dataclass
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api import obter_hoje
from app.banco import criar_motor
from app.materiais import ORIGEM_EXEMPLOS, ORIGEM_MATERIAIS, CatalogoMateriais
from app.principal import criar_app
from tests.fabrica_materiais import criar_dados_questoes, criar_pasta_material

SLUG_OUTRO_MATERIAL = "outro-material"
SLUG_EXEMPLO = "exemplo-teste"


@dataclass
class AmbienteApp:
    cliente: TestClient
    catalogo: CatalogoMateriais
    motor: object
    pastas: dict
    datas: dict

    def mudar_hoje(self, nova_data: date) -> None:
        self.datas["hoje"] = nova_data


@pytest.fixture
def ambiente(tmp_path) -> AmbienteApp:
    """App com dois materiais (material-teste e outro-material) e um exemplo, banco e pastas temporários."""
    pastas = {ORIGEM_MATERIAIS: tmp_path / "materiais", ORIGEM_EXEMPLOS: tmp_path / "exemplos"}
    criar_pasta_material(pastas[ORIGEM_MATERIAIS])
    criar_pasta_material(pastas[ORIGEM_MATERIAIS], criar_dados_questoes(slug=SLUG_OUTRO_MATERIAL))
    criar_pasta_material(pastas[ORIGEM_EXEMPLOS], criar_dados_questoes(slug=SLUG_EXEMPLO))
    catalogo = CatalogoMateriais(pastas)
    motor = criar_motor(tmp_path / "dados" / "progresso.db")
    app = criar_app(catalogo=catalogo, motor=motor)
    datas = {"hoje": date(2026, 3, 10)}
    app.dependency_overrides[obter_hoje] = lambda: datas["hoje"]
    with TestClient(app) as cliente:
        yield AmbienteApp(cliente, catalogo, motor, pastas, datas)
