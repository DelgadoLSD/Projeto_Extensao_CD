"use strict";
// A tela Notícias: um cartão para o período, com o gráfico, e outro para a lista, com os filtros dela.

// O símbolo do CRIS é a legenda: um quadrado laranja, um amarelo e quatro verdes, como as três classes.
// Chave, nome e as classes que passam, que são também os quadrados acesos no símbolo.
// "Para revisar" e "Revisadas" olham ainda se alguém já revisou a notícia. Sem nenhuma escolhida (""), aparecem todas.
const FILTROS = [["rev", "Para revisar", "rixn"], ["feitas", "Revisadas", "rixn"], ["r", "Relevantes", "r"], ["i", "Inconclusivas", "i"], ["n", "Não relevantes", "n"], ["todas", "Todas", "rixn"]];
const REVISAO = { rev: false, feitas: true };
const LIMITE = 20;
// Fica fora da tela para continuar valendo na volta de uma notícia. sites: vazio quer dizer todos.
// dias: os escolhidos no gráfico. fila: as notícias da lista, para passar de uma à outra na tela da notícia.
const filtro = { periodo: null, sites: [], busca: "", classe: "", dias: null, limite: LIMITE, fila: [], volta: null };
const lembrar = () => { try { sessionStorage.setItem("cris-filtro", JSON.stringify(filtro)); } catch { /* sem armazenamento */ } };
try { Object.assign(filtro, JSON.parse(sessionStorage.getItem("cris-filtro"))); } catch { /* começa do zero */ }
const classesDe = (aba) => FILTROS.find((f) => f[0] === aba)?.[2] ?? "rixn";
const passa = (n, aba = filtro.classe) => classesDe(aba).includes(sigla(n.classe)) && (REVISAO[aba] ?? Boolean(n.revisao)) === Boolean(n.revisao);
const nomesDosSites = () => (filtro.sites.length > 3 ? `${filtro.sites.length} sites` : enumerar(filtro.sites));

async function telaNoticias() {
  const base = await carregarRodadas();
  if (base.vazio) return base.vazio;
  const dados = await pedir("noticias");
  const todas = dados.noticias;
  if (!todas.length) {
    return [cartao({}, cabeca("Nenhuma notícia para mostrar", `${plural(dados.sem_noticia, "análise existe, mas a notícia dela não está", "análises existem, mas as notícias delas não estão")} no arquivo de notícias.`))];
  }
  const paraBusca = (s) => semAcento(s).replace(/[^a-z0-9]+/g, " ").trim(); // "covid 19" acha "Covid-19"
  for (const n of todas) n.chave = paraBusca([n.titulo, ...n.doenca, ...n.categorias, ...n.local].join(" "));
  const dias = [...new Set(todas.map((n) => n.dia).filter(Boolean))].sort();
  const coleta = dias.length ? { de: dias[0], ate: dias.at(-1) } : null;
  const guardado = coleta && filtro.periodo && intervalo(filtro.periodo);
  if (coleta && !(guardado && guardado.de <= coleta.ate && guardado.ate >= coleta.de)) filtro.periodo = { modo: "mes", em: coleta.ate };
  let noticias = []; // as do período, dos sites e da busca; a classe e os dias do gráfico só filtram a lista

  const noTempo = (n) => { if (!n.dia) return !coleta || Boolean(filtro.periodo.tudo); const { de, ate } = intervalo(filtro.periodo); return n.dia >= de && n.dia <= ate; };
  const lista = cartaoDaLista(dados, { noTempo, mudou: atualizar, mudouClasse: () => quando?.acender(), verTudo: () => quando?.ir(todoOPeriodo(coleta)) });
  const quando = coleta && cartaoDoPeriodo(nosFiltros, dias, { mudou: atualizar, escolheu: () => lista.mostrar(noticias) });

  /** As notícias dos sites e da busca escolhidos, de qualquer data. */
  function nosFiltros() {
    const q = paraBusca(filtro.busca);
    return todas.filter((n) => (!filtro.sites.length || filtro.sites.includes(n.fonte)) && (!q || n.chave.includes(q)));
  }

  /** Refaz tudo. `sentido` diz para que lado o gráfico desliza: -1, 1 ou 0. */
  function atualizar(sentido = 0) {
    filtro.limite = LIMITE;
    const achadas = nosFiltros();
    noticias = achadas.filter(noTempo);
    quando?.desenhar(noticias, sentido);
    lista.mostrar(noticias, achadas.filter((n) => !noTempo(n)));
  }
  // De volta de uma notícia, a lista vem aberta até a linha dela. Se ela já saiu daqui, porque foi revisada, vale a seguinte.
  const { fila: antiga, limite } = filtro, saiu = antiga.findIndex((n) => n.id === filtro.volta);
  atualizar();
  const aqui = new Set(filtro.fila.map((n) => n.id));
  filtro.volta = saiu < 0 ? null : [...antiga.slice(saiu), ...antiga.slice(0, saiu).reverse()].find((n) => aqui.has(n.id))?.id || null;
  const abertas = Math.max(limite, filtro.fila.findIndex((n) => n.id === filtro.volta) + 1);
  if (abertas > filtro.limite) { filtro.limite = abertas; lista.mostrar(noticias); }

  aoTecla = (e) => { if (e.key === "ArrowLeft") quando?.andar(-1); if (e.key === "ArrowRight") quando?.andar(1); if (e.key === "Escape") lista.soltar(); };
  aoClicarNoVazio = () => lista.soltar();
  aoEntrar = () => { // de volta de uma notícia: para na linha dela
    const linha = filtro.volta && document.getElementById("n-" + filtro.volta);
    filtro.volta = null;
    if (linha) { linha.scrollIntoView({ block: "center" }); linha.focus({ preventScroll: true }); }
  };
  return [...avisosDeErro(base.com_erro), quando?.el, lista.el].filter(Boolean);
}

