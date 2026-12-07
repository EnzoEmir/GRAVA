import json

from fpdf import FPDF
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from tests.fabrica_materiais import criar_pasta_material, criar_pdf_em_branco
from validador import ferramentas
from validador.ferramentas import (
    CAMPOS_DO_GABARITO,
    comparar_respostas_cegas,
    gerar_modelo_rodada,
    gerar_questoes_cegas,
)
from validador.material import validar_material
from validador.paginas import contar_paginas
from validador.verificacao import calcular_hash


def coletar_chaves(valor) -> set[str]:
    if isinstance(valor, dict):
        return set(valor) | {chave for item in valor.values() for chave in coletar_chaves(item)}
    if isinstance(valor, list):
        return {chave for item in valor for chave in coletar_chaves(item)}
    return set()


def ler_questoes(pasta):
    return json.loads((pasta / "questoes.json").read_text(encoding="utf-8"))


def test_questoes_cegas_nao_tem_gabarito_nem_explicacoes(tmp_path):
    dados = ler_questoes(criar_pasta_material(tmp_path))
    questoes_cegas = gerar_questoes_cegas(dados)
    assert not coletar_chaves(questoes_cegas) & CAMPOS_DO_GABARITO
    assert "motivo_sem_questao" not in coletar_chaves(questoes_cegas)


def test_questoes_cegas_mantem_o_que_e_preciso_para_responder(tmp_path):
    dados = ler_questoes(criar_pasta_material(tmp_path))
    questoes_cegas = gerar_questoes_cegas(dados)
    assert [questao["id"] for questao in questoes_cegas["questoes"]] == [questao["id"] for questao in dados["questoes"]]
    primeira = questoes_cegas["questoes"][0]
    assert primeira["enunciado"] == dados["questoes"][0]["enunciado"]
    assert [alternativa["texto"] for alternativa in primeira["alternativas"]] == [
        alternativa["texto"] for alternativa in dados["questoes"][0]["alternativas"]
    ]
    verdadeiro_falso = next(questao for questao in questoes_cegas["questoes"] if questao["tipo"] == "verdadeiro_falso")
    assert verdadeiro_falso["afirmacao"]


def test_comando_questoes_cegas_grava_arquivo(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path / "materiais")
    caminho_saida = tmp_path / "saida" / "cegas.json"
    assert ferramentas.main(["questoes-cegas", str(pasta), "--saida", str(caminho_saida)]) == 0
    assert str(caminho_saida) in capsys.readouterr().out
    conteudo = json.loads(caminho_saida.read_text(encoding="utf-8"))
    assert not coletar_chaves(conteudo) & CAMPOS_DO_GABARITO


def test_comando_questoes_cegas_usa_pasta_temporaria_por_padrao(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ferramentas.tempfile, "gettempdir", lambda: str(tmp_path / "temporaria"))
    pasta = criar_pasta_material(tmp_path / "materiais")
    assert ferramentas.main(["questoes-cegas", str(pasta)]) == 0
    assert (tmp_path / "temporaria" / "grava" / "material-teste-questoes-cegas.json").is_file()


def test_comando_questoes_cegas_recusa_questoes_invalidas(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path)
    (pasta / "questoes.json").write_text("{}", encoding="utf-8")
    assert ferramentas.main(["questoes-cegas", str(pasta), "--saida", str(tmp_path / "x.json")]) == 1
    assert "inválido" in capsys.readouterr().out


def test_comando_hashes(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path)
    assert ferramentas.main(["hashes", str(pasta)]) == 0
    saida = capsys.readouterr().out
    assert calcular_hash(pasta / "questoes.json") in saida
    assert calcular_hash(pasta / "resumo.md") in saida


def test_comando_paginas(tmp_path, capsys):
    caminho = tmp_path / "documento.pdf"
    criar_pdf_em_branco(caminho, 3)
    assert ferramentas.main(["paginas", str(caminho)]) == 0
    assert capsys.readouterr().out.strip() == "3"


def test_modelo_rodada_lista_todas_as_questoes_e_secoes(tmp_path):
    pasta = criar_pasta_material(tmp_path)
    modelo = gerar_modelo_rodada(pasta, 2)
    assert modelo.startswith("## Rodada 2 — ")
    assert calcular_hash(pasta / "questoes.json") in modelo
    for questao in ler_questoes(pasta)["questoes"]:
        assert f"| {questao['id']} |" in modelo
    assert "| Glossário | | |" in modelo
    assert "| Tópico principal | | |" in modelo


def test_modelo_rodada_nao_traz_o_gabarito(tmp_path):
    pasta = criar_pasta_material(tmp_path)
    modelo = gerar_modelo_rodada(pasta, 1)
    assert "Explicação" not in modelo
    assert "Versão corrigida" not in modelo


def test_modelo_rodada_sem_preencher_e_reprovado_pelo_validador(tmp_path):
    pasta = criar_pasta_material(tmp_path)
    (pasta / "verificacao.md").write_text("# Verificação\n\n" + gerar_modelo_rodada(pasta, 1), encoding="utf-8")
    assert not validar_material(pasta)[1].valido


