// Lee las casillas del mapa y calcula cuánto se tarda andando. No necesita la página:
// las pruebas usan este mismo fichero.

export const LADO = 25000, OESTE = -18500000, SUR = 27500000, COLUMNAS = 1000, BLOQUE = 20;
const HUECOS = BLOQUE * BLOQUE;
const RAD = Math.PI / 180e6, E2 = 0.0066943800229, A = 6378137;

/** Metros por millonésima de grado, a lo ancho y a lo alto, en una latitud. */
export function escala(y) {
  const s = Math.sin(y * RAD), w = 1 - E2 * s * s, r = Math.sqrt(w);
  return [RAD * A / r * Math.cos(y * RAD), RAD * A * (1 - E2) / (w * r)];
}

async function infla(b) {
  const s = new Blob([b]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(s).arrayBuffer());
}

/** Abre una casilla ya descomprimida. */
export function abre(b) {
  let p = 0;
  const letras = new TextDecoder();
  const uno = () => {
    let v = 0, m = 1, c;
    do { c = b[p++]; v += (c & 127) * m; m *= 128; } while (c > 127);
    return v;
  };
  const varios = n => { const a = new Int32Array(n); for (let i = 0; i < n; i++) a[i] = uno(); return a; };
  const saltos = (n, o) => {
    const a = new Int32Array(n);
    for (let i = 0; i < n; i++) { const z = uno(); o += z % 2 ? -(z + 1) / 2 : z / 2; a[i] = o; }
    return a;
  };
  const textos = () => { const n = uno(), t = letras.decode(b.subarray(p, p + n)); p += n; return t.split("\n"); };
  const suma = a => { let t = 0; for (const v of a) t += v; return t; };
  return (ox, oy) => {
    // Provincia en la que cae entera, o 0 si está en un límite.
    const provincia = uno(), nombres = textos(), nt = uno();
    const puntos = varios(nt), clase = varios(nt), nombre = varios(nt), np = suma(puntos);
    const x = saltos(np, ox), y = saltos(np, oy);
    const ns = uno(), id = varios(ns), tipo = varios(ns), cuantos = varios(ns), nq = suma(cuantos);
    const sx = saltos(nq, ox), sy = saltos(nq, oy), rotulo = textos();
    return { x0: ox, y0: oy, provincia, nombres, puntos, clase, nombre, x, y, id, tipo, cuantos, sx, sy, rotulo };
  };
}

/** Quien sabe bajar casillas. `pide(fichero, desde, hasta)` devuelve esos bytes. */
export function almacen(ficheros, pide) {
  const hay = new Set(ficheros), indices = new Map(), casillas = new Map();
  const indice = f => {
    if (!indices.has(f)) {
      const q = pide(f, 0, 4 * (HUECOS + 1)).then(b => new Uint32Array(b.slice().buffer));
      q.catch(() => indices.delete(f));
      indices.set(f, q);
    }
    return indices.get(f);
  };
  const casilla = (cx, cy) => {
    const c = cy * COLUMNAS + cx;
    if (!casillas.has(c)) {
      const q = (async () => {
        const f = `${Math.floor(cx / BLOQUE)}-${Math.floor(cy / BLOQUE)}`;
        if (!hay.has(f)) return null;
        const ini = await indice(f), k = (cy % BLOQUE) * BLOQUE + cx % BLOQUE;
        if (ini[k] === ini[k + 1]) return null;
        const b = await infla(await pide(f, ini[k], ini[k + 1]));
        return abre(b)(OESTE + cx * LADO, SUR + cy * LADO);
      })();
      q.catch(() => casillas.delete(c));
      casillas.set(c, q);
      if (casillas.size > 40) casillas.delete(casillas.keys().next().value);
    }
    return casillas.get(c);
  };
  /** Todas las casillas que tocan un cuadrado de `metros` alrededor del punto. */
  return (x, y, metros) => {
    const [kx, ky] = escala(y), dx = metros / kx, dy = metros / ky, q = [];
    const c = (v, o) => Math.floor((v - o) / LADO);
    for (let i = c(x - dx, OESTE); i <= c(x + dx, OESTE); i++)
      for (let j = c(y - dy, SUR); j <= c(y + dy, SUR); j++) q.push(casilla(i, j));
    return Promise.all(q).then(l => l.filter(Boolean));
  };
}

