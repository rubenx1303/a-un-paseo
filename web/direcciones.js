// Encuentra dónde está una dirección. Los municipios salen de una lista propia; las calles se
// preguntan a CartoCiudad, el buscador del Instituto Geográfico Nacional.

const BASE = "https://www.cartociudad.es/geocoder/api/geocoder/";
const MENORES = new Set(["de", "del", "la", "las", "los", "el", "y", "i", "les", "els", "en", "da", "do", "das", "dos", "a", "o", "e", "d", "l"]);
const VIAS = new Set(("c calle cl av avd avda avenida avinguda plaza placa pl pza praza paseo passeig ps pso camino cami carretera ctra ronda rua "
  + "carrer cr travesia travessera glorieta gta via kalea urbanizacion urb cuesta costa pasaje passatge rambla callejon").split(" "));

// La misma calle, en otra lengua.
const IGUALES = { major: "mayor", nou: "nuevo", nova: "nueva", sant: "san", ajuntament: "ayuntamiento", concello: "ayuntamiento", esglesia: "iglesia", igrexa: "iglesia" };

const llano = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9/]+/g, " ").trim();
// «Calle Rúa Mayor» no es la calle Mayor.
const palabras = s => llano(s).replace(/^calle rua /, "calle rua_ ").replace(/\//g, " ").split(" ").filter(p => p && !MENORES.has(p) && !VIAS.has(p) && !/^\d+$/.test(p)).map(p => IGUALES[p] || p);

// Municipios

let lista;
/** Carga la lista una sola vez. `datos` solo lo usan las pruebas. */
export function municipios(datos) {
  lista ??= (datos ? Promise.resolve(datos) : fetch("municipios.json").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }))
    .then(d => d.municipios.map(([ine, nombre, p, lat, lon, ...alias]) => {
      const formas = [nombre, ...nombre.split("/"), ...alias].map(llano);
      return { ine, nombre, provincia: d.provincias[p], lat, lon, alias, formas: [...new Set([...formas, ...formas.map(f => f.replace(/^(la|las|el|los|l|a|o|as|os|les|els|es|sa) /, ""))])] };
    }));
  lista.catch(() => { lista = undefined; });
  return lista;
}

const CLASES = Object.entries({
  calle: "c calle cl carrer cr rua kalea", plaza: "plaza placa pl pza praza enparantza", avenida: "av avd avda avenida avinguda hiribide hiribidea",
  paseo: "paseo passeig ps pso pasealekua", camino: "camino cami camiño bidea", carretera: "carretera ctra estrada errepidea",
  travesia: "travesia travessera", ronda: "ronda", glorieta: "glorieta", cuesta: "cuesta costa", pasaje: "pasaje passatge", rambla: "rambla",
}).flatMap(([k, v]) => v.split(" ").map(p => [llano(p), k]));
const CLASE = new Map(CLASES);
const clase = s => CLASE.get(llano(s).split(" ")[0]);

