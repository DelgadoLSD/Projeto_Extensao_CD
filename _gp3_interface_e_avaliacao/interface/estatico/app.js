"use strict";
// Tela do CRIS. Todo texto entra como texto (nunca como HTML): as notícias e as
// respostas do modelo vêm de fora e não são confiáveis.

// ---- Ferramentas ------------------------------------------------------------

const $tela = document.getElementById("tela");

/** Cria um elemento: h("p", {class: "nota"}, "texto", outroElemento). */
function h(tag, atributos = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(atributos)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "vars") for (const [n, x] of Object.entries(v)) e.style.setProperty(n, x);
    else if (k === "value") e.value = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...filhos.flat(Infinity).filter((f) => f != null && f !== false));
  return e;
}

const guardado = {
  ler(k) { try { return localStorage.getItem("cris-" + k); } catch { return null; } },
  por(k, v) { try { localStorage.setItem("cris-" + k, v); } catch { /* sem armazenamento */ } },
};

async function pedir(caminho, parametros = {}, corpo) {
  const q = new URLSearchParams(parametros).toString();
  let r;
  try {
    r = await fetch("/api/" + caminho + (q ? "?" + q : ""), corpo && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo),
    });
  } catch {
    throw new Error("O programa da interface não está respondendo. Veja se ele ainda está aberto no terminal.");
  }
  const dado = await r.json();
  if (!r.ok) throw Object.assign(new Error(dado.erro), dado);
  return dado;
}

const milhar = (n) => n.toLocaleString("pt-BR");
const plural = (n, um, varios) => `${milhar(n)} ${n === 1 ? um : varios}`;
const pct = (v) => (v == null ? "–" : Math.round(v * 100) + "%");
const enumerar = (vs) => new Intl.ListFormat("pt-BR").format(vs);
const diaCurto = (iso) => iso.slice(8, 10) + "/" + iso.slice(5, 7);
const diaLongo = (iso) => diaCurto(iso) + "/" + iso.slice(0, 4);
const semAcento = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

const R = "potencialmente_relevante", I = "inconclusiva", N = "nao_relevante";
const SIGLA = { [R]: "r", [I]: "i", [N]: "n" };
const ROTULO = { r: "Potencialmente relevante", i: "Inconclusiva", n: "Não relevante", x: "Sem resposta válida" };
const sigla = (classe) => SIGLA[classe] || "x";
const quadrado = (s, extra = "") => h("span", { class: `q ${s} ${extra}`, "aria-hidden": "true" });
const classe = (c) => h("span", { class: "classe " + sigla(c) }, quadrado(sigla(c)), ROTULO[sigla(c)]);
const hrefNoticia = (rodada, id) => `#/noticia/${encodeURIComponent(rodada)}/${encodeURIComponent(id)}`;
const linkSeguro = (l) => (/^https?:\/\//i.test(l || "") ? l : null);

const SVG = "http://www.w3.org/2000/svg";
function svg(tag, atributos, ...filhos) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  e.append(...filhos);
  return e;
}

const ICONES = {
  esquerda: "M14.5 5.5 8 12l6.5 6.5", direita: "M9.5 5.5 16 12l-6.5 6.5", baixo: "M5.5 9.5 12 16l6.5-6.5", fechar: "M6.5 6.5l11 11M17.5 6.5l-11 11",
  busca: "M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.3 15.3 20 20", fora: "M8 6.5h9.5V16M17.5 6.5 7 17",
  calendario: "M6.5 5.5h11a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-10a2 2 0 0 1 2-2zM4.5 10h15M8.5 3.5v4M15.5 3.5v4",
  sol: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4",
  lua: "M19.5 14.2A8 8 0 0 1 9.8 4.5a8 8 0 1 0 9.7 9.7z",
};
const icone = (nome) => svg("svg", { viewBox: "0 0 24 24", class: "icone " + nome, "aria-hidden": "true" }, svg("path", { d: ICONES[nome] }));

/** O símbolo do CRIS com só os quadrados de algumas classes acesos. */
const simbolo = (acesos) => svg("svg", { viewBox: "0 0 34 34", class: "simbolo", "aria-hidden": "true" },
  ...[["n", 0, 24], ["n", 12, 24], ["n", 24, 24], ["n", 12, 12], ["i", 24, 12], ["r", 24, 0]].map(([s, x, y]) =>
    svg("rect", { x, y, width: 10, height: 10, rx: 2, class: `q-${s}${acesos.includes(s) ? "" : " apagado"}` })));

/** O sinal de revisão: círculo laranja vazio enquanto falta revisar; verde, com o visto, depois. */
function selo(revisada) {
  const nome = revisada ? "Revisada" : "Ainda não revisada";
  return svg("svg", { viewBox: "0 0 24 24", class: "selo" + (revisada ? " feito" : ""), role: "img", "aria-label": nome }, svg("title", {}, nome),
    svg("circle", { cx: 12, cy: 12, r: 9.4 }), svg("path", { d: "M7.9 12.3 10.8 15.1l5.3-6" }));
}

const cartao = (atributos, ...filhos) => h("section", { class: "cartao", ...atributos }, ...filhos);

