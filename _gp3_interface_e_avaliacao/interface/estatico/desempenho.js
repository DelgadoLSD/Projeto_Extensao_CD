"use strict";
// A tela Desempenho: o que a IA disse comparado com o que a pessoa respondeu ao revisar cada notícia.
// Como no resto do site, laranja, amarelo e verde-acinzentado são sempre as classes. Acerto é verde vivo; erro, vermelho.

const POUCAS = 30; // abaixo disso, uma notícia só muda muito a porcentagem
const PLURAL = { r: ["Relevante", "Relevantes"], i: ["Inconclusiva", "Inconclusivas"], n: ["Não relevante", "Não relevantes"], x: ["Sem resposta", "Sem resposta"] };
// Os erros, do mais importante para o menos: nome, explicação e quais notícias entram.
const ERROS = {
  passou: ["Deixou passar", "Eram relevantes, e a IA não apontou.", (n) => n.certo === R && n.ia !== R],
  alarme: ["Alarmes falsos", "A IA apontou como relevantes, e não eram.", (n) => n.ia === R && n.certo !== R],
  outros: ["Outras trocas", "", (n) => n.ia !== R && n.certo !== R && n.ia !== n.certo],
};
const parte = (tem, total) => (total ? tem / total : null);
// O que a IA deixou passar só aparece se alguém revisar também as que ela deu como não relevantes.
const daParaSaberOQuePassou = (ns) => ns.some((n) => n.ia === N);

async function telaDesempenho() {
  const dados = await pedir("desempenho"), { revisadas } = dados;
  if (!revisadas.length) {
    return [cartao({ class: "cartao abertura vazia" }, h("div", { class: "pilha" }, h("h1", {}, "Ainda não há notícias revisadas"),
      h("p", { class: "guia" }, "Confirme ou corrija a análise das notícias. A cada revisão, esta página mostra quanto a IA acertou."),
      h("a", { class: "botao", href: "#/" }, "Revisar notícias")), simbolo("rixn"))];
  }
  const errosDaIa = listaDosErros(revisadas);
  if (veioDe) { // de volta de um erro: para onde a pessoa estava
    const { rolagem } = veioDe;
    veioDe = null;
    aoEntrar = () => scrollTo(0, rolagem);
  }
  return [aberturaDoDesempenho(dados), comoVoceRespondeu(revisadas, errosDaIa.mostrar), confianca(revisadas),
    h("div", { class: "dois" }, porPeriodo(revisadas), porCampo(revisadas)), errosDaIa.el];
}

// ---- Abertura ---------------------------------------------------------------

/** Cem quadradinhos na cor da classe: cada um vale 1%. Acesos, de baixo para cima, os acertos. */
function cemQuadrados(s, taxa) {
  const acesos = Math.round((taxa ?? 0) * 100);
  return h("div", { class: `cem ${s}${taxa == null ? " sem-dado" : ""}`, "aria-hidden": "true" }, Array.from({ length: 100 }, (_, k) => {
    const deBaixo = 9 - Math.floor(k / 10);
    return h("i", { class: deBaixo * 10 + k % 10 < acesos ? "aceso" : null, vars: { "--andar": deBaixo } });
  }));
}