const PASO = 60; // metros de lado de la cuadrícula en la que se buscan calles cercanas

/** Une varias casillas en una red en metros alrededor de (x0, y0). */
export function red(casillas, x0, y0) {
  const [kx, ky] = escala(y0);
  const nodos = new Map(), nx = [], ny = [], px = [], py = [];
  const ini = [0], de = [], a = [], largo = [], clase = [], nombre = [];
  const nodo = (X, Y) => {
    const k = (X - x0) * 4194304 + (Y - y0);
    let n = nodos.get(k);
    if (n === undefined) { n = nx.length; nodos.set(k, n); nx.push((X - x0) * kx); ny.push((Y - y0) * ky); }
    return n;
  };
  for (const c of casillas) {
    let p = 0;
    for (let t = 0; t < c.puntos.length; t++) {
      const n = c.puntos[t], f = p + n - 1;
      de.push(nodo(c.x[p], c.y[p]));
      a.push(nodo(c.x[f], c.y[f]));
      let l = 0;
      for (let i = p; i <= f; i++) {
        const X = (c.x[i] - x0) * kx, Y = (c.y[i] - y0) * ky;
        if (i > p) l += Math.hypot(X - px[px.length - 1], Y - py[py.length - 1]);
        px.push(X); py.push(Y);
      }
      p += n;
      ini.push(px.length);
      largo.push(l); clase.push(c.clase[t]); nombre.push(c.nombres[c.nombre[t]]);
    }
  }
  // Vecinos de cada nodo, seguidos en una sola lista.
  const nn = nx.length, nt = de.length, va = new Int32Array(nn + 1);
  for (let t = 0; t < nt; t++) { va[de[t] + 1]++; va[a[t] + 1]++; }
  for (let i = 0; i < nn; i++) va[i + 1] += va[i];
  const pos = va.slice(), ve = new Int32Array(2 * nt), vt = new Int32Array(2 * nt);
  for (let t = 0; t < nt; t++) {
    ve[pos[de[t]]] = a[t]; vt[pos[de[t]]++] = t;
    ve[pos[a[t]]] = de[t]; vt[pos[a[t]]++] = t;
  }
  // En qué cuadros cae cada segmento.
  const cuadros = new Map();
  for (let t = 0; t < nt; t++) for (let i = ini[t] + 1; i < ini[t + 1]; i++) {
    const x1 = Math.floor(Math.min(px[i], px[i - 1]) / PASO), x2 = Math.floor(Math.max(px[i], px[i - 1]) / PASO);
    const y1 = Math.floor(Math.min(py[i], py[i - 1]) / PASO), y2 = Math.floor(Math.max(py[i], py[i - 1]) / PASO);
    if ((x2 - x1) * (y2 - y1) > 400) continue;
    for (let u = x1; u <= x2; u++) for (let v = y1; v <= y2; v++) {
      const k = u * 100003 + v, l = cuadros.get(k);
      if (l) l.push(t, i); else cuadros.set(k, [t, i]);
    }
  }
  return { x0, y0, kx, ky, nx, ny, px, py, ini, de, a, largo, clase, nombre, va, ve, vt, cuadros };
}

/** El punto de calle más cercano a (X, Y), en metros: tramo, distancia y metros a cada punta. */
export function calle(r, X, Y, maximo, vale = () => true) {
  let mejor = null, d2 = maximo * maximo;
  const cx = Math.floor(X / PASO), cy = Math.floor(Y / PASO), vueltas = Math.ceil(maximo / PASO);
  for (let v = 0; v <= vueltas; v++) {
    if (mejor && Math.sqrt(d2) < (v - 1) * PASO) break;
    for (let u = -v; u <= v; u++) for (let w = -v; w <= v; w += Math.abs(u) === v ? 1 : 2 * v) {
      const l = r.cuadros.get((cx + u) * 100003 + cy + w);
      if (l) for (let k = 0; k < l.length; k += 2) {
        if (!vale(l[k])) continue;
        const i = l[k + 1], ax = r.px[i - 1], ay = r.py[i - 1], bx = r.px[i] - ax, by = r.py[i] - ay;
        const m = bx * bx + by * by, f = m ? Math.max(0, Math.min(1, ((X - ax) * bx + (Y - ay) * by) / m)) : 0;
        const qx = ax + f * bx, qy = ay + f * by, e = (X - qx) ** 2 + (Y - qy) ** 2;
        if (e < d2) { d2 = e; mejor = { t: l[k], i, f, x: qx, y: qy }; }
      }
    }
  }
  if (!mejor) return null;
  const { t, i, f } = mejor;
  let desde = 0;
  for (let j = r.ini[t] + 1; j < i; j++) desde += Math.hypot(r.px[j] - r.px[j - 1], r.py[j] - r.py[j - 1]);
  desde += f * Math.hypot(r.px[i] - r.px[i - 1], r.py[i] - r.py[i - 1]);
  return { t, d: Math.sqrt(d2), desde, hasta: r.largo[t] - desde, x: mejor.x, y: mejor.y };
}