/** Põe em um grupo de opções um fundo que desliza até a escolhida. Devolve a função que o move. */
function comPilula(trilho) {
  const pilula = h("span", { class: "pilula", "aria-hidden": "true" });
  let pronta = false;
  trilho.prepend(pilula);
  function mover(animar = true) {
    const antes = pronta && pilula.getBoundingClientRect(); // onde ela está na tela, mesmo no meio de um deslize
    const alvo = trilho.querySelector('[aria-pressed="true"], [aria-current]');
    pilula.hidden = !alvo;
    if (!alvo?.offsetWidth) return;
    const { offsetLeft: x, offsetTop: y, offsetWidth: largura, offsetHeight: altura } = alvo, fim = `translate(${x}px, ${y}px)`;
    for (const a of pilula.getAnimations()) a.cancel();
    for (const [k, v] of Object.entries({ transform: fim, width: largura + "px", height: altura + "px" })) pilula.style.setProperty(k, v);
    pronta = true;
    if (!antes?.width || !animar || calmo()) return; // na primeira vez e ao mudar o tamanho da tela, só aparece no lugar
    const agora = pilula.getBoundingClientRect(), [dx, dy] = [antes.left - agora.left, antes.top - agora.top];
    if (Math.abs(dx) + Math.abs(dy) + Math.abs(antes.width - largura) < 1) return;
    // Só transform: o navegador desliza isto por conta própria, sem travar enquanto a tela nova é montada.
    pilula.animate([{ transform: `translate(${x + dx}px, ${y + dy}px) scale(${antes.width / largura}, ${antes.height / altura})` }, { transform: fim }],
      { duration: 400, easing: "cubic-bezier(.25, 1, .35, 1)" });
  }
  new ResizeObserver(() => mover(false)).observe(trilho);
  return mover;
}

/** Caixa que abre embaixo de um botão. Fecha com Esc, com um clique fora ou por quem a montou. */
function flutuante(botao, montar, lado = "esquerda") {
  const el = h("div", { class: "flutuante " + lado, hidden: true });
  const fora = (e) => { if (!el.contains(e.target) && !botao.contains(e.target)) fechar(); };
  const tecla = (e) => { if (e.key === "Escape") { e.stopPropagation(); fechar(); botao.focus(); } };
  const ouvir = (como) => { document[como]("pointerdown", fora); document[como]("keydown", tecla, true); };
  function fechar() {
    if (el.hidden) return;
    el.hidden = true;
    botao.setAttribute("aria-expanded", "false");
    ouvir("removeEventListener");
  }
  botao.setAttribute("aria-expanded", "false");
  botao.addEventListener("click", () => {
    if (!el.hidden) { fechar(); return; }
    el.replaceChildren(montar());
    el.hidden = false;
    botao.setAttribute("aria-expanded", "true");
    el.scrollIntoView({ block: "nearest", behavior: "smooth" }); // perto do fim da janela, abriria fora da vista
    ouvir("addEventListener");
  });
  return { el, fechar };
}

/** Recado no pé da página, com um botão para voltar atrás. Some sozinho ou quando a tela muda. */
let recado = null;
function avisar(texto, acao, nome = "Desfazer") {
  recado?.remove();
  const este = recado = h("div", { class: "recado", role: "status" }, h("span", {}, texto),
    acao && h("button", { type: "button", class: "ligacao", onclick: () => { este.remove(); acao(); } }, nome));
  document.body.append(este);
  setTimeout(() => este.remove(), 7000);
}

const calmo = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Entra deslizando: 1 vem da direita, -1 da esquerda. */
function deslizarPara(el, sentido) {
  if (!sentido || calmo()) return;
  el.animate([{ opacity: 0, transform: `translateX(${sentido * 32}px)` }, { opacity: 1, transform: "none" }], { duration: 260, easing: "cubic-bezier(.32, .72, 0, 1)" });
}

function cabeca(titulo, guia) {
  return h("div", { class: "pilha" }, h("h1", {}, titulo), guia && h("p", { class: "guia" }, guia));
}

function tabela(colunas, linhas, { numericas = [], classe: cl } = {}) {
  const num = (i) => (numericas.includes(i) ? "num" : null);
  return h("div", { class: "rolagem" }, h("table", { class: cl },
    h("thead", {}, h("tr", {}, colunas.map((c, i) => h("th", { scope: "col", class: num(i) }, c)))),
    h("tbody", {}, linhas.map((l) => h("tr", {}, l.map((c, i) =>
      i === 0 ? h("th", { scope: "row" }, c) : c instanceof Element && c.tagName === "TD" ? c : h("td", { class: num(i) }, c)))))));
}

function seletor(id, rotulo, rodadas, atual, mudar) {
  return [h("label", { for: id }, rotulo),
    h("select", { id, onchange: (e) => mudar(e.target.value) },
      rodadas.map((r) => h("option", { value: r.id, selected: r.id === atual }, r.nome)))];
}

// ---- Rodada em uso ----------------------------------------------------------