function aberturaDoDesempenho({ revisadas: ns, total, simulada, de, ate }) {
  const acertos = ns.filter((n) => n.ia === n.certo).length, erros = ns.length - acertos;
  const classes = [R, I, N].map((c) => {
    const s = sigla(c), dela = ns.filter((n) => n.certo === c), certas = dela.filter((n) => n.ia === c).length;
    const taxa = c === R && !daParaSaberOQuePassou(ns) ? null : parte(certas, dela.length);
    return h("div", {}, cemQuadrados(s, taxa), taxa == null ? h("p", {}, c === R && dela.length ? "Revise também as não relevantes para saber" : `Você ainda não marcou nenhuma como ${PLURAL[s][0].toLowerCase()}`)
      : [h("b", {}, pct(taxa)), h("p", {}, h("strong", {}, `das ${PLURAL[s][1].toLowerCase()}`), `acertou ${milhar(certas)} de ${milhar(dela.length)}`)]);
  });
  const uma = ns.length === 1, titulo = uma ? (erros ? "A IA errou a classe da notícia que você revisou" : "A IA acertou a notícia que você revisou")
    : !acertos ? `A IA errou a classe das ${milhar(erros)} notícias que você revisou` : `A IA acertou ${erros ? `${milhar(acertos)} das ${milhar(ns.length)}` : `as ${milhar(acertos)}`} notícias que você revisou`;
  const frase = !erros ? `Você concordou com a classe${uma ? "" : " em todas"}.` : !acertos ? "Você corrigiu a classe que ela deu." : erros === 1 ? "Na outra, você corrigiu a classe que ela deu." : `Nas outras ${milhar(erros)}, você corrigiu a classe que ela deu.`;
  return cartao({ class: "cartao abertura" },
    h("div", { class: "abertura-texto" },
      h("h1", {}, titulo),
      h("p", { class: "guia" }, frase),
      simulada && h("p", { class: "nota" }, "Análise simulada: ainda não vale como resultado."),
      h("div", { class: "progresso" }, h("p", {}, "Ao todo, você já revisou ", h("b", {}, milhar(ns.length)), ` das ${milhar(total)} notícias que a IA leu`, de && `, publicadas ${de === ate ? "em" : "de"} ${deAte(de, ate)}`, "."),
        h("span", { class: "medidor", vars: { "--feito": Math.min(1, ns.length / total) } }),
        h("p", { class: "nota" }, ns.length < POUCAS && "Com mais revisões, o resultado fica mais confiável. ", "Nesta fase inicial, vale revisar todas, inclusive as não relevantes: no futuro, essas respostas podem servir para treinar a IA."),
        h("a", { class: "botao leve", href: "#/", onclick: () => { filtro.classe = "rev"; } }, "Revisar mais notícias"))),
    h("div", { class: "por-classe" }, h("h2", {}, "Quanto a IA acertou em cada classe"), h("div", { class: "por-classe-quadros" }, classes), h("p", { class: "nota" }, "Cada quadradinho vale 1%")));
}

// ---- O que você respondeu ----------------------------------------------------

/** Uma barra para cada resposta da IA, dividida pelo que a pessoa respondeu nas mesmas notícias. */
function comoVoceRespondeu(ns, verErros) {
  const linhas = ["r", "i", "n", "x"].map((s) => [s, ns.filter((n) => sigla(n.ia) === s)]).filter(([, dela]) => dela.length).map(([s, dela]) => {
    const partes = [s, ..."rin".replace(s, "")].map((c) => [c, dela.filter((n) => sigla(n.certo) === c).length]).filter(([, v]) => v);
    return h("div", { class: "resposta" },
      h("p", { class: "resposta-frase" }, s === "x" ? ["A IA ", h("b", {}, "não respondeu"), ` em ${plural(dela.length, "notícia", "notícias")}`]
        : ["A IA disse ", h("b", {}, PLURAL[s][0].toLowerCase()), ` em ${plural(dela.length, "notícia", "notícias")}`]),
      h("div", { class: "barra-respostas" }, partes.map(([c, v]) => h("div", { class: c, vars: { "--parte": v }, title: `${plural(v, "notícia", "notícias")}: você respondeu ${PLURAL[c][0].toLowerCase()}` }, h("span", {}, milhar(v))))),
      h("p", { class: "resposta-partes" }, partes.map(([c, v]) => h("span", {}, quadrado(c), c === s ? (partes.length === 1 ? "Você concordou com todas" : `Você concordou com ${milhar(v)}`) : `Você ${s === "x" ? "respondeu" : "corrigiu"} ${milhar(v)} ${s === "x" ? "como" : "para"} ${PLURAL[c][0].toLowerCase()}`))));
  });

  const achado = (chave) => {
    const [nome, sobre, entra] = ERROS[chave], v = ns.filter(entra).length, falta = chave === "passou" && !v && !daParaSaberOQuePassou(ns);
    return h("button", { type: "button", class: "achado", disabled: !v, onclick: () => verErros(chave) }, h("b", {}, falta ? "–" : milhar(v)),
      h("span", {}, h("strong", {}, nome), h("small", {}, falta ? "Para saber, revise também as não relevantes." : sobre)), v > 0 && icone("direita"));
  };
  return h("section", { class: "cartao" }, h("h2", {}, "O que a IA disse e o que você respondeu"), h("div", { class: "respostas-e-achados" }, h("div", { class: "respostas" }, linhas), h("div", { class: "achados" }, achado("passou"), achado("alarme"))));
}