def test_modelo_rodada_preenchido_e_aceito_pelo_validador(tmp_path):
    pasta = criar_pasta_material(tmp_path)
    modelo = gerar_modelo_rodada(pasta, 1)
    preenchido = modelo.replace(" | | | | | |", " | a | a | sim | ok | |").replace("PREENCHER", "APROVADO")
    (pasta / "verificacao.md").write_text("# Verificação\n\n" + preenchido, encoding="utf-8")
    resultado = validar_material(pasta)[1]
    assert resultado.erros == []


def test_extrair_pdf_avisa_pagina_sem_texto(tmp_path, capsys):
    documento = FPDF()
    documento.set_font("Helvetica", size=12)
    documento.add_page()
    documento.cell(text="Primeira pagina com bastante texto para ser extraido.")
    documento.add_page()
    caminho = tmp_path / "documento.pdf"
    documento.output(str(caminho))

    pasta_saida = tmp_path / "extraido"
    assert ferramentas.main(["extrair", str(caminho), "--saida", str(pasta_saida)]) == 0
    assert "Primeira pagina" in (pasta_saida / "pagina-001.txt").read_text(encoding="utf-8")
    assert (pasta_saida / "pagina-002.txt").is_file()
    saida = capsys.readouterr().out
    assert "2 página(s)" in saida
    assert "pouco ou nenhum texto extraível: 2." in saida


def test_extrair_texto_usa_a_mesma_paginacao_do_validador(tmp_path):
    caminho = tmp_path / "texto.txt"
    caminho.write_text("\n".join("linha de texto " * 6 for _ in range(100)), encoding="utf-8")
    pasta_saida = tmp_path / "extraido"
    ferramentas.main(["extrair", str(caminho), "--saida", str(pasta_saida)])
    assert len(list(pasta_saida.glob("pagina-*.txt"))) == contar_paginas(caminho) > 1


def test_extrair_pptx_pega_texto_tabela_notas_e_avisa_imagens(tmp_path, capsys):
    caminho_imagem = tmp_path / "figura.png"
    Image.new("RGB", (10, 10), "red").save(caminho_imagem)
    apresentacao = Presentation()
    slide_texto = apresentacao.slides.add_slide(apresentacao.slide_layouts[1])
    slide_texto.shapes.title.text = "Título do slide"
    slide_texto.notes_slide.notes_text_frame.text = "Nota importante"
    slide_tabela = apresentacao.slides.add_slide(apresentacao.slide_layouts[6])
    tabela = slide_tabela.shapes.add_table(1, 2, Inches(1), Inches(1), Inches(4), Inches(1)).table
    tabela.cell(0, 0).text = "Coluna A"
    tabela.cell(0, 1).text = "Coluna B com conteúdo"
    slide_imagem = apresentacao.slides.add_slide(apresentacao.slide_layouts[6])
    slide_imagem.shapes.add_picture(str(caminho_imagem), Inches(1), Inches(1))
    caminho = tmp_path / "slides.pptx"
    apresentacao.save(str(caminho))

    pasta_saida = tmp_path / "extraido"
    ferramentas.main(["extrair", str(caminho), "--saida", str(pasta_saida)])
    texto_slide_1 = (pasta_saida / "pagina-001.txt").read_text(encoding="utf-8")
    assert "Título do slide" in texto_slide_1 and "[Notas do apresentador] Nota importante" in texto_slide_1
    assert "Coluna A | Coluna B com conteúdo" in (pasta_saida / "pagina-002.txt").read_text(encoding="utf-8")
    saida = capsys.readouterr().out
    assert "imagens, gráficos ou diagramas" in saida and ": 3." in saida


def test_extrair_limpa_paginas_de_extracao_anterior(tmp_path):
    pasta_saida = tmp_path / "extraido"
    pasta_saida.mkdir()
    (pasta_saida / "pagina-099.txt").write_text("antiga", encoding="utf-8")
    caminho = tmp_path / "texto.md"
    caminho.write_text("# Curto", encoding="utf-8")
    ferramentas.main(["extrair", str(caminho), "--saida", str(pasta_saida)])
    assert [arquivo.name for arquivo in pasta_saida.glob("pagina-*.txt")] == ["pagina-001.txt"]


def test_comparar_respostas_aceita_formatos_e_aponta_divergencias(tmp_path, capsys):
    pasta = criar_pasta_material(tmp_path)
    respostas = {f"material-teste-q{numero:03d}": "a" for numero in range(1, 8)}
    respostas["material-teste-q002"] = "C"
    respostas.update({"material-teste-q008": "falso", "material-teste-q009": "V"})
    caminho_respostas = tmp_path / "respostas.json"
    caminho_respostas.write_text(json.dumps(respostas), encoding="utf-8")

    assert ferramentas.main(["comparar-respostas", str(pasta), str(caminho_respostas)]) == 0
    saida = capsys.readouterr().out
    assert "| material-teste-q001 | a | a | sim |" in saida
    assert "| material-teste-q002 | c | a | não |" in saida
    assert "| material-teste-q008 | F | F | sim |" in saida
    assert "| material-teste-q009 | V | V | sim |" in saida
    assert "| material-teste-q010 | (sem resposta) | F | não |" in saida
    assert "8 de 10 bateram" in saida
    assert "Divergentes (precisam de revisão): material-teste-q002, material-teste-q010" in saida


