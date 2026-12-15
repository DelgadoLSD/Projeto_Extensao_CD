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

const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
const pct = (v) => (v == null ? "–" : Math.round(v * 100) + "%");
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
  const { rodadas, com_erro } = await pedir("rodadas");
  if (!rodadas.length) {
    return { vazio: [cabeca("Nenhuma análise ainda", "Gere a primeira rodada. No terminal, na raiz do projeto:"),
      h("p", { class: "codigo" }, h("code", {}, "python -m _gp3_interface_e_avaliacao.executar")),
      ...avisosDeErro(com_erro)] };
  }
  const atual = rodadas.find((r) => r.id === guardado.ler("rodada")) || rodadas[0];
  return { rodadas, atual, com_erro };
}

const avisosDeErro = (lista) => lista.map((x) =>
  h("p", { class: "erro" }, `A rodada ${x.id} não pôde ser lida: ${x.erro}`));

function barraDaRodada({ rodadas, atual, com_erro }) {
  return h("div", { class: "pilha" },
    h("div", { class: "rodada" },
      seletor("rodada", "Rodada", rodadas, atual.id, (id) => { guardado.por("rodada", id); navegar(); }),
      atual.simulada && h("span", { class: "nota" }, "Análise simulada: ainda não vale como resultado.")),
    avisosDeErro(com_erro));
}

// ---- Notícias ---------------------------------------------------------------

const FILTROS = [
  ["rev", "Para revisar", (c) => c !== "n"], ["r", "Relevantes", (c) => c === "r"],
  ["i", "Inconclusivas", (c) => c === "i"], ["n", "Não relevantes", (c) => c === "n"],
  ["todas", "Todas", () => true],
];
const LIMITE = 9;
// Fica fora da tela para continuar valendo na volta de uma notícia.
const filtro = { rodada: null, classe: "rev", periodo: null, busca: "", tudo: false };

/** Dias (ou semanas, se forem muitos dias) do primeiro ao último, com as notícias de cada um. */
function periodos(noticias) {
  const dias = noticias.map((n) => n.dia).filter(Boolean).sort();
  if (!dias.length) return [];
  const DIA = 864e5, t = (d) => Date.parse(d + "T00:00:00Z"), iso = (x) => new Date(x).toISOString().slice(0, 10);
  const passo = (t(dias.at(-1)) - t(dias[0])) / DIA > 44 ? 7 : 1;
  const inicio = t(dias[0]), saida = [];
  for (let x = inicio; x <= t(dias.at(-1)); x += passo * DIA) {
    saida.push({ chave: iso(x), fim: iso(x + (passo - 1) * DIA), semana: passo > 1, noticias: [] });
  }
  for (const n of noticias) if (n.dia) saida[Math.floor((t(n.dia) - inicio) / DIA / passo)].noticias.push(n);
  return saida;
}

