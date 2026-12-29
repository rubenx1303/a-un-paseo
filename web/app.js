import * as C from "./calculo.js";
import { busca, centro, separa, sugiere } from "./direcciones.js";
import { pinta, encuadre } from "./mapa.js";

const $ = (s, d = document) => d.querySelector(s), $$ = (s, d = document) => [...d.querySelectorAll(s)];
const el = (t, p = {}, ...h) => { const e = Object.assign(document.createElement(t), p); e.append(...h.filter(x => x != null)); return e; };
const MAXIMO = 15;
const casas = { a: null, b: null };
let indice, trae, abierta = null, deEjemplo = false;

const kmh = () => +$("input[name=paso]:checked").value;
const minutos = m => m / (kmh() * 1000 / 60);
const dicho = m => `${enteros(m)} min`;

function avisa(t, mal = false) { const a = $("#aviso"); a.textContent = t; a.classList.toggle("mal", mal); }

async function pide(fichero, desde, hasta) {
  const r = await fetch(`datos/casillas/${fichero}.bin?v=${indice.fecha}`, { headers: { Range: `bytes=${desde}-${hasta - 1}` } });
  if (!r.ok) throw new Error(`respuesta ${r.status}`);
  const b = new Uint8Array(await r.arrayBuffer());
  // Si el servidor no sabe dar trozos manda el fichero entero.
  return r.status === 206 ? b : b.slice(desde, hasta);
}

/** Pone una casa en unas coordenadas y calcula todo lo que tiene a pie. */
async function situa(q, lat, lon, rotulo, mueve = false) {
  const x = Math.round(lon * 1e6), y = Math.round(lat * 1e6);
  document.body.classList.add("cargando");
  try {
    const tope = 5.6 * 1000 / 60 * MAXIMO;
    const cs = await trae(x, y, tope + 250);
    const r = C.red(cs, x, y), s = cs.length ? C.calle(r, 0, 0, 300) : null;
    if (!s) {
      avisa("Ahí no hay ninguna calle cerca. Prueba con otro punto.", true);
      return false;
    }
    const al = C.alcance(r, s, tope);
    // Han quitado la comparación mientras se buscaba.
    if ($(`.placa.${q}`).hidden) return false;
    // La primera búsqueda de verdad quita el ejemplo.
    if (deEjemplo && !mueve) casas.a = casas.b = null;
    deEjemplo = false;
    casas[q] = { q, lat, lon, provincia: cs.find(c => x >= c.x0 && x < c.x0 + C.LADO && y >= c.y0 && y < c.y0 + C.LADO)?.provincia || 0, rotulo: rotulo || C.rotulo(r, 0, 0) || "Punto del mapa", r, al, sitios: C.cerca(r, al, C.sitios(cs, r), tope) };
    if (mueve) $(`.placa.${q} input`).value = "";
    avisa("");
    dibuja();
    return true;
  } catch (e) {
    avisa("No se ha podido cargar esta zona del mapa. Comprueba la conexión y vuelve a probar.", true);
    console.error(e);
    return false;
  } finally { document.body.classList.remove("cargando"); }
}

const dentro = (c, t) => c.sitios.filter(s => s.tipo === t && minutos(s.metros) <= MAXIMO);
const nombre = s => s.nombre || s.calle || "Sin nombre en el mapa";

function dibuja() {
  const hay = Object.values(casas).filter(Boolean), t = $("#tabla");
  resumen(hay);
  t.className = hay.length > 1 ? "dos" : "una";
  t.replaceChildren(el("p", { className: "pista", textContent: hay.length > 1 ? "Este es el más cercano de cada cosa. Pincha en una línea para ver los demás y dónde están." : "Estos son los más cercanos de cada cosa. Pincha en una línea para verlos todos en el mapa." }));
  if (hay.length > 1) t.append(el("div", { className: "cabeza" }, ...hay.map(c => el("b", { className: c.q, textContent: c.rotulo }))));
  let grupo = "";
  indice.tipos.forEach(([clave, g, rotulo], i) => {
    if (g !== grupo) t.append(el("h3", { className: "grupo", textContent: grupo = g }));
    t.append(fila(clave, rotulo, i, hay));
  });
  t.append(...[...new Set(hay.map(c => c.provincia))].filter(Boolean).map(completo));
  mapas(hay);
}

const enteros = m => Math.max(1, Math.round(minutos(m)));
/** Los minutos al más cercano desde cada casa. Lo que no sale cuenta como lejísimos. */
const mejores = (hay, i) => hay.map(c => { const l = dentro(c, i); return l.length ? enteros(l[0].metros) : Infinity; });

