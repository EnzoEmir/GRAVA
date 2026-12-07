import {
  anunciar,
  chamarApi,
  criarAlertaDeErro,
  criarCabecalhoDaTela,
  criarElemento,
  formatarData,
  formatarPercentual,
} from "../utilidades.js";

export async function renderizarEstatisticas(conteudo) {
  conteudo.append(...criarCabecalhoDaTela("Estatísticas", "Seu desempenho por material, por tópico e ao longo dos dias."));
  const area = criarElemento("div");
  conteudo.append(area);

  async function carregar() {
    try {
      const [estatisticas, dadosReportes] = await Promise.all([chamarApi("/estatisticas"), chamarApi("/reportes")]);
      desenhar(area, estatisticas, dadosReportes.reportes, carregar);
    } catch (erro) {
      area.replaceChildren(criarAlertaDeErro(erro.message));
    }
  }
  await carregar();
}

function desenhar(area, estatisticas, reportes, recarregar) {
  const geral = estatisticas.geral;
  const secoes = [
    criarElemento(
      "dl",
      { classe: "placar" },
      criarItemPlacar("Respostas", String(geral.total_respostas)),
      criarItemPlacar("Acertos", String(geral.acertos)),
      criarItemPlacar("Acerto geral", formatarPercentual(geral.percentual_acerto))
    ),
  ];

  if (geral.total_respostas === 0) {
    secoes.push(criarElemento("p", { classe: "vazio", texto: "Você ainda não respondeu nenhuma questão. Monte uma sessão em Estudar." }));
  } else {
    secoes.push(
      criarSecaoMateriais(estatisticas.por_material, recarregar),
      criarSecaoTopicos(estatisticas.por_topico),
      criarSecaoQuestoes(estatisticas.questoes_mais_erradas),
      criarSecaoDias(estatisticas.por_dia)
    );
  }
  secoes.push(criarSecaoReportes(reportes), criarSecaoZerarTudo(geral.total_respostas, recarregar));
  area.replaceChildren(...secoes);
}

function criarItemPlacar(rotulo, valor) {
  return criarElemento("div", { classe: "item-placar" }, criarElemento("dt", { texto: rotulo }), criarElemento("dd", { texto: valor }));
}

function criarSecao(idTitulo, titulo, descricao, ...filhos) {
  return criarElemento(
    "section",
    { classe: "secao-estatisticas", "aria-labelledby": idTitulo },
    criarElemento("h2", { id: idTitulo, texto: titulo }),
    descricao ? criarElemento("p", { classe: "descricao-tela", texto: descricao }) : null,
    ...filhos
  );
}

function criarTabela(rotuloAcessivel, cabecalhos, linhas) {
  return criarElemento(
    "div",
    { classe: "tabela-rolavel" },
    criarElemento(
      "table",
      { classe: "tabela-dados", "aria-label": rotuloAcessivel },
      criarElemento("thead", {}, criarElemento("tr", {}, cabecalhos.map((cabecalho) => criarElemento("th", { scope: "col", texto: cabecalho })))),
      criarElemento("tbody", {}, linhas)
    )
  );
}

/** Percentual em texto com uma barra só de apoio visual (o número continua escrito). */
function criarCelulaPercentual(percentual) {
  const preenchimento = criarElemento("span", { classe: "barra-preenchimento" });
  preenchimento.style.width = `${percentual ?? 0}%`;
  return criarElemento(
    "td",
    { classe: "celula-percentual" },
    criarElemento("span", { classe: "valor-percentual", texto: formatarPercentual(percentual) }),
    criarElemento("span", { classe: "barra-percentual", "aria-hidden": "true" }, preenchimento)
  );
}

function criarSecaoMateriais(porMaterial, recarregar) {
  const linhas = porMaterial.map((material) =>
    criarElemento(
      "tr",
      { "data-material": material.material_id },
      criarElemento("th", { scope: "row" }, material.titulo, material.eh_exemplo ? criarElemento("span", { classe: "etiqueta", texto: "Exemplo" }) : null),
      criarElemento("td", { texto: String(material.total_respostas) }),
      criarCelulaPercentual(material.percentual_acerto),
      criarElemento("td", { texto: formatarData(material.ultima_vez) }),
      criarElemento(
        "td",
        {},
        material.total_respostas > 0
          ? criarElemento("button", {
              type: "button",
              classe: "botao botao-perigo botao-pequeno",
              texto: "Zerar",
              "aria-label": `Zerar o histórico de ${material.titulo}`,
              aoClick: () => zerarHistorico(material.material_id, `de "${material.titulo}"`, recarregar),
            })
          : null
      )
    )
  );
  return criarSecao(
    "titulo-por-material",
    "Acerto por material",
    null,
    criarTabela("Acerto por material", ["Material", "Respostas", "Acerto", "Último estudo", "Histórico"], linhas)
  );
}

