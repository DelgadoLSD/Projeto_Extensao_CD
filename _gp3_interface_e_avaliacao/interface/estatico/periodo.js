"use strict";
// Datas, períodos e o calendário da tela Notícias.
// As datas são sempre "AAAA-MM-DD": assim comparar texto é comparar data.

const DIA = 864e5;
const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const SEMANA = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const emMs = (iso) => Date.parse(iso + "T00:00:00Z");
const emIso = (ms) => new Date(ms).toISOString().slice(0, 10);
const maisDias = (iso, n) => emIso(emMs(iso) + n * DIA);
const quantosDias = (de, ate) => (emMs(ate) - emMs(de)) / DIA + 1;
const diaDaSemana = (iso) => new Date(emMs(iso)).getUTCDay();
const inicioDoMes = (iso) => iso.slice(0, 8) + "01";
const fimDoMes = (iso) => emIso(Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)), 0));
const maisMeses = (iso, n) => emIso(Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1 + n, 1));
const nomeDoMes = (iso) => MESES[Number(iso.slice(5, 7)) - 1];
const mesEAno = (iso) => `${nomeDoMes(iso)} de ${iso.slice(0, 4)}`;
const diaDoMes = (iso) => (iso.slice(8) === "01" ? "1º" : String(Number(iso.slice(8))));
const diaEMes = (iso) => `${diaDoMes(iso)} de ${nomeDoMes(iso)}`;
const maiuscula = (s) => s.charAt(0).toUpperCase() + s.slice(1);

/** "9 de dezembro de 2026", "3 a 10 de dezembro de 2026" ou "28 de nov. a 5 de dez. de 2026". */
function deAte(de, ate) {
  const ano = ` de ${ate.slice(0, 4)}`, curto = (d) => `${diaDoMes(d)} de ${nomeDoMes(d).slice(0, 3)}.`;
  if (de === ate) return diaEMes(de) + ano;
  if (de.slice(0, 7) === ate.slice(0, 7)) return `${diaDoMes(de)} a ${diaEMes(ate)}${ano}`;
  return curto(de) + (de.slice(0, 4) === ate.slice(0, 4) ? "" : ` de ${de.slice(0, 4)}`) + ` a ${curto(ate)}${ano}`;
}

// ---- Períodos ---------------------------------------------------------------
// { modo: "dia", "semana", "mes" ou "ano", em: um dia qualquer dentro dele }
// { modo: "livre", de, ate, nome (opcional), tudo (inclui notícia sem data) }

const todoOPeriodo = (coleta) => ({ modo: "livre", nome: "Todo o período", ...coleta, tudo: true });
const MODOS = [["dia", "Dia"], ["semana", "Semana"], ["mes", "Mês"], ["ano", "Ano"]];

function intervalo({ modo, em, de, ate }) {
  if (modo === "dia") return { de: em, ate: em };
  if (modo === "semana") return { de: maisDias(em, -diaDaSemana(em)), ate: maisDias(em, 6 - diaDaSemana(em)) };
  if (modo === "mes") return { de: inicioDoMes(em), ate: fimDoMes(em) };
  if (modo === "ano") return { de: em.slice(0, 4) + "-01-01", ate: em.slice(0, 4) + "-12-31" };
  return { de, ate };
}

/** Número da semana na vigilância: de domingo a sábado, no ano em que cai a quarta-feira dela. */
function semanaEpidemiologica(domingo) {
  const quarta = maisDias(domingo, 3);
  return Math.ceil(quantosDias(quarta.slice(0, 4) + "-01-01", quarta) / 7);
}

/** O nome em destaque e, quando ajuda, um complemento menor. */
function nomeDoPeriodo(p) {
  const { de, ate } = intervalo(p);
  if (p.modo === "mes") return [maiuscula(mesEAno(de))];
  if (p.modo === "ano") return [de.slice(0, 4)];
  if (p.modo === "dia") return [deAte(de, ate), maiuscula(SEMANA[diaDaSemana(de)])];
  if (p.modo === "semana") return [deAte(de, ate), `Semana epidemiológica ${semanaEpidemiologica(de)}`];
  return p.nome ? [p.nome, deAte(de, ate)] : [deAte(de, ate), plural(quantosDias(de, ate), "dia", "dias")];
}