function fila(clave, rotulo, i, hay) {
  const f = el("div", { className: "fila" }), b = el("button", { type: "button", ariaExpanded: String(abierta === clave) });
  const ms = mejores(hay, i), menos = Math.min(...ms), gana = hay.length > 1 && ms.filter(m => m === menos).length === 1;
  const n = hay.length < 2 ? dentro(hay[0], i).length : 0;
  b.append(el("span", { className: "que" }, rotulo, n > 1 ? el("small", { textContent: `${n} a mano` }) : null), ...hay.map((c, k) => dato(c, dentro(c, i), gana && ms[k] === menos, hay.length > 1)));
  b.onclick = () => { abierta = abierta === clave ? null : clave; dibuja(); $(`[data-tipo="${clave}"] > button`)?.focus({ preventScroll: true }); };
  f.dataset.tipo = clave;
  f.append(b);
  if (abierta === clave) f.append(detalle(hay, i));
  return f;
}

function dato(c, l, gana, dos) {
  if (!l.length) return el("span", { className: "dato nada", textContent: "No sale a 15 minutos" });
  const linea = s => [el("b", { textContent: dicho(s.metros) }), " ", el("small", { textContent: nombre(s) })];
  if (dos) return el("span", { className: `dato ${c.q}${gana ? " gana" : ""}` }, ...linea(l[0]), l.length > 1 ? el("small", { className: "otros", textContent: `y ${l.length - 1} más` }) : null);
  // Los tres más cercanos, para no tener que pinchar.
  const v = [];
  for (const s of l) if (v.length < 3 && !v.some(o => nombre(o) === nombre(s))) v.push(s);
  return el("span", { className: `dato tres ${c.q}` }, ...v.flatMap(linea));
}

function detalle(hay, i) {
  return el("div", { className: `detalle${hay.length < 2 ? " sola" : ""}` }, ...hay.map(c => {
    const l = dentro(c, i), o = el("ol");
    for (const s of l.slice(0, 12)) o.append(el("li", {}, el("span", { textContent: nombre(s), className: s.nombre || s.calle ? "" : "sin" }), el("span", { textContent: `${dicho(s.metros)}, ${Math.round(s.metros / 10) * 10} m` })));
    return el("div", {}, el("h3", { textContent: c.rotulo }), l.length ? o : el("p", { className: "sin", textContent: "En el mapa no sale ninguno a menos de 15 minutos." }),
      l.length > 12 ? el("p", { className: "mas", textContent: `Y ${l.length - 12} más a menos de 15 minutos.` }) : null);
  }));
}

const enumera = l => l.length < 2 ? l.join("") : `${l.slice(0, -1).join(", ")} y ${l.at(-1)}`;
const cosas = n => n === 1 ? "una cosa" : `${n} cosas`;

/** En una frase: con una casa, lo que falta; con dos, cuál gana. */
function resumen(hay) {
  const z = $("#resumen"), T = indice.tipos;
  const como = c => el("b", { className: `v${c.q}`, textContent: c.rotulo });
  z.replaceChildren();
  if (hay.length > 1) {
    const g = [0, 0];
    let iguales = 0;
    T.forEach((_, i) => { const [a, b] = mejores(hay, i); if (a < b) g[0]++; else if (b < a) g[1]++; else iguales++; });
    const [x, y] = g[1] > g[0] ? [1, 0] : [0, 1];
    z.append(el("p", {}, como(hay[x]), ` queda más cerca de ${cosas(g[x])} y `, como(hay[y]), ` de ${g[y]}.${iguales ? ` En ${iguales} van igual.` : ""}`));
  } else for (const c of hay) {
    const f = T.filter((t, i) => !dentro(c, i).length).map(t => t[2].toLowerCase());
    z.append(el("p", {}, "Desde ", como(c), f.length ? ` tienes a pie ${T.length - f.length} de estas ${T.length} cosas.` : ` lo tienes todo a pie.`,
      f.length && f.length < 7 ? ` No salen en el mapa: ${enumera(f)}.` : ""));
  }
}

