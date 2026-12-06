import { anunciar, chamarApi, criarAlertaDeErro, criarCabecalhoDaTela, criarElemento } from "../utilidades.js";
import {
  LETRAS_ALTERNATIVAS,
  criarAreaReporte,
  criarCorrecao,
  criarLinkParaResumo,
  criarOrigemDaQuestao,
} from "./componentes-questao.js";

export async function renderizarSessao(conteudo, sessaoId) {
  conteudo.append(...criarCabecalhoDaTela("Sessão de estudo"));
  let sessao;
  try {
    sessao = await chamarApi(`/sessoes/${sessaoId}`);
  } catch (erro) {
    conteudo.append(criarAlertaDeErro(erro.message), criarElemento("a", { href: "#/estudar", texto: "Montar uma sessão" }));
    return undefined;
  }
  if (sessao.total === 0) {
    conteudo.append(criarAlertaDeErro("Esta sessão não tem mais questões disponíveis."), criarElemento("a", { href: "#/estudar", texto: "Montar uma sessão" }));
    return undefined;
  }

  const respondidas = new Set(sessao.respondidas);
  let indiceAtual = sessao.questoes.findIndex((questao) => !respondidas.has(questao.questao_id));
  if (indiceAtual === -1) {
    window.location.hash = `#/sessao/${sessaoId}/resultado`;
    return undefined;
  }

  const area = criarElemento("div", { classe: "area-sessao" });
  conteudo.append(area);
  let correcaoAtual = null;
  let enviandoResposta = false;
  let elementos = {};

  const questaoAtual = () => sessao.questoes[indiceAtual];

  function desenharQuestao() {
    const questao = questaoAtual();
    correcaoAtual = null;
    const numero = indiceAtual + 1;
    const tituloQuestao = criarElemento("h2", {
      classe: "enunciado",
      tabindex: "-1",
      texto: questao.tipo === "multipla_escolha" ? questao.enunciado : questao.afirmacao,
    });
    const corpoResposta = criarElemento("div", { classe: "corpo-resposta" });
    const retorno = criarElemento("div", { classe: "retorno-resposta" });
    const acoes = criarElemento("div", { classe: "barra-acoes acoes-questao" });

    if (questao.tipo === "multipla_escolha") {
      corpoResposta.append(
        criarElemento(
          "ol",
          { classe: "lista-alternativas", "aria-label": "Alternativas" },
          questao.alternativas.map((alternativa) =>
            criarElemento(
              "li",
              {},
              criarElemento(
                "button",
                {
                  type: "button",
                  classe: "botao-alternativa",
                  "data-posicao": String(alternativa.posicao),
                  "aria-keyshortcuts": String(alternativa.posicao + 1),
                  aoClick: () => responder(alternativa.posicao),
                },
                criarElemento("span", { classe: "letra", "aria-hidden": "true", texto: LETRAS_ALTERNATIVAS[alternativa.posicao] }),
                criarElemento("span", { classe: "anuncio-leitor-tela", texto: `Alternativa ${LETRAS_ALTERNATIVAS[alternativa.posicao]}: ` }),
                criarElemento("span", { classe: "texto-alternativa", texto: alternativa.texto })
              )
            )
          )
        ),
        criarElemento("p", { classe: "dica-atalhos", texto: "Atalhos: teclas 1 a 4 escolhem a alternativa; Enter vai para a próxima." })
      );
    } else {
      corpoResposta.append(
        criarElemento("p", { classe: "instrucao-vf", texto: "Esta afirmação é verdadeira ou falsa?" }),
        criarElemento(
          "div",
          { classe: "botoes-verdadeiro-falso" },
          criarElemento("button", { type: "button", classe: "botao-alternativa", "data-resposta": "verdadeiro", "aria-keyshortcuts": "V", aoClick: () => responder(true) }, criarElemento("span", { classe: "letra", "aria-hidden": "true", texto: "V" }), criarElemento("span", { texto: "Verdadeiro" })),
          criarElemento("button", { type: "button", classe: "botao-alternativa", "data-resposta": "falso", "aria-keyshortcuts": "F", aoClick: () => responder(false) }, criarElemento("span", { classe: "letra", "aria-hidden": "true", texto: "F" }), criarElemento("span", { texto: "Falso" }))
        ),
        criarElemento("p", { classe: "dica-atalhos", texto: "Atalhos: V para verdadeiro, F para falso; Enter vai para a próxima." })
      );
    }

    const cartao = criarElemento(
      "article",
      { classe: "cartao cartao-questao", "data-questao": questao.questao_id, "data-tipo": questao.tipo },
      criarElemento(
        "div",
        { classe: "progresso-sessao" },
        criarElemento("p", { classe: "contador-questao", texto: `Questão ${numero} de ${sessao.total}` }),
        criarElemento("progress", { max: String(sessao.total), value: String(indiceAtual), "aria-label": `Progresso: ${indiceAtual} de ${sessao.total} respondidas` })
      ),
      criarOrigemDaQuestao(questao),
      tituloQuestao,
      corpoResposta,
      retorno,
      acoes,
      criarAreaReporte(questao.questao_id)
    );
    elementos = { tituloQuestao, corpoResposta, retorno, acoes };
    area.replaceChildren(cartao);
  }

  async function responder(resposta) {
    if (correcaoAtual || enviandoResposta) return;
    enviandoResposta = true;
    for (const botao of elementos.corpoResposta.querySelectorAll("button")) botao.disabled = true;
    try {
      correcaoAtual = await chamarApi(`/sessoes/${sessaoId}/respostas`, {
        metodo: "POST",
        corpo: { questao_id: questaoAtual().questao_id, resposta },
      });
      mostrarCorrecao();
    } catch (erro) {
      for (const botao of elementos.corpoResposta.querySelectorAll("button")) botao.disabled = false;
      elementos.retorno.replaceChildren(criarAlertaDeErro(erro.message));
    } finally {
      enviandoResposta = false;
    }
  }

  function mostrarCorrecao() {
    const ultima = indiceAtual + 1 >= sessao.total;
    const mensagem = criarElemento(
      "p",
      { classe: `resultado-resposta ${correcaoAtual.acertou ? "resultado-acerto" : "resultado-erro"}`, tabindex: "-1" },
      correcaoAtual.acertou ? "✓ Você acertou!" : "✗ Você errou."
    );
    elementos.corpoResposta.replaceChildren(criarCorrecao(correcaoAtual));
    elementos.retorno.replaceChildren(mensagem);
    elementos.acoes.replaceChildren(
      criarElemento("button", {
        type: "button",
        classe: "botao",
        id: "botao-proxima",
        texto: ultima ? "Ver resultado" : "Próxima",
        aoClick: avancar,
      }),
      criarLinkParaResumo(questaoAtual())
    );
    mensagem.focus();
    anunciar(correcaoAtual.acertou ? "Você acertou." : "Você errou.");
  }

  function avancar() {
    if (!correcaoAtual) return;
    if (indiceAtual + 1 >= sessao.total) {
      window.location.hash = `#/sessao/${sessaoId}/resultado`;
      return;
    }
    indiceAtual += 1;
    desenharQuestao();
    elementos.tituloQuestao.focus();
    window.scrollTo(0, 0);
  }

  function aoPressionarTecla(evento) {
    if (evento.ctrlKey || evento.altKey || evento.metaKey) return;
    const alvo = evento.target;
    if (alvo instanceof HTMLElement && alvo.closest("textarea, input, select")) return;
    const questao = questaoAtual();
    const tecla = evento.key.toLowerCase();

    if (tecla === "enter") {
      if (correcaoAtual && !(alvo instanceof HTMLElement && alvo.closest("button, a"))) {
        evento.preventDefault();
        avancar();
      }
      return;
    }
    if (correcaoAtual) return;
    if (questao.tipo === "multipla_escolha" && ["1", "2", "3", "4"].includes(tecla)) {
      const posicao = Number(tecla) - 1;
      if (posicao < questao.alternativas.length) {
        evento.preventDefault();
        responder(posicao);
      }
    } else if (questao.tipo === "verdadeiro_falso" && (tecla === "v" || tecla === "f")) {
      evento.preventDefault();
      responder(tecla === "v");
    }
  }

  document.addEventListener("keydown", aoPressionarTecla);
  desenharQuestao();
  return () => document.removeEventListener("keydown", aoPressionarTecla);
}
