// Dibuja las calles en un lienzo: cuanto antes se llega, más oscuras.

const ANCHO = { 1: 7, 2: 5.6, 3: 4.2, 4: 4.2, 5: 1.7, 6: 2, 7: 1.8 };
const TONOS = { a: ["#1d4f9c", "#5f86c4", "#aac0e2"], b: ["#9b2743", "#c4647c", "#e5b3bf"] };

/** Metros a píxeles: que quepa lo que se alcanza en quince minutos. */
export function encuadre(w, h, kmh) {
  const radio = kmh * 250 * 0.86;
  return { z: Math.min(w, h) / 2 / radio * (w > h ? 1.02 : 1), ox: w / 2, oy: h / 2 };
}

export function pinta(lienzo, casa, kmh, sitios, cuantas) {
  const w = lienzo.clientWidth, h = Math.round(cuantas > 1 ? Math.min(w * .72, Math.max(300, innerHeight * .44)) : Math.min(w * 1.05, Math.max(380, innerHeight * .8)));
  const pr = Math.min(devicePixelRatio || 1, 2);
  lienzo.width = w * pr; lienzo.height = h * pr; lienzo.style.height = h + "px";
  const g = lienzo.getContext("2d"), { r, al, q } = casa, v = encuadre(w, h, kmh);
  g.setTransform(pr * v.z, 0, 0, -pr * v.z, pr * v.ox, pr * v.oy);
  const mx = w / 2 / v.z + 30, my = h / 2 / v.z + 30, porMin = kmh * 1000 / 60;
  const capas = [[], [], [], []];
  for (let t = 0; t < r.de.length; t++) {
    const i = r.ini[t], X = r.px[i], Y = r.py[i];
    if (Math.abs(X) > mx + 400 || Math.abs(Y) > my + 400) continue;
    const d = Math.min(al.d[r.de[t]], al.d[r.a[t]]) / porMin;
    capas[t === al.s.t ? 0 : d <= 5 ? 0 : d <= 10 ? 1 : d <= 15 ? 2 : 3].push(t);
  }
  g.lineCap = g.lineJoin = "round";
  const linea = l => { for (const t of l) { g.moveTo(r.px[r.ini[t]], r.py[r.ini[t]]); for (let i = r.ini[t] + 1; i < r.ini[t + 1]; i++) g.lineTo(r.px[i], r.py[i]); } };
  const minimo = c => Math.max(ANCHO[c] * 1.55, (c > 4 ? .9 : 1.9) / v.z);
  for (const k of [3, 2, 1, 0]) for (const c of [7, 5, 6, 4, 3, 2, 1]) {
    const l = capas[k].filter(t => r.clase[t] === c);
    if (!l.length) continue;
    g.beginPath(); linea(l);
    g.strokeStyle = k === 3 ? "#fff" : TONOS[q][k];
    g.lineWidth = minimo(c);
    g.stroke();
  }
  g.setTransform(pr, 0, 0, pr, 0, 0);
  const pon = (X, Y) => [X * v.z + v.ox, -Y * v.z + v.oy];
  const ocupado = [[0, 0, w, 44], [w - 24 - 200 * v.z, h - 40, w, h]];
  for (const s of sitios) {
    const [x, y] = pon(s.x, s.y);
    g.beginPath(); g.arc(x, y, 6, 0, 7); g.fillStyle = "#ffcf3f"; g.fill(); g.lineWidth = 2; g.strokeStyle = "#1f2a36"; g.stroke();
    ocupado.push([x - 8, y - 8, x + 8, y + 8]);
  }
  const [cx, cy] = pon(0, 0);
  g.beginPath(); g.moveTo(cx - 11, cy + 10); g.lineTo(cx - 11, cy - 3); g.lineTo(cx, cy - 13); g.lineTo(cx + 11, cy - 3); g.lineTo(cx + 11, cy + 10); g.closePath();
  g.fillStyle = "#fff"; g.lineWidth = 3.5; g.strokeStyle = "#1f2a36"; g.stroke(); g.fill();
  ocupado.push([cx - 16, cy - 18, cx + 16, cy + 14]);
  rotulos(g, r, v, w, h, ocupado);
  barra(g, v, w, h);
}

/** Los nombres de las calles más largas, sin pisarse. */
function rotulos(g, r, v, w, h, ocupado) {
  const mejor = new Map();
  for (let t = 0; t < r.de.length; t++) {
    const n = r.nombre[t];
    if (!n || r.clase[t] > 5) continue;
    for (let i = r.ini[t] + 1; i < r.ini[t + 1]; i++) {
      const x = (r.px[i] + r.px[i - 1]) / 2 * v.z + v.ox, y = -(r.py[i] + r.py[i - 1]) / 2 * v.z + v.oy;
      if (x < 10 || y < 10 || x > w - 10 || y > h - 10) continue;
      const l = Math.hypot(r.px[i] - r.px[i - 1], r.py[i] - r.py[i - 1]) * v.z, m = mejor.get(n);
      const total = (m ? m.total : 0) + l;
      if (!m || l > m.l) mejor.set(n, { n, l, x, y, c: r.clase[t], total, giro: Math.atan2(-(r.py[i] - r.py[i - 1]), r.px[i] - r.px[i - 1]) });
      else m.total = total;
    }
  }
  g.font = "600 12.5px Overpass, sans-serif";
  g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round";
  let puestos = 0;
  for (const m of [...mejor.values()].sort((a, b) => b.total * (b.c < 3 ? 2 : 1) - a.total * (a.c < 3 ? 2 : 1))) {
    if (puestos >= w * h / 14000) break;
    const a = g.measureText(m.n).width;
    if (m.total < a * .9) continue;
    let q = m.giro; if (q > Math.PI / 2) q -= Math.PI; if (q < -Math.PI / 2) q += Math.PI;
    const ax = (Math.abs(Math.cos(q)) * a + 14) / 2, ay = (Math.abs(Math.sin(q)) * a + 14) / 2;
    const c = [m.x - ax, m.y - ay, m.x + ax, m.y + ay];
    if (c[0] < 2 || c[1] < 2 || c[2] > w - 2 || c[3] > h - 2 || ocupado.some(o => c[0] < o[2] && c[2] > o[0] && c[1] < o[3] && c[3] > o[1])) continue;
    ocupado.push(c); puestos++;
    g.save(); g.translate(m.x, m.y); g.rotate(q);
    g.lineWidth = 3.5; g.strokeStyle = "#ffffffe6"; g.strokeText(m.n, 0, 1); g.fillStyle = "#1f2a36"; g.fillText(m.n, 0, 1);
    g.restore();
  }
}

function barra(g, v, w, h) {
  const m = 200, l = m * v.z;
  g.strokeStyle = "#1f2a36"; g.lineWidth = 2; g.beginPath(); g.moveTo(w - 14 - l, h - 17); g.lineTo(w - 14 - l, h - 12); g.lineTo(w - 14, h - 12); g.lineTo(w - 14, h - 17); g.stroke();
  g.font = "600 12.5px Overpass, sans-serif"; g.textAlign = "right"; g.textBaseline = "alphabetic"; g.lineWidth = 3.5; g.strokeStyle = "#ffffffe6"; g.strokeText("200 m", w - 14, h - 20); g.fillStyle = "#1f2a36"; g.fillText("200 m", w - 14, h - 20);
}
