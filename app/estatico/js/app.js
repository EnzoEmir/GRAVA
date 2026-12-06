import { renderizarMateriais } from "./telas/materiais.js";
import { renderizarResumo } from "./telas/resumo.js";

const rotas = [
  { padrao: /^\/?$/, nome: "materiais", renderizar: (conteudo) => renderizarMateriais(conteudo) },
  {
    padrao: /^\/resumo\/([a-z0-9-]+)$/,
    nome: "materiais",
    renderizar: (conteudo, [slug], consulta) => renderizarResumo(conteudo, slug, consulta),
  },
];

function lerRotaAtual() {
  const [caminho, textoConsulta = ""] = window.location.hash.replace(/^#/, "").split("?");
  return { caminho: caminho || "/", consulta: new URLSearchParams(textoConsulta) };
}

async function rotear() {
  const { caminho, consulta } = lerRotaAtual();
  const conteudo = document.getElementById("conteudo");
  const rota = rotas.find((candidata) => candidata.padrao.test(caminho)) ?? rotas[0];
  const parametros = caminho.match(rota.padrao)?.slice(1) ?? [];

  for (const link of document.querySelectorAll(".navegacao a")) {
    if (link.dataset.rota === rota.nome) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }

  conteudo.replaceChildren();
  await rota.renderizar(conteudo, parametros, consulta);
  const titulo = conteudo.querySelector("h1");
  if (titulo && !consulta.has("secao") && !consulta.has("topico")) {
    titulo.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}

function temaEfetivo() {
  const temaEscolhido = document.documentElement.dataset.tema;
  if (temaEscolhido) return temaEscolhido;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "escuro" : "claro";
}

function atualizarBotaoTema() {
  const botao = document.getElementById("botao-tema");
  const escuro = temaEfetivo() === "escuro";
  botao.textContent = escuro ? "Tema claro" : "Tema escuro";
  botao.setAttribute("aria-pressed", String(escuro));
  botao.setAttribute("aria-label", escuro ? "Mudar para o tema claro" : "Mudar para o tema escuro");
}

function alternarTema() {
  const novoTema = temaEfetivo() === "escuro" ? "claro" : "escuro";
  document.documentElement.dataset.tema = novoTema;
  localStorage.setItem("grava-tema", novoTema);
  atualizarBotaoTema();
}

document.getElementById("botao-tema").addEventListener("click", alternarTema);
document.getElementById("link-pular").addEventListener("click", (evento) => {
  evento.preventDefault();
  document.getElementById("conteudo").focus();
});
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", atualizarBotaoTema);
window.addEventListener("hashchange", rotear);

atualizarBotaoTema();
rotear();