/** Rodadas do servidor e a escolhida, ou null se ainda não há nenhuma (e mostra como criar). */
async function carregarRodadas() {
  const { rodadas, com_erro, coletadas } = await pedir("rodadas");
  if (!rodadas.length) { // a primeira vez que alguém abre o site
    const aviso = coletadas
      ? cabeca(plural(coletadas, "notícia coletada", "notícias coletadas"), "Agora falta a IA ler cada uma. Elas aparecem aqui conforme ficam prontas: atualize a página para ver as novas.")
      : cabeca("Ainda não há notícias", "Elas aparecem aqui depois da primeira coleta, assim que a IA ler cada uma.");
    return { vazio: [cartao({ class: "cartao abertura vazia" }, aviso, simbolo("rixn")), ...avisosDeErro(com_erro)] };
  }
  const atual = rodadas.find((r) => r.id === guardado.ler("rodada")) || rodadas[0];
  return { rodadas, atual, com_erro };
}

const avisosDeErro = (lista) => lista.map((x) =>
  h("p", { class: "erro" }, `A rodada ${x.id} não pôde ser lida: ${x.erro}`));

function barraDaRodada({ rodadas, atual, com_erro }, ...aoLado) {
  return h("div", { class: "pilha" },
    h("div", { class: "rodada" },
      seletor("rodada", "Rodada", rodadas, atual.id, (id) => { guardado.por("rodada", id); navegar(); }),
      atual.simulada && h("span", { class: "nota" }, "Análise simulada: ainda não vale como resultado."), aoLado),
    avisosDeErro(com_erro));
}

/** Botões de resposta única que salvam no clique; clicar de novo desmarca. */
function resposta(opcoes, valor, enviar) {
  const aviso = h("p", { class: "nota", role: "status" });
  const botoes = opcoes.map(([v, nome]) => h("button", { type: "button", class: "opcao", "data-v": v,
    onclick: () => { valor = valor === v ? "" : v; marcar(); salvar(); } }, nome));
  const marcar = () => botoes.forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === valor));
  let fila = Promise.resolve(); // um salvamento por vez, para o último clique valer
  function salvar() {
    const enviado = valor;
    aviso.className = "nota";
    aviso.textContent = "Salvando…";
    fila = fila.then(() => enviar(enviado)).then(
      () => { aviso.className = "nota"; aviso.textContent = "Salvo"; },
      (e) => { aviso.className = "erro"; aviso.textContent = "Não foi salvo. " + e.message; });
  }
  marcar();
  return { botoes, aviso, salvar };
}

// ---- Analisar link ----------------------------------------------------------

async function telaAnalisar() {
  const saida = h("div", { class: "pilha", "aria-live": "polite" });
  const link = h("input", { id: "link", type: "url", inputmode: "url", autocomplete: "off", placeholder: "https://" });
  const botao = h("button", { type: "submit", class: "botao" }, "Analisar");

  const erro = h("p", { class: "erro", role: "alert" });
  const mostrarErro = (e) => { saida.replaceChildren(); erro.textContent = e.message; };
  async function enviar(corpo) {
    erro.textContent = "";
    botao.disabled = true;
    saida.replaceChildren(cartao({ class: "cartao esperando" }, simbolo("rixn"), h("h2", {}, "Analisando a notícia…"), h("p", { class: "guia" }, "O modelo costuma levar cerca de um minuto.")));
    try {
      const n = await pedir("analisar", {}, corpo);
      saida.replaceChildren(h("section", { class: "cartao resultado" }, classe(n.classe), h("h2", {}, n.titulo ? entreAspas(n.titulo) : n.evento || "Notícia sem título"),
        h("p", { class: "guia" }, [n.doenca.join(", "), n.local.join(", ")].filter(Boolean).join(", em ")),
        n.simulada && h("p", { class: "nota" }, "Análise simulada: ainda não vale como resultado."),
        h("a", { class: "botao", href: hrefNoticia("avulsas", n.id) }, "Ver análise")));
    } catch (e) {
      if (e.coleta) colar(e.message); else mostrarErro(e);
    } finally {
      botao.disabled = false;
    }
  }
  function colar(motivo) {
    const titulo = h("input", { id: "titulo" }), texto = h("textarea", { id: "texto", rows: 8, required: true });
    saida.replaceChildren(h("form", { class: "cartao pilha", onsubmit: (e) => {
      e.preventDefault();
      if (!texto.value.trim()) { texto.focus(); return; }
      enviar({ link: linkSeguro(link.value.trim()) || "", titulo: titulo.value.trim(), texto: texto.value });
    } }, h("h2", {}, motivo ? "Não foi possível ler essa página" : "Colar o texto"),
      h("p", {}, (motivo ? motivo + " " : "") + "Copie o texto da notícia e cole aqui."),
      h("div", { class: "campo" }, h("label", { for: "titulo" }, "Título"), titulo),
      h("div", { class: "campo" }, h("label", { for: "texto" }, "Texto da notícia"), texto),
      h("button", { type: "submit", class: "botao" }, "Analisar texto")));
    titulo.focus();
  }

  return [
    cartao({ class: "cartao analisar" }, cabeca("Viu uma notícia suspeita?", "Cole o link. O CRIS busca o texto e pede a análise ao modelo."),
      h("form", { class: "pilha", novalidate: true, onsubmit: (e) => {
      e.preventDefault();
      const v = link.value.trim();
      if (!linkSeguro(v)) { mostrarErro(new Error("Cole um link que comece com http:// ou https://.")); link.focus(); return; }
      enviar({ link: v });
    } }, h("label", { for: "link" }, "Link da notícia"), h("div", { class: "pedido" }, link, botao), erro,
      h("p", {}, h("button", { type: "button", class: "ligacao", onclick: () => colar() }, "Não tenho o link: colar o texto")))),
    saida,
  ];
}

