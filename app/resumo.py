import html

import markdown
import nh3

from app.materiais import MaterialCarregado
from validador.markdown_tabelas import normalizar_rotulo
from validador.modelos import Topico

TAGS_PERMITIDAS = {
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "br", "hr", "strong", "em", "b", "i", "del", "sub", "sup",
    "ul", "ol", "li", "blockquote", "code", "pre", "a", "abbr", "table", "thead", "tbody", "tr", "th", "td",
}
ATRIBUTOS_PERMITIDOS = {
    **{titulo: {"id"} for titulo in ("h1", "h2", "h3", "h4", "h5", "h6")},
    "a": {"href", "title"},
    "abbr": {"title"},
    "th": {"style"},
    "td": {"style"},
}
NIVEIS_NO_SUMARIO = (2, 3)
TAMANHO_MINIMO_PARA_COMPARAR_NOMES = 4


def renderizar_resumo(material: MaterialCarregado) -> dict:
    texto_markdown = (material.pasta / "resumo.md").read_text(encoding="utf-8")
    conversor = markdown.Markdown(extensions=["toc", "tables", "attr_list", "sane_lists", "fenced_code"])
    html_bruto = conversor.convert(texto_markdown)
    html_seguro = nh3.clean(
        html_bruto,
        tags=TAGS_PERMITIDAS,
        attributes=ATRIBUTOS_PERMITIDOS,
        url_schemes={"http", "https", "mailto"},
        filter_style_properties={"text-align"},
    )
    titulos = _achatar_titulos(conversor.toc_tokens)
    return {
        "material_id": material.slug,
        "titulo": material.titulo,
        "html": html_seguro,
        "sumario": [titulo for titulo in titulos if titulo["nivel"] in NIVEIS_NO_SUMARIO],
        "ancoras_topicos": {
            topico.id: _ancora_do_topico(topico, titulos) for topico in material.conteudo.topicos
        },
    }


def _achatar_titulos(tokens: list[dict]) -> list[dict]:
    titulos = []
    for token in tokens:
        titulos.append({"nivel": token["level"], "texto": html.unescape(token["name"]), "ancora": token["id"]})
        titulos.extend(_achatar_titulos(token["children"]))
    return titulos


def _ancora_do_topico(topico: Topico, titulos: list[dict]) -> str | None:
    """Seção do resumo de um tópico: a que tem o ID do tópico como âncora ({#t01}) ou, senão, a de nome parecido."""
    for titulo in titulos:
        if titulo["ancora"] == topico.id:
            return titulo["ancora"]
    nome_topico = normalizar_rotulo(topico.nome)
    for titulo in titulos:
        texto_titulo = normalizar_rotulo(titulo["texto"])
        if nome_topico == texto_titulo or nome_topico in texto_titulo:
            return titulo["ancora"]
        if len(texto_titulo) >= TAMANHO_MINIMO_PARA_COMPARAR_NOMES and texto_titulo in nome_topico:
            return titulo["ancora"]
    return None
