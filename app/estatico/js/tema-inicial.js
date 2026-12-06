// Roda antes da página aparecer, para não piscar o tema errado.
(function aplicarTemaSalvo() {
  const temaSalvo = localStorage.getItem("grava-tema");
  if (temaSalvo === "claro" || temaSalvo === "escuro") {
    document.documentElement.dataset.tema = temaSalvo;
  }
})();
