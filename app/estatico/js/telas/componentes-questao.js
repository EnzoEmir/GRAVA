import { chamarApi, criarElemento } from "../utilidades.js";

export const LETRAS_ALTERNATIVAS = ["A", "B", "C", "D"];

export function criarOrigemDaQuestao(questao) {
  return criarElemento(
    "p",
    { classe: "origem-questao" },
    criarElemento("span", { texto: questao.material_titulo }),
    " · ",
    criarElemento("span", { texto: `Tópico: ${questao.topico_nome}` })
  );
}

export function criarLinkParaResumo(questao) {
  return criarElemento("a", {
    href: `#/resumo/${questao.material_id}?topico=${encodeURIComponent(questao.topico_id)}`,
    target: "_blank",
    rel: "noopener",
    classe: "link-resumo",
    texto: "Ver no resumo (abre em nova aba)",
  });
}

/** Questão já corrigida: marca a correta e a escolhida (com texto, não só cor) e mostra todas as explicações. */
export function criarCorrecao(correcao) {
  const bloco = criarElemento("div", { classe: "correcao" });
  if (correcao.tipo === "multipla_escolha") {
    bloco.append(
      criarElemento(
        "ol",
        { classe: "lista-alternativas lista-corrigida", "aria-label": "Alternativas corrigidas" },
        correcao.alternativas.map((alternativa) => criarAlternativaCorrigida(alternativa))
      )
    );
    return bloco;
  }

  const rotulo = (valor) => (valor ? "Verdadeiro" : "Falso");
  bloco.append(
    criarElemento(
      "dl",
      { classe: "respostas-verdadeiro-falso" },
      criarElemento("dt", { texto: "Sua resposta" }),
      criarElemento("dd", { classe: correcao.acertou ? "texto-sucesso" : "texto-erro", texto: `${correcao.acertou ? "✓" : "✗"} ${rotulo(correcao.resposta_dada)}` }),
      criarElemento("dt", { texto: "Resposta correta" }),
      criarElemento("dd", { texto: rotulo(correcao.resposta_correta) })
    ),
    criarElemento("p", { classe: "explicacao" }, criarElemento("strong", { texto: "Explicação: " }), correcao.explicacao)
  );
  if (correcao.versao_corrigida) {
    bloco.append(
      criarElemento(
        "p",
        { classe: "versao-corrigida" },
        criarElemento("strong", { texto: "Versão corrigida: " }),
        correcao.versao_corrigida
      )
    );
  }
  return bloco;
}

function criarAlternativaCorrigida(alternativa) {
  const marcadores = [];
  if (alternativa.correta) marcadores.push(criarElemento("span", { classe: "marcador marcador-correta", texto: "✓ Correta" }));
  if (alternativa.escolhida) {
    marcadores.push(
      criarElemento("span", {
        classe: `marcador ${alternativa.correta ? "marcador-correta" : "marcador-errada"}`,
        texto: alternativa.correta ? "Sua resposta" : "✗ Sua resposta",
      })
    );
  }
  const classes = ["alternativa-corrigida"];
  if (alternativa.correta) classes.push("alternativa-correta");
  else if (alternativa.escolhida) classes.push("alternativa-errada");
  return criarElemento(
    "li",
    { classe: classes.join(" ") },
    criarElemento(
      "div",
      { classe: "cabeca-alternativa" },
      criarElemento("span", { classe: "letra", "aria-hidden": "true", texto: LETRAS_ALTERNATIVAS[alternativa.posicao] }),
      criarElemento("span", { classe: "texto-alternativa" }, criarElemento("span", { classe: "anuncio-leitor-tela", texto: `Alternativa ${LETRAS_ALTERNATIVAS[alternativa.posicao]}: ` }), alternativa.texto),
      criarElemento("span", { classe: "marcadores" }, marcadores)
    ),
    criarElemento(
      "p",
      { classe: "explicacao" },
      criarElemento("strong", { texto: alternativa.correta ? "Por que está correta: " : "Por que está errada: " }),
      alternativa.explicacao
    )
  );
}

export function criarAreaReporte(questaoId) {
  const area = criarElemento("div", { classe: "area-reporte" });
  const botaoAbrir = criarElemento("button", { type: "button", classe: "botao botao-discreto botao-pequeno", texto: "Reportar erro nesta questão" });
  const idCampo = `comentario-${questaoId}`;
  const campo = criarElemento("textarea", { id: idCampo, rows: "3", maxlength: "2000" });
  const mensagem = criarElemento("p", { classe: "mensagem-reporte", role: "status" });
  const formulario = criarElemento(
    "form",
    { classe: "formulario-reporte", hidden: true },
    criarElemento("label", { for: idCampo, texto: "O que parece errado? (opcional)" }),
    campo,
    criarElemento(
      "div",
      { classe: "barra-acoes" },
      criarElemento("button", { type: "submit", classe: "botao botao-pequeno", texto: "Enviar reporte" }),
      criarElemento("button", {
        type: "button",
        classe: "botao botao-discreto botao-pequeno",
        texto: "Cancelar",
        aoClick: () => {
          formulario.hidden = true;
          botaoAbrir.hidden = false;
          botaoAbrir.focus();
        },
      })
    )
  );
  botaoAbrir.addEventListener("click", () => {
    formulario.hidden = false;
    botaoAbrir.hidden = true;
    campo.focus();
  });
  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    try {
      await chamarApi("/reportes", { metodo: "POST", corpo: { questao_id: questaoId, comentario: campo.value } });
      formulario.remove();
      mensagem.textContent = "Obrigado! O reporte foi salvo e aparece em Estatísticas; o /revisar vai conferir a questão.";
    } catch (erro) {
      mensagem.textContent = `Não foi possível salvar o reporte: ${erro.message}`;
    }
  });
  area.append(botaoAbrir, formulario, mensagem);
  return area;
}