/** Nome curto, para as setas. */
function nomeCurto(p, perto) {
  const { de, ate } = intervalo(p);
  const ano = de.slice(0, 4) === perto.slice(0, 4) ? "" : ` de ${de.slice(0, 4)}`;
  if (p.modo === "mes") return nomeDoMes(de) + ano;
  if (p.modo === "ano") return de.slice(0, 4);
  if (p.modo === "dia") return `${diaDoMes(de)} de ${nomeDoMes(de).slice(0, 3)}${ano}`;
  return `${diaCurto(de)} a ${diaCurto(ate)}`;
}

/** O período seguinte (1) ou o anterior (-1) que tem notícia, ou null. `dias`: os que têm, em ordem. */
function vizinho(p, sentido, dias) {
  const { de, ate } = intervalo(p);
  if (p.modo === "livre") {
    const n = quantosDias(de, ate) * sentido, novo = { modo: "livre", de: maisDias(de, n), ate: maisDias(ate, n) };
    return !p.tudo && dias.some((d) => d >= novo.de && d <= novo.ate) ? novo : null;
  }
  const em = sentido < 0 ? dias.findLast((d) => d < de) : dias.find((d) => d > ate);
  return em ? { modo: p.modo, em } : null;
}

// ---- Calendário -------------------------------------------------------------
// Cada dia com notícia leva um quadradinho, da cor da classe mais importante dele.

/** Cabeçalho com setas, igual no mês e no ano. Seta null fica escondida: dois meses lado a lado só têm as de fora. */
function cabecaDoCalendario(nome, antes, depois, andar) {
  const seta = (icon, rotulo, pode, n) => h("button", { type: "button", class: "redondo pequeno" + (pode === null ? " some" : ""), "aria-label": rotulo, disabled: !pode, onclick: () => andar(n) }, icone(icon));
  return h("div", { class: "cal-topo" }, seta("esquerda", "Anterior", antes, -1), h("b", {}, nome), seta("direita", "Próximo", depois, 1));
}

/** A grade de um mês. `estado(dia)` devolve as classes do dia; `pode(dia)`, se dá para clicar nele. */
function gradeDoMes(mes, { marcas, estado, pode, escolher, passar }) {
  const semanas = [];
  for (let d = maisDias(mes, -diaDaSemana(mes)); d <= fimDoMes(mes); d = maisDias(d, 7)) {
    semanas.push(h("div", { class: "cal-semana" }, Array.from({ length: 7 }, (_, i) => {
      const dia = maisDias(d, i), marca = marcas.get(dia);
      if (dia.slice(0, 7) !== mes.slice(0, 7)) return h("span", {});
      return h("button", { type: "button", class: "cal-dia " + estado(dia), "data-dia": dia, disabled: !pode(dia), "aria-label": deAte(dia, dia),
        onclick: () => escolher(dia), onpointerenter: () => passar?.(dia) }, String(Number(dia.slice(8))), marca && quadrado(marca));
    })));
  }
  return h("div", { class: "cal-mes" }, h("div", { class: "cal-semana cal-nomes", "aria-hidden": "true" }, SEMANA.map((s) => h("span", {}, s[0].toUpperCase()))), semanas);
}

/**
 * O que abre ao clicar no nome do período ou em "Escolher datas". Muda com o modo:
 * dia e semana mostram um mês; mês mostra o ano; ano, os anos; livre, datas prontas e dois meses.
 */
