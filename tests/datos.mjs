// node tests/datos.mjs carpeta [indice-publicado.json]
// Comprueba los datos de toda España antes de publicarlos. Si algo no cuadra termina con error.
import { readFileSync, statSync } from "node:fs";
import { inflateRawSync } from "node:zlib";
import * as C from "../web/calculo.js";

const [, , carpeta, publicado] = process.argv;
const ind = JSON.parse(readFileSync(`${carpeta}/indice.json`, "utf8"));
const antes = publicado ? JSON.parse(readFileSync(publicado, "utf8")) : null;
const males = [];
const exige = (bien, que) => { if (!bien) males.push(que); };

// Tamaño: GitHub Pages admite un giga.
const total = ind.ficheros.reduce((n, f) => n + statSync(`${carpeta}/casillas/${f}.bin`).size, 0);
exige(total < 900e6, `ocupa ${(total / 1e6).toFixed(0)} MB`);

// Provincias: que estén todas y que las farmacias no se pasen de las que hay.
exige(ind.provincias.length === 52, `${ind.provincias.length} provincias`);
for (const [n, hay, son] of ind.provincias) exige(hay > son * 0.2 && hay < son * 1.25, `${n}: ${hay} farmacias en el mapa y ${son} de verdad`);

// Que no se haya perdido nada gordo desde la última vez.
exige(Date.now() - new Date(ind.fecha) < 45 * 864e5, `el mapa es del ${ind.fecha}`);
if (antes) {
  exige(ind.fecha >= antes.fecha, `el mapa es del ${ind.fecha} y el publicado del ${antes.fecha}`);
  exige(ind.casillas > antes.casillas * 0.97, `${ind.casillas} casillas y antes ${antes.casillas}`);
  for (const [t, n] of Object.entries(antes.sitios)) exige(ind.sitios[t] > n * 0.9, `${t}: ${ind.sitios[t]} y antes ${n}`);
}

// Todas las casillas se abren.
let abiertas = 0;
for (const f of ind.ficheros) {
  const b = readFileSync(`${carpeta}/casillas/${f}.bin`), v = new DataView(b.buffer, b.byteOffset, b.length);
  for (let i = 0; i < 400; i++) {
    const a = v.getUint32(i * 4, true), z = v.getUint32(i * 4 + 4, true);
    if (z > a) try { inflateRawSync(b.subarray(a, z)); abiertas++; } catch { males.push(`casilla rota en ${f}`); }
  }
}
exige(abiertas === ind.casillas, `${abiertas} casillas abiertas de ${ind.casillas}`);

// En el centro de una ciudad tiene que haber de todo a mano, y nunca más cerca que en línea recta.
const CENTROS = { Madrid: [40.4169, -3.7035], Barcelona: [41.3870, 2.1701], Sevilla: [37.3895, -5.9945], "A Coruña": [43.3698, -8.3997], Palma: [39.5711, 2.6502],
  "Santa Cruz de Tenerife": [28.4670, -16.2503], "Las Palmas": [28.1055, -15.4160], Ceuta: [35.8880, -5.3120], Melilla: [35.2929, -2.9388], Soria: [41.7640, -2.4688] };
const trae = C.almacen(ind.ficheros, async (f, a, b) => new Uint8Array(readFileSync(`${carpeta}/casillas/${f}.bin`).subarray(a, b)));
for (const [n, [lat, lon]] of Object.entries(CENTROS)) {
  const x = Math.round(lon * 1e6), y = Math.round(lat * 1e6), cs = await trae(x, y, 1450), r = C.red(cs, x, y), s = C.calle(r, 0, 0, 300);
  if (!s) { males.push(`${n}: no hay calles`); continue; }
  const l = C.cerca(r, C.alcance(r, s, 1200), C.sitios(cs, r), 1200), hay = new Set(l.map(p => ind.tipos[p.tipo][0]));
  // En Melilla nadie ha apuntado las paradas de autobús del centro.
  for (const t of ["super", "farmacia", "bar", "comer", "banco", "parque", ...n === "Melilla" ? [] : ["bus"]]) exige(hay.has(t), `${n}: no sale ${t}`);
  console.log(n.padEnd(24), l.length, "sitios a quince minutos");
}

console.log(`${ind.fecha}: ${abiertas} casillas, ${(total / 1e6).toFixed(0)} MB, ${Object.values(ind.sitios).reduce((a, b) => a + b)} sitios`);
if (males.length) { console.error(`No se publica:\n- ${males.join("\n- ")}`); process.exit(1); }
console.log("Todo en orden");
