"use strict";
// A tela de uma notícia: o texto de um lado e, do outro, o que o modelo entendeu, para confirmar ou corrigir.

// ---- O texto ----------------------------------------------------------------

/** O título entre aspas. As que ele já tem dentro viram simples, como no jornal. */
function entreAspas(titulo) {
  const dentro = (titulo || "sem título").replace(/(^|[\s(\[–—-])["“'‘](?=\S)/g, "$1‘").replace(/["”“']/g, "’");
  return `“${dentro}”`.replace("“‘", "“ ‘").replace("’”", "’ ”"); // um fio de espaço entre as duas
}
const manchete = (titulo, tag = "span", atributos = {}) => h(tag, { class: "manchete", ...atributos }, entreAspas(titulo));

/** A notícia em um cartão claro, nos dois temas: de onde veio, o título e o texto. */
function textoDaNoticia(n, paragrafos) {
  const link = linkSeguro(n.link);
  return h("article", { class: "texto" },
    h("p", { class: "origem" }, h("b", {}, n.fonte || "Site não informado"), h("span", {}, n.dia ? `Publicada em ${diaLongo(n.dia)}, ${SEMANA[diaDaSemana(n.dia)]}` : "Sem data"),
      link && h("a", { href: link, target: "_blank", rel: "noopener noreferrer" }, "Abrir no site", icone("fora"))),
    h("h1", {}, entreAspas(n.titulo)),
    h("div", { class: "corpo" }, paragrafos.length ? paragrafos : h("p", {}, "A coleta não conseguiu o texto desta notícia.")));
}

/** O texto e o que se lê ao lado dele. A coluna mais curta espera a outra, para as duas ficarem sempre à vista. */
function ladoALado(...colunas) {
  const olho = new ResizeObserver((vistas) => vistas.forEach(({ target }) => target.style.setProperty("--altura", target.offsetHeight + "px")));
  colunas.forEach((c) => olho.observe(c));
  return h("div", { class: "detalhe" }, colunas);
}

// ---- Campos da resposta -----------------------------------------------------
// Os mesmos na revisão de uma notícia e na tela Anotar. `valores` usa o formato do gabarito: "a|b" são dois
// valores, NENHUM é "a notícia não diz" e vazio é "ainda não respondido". `mudou` avisa cada mudança.

const NENHUM = "NENHUM";
const separar = (v) => (v && v !== NENHUM ? v.split("|").map((x) => x.trim()).filter(Boolean) : []);
const umaLinha = (texto) => texto.replace(/\s+/g, " ").trim();
// Nome de cada dado, na ordem em que aparecem
const CAMPOS = { classificacao: "Classe", categorias: "Categoria", evento: "O que aconteceu", localidade: "Onde",
  data_evento: "Quando", doenca_agravo: "Doença ou agravo", explicacao: "Justificativa" };
const SOBRE_CLASSE = { r: "Evento que a vigilância precisa conferir", i: "Pode ser importante, mas falta informação", n: "Não é evento de saúde em Minas Gerais" };

function campoDaClasse(valores, mudou) {
  const botoes = [R, I, N].map((c) => h("button", { type: "button", class: "ficha-classe " + sigla(c), "data-v": c, title: SOBRE_CLASSE[sigla(c)],
    onclick: () => { valores.classificacao = c; marcar(); mudou(); } }, simbolo(sigla(c)), ROTULO[sigla(c)]));
  const marcar = () => botoes.forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === valores.classificacao));
  marcar();
  return { el: h("div", { class: "classes", role: "group", "aria-label": "Classe" }, botoes) };
}

function campoDasCategorias(valores, opcoes, mudou) {
  const marcas = [...opcoes, [NENHUM, "Nenhuma destas", "Não se encaixa em nenhuma categoria"]].map(([chave, nome, sobre]) => {
    const marca = h("input", { type: "checkbox", onchange: () => {
      const outras = separar(valores.categorias).filter((x) => x !== chave);
      valores.categorias = chave === NENHUM ? (marca.checked ? NENHUM : "") : (marca.checked ? [...outras, chave] : outras).join("|");
      marcar();
      mudou();
    } });
    return { chave, marca, el: h("label", {}, marca, h("span", {}, h("b", {}, nome), h("small", {}, sobre))) };
  });
  const marcar = () => marcas.forEach((m) => { m.marca.checked = m.chave === NENHUM ? valores.categorias === NENHUM : separar(valores.categorias).includes(m.chave); });
  marcar();
  return { el: h("div", { class: "categorias", role: "group", "aria-label": "Categorias" }, marcas.map((m) => m.el)) };
}

/** Doença, local e data: cada valor vira uma etiqueta dentro da caixa. Enter ou sair dela inclui. */
function campoDeValores(valores, campo, dica, mudou) {
  const entrada = h("input", { id: "c-" + campo, autocomplete: "off", "aria-label": CAMPOS[campo], onblur: () => incluir(entrada.value),
    onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); incluir(entrada.value); } } });
  const caixa = h("div", { class: "caixa-de-valores", onclick: (e) => { if (e.target === caixa) entrada.focus(); } }, entrada);
  const nada = h("input", { type: "checkbox", onchange: () => guardar(nada.checked ? NENHUM : "") });
  function guardar(novo) { valores[campo] = novo; desenhar(); mudou(); }
  function incluir(texto) {
    entrada.value = "";
    const ja = separar(valores[campo]), novos = texto.split("|").map(umaLinha).filter((x) => x && !ja.includes(x));
    if (novos.length) guardar([...ja, ...novos].join("|"));
  }
  function desenhar() {
    const ja = separar(valores[campo]);
    nada.checked = valores[campo] === NENHUM;
    entrada.placeholder = valores[campo] ? "" : dica;
    while (caixa.firstChild !== entrada) caixa.firstChild.remove(); // a entrada não sai do lugar, para não perder o cursor
    entrada.before(...ja.map((v) => h("span", { class: "valor" }, v, h("button", { type: "button", "aria-label": "Tirar " + v,
      onclick: () => { guardar(ja.filter((x) => x !== v).join("|")); entrada.focus(); } }, icone("fechar")))));
  }
  desenhar();
  return { el: h("div", { class: "com-nada" }, caixa, h("label", { class: "marcar" }, nada, "A notícia não diz")), incluir };
}

