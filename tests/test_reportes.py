from pathlib import Path

import pytest

from app import reportes
from tests.conftest import SLUG_OUTRO_MATERIAL
from tests.fabrica_materiais import SLUG_PADRAO


def reportar(ambiente, questao_id, comentario=""):
    return ambiente.cliente.post("/api/reportes", json={"questao_id": questao_id, "comentario": comentario})


def rodar_cli(ambiente, *argumentos):
    caminho_banco = Path(ambiente.motor.url.database)
    return reportes.main(["--banco", str(caminho_banco), *argumentos])


@pytest.fixture
def ambiente_com_reportes(ambiente):
    reportar(ambiente, f"{SLUG_PADRAO}-q002", "O gabarito parece trocado com a alternativa sobre camadas.")
    reportar(ambiente, f"{SLUG_PADRAO}-q008")
    reportar(ambiente, f"{SLUG_OUTRO_MATERIAL}-q001", "Explicação confusa.")
    return ambiente


def test_reportar_questao(ambiente):
    retorno = reportar(ambiente, f"{SLUG_PADRAO}-q002", "  Gabarito errado  ")
    assert retorno.status_code == 201
    lista = ambiente.cliente.get("/api/reportes").json()["reportes"]
    assert len(lista) == 1
    assert lista[0]["questao_id"] == f"{SLUG_PADRAO}-q002"
    assert lista[0]["material_id"] == SLUG_PADRAO
    assert lista[0]["material_titulo"] == "Material de Teste"
    assert lista[0]["questao_texto"] == "Enunciado da questão 2?"
    assert lista[0]["comentario"] == "Gabarito errado"
    assert lista[0]["resolvido"] is False


def test_reportar_sem_comentario(ambiente):
    assert reportar(ambiente, f"{SLUG_PADRAO}-q008").status_code == 201


def test_reportar_questao_inexistente(ambiente):
    assert reportar(ambiente, "nao-existe-q001").status_code == 404


def test_comentario_muito_longo(ambiente):
    assert reportar(ambiente, f"{SLUG_PADRAO}-q002", "x" * 2001).status_code == 422


def test_cli_lista_reportes_pendentes_de_um_material(ambiente_com_reportes, capsys):
    assert rodar_cli(ambiente_com_reportes, "listar", SLUG_PADRAO) == 0
    saida = capsys.readouterr().out
    assert f"Reportes pendentes de {SLUG_PADRAO}: 2" in saida
    assert f"questão {SLUG_PADRAO}-q002" in saida
    assert "O gabarito parece trocado" in saida
    assert "(sem comentário)" in saida
    assert SLUG_OUTRO_MATERIAL not in saida


def test_cli_lista_todos_os_materiais(ambiente_com_reportes, capsys):
    rodar_cli(ambiente_com_reportes, "listar")
    assert "Reportes pendentes: 3" in capsys.readouterr().out


def test_cli_resolver_marca_e_some_da_lista_de_pendentes(ambiente_com_reportes, capsys):
    reporte_id = ambiente_com_reportes.cliente.get("/api/reportes").json()["reportes"][0]["id"]
    assert rodar_cli(ambiente_com_reportes, "resolver", str(reporte_id), "--nota", "Gabarito corrigido.") == 0
    assert f"Reporte #{reporte_id} marcado como resolvido." in capsys.readouterr().out

    pendentes = ambiente_com_reportes.cliente.get("/api/reportes").json()["reportes"]
    assert reporte_id not in {reporte["id"] for reporte in pendentes}
    todos = ambiente_com_reportes.cliente.get("/api/reportes", params={"incluir_resolvidos": True}).json()["reportes"]
    resolvido = next(reporte for reporte in todos if reporte["id"] == reporte_id)
    assert resolvido["resolvido"] is True
    assert resolvido["nota_resolucao"] == "Gabarito corrigido."
    assert resolvido["resolvido_em"] is not None

    rodar_cli(ambiente_com_reportes, "listar", SLUG_PADRAO, "--todos")
    saida = capsys.readouterr().out
    assert "resolvido em" in saida and "Resolução: Gabarito corrigido." in saida


def test_cli_resolver_varios_e_repetido(ambiente_com_reportes, capsys):
    assert rodar_cli(ambiente_com_reportes, "resolver", "1", "2") == 0
    assert rodar_cli(ambiente_com_reportes, "resolver", "1") == 0
    assert "Reporte #1 já estava resolvido." in capsys.readouterr().out


def test_cli_resolver_inexistente(ambiente_com_reportes, capsys):
    assert rodar_cli(ambiente_com_reportes, "resolver", "999") == 1
    assert "não encontrado" in capsys.readouterr().out


def test_cli_sem_reportes(ambiente, capsys):
    rodar_cli(ambiente, "listar", SLUG_PADRAO)
    assert f"Nenhum reporte pendente de {SLUG_PADRAO}." in capsys.readouterr().out
