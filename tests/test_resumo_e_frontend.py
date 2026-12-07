import re

import pytest

from app.principal import PASTA_ESTATICO
from tests.fabrica_materiais import SLUG_PADRAO

RESUMO_DE_TESTE = """# Material de Teste

Introdução com [link externo](https://exemplo.org) e [link perigoso](javascript:alert(1)).

<script>alert("x")</script>
<p onclick="roubar()">Parágrafo com evento</p>
<img src="x" onerror="alert(1)">

## Tópico principal {#t01}

Texto do tópico principal.

### Detalhe do tópico

| Coluna | Valor |
|:------:|------:|
| A | 1 |

## Tópico secundário

Texto do tópico secundário com `código`.

## Glossário

- **Termo**: definição.

## Pontos-chave para revisar

- Ponto principal.
"""


@pytest.fixture
def resumo(ambiente):
    caminho_resumo = ambiente.pastas["materiais"] / SLUG_PADRAO / "resumo.md"
    caminho_resumo.write_text(RESUMO_DE_TESTE, encoding="utf-8")
    retorno = ambiente.cliente.get(f"/api/materiais/{SLUG_PADRAO}/resumo")
    assert retorno.status_code == 200
    return retorno.json()


def test_resumo_renderizado_com_ancoras(resumo):
    assert resumo["titulo"] == "Material de Teste"
    assert '<h2 id="t01">Tópico principal</h2>' in resumo["html"]
    assert '<h2 id="topico-secundario">' in resumo["html"]
    assert "<table>" in resumo["html"] and "<code>código</code>" in resumo["html"]


def test_sumario_tem_niveis_dois_e_tres(resumo):
    assert [(item["nivel"], item["texto"], item["ancora"]) for item in resumo["sumario"]] == [
        (2, "Tópico principal", "t01"),
        (3, "Detalhe do tópico", "detalhe-do-topico"),
        (2, "Tópico secundário", "topico-secundario"),
        (2, "Glossário", "glossario"),
        (2, "Pontos-chave para revisar", "pontos-chave-para-revisar"),
    ]


def test_ancoras_dos_topicos_por_id_e_por_nome(resumo):
    assert resumo["ancoras_topicos"] == {"t01": "t01", "t02": "topico-secundario", "t03": None}


def test_html_do_resumo_e_sanitizado(resumo):
    html = resumo["html"]
    assert "<script" not in html and "alert(\"x\")" not in html
    assert "onclick" not in html and "onerror" not in html and "<img" not in html
    assert "javascript:" not in html
    assert 'href="https://exemplo.org"' in html
    assert "Parágrafo com evento" in html


def test_alinhamento_das_tabelas_e_mantido(resumo):
    assert re.search(r'<th style="text-align: ?center;?">Coluna</th>', resumo["html"])


def test_resumo_de_material_inexistente(ambiente):
    assert ambiente.cliente.get("/api/materiais/nao-existe/resumo").status_code == 404


def test_pagina_inicial_e_arquivos_estaticos(ambiente):
    pagina = ambiente.cliente.get("/")
    assert pagina.status_code == 200
    assert "<title>GRAVA</title>" in pagina.text
    assert "Gera Resumos, Avalia e Verifica o Aprendizado" in pagina.text
    for caminho in ("/estatico/js/app.js", "/estatico/css/estilos.css", "/estatico/js/telas/materiais.js"):
        assert ambiente.cliente.get(caminho).status_code == 200


def test_frontend_nao_depende_de_cdn_nem_de_recursos_externos():
    padrao_recurso_externo = re.compile(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//|@import\s+url\(\s*["']?https?:|fetch\(\s*["']https?:""")
    for arquivo in PASTA_ESTATICO.rglob("*"):
        if arquivo.suffix in {".html", ".css", ".js"}:
            assert not padrao_recurso_externo.search(arquivo.read_text(encoding="utf-8")), arquivo