// ---- Avaliação --------------------------------------------------------------

async function telaAvaliacao() {
  const base = await carregarRodadas();
  if (base.vazio) return base.vazio;
  let a;
  try {
    a = await pedir("avaliacao", { rodada: base.atual.id });
  } catch (e) {
    // Sem isto, a tela de erro some com o seletor e não dá para trocar de rodada.
    console.error(e);
    return [barraDaRodada(base), cabeca("Não dá para avaliar esta rodada", e.message)];
  }
  const cl = a.classificacao;
  const partes = [barraDaRodada(base)];

  const secoes = [];
  if (cl) {
    const m = cl.matriz, rel = cl.por_classe[R];
    const total = rel.na_referencia, achou = m[R][R], alarmes = m[N][R] + m[I][R];
    partes.push(cabeca(
      !total ? "O gabarito não tem notícia relevante"
        : achou === total ? (total === 1 ? "Achou a única notícia relevante" : `Achou todas as ${total} notícias relevantes`)
          : achou === 0 ? (total === 1 ? "Não achou a única notícia relevante" : `Não achou nenhuma das ${total} notícias relevantes`)
            : `Achou ${achou} das ${total} notícias relevantes`,
      (alarmes ? `Deu ${plural(alarmes, "alarme falso", "alarmes falsos")}. ` : "Não deu alarme falso. ")
      + (a.sem_texto ? `${plural(a.sem_texto, "notícia ficou", "notícias ficaram")} de fora por falha na extração do texto. ` : "")
      + `A conta usa ${plural(cl.total, "notícia que tem", "notícias que têm")} gabarito, de ${a.analisadas} analisadas.`
      + (a.gabarito_da_interface ? " O gabarito são as anotações feitas aqui." : "")));
    partes.push(h("dl", { class: "numeros" }, [[rel.recall, "recall das relevantes"], [rel.precisao, "precisão das relevantes"], [cl.f1_macro, "F1 macro"]]
      .map(([v, nome]) => h("div", {}, h("dt", {}, nome), h("dd", {}, pct(v))))));

    const maior = Math.max(...Object.values(m).flatMap((x) => Object.values(x)));
    const lado = maior <= 5 ? 44 : maior <= 20 ? 24 : maior <= 60 ? 14 : 8;
    const celula = (ref, dito) => {
      const n = m[ref][dito], s = dito === "sem_resposta_valida" ? "x" : sigla(dito), certo = ref === dito;
      return n ? h("span", { class: "celula" }, h("span", { class: "grupo", "aria-hidden": "true" },
        Array.from({ length: n }, () => quadrado(s, certo ? "" : "vazado"))), h("b", {}, String(n))) : h("span", { class: "nota" }, "0");
    };
    const CURTO = { [R]: "Relevante", [I]: "Inconclusiva", [N]: "Não relevante", sem_resposta_valida: "Sem resposta" };
    const ditos = [R, I, N, ...(cl.sem_resposta_valida ? ["sem_resposta_valida"] : [])];
    const mat = tabela(["Resposta certa", ...ditos.map((d) => CURTO[d])], [R, I, N].map((ref) => [CURTO[ref], ...ditos.map((d) => celula(ref, d))]), { classe: "matriz" });
    mat.style.setProperty("--lado", lado + "px");
    secoes.push(h("section", { class: "pilha" }, h("h2", {}, "O modelo acertou a classe?"), h("p", { class: "guia" }, "Quadrado cheio é acerto. Vazado é erro."), mat));
    secoes.push(h("section", { class: "pilha" }, h("h2", {}, "Onde errou"),
      a.erros.length ? trocas(a.erros.map((e) => ({ ...e, href: hrefNoticia(base.atual.id, e.id), linhas: [["Certo", e.referencia], ["Modelo", e.modelo]] })))
        : h("p", {}, "Nenhum erro de classe.")));
  } else {
    partes.push(cabeca(a.tem_referencias ? "O gabarito não traz a classe" : "Falta o gabarito",
      a.tem_referencias ? "Sem a classe anotada, não dá para medir os acertos." : "Sem as respostas certas, só dá para medir se o modelo inventou algo."));
    if (!a.tem_referencias) partes.push(h("div", { class: "pilha" }, h("a", { class: "botao", href: "#/anotar" }, "Anotar notícias"),
      h("p", {}, "Se você já tem um arquivo de gabarito, abra a interface assim:"),
      h("p", { class: "codigo" }, h("code", {}, "python -m _gp3_interface_e_avaliacao.interface --referencias <arquivo>"))));
  }

  const f = a.fundamentacao, ev = f.evidencias, val = f.valores_extraidos, j = f.justificativas;
  const falta = ev.total - ev.literal - ev.no_titulo;
  secoes.push(h("div", { class: "lado-a-lado" },
    a.tem_referencias && h("section", { class: "pilha" }, h("h2", {}, "Extraiu certo?"),
      tabela(["Campo", "Acerto"], a.extracao.map((x) => [x.nome, x.anotadas
        ? [x.acerto != null && `${pct(x.acerto)} de ${plural(x.anotadas - x.a_julgar, "notícia", "notícias")}`,
          x.a_julgar && `${x.a_julgar} por julgar`].filter(Boolean).join(", ")
        : h("span", { class: "nota" }, "Sem gabarito")])),
      a.eventos_para_julgar > 0 && h("p", {}, h("a", { href: "#/eventos/" + encodeURIComponent(base.atual.id) }, "Julgar os eventos"))),
    h("section", { class: "pilha" }, h("h2", {}, "Inventou algo?"),
      tabela(["O que foi conferido", "Resultado"], [
        [plural(ev.total, "trecho citado", "trechos citados"), !ev.total ? "–" : falta ? `${falta} não são cópia do texto` : "Todos na notícia"],
        [`${val.total} doenças, locais e datas`, !val.total ? "–" : val.fora_do_texto ? `${val.fora_do_texto} fora do texto` : "Todos no texto"],
        [plural(j.total, "justificativa", "justificativas"), j.julgadas ? `${pct(j.taxa_sustentada)} sustentadas, de ${j.julgadas} julgadas` : "Nenhuma julgada"],
      ]))));
  partes.push(h("a", { class: "botao leve", href: "/api/planilhas?rodada=" + encodeURIComponent(base.atual.id), download: "avaliacao.zip" }, "Baixar planilhas"));
  return [cartao({}, partes), dasRevisoes(a.revisoes), ...secoes];
}

