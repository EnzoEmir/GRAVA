import {
  chamarApi,
  criarAlertaDeErro,
  criarCabecalhoDaTela,
  criarElemento,
  lerPreferencia,
} from "../utilidades.js";

const TIPOS = [
  { valor: "ambos", rotulo: "Ambos" },
  { valor: "multipla_escolha", rotulo: "Múltipla escolha" },
  { valor: "verdadeiro_falso", rotulo: "Verdadeiro ou falso" },
];

export async function renderizarMontagemSessao(conteudo, consulta) {
  conteudo.append(...criarCabecalhoDaTela("Montar sessão de estudo", "Escolha de quais materiais quer questões hoje."));
  let dados;
  try {
    dados = await chamarApi("/materiais");
  } catch (erro) {
    conteudo.append(criarAlertaDeErro(erro.message));
    return;
  }

  const materialPedido = consulta.get("material");
  const mostrarExemplos = lerPreferencia("mostrar-exemplos", true);
  const materiais = dados.materiais.filter(
    (material) => mostrarExemplos || !material.eh_exemplo || material.id === materialPedido
  );
  if (materiais.length === 0) {
    conteudo.append(
      criarElemento("div", { classe: "vazio", texto: "Nenhum material disponível. Processe um documento com /estudar primeiro." })
    );
    return;
  }

  const caixasMateriais = materiais.map((material) => {
    const caixa = criarElemento("input", { type: "checkbox", name: "material", value: material.id, id: `material-${material.id}` });
    caixa.checked = materialPedido ? material.id === materialPedido : true;
    return { material, caixa };
  });
  const radiosTipo = TIPOS.map(({ valor }, indice) => {
    const radio = criarElemento("input", { type: "radio", name: "tipo", value: valor, id: `tipo-${valor}` });
    radio.checked = indice === 0;
    return radio;
  });
  const radioTodas = criarElemento("input", { type: "radio", name: "quantidade", value: "todas", id: "quantidade-todas" });
  radioTodas.checked = true;
  const radioNumero = criarElemento("input", { type: "radio", name: "quantidade", value: "numero", id: "quantidade-escolher" });
  const campoNumero = criarElemento("input", {
    type: "number",
    id: "quantidade-numero",
    min: "1",
    step: "1",
    value: "10",
    inputmode: "numeric",
    "aria-label": "Número de questões",
    disabled: true,
  });
  const radioAleatorio = criarElemento("input", { type: "radio", name: "modo", value: "aleatorio", id: "modo-aleatorio" });
  radioAleatorio.checked = true;
  const radioLeitner = criarElemento("input", { type: "radio", name: "modo", value: "leitner", id: "modo-leitner" });

  const resumoSelecao = criarElemento("p", { classe: "resumo-selecao", "aria-live": "polite", id: "resumo-selecao" });
  const areaErro = criarElemento("div");
  const botaoComecar = criarElemento("button", { type: "submit", classe: "botao", id: "botao-comecar", texto: "Começar sessão" });

  const marcarTodos = (marcado) => {
    for (const { caixa } of caixasMateriais) caixa.checked = marcado;
    atualizarResumo();
  };

  const formulario = criarElemento(
    "form",
    { classe: "formulario-sessao", novalidate: true },
    criarElemento(
      "fieldset",
      { classe: "cartao" },
      criarElemento("legend", { texto: "Materiais" }),
      criarElemento(
        "div",
        { classe: "barra-acoes" },
        criarElemento("button", { type: "button", classe: "botao botao-discreto botao-pequeno", texto: "Marcar todos", aoClick: () => marcarTodos(true) }),
        criarElemento("button", { type: "button", classe: "botao botao-discreto botao-pequeno", texto: "Desmarcar todos", aoClick: () => marcarTodos(false) })
      ),
      criarElemento(
        "ul",
        { classe: "lista-opcoes" },
        caixasMateriais.map(({ material, caixa }) =>
          criarElemento(
            "li",
            {},
            criarElemento(
              "label",
              { for: caixa.id },
              caixa,
              ` ${material.titulo} `,
              criarElemento("span", { classe: "texto-suave", texto: `(${material.total_questoes} questões)` }),
              material.eh_exemplo ? criarElemento("span", { classe: "etiqueta", texto: "Exemplo" }) : null
            )
          )
        )
      )
    ),
    criarElemento(
      "fieldset",
      { classe: "cartao" },
      criarElemento("legend", { texto: "Tipo de questão" }),
      criarElemento(
        "ul",
        { classe: "lista-opcoes lista-horizontal" },
        TIPOS.map(({ rotulo }, indice) => criarElemento("li", {}, criarElemento("label", { for: radiosTipo[indice].id }, radiosTipo[indice], ` ${rotulo}`)))
      )
    ),
    criarElemento(
      "fieldset",
      { classe: "cartao" },
      criarElemento("legend", { texto: "Quantidade" }),
      criarElemento(
        "ul",
        { classe: "lista-opcoes lista-horizontal" },
        criarElemento("li", {}, criarElemento("label", { for: radioTodas.id }, radioTodas, " Todas")),
        criarElemento("li", {}, criarElemento("label", { for: radioNumero.id }, radioNumero, " Sortear "), campoNumero, " questões")
      )
    ),
    criarElemento(
      "details",
      { classe: "cartao opcoes-avancadas" },
      criarElemento("summary", { texto: "Opções avançadas" }),
      criarElemento(
        "fieldset",
        {},
        criarElemento("legend", { texto: "Modo" }),
        criarElemento(
          "ul",
          { classe: "lista-opcoes" },
          criarElemento("li", {}, criarElemento("label", { for: radioAleatorio.id }, radioAleatorio, " Aleatório (padrão)")),
          criarElemento(
            "li",
            {},
            criarElemento("label", { for: radioLeitner.id }, radioLeitner, " Repetição espaçada (Leitner)"),
            criarElemento("p", {
              classe: "texto-suave",
              texto: "Traz só as questões com revisão vencida até hoje e as que você nunca respondeu. Cada acerto adia a próxima revisão (1, 2, 4, 8 e 16 dias); cada erro volta para 1 dia.",
            })
          )
        )
      )
    ),
    resumoSelecao,
    areaErro,
    criarElemento("div", { classe: "barra-acoes" }, botaoComecar)
  );

  function lerEscolhas() {
    return {
      materiais: caixasMateriais.filter(({ caixa }) => caixa.checked).map(({ material }) => material.id),
      tipo: radiosTipo.find((radio) => radio.checked).value,
      quantidade: radioNumero.checked ? Number(campoNumero.value) : null,
      modo: radioLeitner.checked ? "leitner" : "aleatorio",
    };
  }

  function atualizarResumo() {
    campoNumero.disabled = !radioNumero.checked;
    const escolhas = lerEscolhas();
    const totalDisponivel = caixasMateriais
      .filter(({ caixa }) => caixa.checked)
      .reduce((soma, { material }) => {
        if (escolhas.tipo === "multipla_escolha") return soma + material.total_multipla_escolha;
        if (escolhas.tipo === "verdadeiro_falso") return soma + material.total_verdadeiro_falso;
        return soma + material.total_questoes;
      }, 0);
    if (escolhas.materiais.length === 0) {
      resumoSelecao.textContent = "Nenhum material selecionado.";
    } else if (escolhas.modo === "leitner") {
      resumoSelecao.textContent = `Modo Leitner: entram só as questões pendentes entre as ${totalDisponivel} desses materiais.`;
    } else {
      const total = escolhas.quantidade ? Math.min(escolhas.quantidade, totalDisponivel) : totalDisponivel;
      resumoSelecao.textContent = `${total} questão(ões) nesta sessão, em ordem aleatória.`;
    }
  }

  formulario.addEventListener("change", atualizarResumo);
  formulario.addEventListener("input", atualizarResumo);
  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    areaErro.replaceChildren();
    const escolhas = lerEscolhas();
    if (escolhas.materiais.length === 0) {
      areaErro.append(criarAlertaDeErro("Selecione pelo menos um material."));
      return;
    }
    if (escolhas.quantidade !== null && !(Number.isInteger(escolhas.quantidade) && escolhas.quantidade >= 1)) {
      areaErro.append(criarAlertaDeErro("Informe um número inteiro de questões, a partir de 1."));
      campoNumero.focus();
      return;
    }
    botaoComecar.disabled = true;
    try {
      const sessao = await chamarApi("/sessoes", { metodo: "POST", corpo: escolhas });
      window.location.hash = `#/sessao/${sessao.sessao_id}`;
    } catch (erro) {
      areaErro.append(criarAlertaDeErro(erro.message));
      botaoComecar.disabled = false;
    }
  });

  conteudo.append(formulario);
  atualizarResumo();
}