/** O evento é uma frase. Uma por linha, se houver mais de um jeito de dizer. */
function campoDoEvento(valores, mudou) {
  const texto = h("textarea", { id: "c-evento", rows: 3, placeholder: "O que aconteceu, em uma frase curta", "aria-label": CAMPOS.evento,
    onchange: () => guardar(texto.value.split("\n").map(umaLinha).filter(Boolean).join("|")) });
  const nada = h("input", { type: "checkbox", onchange: () => guardar(nada.checked ? NENHUM : "") });
  function guardar(novo) { valores.evento = novo; desenhar(); mudou(); }
  function desenhar() { texto.value = separar(valores.evento).join("\n"); nada.checked = valores.evento === NENHUM; }
  desenhar();
  return { el: h("div", { class: "com-nada" }, texto, h("label", { class: "marcar" }, nada, "A notícia não relata um evento")),
    incluir: (novo) => guardar([...separar(valores.evento), novo].join("|")) };
}

function campoDaResposta(campo, valores, opcoes, mudou) {
  if (campo === "classificacao") return campoDaClasse(valores, mudou);
  if (campo === "categorias") return campoDasCategorias(valores, opcoes, mudou);
  if (campo === "evento") return campoDoEvento(valores, mudou);
  return campoDeValores(valores, campo, { localidade: "Município ou estado", data_evento: "Como está escrito na notícia", doenca_agravo: "Dengue, intoxicação…" }[campo], mudou);
}