/** As revisões feitas na tela de cada notícia desta rodada. */
function dasRevisoes({ avaliadas, acertou, corrigidos }) {
  if (!avaliadas) return null;
  return h("section", { class: "pilha" }, h("h2", {}, "Revisões das notícias"),
    h("dl", { class: "numeros" }, [[avaliadas, "revisadas"], [acertou, "confirmadas"], [avaliadas - acertou, "corrigidas"]].map(([v, nome]) => h("div", {}, h("dt", {}, nome), h("dd", {}, milhar(v))))),
    corrigidos.length > 0 && tabela(["Campo corrigido", "Vezes"], corrigidos.map(([c, v]) => [CAMPOS[c], milhar(v)])),
    h("p", { class: "nota" }, "Não entram no gabarito: quem revisa já viu a resposta do modelo."));
}

function trocas(itens) {
  return h("ul", { class: "trocas" }, itens.map((x) => h("li", {}, manchete(x.titulo, "a", { href: x.href }),
    h("dl", {}, x.linhas.map(([nome, c]) => [h("dt", {}, nome), h("dd", {}, classe(c))])))));
}

// ---- Julgar eventos ---------------------------------------------------------

const EVENTO = [["correto", "Sim"], ["parcial", "Em parte"], ["incorreto", "Não"]];

async function telaEventos(rodada) {
  const { eventos, simulada } = await pedir("eventos", { rodada });
  const voltar = h("a", { class: "botao leve", href: "#/avaliacao" }, icone("esquerda"), "Voltar para a avaliação");
  if (!eventos.length) return [cartao({}, voltar, cabeca("Nenhum evento para julgar", "Só entram as notícias em que o gabarito e o modelo descrevem um evento."))];
  const valores = new Map(eventos.map((e) => [e.id, e.valor]));
  const $titulo = h("h1", {});
  const contar = () => { $titulo.textContent = `${[...valores.values()].filter(Boolean).length} de ${plural(eventos.length, "evento julgado", "eventos julgados")}`; };
  contar();
  return [
    h("div", { class: "pilha" }, voltar, $titulo,
      h("p", { class: "guia" }, "Compare as duas frases. Vale o sentido: palavras diferentes podem descrever o mesmo evento."),
      simulada && h("p", { class: "nota" }, "Análise simulada: ainda não vale como resultado.")),
    h("ul", { class: "eventos" }, eventos.map((e, i) => {
      const r = resposta(EVENTO, e.valor, async (valor) => {
        await pedir("evento", {}, { rodada, id: e.id, referencia: e.referencia, llm: e.llm, valor });
        valores.set(e.id, valor);
        contar();
      });
      return h("li", { class: "pilha" }, manchete(e.titulo, "a", { href: hrefNoticia(rodada, e.id) }),
        h("dl", { class: "lado-a-lado" },
          h("div", {}, h("dt", {}, "Gabarito"), e.referencia.split(" | ").map((x, k) => h("dd", {}, k > 0 && h("span", { class: "nota" }, "ou "), x))),
          h("div", {}, h("dt", {}, "Modelo"), h("dd", {}, e.llm))),
        h("div", { class: "responder" }, h("p", { class: "rotulo", id: "ev" + i }, "É o mesmo evento?"),
          h("div", { class: "opcoes", role: "group", "aria-labelledby": "ev" + i }, r.botoes), r.aviso));
    })),
  ];
}

// ---- Comparação -------------------------------------------------------------