async function telaNoticias() {
  const base = await carregarRodadas();
  if (base.vazio) return base.vazio;
  const { noticias, sem_noticia } = await pedir("noticias", { rodada: base.atual.id });
  if (filtro.rodada !== base.atual.id) Object.assign(filtro, { rodada: base.atual.id, periodo: null, tudo: false });

  const conta = (c) => noticias.filter((n) => sigla(n.classe) === c).length;
  const [rel, inc, inv] = [conta("r"), conta("i"), conta("x")];
  const cols = periodos(noticias);
  const semData = noticias.filter((n) => !n.dia).length;
  const maior = Math.max(1, ...cols.map((c) => c.noticias.length));
  const cabe = matchMedia("(max-width: 760px)").matches ? 24 : 28;
  const lado = Math.max(4, Math.min(cabe, Math.floor(420 / maior) - 3));

  const colunas = h("div", { class: "colunas", role: "group", "aria-label": "Notícias por data", vars: { "--lado": lado + "px" } });
  const filtros = h("div", { class: "opcoes", role: "group", "aria-label": "Filtrar por classe" });
  const total = h("h2", { "aria-live": "polite" });
  const lista = h("ul", { class: "lista" });
  const rodape = h("div", {});
  const busca = h("input", { id: "busca", type: "search", value: filtro.busca,
    oninput: (e) => { filtro.busca = e.target.value; filtro.tudo = false; desenhar(); } });

  // Botões criados uma vez só: redesenhá-los a cada clique tiraria o foco do teclado.
  const botoesCurva = cols.map((col) => {
    const ordem = { n: 0, x: 1, i: 2, r: 3 };
    const qs = [...col.noticias].sort((a, b) => ordem[sigla(a.classe)] - ordem[sigla(b.classe)])
      .map((n) => ({ n, el: quadrado(sigla(n.classe)) }));
    const quando = col.semana ? `de ${diaCurto(col.chave)} a ${diaCurto(col.fim)}` : diaCurto(col.chave);
    const el = h("button", { type: "button", class: "coluna",
      "aria-label": `${quando}: ${plural(qs.length, "notícia", "notícias")}`,
      onclick: () => { filtro.periodo = filtro.periodo === col.chave ? null : col.chave; filtro.tudo = false; desenhar(); } },
      h("span", { class: "torre" }, qs.map((q) => q.el)),
      col.semana ? diaCurto(col.chave) : String(Number(col.chave.slice(8))));
    return { col, qs, el, quando };
  });
  colunas.append(...botoesCurva.map((b) => b.el));
  const botoesFiltro = FILTROS.map(([chave, nome, ok]) => {
    const el = h("button", { type: "button", class: "opcao",
      onclick: () => { filtro.classe = chave; filtro.tudo = false; desenhar(); } },
      chave.length === 1 && quadrado(chave),
      `${nome} ${noticias.filter((n) => ok(sigla(n.classe))).length}`);
    return { chave, el };
  });
  filtros.append(...botoesFiltro.map((b) => b.el));

  function desenhar() {
    const ok = FILTROS.find((f) => f[0] === filtro.classe)[2];
    const escolhido = botoesCurva.find((b) => b.col.chave === filtro.periodo);
    const q = semAcento(filtro.busca.trim());
    const visiveis = noticias.filter((n) => ok(sigla(n.classe))
      && (!escolhido || escolhido.col.noticias.includes(n))
      && (!q || semAcento([n.titulo, ...n.doenca, ...n.local].join(" ")).includes(q)));

    for (const b of botoesFiltro) b.el.setAttribute("aria-pressed", b.chave === filtro.classe);
    for (const b of botoesCurva) {
      b.el.setAttribute("aria-pressed", b === escolhido);
      for (const { n, el } of b.qs) el.classList.toggle("fora", !ok(sigla(n.classe)) || Boolean(escolhido && b !== escolhido));
    }
    total.textContent = plural(visiveis.length, "notícia", "notícias")
      + (filtro.classe === "rev" ? " para revisar" : "")
      + (escolhido ? (escolhido.col.semana ? ", " : " em ") + escolhido.quando : "");
    lista.replaceChildren(...visiveis.slice(0, filtro.tudo ? undefined : LIMITE).map((n) =>
      h("li", {}, h("a", { href: hrefNoticia(base.atual.id, n.id) }, quadrado(sigla(n.classe)),
        h("span", { class: "pilha" }, h("span", { class: "manchete" }, n.titulo || "(sem título)"),
          h("span", { class: "linha nota" }, h("span", { class: "classe " + sigla(n.classe) }, ROTULO[sigla(n.classe)]),
            h("span", {}, [n.dia && diaCurto(n.dia), n.doenca.join(", "), n.local.join(", "), n.categorias.join(", ")]
              .filter(Boolean).join(" · "))))))));
    rodape.replaceChildren(
      !visiveis.length ? h("p", {}, "Nenhuma notícia encontrada. Tente outra palavra, outro dia ou outra classe.")
        : !filtro.tudo && visiveis.length > LIMITE ? h("button", { type: "button", class: "botao",
          onclick: () => { filtro.tudo = true; desenhar(); lista.children[LIMITE].querySelector("a").focus(); } }, "Mostrar todas")
          : "");
  }
  desenhar();

  const faixa = cols.length && (cols[0].chave === cols.at(-1).fim ? `Dia ${diaLongo(cols[0].chave)}.`
    : `De ${diaLongo(cols[0].chave)} a ${diaLongo(cols.at(-1).fim)}.`);
  return [
    barraDaRodada(base),
    cabeca(rel ? plural(rel, "notícia pede atenção", "notícias pedem atenção") : "Nenhuma notícia pede atenção",
      `O modelo leu ${plural(noticias.length, "notícia", "notícias")}`
      + (inc ? ` e ficou em dúvida sobre ${inc}` : "") + (inv ? `. Em ${inv}, não deu resposta válida` : "")
      + ". A decisão é de quem revisa."),
    h("div", { class: "pilha" },
      cols.length > 0 && h("figure", { class: "pilha" }, h("div", { class: "curva" }, colunas),
        h("figcaption", { class: "nota" }, `${faixa} Cada quadrado é uma notícia. Toque ${cols[0].semana ? "numa semana" : "num dia"} para filtrar.`
          + (semData ? ` ${plural(semData, "notícia não tem", "notícias não têm")} data.` : ""))),
      filtros),
    h("div", { class: "pilha" },
      h("div", { class: "lista-topo" }, total, h("div", { class: "campo" }, h("label", { for: "busca" }, "Buscar título, doença ou local"), busca)),
      lista, rodape,
      sem_noticia > 0 && h("p", { class: "nota" }, `${plural(sem_noticia, "análise ficou", "análises ficaram")} de fora: a notícia não está no arquivo de notícias.`)),
  ];
}

