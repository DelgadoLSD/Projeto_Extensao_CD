"use strict";
// A tela Coletas: quando o site busca notícias de novo e o que veio em cada coleta. É montada como a tela Notícias:
// um cartão com o título e, embaixo, uma lista de linhas iguais, com os dias à esquerda e o nome de cada coluna em cima.

let aoMudarColeta = null; // a tela Coletas, quando aberta: recebe cada resposta nova
let consulta = 0, espera = null;

/** Acompanha a coleta em qualquer tela, para o menu avisar. Depressa só com a tela aberta e uma coleta em andamento. */
async function vigiarColeta() {
  const minha = ++consulta;
  clearTimeout(espera);
  let segundos = 20;
  if (!document.hidden) {
    try {
      const c = await pedir("coletas");
      if (minha !== consulta) return; // outra consulta começou no meio
      document.querySelector('.menu [data-tela="coletas"]').classList.toggle("ao-vivo", Boolean(c.andamento));
      await aoMudarColeta?.(c);
      if (aoMudarColeta) segundos = c.andamento || estaNaHora(c) ? 1.5 : 10;
    } catch { if (minha !== consulta) return; } // o programa do site foi fechado: tenta de novo depois
  }
  espera = setTimeout(vigiarColeta, segundos * 1000);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) vigiarColeta(); });
document.addEventListener("DOMContentLoaded", vigiarColeta); // depois do app.js, que tem o pedir()

const faltaAte = (iso) => Math.ceil((Date.parse(iso) - Date.now()) / 1000);
const estaNaHora = (c) => Boolean(c.agenda?.proxima) && faltaAte(c.agenda.proxima) <= 0;
const isoDoDia = (dias) => { const d = new Date(); d.setDate(d.getDate() + dias); return d.toLocaleDateString("sv"); };
const nomeDoDia = (dia) => ({ [isoDoDia(-1)]: "ontem", [isoDoDia(0)]: "hoje" })[dia];
const diaCompleto = (dia) => maiuscula([nomeDoDia(dia), SEMANA[diaDaSemana(dia)], diaCurto(dia)].filter(Boolean).join(", "));
const hora = (iso) => { const [h1, m] = iso.slice(11, 16).split(":"); return m === "00" ? Number(h1) + "h" : `${Number(h1)}:${m}`; };
const coletaDe = (iso) => { const t = hora(iso); return `Coleta ${t === "0h" ? "da meia-noite" : /^1\D/.test(t) ? "da " + t : "das " + t}`; };
const horasEMinutos = (s) => [s >= 3600 && Math.floor(s / 3600) + " h", s >= 60 && Math.floor(s % 3600 / 60) + " min"].filter(Boolean).join(" ");
const levou = (s) => (s < 60 ? s + " s" : horasEMinutos(Math.round(s / 60) * 60));

// ---- Hoje -------------------------------------------------------------------

