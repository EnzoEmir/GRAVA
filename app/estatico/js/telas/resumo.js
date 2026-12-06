import { chamarApi, criarAlertaDeErro, criarElemento } from "../utilidades.js";

export async function renderizarResumo(conteudo, slug, consulta) {
  let dados;
  try {
    dados = await chamarApi(`/materiais/${encodeURIComponent(slug)}/resumo`);
  } catch (erro) {
    conteudo.append(
      criarElemento("h1", { classe: "titulo-tela", tabindex: "-1", texto: "Resumo" }),
      criarAlertaDeErro(erro.message),
      criarElemento("a", { href: "#/", texto: "Voltar para os materiais" })
    );
    return;
  }

  const textoResumo = criarElemento("article", { classe: "texto-resumo", "aria-label": `Resumo: ${dados.titulo}` });
  // HTML gerado no servidor a partir do resumo.md e sanitizado lá (só tags de texto, sem scripts nem eventos).
  textoResumo.innerHTML = dados.html;
  if (!textoResumo.querySelector("h1")) {
    textoResumo.prepend(criarElemento("h1", { texto: dados.titulo }));
  }
  textoResumo.querySelector("h1").setAttribute("tabindex", "-1");

  const irParaSecao = (ancora) => {
    const alvo = ancora ? textoResumo.querySelector(`#${CSS.escape(ancora)}`) : null;
    if (!alvo) return false;
    alvo.scrollIntoView({ block: "start" });
    alvo.setAttribute("tabindex", "-1");
    alvo.focus({ preventScroll: true });
    alvo.classList.remove("destaque-secao");
    void alvo.offsetWidth; // força o navegador a reiniciar a animação de destaque
    alvo.classList.add("destaque-secao");
    window.history.replaceState(null, "", `#/resumo/${slug}?secao=${encodeURIComponent(ancora)}`);
    return true;
  };

  const sumario = criarElemento(
    "nav",
    { classe: "sumario", "aria-label": "Sumário do resumo" },
    criarElemento("h2", { texto: "Sumário" }),
    criarElemento(
      "ol",
      {},
      dados.sumario.map((item) =>
        criarElemento(
          "li",
          { classe: `nivel-${item.nivel}` },
          criarElemento("a", {
            href: `#/resumo/${slug}?secao=${encodeURIComponent(item.ancora)}`,
            texto: item.texto,
            aoClick: (evento) => {
              evento.preventDefault();
              irParaSecao(item.ancora);
            },
          })
        )
      )
    )
  );

  conteudo.append(
    criarElemento("p", {}, criarElemento("a", { href: "#/", texto: "← Voltar para os materiais" })),
    criarElemento("div", { classe: "layout-resumo" }, sumario, textoResumo)
  );

  const ancoraPedida = consulta.get("secao") ?? dados.ancoras_topicos[consulta.get("topico")];
  if (!irParaSecao(ancoraPedida)) {
    textoResumo.querySelector("h1").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}
