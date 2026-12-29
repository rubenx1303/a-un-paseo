// Pruebas del buscador de direcciones con respuestas inventadas de CartoCiudad.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { busca, limpia, municipios, separa, sugiere } from "../web/direcciones.js";

await municipios(JSON.parse(readFileSync(new URL("../web/municipios.json", import.meta.url), "utf8")));

for (const [escrito, limpio] of [
  ["c/ Mayor nº 12", "calle Mayor 12"], ["calle Mayor, 12, 3º B", "calle Mayor 12"], ["calle mayor 13 2ºA", "calle mayor 13"],
  ["Gran Vía, 25", "Gran Vía 25"], ["avenida Europa 20 bajo", "avenida Europa 20"], ["calle Bajo la Muralla 4", "calle Bajo la Muralla 4"],
  ["plaza Número Uno 3", "plaza Número Uno 3"],
]) assert.equal(limpia(escrito).replace(",", ""), limpio, escrito);

for (const [escrito, ine] of [
  ["la coruña", "15030"], ["Coruña", "15030"], ["san sebastian", "20069"], ["donosti", "20069"], ["Palma de Mallorca", "07040"], ["las palmas", "35016"],
  ["castellon", "12040"], ["ibiza", "07026"], ["vitoria", "01059"], ["Iruña", "31201"], ["alcala de henares", "28005"], ["hospitalet", "08101"],
  ["pozuelo de alarcon", "28115"], ["elche", "03065"], ["Valencia (Valencia/València)", "46250"], ["gerona", "17079"], ["lérida", "25120"], ["orense", "32054"],
]) assert.equal((await sugiere(escrito, 1))[0]?.ine, ine, escrito);
assert.equal((await sugiere("municipio que no existe")).length, 0);

for (const [escrito, calle, municipio, empieza] of [
  ["calle Fuencarral 45, Madrid", "calle Fuencarral 45", "Madrid"], ["calle fuencarral 45 madrid", "calle fuencarral 45", "madrid"],
  ["Calle Mayor, 12, Alcalá de Henares", "Calle Mayor, 12", "Alcalá de Henares"], ["calle mayor 12 alcala de henares", "calle mayor 12", "alcala de henares"],
  ["Gran Vía 25, 3º B, Madrid", "Gran Vía 25, 3º B", "Madrid"], ["Madrid, calle Mayor 5", "calle Mayor 5", "Madrid"],
  ["calle 12 de octubre 24 madrid", "calle 12 de octubre 24", "madrid"], ["gran via 40 en bilbao", "gran via 40", "bilbao"], ["Haro", "", "Haro"],
  ["las palmas de gran canaria", "", "las palmas de gran canaria"], ["calle madrid 5", "calle madrid 5", ""], ["calle madrid", "calle madrid", ""],
  ["calle toledo 20 Madrid", "calle toledo 20", "Madrid"], ["avenida de la libertad 10, san sebastián", "avenida de la libertad 10", "san sebastián"],
  ["calle mayor 5, alcala de h", "calle mayor 5", "", "alcala de h"], ["plaza mayor salamanca", "plaza mayor", "salamanca"], ["gran via 25", "gran via 25", ""],
]) assert.deepEqual(await separa(escrito), empieza ? { calle, municipio, empieza } : { calle, municipio }, escrito);

let preguntas = [], responde;
globalThis.fetch = async u => {
  const q = Object.fromEntries(new URL(u).searchParams), r = responde(q);
  preguntas.push(q);
  return typeof r === "number" ? { ok: false, status: r } : { ok: true, text: async () => JSON.stringify(r) };
};
const portal = (address, n, mas = {}) => ({ id: address, type: "portal", address, portalNumber: n, muni: "Madrid", muniCode: "28079", province: "Madrid", lat: 40.4, lng: -3.7, ...mas });

// Calle y número iguales: se da por buena.
responde = () => [portal("CALLE MAYOR DE LA HUERTA 5, Madrid", 5), portal("CALLE MAYOR 5, Madrid", 5), portal("CALLE MAYOR 51, Madrid", 51)];
let l = await busca("c/ mayor 5", "madrid");
assert.equal(l[0].titulo, "Calle Mayor 5");
assert.ok(l[0].exacta);

// La plaza no es la calle, y el número de al lado no es el número: que elija la persona.
responde = () => [portal("PLAZA MAYOR 5, Madrid", 5)];
assert.ok(!(await busca("calle mayor 5", "madrid"))[0].exacta);
responde = () => [portal("CALLE MAYOR 7, Madrid", 7)];
assert.ok(!(await busca("calle mayor 5", "madrid"))[0].exacta);

// Dos calles iguales en dos barrios del mismo municipio: también pregunta, y dice cuál es cuál.
responde = () => [portal("CALLE REAL 3, Uno (Madrid)", 3), portal("CALLE REAL 3, Dos (Madrid)", 3, { lat: 40.5 })];
l = await busca("calle real 3", "madrid");
assert.ok(!l[0].exacta);
assert.deepEqual(l.map(r => r.lugar), ["Uno, Madrid", "Dos, Madrid"]);

// Lo que devuelve de otro municipio no vale.
responde = () => [portal("CALLE MAYOR 5, Mula", 5, { muni: "Mula", muniCode: "30029" })];
assert.equal((await busca("calle mayor 5", "madrid")).length, 0);

// Sin municipio nunca se da por buena.
responde = () => [portal("CALLE MAYOR 5, Madrid", 5)];
assert.ok(!(await busca("calle mayor 5", ""))[0].exacta);

// Dos nombres, dos lenguas.
responde = () => [portal("HIRIBIDE ASKATASUNA/LA LIBERTAD 10, Donostia/San Sebastián", 10, { muni: "Donostia/San Sebastián", muniCode: "20069", province: "Gipuzkoa" })];
l = await busca("avenida de la libertad 10", "san sebastian");
assert.ok(l[0].exacta);
assert.equal(l[0].titulo, "La Libertad 10");

// El artículo vuelve a su sitio.
for (const [viene, sale] of [["PASEO CANALEJAS, DE 100", "Paseo de Canalejas 100"], ["AVENIDA COMUNEROS, LOS 100", "Avenida los Comuneros 100"], ["CALLE PALMERA, DE LA 100", "Calle de la Palmera 100"], ["CARRER ESTACIO, DE L' 100", "Carrer de l'Estacio 100"], ["CALLE MAYOR 100", "Calle Mayor 100"]]) {
  responde = () => [portal(`${viene}, Madrid`, 100)];
  assert.equal((await busca("calle x 100", "madrid", true))[0].titulo, sale);
}

// Mientras se escribe, una sola consulta.
preguntas = [];
responde = () => [];
await busca("calle may", "madrid", true);
assert.equal(preguntas.length, 1);

// Un fallo suelto se reintenta; si no contesta nunca, avisa.
let veces = 0;
responde = () => veces++ ? [portal("CALLE MAYOR 5, Madrid", 5)] : 500;
assert.ok((await busca("calle mayor 5", "madrid"))[0].exacta);
responde = () => 400;
await assert.rejects(busca("calle mayor 5", "madrid"));
console.log("bien");
