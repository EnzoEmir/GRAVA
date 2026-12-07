import { chamarApi, criarAlertaDeErro, criarCabecalhoDaTela, criarElemento, formatarPercentual } from "../utilidades.js";
import { criarAreaReporte, criarCorrecao, criarLinkParaResumo, criarOrigemDaQuestao } from "./componentes-questao.js";

export async function renderizarResultado(conteudo, sessaoId) {
  conteudo.append(...criarCabecalhoDaTela("Fim da sessão"));
  let resultado;
  try {
    resultado = await chamarApi(`/sessoes/${sessaoId}/resultado`);
  } catch (erro) {
    conteudo.append(criarAlertaDeErro(erro.message));
    return;
  }

  const placar = criarElemento(
    "dl",
    { classe: "placar" },
    criarItemPlacar("Acertos", String(resultado.total_acertos), "placar-acertos"),
    criarItemPlacar("Erros", String(resultado.total_erros), "placar-erros"),
    criarItemPlacar("Aproveitamento", formatarPercentual(resultado.percentual_acerto), "placar-percentual")
  );
  const avisoIncompleta =
    resultado.total_respondidas < resultado.total_questoes
      ? criarElemento("p", {
          classe: "descricao-tela",
          texto: `Você respondeu ${resultado.total_respondidas} de ${resultado.total_questoes} questões desta sessão.`,
        })
      : null;

  const botaoRefazer = criarElemento("button", {
    type: "button",
    classe: "botao",
    id: "botao-refazer-erradas",
    texto: `Refazer só as que errei (${resultado.erradas.length})`,
    disabled: resultado.erradas.length === 0,
  });
  const areaErro = criarElemento("div");
  botaoRefazer.addEventListener("click", async () => {
    botaoRefazer.disabled = true;
    try {
      const novaSessao = await chamarApi(`/sessoes/${sessaoId}/refazer-erradas`, { metodo: "POST" });
      window.location.hash = `#/sessao/${novaSessao.sessao_id}`;
    } catch (erro) {
      areaErro.replaceChildren(criarAlertaDeErro(erro.message));
      botaoRefazer.disabled = false;
    }
  });

  conteudo.append(placar);
  if (avisoIncompleta) conteudo.append(avisoIncompleta);
  conteudo.append(
    criarElemento(
      "div",
      { classe: "barra-acoes" },
      botaoRefazer,
      criarElemento("a", { classe: "botao botao-secundario", href: "#/estudar", texto: "Montar nova sessão" }),
      criarElemento("a", { classe: "botao botao-discreto", href: "#/estatisticas", texto: "Ver estatísticas" })
    ),
    areaErro
  );

  if (resultado.erradas.length === 0) {
    conteudo.append(
      criarElemento("p", {
        classe: "alerta alerta-sucesso",
        texto: resultado.total_respondidas ? "Você não errou nenhuma questão. Muito bem!" : "Nenhuma questão foi respondida.",
      })
    );
    return;
  }
  conteudo.append(
    criarElemento("h2", { texto: "Questões que você errou" }),
    criarElemento(
      "ol",
      { classe: "lista-erradas" },
      resultado.erradas.map((correcao) =>
        criarElemento(
          "li",
          { classe: "cartao cartao-questao", "data-questao": correcao.questao_id },
          criarOrigemDaQuestao(correcao),
          criarElemento("h3", { classe: "enunciado", texto: correcao.tipo === "multipla_escolha" ? correcao.enunciado : correcao.afirmacao }),
          criarCorrecao(correcao),
          criarElemento("div", { classe: "barra-acoes" }, criarLinkParaResumo(correcao)),
          criarAreaReporte(correcao.questao_id)
        )
      )
    )
  );
}

function criarItemPlacar(rotulo, valor, classe) {
  return criarElemento(
    "div",
    { classe: `item-placar ${classe}` },
    criarElemento("dt", { texto: rotulo }),
    criarElemento("dd", { texto: valor })
  );
}