// ---- Precisão e revocação ---------------------------------------------------

/** De cada dez: quadrados acesos na proporção, com o último aceso só em parte. */
function deDez(valor) {
  return h("div", { class: "dez", "aria-hidden": "true" }, Array.from({ length: 10 }, (_, i) => h("span", { vars: { "--cheio": Math.round(Math.max(0, Math.min(1, valor * 10 - i)) * 100) + "%" } })));
}

function confianca(ns) {
  const apontou = ns.filter((n) => n.ia === R).length, eram = ns.filter((n) => n.certo === R).length, achou = ns.filter((n) => n.ia === R && n.certo === R).length;
  const outras = daParaSaberOQuePassou(ns);
  const precisao = parte(achou, apontou), revocacao = outras ? parte(achou, eram) : null;
  const medida = (pergunta, nome, valor, frase, conta, alta, baixa, falta) => h("div", { class: "medida" }, h("h3", {}, pergunta),
    valor == null ? h("p", { class: "guia" }, falta) : [h("div", { class: "medida-valor" }, h("b", {}, pct(valor)), h("span", {}, nome)), deDez(valor), h("p", { class: "medida-frase" }, frase), h("p", { class: "nota" }, conta)],
    h("dl", { class: "medida-sentido" }, h("div", {}, h("dt", {}, "Se for alta"), h("dd", {}, alta)), h("div", {}, h("dt", {}, "Se for baixa"), h("dd", {}, baixa))));
  // Arredondar não pode esconder um erro: 95% são "mais de 9", e não 10.
  const dez = (v) => (v < 1 && v > .9 ? "mais de 9" : v > 0 && v < .1 ? "menos de 1" : String(Math.round(v * 10))), f1 = precisao && revocacao ? 2 * precisao * revocacao / (precisao + revocacao) : null;
  return cartao({ class: "cartao confianca" }, h("h2", {}, "Dá para confiar no que ela aponta?"),
    h("div", { class: "medidas" },
      medida("Quando a IA diz que é relevante, é mesmo?", "Precisão", precisao, precisao === 0 ? "Nenhuma das que ela apontou era relevante." : `De cada 10 notícias que ela aponta, ${dez(precisao)} ${/1$/.test(dez(precisao)) ? "é relevante" : "são relevantes"} de verdade.`, `${milhar(achou)} das ${milhar(apontou)} que ela apontou.`,
        "poucos alarmes falsos", "perde-se tempo com alarme falso", "Aparece quando você revisar alguma notícia que a IA apontou como relevante."),
      medida("Ela encontra tudo o que é relevante?", "Revocação", revocacao, revocacao === 0 ? "Ela não encontrou nenhuma das relevantes." : `De cada 10 notícias relevantes, ela encontra ${dez(revocacao)}.`, `${milhar(achou)} das ${milhar(eram)} que eram relevantes, entre as revisadas.`,
        "quase nada importante escapa", "eventos importantes ficam de fora", outras ? "Aparece quando houver alguma notícia relevante entre as revisadas." : "Aparece quando você revisar também notícias que a IA deu como não relevantes.")),
    f1 != null && h("p", { class: "equilibrio" }, h("b", {}, pct(f1)), h("span", {}, h("strong", {}, "F1, o equilíbrio das duas. "), "Só é alto quando a IA encontra o que importa sem dar muitos alarmes falsos.")));
}

// ---- Ao longo do tempo ------------------------------------------------------

let modoDoGrafico = "semana"; // continua valendo ao voltar para a tela

