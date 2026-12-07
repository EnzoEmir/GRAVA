"""Testes de ponta a ponta: o app roda num servidor local de verdade e o Chromium é controlado pelo Playwright."""

import json
import re
import shutil
import socket
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import Page, expect

from app.banco import criar_motor
from app.materiais import ORIGEM_EXEMPLOS, ORIGEM_MATERIAIS, CatalogoMateriais
from app.principal import criar_app
from tests.fabrica_materiais import SLUG_PADRAO, criar_dados_questoes, criar_pasta_material
from validador.caminhos import PASTA_EXEMPLOS

pytestmark = pytest.mark.e2e

SLUG_OUTRO_MATERIAL = "outro-material"
SLUG_EXEMPLO_REAL = "material-exemplo"
TEMPO_MAXIMO_PARA_SUBIR_SEGUNDOS = 10
TEXTO_DAS_EXPLICACOES = "Explicação da alternativa"


@dataclass
class ServidorDeTeste:
    url: str
    questoes_por_id: dict[str, dict]

    def endereco(self, rota: str = "/") -> str:
        return f"{self.url}/#{rota}"


def _porta_livre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as soquete:
        soquete.bind(("127.0.0.1", 0))
        return soquete.getsockname()[1]


def _carregar_questoes(pastas: list[Path]) -> dict[str, dict]:
    questoes_por_id = {}
    for pasta_material in pastas:
        dados = json.loads((pasta_material / "questoes.json").read_text(encoding="utf-8"))
        questoes_por_id.update({questao["id"]: questao for questao in dados["questoes"]})
    return questoes_por_id


@pytest.fixture
def servidor(tmp_path) -> ServidorDeTeste:
    """App com dois materiais sintéticos e o material de exemplo real, com banco e pastas temporários."""
    pastas = {ORIGEM_MATERIAIS: tmp_path / "materiais", ORIGEM_EXEMPLOS: tmp_path / "exemplos"}
    dados_outro_material = criar_dados_questoes(slug=SLUG_OUTRO_MATERIAL)
    dados_outro_material["material"]["titulo"] = "Outro Material"
    pastas_materiais = [
        criar_pasta_material(pastas[ORIGEM_MATERIAIS]),
        criar_pasta_material(pastas[ORIGEM_MATERIAIS], dados_outro_material),
    ]
    pasta_exemplo = pastas[ORIGEM_EXEMPLOS] / SLUG_EXEMPLO_REAL
    shutil.copytree(PASTA_EXEMPLOS / SLUG_EXEMPLO_REAL, pasta_exemplo)

    motor = criar_motor(tmp_path / "dados" / "progresso.db")
    app = criar_app(catalogo=CatalogoMateriais(pastas), motor=motor)
    porta = _porta_livre()
    servidor_uvicorn = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=porta, log_level="warning"))
    linha_de_execucao = threading.Thread(target=servidor_uvicorn.run, daemon=True)
    linha_de_execucao.start()
    limite = time.monotonic() + TEMPO_MAXIMO_PARA_SUBIR_SEGUNDOS
    while not servidor_uvicorn.started:
        if time.monotonic() > limite or not linha_de_execucao.is_alive():
            pytest.fail("O servidor do app não subiu a tempo.")
        time.sleep(0.05)

    yield ServidorDeTeste(f"http://127.0.0.1:{porta}", _carregar_questoes([*pastas_materiais, pasta_exemplo]))

    servidor_uvicorn.should_exit = True
    linha_de_execucao.join(timeout=TEMPO_MAXIMO_PARA_SUBIR_SEGUNDOS)
    motor.dispose()


def _texto_exato(texto: str) -> re.Pattern:
    return re.compile(rf"^\s*{re.escape(texto)}\s*$")


