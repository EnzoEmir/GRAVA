export class ErroDaApi extends Error {
  constructor(mensagem, codigoHttp) {
    super(mensagem);
    this.codigoHttp = codigoHttp;
  }
}

export async function chamarApi(caminho, { metodo = "GET", corpo } = {}) {
  const opcoes = { method: metodo, headers: {} };
  if (corpo !== undefined) {
    opcoes.headers["Content-Type"] = "application/json";
    opcoes.body = JSON.stringify(corpo);
  }
  const resposta = await fetch(`/api${caminho}`, opcoes);
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    const detalhe = typeof dados.detail === "string" ? dados.detail : "Não foi possível concluir a operação.";
    throw new ErroDaApi(detalhe, resposta.status);
  }
  return dados;
}

/** Cria um elemento; texto sempre via textContent, para nunca interpretar dados como HTML. */
export function criarElemento(tag, atributos = {}, ...filhos) {
  const elemento = document.createElement(tag);
  for (const [nome, valor] of Object.entries(atributos)) {
    if (valor === undefined || valor === null || valor === false) continue;
    if (nome === "classe") elemento.className = valor;
    else if (nome === "texto") elemento.textContent = valor;
    else if (nome.startsWith("ao")) elemento.addEventListener(nome.slice(2).toLowerCase(), valor);
    else elemento.setAttribute(nome, valor === true ? "" : valor);
  }
  for (const filho of filhos.flat()) {
    if (filho === null || filho === undefined || filho === false) continue;
    elemento.append(filho instanceof Node ? filho : document.createTextNode(String(filho)));
  }
  return elemento;
}

export function formatarPercentual(valor) {
  return valor === null || valor === undefined ? "—" : `${valor.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
}

export function formatarData(textoIso) {
  if (!textoIso) return "nunca";
  const [ano, mes, dia] = textoIso.slice(0, 10).split("-");
  return `${dia}/${mes}/${ano}`;
}

export function anunciar(mensagem) {
  const regiao = document.getElementById("anuncios");
  regiao.textContent = "";
  window.setTimeout(() => {
    regiao.textContent = mensagem;
  }, 50);
}

export function criarAlertaDeErro(mensagem) {
  return criarElemento("div", { classe: "alerta alerta-erro", role: "alert", texto: mensagem });
}

export function criarCabecalhoDaTela(titulo, descricao) {
  const elementos = [criarElemento("h1", { classe: "titulo-tela", tabindex: "-1", texto: titulo })];
  if (descricao) elementos.push(criarElemento("p", { classe: "descricao-tela", texto: descricao }));
  return elementos;
}

export function lerPreferencia(chave, valorPadrao) {
  const valor = localStorage.getItem(`grava-${chave}`);
  return valor === null ? valorPadrao : JSON.parse(valor);
}

export function salvarPreferencia(chave, valor) {
  localStorage.setItem(`grava-${chave}`, JSON.stringify(valor));
}