/** As linhas do formulário, na mesma ordem e com as mesmas colunas nas duas telas. */
function linhasDaResposta(valores, opcoes, mudou, comentou) {
  const campos = {}, linha = (nome, ...conteudo) => h("div", { class: "linha-dado" }, h("h4", {}, nome), h("div", { class: "linha-campo" }, conteudo));
  const daResposta = Object.keys(CAMPOS).filter((c) => c !== "explicacao").map((c) => linha(CAMPOS[c], (campos[c] = campoDaResposta(c, valores, opcoes, mudou)).el));
  const comentario = linha("Comentário", h("textarea", { "aria-label": "Comentário", rows: 2, value: valores.comentario, placeholder: "Opcional",
    [comentou]: (e) => { valores.comentario = umaLinha(e.target.value); mudou(); } }));
  return { campos, linha, daResposta, comentario };
}

/** Selecionar um trecho do texto oferece mandá-lo para um campo: `usar(campo, trecho)`. */
function barraDoTrecho(texto, usar) {
  let trecho = "";
  const barra = h("div", { class: "barra-trecho", role: "group", "aria-label": "Usar o trecho selecionado", hidden: true }, h("span", {}, "Usar o trecho em"),
    ["evento", "localidade", "data_evento", "doenca_agravo"].map((campo) => h("button", { type: "button", class: "opcao",
      onpointerdown: (e) => e.preventDefault(), // sem isto, o toque no botão desfaz a seleção antes do clique
      onclick: () => { usar(campo, trecho); getSelection().removeAllRanges(); barra.hidden = true; } }, CAMPOS[campo])));
  function selecionou() {
    const s = getSelection(), dentro = s.rangeCount && !s.isCollapsed && texto.contains(s.getRangeAt(0).commonAncestorContainer);
    trecho = dentro ? umaLinha(s.toString()).replace(/^[\s,.;:]+|[\s,;:]+$/g, "") : "";
    barra.hidden = !trecho;
  }
  return { barra, selecionou };
}

// ---- A análise e a revisão --------------------------------------------------

const SOBRE_TRECHO = { no_titulo: "está no título", aproximada: "parecido com o texto, não idêntico", nao_encontrada: "não está no texto" };
const JUSTIFICATIVA = [["sustentada", "Correta"], ["parcial", "Em parte"], ["nao_sustentada", "Errada"]];
let veioDe = null; // quem abriu a notícia, quando não foi a lista: o Desempenho ou uma coleta, que traz o endereço e a fila dela
// Id da notícia: a correção começada e ainda não salva. Resiste a recarregar a página.
let rascunhos = new Map();
try { rascunhos = new Map(JSON.parse(sessionStorage.getItem("cris-rascunhos"))); } catch { /* começa sem nenhum */ }
function rascunhar(id, valores) {
  if (valores) rascunhos.set(id, valores); else rascunhos.delete(id);
  try { sessionStorage.setItem("cris-rascunhos", JSON.stringify([...rascunhos])); } catch { /* sem armazenamento */ }
}

/** Um valor do gabarito escrito para gente: "Viçosa e Ubá". */
function porExtenso(campo, v, opcoes) {
  const vs = separar(v);
  if (campo === "classificacao") return ROTULO[sigla(v)];
  if (!vs.length) return campo === "categorias" ? "Nenhuma" : "Não informado";
  if (campo === "evento") return vs.join(" ou ");
  return enumerar(campo === "categorias" ? vs.map((x) => opcoes.find((o) => o[0] === x)?.[1] || x) : vs.map(maiuscula));
}

/**
 * O que o modelo entendeu, em quadros. Confirmar ou corrigir marca a notícia como revisada.
 * `mudou(revisao)` avisa a tela. `seguir(recado)` abre a próxima para revisar, se houver, e diz se abriu.
 */
