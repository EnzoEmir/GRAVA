import pytest

from tests.fabrica_materiais import criar_dados_questoes, criar_pasta_material
from validador import __main__ as cli


@pytest.fixture
def pastas_base(tmp_path, monkeypatch):
    pasta_materiais = tmp_path / "materiais"
    pasta_exemplos = tmp_path / "exemplos"
    pasta_materiais.mkdir()
    pasta_exemplos.mkdir()
    monkeypatch.setattr(cli.caminhos, "PASTA_MATERIAIS", pasta_materiais)
    monkeypatch.setattr(cli.caminhos, "PASTA_EXEMPLOS", pasta_exemplos)
    return pasta_materiais, pasta_exemplos


def test_material_valido_retorna_zero(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path)
    assert cli.main([str(pasta)]) == 0
    assert "[OK] material-teste" in capsys.readouterr().out


def test_material_invalido_retorna_um_e_lista_erros(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path)
    (pasta / "resumo.md").unlink()
    assert cli.main([str(pasta)]) == 1
    saida = capsys.readouterr().out
    assert "[ERRO] material-teste" in saida
    assert "resumo.md não encontrado" in saida


def test_avisos_sao_mostrados_sem_reprovar(tmp_path, capsys):
    dados = criar_dados_questoes()
    dados["questoes"] = [questao for questao in dados["questoes"] if questao["topico_id"] != "t02"]
    dados["topicos"][1]["motivo_sem_questao"] = "As pp. 2 e 3 se contradizem sobre o termo."
    pasta = criar_pasta_material(tmp_path, dados)
    assert cli.main([str(pasta)]) == 0
    assert "[AVISO]" in capsys.readouterr().out


def test_todos_valida_materiais_e_exemplos(pastas_base, capsys):
    pasta_materiais, pasta_exemplos = pastas_base
    criar_pasta_material(pasta_materiais)
    criar_pasta_material(pasta_exemplos, criar_dados_questoes(slug="exemplo-teste"))
    (pasta_materiais / ".oculta").mkdir()
    assert cli.main(["--todos"]) == 0
    saida = capsys.readouterr().out
    assert "[OK] material-teste" in saida and "[OK] exemplo-teste" in saida
    assert "2 de 2" in saida


def test_todos_sem_materiais(pastas_base, capsys):
    assert cli.main(["--todos"]) == 0
    assert "Nenhum material encontrado" in capsys.readouterr().out


def test_sem_argumentos_mostra_erro_de_uso():
    with pytest.raises(SystemExit):
        cli.main([])


def test_antes_da_verificacao_ignora_o_verificacao_md(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path)
    (pasta / "verificacao.md").unlink()
    assert cli.main([str(pasta)]) == 1
    assert cli.main([str(pasta), "--antes-da-verificacao"]) == 0
    assert "não foi conferida" in capsys.readouterr().out


def test_antes_da_verificacao_continua_conferindo_o_formato(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path)
    (pasta / "verificacao.md").unlink()
    (pasta / "cobertura.md").unlink()
    assert cli.main([str(pasta), "--antes-da-verificacao"]) == 1
    assert "cobertura.md não encontrado" in capsys.readouterr().out