async function telaComparacao() {
  const base = await carregarRodadas();
  if (base.vazio) return base.vazio;
  const { rodadas } = base;
  if (rodadas.length < 2) {
    return [cartao({}, cabeca("Falta uma segunda rodada", "Para comparar, gere outra rodada com um modelo ou prompt diferente. Com o mock, por exemplo:"),
      h("p", { class: "codigo" }, h("code", {}, "python -m _gp3_interface_e_avaliacao.executar --falhas realistas")))];
  }
  const existe = (id) => rodadas.find((r) => r.id === id);
  const a = existe(guardado.ler("comparar-a")) || rodadas[1];
  let b = existe(guardado.ler("comparar-b")) || rodadas[0];
  if (a === b) b = rodadas.find((r) => r !== a);
  const trocar = (qual, outra) => (id) => {
    guardado.por("comparar-" + qual, id);
    // Escolheu a que já estava do outro lado: as duas trocam de lugar.
    const [minha, dela] = qual === "a" ? [a, b] : [b, a];
    guardado.por("comparar-" + outra, id === dela.id ? minha.id : dela.id);
    navegar();
  };
  const seletores = [h("div", { class: "campo" }, seletor("ra", "Primeira rodada", rodadas, a.id, trocar("a", "b"))),
    h("div", { class: "campo" }, seletor("rb", "Segunda rodada", rodadas, b.id, trocar("b", "a")))];
  let c;
  try {
    c = await pedir("comparacao", { a: a.id, b: b.id });
  } catch (e) {
    return [cartao({}, cabeca("Comparação"), h("div", { class: "lado-a-lado" }, seletores), h("p", { class: "erro" }, `${maiuscula(e.message)}. Escolha duas rodadas que analisaram as mesmas notícias.`))];
  }

  const mudou = c.pares.filter((p) => p.a !== p.b);
  const x = c.contra_a_base;
  const guia = !mudou.length ? "As duas rodadas deram as mesmas classes."
    : !x ? "Sem gabarito, não dá para dizer qual rodada acertou."
      : !x.passou_a_acertar && !x.passou_a_errar ? `Empate nas ${x.noticias} notícias com gabarito.`
        : `Nas ${x.noticias} notícias com gabarito, a segunda passou a acertar ${x.passou_a_acertar} e a errar ${x.passou_a_errar}.`;
  const grade = (lado, campo, rodada) => {
    const n = { r: 0, i: 0, n: 0, x: 0 };
    for (const p of c.pares) n[sigla(p[lado])]++;
    const desc = [plural(n.r, "relevante", "relevantes"), plural(n.i, "inconclusiva", "inconclusivas"), plural(n.n, "não relevante", "não relevantes"), n.x && `${n.x} sem resposta válida`].filter(Boolean).join(", ");
    return h("div", { class: "pilha" }, campo, rodada.simulada && h("p", { class: "nota" }, "Análise simulada: ainda não vale como resultado."),
      h("div", { class: "grade", role: "img", "aria-label": desc },
        c.pares.map((p) => quadrado(sigla(p[lado]), p.a !== p.b ? "mudou" : ""))), h("p", { class: "nota" }, desc));
  };
  return [
    cabeca(mudou.length ? `Discordam em ${mudou.length} das ${c.pares.length} notícias` : `Concordam nas ${c.pares.length} notícias`, guia),
    h("div", { class: "pilha" }, h("div", { class: "lado-a-lado" }, grade("a", seletores[0], a), grade("b", seletores[1], b)),
      h("p", { class: "nota" }, "Cada quadrado é uma notícia, na mesma posição dos dois lados."
        + (mudou.length ? " Com contorno, as que mudaram." : "")
        + (c.fora.some(Boolean) ? " Só entram as notícias que as duas rodadas analisaram." : ""))),
    h("section", { class: "pilha" }, h("h2", {}, "Resultados"),
      tabela(["Medida", "Primeira", "Segunda"], c.linhas.map((l) => [l.nome, ...l.valores.map((v, i) =>
        h("td", { class: "num" + (l.melhor[i] ? " melhor" : "") }, v))]), { numericas: [1, 2] }),
      h("p", { class: "nota" }, "Em destaque, o melhor valor de cada linha.")),
    c.por_categoria.length > 0 && h("section", { class: "pilha" }, h("h2", {}, "Acerto por tipo de notícia"),
      c.tem_categorias ? [h("p", { class: "guia" }, "Quantas classes cada rodada acertou, pela categoria do gabarito."),
        tabela(["Tipo (notícias)", "Primeira", "Segunda"], c.por_categoria.map((l) => [`${l.nome} (${l.noticias})`, ...l.valores.map((v, i) =>
          h("td", { class: "num" + (l.melhor[i] ? " melhor" : "") }, v))]), { numericas: [1, 2] }),
        h("p", { class: "nota" }, "Com poucas notícias, uma só muda muito a porcentagem. Uma notícia pode ter mais de um tipo.")]
        : h("p", {}, "O gabarito não traz as categorias das notícias.")),
    mudou.length > 0 && h("section", { class: "pilha" }, h("h2", {}, "Onde discordam"),
      trocas(mudou.map((p) => ({ titulo: p.titulo, href: hrefNoticia(b.id, p.id),
        linhas: [["Primeira", p.a], ["Segunda", p.b], ...(p.referencia ? [["Certo", p.referencia]] : [])] })))),
  ];
}