function revisaoDaNoticia(rodada, n, { irPara, mudou, seguir }) {
  const el = h("section", { class: "cartao analise" }), chegou = performance.now();
  let { revisao } = n, corrigindo = null; // corrigindo: os campos do formulário, se estiver aberto

  /** Guarda a revisão ou, sem `resposta`, desfaz. O recado sempre deixa voltar atrás. */
  async function gravar(resposta, botao) {
    const antes = revisao;
    if (botao) botao.disabled = true;
    try {
      ({ revisao = null } = await pedir(resposta ? "revisao" : "revisao/desfazer", {}, { rodada, id: n.id, ...resposta }));
    } catch (e) {
      if (botao) botao.disabled = false;
      avisar("Não foi salvo. " + e.message);
      return;
    }
    rascunhar(n.id, null);
    mudou(revisao);
    const recado = !revisao ? "Revisão desfeita" : revisao.corrigidos.length ? "Correção salva" : "Notícia revisada";
    if (botao && !antes && seguir(recado)) return; // só na primeira revisão: quem volta para mudar a resposta fica na notícia
    mostrar();
    avisar(recado,
      () => gravar(antes && Object.fromEntries(Object.entries({ ...antes, acertou: antes.acertou || "sim" }).filter(([, v]) => typeof v === "string"))));
  }

  /** O quadro trocou de conteúdo: volta ao começo dele, que no celular fica depois do texto. */
  const irAoComeco = () => { if (innerWidth > 960) scrollTo({ top: 0 }); else el.scrollIntoView({ block: "start" }); };

  function mostrar() {
    const fechou = corrigindo;
    corrigindo = null;
    getSelection().removeAllRanges(); // a barra de usar trecho fecha junto com o formulário
    const caixa = (nome, largura, ...conteudo) => h("div", { class: "caixa " + largura }, h("dt", {}, nome), h("dd", {}, conteudo));
    // Corrigido: vale a resposta da pessoa, com a do modelo riscada embaixo.
    const dado = (nome, campo, largura = "") => {
      const trocado = revisao?.corrigidos.includes(campo), v = trocado ? revisao[campo] : n.resposta[campo], s = sigla(v), vazio = !separar(v).length;
      const errados = n.fora_do_texto.filter((x) => x.startsWith(campo + ": ")).map((x) => x.slice(campo.length + 2));
      return h("div", { class: `caixa ${largura} ${campo === "classificacao" ? "da-classe " + s : ""}` }, h("dt", {}, trocado && campo === "classificacao" ? "Classe" : nome),
        h("dd", { class: vazio ? "vazio" : null }, campo === "classificacao" && quadrado(s), porExtenso(campo, v, n.opcoes)),
        trocado && revisao.desta_analise && h("dd", { class: "riscado" }, porExtenso(campo, n.resposta[campo], n.opcoes)),
        !trocado && errados.length > 0 && h("dd", { class: "alerta" }, `${errados.length < separar(v).length ? enumerar(errados) + ": " : ""}não está no texto`));
    };
    const trecho = (e, i) => {
      const conteudo = [h("b", {}, String(i + 1)), h("span", {}, e.trecho)], aviso = n.paragrafos.length > 0 && SOBRE_TRECHO[e.situacao];
      return h("li", {}, e.marcada ? h("button", { type: "button", title: "Ver no texto", onclick: () => irPara(i + 1) }, conteudo) : h("div", {}, conteudo), aviso && h("p", { class: "alerta" }, maiuscula(aviso)));
    };
    const tempo = n.tempo_s != null && n.tempo_s.toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " s";
    const desfazer = h("button", { type: "button", class: "botao leve", onclick: () => gravar(null, desfazer) }, "Desfazer");
    const confirmar = h("button", { type: "button", class: "botao", onclick: () => {
      if (performance.now() - chegou > 700) gravar({ acertou: "sim" }, confirmar); // um clique duplo na notícia anterior não confirma esta
    } }, "Confirmar análise");
    const corrigir = h("button", { type: "button", class: "botao leve", onclick: abrirFormulario }, n.classe ? "Corrigir" : "Responder");

    el.replaceChildren(...[
      h("div", { class: "analise-topo" }, h("h2", {}, "O que o modelo entendeu"), h("p", { class: "nota" }, [n.modelo, n.prompt, tempo].filter(Boolean).join(", "))),
      n.simulada && h("p", { class: "nota" }, "Análise simulada: ainda não vale como resultado."),
      h("dl", { class: "caixas" },
        dado("Classe sugerida", "classificacao", "meia"), dado("Categoria", "categorias", "meia"),
        dado("Evento", "evento", "inteira"),
        dado("Local", "localidade"), dado("Data do evento", "data_evento"), dado("Doença ou agravo", "doenca_agravo"),
        n.justificativa && caixa("Justificativa da classe", "inteira longa", n.justificativa,
          revisao?.corrigidos.includes("explicacao") && h("p", { class: "alerta" }, revisao.explicacao === "parcial" ? "Na revisão: correta em parte" : "Na revisão: errada")),
        n.incertezas.length > 0 && caixa("Informações que faltam na notícia", "inteira longa", h("ul", {}, n.incertezas.map((x) => h("li", {}, x)))),
        n.evidencias.length > 0 && caixa("Trechos da notícia que embasam a resposta", "inteira longa", h("ol", { class: "trechos" }, n.evidencias.map(trecho))),
        (n.problemas.length > 0 || n.erro) && caixa("Fora do formato", "inteira longa", [...n.problemas, n.erro].filter(Boolean).join("; ")),
        revisao?.comentario && caixa("Comentário da revisão", "inteira longa", revisao.comentario)),
      h("div", { class: "acoes fixas" }, revisao
        ? [h("p", {}, h("span", {}, "Revisada em"), h("b", {}, `${diaLongo(revisao.em)}, ${revisao.em.slice(11, 16)}`)), h("div", {}, corrigir, desfazer)]
        : [n.classe && confirmar, corrigir]),
    ].filter(Boolean));
    if (fechou) irAoComeco();
  }

  /** O mesmo formulário da tela Anotar, já com a resposta do modelo: a pessoa muda só o que precisar. */
  function abrirFormulario() {
    const antes = rascunhos.get(n.id) || (revisao?.acertou && revisao.desta_analise ? revisao : null);
    const valores = { ...n.resposta, explicacao: "", comentario: "" };
    if (antes) for (const c of Object.keys(valores)) valores[c] = antes[c];
    const guardar = () => rascunhar(n.id, { ...valores });
    const { campos, linha, daResposta, comentario } = linhasDaResposta(valores, n.opcoes, guardar, "oninput");
    const botoes = JUSTIFICATIVA.map(([v, nome]) => h("button", { type: "button", class: "opcao", "data-v": v,
      onclick: () => { valores.explicacao = valores.explicacao === v ? "" : v; marcar(); guardar(); } }, nome));
    const marcar = () => botoes.forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === valores.explicacao));
    marcar();
    const salvar = h("button", { type: "submit", class: "botao" }, "Salvar correção");
    el.replaceChildren(h("form", { class: "pilha", novalidate: true, onsubmit: (e) => { e.preventDefault(); gravar({ ...valores, acertou: "nao" }, salvar); } },
      h("h2", {}, "Qual é a resposta certa?"),
      h("div", { class: "linhas" }, daResposta, n.justificativa && linha("Justificativa do modelo", h("p", { class: "citada" }, n.justificativa), h("div", { class: "opcoes tres" }, botoes)), comentario),
      h("div", { class: "acoes fixas" }, salvar, h("button", { type: "button", class: "botao leve", onclick: () => { rascunhar(n.id, null); mostrar(); } }, "Cancelar"))));
    corrigindo = campos;
    if (el.isConnected) irAoComeco();
  }

  if (rascunhos.has(n.id)) abrirFormulario(); else mostrar();
  return { el, corrigindo: () => Boolean(corrigindo), usar: (campo, trecho) => corrigindo[campo].incluir(trecho) };
}