def montar_sessao(page: Page, servidor: ServidorDeTeste, materiais: list[str], tipo: str = "ambos", quantidade: int | None = None) -> str:
    page.goto(servidor.endereco("/estudar"))
    page.get_by_role("button", name="Desmarcar todos").click()
    for slug in materiais:
        page.locator(f"#material-{slug}").check()
    page.locator(f"#tipo-{tipo}").check()
    if quantidade is not None:
        page.locator("#quantidade-escolher").check()
        page.locator("#quantidade-numero").fill(str(quantidade))
    page.locator("#botao-comecar").click()
    expect(page).to_have_url(re.compile(r"#/sessao/\d+$"))
    return page.url.rsplit("/", 1)[-1]


def questao_na_tela(page: Page, servidor: ServidorDeTeste) -> dict:
    cartao = page.locator("article.cartao-questao")
    expect(cartao).to_be_visible()
    return servidor.questoes_por_id[cartao.get_attribute("data-questao")]


def texto_da_alternativa_escolhida(questao: dict, acertar: bool) -> str:
    return next(alternativa["texto"] for alternativa in questao["alternativas"] if alternativa["correta"] == acertar)


def botao_da_alternativa(page: Page, texto: str):
    return page.locator(".botao-alternativa").filter(has=page.locator(".texto-alternativa", has_text=_texto_exato(texto)))


def responder_questao(page: Page, questao: dict, acertar: bool, pelo_teclado: bool = False) -> None:
    if questao["tipo"] == "multipla_escolha":
        botao = botao_da_alternativa(page, texto_da_alternativa_escolhida(questao, acertar))
        if pelo_teclado:
            page.keyboard.press(str(int(botao.get_attribute("data-posicao")) + 1))
        else:
            botao.click()
    else:
        resposta_verdadeiro = questao["resposta_correta"] == acertar
        if pelo_teclado:
            page.keyboard.press("v" if resposta_verdadeiro else "f")
        else:
            page.locator(f'[data-resposta="{"verdadeiro" if resposta_verdadeiro else "falso"}"]').click()
    expect(page.locator(".resultado-resposta")).to_have_text("✓ Você acertou!" if acertar else "✗ Você errou.")


def valor_do_placar(page: Page, rotulo: str):
    return page.locator(".item-placar").filter(has=page.locator("dt", has_text=_texto_exato(rotulo))).locator("dd")


def test_pagina_inicial_mostra_os_materiais_e_os_exemplos(page: Page, servidor):
    page.goto(servidor.endereco())

    expect(page).to_have_title("GRAVA")
    expect(page.get_by_role("heading", level=1, name="Materiais")).to_be_visible()
    cartao_exemplo = page.locator(f'li[data-material="{SLUG_EXEMPLO_REAL}"]')
    expect(page.locator(f'li[data-material="{SLUG_PADRAO}"]')).to_contain_text("Material de Teste")
    expect(page.locator(f'li[data-material="{SLUG_OUTRO_MATERIAL}"]')).to_contain_text("Outro Material")
    expect(cartao_exemplo).to_contain_text("Compostagem doméstica")
    expect(cartao_exemplo.locator(".etiqueta")).to_have_text("Exemplo")

    page.locator("#mostrar-exemplos").uncheck()
    expect(cartao_exemplo).to_have_count(0)
    page.reload()
    expect(page.locator(f'li[data-material="{SLUG_PADRAO}"]')).to_be_visible()
    expect(page.locator("#mostrar-exemplos")).not_to_be_checked()
    expect(cartao_exemplo).to_have_count(0)


def test_le_o_resumo_e_navega_pelo_sumario(page: Page, servidor):
    page.goto(servidor.endereco())
    page.locator(f'li[data-material="{SLUG_EXEMPLO_REAL}"]').get_by_role("link", name="Ler resumo").click()

    expect(page).to_have_url(re.compile(rf"#/resumo/{SLUG_EXEMPLO_REAL}$"))
    texto_resumo = page.locator("article.texto-resumo")
    expect(texto_resumo.locator("h1")).to_contain_text("Compostagem doméstica")
    expect(texto_resumo.get_by_role("heading", name="Glossário")).to_be_visible()
    expect(texto_resumo.get_by_role("heading", name="Pontos-chave para revisar")).to_be_visible()

    page.locator("nav.sumario").get_by_role("link", name="Fases da compostagem").click()
    expect(texto_resumo.locator("#t06")).to_be_focused()
    expect(page).to_have_url(re.compile(r"\?secao=t06$"))

    page.goto(servidor.endereco(f"/resumo/{SLUG_EXEMPLO_REAL}?topico=t03"))
    expect(texto_resumo.locator("#t03")).to_be_focused()
    expect(texto_resumo.locator("#t03")).to_have_text("Materiais verdes e marrons")