// ---- Cartão do período ------------------------------------------------------

function cartaoDoPeriodo(nosFiltros, dias, { mudou, escolheu }) {
  const coleta = { de: dias[0], ate: dias.at(-1) };
  /** Para o calendário: a classe mais importante que falta revisar em cada dia e quantas faltam em cada mês e ano. */
  function opcoes() {
    const marcas = new Map(), revisar = new Map(), peso = "nxir";
    for (const n of nosFiltros()) if (n.dia) {
      const falta = passa(n, "rev"), s = falta ? sigla(n.classe) : "n";
      if (!marcas.has(n.dia) || peso.indexOf(s) > peso.indexOf(marcas.get(n.dia))) marcas.set(n.dia, s);
      for (const chave of [n.dia.slice(0, 4), n.dia.slice(0, 7)]) revisar.set(chave, (revisar.get(chave) || 0) + falta);
    }
    return { coleta, marcas, contagem: (c) => revisar.get(c), escolher: (p) => { caixaNome.fechar(); caixaDatas.fechar(); ir(p); } };
  }

  const nome = h("h1", {}), complemento = h("span", { class: "complemento" }), resumo = h("p", { class: "guia" });
  const titulo = h("button", { type: "button", class: "periodo-nome", title: "Escolher outro" }, nome, icone("baixo"));
  const modos = MODOS.map(([m, rotulo]) => h("button", { type: "button", "data-modo": m, onclick: () => trocarModo(m) }, rotulo));
  const datas = h("button", { type: "button", "data-modo": "livre" }, icone("calendario"), h("span", {}, h("span", { class: "so-largo" }, "Escolher datas"), h("span", { class: "so-cel" }, "Datas")));
  const trilho = h("div", { class: "trilho modos", role: "group", "aria-label": "Ver por" }, modos, datas);
  const mover = comPilula(trilho);
  const setas = [-1, 1].map((s) => {
    const para = h("span", {});
    return { s, para, el: h("button", { type: "button", class: "seta", onclick: () => andar(s) }, icone(s < 0 ? "esquerda" : "direita"), para) };
  });
  const recente = h("button", { type: "button", class: "ligacao", onclick: () => ir({ ...filtro.periodo, nome: undefined, em: coleta.ate }) }, "Ir para as mais recentes");
  const grafico = criarGrafico({ escolheu, abrir: (p) => ir(p) });

  const caixaNome = flutuante(titulo, () => calendario(filtro.periodo.modo, filtro.periodo, opcoes()));
  const caixaDatas = flutuante(datas, () => calendario("livre", filtro.periodo, opcoes()), "direita");

  /** Vai para outro período e desliza para o lado dele. */
  function ir(p) {
    const antes = intervalo(filtro.periodo), depois = intervalo(p);
    filtro.periodo = p;
    filtro.dias = null;
    mudou(Math.sign(emMs(depois.de) - emMs(antes.de)));
  }
  function andar(sentido) {
    const p = vizinho(filtro.periodo, sentido, dias);
    if (p) ir(p);
  }
  /** Troca a lente sem perder o lugar: o dia escolhido, o último visto ou o mais recente do período. */
  function trocarModo(modo) {
    if (modo === filtro.periodo.modo) return;
    const { de, ate } = filtro.dias || intervalo(filtro.periodo), { em } = filtro.periodo;
    ir({ modo, em: em >= de && em <= ate && dias.includes(em) ? em : dias.findLast((d) => d >= de && d <= ate) || coleta.ate });
  }

  function desenhar(noticias, sentido) {
    const p = filtro.periodo, { ate } = intervalo(p), [n1, n2 = ""] = nomeDoPeriodo(p);
    nome.textContent = n1;
    nome.classList.toggle("longo", n1.length > 30); // o que cruza o ano encolhe, para caber em uma linha
    complemento.textContent = n2;
    for (const b of [...modos, datas]) b.setAttribute("aria-pressed", b.dataset.modo === p.modo);
    mover();
    for (const { s, para, el: seta } of setas) {
      const v = vizinho(p, s, dias);
      seta.disabled = !v;
      para.replaceChildren(...(v ? nomeCurto(v, ate) : s < 0 ? "início da coleta" : "mais recente").split(/(?<= a) /).map((linha) => h("span", {}, linha)));
    }
    recente.classList.toggle("some", p.modo === "livre" || ate >= coleta.ate);

    const conta = (c) => noticias.filter((n) => !n.revisao && sigla(n.classe) === c).length;
    const [rel, inc, inv, nao] = [conta("r"), conta("i"), conta("x"), conta("n")], feitas = noticias.filter((n) => n.revisao).length;
    const rev = rel + inc + inv + nao, tipos = [rel && plural(rel, "relevante", "relevantes"), inc && `${milhar(inc)} em dúvida`, inv && `${milhar(inv)} sem resposta do modelo`, nao && plural(nao, "não relevante", "não relevantes")].filter(Boolean);
    const quais = tipos.length > 1 ? `: ${enumerar(tipos)}` : rev > 1 ? (rel ? ", todas relevantes" : inc ? ", todas em dúvida" : nao ? ", todas não relevantes" : ", sem resposta do modelo") : "";
    const de = filtro.sites.length ? ` de ${nomesDosSites()}` : "", com = filtro.busca.trim() ? ` com “${filtro.busca.trim()}”` : "";
    resumo.replaceChildren(h("b", {}, rev ? `${plural(rev, "notícia", "notícias")} para revisar` : noticias.length ? "Nenhuma notícia para revisar" : "Nenhuma notícia"),
      noticias.length ? `${quais}. ${feitas ? `${plural(feitas, "já foi revisada", "já foram revisadas")}. ` : ""}O modelo leu ${milhar(noticias.length)}${de}${com}.` : `${de}${com} neste período.`);
    grafico.desenhar(noticias, p, coleta, sentido);
  }

  const palco = h("div", { class: "palco" }, setas[0].el, grafico.palco, setas[1].el);
  // No celular, deslizar o dedo troca de período.
  let toque = null;
  palco.addEventListener("touchstart", (e) => { toque = e.touches.length === 1 ? e.touches[0] : null; }, { passive: true });
  palco.addEventListener("touchend", (e) => {
    const x = toque && e.changedTouches[0].clientX - toque.clientX, y = toque && e.changedTouches[0].clientY - toque.clientY;
    if (toque && Math.abs(x) > 56 && Math.abs(y) < 48) andar(x > 0 ? -1 : 1);
    toque = null;
  }, { passive: true });

  const el = cartao({ class: "cartao periodo", onpointerdown: grafico.aoApertar, onclick: grafico.aoClicar, onkeydown: grafico.aoTeclar },
    h("div", { class: "periodo-topo" }, h("div", { class: "ancora" }, titulo, caixaNome.el), h("div", { class: "ancora" }, trilho, caixaDatas.el)),
    h("div", { class: "periodo-resumo" }, complemento, resumo, recente), palco, grafico.legenda);
  return { el, ir, andar, desenhar, acender: grafico.acender };
}