// ---- A tela -----------------------------------------------------------------

async function telaNoticia(rodada, id) {
  const n = await pedir("noticia", { rodada, id });

  const vistos = new Set();
  const paragrafos = n.paragrafos.map((p) => h("p", {}, p.map(({ t, n: i }, k) => {
    if (!i) return t;
    const primeiro = !vistos.has(i) && vistos.add(i), ultimo = p[k + 1]?.n !== i;
    return h("mark", { "data-n": i, id: primeiro ? "e" + i : null }, t, ultimo && h("sup", {}, "\u2060" + i));
  })));
  /** Leva ao trecho grifado e o acende. */
  const irPara = (i) => {
    for (const x of document.querySelectorAll("mark")) x.classList.toggle("aceso", x.dataset.n === String(i));
    document.getElementById("e" + i).scrollIntoView({ block: "center", behavior: calmo() ? "auto" : "smooth" });
  };

  const texto = textoDaNoticia(n, paragrafos), passos = passosDaNoticia(rodada, id, n.revisao);
  const revisao = revisaoDaNoticia(rodada, n, { irPara, mudou: passos.revisada, seguir: passos.seguir });
  const { barra, selecionou } = barraDoTrecho(texto, revisao.usar);
  aoSelecionar = () => { if (revisao.corrigindo()) selecionou(); else barra.hidden = true; };
  aoSair = () => { if (rascunhos.has(id)) avisar("Correção não salva", () => { location.hash = hrefNoticia(rodada, id); }, "Voltar"); };
  return [passos.el, ladoALado(texto, revisao.el), barra];
}