/** O cartão de cima: quanto falta para a próxima coleta e o dia inteiro em uma linha. Durante uma coleta, entra a barra dela. */
function cartaoDeHoje() {
  const titulo = h("h1"), data = h("p", { class: "complemento" }), guia = h("p", { class: "guia" }), antes = h("span"), depois = h("span"), dia = linhaDoDia();
  const barra = h("div", { class: "barra-da-leitura", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": 100 }), progresso = h("div", { class: "progresso-da-coleta" }, barra, h("p", {}, antes, depois));
  const el = cartao({ class: "cartao hoje" }, h("div", { class: "hoje-topo" }, titulo, data), guia, progresso, dia.el);
  let c, chegou; // a última resposta do servidor e quando a notícia que está sendo lida começou

  /** `feito`, de 0 a 100, enche a barra. Sem ele, ela só mostra que algo está acontecendo. */
  function emAndamento(nome, t1, t2, feito) {
    titulo.textContent = nome; antes.textContent = t1; depois.textContent = t2;
    guia.hidden = true; progresso.hidden = false;
    barra.classList.toggle("buscando", feito == null);
    barra.setAttribute("aria-label", nome);
    if (feito == null) { barra.removeAttribute("aria-valuenow"); return; }
    barra.style.setProperty("--feito", feito + "%");
    barra.setAttribute("aria-valuenow", Math.round(feito));
  }
  function parada(nome, explicacao = "") {
    titulo.textContent = nome; guia.textContent = explicacao;
    guia.hidden = !explicacao; progresso.hidden = true;
  }

  /** A cada segundo: só o que depende do relógio. */
  function tique() {
    const { andamento: a, agenda, ultima } = c;
    data.textContent = diaCompleto(isoDoDia(0));
    dia.mostrar(c.hoje);
    if (a?.etapa === "leitura" && a.a_ler) {
      const faltam = a.a_ler - a.lidas, passou = (Date.now() - chegou) / 1000, restam = Math.max(0, a.restam_s - passou);
      const nesta = faltam > 0 ? Math.min(.9, passou / (a.restam_s / faltam || 1)) : 0; // a que está sendo lida já conta um pouco, para a barra não andar aos saltos
      emAndamento("A IA está lendo as notícias", `${milhar(a.lidas)} de ${milhar(a.a_ler)} lidas`,
        restam < 60 ? "falta menos de 1 min" : `${restam < 90 ? "falta" : "faltam"} cerca de ${levou(restam)}`, (a.lidas + nesta) / a.a_ler * 100);
    } else if (a || estaNaHora(c)) {
      emAndamento("Buscando notícias nos sites", a?.coletadas ? `${plural(a.coletadas, "nova", "novas")} até agora` : "", ultima ? `costuma levar ${levou(ultima.coleta_s)}` : "");
    } else if (agenda?.proxima) {
      const s = faltaAte(agenda.proxima);
      parada(`Próxima coleta em ${s < 60 ? s + " s" : horasEMinutos(s)}`);
    } else if (!agenda) parada("Não deu para saber da próxima coleta", "O Agendador de Tarefas do Windows não respondeu.");
    else if (agenda.ligada) parada("A próxima coleta não está marcada", "A tarefa existe no Agendador de Tarefas do Windows, mas sem um horário pela frente.");
    else if (agenda.ligada === false) parada("A coleta automática está desligada", "Para voltar, habilite a tarefa da coleta no Agendador de Tarefas do Windows.");
    else parada("A coleta automática não está configurada neste computador", "Aqui, só entram notícias novas quando alguém roda a coleta à mão.");
  }
  return { el, tique, mudar: (nova) => {
    const antiga = c?.andamento, a = nova.andamento;
    if (a && a.lidas === antiga?.lidas && a.etapa === antiga.etapa) a.restam_s = antiga.restam_s; // a mesma notícia: o relógio daqui continua a conta
    else chegou = Date.now();
    c = nova;
    tique();
  } };
}

/** O dia inteiro, de 0h a 24h: a linha enche até a hora de agora, e cada coleta é um quadrado na hora dela. */
function linhaDoDia() {
  const SITUACAO = { perdida: "não rodou", andamento: "agora", proxima: "próxima", programada: "programada", concluida: "feita", erro: "com erro", interrompida: "interrompida" };
  const IMPORTA = ["perdida", "programada", "concluida", "erro", "interrompida", "proxima", "andamento"]; // da menos para a mais importante
  const passou = h("i", { class: "passou" }), marcas = h("ol"), el = h("div", { class: "linha-do-dia" }, passou, marcas);
  const amanha = (m) => m.quando.slice(0, 10) > isoDoDia(0);
  const minutos = (m) => (amanha(m) ? 1440 : 0) + Number(m.quando.slice(11, 13)) * 60 + Number(m.quando.slice(14, 16));
  let desenhadas;

  function marca(m) {
    const conteudo = [h("i", {}, m.tipo === "concluida" && svg("svg", { viewBox: "0 0 24 24", class: "icone", "aria-hidden": "true" }, svg("path", { d: "M6 12.6 10.3 17 18 8" }))),
      h("b", {}, hora(m.quando)), h("small", {}, amanha(m) ? "amanhã" : SITUACAO[m.tipo])];
    return h("li", { class: "marca " + m.tipo, vars: { "--em": minutos(m) / 14.4 + "%" } }, m.id ? h("a", { href: "#/coletas/" + m.id }, conteudo) : h("div", {}, conteudo));
  }
  /** Duas a menos de 70 minutos não cabem lado a lado: fica a mais importante. A lista de baixo tem todas. */
  function queCabem(hoje) {
    const ficam = [];
    for (const m of hoje) {
      const antes = ficam.at(-1);
      if (!antes || minutos(m) - minutos(antes) > 70) ficam.push(m);
      else if (IMPORTA.indexOf(m.tipo) >= IMPORTA.indexOf(antes.tipo)) ficam[ficam.length - 1] = m;
    }
    return ficam;
  }
  return { el, mostrar: (hoje) => {
    const agora = new Date(), nova = JSON.stringify([hoje, isoDoDia(0)]);
    el.hidden = !hoje.length;
    passou.style.setProperty("width", (agora.getHours() * 60 + agora.getMinutes()) / 14.4 + "%");
    if (nova === desenhadas) return;
    desenhadas = nova;
    marcas.replaceChildren(...queCabem(hoje).map(marca));
  } };
}

// ---- As coletas -------------------------------------------------------------

/** Uma coleta por linha, como as notícias: a hora, quantas vieram, quantas são relevantes e quantas faltam revisar. */
function listaDasColetas(aoAbrir) {
  const linhas = h("ol", { class: "dias" });
  let maior = 1; // a coleta com mais notícias ocupa a largura toda
  const lidas = (m) => m.r + m.i + m.n + m.x;

  /** O comprimento é quantas vieram; as cores, as classes. O que a IA ainda não leu fica vazio. */
  function fita(m) {
    const partes = [["r", m.r, "relevante", "relevantes"], ["i", m.i, "inconclusiva", "inconclusivas"], ["n", m.n, "não relevante", "não relevantes"],
      ["x", m.x, "sem resposta válida", "sem resposta válida"], ["por-ler", m.coletadas - lidas(m), "ainda não lida", "ainda não lidas"]].filter(([, n]) => n > 0);
    return h("span", { class: "fita", title: partes.map(([, ...p]) => plural(...p)).join(", "), vars: { "--largura": Math.max(m.coletadas, lidas(m)) / maior * 100 + "%" } },
      partes.map(([s, n]) => h("i", { class: s, vars: { "--parte": n } })));
  }
  function linha(m) {
    const problema = m.tipo === "interrompida" ? "interrompida" : m.sem_ollama ? "a IA não leu" : m.tipo === "erro" ? "com erro"
      : m.sem_resposta > 0 && plural(m.sem_resposta, "site não respondeu", "sites não responderam");
    const revisar = m.por_revisar ? milhar(m.por_revisar) : m.por_revisar === 0 && lidas(m) && lidas(m) >= m.coletadas ? selo(true) : h("i", {}, "–");
    return h("li", {}, h("a", { class: "noticia" + (m.tipo === "andamento" ? " viva" : ""), href: "#/coletas/" + m.id, onclick: aoAbrir },
      h("b", { class: "hora" }, hora(m.quando)),
      h("span", { class: "quantas" }, h("b", {}, milhar(m.coletadas)), h("span", {}, fita(m), problema && h("small", {}, problema))),
      h("span", { class: "dado", "data-rotulo": "Relevantes" }, m.r ? h("span", { class: "tem-relevante" }, quadrado("r"), milhar(m.r)) : h("i", {}, "0")),
      h("span", { class: "dado", "data-rotulo": "Para revisar" }, revisar), icone("direita")));
  }
  /** As horas seguidas em que nada rodou viram uma linha só. */
  function doDia(momentos) {
    const saida = [];
    for (const m of momentos) {
      if (m.tipo !== "perdida") saida.push(linha(m));
      else if (Array.isArray(saida.at(-1))) saida.at(-1).unshift(hora(m.quando));
      else saida.push([hora(m.quando)]);
    }
    return saida.map((x) => (Array.isArray(x) ? h("li", { class: "sem-coleta" }, `Não houve coleta às ${enumerar(x)}`) : x));
  }
  const el = cartao({ class: "cartao lista-noticias lista-coletas" }, h("div", { class: "lista-topo" }, h("h2", {}, "Últimas coletas"),
    h("p", { class: "cores" }, [["r", "relevantes"], ["i", "inconclusivas"], ["n", "não relevantes"]].map(([s, nome]) => h("span", {}, quadrado(s), nome)))),
  h("div", { class: "titulos", "aria-hidden": "true" }, h("span", {}, "Data"), h("div", {}, ["Hora", "Notícias", "Relevantes", "Para revisar"].map((t) => h("span", {}, t)))), linhas);
  return { el, mostrar: (dias) => {
    linhas.classList.toggle("chegando", !linhas.childElementCount); // as faixas só crescem na primeira vez
    maior = Math.max(1, ...dias.flatMap((d) => d.momentos.map((m) => m.coletadas || 0)));
    linhas.replaceChildren(...dias.map((d) => h("li", {}, h("h3", {}, h("b", {}, diaCurto(d.dia)), SEMANA[diaDaSemana(d.dia)]), h("ul", {}, doDia(d.momentos)))));
    el.hidden = !dias.length;
  } };
}

// ---- A tela -----------------------------------------------------------------

let ondeParou = 0, voltando = false; // de volta de uma coleta: a posição da página

async function telaColetas(id) {
  if (id) return telaDaColeta(id);
  const minha = vez, hoje = cartaoDeHoje(), lista = listaDasColetas(() => { ondeParou = scrollY; });
  let pedido = 0, desenhada;
  async function mudou(c) {
    const este = ++pedido, a = c.andamento, nova = JSON.stringify([a?.id, a?.coletadas, a?.lidas, c.ultima?.id, c.ultima?.tipo, isoDoDia(0)]);
    hoje.mudar(c);
    if (nova === desenhada) return;
    const dias = await pedir("coletas/dias");
    if (este !== pedido || minha !== vez) return; // chegou outra resposta no meio, ou a pessoa foi para outra tela
    desenhada = nova;
    lista.mostrar(dias);
  }
  await mudou(await pedir("coletas"));
  veioDe = null;
  aoEntrar = () => {
    if (minha !== vez) return;
    if (voltando) scrollTo(0, ondeParou);
    voltando = false;
    const relogio = setInterval(hoje.tique, 1000);
    aoSair = () => { clearInterval(relogio); aoMudarColeta = null; };
    aoMudarColeta = mudou;
    vigiarColeta();
  };
  return [hoje.el, lista.el];
}

/** Uma coleta: o título e as notícias que ela trouxe, com as mesmas abas e as mesmas linhas da tela Notícias. */
async function telaDaColeta(id) {
  const c = await pedir("coleta", { id }), { noticias } = c, ordem = "rixn", volta = veioDe?.volta;
  let classe = veioDe?.href === location.hash ? veioDe.classe : "", limite = LIMITE;
  veioDe = null;
  noticias.sort((a, b) => (b.dia || "").localeCompare(a.dia || "") || ordem.indexOf(sigla(a.classe)) - ordem.indexOf(sigla(b.classe)));
  const quais = () => noticias.filter((n) => passa(n, classe));

  const abas = FILTROS.map(([chave, rotulo, acesos]) => h("button", { type: "button", class: "aba " + chave, "data-chave": chave, onclick: () => escolher(classe === chave ? "" : chave) },
    simbolo(acesos), h("span", {}, h("b", {}, milhar(noticias.filter((n) => passa(n, chave)).length)), rotulo)));
  const trilho = h("div", { class: "trilho abas", role: "group", "aria-label": "Filtrar por classe" }, abas), mover = comPilula(trilho);
  const total = h("h2", { "aria-live": "polite" }), linhas = h("ol", { class: "dias" }), rodape = h("div", { class: "fim-da-lista" });

  function escolher(chave) { classe = chave; limite = LIMITE; mostrar(); }
  function mostrar() {
    const ns = quais(), faltam = ns.length - limite, grupos = new Map();
    for (const a of abas) a.setAttribute("aria-pressed", a.dataset.chave === classe);
    trilho.dataset.classe = classe;
    mover();
    total.textContent = plural(ns.length, "notícia", "notícias");
    for (const n of ns.slice(0, limite)) grupos.set(n.dia, [...(grupos.get(n.dia) || []), n]);
    linhas.replaceChildren(...[...grupos].map(([dia, doDia]) => h("li", {},
      h("h3", {}, dia ? [h("b", {}, diaCurto(dia)), SEMANA[diaDaSemana(dia)]] : h("b", {}, "Sem data")), h("ul", {}, doDia.map(linhaDaNoticia)))));
    rodape.replaceChildren(...[!ns.length && h("p", { class: "sem-nada" }, "Nenhuma notícia aqui. Tente outra aba."),
      faltam > 0 && h("button", { type: "button", class: "botao leve", onclick: () => {
        const ja = limite;
        limite += LIMITE;
        mostrar();
        linhas.querySelectorAll("a")[ja].focus();
      } }, `Mostrar mais ${Math.min(LIMITE, faltam)}`),
      faltam > 0 && h("p", { class: "nota" }, `Mostrando ${milhar(limite)} de ${milhar(ns.length)}`)].filter(Boolean));
  }
  // A linha já abre a notícia. Aqui, logo depois, fica dito que a volta é para esta coleta e quais são as vizinhas.
  linhas.addEventListener("click", (e) => {
    const n = noticias.find((x) => "n-" + x.id === e.target.closest("a")?.id);
    if (!n) return;
    filtro.volta = null;
    veioDe = { href: location.hash, nome: "Voltar para a coleta", classe, volta: n.id, rolagem: 0,
      fila: quais().map((x) => ({ rodada: x.rodada, id: x.id, revisada: Boolean(x.revisao) })) };
  });

  const onde = quais().findIndex((n) => n.id === volta);
  if (onde >= limite) limite = onde + 1;
  mostrar();
  aoEntrar = () => { // de volta de uma notícia: para na linha dela
    const linha = onde >= 0 && document.getElementById("n-" + volta);
    if (linha) { linha.scrollIntoView({ block: "center" }); linha.focus({ preventScroll: true }); }
  };
  aoSair = () => { voltando = /^#\/coletas\/?$/.test(location.hash); };
  aoTecla = (e) => { if (e.key === "Escape" && classe) escolher(""); };

  const feitas = noticias.filter((n) => n.revisao).length, revisar = noticias.length - feitas;
  const frases = [feitas && plural(feitas, "já foi revisada", "já foram revisadas"),
    c.sem_arquivo ? `Os arquivos das ${milhar(c.coletadas)} que vieram não estão mais em dados/` : c.por_ler > 0 && `A IA ainda não leu ${milhar(c.por_ler)}`,
    c.sem_resposta && plural(c.sem_resposta, "site não respondeu", "sites não responderam")].filter(Boolean);
  return [h("div", { class: "passos" }, h("a", { class: "botao leve", href: "#/coletas" }, icone("esquerda"), h("span", {}, "Voltar para as coletas"))),
    cartao({ class: "cartao periodo" }, h("h1", { class: "nome-da-coleta" }, coletaDe(c.inicio)),
      h("div", { class: "periodo-resumo" }, h("span", { class: "complemento" }, diaCompleto(c.inicio.slice(0, 10))),
        h("p", { class: "guia" }, h("b", {}, revisar ? `${plural(revisar, "notícia", "notícias")} para revisar` : c.coletadas ? "Nenhuma notícia para revisar" : "Nenhuma notícia nova"), ". ", frases.map((f) => f + ". ")))),
    noticias.length > 0 && cartao({ class: "cartao lista-noticias" }, h("div", { class: "filtros" }, trilho), h("div", { class: "lista-topo" }, total),
      h("div", { class: "titulos", "aria-hidden": "true" }, h("span", {}, "Data"), h("div", {}, ["Notícia", "Assunto", "Local", "Site"].map((t) => h("span", {}, t)))), linhas, rodape)];
}