function criarSecaoTopicos(porTopico) {
  const linhas = porTopico.map((topico) =>
    criarElemento(
      "tr",
      {},
      criarElemento(
        "th",
        { scope: "row" },
        criarElemento("a", { href: `#/resumo/${topico.material_id}?topico=${encodeURIComponent(topico.topico_id)}`, texto: topico.topico_nome })
      ),
      criarElemento("td", { texto: topico.material_titulo }),
      criarElemento("td", { texto: String(topico.total_respostas) }),
      criarElemento("td", { texto: String(topico.erros) }),
      criarCelulaPercentual(topico.percentual_acerto)
    )
  );
  return criarSecao(
    "titulo-por-topico",
    "Tópicos onde você mais erra",
    "Do pior para o melhor. Clique no tópico para revisar a seção no resumo.",
    criarTabela("Acerto por tópico, do pior para o melhor", ["Tópico", "Material", "Respostas", "Erros", "Acerto"], linhas)
  );
}

function criarSecaoQuestoes(questoes) {
  if (questoes.length === 0) {
    return criarSecao("titulo-questoes", "Questões que você mais errou", null, criarElemento("p", { texto: "Nenhum erro até agora." }));
  }
  const linhas = questoes.map((questao) =>
    criarElemento(
      "tr",
      {},
      criarElemento("th", { scope: "row", classe: "celula-texto-questao", texto: questao.texto }),
      criarElemento(
        "td",
        {},
        `${questao.material_titulo} · `,
        criarElemento("a", { href: `#/resumo/${questao.material_id}?topico=${encodeURIComponent(questao.topico_id)}`, texto: questao.topico_nome })
      ),
      criarElemento("td", { texto: `${questao.erros} de ${questao.total_respostas}` })
    )
  );
  return criarSecao(
    "titulo-questoes",
    "Questões que você mais errou",
    null,
    criarTabela("Questões que você mais errou", ["Questão", "Material e tópico", "Erros"], linhas)
  );
}

function criarSecaoDias(porDia) {
  const linhas = [...porDia].reverse().map((dia) =>
    criarElemento(
      "tr",
      {},
      criarElemento("th", { scope: "row", texto: formatarData(dia.dia) }),
      criarElemento("td", { texto: String(dia.total_respostas) }),
      criarElemento("td", { texto: String(dia.acertos) }),
      criarCelulaPercentual(dia.percentual_acerto)
    )
  );
  return criarSecao(
    "titulo-por-dia",
    "Evolução por dia",
    "Dias mais recentes primeiro.",
    criarTabela("Acertos por dia", ["Dia", "Respostas", "Acertos", "Acerto"], linhas)
  );
}

function criarSecaoReportes(reportes) {
  if (reportes.length === 0) {
    return criarSecao("titulo-reportes", "Erros reportados", null, criarElemento("p", { texto: "Nenhum reporte pendente." }));
  }
  const slugs = [...new Set(reportes.map((reporte) => reporte.material_id))];
  return criarSecao(
    "titulo-reportes",
    `Erros reportados (${reportes.length} pendente${reportes.length > 1 ? "s" : ""})`,
    `Para conferir e corrigir, rode no Claude Code: ${slugs.map((slug) => `/revisar ${slug}`).join(", ")}`,
    criarElemento(
      "ul",
      { classe: "lista-reportes" },
      reportes.map((reporte) =>
        criarElemento(
          "li",
          { classe: "cartao", "data-reporte": String(reporte.id) },
          criarElemento("p", { classe: "origem-questao", texto: `#${reporte.id} · ${reporte.material_titulo} · ${reporte.questao_id} · ${formatarData(reporte.criado_em)}` }),
          reporte.questao_texto ? criarElemento("p", { classe: "texto-reporte", texto: reporte.questao_texto }) : null,
          criarElemento("p", {}, criarElemento("strong", { texto: "Comentário: " }), reporte.comentario || "(sem comentário)")
        )
      )
    )
  );
}

function criarSecaoZerarTudo(totalRespostas, recarregar) {
  return criarSecao(
    "titulo-zerar",
    "Zerar histórico",
    "Apaga respostas, estatísticas e o estado da repetição espaçada. As questões e os resumos não são afetados.",
    criarElemento("button", {
      type: "button",
      classe: "botao botao-perigo",
      id: "botao-zerar-tudo",
      texto: "Zerar todo o histórico",
      disabled: totalRespostas === 0,
      aoClick: () => zerarHistorico(null, "de todos os materiais", recarregar),
    })
  );
}

async function zerarHistorico(materialId, descricao, recarregar) {
  const confirmou = window.confirm(`Zerar o histórico ${descricao}? Esta ação não pode ser desfeita.`);
  if (!confirmou) return;
  const corpo = materialId ? { confirmar: true, material_id: materialId } : { confirmar: true };
  try {
    const resultado = await chamarApi("/historico/zerar", { metodo: "POST", corpo });
    await recarregar();
    anunciar(`Histórico zerado: ${resultado.respostas_apagadas} resposta(s) apagada(s).`);
  } catch (erro) {
    window.alert(erro.message);
  }
}