def test_sessao_corrige_explica_e_permite_refazer_as_erradas(page: Page, servidor):
    montar_sessao(page, servidor, [SLUG_PADRAO], tipo="multipla_escolha", quantidade=2)

    expect(page.locator(".contador-questao")).to_have_text("Questão 1 de 2")
    primeira_questao = questao_na_tela(page, servidor)
    assert primeira_questao["id"].startswith(f"{SLUG_PADRAO}-")
    expect(page.locator(".explicacao")).to_have_count(0)
    assert TEXTO_DAS_EXPLICACOES not in page.content()

    responder_questao(page, primeira_questao, acertar=True)
    alternativa_correta = page.locator(".alternativa-correta")
    expect(alternativa_correta).to_contain_text(texto_da_alternativa_escolhida(primeira_questao, acertar=True))
    expect(alternativa_correta).to_contain_text("✓ Correta")
    expect(alternativa_correta).to_contain_text("Sua resposta")
    expect(page.locator(".alternativa-errada")).to_have_count(0)
    expect(page.locator(".alternativa-corrigida .explicacao")).to_have_count(4)
    expect(page.locator(".alternativa-corrigida .explicacao").first).to_contain_text(TEXTO_DAS_EXPLICACOES)

    page.get_by_role("button", name="Próxima").click()
    expect(page.locator(".contador-questao")).to_have_text("Questão 2 de 2")
    segunda_questao = questao_na_tela(page, servidor)
    assert segunda_questao["id"] != primeira_questao["id"]
    expect(page.locator(".explicacao")).to_have_count(0)

    responder_questao(page, segunda_questao, acertar=False)
    alternativa_errada = page.locator(".alternativa-errada")
    expect(alternativa_errada).to_contain_text(texto_da_alternativa_escolhida(segunda_questao, acertar=False))
    expect(alternativa_errada).to_contain_text("✗ Sua resposta")
    expect(page.locator(".alternativa-correta")).to_contain_text(texto_da_alternativa_escolhida(segunda_questao, acertar=True))
    expect(page.locator(".alternativa-correta")).to_contain_text("✓ Correta")
    expect(page.locator(".alternativa-corrigida .explicacao")).to_have_count(4)

    page.get_by_role("button", name="Ver resultado").click()
    expect(page).to_have_url(re.compile(r"#/sessao/\d+/resultado$"))
    expect(valor_do_placar(page, "Acertos")).to_have_text("1")
    expect(valor_do_placar(page, "Erros")).to_have_text("1")
    expect(valor_do_placar(page, "Aproveitamento")).to_have_text("50%")
    expect(page.locator(".lista-erradas > li")).to_have_count(1)
    expect(page.locator(".lista-erradas > li")).to_have_attribute("data-questao", segunda_questao["id"])

    url_do_resultado = page.url
    page.locator("#botao-refazer-erradas").click()
    expect(page).not_to_have_url(url_do_resultado)
    expect(page).to_have_url(re.compile(r"#/sessao/\d+$"))
    expect(page.locator(".contador-questao")).to_have_text("Questão 1 de 1")
    assert questao_na_tela(page, servidor)["id"] == segunda_questao["id"]