// ---- Gráfico ----------------------------------------------------------------
// Cada notícia é um quadrado. Em um dia só, eles ficam por site e abrem a notícia;
// nos outros períodos, empilhados por dia, semana ou mês.

const alturaDasTorres = () => (innerWidth > 760 && innerHeight < 850 ? 150 : 184); // px da mais alta
const PILHA = ["r", "i", "x", "n"]; // de baixo para cima: no chão, o que importa, para comparar um dia com o outro

/** Uma coluna por dia, semana, mês ou ano: o bastante para as datas nunca se encostarem. */
function montarColunas(noticias, p) {
  const { de, ate } = intervalo(p), dias = quantosDias(de, ate);
  const tipo = p.modo === "ano" ? "mes" : p.modo !== "livre" || dias <= 45 ? "dia" : dias <= 190 ? "semana" : dias <= 1100 ? "mes" : "ano";
  const colunas = [], porDia = new Map();
  for (let ini = de; ini <= ate;) {
    let fim = intervalo({ modo: tipo, em: ini }).ate;
    if (fim > ate) fim = ate;
    const col = { ini, fim, r: 0, i: 0, n: 0, x: 0, total: 0, feitas: { r: 0, i: 0, n: 0, x: 0 } };
    colunas.push(col);
    for (let d = ini; d <= fim; d = maisDias(d, 1)) porDia.set(d, col);
    ini = maisDias(fim, 1);
  }
  for (const n of noticias) {
    const col = porDia.get(n.dia);
    if (col) { const s = sigla(n.classe); col[s]++; col.total++; if (n.revisao) col.feitas[s]++; }
  }
  return { tipo, colunas };
}

/** Os quadrados de uma classe: cheios os que faltam revisar e, por cima, vazados os já revisados. */
function quadradosDe(col, s, vale) {
  const todos = Math.ceil(col[s] / vale), feitas = col.feitas[s] === col[s] ? todos : Math.min(todos - 1, Math.floor(col.feitas[s] / vale));
  return Array.from({ length: todos }, (_, i) => quadrado(s, i < todos - feitas ? "" : "feita"));
}