/** Colunas de 0 a 100%: a parte das notícias revisadas de cada dia, semana, mês ou ano em que a IA acertou. */
function porPeriodo(ns) {
  const CABEM = { dia: 10, semana: 7, mes: 12, ano: 12 }, NOMES = { dia: "dia", semana: "semana", mes: "mês", ano: "ano" };
  let grupos = [], fim = 0; // fim: a última coluna à vista é a anterior a ela
  function agrupar(modo) {
    const todos = new Map();
    for (const n of ns) if (n.dia) {
      const { de, ate } = intervalo({ modo, em: n.dia }), g = todos.get(de) || { de, ate, certas: 0, total: 0 };
      g.total++;
      g.certas += n.ia === n.certo;
      todos.set(de, g);
    }
    return [...todos.values()].sort((a, b) => a.de.localeCompare(b.de));
  }
  const rotulo = (g) => ({ dia: () => diaCurto(g.de), semana: () => `${diaCurto(g.de)} a ${diaCurto(g.ate)}`,
    mes: () => `${nomeDoMes(g.de).slice(0, 3)}/${g.de.slice(2, 4)}`, ano: () => g.de.slice(0, 4) }[modoDoGrafico]());

  const titulo = h("h2", {}), area = h("div", { class: "colunas-area" }), entre = h("span", {});
  const botoes = Object.entries(NOMES).map(([m, nome]) => h("button", { type: "button", "data-modo": m, onclick: () => trocar(m) }, maiuscula(nome)));
  const trilho = h("div", { class: "trilho tipos", role: "group", "aria-label": "Ver por" }, botoes), mover = comPilula(trilho);
  const setas = [-1, 1].map((s) => h("button", { type: "button", class: "redondo pequeno", "aria-label": s < 0 ? "Mais antigas" : "Mais recentes", onclick: () => { fim += s * CABEM[modoDoGrafico]; desenhar(s); } }, icone(s < 0 ? "esquerda" : "direita")));
  const folhear = h("div", { class: "folhear" }, setas[0], entre, setas[1]);

  function trocar(modo) {
    modoDoGrafico = modo;
    grupos = agrupar(modo);
    fim = grupos.length; // começa pelas mais recentes
    for (const b of botoes) b.setAttribute("aria-pressed", b.dataset.modo === modo);
    mover();
    titulo.textContent = `Acertos da IA por ${NOMES[modo]}`;
    desenhar();
  }
  function desenhar(sentido = 0) {
    const cabem = CABEM[modoDoGrafico];
    fim = Math.min(grupos.length, Math.max(Math.min(cabem, grupos.length), fim));
    const vistos = grupos.slice(Math.max(0, fim - cabem), fim);
    area.style.setProperty("--colunas", vistos.length);
    area.replaceChildren(...vistos.map((g) => h("div", { class: "coluna-taxa", title: `A IA acertou ${milhar(g.certas)} de ${plural(g.total, "notícia revisada", "notícias revisadas")}` },
      h("span", { class: "coluna-barra", vars: { "--taxa": g.certas / g.total } }, h("b", {}, pct(g.certas / g.total))), h("strong", {}, rotulo(g)), h("small", {}, `${milhar(g.certas)} de ${milhar(g.total)}`))));
    folhear.classList.toggle("some", grupos.length <= cabem); // guarda o lugar, para o cartão não mudar de altura
    setas[0].disabled = fim <= cabem;
    setas[1].disabled = fim >= grupos.length;
    if (vistos.length) entre.textContent = maiuscula(deAte(vistos[0].de, vistos.at(-1).ate));
    deslizarPara(area, sentido);
  }
  trocar(modoDoGrafico);
  return cartao({}, h("div", { class: "erros-topo" }, titulo, trilho), h("p", { class: "nota" }, "Das notícias que você revisou, pela data de publicação."),
    grupos.length ? [h("div", { class: "colunas-taxa" }, h("div", { class: "eixo", "aria-hidden": "true" }, ["100%", "50%", "0%"].map((t) => h("span", {}, t))), area), folhear]
      : h("p", { class: "guia" }, "As notícias revisadas não têm data."));
}

// ---- O que ela mais erra ----------------------------------------------------