def test_estatisticas_e_reportes_refletem_a_sessao(page: Page, servidor):
    page.goto(servidor.endereco("/estatisticas"))
    expect(valor_do_placar(page, "Respostas")).to_have_text("0")
    expect(page.get_by_text("Você ainda não respondeu nenhuma questão")).to_be_visible()

    montar_sessao(page, servidor, [SLUG_OUTRO_MATERIAL], tipo="verdadeiro_falso", quantidade=2)
    questao_certa = questao_na_tela(page, servidor)
    responder_questao(page, questao_certa, acertar=True)
    page.get_by_role("button", name="Próxima").click()
    questao_errada = questao_na_tela(page, servidor)
    responder_questao(page, questao_errada, acertar=False)
    page.get_by_role("button", name="Reportar erro nesta questão").click()
    page.get_by_label("O que parece errado? (opcional)").fill("A afirmação parece ambígua.")
    page.get_by_role("button", name="Enviar reporte").click()
    expect(page.locator(".mensagem-reporte")).to_contain_text("O reporte foi salvo")
    page.get_by_role("button", name="Ver resultado").click()
    expect(page).to_have_url(re.compile(r"/resultado$"))

    page.get_by_role("navigation", name="Principal").get_by_role("link", name="Estatísticas").click()
    expect(valor_do_placar(page, "Respostas")).to_have_text("2")
    expect(valor_do_placar(page, "Acertos")).to_have_text("1")
    expect(valor_do_placar(page, "Acerto geral")).to_have_text("50%")
    linha_material = page.locator(f'tr[data-material="{SLUG_OUTRO_MATERIAL}"]')
    expect(linha_material.locator("td").first).to_have_text("2")
    expect(linha_material.locator(".valor-percentual")).to_have_text("50%")
    tabela_mais_erradas = page.get_by_role("table", name="Questões que você mais errou")
    expect(tabela_mais_erradas).to_contain_text(questao_errada["afirmacao"])
    expect(tabela_mais_erradas).not_to_contain_text(questao_certa["afirmacao"])
    reportes = page.locator("[data-reporte]")
    expect(reportes).to_have_count(1)
    expect(reportes).to_contain_text(questao_errada["id"])
    expect(reportes).to_contain_text("A afirmação parece ambígua.")
    expect(page.get_by_role("heading", name="Erros reportados (1 pendente)")).to_be_visible()


def test_atalhos_de_teclado_respondem_e_avancam(page: Page, servidor):
    montar_sessao(page, servidor, [SLUG_PADRAO])
    total_questoes = sum(1 for questao_id in servidor.questoes_por_id if questao_id.startswith(f"{SLUG_PADRAO}-"))
    expect(page.locator(".contador-questao")).to_have_text(f"Questão 1 de {total_questoes}")

    page.keyboard.press("Enter")
    expect(page.locator(".contador-questao")).to_have_text(f"Questão 1 de {total_questoes}")
    page.get_by_role("button", name="Reportar erro nesta questão").click()
    page.get_by_label("O que parece errado? (opcional)").press_sequentially("1 2 v f")
    expect(page.locator(".resultado-resposta")).to_have_count(0)
    page.get_by_role("button", name="Cancelar").click()

    tipos_respondidos = set()
    for numero in range(1, total_questoes + 1):
        expect(page.locator(".contador-questao")).to_have_text(f"Questão {numero} de {total_questoes}")
        questao = questao_na_tela(page, servidor)
        responder_questao(page, questao, acertar=True, pelo_teclado=True)
        tipos_respondidos.add(questao["tipo"])
        page.keyboard.press("Enter")

    assert tipos_respondidos == {"multipla_escolha", "verdadeiro_falso"}
    expect(page).to_have_url(re.compile(r"/resultado$"))
    expect(valor_do_placar(page, "Acertos")).to_have_text(str(total_questoes))
    expect(valor_do_placar(page, "Erros")).to_have_text("0")


def test_tema_escuro_fica_salvo(page: Page, servidor):
    page.emulate_media(color_scheme="light")
    page.goto(servidor.endereco())
    botao_tema = page.locator("#botao-tema")
    expect(botao_tema).to_have_text("Tema escuro")

    botao_tema.click()
    expect(page.locator("html")).to_have_attribute("data-tema", "escuro")
    expect(botao_tema).to_have_text("Tema claro")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-tema", "escuro")
    expect(botao_tema).to_have_attribute("aria-pressed", "true")