/** O maior quadrado que cabe em `largura` e quantas notícias ele precisa valer para a torre caber na altura. */
function medirQuadrado(colunas, largura, altura) {
  for (let dez = 1; ; dez *= 10) {
    for (const vale of [dez, 2 * dez, 5 * dez]) {
      const maior = Math.max(1, ...colunas.map((c) => PILHA.reduce((t, s) => t + Math.ceil(c[s] / vale), 0)));
      for (let lado = 24; lado >= 6; lado--) {
        const vao = lado > 9 ? 3 : 2, passo = lado + vao;
        const porLinha = Math.ceil(maior / Math.floor(altura / passo));
        if (porLinha * passo <= largura * .82 || (lado === 6 && porLinha === 1)) return { vale, lado, vao, porLinha };
      }
    }
  }
}

function criarGrafico({ escolheu, abrir }) {
  const grade = h("div", { class: "colunas" });
  const dica = h("div", { class: "dica", hidden: true });
  const palco = h("div", { class: "quadro" }, grade, dica);
  const legenda = h("div", { class: "legenda" });
  const toque = matchMedia("(pointer: coarse)").matches;
  let colunas = [], botoes = [], tipo = "dia", vale = 1, largura = 0, pedido = null, mosaico = false;
  let inicio = null, ancora = 0, arrastou = false;

  const partes = (c) => [["r", "relevante", "relevantes"], ["i", "inconclusiva", "inconclusivas"], ["x", "sem resposta válida", "sem resposta válida"],
    ["n", "não relevante", "não relevantes"]].filter(([s]) => c[s]).map(([s, um, varios]) => [s, plural(c[s], um, varios) + (c.feitas[s] ? ` (${plural(c.feitas[s], "revisada", "revisadas")})` : "")]);
  const nome = (c) => (tipo === "dia" ? `${maiuscula(SEMANA[diaDaSemana(c.ini)])}, ${diaEMes(c.ini)}` : tipo === "semana" ? `Semana de ${deAte(c.ini, c.fim)}` : nomeDoPeriodo({ modo: tipo, em: c.ini })[0]);

  function desenhar(noticias, periodo, coleta, sentido = 0) {
    if (noticias) pedido = { noticias, periodo, coleta };
    largura = grade.clientWidth;
    if (!largura) return; // ainda fora da tela: o ResizeObserver chama de novo
    esconderDica();
    mosaico = pedido.periodo.modo === "dia";
    if (mosaico) desenharMosaico(); else desenharColunas();
    marcar();
    if (sentido) deslizarPara(grade, sentido);
  }
  new ResizeObserver(() => { if (pedido && grade.clientWidth !== largura) desenhar(); }).observe(grade);

  function vazio(texto) { grade.replaceChildren(h("p", { class: "sem-nada" }, texto)); }

  function desenharColunas() {
    ({ tipo, colunas } = montarColunas(pedido.noticias, pedido.periodo));
    const cada = largura / colunas.length, altura = alturaDasTorres(), m = medirQuadrado(colunas, cada, altura);
    vale = m.vale;
    // O rótulo mais completo que cabe. Se nem o curto couber, aparece de tantas em tantas colunas,
    // recomeçando em cada mês, para o dia 1º sempre aparecer, com o nome do mês.
    // Em um mês, o nome dele já está no título: embaixo bastam o dia e o dia da semana.
    const umMes = colunas[0].ini.slice(0, 7) === colunas.at(-1).ini.slice(0, 7);
    const curto = { dia: umMes ? colunas.length > 7 : cada < 42, mes: cada < 74 }[tipo], pular = Math.ceil((curto ? 24 : 48) / cada);
    const viraMes = colunas.map((c, i) => tipo === "dia" && !umMes && (i === 0 || c.ini.slice(8) === "01"));
    let desde = 0;
    const aparece = colunas.map((c, i) => { if (viraMes[i]) desde = i; return (i - desde) % pular === 0 && !viraMes.slice(i + 1, i + pular).includes(true); });
    const rotulo = (c, i) => {
      if (tipo === "dia") {
        const s = SEMANA[diaDaSemana(c.ini)];
        if (curto && viraMes[i]) return [String(Number(c.ini.slice(8))), nomeDoMes(c.ini).slice(0, 3)];
        return [curto ? String(Number(c.ini.slice(8))) : diaCurto(c.ini), cada > 110 ? s : cada > 24 ? s.slice(0, 3) : ""];
      }
      if (tipo === "semana") return [diaCurto(c.ini), cada > 62 ? `a ${diaCurto(c.fim)}` : ""];
      // No ano, embaixo do mês vai quantas relevantes ele tem.
      if (pedido.periodo.modo === "ano") return [curto ? nomeDoMes(c.ini).slice(0, 3) : nomeDoMes(c.ini), c.total && cada > 46 ? milhar(c.r) : ""];
      if (tipo === "mes") return [curto ? nomeDoMes(c.ini).slice(0, 3) : nomeDoMes(c.ini), (i === 0 || c.ini.slice(5, 7) === "01") ? c.ini.slice(0, 4) : ""];
      return [c.ini.slice(0, 4), ""];
    };
    const rotulos = colunas.map(rotulo), duasLinhas = rotulos.some((l) => l[1]); // todas com a mesma altura, para o chão ficar reto
    botoes = colunas.map((c, i) => {
      const janelas = PILHA.flatMap((s) => quadradosDe(c, s, vale));
      janelas.forEach((q, j) => q.style.setProperty("--andar", Math.floor(j / m.porLinha)));
      const [l1, l2] = rotulos[i];
      return h("button", { type: "button", class: "coluna", disabled: !c.total, "aria-label": `${nome(c)}: ${plural(c.total, "notícia", "notícias")}`,
        onpointerenter: () => dicaDaColuna(i), onpointerleave: esconderDica },
        h("span", { class: "torre" }, janelas), h("span", { class: "data" + (aparece[i] ? "" : " oculta") + (curto && viraMes[i] ? " vira" : "") }, h("b", {}, l1), duasLinhas && h("small", {}, l2 && pedido.periodo.modo === "ano" && quadrado("r"), l2 || "\u00a0")));
    });
    grade.className = "colunas" + (tipo === "dia" && colunas.length > 7 ? " de-dias" : "");
    grade.replaceChildren(...botoes);
    for (const [k, v] of Object.entries({ "--colunas": colunas.length, "--lado": `${m.lado}px`, "--vao": `${m.vao}px`,
      "--torre": `${m.porLinha * (m.lado + m.vao) - m.vao}px`, "--altura": `${altura}px` })) grade.style.setProperty(k, v);
    if (!pedido.noticias.length) vazio("Nenhuma notícia com esses filtros. Use as setas para mudar de período ou limpe os filtros.");
  }

  /** Um dia: uma linha por site, e cada quadrado abre a notícia dele. */
  function desenharMosaico() {
    colunas = botoes = [];
    vale = 1;
    const sites = new Map(), ordem = "rixn";
    for (const n of pedido.noticias) sites.set(n.fonte || "Sem site", [...(sites.get(n.fonte || "Sem site") || []), n]);
    grade.className = "colunas mosaico";
    grade.replaceChildren(...[...sites].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0], "pt-BR")).map(([site, ns]) =>
      h("div", { class: "fileira" }, h("p", {}, h("b", {}, site), h("small", {}, plural(ns.length, "notícia", "notícias"))),
        h("div", { class: "pecas" }, ns.sort((a, b) => ordem.indexOf(sigla(a.classe)) - ordem.indexOf(sigla(b.classe))).map((n) =>
          h("a", { href: hrefNoticia(n.rodada, n.id), class: `q ${sigla(n.classe)}${n.revisao ? " feita" : ""}`, "aria-label": n.titulo, onclick: () => { filtro.volta = n.id; veioDe = null; },
            onpointerenter: (e) => dicaDaNoticia(e.currentTarget, n), onpointerleave: esconderDica }))))));
    if (!sites.size) vazio("Nenhuma notícia com esses filtros neste dia.");
  }

  // --- Escolha de dias ---

  function marcar() {
    const { dias } = filtro, passam = classesDe(filtro.classe);
    for (const s of PILHA) grade.classList.toggle("sem-" + s, !passam.includes(s));
    grade.classList.toggle("so-uma", passam.length === 1);
    grade.classList.toggle("so-feitas", filtro.classe === "feitas");
    grade.classList.toggle("por-fazer", filtro.classe === "rev");
    grade.classList.toggle("so-todas", filtro.classe === "todas");
    grade.classList.toggle("escolhendo", Boolean(dias));
    const escolhidas = colunas.filter((c, i) => {
      const sim = Boolean(dias) && c.ini >= dias.de && c.fim <= dias.ate;
      if (botoes[i].getAttribute("aria-pressed") !== String(sim)) botoes[i].setAttribute("aria-pressed", sim);
      return sim;
    });
    const soma = (campo) => escolhidas.reduce((t, c) => t + c[campo], 0);
    const um = { dia: "um dia", semana: "uma semana", mes: "um mês", ano: "um ano" }[tipo], dela = tipo === "semana" ? "dela" : "dele";
    const sozinha = dias && escolhidas.length === 1 && escolhidas[0];
    legenda.replaceChildren(...(dias ? [
      h("button", { type: "button", class: "ficha-dias", title: "Voltar a ver o período todo", onclick: () => escolher(null) }, maiuscula(deAte(dias.de, dias.ate)), icone("fechar")),
      h("span", {}, `${plural(soma("total"), "notícia", "notícias")}, ${plural(soma("r"), "relevante", "relevantes")}`),
      sozinha && h("button", { type: "button", class: "ligacao", onclick: () => abrir({ modo: tipo, em: sozinha.fim }) }, { dia: "Abrir este dia", semana: "Abrir esta semana", mes: "Abrir este mês", ano: "Abrir este ano" }[tipo]),
    ] : [h("span", {}, (vale > 1 ? `Cada quadrado vale até ${milhar(vale)} notícias` : "Cada quadrado é uma notícia") + (pedido.noticias.some((n) => n.revisao) ? "; os vazados já foram revisados. " : ". ")
      + (mosaico ? "Passe o mouse para ler o título e clique para abrir."
        : toque ? `Toque em ${um} para ver só as notícias ${dela}.` : `Clique em ${um} para ver só as notícias ${dela} ou arraste para escolher mais de ${um.split(" ")[0]}.`))]).filter(Boolean));
  }

  /** Trocou de aba: os quadrados dela acendem de baixo para cima, como os de um dia escolhido. */
  let apagar = null;
  function acender() {
    marcar();
    clearTimeout(apagar);
    grade.classList.remove("acendendo");
    grade.getBoundingClientRect(); // para a animação recomeçar
    grade.classList.add("acendendo");
    apagar = setTimeout(() => grade.classList.remove("acendendo"), 700);
  }

  function escolher(dias) {
    esconderDica();
    filtro.dias = dias;
    filtro.limite = LIMITE;
    marcar();
    escolheu();
  }
  const escolherEntre = (a, b) => escolher({ de: colunas[Math.min(a, b)].ini, ate: colunas[Math.max(a, b)].fim });

  // Clicar escolhe, arrastar escolhe vários, clicar no vazio do cartão ou apertar Esc desfaz.
  const indice = (e) => botoes.indexOf(e.target.closest?.(".coluna"));
  const ladoALado = (x) => { const r = grade.getBoundingClientRect(); return Math.max(0, Math.min(colunas.length - 1, Math.floor((x - r.left) / r.width * colunas.length))); };
  function aoApertar(e) {
    arrastou = false;
    inicio = e.pointerType !== "touch" && e.button === 0 && indice(e) >= 0 ? indice(e) : null;
  }
  grade.addEventListener("pointermove", (e) => {
    if (inicio === null) return;
    if (!e.buttons) { inicio = null; return; }
    const i = ladoALado(e.clientX);
    if (!arrastou && i === inicio) return;
    if (!arrastou) { arrastou = true; grade.setPointerCapture(e.pointerId); esconderDica(); }
    ancora = inicio;
    escolherEntre(inicio, i);
  });
  for (const fim of ["pointerup", "pointercancel"]) grade.addEventListener(fim, () => { inicio = null; });

  function aoClicar(e) {
    if (arrastou) { arrastou = false; e.stopPropagation(); return; } // o clique que termina o arraste
    const i = indice(e);
    if (i < 0) {
      if (filtro.dias && !e.target.closest("button, a, h1, .flutuante")) escolher(null);
      return;
    }
    if (e.shiftKey && filtro.dias) { escolherEntre(ancora, i); return; }
    ancora = i;
    const c = colunas[i], { dias } = filtro;
    if (dias && dias.de === c.ini && dias.ate === c.fim) escolher(null); else escolherEntre(i, i);
  }
  function aoTeclar(e) { if (e.key === "Escape" && filtro.dias) escolher(null); }

  // --- Dica ao passar o mouse ---

  /** Embaixo do que está sob o mouse, para não cobrir nem as torres nem o texto de cima. */
  function mostrarDica(alvo, ...conteudo) {
    if (arrastou || toque || filtro.dias) return; // com um dia escolhido, a legenda já diz
    dica.replaceChildren(...conteudo.filter(Boolean));
    dica.hidden = false;
    const a = alvo.getBoundingClientRect(), q = palco.getBoundingClientRect(), meia = dica.offsetWidth / 2;
    dica.style.setProperty("left", `${Math.max(0, Math.min(q.width - 2 * meia, a.left + a.width / 2 - q.left - meia))}px`);
    dica.style.setProperty("top", `${a.bottom - q.top + 8}px`);
  }
  function esconderDica() { dica.hidden = true; }
  const dicaDaColuna = (i) => mostrarDica(botoes[i], h("p", {}, h("b", {}, plural(colunas[i].total, "notícia", "notícias")), h("span", {}, nome(colunas[i]))),
    h("p", {}, partes(colunas[i]).map(([s, texto]) => h("span", { class: "parte" }, quadrado(s), texto))));
  const dicaDaNoticia = (alvo, n) => mostrarDica(alvo, manchete(n.titulo, "p"), h("p", {}, h("span", { class: "parte" }, quadrado(sigla(n.classe)), ROTULO[sigla(n.classe)] + (n.revisao ? ", já revisada" : ""))));

  return { palco, legenda, desenhar, acender, aoApertar, aoClicar, aoTeclar };
}