function calendario(modo, atual, { coleta, marcas, contagem, escolher }) {
  const el = h("div", { class: "calendario " + modo });
  const agora = intervalo(atual);
  let mes = inicioDoMes(agora.ate > coleta.ate ? coleta.ate : agora.ate < coleta.de ? coleta.de : agora.ate);

  if (modo === "ano" || modo === "mes") {
    const numero = (chave) => { const n = contagem(chave); return n == null ? h("small", {}, "sem notícias") : h("small", {}, quadrado(n ? "r" : "n"), `${milhar(n)} para revisar`); };
    const opcao = (chave, nome, escolhida) => h("button", { type: "button", class: "cal-opcao", "aria-pressed": String(escolhida), disabled: contagem(chave) == null,
      onclick: () => escolher({ modo, em: chave.length === 4 ? (chave === coleta.ate.slice(0, 4) ? coleta.ate : chave + "-12-31") : chave + "-01" }) }, h("b", {}, nome), numero(chave));
    const desenhar = () => {
      const ano = mes.slice(0, 4);
      if (modo === "ano") {
        const anos = Array.from({ length: Number(coleta.ate.slice(0, 4)) - Number(coleta.de.slice(0, 4)) + 1 }, (_, i) => String(Number(coleta.ate.slice(0, 4)) - i));
        el.replaceChildren(h("div", { class: "cal-opcoes" }, anos.map((a) => opcao(a, a, a === agora.de.slice(0, 4)))));
        return;
      }
      el.replaceChildren(cabecaDoCalendario(ano, ano > coleta.de.slice(0, 4), ano < coleta.ate.slice(0, 4), (n) => { mes = maisMeses(mes, 12 * n); desenhar(); }),
        h("div", { class: "cal-opcoes" }, MESES.map((nome, i) => { const c = `${ano}-${String(i + 1).padStart(2, "0")}`; return opcao(c, nome, c === agora.de.slice(0, 7)); })));
    };
    desenhar();
    return el;
  }

  // Dois meses lado a lado só onde cabem, e só para escolher um intervalo.
  const dois = modo === "livre" && matchMedia("(min-width: 900px)").matches;
  let [a, b] = modo === "livre" && atual.modo === "livre" ? [agora.de, agora.ate] : [null, null], sobre = null;
  if (dois && inicioDoMes(coleta.de) < mes) mes = maisMeses(mes, -1);
  const guia = h("p", { class: "cal-guia", role: "status" }), clique = matchMedia("(pointer: coarse)").matches ? "Toque" : "Clique";
  const ver = h("button", { type: "button", class: "botao", onclick: () => escolher(a === b && marcas.has(a) ? { modo: "dia", em: a } : { modo: "livre", de: a, ate: b }) }, "Ver notícias");
  const grades = h("div", { class: "cal-grades" });

  // Em um intervalo vale qualquer dia da coleta; no dia e na semana, só onde há notícia.
  const pode = (dia) => {
    if (modo === "livre") return dia >= coleta.de && dia <= coleta.ate;
    const { de, ate } = intervalo({ modo, em: dia });
    for (let d = de; d <= ate; d = maisDias(d, 1)) if (marcas.has(d)) return true;
    return false;
  };
  const estado = (dia) => {
    if (modo !== "livre") return dia >= agora.de && dia <= agora.ate && atual.modo === modo ? "escolhido" : "";
    const fim = b || (sobre && a ? sobre : a), [x, y] = a && fim < a ? [fim, a] : [a, fim];
    if (!a || dia < x || dia > y) return "";
    return "meio" + (dia === x ? " inicio" : "") + (dia === y ? " fim" : "") + (!b && dia !== a ? " talvez" : "");
  };
  function clicar(dia) {
    if (modo !== "livre") { escolher({ modo, em: dia }); return; }
    if (!a || b) [a, b] = [dia, null]; else [a, b] = dia < a ? [dia, a] : [a, dia];
    sobre = null;
    desenhar();
  }
  function desenhar() {
    const ultimo = dois ? maisMeses(mes, 1) : mes;
    const umMes = (m, i) => h("div", {}, cabecaDoCalendario(mesEAno(m), i ? null : m > inicioDoMes(coleta.de), m !== ultimo ? null : m < inicioDoMes(coleta.ate), (n) => { mes = maisMeses(mes, n); desenhar(); }),
      gradeDoMes(m, { marcas, estado, pode, escolher: clicar, passar: (d) => { if (modo === "livre" && a && !b && sobre !== d) { sobre = d; pintar(); } } }));
    grades.replaceChildren(...(dois ? [mes, ultimo] : [mes]).map(umMes));
    guia.textContent = !a ? `${clique} no primeiro dia.` : !b ? `De ${diaEMes(a)} até… ${clique} no último dia.` : deAte(a, b);
    ver.disabled = !b;
  }
  // Enquanto o mouse passa, só troca as cores: refazer a grade perderia o clique.
  function pintar() {
    for (const bt of grades.querySelectorAll(".cal-dia")) bt.className = "cal-dia " + estado(bt.dataset.dia);
  }
  desenhar();

  if (modo !== "livre") { el.append(grades); return el; }
  const ultimos = (n) => ({ modo: "livre", nome: `Últimos ${n} dias`, de: maisDias(coleta.ate, 1 - n), ate: coleta.ate });
  const prontas = [ultimos(7), ultimos(30), ultimos(90), todoOPeriodo(coleta)];
  el.append(h("div", { class: "cal-prontas" }, prontas.map((p) => h("button", { type: "button", "aria-pressed": String(atual.nome === p.nome), onclick: () => escolher(p) }, p.nome))),
    h("div", { class: "cal-corpo" }, grades, h("div", { class: "cal-fim" }, guia, ver)));
  return el;
}