/** A barra de cima: volta para a lista, passa para as vizinhas na mesma ordem e diz se já foi revisada. */
function passosDaNoticia(rodada, id, revisao) {
  const avulsa = rodada === "avulsas", fila = veioDe ? veioDe.fila || [] : filtro.fila, i = avulsa ? -1 : fila.findIndex((n) => n.id === id);
  const esta = fila[i], minha = vez; // a vez desta tela: se mudou, a pessoa já foi para outra
  const vizinha = (passo) => (i < 0 ? undefined : fila[i + passo]);
  const abrir = (n, lado) => { sentido = lado; (veioDe || filtro).volta = n.id; location.hash = hrefNoticia(n.rodada, n.id); };
  const ir = (passo) => { const n = vizinha(passo); if (n) abrir(n, passo); };
  aoTecla = (e) => { if (e.key === "ArrowLeft") ir(-1); if (e.key === "ArrowRight") ir(1); };
  const botaoDe = (passo, nome, conteudo) => h("button", { type: "button", class: "botao leve", disabled: !vizinha(passo), onclick: () => ir(passo) }, conteudo, h("span", { class: "so-leitor" }, nome));
  const quais = { rev: "para revisar", feitas: "revisadas", r: "relevantes", i: "inconclusivas", n: "não relevantes" }[(veioDe || filtro).classe] ?? "notícias";
  const situacao = h("span", { class: "situacao" }, selo(revisao));
  return {
    el: h("div", { class: "passos" },
      h("a", { class: "botao leve", href: veioDe ? veioDe.href || "#/desempenho" : avulsa ? "#/analisar" : "#/" }, icone("esquerda"), h("span", {}, veioDe ? veioDe.nome || "Voltar para o desempenho" : avulsa ? "Analisar outra" : ["Voltar", h("span", { class: "so-largo" }, " para a lista")])),
      i >= 0 && h("div", { class: "passos-fila" }, botaoDe(-1, "Notícia anterior", [icone("esquerda"), h("span", { class: "so-largo" }, "Anterior")]),
        h("span", {}, `${milhar(i + 1)} de ${milhar(fila.length)}`, h("span", { class: "so-largo" }, " " + quais)),
        botaoDe(1, "Próxima notícia", [h("span", { class: "so-largo" }, "Próxima"), icone("direita")])), situacao),
    revisada: (r) => { situacao.replaceChildren(selo(r)); situacao.classList.toggle("agora", Boolean(r)); if (esta) esta.revisada = Boolean(r); },
    seguir: (recado) => {
      const proxima = esta && minha === vez && fila.slice(i + 1).find((n) => !n.revisada);
      if (!proxima) return false;
      abrir(proxima, 1);
      addEventListener("hashchange", () => avisar(recado, () => abrir(esta, -1), "Voltar"), { once: true }); // depois que a troca de tela apaga o recado antigo
      return true;
    },
  };
}