// ---- Cartão da lista --------------------------------------------------------

function cartaoDaLista({ noticias: todas, sem_noticia, sem_analise, simulada }, { noTempo, mudou, mudouClasse, verTudo }) {
  let noticias = [], emOutrasDatas = []; // as outras só contam em uma busca ou nas revisadas
  const semData = todas.filter((n) => !n.dia).length, contagem = new Map();
  for (const n of todas) if (n.fonte) contagem.set(n.fonte, (contagem.get(n.fonte) || 0) + 1);
  const sites = [...contagem].sort((a, b) => a[0].localeCompare(b[0], "pt-BR"));
  filtro.sites = filtro.sites.filter((s) => contagem.has(s));

  // --- Abas das classes
  const abas = FILTROS.map(([chave, rotulo, acesos]) => {
    const quantas = h("b", {});
    const el = h("button", { type: "button", class: "aba " + chave, onclick: () => escolher(filtro.classe === chave ? "" : chave) },
      simbolo(acesos), h("span", {}, quantas, rotulo));
    return { chave, acesos, quantas, el };
  });
  /** Escolhe uma aba ou, com "", nenhuma: aparecem todas e nada brilha. */
  function escolher(chave) {
    filtro.classe = chave;
    filtro.limite = LIMITE;
    mostrar(noticias);
    mudouClasse();
  }
  const trilho = h("div", { class: "trilho abas", role: "group", "aria-label": "Filtrar por classe" }, abas.map((a) => a.el));
  const mover = comPilula(trilho);

  // --- Busca e sites
  const busca = h("input", { id: "busca", type: "search", autocomplete: "off", placeholder: "Buscar por título, assunto ou local", "aria-label": "Buscar", value: filtro.busca,
    oninput: () => { filtro.busca = busca.value; mudou(); } });
  const escolhidos = h("span", {});
  const botaoSites = h("button", { type: "button", class: "botao leve escolher-sites" }, escolhidos, icone("baixo"));
  const caixaSites = flutuante(botaoSites, () => {
    const agora = todas.filter(noTempo);
    const marcas = [["", agora.length], ...sites.map(([s]) => [s, agora.filter((n) => n.fonte === s).length])].map(([s, n]) => {
      const marca = h("input", { type: "checkbox", onchange: () => {
        const outros = filtro.sites.filter((x) => x !== s);
        filtro.sites = !s ? [] : marca.checked ? [...outros, s].sort((a, b) => a.localeCompare(b, "pt-BR")) : outros;
        if (filtro.sites.length === sites.length) filtro.sites = [];
        marcar();
        mudou();
      } });
      return { s, marca, el: h("label", {}, marca, h("span", {}, s || "Todos os sites"), h("small", {}, milhar(n))) };
    });
    const marcar = () => marcas.forEach((m) => { m.marca.checked = m.s ? filtro.sites.includes(m.s) : !filtro.sites.length; });
    marcar();
    return h("div", { class: "sites" }, marcas.map((m) => m.el));
  }, "direita");
  const limpar = h("button", { type: "button", class: "ligacao", onclick: () => {
    Object.assign(filtro, { sites: [], busca: "", dias: null });
    busca.value = "";
    mudou();
  } }, "Limpar filtros");

  const total = h("h2", { "aria-live": "polite" });
  const outras = h("button", { type: "button", class: "ligacao", onclick: verTudo });
  const linhas = h("ol", { class: "dias" }), rodape = h("div", { class: "fim-da-lista" });
  const titulos = h("div", { class: "titulos", "aria-hidden": "true" }, h("span", {}, "Data"), h("div", {}, ["Notícia", "Assunto", "Local", "Site"].map((t) => h("span", {}, t))));

  function mostrar(novas, outrasDatas = emOutrasDatas) {
    noticias = novas;
    emOutrasDatas = outrasDatas;
    const { dias, periodo } = filtro, ordem = "rixn";
    const dosDias = noticias.filter((n) => !dias || (n.dia >= dias.de && n.dia <= dias.ate));
    for (const a of abas) {
      a.quantas.textContent = milhar(dosDias.filter((n) => passa(n, a.chave)).length);
      a.el.setAttribute("aria-pressed", a.chave === filtro.classe);
    }
    trilho.dataset.classe = filtro.classe;
    mover();
    escolhidos.textContent = filtro.sites.length > 1 ? `${filtro.sites.length} sites` : filtro.sites[0] || "Todos os sites";
    botaoSites.classList.toggle("ativo", filtro.sites.length > 0);
    limpar.classList.toggle("some", !filtro.sites.length && !filtro.busca.trim() && !dias);

    const visiveis = dosDias.filter((n) => passa(n))
      .sort((a, b) => (b.dia || "").localeCompare(a.dia || "") || ordem.indexOf(sigla(a.classe)) - ordem.indexOf(sigla(b.classe)));
    filtro.fila = visiveis.map(({ rodada, id, revisao }) => ({ rodada, id, revisada: Boolean(revisao) }));
    const qual = { rev: " para revisar", feitas: [" revisada", " revisadas"], r: [" relevante", " relevantes"], i: [" inconclusiva", " inconclusivas"], n: [" não relevante", " não relevantes"] }[filtro.classe] ?? "";
    total.textContent = plural(visiveis.length, "notícia", "notícias") + (Array.isArray(qual) ? qual[visiveis.length === 1 ? 0 : 1] : qual)
      + (dias ? noPeriodo({ modo: "livre", ...dias }) : periodo ? noPeriodo(periodo) : "");

    const [a1, a2] = periodo ? Object.values(intervalo(periodo)).map((d) => d.slice(0, 4)) : []; // com mais de um ano, a data diz qual
    const grupos = new Map();
    for (const n of visiveis.slice(0, filtro.limite)) grupos.set(n.dia, [...(grupos.get(n.dia) || []), n]);
    linhas.replaceChildren(...[...grupos].map(([dia, ns]) => h("li", {},
      h("h3", {}, dia ? [h("b", {}, diaCurto(dia)), SEMANA[diaDaSemana(dia)] + (a1 === a2 ? "" : `, ${dia.slice(0, 4)}`)] : h("b", {}, "Sem data")), h("ul", {}, ns.map(linhaDaNoticia)))));
    titulos.hidden = !visiveis.length;

    const fora = filtro.busca.trim() || filtro.classe === "feitas" ? emOutrasDatas.filter((n) => passa(n)).length : 0;
    outras.textContent = `Há mais ${milhar(fora)} em outras datas: ver todas`;
    outras.classList.toggle("some", !fora);
    lembrar();

    const faltam = visiveis.length - filtro.limite;
    rodape.replaceChildren(...[
      !visiveis.length && h("p", { class: "sem-nada" }, filtro.classe === "rev" && dosDias.some((n) => n.revisao) ? "Tudo revisado por aqui." : filtro.classe === "feitas" ? "Nenhuma notícia revisada neste período."
        : "Nenhuma notícia aqui. Tente outra aba, outro período ou limpe os filtros."),
      faltam > 0 && h("button", { type: "button", class: "botao leve", onclick: () => {
        const ja = filtro.limite;
        filtro.limite += LIMITE;
        mostrar(noticias);
        linhas.querySelectorAll("a")[ja].focus();
      } }, `Mostrar mais ${Math.min(LIMITE, faltam)}`),
      faltam > 0 && h("p", { class: "nota" }, `Mostrando ${milhar(filtro.limite)} de ${milhar(visiveis.length)}`),
      semData > 0 && periodo && !periodo.tudo && h("p", { class: "nota" }, `${plural(semData, "notícia sem data só aparece", "notícias sem data só aparecem")} em “Todo o período”, em Escolher datas.`),
      sem_analise > 0 && h("p", { class: "nota" }, `${plural(sem_analise, "notícia coletada ainda não foi analisada", "notícias coletadas ainda não foram analisadas")} pelo modelo.`),
      sem_noticia > 0 && h("p", { class: "nota" }, `${plural(sem_noticia, "análise ficou", "análises ficaram")} de fora: a notícia não está no arquivo de notícias.`),
    ].filter(Boolean));
  }

  const el = cartao({ class: "cartao lista-noticias" },
    h("div", { class: "filtros" }, trilho,
      h("div", { class: "barra-filtros" }, h("div", { class: "com-icone" }, icone("busca"), busca), h("div", { class: "ancora" }, botaoSites, caixaSites.el))),
    h("div", { class: "lista-topo" }, total, h("div", { class: "lista-acoes" }, outras, limpar),
      simulada && h("p", { class: "nota" }, "Análise simulada: ainda não vale como resultado.")),
    titulos, linhas, rodape);
  return { el, mostrar, soltar: () => { if (filtro.classe || filtro.dias) { filtro.dias = null; escolher(""); } } };
}

