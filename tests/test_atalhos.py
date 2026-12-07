from PIL import Image

from app.principal import PASTA_ESTATICO
from validador.caminhos import PASTA_RAIZ

PASTA_IMAGENS = PASTA_ESTATICO / "imagens"


def test_icone_tem_os_tamanhos_usados_pelo_windows():
    with Image.open(PASTA_IMAGENS / "grava.ico") as icone:
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= icone.info["sizes"]
    with Image.open(PASTA_IMAGENS / "grava.png") as icone_png:
        assert icone_png.size == (256, 256)


def test_pagina_usa_o_icone_na_aba(ambiente):
    pagina = ambiente.cliente.get("/").text
    for caminho in ("/estatico/imagens/grava.ico", "/estatico/imagens/grava.png"):
        assert f'href="{caminho}"' in pagina
        assert ambiente.cliente.get(caminho).status_code == 200


def test_atalho_do_windows_aponta_para_arquivos_que_existem():
    conteudo = (PASTA_RAIZ / "criar-atalho.bat").read_bytes()
    # O cmd.exe lê o .bat na página de código do console: só ASCII, com quebras de linha CRLF.
    texto = conteudo.decode("ascii")
    assert conteudo.count(b"\r\n") == conteudo.count(b"\n")
    assert "'iniciar.bat'" in texto and (PASTA_RAIZ / "iniciar.bat").is_file()
    assert "'app\\estatico\\imagens\\grava.ico'" in texto


def test_atalho_do_linux_aponta_para_arquivos_que_existem():
    conteudo = (PASTA_RAIZ / "criar-atalho.sh").read_bytes()
    assert b"\r" not in conteudo
    texto = conteudo.decode("utf-8")
    assert '/iniciar.sh"' in texto and (PASTA_RAIZ / "iniciar.sh").is_file()
    assert "/app/estatico/imagens/grava.png" in texto