/** El nombre de la calle con nombre que queda más cerca: muchas aceras y callejones no lo llevan. */
export function rotulo(r, X, Y) {
  const q = calle(r, X, Y, 100, t => r.nombre[t]);
  return q ? r.nombre[q.t] : "";
}

/** Metros andando desde una calle a cada cruce, hasta `tope` (Dijkstra con montículo). */
export function alcance(r, s, tope) {
  const d = new Float64Array(r.nx.length).fill(Infinity), por = new Int32Array(r.nx.length).fill(-1);
  const hn = [], hd = [];
  const mete = (n, v, t) => {
    if (v > tope || v >= d[n]) return;
    d[n] = v; por[n] = t;
    let i = hn.length;
    while (i) { const p = (i - 1) >> 1; if (hd[p] <= v) break; hn[i] = hn[p]; hd[i] = hd[p]; i = p; }
    hn[i] = n; hd[i] = v;
  };
  mete(r.de[s.t], s.d + s.desde, s.t);
  mete(r.a[s.t], s.d + s.hasta, s.t);
  while (hn.length) {
    const n = hn[0], v = hd[0], un = hn.pop(), uv = hd.pop(), m = hn.length;
    if (m) {
      let i = 0;
      for (;;) {
        let h = 2 * i + 1;
        if (h >= m) break;
        if (h + 1 < m && hd[h + 1] < hd[h]) h++;
        if (hd[h] >= uv) break;
        hn[i] = hn[h]; hd[i] = hd[h]; i = h;
      }
      hn[i] = un; hd[i] = uv;
    }
    if (v > d[n]) continue;
    for (let k = r.va[n]; k < r.va[n + 1]; k++) mete(r.ve[k], v + r.largo[r.vt[k]], r.vt[k]);
  }
  return { d, por, s };
}

/** Metros hasta un punto de una calle, sin contar el trozo que la separa de la puerta. */
export function hasta(r, al, q) {
  const { d, s } = al;
  let v = Math.min(d[r.de[q.t]] + q.desde, d[r.a[q.t]] + q.hasta);
  if (q.t === s.t) v = Math.min(v, s.d + Math.abs(q.desde - s.desde));
  return v;
}

/** Los sitios de las casillas, juntando los que caen en varias. */
export function sitios(casillas, r) {
  const m = new Map();
  for (const c of casillas) {
    let p = 0;
    for (let i = 0; i < c.id.length; i++) {
      let s = m.get(c.id[i]);
      if (!s) m.set(c.id[i], s = { id: c.id[i], tipo: c.tipo[i], nombre: c.rotulo[i], p: [] });
      for (let k = 0; k < c.cuantos[i]; k++, p++) s.p.push([(c.sx[p] - r.x0) * r.kx, (c.sy[p] - r.y0) * r.ky]);
    }
  }
  return [...m.values()];
}

const LEJOS = 80; // un sitio a más metros de cualquier calle no se da por alcanzable

/** Distancia andando a cada sitio, de más cerca a más lejos. */
export function cerca(r, al, lista, tope) {
  const fuera = [];
  for (const s of lista) {
    let mejor = Infinity, donde = null;
    for (const [X, Y] of s.p) {
      if (Math.hypot(X - al.s.x, Y - al.s.y) > tope) continue;
      const q = calle(r, X, Y, LEJOS);
      if (!q) continue;
      const v = hasta(r, al, q) + q.d;
      if (v < mejor) { mejor = v; donde = [X, Y]; }
    }
    if (mejor <= tope) fuera.push({ ...s, metros: mejor, calle: s.nombre ? "" : rotulo(r, ...donde), x: donde[0], y: donde[1] });
  }
  return fuera.sort((p, q) => p.metros - q.metros);
}