/** " em dezembro de 2026", " de 3 a 10 de dezembro de 2026", " nos últimos 30 dias". */
function noPeriodo(p) {
  if (p.tudo) return " em todo o período";
  if (p.nome) return " nos ú" + p.nome.slice(1);
  const { de, ate } = intervalo(p);
  return p.modo === "mes" ? ` em ${mesEAno(de)}` : p.modo === "ano" ? ` em ${de.slice(0, 4)}` : `${de === ate ? " em" : " de"} ${deAte(de, ate)}`;
}

const resumir = (vs) => (vs.length > 3 ? `${vs.slice(0, 2).join(", ")} e mais ${vs.length - 2}` : vs.join(", "));

function linhaDaNoticia(n) {
  const s = sigla(n.classe), dado = (rotulo, valor) => h("span", { class: "dado", "data-rotulo": rotulo }, valor || h("i", {}, "–"));
  return h("li", {}, h("a", { class: "noticia", id: "n-" + n.id, href: hrefNoticia(n.rodada, n.id), onclick: () => { filtro.volta = n.id; veioDe = null; } }, quadrado(s, n.revisao ? "feita" : ""),
    h("span", { class: "chamada" }, manchete(n.titulo), h("span", { class: "so-leitor" }, ROTULO[s])),
    dado("Assunto", maiuscula(resumir(n.doenca.length ? n.doenca : n.categorias))), dado("Local", resumir(n.local)), dado("Site", n.fonte), n.revisao ? selo(true) : icone("direita")));
}