// ---- Anotar -----------------------------------------------------------------
// Quem anota não vê a resposta do modelo: ela influenciaria o gabarito.

async function telaAnotar(id) {
  if (id) return telaAnotacao(id);
  const { itens, sem_texto, arquivo } = await pedir("anotacoes");
  if (!itens.length) return [cabeca("Nada para anotar", "O arquivo de notícias não tem nenhuma com texto.")];
  const de = (s) => itens.filter((x) => x.situacao === s);
  const [completas, incompletas] = [de("completa"), de("incompleta")];
  const proxima = itens.find((x) => x.situacao !== "completa");
  const bloco = (titulo, lista) => lista.length > 0 && h("section", { class: "pilha" }, h("h2", {}, `${titulo} (${lista.length})`),
    h("ul", { class: "lista" }, lista.map((x) => h("li", {}, h("a", { href: hrefAnotar(x.id) }, quadrado(x.classe ? sigla(x.classe) : "x"),
      manchete(x.titulo), h("span", { class: "so-leitor" }, x.classe ? ROTULO[sigla(x.classe)] : "Sem classe")))))) ;
  return [
    cartao({}, cabeca(proxima ? `${completas.length} de ${itens.length} notícias anotadas` : `Todas as ${itens.length} notícias anotadas`,
      "Aqui se cria o gabarito: leia a notícia e marque a resposta certa, sem ver a do modelo, para ela não influenciar a sua. É com o gabarito que a tela Avaliação dá as notas."),
      proxima && h("a", { class: "botao", href: hrefAnotar(proxima.id) }, completas.length + incompletas.length ? "Continuar" : "Começar"),
      h("div", { class: "grade muitos", role: "img", "aria-label": `${completas.length} anotadas, ${incompletas.length} incompletas, ${de("vazia").length} por fazer` },
        itens.map((x) => quadrado(x.classe ? sigla(x.classe) : "x", x.situacao === "completa" ? "cheio" : ""))),
      h("p", { class: "nota" }, "Cada quadrado é uma notícia, com a cor da classe que você deu. A ordem é sorteada: as primeiras já formam uma amostra."
        + (sem_texto ? ` ${plural(sem_texto, "notícia sem texto ficou", "notícias sem texto ficaram")} de fora.` : ""))),
    bloco("Incompletas", incompletas),
    bloco("Anotadas", completas),
    completas.length + incompletas.length > 0 && h("section", { class: "pilha" }, h("h2", {}, "Usar como gabarito"),
      h("p", {}, "A tela de Avaliação já usa estas anotações, a menos que a interface tenha sido aberta com --referencias. Para os outros comandos, o arquivo é este:"),
      h("p", { class: "codigo" }, h("code", {}, arquivo)),
      h("a", { class: "botao", href: "/api/gabarito", download: "anotacoes.csv" }, "Baixar gabarito")),
  ];
}

const hrefAnotar = (id) => "#/anotar/" + encodeURIComponent(id);
async function telaAnotacao(id) {
  const n = await pedir("anotacao", { id });
  const a = { ...n.anotacao };
  const seguir = h("a", { class: "botao", href: n.proxima ? hrefAnotar(n.proxima) : "#/anotar", onclick: async (e) => {
    e.preventDefault();
    const destino = e.currentTarget.getAttribute("href");
    await fila;
    if (!falhou) { sentido = 1; location.hash = destino; }
  } });
  const nomear = () => { seguir.textContent = !Object.values(a).some(Boolean) ? "Pular" : n.proxima ? "Salvar e ir para a próxima" : "Salvar e terminar"; };

  // Cada mudança já é gravada, uma por vez: fechar a página não perde nada.
  let fila = Promise.resolve(), falhou = false;
  function salvar() {
    const corpo = { id, ...a };
    nomear();
    fila = fila.then(() => pedir("anotacao", {}, corpo)).then(() => { falhou = false; }, (e) => { falhou = true; avisar("Não foi salvo. " + e.message); });
  }
  nomear();

  const { campos, daResposta, comentario } = linhasDaResposta(a, n.opcoes, salvar, "onchange");
  const formulario = h("section", { class: "cartao analise" }, h("h2", {}, "Qual é a resposta certa?"),
    h("details", {}, h("summary", {}, "Como decidir"), h("ul", { class: "criterios" },
      h("li", {}, h("b", {}, "Potencialmente relevante: "), "relata um evento concreto em Minas Gerais que se encaixa em uma das categorias. Não precisa estar confirmado."),
      h("li", {}, h("b", {}, "Inconclusiva: "), "pode ser relevante, mas falta informação na notícia para decidir."),
      h("li", {}, h("b", {}, "Não relevante: "), "não relata um evento de saúde, ou ele foi fora de Minas Gerais. Inclui clima sem dano, violência e texto só explicativo. Nela, basta marcar a classe."),
      h("li", {}, "As regras completas são do Grupo 2: ", h("code", {}, "_gp2_analise_llm/criterios/criterios_de_relevancia.md")))),
    h("div", { class: "linhas" }, daResposta, comentario), h("div", { class: "acoes fixas" }, seguir));

  const texto = textoDaNoticia(n, n.paragrafos.map((p) => h("p", {}, p)));
  const { barra, selecionou } = barraDoTrecho(texto, (campo, trecho) => campos[campo].incluir(trecho));
  aoSelecionar = selecionou;
  return [h("div", { class: "passos" }, h("a", { class: "botao leve", href: "#/anotar" }, icone("esquerda"), h("span", {}, "Voltar", h("span", { class: "so-largo" }, " para a lista"))),
    h("p", { class: "nota" }, `Notícia ${n.numero} de ${n.total}. `, h("span", { class: "so-largo" }, "Selecione um trecho do texto para mandá-lo para um campo."))),
    ladoALado(texto, formulario), barra];
}