/** Quantas vezes a pessoa corrigiu cada informação. A barra mede os erros: a maior é o que a IA mais erra. */
function porCampo(ns) {
  const NOMES = { classificacao: "Classe", categorias: "Categoria", localidade: "Local", data_evento: "Data", doenca_agravo: "Doença", evento: "Evento", explicacao: "Justificativa" };
  const linhas = Object.entries(NOMES).map(([campo, nome]) => {
    return { nome, erros: ns.filter((n) => n.corrigidos.includes(campo)).length };
  }).sort((a, b) => b.erros - a.erros);
  const maior = linhas[0].erros;
  return cartao({}, h("h2", {}, maior ? "Em que a IA mais erra" : "A IA não errou nenhuma informação"),
    h("p", { class: "nota" }, `Quantas vezes você corrigiu cada informação, em ${plural(ns.length, "notícia", "notícias")}.`),
    h("div", { class: "campos" }, linhas.map((l) => h("div", { class: "campo-taxa" + (l.erros && l.erros === maior ? " pior" : "") }, h("span", {}, l.nome),
      h("span", { class: "campo-barra" }, l.erros > 0 && h("i", { vars: { "--erros": l.erros / maior } })), h("b", {}, l.erros ? plural(l.erros, "erro", "erros") : "Nenhum")))));
}

// ---- Os erros, um por um ----------------------------------------------------

function listaDosErros(ns) {
  const erradas = ns.filter((n) => n.ia !== n.certo).sort((a, b) => (b.dia || "").localeCompare(a.dia || "")), MAIS = 8;
  const opcoes = [["todos", "Todos", () => true], ...Object.entries(ERROS).map(([k, [nome, , entra]]) => [k, nome, entra])].map(([k, nome, entra]) => ({ k, nome, quais: erradas.filter(entra) })).filter((o) => o.k === "todos" || o.quais.length);
  let escolhida = opcoes.some((o) => o.k === veioDe?.escolhida) ? veioDe.escolhida : "todos", limite = veioDe?.limite || MAIS;
  const botoes = opcoes.map((o) => h("button", { type: "button", "data-k": o.k, onclick: () => { limite = MAIS; desenhar(o.k); } }, o.nome, h("b", {}, milhar(o.quais.length))));
  const trilho = h("div", { class: "trilho tipos", role: "group", "aria-label": "Tipo de erro" }, botoes), mover = comPilula(trilho);
  const linhas = h("ol", {}), pe = h("div", { class: "fim-da-lista" });
  const resposta = (c, rotulo) => h("span", { class: "dado", "data-rotulo": rotulo }, quadrado(sigla(c)), PLURAL[sigla(c)][0]);
  function desenhar(k) {
    escolhida = k;
    for (const b of botoes) b.setAttribute("aria-pressed", b.dataset.k === k);
    mover();
    const { quais } = opcoes.find((o) => o.k === k), faltam = quais.length - limite;
    linhas.replaceChildren(...quais.slice(0, limite).map((n) => h("li", {}, h("a", { class: "erro-da-ia", href: hrefNoticia(n.rodada, n.id), onclick: () => { veioDe = { escolhida, limite, rolagem: scrollY }; } }, h("span", { class: "dado" }, n.dia ? diaCurto(n.dia) : "–"), manchete(n.titulo), resposta(n.ia, "A IA disse"), resposta(n.certo, "Você respondeu"), icone("direita")))));
    pe.replaceChildren(...(faltam > 0 ? [h("button", { type: "button", class: "botao leve", onclick: () => { limite += MAIS; desenhar(escolhida); } }, `Mostrar mais ${Math.min(MAIS, faltam)}`)] : []));
  }
  const el = cartao({ class: "cartao erros-da-ia" }, h("div", { class: "erros-topo" }, h("h2", {}, erradas.length ? "Onde a IA errou a classe" : "A IA não errou nenhuma classe"), erradas.length > 0 && trilho),
    erradas.length > 0 && [h("div", { class: "erros-titulos", "aria-hidden": "true" }, ["Data", "Notícia", "A IA disse", "Você respondeu", ""].map((t) => h("span", {}, t))), linhas, pe]);
  desenhar(escolhida);
  return { el, mostrar: (k) => { limite = MAIS; desenhar(k); el.scrollIntoView({ block: "start", behavior: calmo() ? "auto" : "smooth" }); } };
}
