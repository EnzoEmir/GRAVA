import {
  anunciar,
  chamarApi,
  criarAlertaDeErro,
  criarCabecalhoDaTela,
  criarElemento,
  formatarData,
  formatarPercentual,
  lerPreferencia,
  salvarPreferencia,
} from "../utilidades.js";

export async function renderizarMateriais(conteudo) {
  conteudo.append(
    ...criarCabecalhoDaTela("Materiais", "Seus materiais processados pelo /estudar. Leia o resumo ou monte uma sessão de questões.")
  );
  const areaLista = criarElemento("div", { "aria-busy": "true" });
  const botaoRecarregar = criarElemento("button", {
    type: "button",
    classe: "botao botao-discreto",
    id: "botao-recarregar",
    texto: "Recarregar materiais",
  });
  const caixaExemplos = criarElemento("input", { type: "checkbox", id: "mostrar-exemplos" });
  caixaExemplos.checked = lerPreferencia("mostrar-exemplos", true);

  conteudo.append(
    criarElemento(
      "div",
      { classe: "barra-acoes" },
      botaoRecarregar,
      criarElemento("label", { classe: "interruptor", for: "mostrar-exemplos" }, caixaExemplos, "Mostrar materiais de exemplo")
    ),
    areaLista
  );

  let dadosAtuais = null;
  const desenhar = () => desenharLista(areaLista, dadosAtuais, caixaExemplos.checked);

  caixaExemplos.addEventListener("change", () => {
    salvarPreferencia("mostrar-exemplos", caixaExemplos.checked);
    desenhar();
  });
  botaoRecarregar.addEventListener("click", async () => {
    botaoRecarregar.disabled = true;
    try {
      dadosAtuais = await chamarApi("/materiais/recarregar", { metodo: "POST" });
      desenhar();
      anunciar("Materiais recarregados.");
    } catch (erro) {
      areaLista.replaceChildren(criarAlertaDeErro(erro.message));
    } finally {
      botaoRecarregar.disabled = false;
    }
  });

  try {
    dadosAtuais = await chamarApi("/materiais");
    desenhar();
  } catch (erro) {
    areaLista.replaceChildren(criarAlertaDeErro(erro.message));
  }
  areaLista.removeAttribute("aria-busy");
}

function desenharLista(areaLista, dados, mostrarExemplos) {
  const materiais = dados.materiais.filter((material) => mostrarExemplos || !material.eh_exemplo);
  const invalidos = dados.invalidos.filter((invalido) => mostrarExemplos || invalido.origem !== "exemplos");
  const elementos = [];

  if (materiais.length === 0) {
    elementos.push(
      criarElemento(
        "div",
        { classe: "vazio" },
        criarElemento("p", {
          texto: "Nenhum material ainda. Coloque um documento em entrada/ e rode /estudar no Claude Code.",
        }),
        dados.materiais.length > 0 ? criarElemento("p", { texto: "Há materiais de exemplo ocultos." }) : null
      )
    );
  } else {
    elementos.push(
      criarElemento("ul", { classe: "grade-cartoes", "aria-label": "Materiais válidos" }, materiais.map(criarCartaoMaterial))
    );
  }

  if (invalidos.length > 0) {
    elementos.push(
      criarElemento(
        "section",
        { classe: "secao-invalidos", "aria-labelledby": "titulo-invalidos" },
        criarElemento("h2", { id: "titulo-invalidos", texto: `Materiais com problema (${invalidos.length})` }),
        criarElemento("p", {
          classe: "descricao-tela",
          texto: "Estes materiais não foram carregados. Corrija os erros (ou rode /revisar) e clique em Recarregar materiais.",
        }),
        invalidos.map(criarAvisoInvalido)
      )
    );
  }
  areaLista.replaceChildren(...elementos);
}

function criarCartaoMaterial(material) {
  const titulo = criarElemento("h2", {}, material.titulo, " ", material.eh_exemplo ? criarElemento("span", { classe: "etiqueta", texto: "Exemplo" }) : null);
  const dados = criarElemento(
    "dl",
    { classe: "dados-material" },
    criarElemento("dt", { texto: "Questões" }),
    criarElemento("dd", { texto: String(material.total_questoes) }),
    criarElemento("dt", { texto: "Tópicos" }),
    criarElemento("dd", { texto: String(material.total_topicos) }),
    criarElemento("dt", { texto: "Acerto geral" }),
    criarElemento("dd", { texto: formatarPercentual(material.percentual_acerto) }),
    criarElemento("dt", { texto: "Último estudo" }),
    criarElemento("dd", { texto: formatarData(material.ultima_vez) })
  );
  const avisos =
    material.avisos.length > 0
      ? criarElemento(
          "details",
          { classe: "alerta alerta-aviso" },
          criarElemento("summary", { texto: `${material.avisos.length} aviso(s)` }),
          criarElemento("ul", {}, material.avisos.map((aviso) => criarElemento("li", { texto: aviso })))
        )
      : null;
  return criarElemento(
    "li",
    { classe: "cartao cartao-material", "data-material": material.id },
    titulo,
    dados,
    avisos,
    criarElemento(
      "div",
      { classe: "acoes-cartao" },
      criarElemento("a", { classe: "botao botao-secundario", href: `#/resumo/${material.id}`, texto: "Ler resumo" }),
      criarElemento("a", { classe: "botao botao-discreto", href: `#/estudar?material=${material.id}`, texto: "Estudar" })
    )
  );
}

function criarAvisoInvalido(invalido) {
  return criarElemento(
    "details",
    { classe: "alerta alerta-erro", "data-material-invalido": invalido.id },
    criarElemento("summary", { texto: `${invalido.id} (${invalido.origem}/): ${invalido.erros.length} erro(s)` }),
    criarElemento("ul", {}, invalido.erros.map((erro) => criarElemento("li", { texto: erro })))
  );
}