def test_comparar_respostas_cegas_trata_booleanos_e_texto(tmp_path):
    dados = ler_questoes(criar_pasta_material(tmp_path))
    resultado = comparar_respostas_cegas(dados, {"material-teste-q008": True, "material-teste-q009": "verdadeiro"})
    por_id = {item["questao_id"]: item for item in resultado}
    assert por_id["material-teste-q008"]["bateu"] is False
    assert por_id["material-teste-q009"]["bateu"] is True
    assert por_id["material-teste-q001"]["resposta_cega"] is None


def test_modelo_rodada_tira_a_ancora_dos_titulos(tmp_path):
    pasta = criar_pasta_material(tmp_path)
    caminho_resumo = pasta / "resumo.md"
    caminho_resumo.write_text(
        caminho_resumo.read_text(encoding="utf-8").replace("## Tópico principal", "## Tópico principal {#t01}"),
        encoding="utf-8",
    )
    modelo = gerar_modelo_rodada(pasta, 1)
    assert "| Tópico principal | | |" in modelo
    assert "{#t01}" not in modelo


def criar_pdf_com_texto(caminho, total_paginas: int) -> None:
    documento = FPDF()
    documento.set_font("Helvetica", size=12)
    for numero in range(1, total_paginas + 1):
        documento.add_page()
        documento.cell(text=f"Pagina {numero}")
    documento.output(str(caminho))


def test_imagens_gera_uma_imagem_por_pagina_na_numeracao_do_validador(tmp_path, capsys):
    caminho = tmp_path / "documento.pdf"
    criar_pdf_com_texto(caminho, 3)
    pasta_saida = tmp_path / "imagens"

    assert ferramentas.main(["imagens", str(caminho), "--saida", str(pasta_saida)]) == 0
    imagens = sorted(arquivo.name for arquivo in pasta_saida.glob("pagina-*.png"))
    assert imagens == ["pagina-001.png", "pagina-002.png", "pagina-003.png"]
    assert len(imagens) == contar_paginas(caminho)
    with Image.open(pasta_saida / "pagina-001.png") as imagem:
        assert imagem.width == round(210 / 25.4 * 130)
    assert "3 página(s)" in capsys.readouterr().out


def test_imagens_com_dpi_maior_geram_imagens_maiores(tmp_path):
    caminho = tmp_path / "documento.pdf"
    criar_pdf_com_texto(caminho, 1)
    ferramentas.main(["imagens", str(caminho), "--saida", str(tmp_path / "padrao")])
    ferramentas.main(["imagens", str(caminho), "--saida", str(tmp_path / "maior"), "--dpi", "200"])
    with Image.open(tmp_path / "padrao" / "pagina-001.png") as padrao, Image.open(tmp_path / "maior" / "pagina-001.png") as maior:
        assert maior.width > padrao.width


def test_imagens_limpa_imagens_anteriores(tmp_path):
    pasta_saida = tmp_path / "imagens"
    pasta_saida.mkdir()
    Image.new("RGB", (10, 10)).save(pasta_saida / "pagina-099.png")
    caminho = tmp_path / "documento.pdf"
    criar_pdf_com_texto(caminho, 1)
    ferramentas.main(["imagens", str(caminho), "--saida", str(pasta_saida)])
    assert [arquivo.name for arquivo in pasta_saida.glob("pagina-*.png")] == ["pagina-001.png"]


def test_imagens_separa_materiais_diferentes_na_pasta_temporaria(tmp_path, monkeypatch):
    monkeypatch.setattr(ferramentas.tempfile, "gettempdir", lambda: str(tmp_path / "temporaria"))
    for slug in ("material-um", "material-dois"):
        (tmp_path / slug).mkdir()
        criar_pdf_com_texto(tmp_path / slug / "original.pdf", 1)
        ferramentas.main(["imagens", str(tmp_path / slug / "original.pdf")])
    pasta_grava = tmp_path / "temporaria" / "grava"
    assert (pasta_grava / "imagens-material-um-original" / "pagina-001.png").is_file()
    assert (pasta_grava / "imagens-material-dois-original" / "pagina-001.png").is_file()


def test_imagens_recusa_o_que_nao_e_pdf(tmp_path, capsys):
    caminho = tmp_path / "texto.txt"
    caminho.write_text("Texto.", encoding="utf-8")
    assert ferramentas.main(["imagens", str(caminho), "--saida", str(tmp_path / "imagens")]) == 1
    assert "exporte PPTX e DOCX para PDF" in capsys.readouterr().out
