"use strict";
/* F1.8 - painel/static/painel/nucleo.js
   Complementa console.js (Parte 1): estados de tarefa, confirmação, acompanhamento
   de tarefas por identificador e tabelas simples. Carregado pelo base.html novo. */

Object.assign(SELOS, {
  solicitada: ["…", "Solicitada", "info"],
  em_execucao: ["↻", "Em execução", "info"],
  concluida: ["✔", "Concluída", "ok"],
  falha: ["✖", "Falha", "erro"],
  desconhecido: ["?", "Resultado desconhecido", "aviso"],
  sucesso: ["✔", "Sucesso", "ok"],
  recusado: ["⛔", "Recusado", "erro"],
  disponivel: ["●", "Disponível", "ok"],
  em_criacao: ["↻", "Em criação", "info"],
  iniciando: ["↻", "Iniciando", "info"],
  desligada: ["○", "Desligada", "neutro"],
  em_exclusao: ["↻", "Em exclusão", "info"],
  excluida: ["–", "Excluída", "neutro"],
});

/* Gera a chave de idempotência de um formulário: repetir o clique não duplica a tarefa */
function novaChave() {
  return (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()).replace(/-/g, "");
}

/* Confirmação acessível (dialog nativo). Devolve Promise<boolean>. */
function confirmar(titulo, texto, rotuloOk = "Confirmar") {
  return new Promise((resolve) => {
    const dlg = h("dialog", {"aria-labelledby": "dlg-tit"},
      h("h3", {id: "dlg-tit"}, titulo), h("p", {}, texto),
      h("form", {method: "dialog"},
        h("button", {class: "btn sec", value: "nao"}, "Cancelar"), " ",
        h("button", {class: "btn", value: "sim"}, rotuloOk)));
    document.body.append(dlg);
    dlg.addEventListener("close", () => { resolve(dlg.returnValue === "sim"); dlg.remove(); }, {once: true});
    dlg.showModal();
  });
}

/* Acompanha uma tarefa até terminar. aoMudar(t) é chamado a cada consulta. */
async function acompanharTarefa(id, aoMudar, intervaloMs = 2000) {
  for (;;) {
    let t;
    try { t = await api("/api/tarefas/" + id + "/"); }
    catch (e) { await new Promise((r) => setTimeout(r, intervaloMs)); continue; }
    if (aoMudar) aoMudar(t);
    if (!["solicitada", "em_execucao"].includes(t.estado)) {
      const tipo = t.estado === "concluida" ? "ok" : t.estado === "falha" ? "erro" : "aviso";
      notificar(tipo, t.tipo + " " + t.recurso + ": " + (SELOS[t.estado] || [])[1] +
        (t.erro ? " — " + t.erro : ""));
      return t;
    }
    await new Promise((r) => setTimeout(r, intervaloMs));
  }
}

/* Linha de status de tarefa: "↻ Em execução · id abc… · 1,2 s" */
function linhaTarefa(t) {
  return h("span", {}, selo(t.estado), " ",
    h("small", {}, "tarefa ", h("code", {}, t.id.slice(0, 8)),
      t.duracao_ms != null ? " · " + (t.duracao_ms / 1000).toFixed(1) + " s" : ""));
}

/* Envia um POST que cria tarefa e acompanha; devolve a tarefa final */
async function executarTarefa(url, campos, alvoStatus) {
  const t = await post(url, Object.assign({chave_idempotencia: novaChave()}, campos));
  if (alvoStatus) alvoStatus.replaceChildren(linhaTarefa(t));
  return acompanharTarefa(t.id, (x) => { if (alvoStatus) alvoStatus.replaceChildren(linhaTarefa(x)); });
}

/* Tabela a partir de linhas (arrays de nós/textos) */
function preencherTabela(tbody, linhas, colunas, vazio = "Nenhum registro.") {
  tbody.replaceChildren();
  if (!linhas.length) {
    tbody.append(h("tr", {}, h("td", {colspan: colunas, class: "vazio"}, vazio)));
    return;
  }
  for (const l of linhas) tbody.append(h("tr", {}, ...l.map((c) => h("td", {}, c))));
}