// ---- Detalhe ----------------------------------------------------------------

const SITUACAO = { literal: "está no texto", no_titulo: "está no título", aproximada: "parecido com o texto, mas não idêntico", nao_encontrada: "não está no texto" };
const JULGAMENTOS = [["sustentada", "Sim"], ["parcial", "Em parte"], ["nao_sustentada", "Não"]];

async function telaNoticia(rodada, id) {
  const n = await pedir("noticia", { rodada, id });
  const irPara = (i) => {
    const m = document.getElementById("e" + i);
    m.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    m.focus({ preventScroll: true });
  };

  const vistos = new Set();
  const paragrafos = n.paragrafos.map((p) => h("p", {}, p.map(({ t, n: i }, k) => {
    if (!i) return t;
    const ultimo = p[k + 1]?.n !== i;
    const primeiro = !vistos.has(i) && vistos.add(i);
    return h("mark", { id: primeiro ? "e" + i : null, tabindex: primeiro ? "-1" : null }, t, ultimo && h("sup", {}, "⁠ " + i));
  })));

  const fora = (campo, v) => (n.fora_do_texto.includes(`${campo}: ${v}`) ? `${v} (não está no texto)` : v);
  const lista = (vs, campo) => vs.length ? vs.map((v) => (campo ? fora(campo, v) : v)).join(", ") : "Não informado";
  const todas = n.evidencias.every((e) => e.situacao === "literal");
  const campos = [
    ["Classe sugerida", classe(n.classe)], ["Evento", n.evento || "Não informado"],
    ["Doença ou agravo", lista(n.doenca, "doenca_agravo"), 1], ["Local", lista(n.local, "localidade"), 1],
    ["Data do evento", n.data_evento ? fora("data_evento", n.data_evento) : "Não informada", 1],
    ["Incertezas", n.incertezas.join("; ") || "Nenhuma apontada", 1],
    ["Categorias", n.categorias.join("; ") || "Nenhuma"], ["Justificativa", n.justificativa || "O modelo não justificou"],
    ["Trechos citados", !n.evidencias.length ? "Nenhum" : [
      !n.paragrafos.length ? "A coleta não trouxe o texto: não dá para conferir."
        : todas ? (n.evidencias.length === 1 ? "O trecho está no texto." : `Os ${n.evidencias.length} trechos estão no texto.`)
          : "Há trecho que não é cópia do texto.",
      h("ol", {}, n.evidencias.map((e, k) => {
        const curto = `${k + 1}. ${e.trecho.length > 70 ? e.trecho.slice(0, 70).trimEnd() + "…" : e.trecho}`;
        return h("li", {}, e.marcada ? h("button", { type: "button", onclick: () => irPara(k + 1) }, curto) : h("span", {}, curto),
          e.situacao !== "literal" && n.paragrafos.length > 0 && h("span", { class: "classe r" }, SITUACAO[e.situacao]));
      }))]],
    ...(n.problemas.length ? [["Fora do formato", n.problemas.join("; ")]] : []),
    ...(n.erro ? [["Erro do modelo", n.erro]] : []),
  ];

  const origem = [n.fonte, n.dia && diaLongo(n.dia)].filter(Boolean).join(", ");
  const link = linkSeguro(n.link);
  return [h("div", { class: "pilha" },
    h("p", {}, rodada === "avulsas" ? h("a", { href: "#/analisar" }, "Analisar outra notícia") : h("a", { href: "#/" }, "Voltar para as notícias")),
    h("div", { class: "detalhe" },
      h("article", { class: "recorte pilha" },
        h("p", { class: "origem" }, origem, origem && link && ". ", link && h("a", { href: link, target: "_blank", rel: "noopener noreferrer" }, "Abrir no site")),
        h("h1", {}, n.titulo || "(sem título)"),
        h("div", { class: "corpo" }, paragrafos.length ? paragrafos : h("p", {}, "A coleta não conseguiu o texto desta notícia."))),
      h("section", { class: "analise" }, h("h2", {}, "O que o modelo entendeu"),
        n.simulada && h("p", { class: "nota" }, "Análise simulada: ainda não vale como resultado."),
        h("dl", { class: "ficha" }, campos.map(([nome, v, meio], i) => h("div", { class: meio ? "meio" : null }, h("dt", {}, h("b", {}, String(i + 1)), " " + nome), h("dd", {}, v)))),
        n.julgamento && n.justificativa && blocoJulgar(rodada, id, n.julgamento),
        h("p", { class: "nota" }, [n.modelo && `Modelo ${n.modelo}`, n.prompt && `prompt ${n.prompt}`,
          n.tempo_s != null && `${n.tempo_s.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} s`].filter(Boolean).join(", "))))) ];
}