// O que a tela aberta pede: cada troca de tela começa sem nada.
let aoSelecionar = null; // só a de anotação
let aoTecla = null; // setas do teclado, fora dos campos: períodos e notícias vizinhas
let aoEntrar = null; // depois que a tela aparece
let aoSair = null; // antes de ir para outra
let aoClicarNoVazio = null; // clique fora de botões, links e campos
document.addEventListener("selectionchange", () => aoSelecionar?.());
document.addEventListener("click", (e) => {
  if (!e.defaultPrevented && getSelection().isCollapsed && e.target.isConnected && !e.target.closest?.("a, button, input, label, select, textarea, .flutuante, .recado")) aoClicarNoVazio?.();
});
document.addEventListener("keydown", (e) => {
  if (!e.defaultPrevented && !e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.target.closest?.("input, select, textarea, .flutuante")) aoTecla?.(e);
});

// ---- Navegação --------------------------------------------------------------

const TELAS = { "": ["noticias", telaNoticias, "Notícias"], noticia: ["noticias", telaNoticia, "Notícia"],
  desempenho: ["desempenho", telaDesempenho, "Desempenho"] };
const moverMenu = comPilula(document.querySelector(".menu"));
let vez = 0;
let lugar = null; // posição da tela no menu, para saber de que lado a próxima entra
let sentido = 0; // quem sabe melhor (a notícia seguinte, por exemplo) diz antes de navegar

async function navegar(evento) {
  const minha = ++vez;
  recado?.remove();
  aoSair?.();
  aoSelecionar = aoTecla = aoEntrar = aoSair = aoClicarNoVazio = null;
  let partes;
  try {
    partes = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  } catch {
    partes = [""];
  }
  const [daTela, funcao, titulo] = TELAS[partes[0]] || TELAS[""];
  const nome = partes[0] === "noticia" && partes[1] === "avulsas" ? "analisar" : daTela;
  const abas = [...document.querySelectorAll(".menu a")];
  for (const l of abas) {
    if (l.dataset.tela === nome) l.setAttribute("aria-current", "page"); else l.removeAttribute("aria-current");
  }
  moverMenu();
  const novo = abas.findIndex((l) => l.dataset.tela === nome) + (partes.length > 1 ? .5 : 0); // dentro da seção, um passo à direita
  const lado = sentido || (lugar === null ? 0 : Math.sign(novo - lugar));
  [lugar, sentido] = [novo, 0];
  document.title = `${titulo} | CRIS`;
  // O menu começa a deslizar antes de a tela nova ser montada. A antiga recua se a nova demorar.
  const doisQuadros = evento && Promise.race([new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))), new Promise((ok) => setTimeout(ok, 60))]);
  $tela.classList.add("saindo");
  const espera = setTimeout(() => { if (minha === vez) { $tela.classList.remove("saindo"); $tela.replaceChildren(cartao({ class: "cartao esperando" }, simbolo("rixn"), h("p", { class: "guia" }, "Carregando…"))); } }, 700);
  let conteudo;
  try {
    conteudo = await funcao(...partes.slice(1));
    await doisQuadros;
  } catch (e) {
    console.error(e);
    conteudo = [cartao({}, cabeca("Não deu certo", e.message), h("button", { type: "button", class: "botao", onclick: () => navegar() }, "Tentar de novo"))];
  }
  clearTimeout(espera);
  if (minha !== vez) return; // já pediram outra tela
  $tela.classList.remove("saindo");
  $tela.replaceChildren(...conteudo.filter(Boolean));
  if (evento) { scrollTo(0, 0); $tela.focus({ preventScroll: true }); deslizarPara($tela, lado); }
  aoEntrar?.();
}

function porTema(tema) {
  document.documentElement.dataset.tema = tema;
  const botao = document.getElementById("tema"), nome = tema === "escuro" ? "Usar tema claro" : "Usar tema escuro";
  botao.replaceChildren(icone(tema === "escuro" ? "sol" : "lua"));
  botao.setAttribute("aria-label", nome);
  botao.title = nome;
}
document.getElementById("tema").addEventListener("click", () => {
  const novo = document.documentElement.dataset.tema === "escuro" ? "claro" : "escuro";
  porTema(novo);
  guardado.por("tema", novo);
});
porTema(guardado.ler("tema") === "claro" ? "claro" : "escuro");
// Por aqui, e não no HTML: sem internet, a página não fica em branco esperando as letras.
document.head.append(h("link", { rel: "stylesheet", href: "https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Newsreader:opsz,wght@6..72,400..700&display=swap" }));
addEventListener("hashchange", navegar);
navegar();