/** Lo completo que está el mapa en la provincia, medido con lo único que se puede contrastar en toda España. */
function completo(i) {
  const [n, hay, son] = indice.provincias[i - 1], k = hay / son;
  const v = k >= .9 ? "le falta poco" : k >= .75 ? "le faltan cosas" : "le faltan muchas cosas";
  const t = hay > son ? `Al mapa le puede sobrar algún sitio que ya cerró: en ${n} tiene ${hay} farmacias y hay ${son}.` : `Al mapa ${v}: en ${n} tiene ${hay} de las ${son} farmacias que hay.`;
  return el("p", { className: "completo", textContent: t });
}

function mapas(hay) {
  const m = $("#mapas");
  const i = abierta ? indice.tipos.findIndex(t => t[0] === abierta) : -1;
  m.replaceChildren(...hay.map(c => {
    const lienzo = el("canvas"), f = el("figure", { className: `mapa ${c.q}` }, lienzo, el("figcaption", { textContent: c.rotulo }));
    f.style.margin = 0;
    lienzo.setAttribute("role", "img");
    lienzo.setAttribute("aria-label", `Calles a las que se llega en quince minutos desde ${c.rotulo}`);
    lienzo.onclick = e => {
      const k = lienzo.getBoundingClientRect(), v = encuadre(k.width, k.height, kmh(), c);
      const X = (e.clientX - k.left - v.ox) / v.z, Y = -(e.clientY - k.top - v.oy) / v.z;
      situa(c.q, (Y / c.r.ky + c.r.y0) / 1e6, (X / c.r.kx + c.r.x0) / 1e6, "", true);
    };
    return f;
  }));
  if (hay.length) {
    m.append(el("div", { className: "pie" }, el("p", { textContent: `Cuanto más oscura la calle, antes se llega. ${i < 0 ? "Pincha en el mapa para mover la casa." : `Puntos amarillos: ${indice.tipos[i][2].toLowerCase()}.`}` })));
  }
  $$("canvas", m).forEach((l, k) => pinta(l, hay[k], kmh(), i < 0 ? [] : dentro(hay[k], i), hay.length));
}

// Direcciones

function listado(p, l, elige) {
  const u = $(".lista", p);
  u.replaceChildren(...l.map((r, k) => {
    const li = el("li", { role: "option", id: `op-${p.dataset.casa}-${k}` }, r.titulo, el("small", { textContent: r.lugar }));
    li.setAttribute("aria-selected", "false");
    li.onmousedown = e => { e.preventDefault(); elige(r); };
    return li;
  }));
  abre(p, l.length > 0);
}

/** Enseña o esconde la lista, y se lo dice al lector de pantalla. */
function abre(p, si) {
  $(".lista", p).hidden = !si;
  for (const i of $$("input", p)) { i.setAttribute("aria-expanded", String(si)); i.removeAttribute("aria-activedescendant"); }
}
const cierra = p => abre(p, false);