function blocoJulgar(rodada, id, julgamento) {
  const comentario = h("textarea", { id: "comentario", rows: 2, value: julgamento.comentario, onchange: () => r.salvar() });
  const r = resposta(JULGAMENTOS, julgamento.valor, (valor) =>
    pedir("julgamento", {}, { rodada, id, valor, comentario: comentario.value }));
  return h("div", { class: "julgar" }, h("h2", { id: "pergunta" }, "O texto sustenta a justificativa?"),
    h("div", { class: "opcoes", role: "group", "aria-labelledby": "pergunta" }, r.botoes),
    h("div", { class: "campo" }, h("label", { for: "comentario" }, "Comentário (opcional)"), comentario), r.aviso);
}

/** Botões de resposta única que salvam no clique; clicar de novo desmarca. */
function resposta(opcoes, valor, enviar) {
  const aviso = h("p", { class: "nota", role: "status" }, valor ? "Resposta salva." : "Ainda sem resposta.");
  const botoes = opcoes.map(([v, nome]) => h("button", { type: "button", class: "opcao", "data-v": v,
    onclick: () => { valor = valor === v ? "" : v; marcar(); salvar(); } }, nome));
  const marcar = () => botoes.forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === valor));
  let fila = Promise.resolve(); // um salvamento por vez, para o último clique valer
  function salvar() {
    const enviado = valor;
    aviso.className = "nota";
    aviso.textContent = "Salvando…";
    fila = fila.then(() => enviar(enviado)).then(
      () => { aviso.className = "nota"; aviso.textContent = enviado ? "Resposta salva." : "Salvo, sem resposta."; },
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

  const mostrarErro = (e) => saida.replaceChildren(h("p", { class: "erro" }, e.message));
  async function enviar(corpo) {
    botao.disabled = true;
    saida.replaceChildren(h("h2", {}, "Analisando a notícia…"));
    try {
      const n = await pedir("analisar", {}, corpo);
      saida.replaceChildren(h("section", { class: "resultado" }, classe(n.classe), h("h2", {}, n.titulo || n.evento || "(sem título)"),
        h("p", { class: "guia" }, [n.doenca.join(", "), n.local.join(", ")].filter(Boolean).join(" · ")),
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
    saida.replaceChildren(h("form", { class: "pilha", onsubmit: (e) => {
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
    cabeca("Viu uma notícia suspeita?", "Cole o link. O CRIS busca o texto e pede a análise ao modelo."),
    h("form", { class: "pilha", novalidate: true, onsubmit: (e) => {
      e.preventDefault();
      const v = link.value.trim();
      if (!linkSeguro(v)) { mostrarErro(new Error("Cole um link que comece com http:// ou https://.")); link.focus(); return; }
      enviar({ link: v });
    } }, h("label", { for: "link" }, "Link da notícia"), h("div", { class: "pedido" }, link, botao),
      h("p", {}, h("button", { type: "button", class: "opcao", onclick: () => colar() }, "Não tenho o link: colar o texto"))),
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
    partes.push(h("section", { class: "pilha" }, h("h2", {}, "O modelo acertou a classe?"), h("p", { class: "guia" }, "Quadrado cheio é acerto. Vazado é erro."), mat));
    partes.push(h("section", { class: "pilha" }, h("h2", {}, "Onde errou"),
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
  partes.push(h("div", { class: "lado-a-lado" },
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
  partes.push(h("a", { class: "botao", href: "/api/planilhas?rodada=" + encodeURIComponent(base.atual.id), download: "avaliacao.zip" }, "Baixar planilhas"));
  return partes;
}

function trocas(itens) {
  return h("ul", { class: "trocas" }, itens.map((x) => h("li", {}, h("a", { class: "manchete", href: x.href }, x.titulo || "(sem título)"),
    h("dl", {}, x.linhas.map(([nome, c]) => [h("dt", {}, nome), h("dd", {}, classe(c))])))));
}

// ---- Julgar eventos ---------------------------------------------------------

const EVENTO = [["correto", "Sim"], ["parcial", "Em parte"], ["incorreto", "Não"]];

async function telaEventos(rodada) {
  const { eventos, simulada } = await pedir("eventos", { rodada });
  const voltar = h("p", {}, h("a", { href: "#/avaliacao" }, "Voltar para a avaliação"));
  if (!eventos.length) return [voltar, cabeca("Nenhum evento para julgar", "Só entram as notícias em que o gabarito e o modelo descrevem um evento.")];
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
      return h("li", { class: "pilha" }, h("a", { class: "manchete", href: hrefNoticia(rodada, e.id) }, e.titulo || "(sem título)"),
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
    return [cabeca("Falta uma segunda rodada", "Para comparar, gere outra rodada com um modelo ou prompt diferente. Com o mock, por exemplo:"),
      h("p", { class: "codigo" }, h("code", {}, "python -m _gp3_interface_e_avaliacao.executar --falhas realistas"))];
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
    return [cabeca("Comparação"), h("div", { class: "lado-a-lado" }, seletores), h("p", { class: "erro" }, e.message)];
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
      h("span", { class: "pilha" }, h("span", { class: "manchete" }, x.titulo || "(sem título)"),
        h("span", { class: "linha nota" }, x.classe ? h("span", { class: "classe " + sigla(x.classe) }, ROTULO[sigla(x.classe)]) : "Sem classe"))))))) ;
  return [
    cabeca(proxima ? `${completas.length} de ${itens.length} notícias anotadas` : `Todas as ${itens.length} notícias anotadas`,
      "Leia a notícia e marque a resposta certa. É com ela que o modelo é avaliado. A resposta dele não aparece aqui, para não influenciar a sua."),
    h("div", { class: "pilha" },
      h("div", { class: "grade", role: "img", "aria-label": `${completas.length} anotadas, ${incompletas.length} incompletas, ${de("vazia").length} por fazer` },
        itens.map((x) => quadrado(x.classe ? sigla(x.classe) : "x", x.situacao === "completa" ? "cheio" : ""))),
      h("p", { class: "nota" }, "Cada quadrado é uma notícia, com a cor da classe que você deu. A ordem é sorteada: as primeiras já formam uma amostra."
        + (sem_texto ? ` ${plural(sem_texto, "notícia sem texto ficou", "notícias sem texto ficaram")} de fora.` : "")),
      proxima && h("a", { class: "botao", href: hrefAnotar(proxima.id) }, completas.length + incompletas.length ? "Continuar" : "Começar")),
    bloco("Incompletas", incompletas),
    bloco("Anotadas", completas),
    completas.length + incompletas.length > 0 && h("section", { class: "pilha" }, h("h2", {}, "Usar como gabarito"),
      h("p", {}, "A tela de Avaliação já usa estas anotações, a menos que a interface tenha sido aberta com --referencias. Para os outros comandos, o arquivo é este:"),
      h("p", { class: "codigo" }, h("code", {}, arquivo)),
      h("a", { class: "botao", href: "/api/gabarito", download: "anotacoes.csv" }, "Baixar gabarito")),
  ];
}

const hrefAnotar = (id) => "#/anotar/" + encodeURIComponent(id);
const NENHUM = "NENHUM"; // "a notícia não informa", no CSV do gabarito

async function telaAnotacao(id) {
  const n = await pedir("anotacao", { id });
  const a = { ...n.anotacao };
  const FALTA = { classificacao: "classe", categorias: "categorias", doenca_agravo: "doença", localidade: "local", data_evento: "data", evento: "evento" };
  const aviso = h("p", { class: "nota", role: "status" });
  const opcional = h("p", { class: "nota" }, "Para uma notícia não relevante, basta a classe. O resto é opcional.");

  let fila = Promise.resolve(), falhou = false, tem = Object.values(a).some(Boolean);
  function situacao() {
    const falta = Object.keys(FALTA).filter((k) => !a[k] && (k === "classificacao" || a.classificacao !== N));
    opcional.hidden = a.classificacao !== N;
    return !tem ? "Ainda sem anotação." : falta.length ? `Salvo. Falta marcar: ${falta.map((k) => FALTA[k]).join(", ")}.` : "Salvo. Anotação completa.";
  }
  function salvar() {
    const corpo = { id, ...a };
    tem = Object.values(a).some(Boolean);
    situacao();
    aviso.className = "nota";
    aviso.textContent = "Salvando…";
    fila = fila.then(() => pedir("anotacao", {}, corpo)).then(
      () => { falhou = false; aviso.className = "nota"; aviso.textContent = situacao(); },
      (e) => { falhou = true; aviso.className = "erro"; aviso.textContent = "Não foi salvo. " + e.message; });
  }
  const por = (campo, valor) => { if (a[campo] !== valor) { a[campo] = valor; salvar(); } };

  // --- Classe e categorias
  const botoesClasse = [R, I, N].map((c) => h("button", { type: "button", class: "opcao", "data-v": c,
    onclick: () => { por("classificacao", a.classificacao === c ? "" : c); marcarClasse(); } }, quadrado(sigla(c)), ROTULO[sigla(c)]));
  const marcarClasse = () => botoesClasse.forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === a.classificacao));
  const escolhidas = () => (a.categorias && a.categorias !== NENHUM ? a.categorias.split("|").map((x) => x.trim()) : []);
  const botoesCategoria = [...n.categorias, [NENHUM, "Nenhuma"]].map(([c, nome]) => h("button", { type: "button", class: "opcao", "data-v": c,
    onclick: () => {
      const atuais = escolhidas();
      por("categorias", c === NENHUM ? (a.categorias === NENHUM ? "" : NENHUM)
        : (atuais.includes(c) ? atuais.filter((x) => x !== c) : [...atuais, c]).join("|"));
      marcarCategorias();
    } }, nome));
  const marcarCategorias = () => botoesCategoria.forEach((b) =>
    b.setAttribute("aria-pressed", a.categorias === b.dataset.v || escolhidas().includes(b.dataset.v)));
  marcarClasse();
  marcarCategorias();

  // --- Campos com valores
  const campos = {};
  function campoValores(campo, rotulo, ajuda) {
    let valores = a[campo] === NENHUM ? [] : a[campo].split("|").map((x) => x.trim()).filter(Boolean);
    const lista = h("ul", { class: "valores" });
    const entrada = h("input", { id: "c-" + campo, autocomplete: "off", "aria-describedby": "a-" + campo,
      onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); incluir(entrada.value); } },
      onblur: () => incluir(entrada.value) });
    const nada = h("input", { type: "checkbox", onchange: () => { if (nada.checked) valores = []; guardar(); } });
    function guardar() {
      if (valores.length) nada.checked = false;
      por(campo, valores.join("|") || (nada.checked ? NENHUM : ""));
      desenhar();
    }
    function incluir(texto) {
      entrada.value = "";
      const novos = texto.split("|").map((x) => x.replace(/\s+/g, " ").trim()).filter((x) => x && !valores.includes(x));
      if (!novos.length) return;
      valores = [...valores, ...novos];
      guardar();
    }
    function desenhar() {
      lista.hidden = !valores.length;
      lista.replaceChildren(...valores.map((v) => h("li", {}, h("span", {}, v),
        h("button", { type: "button", "aria-label": "Remover " + v, onclick: () => { valores = valores.filter((x) => x !== v); guardar(); entrada.focus(); } }, "×"))));
    }
    nada.checked = a[campo] === NENHUM;
    desenhar();
    campos[campo] = { rotulo, incluir };
    return h("div", { class: "campo anotar-campo" }, h("label", { for: "c-" + campo }, rotulo), h("p", { class: "nota", id: "a-" + campo }, ajuda),
      lista, entrada, h("label", { class: "marcar" }, nada, "A notícia não informa"));
  }

  const formulario = h("section", { class: "analise" }, h("h2", {}, "Qual é a resposta certa?"),
    h("details", {}, h("summary", {}, "Como decidir"), h("ul", { class: "criterios" },
      h("li", {}, h("b", {}, "Potencialmente relevante: "), "relata um evento concreto em Minas Gerais que se encaixa em uma das categorias. Não precisa estar confirmado."),
      h("li", {}, h("b", {}, "Inconclusiva: "), "pode ser relevante, mas falta informação na notícia para decidir."),
      h("li", {}, h("b", {}, "Não relevante: "), "não relata um evento de saúde, ou ele foi fora de Minas Gerais. Inclui clima sem dano, violência e texto só explicativo."),
      h("li", {}, "As regras completas são do Grupo 2: ", h("code", {}, "_gp2_analise_llm/criterios/criterios_de_relevancia.md")))),
    h("div", { class: "campo" }, h("p", { id: "r-classe", class: "rotulo" }, "Classe"),
      h("div", { class: "opcoes", role: "group", "aria-labelledby": "r-classe" }, botoesClasse)),
    opcional,
    h("div", { class: "campo" }, h("p", { id: "r-cat", class: "rotulo" }, "Categorias"),
      h("div", { class: "opcoes", role: "group", "aria-labelledby": "r-cat" }, botoesCategoria)),
    campoValores("doenca_agravo", "Doença ou agravo", "Enter inclui. Pode ter mais de uma."),
    campoValores("localidade", "Local", "Onde o evento aconteceu: município ou estado."),
    campoValores("data_evento", "Data do evento", "Como está na notícia. Se ela traz de duas formas, inclua as duas."),
    campoValores("evento", "Evento", "O que aconteceu, em uma frase curta."),
    h("div", { class: "campo" }, h("label", { for: "comentario" }, "Comentário (opcional)"),
      h("textarea", { id: "comentario", rows: 2, value: a.comentario, onchange: (e) => por("comentario", e.target.value.replace(/\s+/g, " ").trim()) })),
    aviso,
    h("a", { class: "botao", href: n.proxima ? hrefAnotar(n.proxima) : "#/anotar", onclick: async (e) => {
      e.preventDefault();
      const destino = e.currentTarget.getAttribute("href");
      await fila;
      if (!falhou) location.hash = destino;
    } }, n.proxima ? "Próxima notícia" : "Terminar"));

  const origem = [n.fonte, n.dia && diaLongo(n.dia)].filter(Boolean).join(", "), link = linkSeguro(n.link);
  const recorte = h("article", { class: "recorte pilha" },
    h("p", { class: "origem" }, origem, origem && link && ". ", link && h("a", { href: link, target: "_blank", rel: "noopener noreferrer" }, "Abrir no site")),
    h("h1", {}, n.titulo || "(sem título)"),
    h("div", { class: "corpo" }, n.paragrafos.map((p) => h("p", {}, p))));

  // --- Selecionar um trecho e mandar para um campo
  let trecho = "";
  const barra = h("div", { class: "barra-trecho", role: "group", "aria-label": "Usar o trecho selecionado", hidden: true },
    h("span", {}, "Usar em:"),
    Object.entries(campos).map(([campo, x]) => h("button", { type: "button", class: "opcao",
      // Sem isto, o toque no botão desfaz a seleção antes do clique.
      onpointerdown: (e) => e.preventDefault(),
      onclick: () => { x.incluir(trecho); getSelection().removeAllRanges(); barra.hidden = true; } },
      { doenca_agravo: "Doença", localidade: "Local", data_evento: "Data", evento: "Evento" }[campo])));
  aoSelecionar = () => {
    const s = getSelection();
    const dentro = s.rangeCount && !s.isCollapsed && recorte.contains(s.getRangeAt(0).commonAncestorContainer);
    const texto = dentro ? s.toString().trim().replace(/^[\s,.;:]+|[\s,;:]+$/g, "") : "";
    trecho = texto;
    barra.hidden = !texto;
  };

  situacao();
  aviso.textContent = situacao();
  return [h("div", { class: "pilha" },
    h("p", {}, h("a", { href: "#/anotar" }, "Voltar para a lista"), h("span", { class: "nota" }, ` Notícia ${n.numero} de ${n.total}. Selecione um trecho do texto para copiá-lo para um campo.`)),
    h("div", { class: "detalhe" }, recorte, formulario)), barra];
}

let aoSelecionar = null; // só a tela de anotação usa
document.addEventListener("selectionchange", () => aoSelecionar?.());

// ---- Navegação --------------------------------------------------------------

const TELAS = { "": ["noticias", telaNoticias, "Notícias"], noticia: ["noticias", telaNoticia, "Notícia"],
  analisar: ["analisar", telaAnalisar, "Analisar link"], avaliacao: ["avaliacao", telaAvaliacao, "Avaliação"],
  eventos: ["avaliacao", telaEventos, "Julgar eventos"],
  comparacao: ["comparacao", telaComparacao, "Comparação"], anotar: ["anotar", telaAnotar, "Anotar"] };
let vez = 0;

async function navegar(evento) {
  const minha = ++vez;
  aoSelecionar = null;
  let partes;
  try {
    partes = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  } catch {
    partes = [""];
  }
  const [nome, funcao, titulo] = TELAS[partes[0]] || TELAS[""];
  for (const l of document.querySelectorAll(".menu a")) {
    if (l.dataset.tela === nome) l.setAttribute("aria-current", "page"); else l.removeAttribute("aria-current");
  }
  document.title = `${titulo} | CRIS`;
  const espera = setTimeout(() => { if (minha === vez) $tela.replaceChildren(h("p", { class: "nota" }, "Carregando…")); }, 300);
  let conteudo;
  try {
    conteudo = await funcao(...partes.slice(1));
  } catch (e) {
    console.error(e);
    conteudo = [cabeca("Não deu certo", e.message), h("button", { type: "button", class: "botao", onclick: () => navegar() }, "Tentar de novo")];
  }
  clearTimeout(espera);
  if (minha !== vez) return; // já pediram outra tela
  $tela.replaceChildren(...conteudo.filter(Boolean));
  if (evento) { scrollTo(0, 0); $tela.focus({ preventScroll: true }); }
}

function porTema(tema) {
  document.documentElement.dataset.tema = tema;
  document.getElementById("tema").setAttribute("aria-label", tema === "escuro" ? "Usar tema claro" : "Usar tema escuro");
}
document.getElementById("tema").addEventListener("click", () => {
  const novo = document.documentElement.dataset.tema === "escuro" ? "claro" : "escuro";
  porTema(novo);
  guardado.por("tema", novo);
});
porTema(guardado.ler("tema") === "claro" ? "claro" : "escuro");
addEventListener("hashchange", navegar);
navegar();
