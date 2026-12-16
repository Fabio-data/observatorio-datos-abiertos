const $ = (s) => document.querySelector(s);
const fmt = new Intl.NumberFormat("es-CO");
const fmt1 = new Intl.NumberFormat("es-CO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const COLOR = ["#a3b0b9", "#536470", "#b0742c", "#f3a640"];
const VACIO = "#172027";
const NIVEL = ["Sin plazo en la ficha", "Al día", "Atrasado", "Más del triple de su plazo"];
const MARGEN = 6; // el mismo margen lateral que usa estilo.css para el eje de días
const quieto = matchMedia("(prefers-reduced-motion: reduce)");
const tt = $("#tt");

const dias = (d) => (d === 1 ? "1 día" : `${fmt.format(d)} días`);
const veces = (x) => `${x >= 10 ? fmt.format(Math.round(x)) : fmt1.format(x)} veces`;
const normal = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function ficha({ titulo, sub = "", filas = [], nivel = 0, estado = "", pista = "" }) {
  tt.querySelector(".tt-titulo").textContent = titulo;
  tt.querySelector(".tt-sub").textContent = sub;
  tt.querySelector("dl").replaceChildren(
    ...filas.flatMap(([k, v]) => {
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = k;
      dd.textContent = v;
      return [dt, dd];
    }),
  );
  const est = tt.querySelector(".tt-estado");
  est.replaceChildren();
  if (estado) {
    const m = document.createElement("i");
    m.className = `m n${nivel}`;
    est.append(m, estado);
  }
  tt.querySelector(".tt-pista").textContent = pista;
}

function mostrar(x, y) {
  tt.dataset.on = "";
  const { width, height } = tt.getBoundingClientRect();
  let l = x + 16;
  let t = y + 16;
  if (l + width > innerWidth - 8) l = x - 16 - width;
  if (t + height > innerHeight - 8) t = y - 16 - height;
  tt.style.translate = `${Math.max(8, l)}px ${Math.max(8, t)}px`;
}

const ocultar = () => delete tt.dataset.on;
addEventListener("scroll", ocultar, { passive: true });

function lienzo(canvas, w, h) {
  const dpr = Math.min(devicePixelRatio || 1, 2);
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

// Las barras por sector vienen del servidor; solo necesitan su ficha.
for (const li of document.querySelectorAll(".barras li")) {
  const llenar = () => {
    const [n, n3, n2, n1] = li.dataset.n.split(",").map(Number);
    const parte = (v) => `${fmt.format(v)} · ${fmt1.format((v / n) * 100)} %`;
    ficha({
      titulo: li.dataset.s,
      filas: [
        ["Conjuntos", fmt.format(n)],
        ["Más del triple", parte(n3)],
        ["Atrasados", parte(n2)],
        ["Al día", parte(n1)],
      ],
    });
  };
  li.addEventListener("pointermove", (e) => {
    llenar();
    mostrar(e.clientX, e.clientY);
  });
  li.addEventListener("pointerleave", ocultar);
  li.addEventListener("focus", () => {
    llenar();
    const r = li.getBoundingClientRect();
    mostrar(r.left + r.width / 2, r.bottom);
  });
  li.addEventListener("blur", ocultar);
}

async function iniciar() {
  const grid = $("#cuadricula");
  const fr = $("#franjas");
  const N = Number(grid.dataset.n);
  let conjuntos = [];
  let mascara = null;
  let encendidos = 0;
  let marcado = -1;
  let marcadoF = -1;

  // ---- El tanque: un cuadro por conjunto, los más atrasados abajo ----
  let G = { cols: 1, rows: 1, paso: 7 };
  let gctx;
  function medirGrid() {
    const w = grid.parentElement.clientWidth;
    const paso = w >= 560 ? 6 : 5;
    const cols = Math.max(1, Math.floor((w + 1) / paso));
    const rows = Math.ceil(N / cols);
    G = { cols, rows, paso };
    grid.style.width = `${cols * paso - 1}px`;
    grid.style.height = `${rows * paso - 1}px`;
    gctx = lienzo(grid, cols * paso - 1, rows * paso - 1);
  }
  const xy = (k) => [(k % G.cols) * G.paso, (G.rows - 1 - Math.floor(k / G.cols)) * G.paso];

  function pintarGrid() {
    const t = G.paso - 1;
    gctx.clearRect(0, 0, G.cols * G.paso, G.rows * G.paso);
    for (let k = 0; k < N; k++) {
      const [x, y] = xy(k);
      gctx.globalAlpha = mascara && !mascara[k] ? 0.12 : 1;
      gctx.fillStyle = k < encendidos ? COLOR[conjuntos[k][5]] : VACIO;
      gctx.fillRect(x, y, t, t);
    }
    gctx.globalAlpha = 1;
    if (marcado >= 0) {
      const [x, y] = xy(marcado);
      gctx.strokeStyle = "#eef1e8";
      gctx.lineWidth = 1.5;
      gctx.strokeRect(x - 1.5, y - 1.5, t + 3, t + 3);
    }
  }

  function marcar(k) {
    if (k === marcado) return;
    marcado = k;
    pintarGrid();
  }

  // El tanque vacío ocupa su sitio desde el principio, para que nada salte cuando llegan los datos.
  medirGrid();
  pintarGrid();
  let datos;
  try {
    const r = await fetch("datos.json");
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    datos = await r.json();
  } catch {
    $("#sin-datos").hidden = false;
    grid.closest(".lienzo").hidden = true;
    return;
  }
  grid.closest(".lienzo").removeAttribute("aria-busy");

  const { entidades, frecuencias, dmax } = datos;
  conjuntos = datos.conjuntos;
  const A = conjuntos.reduce((s, c) => s + (c[5] >= 2), 0);
  const L = Math.log1p(dmax);
  const entidad = (c) => entidades[c[2]] ?? "Entidad sin nombre en la ficha";
  const abrir = (k) => window.open(`https://www.datos.gov.co/d/${conjuntos[k][0]}`, "_blank", "noopener");

  function fichaConjunto(k, toque) {
    const c = conjuntos[k];
    const f = frecuencias[c[3]];
    const filas = [
      ["Sin cambios", dias(c[4])],
      ["Promete", f ? `${f[0]} · plazo de ${dias(f[1])}` : "No declara frecuencia"],
    ];
    if (c[5] >= 2) filas.push(["Lleva", `${veces(c[4] / f[1])} su plazo`]);
    filas.push(["Vistas", fmt.format(c[6])]);
    ficha({
      titulo: c[1],
      sub: entidad(c),
      filas,
      nivel: c[5],
      estado: NIVEL[c[5]],
      pista: toque ? "Toca otra vez para abrirlo" : "Clic para abrirlo en datos.gov.co",
    });
  }

  function celdaEn(e) {
    const r = grid.getBoundingClientRect();
    const col = Math.floor((e.clientX - r.left) / G.paso);
    const fila = G.rows - 1 - Math.floor((e.clientY - r.top) / G.paso);
    const k = fila * G.cols + col;
    const dentro = col >= 0 && col < G.cols && fila >= 0 && k < N;
    return dentro && k < encendidos && (!mascara || mascara[k]) ? k : -1;
  }

  // ---- Los puntos: días sin cambios contra el plazo de cada frecuencia ----
  const FILAS = frecuencias.length;
  const porFila = Array.from({ length: FILAS }, () => []);
  conjuntos.forEach((c, k) => c[3] >= 0 && porFila[c[3]].push(k));
  for (const a of porFila) a.sort((i, j) => conjuntos[i][4] - conjuntos[j][4]);
  const salto = conjuntos.map((_, k) => {
    let h = Math.imul(k + 1, 0x9e3779b1);
    h ^= h >>> 15;
    h = Math.imul(h, 0x85ebca77);
    h ^= h >>> 13;
    return ((h >>> 0) / 4294967295) * 2 - 1;
  });
  const fx = (k) => Math.log1p(conjuntos[k][4]) / L;
  let F = { w: 1, h: 1, fila: 1 };
  let fctx;
  const px = (k) => MARGEN + fx(k) * (F.w - 2 * MARGEN);
  const py = (k) => (conjuntos[k][3] + 0.5) * F.fila + salto[k] * (F.fila / 2 - 7);

  function medirFranjas() {
    F = { w: fr.clientWidth, h: fr.clientHeight, fila: fr.clientHeight / FILAS };
    fctx = lienzo(fr, F.w, F.h);
  }

  function pintarFranjas() {
    fctx.clearRect(0, 0, F.w, F.h);
    for (const nivel of [1, 2, 3]) {
      fctx.fillStyle = COLOR[nivel];
      for (const a of porFila) {
        for (const k of a) {
          if (conjuntos[k][5] !== nivel) continue;
          const dentro = !mascara || mascara[k];
          fctx.globalAlpha = dentro ? (mascara ? 0.95 : 0.6) : 0.05;
          fctx.beginPath();
          fctx.arc(px(k), py(k), mascara && dentro ? 2.4 : 1.6, 0, 2 * Math.PI);
          fctx.fill();
        }
      }
    }
    fctx.globalAlpha = 1;
    if (marcadoF >= 0) {
      fctx.strokeStyle = "#eef1e8";
      fctx.lineWidth = 1.5;
      fctx.beginPath();
      fctx.arc(px(marcadoF), py(marcadoF), 5, 0, 2 * Math.PI);
      fctx.stroke();
    }
  }

  function puntoEn(e) {
    const r = fr.getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    const f = Math.floor(y / F.fila);
    if (f < 0 || f >= FILAS) return -1;
    const a = porFila[f];
    const objetivo = (x - MARGEN) / (F.w - 2 * MARGEN);
    let lo = 0;
    let hi = a.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (fx(a[mid]) < objetivo) lo = mid + 1;
      else hi = mid;
    }
    let mejor = -1;
    let d2 = 144;
    for (const paso of [-1, 1]) {
      for (let i = paso < 0 ? lo - 1 : lo; i >= 0 && i < a.length; i += paso) {
        const k = a[i];
        const dx = px(k) - x;
        if (Math.abs(dx) > 12) break;
        if (mascara && !mascara[k]) continue;
        const dy = py(k) - y;
        if (dx * dx + dy * dy < d2) {
          d2 = dx * dx + dy * dy;
          mejor = k;
        }
      }
    }
    return mejor;
  }

  function marcarF(k) {
    if (k === marcadoF) return;
    marcadoF = k;
    pintarFranjas();
  }

  // Ratón: pasar muestra, clic abre. Toque: el primero muestra, el segundo abre.
  function interactuar(canvas, buscarEn, alMarcar) {
    let tocado = -1;
    canvas.addEventListener("pointermove", (e) => {
      if (e.pointerType === "touch") return;
      const k = buscarEn(e);
      alMarcar(k);
      if (k < 0) return ocultar();
      fichaConjunto(k, false);
      mostrar(e.clientX, e.clientY);
    });
    canvas.addEventListener("pointerleave", (e) => {
      if (e.pointerType === "touch") return;
      alMarcar(-1);
      ocultar();
    });
    canvas.addEventListener("pointerup", (e) => {
      if (e.button !== 0) return;
      const k = buscarEn(e);
      if (k < 0) return;
      if (e.pointerType !== "touch" || k === tocado) {
        tocado = -1;
        return abrir(k);
      }
      tocado = k;
      alMarcar(k);
      fichaConjunto(k, true);
      mostrar(e.clientX, e.clientY);
    });
  }
  interactuar(grid, celdaEn, marcar);
  interactuar(fr, puntoEn, marcarF);

  // ---- Buscador: resalta en el tanque y en los puntos a la vez ----
  const q = $("#q");
  const resumen = $("#resumen");
  const lista = $("#lista");
  const mas = $("#mas");
  const textos = conjuntos.map((c) => normal(`${c[1]} ${entidad(c)}`));
  let aciertos = [];
  let mostrados = 0;

  function elemento(tag, clase, texto) {
    const el = document.createElement(tag);
    el.className = clase;
    el.textContent = texto;
    return el;
  }

  function fila(k) {
    const c = conjuntos[k];
    const a = document.createElement("a");
    a.href = `https://www.datos.gov.co/d/${c[0]}`;
    a.target = "_blank";
    a.rel = "noopener";
    a.append(
      elemento("i", `m n${c[5]}`, ""),
      elemento("span", "nom", c[1]),
      elemento("span", "dias", dias(c[4])),
      elemento("span", "ent", entidad(c)),
      elemento("span", "sr-only", ` · ${NIVEL[c[5]]}, ${dias(c[4])} sin cambios`),
    );
    a.querySelector(".dias").setAttribute("aria-hidden", "true");
    for (const [ev, v] of [["pointerenter", k], ["focus", k], ["pointerleave", -1], ["blur", -1]]) {
      a.addEventListener(ev, () => marcar(v));
    }
    const li = document.createElement("li");
    li.append(a);
    return li;
  }

  function masResultados() {
    const hasta = Math.min(aciertos.length, mostrados + (mostrados ? 40 : 8));
    for (; mostrados < hasta; mostrados++) lista.append(fila(aciertos[mostrados]));
    const quedan = aciertos.length - mostrados;
    mas.hidden = quedan <= 0;
    mas.textContent = `Ver ${fmt.format(Math.min(40, quedan))} más`;
  }
  mas.addEventListener("click", masResultados);

  function buscar(texto) {
    const limpio = texto.trim();
    const terminos = normal(limpio).split(/\s+/).filter(Boolean);
    for (const b of document.querySelectorAll(".atajos button")) {
      b.setAttribute("aria-pressed", String(normal(b.dataset.q) === normal(limpio)));
    }
    lista.replaceChildren();
    mostrados = 0;
    aciertos = [];
    if (!terminos.length) {
      mascara = null;
      resumen.textContent = "";
      mas.hidden = true;
    } else {
      mascara = new Uint8Array(N);
      let atr = 0;
      for (let k = 0; k < N; k++) {
        if (terminos.every((t) => textos[k].includes(t))) {
          mascara[k] = 1;
          aciertos.push(k);
          atr += conjuntos[k][5] >= 2;
        }
      }
      aciertos.sort((i, j) => conjuntos[j][6] - conjuntos[i][6]);
      const n = aciertos.length;
      resumen.textContent = n
        ? `${n === 1 ? "1 conjunto coincide" : `${fmt.format(n)} conjuntos coinciden`} con «${limpio}»: ` +
          `${fmt.format(atr)} ${atr === 1 ? "está atrasado" : "están atrasados"} (${fmt1.format((atr / n) * 100)} %).`
        : `Nada coincide con «${limpio}». Prueba con el nombre de una entidad o de un tema.`;
      masResultados();
    }
    pintarGrid();
    pintarFranjas();
    const u = new URL(location.href);
    if (limpio) u.searchParams.set("q", limpio);
    else u.searchParams.delete("q");
    history.replaceState(null, "", u);
  }

  let espera;
  q.addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(() => buscar(q.value), 120);
  });
  q.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && q.value) {
      q.value = "";
      buscar("");
    }
  });
  for (const b of document.querySelectorAll(".atajos button")) {
    b.addEventListener("click", () => {
      q.value = b.getAttribute("aria-pressed") === "true" ? "" : b.dataset.q;
      buscar(q.value);
    });
  }

  // ---- Arranque ----
  medirFranjas();
  const inicial = new URL(location.href).searchParams.get("q");
  if (inicial) {
    q.value = inicial;
    buscar(inicial);
  } else {
    pintarGrid();
    pintarFranjas();
  }

  let ancho = grid.parentElement.clientWidth;
  new ResizeObserver(() => {
    const w = grid.parentElement.clientWidth;
    if (w === ancho) return;
    ancho = w;
    medirGrid();
    pintarGrid();
  }).observe(grid.parentElement);
  new ResizeObserver(() => {
    medirFranjas();
    pintarFranjas();
  }).observe(fr);

  // El único movimiento con autor: el tanque se llena de abajo hacia arriba y la cifra lo acompaña.
  function llenar() {
    const cifra = $("#cifra");
    const final = cifra.textContent;
    if (quieto.matches) {
      encendidos = N;
      return pintarGrid();
    }
    const r = cifra.getBoundingClientRect();
    const contar = r.bottom > 0 && r.top < innerHeight;
    if (contar) cifra.classList.add("contando");
    const duracion = 2200;
    let t0;
    const cuadro = (ahora) => {
      t0 ??= ahora;
      const p = Math.min(1, (ahora - t0) / duracion);
      encendidos = Math.round((1 - (1 - p) ** 4) * N);
      if (contar) cifra.textContent = `${fmt1.format((Math.min(encendidos, A) / N) * 100)} %`;
      pintarGrid();
      if (p < 1) return requestAnimationFrame(cuadro);
      cifra.textContent = final;
      cifra.classList.remove("contando");
    };
    requestAnimationFrame(cuadro);
  }

  const vigia = new IntersectionObserver(
    (entradas) => {
      if (!entradas.some((e) => e.isIntersecting)) return;
      vigia.disconnect();
      llenar();
    },
    { threshold: 0.2 },
  );
  vigia.observe(grid);
}

iniciar();