function placa(p) {
  const q = p.dataset.casa, caja = $("input", p);
  let turno = 0, espera, ultimas = [], elegido = -1;
  const ensena = l => { ultimas = l; elegido = -1; listado(p, l, elige); };
  const elige = async r => {
    cierra(p);
    if (r.escribe) { caja.value = r.escribe; return envia(); }
    caja.value = r.ine ? r.nombre : `${r.titulo}, ${r.municipio}`;
    avisa("Buscando…");
    try {
      const punto = r.lat ? r : await centro(r);
      if (!punto) return avisa("El buscador no sabe dónde está esa dirección. Prueba con otro número o pincha en el mapa.", true);
      const va = await situa(q, punto.lat, punto.lon, r.ine ? `Centro de ${r.nombre}` : `${r.titulo}, ${r.municipio}`);
      if (va && r.ine) avisa("Este es el centro del pueblo o la ciudad. Pon delante la calle y el número para afinar.");
    } catch { avisa(CAIDO, true); }
  };
  const completa = async (calle, empieza) => (await sugiere(empieza)).map(m => ({ titulo: calle ? `${calle}, ${m.nombre}` : m.nombre, lugar: m.provincia, ...calle ? { escribe: `${calle}, ${m.nombre}` } : m }));
  /** Lo que se ofrece mientras se escribe. Hasta que no hay municipio no se pregunta fuera. */
  const mira = async () => {
    const mio = ++turno, texto = caja.value;
    try {
      const { calle, municipio, empieza } = await separa(texto);
      const l = calle && municipio ? await busca(calle, municipio, true) : /\d/.test(texto) && !empieza ? [] : await completa(empieza ? calle : "", empieza || texto);
      if (mio === turno) ensena(l);
    } catch { if (mio === turno) cierra(p); }
  };
  const envia = async () => {
    clearTimeout(espera);
    if (elegido >= 0 && ultimas[elegido] && !$(".lista", p).hidden) return elige(ultimas[elegido]);
    const mio = ++turno;
    cierra(p);
    if (!caja.value.trim()) { caja.focus(); return avisa("Escribe la calle, el número y la ciudad. Por ejemplo: calle Fuencarral 45, Madrid.", true); }
    avisa("Buscando…");
    try {
      const { calle, municipio, empieza } = await separa(caja.value);
      if (!calle && municipio) return elige((await sugiere(municipio, 1))[0]);
      const l = await busca(calle, municipio);
      if (mio !== turno || p.hidden) return;
      if (empieza) { ensena(await completa(calle, empieza)); return avisa(ultimas.length ? "¿Cuál de estas ciudades es?" : `No conozco «${empieza}». Escribe el nombre completo del pueblo o la ciudad.`, true); }
      if (l[0]?.exacta) return elige(l[0]);
      ensena(l);
      if (!municipio) return avisa(l.length ? "Falta la ciudad. Añádela detrás de una coma, o elige aquí si está la tuya." : "Falta la ciudad. Escríbela detrás de una coma: calle Fuencarral 45, Madrid.", true);
      if (!l.length) return avisa(`No encuentro esa calle en ${municipio}. Revisa cómo está escrita.`, true);
      avisa(l[0].sobran >= 0 ? "Elige la tuya de la lista." : "Esa no aparece tal cual. Estas son las que más se parecen.");
    } catch { if (mio === turno) avisa(CAIDO, true); }
  };
  $(".lista", p).id = `lista-${q}`;
  for (const [k, v] of Object.entries({ role: "combobox", "aria-autocomplete": "list", "aria-controls": `lista-${q}`, "aria-expanded": "false" })) caja.setAttribute(k, v);
  caja.oninput = () => { clearTimeout(espera); turno++; if (caja.value.trim().length < 3) cierra(p); else espera = setTimeout(mira, 350); };
  caja.onblur = () => setTimeout(() => cierra(p), 150);
  caja.onkeydown = e => {
    const lis = $$(".lista li", p);
    if (e.key === "Escape") return cierra(p);
    if ((e.key === "ArrowDown" || e.key === "ArrowUp") && lis.length && !$(".lista", p).hidden) {
      e.preventDefault();
      elegido = e.key === "ArrowDown" ? (elegido + 1) % lis.length : (elegido <= 0 ? lis.length : elegido) - 1;
      lis.forEach((x, k) => x.setAttribute("aria-selected", String(k === elegido)));
      lis[elegido].scrollIntoView({ block: "nearest" });
      caja.setAttribute("aria-activedescendant", lis[elegido].id);
    }
  };
  p.onsubmit = e => { e.preventDefault(); envia(); };
}

const CAIDO = "El buscador de direcciones no responde ahora mismo. Puedes pinchar en el mapa.";

/** La segunda dirección solo aparece si se pide. */
function compara() {
  const b = $("#comparar"), p = $("#placa-b"), abre = p.hidden;
  p.hidden = !abre;
  b.setAttribute("aria-expanded", String(abre));
  b.textContent = abre ? "Quitar la comparación" : "Comparar con otra dirección";
  if (abre) return $("input", p).focus();
  $("input", p).value = "";
  cierra(p);
  avisa("");
  casas.b = null;
  dibuja();
}

async function empieza() {
  indice = await (await fetch("datos/indice.json")).json();
  trae = C.almacen(indice.ficheros, pide);
  $("#fecha").textContent = new Date(indice.fecha + "T12:00").toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric" });
  $$(".placa").forEach(placa);
  $("#comparar").onclick = compara;
  $$("input[name=paso]").forEach(i => i.onchange = dibuja);
  let ancho = innerWidth, t;
  addEventListener("resize", () => { if (innerWidth === ancho) return; ancho = innerWidth; clearTimeout(t); t = setTimeout(() => mapas(Object.values(casas).filter(Boolean)), 120); });
  await document.fonts.ready;
  await ejemplo();
}

async function ejemplo() {
  if (!indice.ejemplo || !await situa("a", ...indice.ejemplo)) return;
  deEjemplo = true;
  avisa(`Abajo tienes un ejemplo con ${indice.ejemplo[2]}. Escribe arriba tu dirección para ver la tuya.`);
}

empieza().catch(e => { console.error(e); avisa("No se han podido cargar los datos. Vuelve a probar en un momento.", true); });