/** Los que encajan con lo escrito. Vienen ya ordenados por habitantes. */
export async function sugiere(texto, cuantos = 6) {
  const t = llano(texto.replace(/\s*\(.*$/, "")), l = await municipios();
  if (t.length < 2) return [];
  const nota = m => m.formas.includes(t) ? 0 : m.formas.some(f => f.startsWith(t)) ? 1 : m.formas.some(f => ` ${f}`.includes(` ${t}`)) ? 2 : 3;
  return l.map(m => [nota(m), m]).filter(([n]) => n < 3).sort((a, b) => a[0] - b[0]).slice(0, cuantos).map(([n, m]) => ({ ...m, clavado: n === 0 }));
}

// Calles

async function pide(metodo, datos, quedan = 2) {
  const r = await fetch(BASE + metodo + "?" + new URLSearchParams(datos), { signal: AbortSignal.timeout(12000) });
  if (!r.ok) {
    // De vez en cuando contesta con un error suelto y al repetir va bien.
    if (!quedan || r.status < 500) throw new Error(r.status);
    await new Promise(ok => setTimeout(ok, 500));
    return pide(metodo, datos, quedan - 1);
  }
  const t = await r.text();
  return t ? JSON.parse(t) : null;
}

/** «CALLE GRAN VIA 25, Madrid» pasa a «Calle Gran Via 25», y «PASEO CANALEJAS, DE 100» a «Paseo de Canalejas 100». */
function titulo(r) {
  let t = r.address || "";
  if (r.muni) t = t.replace(/,[^,]*$/, "").replace(/\s*\([^)]*\)\s*$/, "");
  t = t.replace(/^(\S+) (.+?), ((?:de|del|do|da|dos|das|a|o|as|os|el|la|los|las|els|les|en|na|sa|es)(?: (?:el|la|los|las|els|les))?|(?:d'|l'|de l'))(?= \d| s\/n|$)/i,
    (_, via, nombre, de) => `${via} ${de}${de.endsWith("'") ? "" : " "}${nombre}`);
  if (/\p{Ll}/u.test(t.split(" ")[0])) return t;
  return t.toLowerCase().split(" ").map((p, i) => i && MENORES.has(p) ? p : i && /^[dl]['’]\p{L}/u.test(p) ? p.slice(0, 2) + p[2].toUpperCase() + p.slice(3) : p.replace(/(^|[-'’(/])(\p{L})/gu, (_, a, b) => a + b.toUpperCase())).join(" ")
    .replace(/\b(i{1,3}|iv|vi{0,3}|ix|xi{0,3})\b/gi, (m, _, i) => i && !(m.toLowerCase() === "i" && / i [a-z]/.test(t.toLowerCase().slice(i - 1, i + 3))) ? m.toUpperCase() : m);
}

/** De «calle Mayor 5, Alcalá de Henares» saca la calle y el municipio. También sin coma, o al revés. */
export async function separa(texto) {
  const partes = texto.split(",").map(p => p.trim()).filter(Boolean);
  const es = async t => /\d/.test(t) ? null : (await sugiere(t, 1)).find(m => m.clavado) || null;
  const todo = partes.join(" ");
  if (await es(todo)) return { calle: "", municipio: todo };
  if (partes.length > 1) {
    if (await es(partes.at(-1))) return { calle: partes.slice(0, -1).join(", "), municipio: partes.at(-1) };
    // «Móstoles, Madrid»: detrás del municipio va la provincia.
    if (await es(partes[0])) return { calle: partes.slice(1).join(", "), municipio: partes[0] };
  }
  // Sin coma: el municipio son las últimas palabras, cuantas más mejor.
  const ps = todo.split(" ");
  for (let i = Math.max(1, ps.length - 8); i < ps.length; i++) {
    const calle = ps.slice(0, i).join(" "), municipio = ps.slice(i).join(" ");
    // En «calle Madrid» no hay municipio que valga: es el nombre de la calle.
    if (palabras(calle).length && await es(municipio)) return { calle: calle.replace(/\s+(en|de)$/i, ""), municipio };
  }
  // A medio escribir.
  if (partes.length > 1 && !/\d/.test(partes.at(-1))) return { calle: partes.slice(0, -1).join(", "), municipio: "", empieza: partes.at(-1) };
  return { calle: todo, municipio: "" };
}

/** Quita el piso y la puerta, que el buscador confunde con el número. */
export function limpia(calle) {
  return calle.trim().replace(/\s+/g, " ").replace(/^c\/\s*/i, "calle ").replace(/[,\s]+s\/n\b.*$/i, "").replace(/(\s\d+)\s*-\s*\d+/, "$1").replace(/\b(n\.?\s?[º°o]|n[uú]m\.?|n[uú]mero)\s*(?=\d)/i, "")
    .replace(/(\s\d+(?:\s?[a-z])?)[,\s]+(\d+\s*[ºª°a-z]|bajo|[aá]tico|piso|planta|esc\b|escalera|puerta|pta\b|portal|izq|dcha|derecha).*$/i, "$1")
    .replace(/(\s\d+),.*$/, "$1").trim();
}

/** Cuántas palabras le sobran a la calle encontrada para ser la escrita, o -1 si es otra. */
function sobran(escrita, hallada) {
  const a = palabras(escrita);
  if (!a.length) return -1;
  // «Kalea San Prudentzio/San Prudencio» es una calle con dos nombres.
  const s = [hallada, ...hallada.split("/")].map(palabras).filter(b => a.every(p => b.includes(p))).map(b => b.length - a.length);
  return s.length ? Math.min(...s) : -1;
}

/** De una calle con dos nombres deja el que se ha escrito. */
function corto(escrita, t, numero) {
  const a = palabras(escrita), l = t.split("/").map(p => p.trim());
  const i = l.length > 1 ? l.findIndex(p => { const b = palabras(p); return a.length && a.every(x => b.includes(x)); }) : -1;
  if (i < 0 || !palabras(l[0]).length) return t;
  return i === l.length - 1 || !numero ? l[i] : `${l[i]} ${numero}`;
}

/** Busca una calle. Con `deprisa`, mientras se escribe, hace una sola consulta. */
export async function busca(calle, municipio, deprisa = false) {
  calle = limpia(calle);
  if (!municipio.trim()) return ordena(calle, await pide("candidates", { q: calle, limit: 10 }) || [], false);
  const posibles = await sugiere(municipio, 3);
  // «Pozuelo» puede ser más de uno: si en el primero no está la calle se mira en los siguientes.
  let mejor = [];
  for (const m of posibles.filter(m => m.clavado === posibles[0].clavado).slice(0, deprisa ? 1 : 3)) {
    const l = ordena(calle, await enMunicipio(calle, m, deprisa), true);
    if (l.some(r => r.sobran >= 0)) return l;
    if (!mejor.length) mejor = l;
  }
  return mejor;
}

async function enMunicipio(calle, m, deprisa) {
  const nombres = [...new Set([m.nombre, ...m.nombre.split("/")])];
  const pelada = calle.split(" ").filter((p, i, l) => !VIAS.has(llano(p)) && !(MENORES.has(llano(p)) && l.slice(0, i).every(q => VIAS.has(llano(q)) || MENORES.has(llano(q))))).join(" ");
  // El buscador entiende unas formas y otras no, según el municipio: se prueba de más a menos precisa.
  const formas = [calle, pelada, `calle ${pelada}`, pelada.replace(/\bmayor\b/i, "major")];
  const consultas = nombres.flatMap(municipio_filter => formas.map(q => ({ q, municipio_filter })));
  consultas.push({ q: `${calle}, ${nombres.at(-1)}` }, ...m.alias.map(municipio_filter => ({ q: calle, municipio_filter })));
  const hechas = new Set();
  let l = [], fallo;
  for (const c of consultas) {
    const clave = JSON.stringify(c);
    if (hechas.has(clave)) continue;
    hechas.add(clave);
    try {
      l = l.concat((await pide("candidates", { ...c, limit: 10 }) || []).filter(r => deCalle(r) && r.muniCode === m.ine));
    } catch (e) { fallo = e; }
    if (deprisa || l.some(r => sobran(calle, titulo(r)) >= 0 && !distinta(calle, titulo(r)))) break;
  }
  if (!deprisa && !l.some(r => sobran(calle, titulo(r)) === 0 && !distinta(calle, titulo(r)))) {
    // La plaza Mayor de Madrid no tiene el 5 apuntado, pero la plaza sí está.
    const q = calle.replace(/\s\d+\s*[a-z]?$/i, "");
    l = l.concat((await pide("candidates", { q, limit: 10, municipio_filter: nombres[0] }).catch(() => null) || [])
      .filter(r => r.type === "callejero" && r.muniCode === m.ine && sobran(calle, titulo(r)) === 0));
  }
  if (!l.length && fallo) throw fallo;
  return l;
}

const deCalle = r => r.type === "portal" || r.type === "callejero";

/** El pueblo o el barrio, si la calle no está en el casco del municipio: hay muchos con dos calles Mayor. */
function nucleo(r) {
  const n = ((r.address || "").match(/,\s*([^,]*?)\s*\([^)]*\)\s*$/) || [])[1];
  return n && !(r.muni || "").split("/").some(m => llano(m) === llano(n)) ? n : "";
}

const distinta = (a, b) => Boolean(clase(a) && clase(b) && clase(a) !== clase(b));
const separados = (a, b) => Math.hypot((a.lat - b.lat) * 111000, (a.lng - b.lng) * 85000) > 150;

function ordena(calle, l, conMunicipio) {
  const numero = +(calle.match(/\s(\d{1,4})\s*[a-z]?$/i) || [])[1] || 0, vistos = new Set();
  l = l.filter(r => deCalle(r) && !vistos.has(r.id) && vistos.add(r.id)).map(r => {
    const t = titulo(r), muni = (r.muni || "").replace(/"/g, "'");
    return { ...r, titulo: corto(calle, t, r.type === "portal" ? r.portalNumber : 0), municipio: muni, lon: r.lng, lugar: [nucleo(r), muni, r.province].filter((v, i, a) => v && a.indexOf(v) === i).join(", "),
      sobran: sobran(calle, t), otra: distinta(calle, t), lejos: r.type === "portal" && numero ? Math.abs(r.portalNumber - numero) : 500 };
  });
  l.sort((a, b) => (a.sobran < 0) - (b.sobran < 0) || a.otra - b.otra || (a.sobran > 0) - (b.sobran > 0) || a.lejos - b.lejos || a.sobran - b.sobran);
  // Se da por buena sin preguntar solo si coinciden la calle entera y el número, y no hay otra igual en otra parte.
  const clavadas = l.filter(r => r.sobran === 0 && r.lejos === 0 && !r.otra);
  if (l.length) l[0].exacta = Boolean(conMunicipio && numero && clavadas[0] === l[0] && !clavadas.some(r => separados(r, l[0])));
  return l.slice(0, 7);
}

/** Las calles sin número vienen sin coordenadas: hay que pedirlas aparte. */
export async function centro(r) {
  const p = await pide("find", { id: r.id, type: r.type });
  return p && p.lat ? { lat: p.lat, lon: p.lng } : null;
}
