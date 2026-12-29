"""Un pueblo inventado, del mapa a los minutos, con distancias que se pueden sumar a mano.

Sus calles forman una cuadrícula de 100 m. La web calcula con el mismo fichero que se prueba aquí.
"""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from paseo import mosaico, red, sitios

WEB = Path(__file__).parent.parent / "web"
LAT, LON = 40.0, -3.0
MX = float(1e-6 / red.metros(-3e6, 40e6, -3e6 + 1, 40e6))  # grados por metro
MY = float(1e-6 / red.metros(-3e6, 40e6, -3e6, 40e6 + 1))


class Pueblo:
    def __init__(self):
        self.n, self.w, self.r, self.i = [], [], [], 0

    def nodo(self, x, y, **e):
        self.i += 1
        self.n.append(f'<node id="{self.i}" version="1" lat="{LAT + y * MY:.7f}" lon="{LON + x * MX:.7f}">{tags(e)}</node>')
        return self.i

    def via(self, nodos, **e):
        self.i += 1
        nd = "".join(f'<nd ref="{k}"/>' for k in nodos)
        self.w.append(f'<way id="{self.i}" version="1">{nd}{tags(e)}</way>')
        return self.i

    def relacion(self, vias, **e):
        self.i += 1
        m = "".join(f'<member type="way" ref="{v}" role="outer"/>' for v in vias)
        self.r.append(f'<relation id="{self.i}" version="1">{m}{tags(e)}</relation>')

    def guarda(self, ruta):
        ruta.write_text(f'<osm version="0.6">{"".join(self.n + self.w + self.r)}</osm>', "utf-8")
        return str(ruta)


def tags(e):
    return "".join(f'<tag k="{k.replace("__", ":")}" v="{v}"/>' for k, v in e.items())


@pytest.fixture(scope="module")
def pueblo(tmp_path_factory):
    p, d = Pueblo(), tmp_path_factory.mktemp("pueblo")
    q = {(i, j): p.nodo(i * 100, j * 100) for i in range(-9, 10) for j in range(-9, 10)}
    for j in range(-9, 10):
        p.via([q[i, j] for i in range(-9, 10)], highway="residential", name=f"Calle {j}")
    # La avenida del este solo se cruza por la fila 0: hay que dar la vuelta.
    for i in range(-9, 10):
        p.via([q[i, j] for j in range(-9, 10)], highway="residential", name=f"Travesía {i}")
    # Un barrio al norte unido por una pasarela con curva, y otro cerrado con una verja.
    a, b, c = p.nodo(0, 1000), p.nodo(60, 950), p.nodo(300, 1000)
    p.via([q[0, 9], b, a, c], highway="footway")
    v = p.nodo(-950, 0, barrier="gate", access="private")
    f = p.nodo(-1000, 0)
    p.via([q[-9, 0], v, f], highway="residential")
    p.nodo(-1000, 10, shop="supermarket", name="Detrás de la verja")
    # Un camino suelto que no toca nada, con una tienda al lado.
    p.via([p.nodo(50, 40), p.nodo(60, 40)], highway="corridor")
    p.nodo(300, 10, shop="supermarket", name="El de la esquina")
    p.nodo(50, 45, shop="bakery", name="Horno")
    p.nodo(290, 1000, amenity="library", name="Biblioteca")
    p.nodo(-430, 0, amenity="pharmacy", name="Farmacia de Fulana de Tal")
    p.nodo(2000, 2000, amenity="pharmacy", name="En medio del campo")
    # Un parque con una sola puerta, en el lado de lejos.
    lados = [p.nodo(-190, 10), p.nodo(-110, 10), p.nodo(-110, 90)]
    puerta = p.nodo(-150, 90, entrance="main")
    lados += [puerta, p.nodo(-190, 90)]
    p.via([*lados, lados[0]], leisure="park", name="Parque")
    # Lo mismo apuntado como punto y como edificio.
    e = [p.nodo(200, -290), p.nodo(220, -290), p.nodo(220, -270), p.nodo(200, -270)]
    p.via([*e, e[0]], amenity="school", name="Colegio Uno")
    p.nodo(210, -280, amenity="school", name="Colegio Uno")
    # Un hospital hecho con dos trozos de contorno.
    h = [p.nodo(-300, -390), p.nodo(-210, -390), p.nodo(-210, -310), p.nodo(-300, -310)]
    p.relacion([p.via(h[:3]), p.via([h[2], h[3], h[0]])], type="multipolygon", amenity="hospital", name="Hospital")
    # Una estación con dos bocas.
    p.nodo(600, 650, railway="station", station="subway", name="Metro Pueblo")
    p.nodo(500, 600, railway="subway_entrance")
    p.nodo(700, 600, railway="subway_entrance")
    mapa = p.guarda(d / "pueblo.osm")
    r = red.lee(mapa)
    enteras = len(r.largo)
    r = red.sin_islas(r, 100)
    s, cuenta = sitios.lee(mapa)
    resumen = mosaico.empaqueta(r, s, d / "casillas")
    (d / "indice.json").write_text(json.dumps(resumen), "utf-8")
    return d, r, s, cuenta, enteras


def test_red(pueblo):
    _, r, _, _, enteras = pueblo
    assert enteras - len(r.largo) == 1  # el pasillo suelto; la verja ya cortó lo suyo al leer
    assert r.largo.sum() / 10 == pytest.approx(19 * 1800 * 2 + np.hypot(60, 50) + np.hypot(60, 50) + 300, rel=5e-4)


def test_casillas_partidas(pueblo):
    """Ningún tramo salta de casilla: si no, al bajar solo unas pocas faltarían calles."""
    from paseo import rejilla

    _, r, _, _, _ = pueblo
    c = rejilla.casilla(r.x, r.y)
    for i in range(len(r.largo)):
        assert len(set(c[r.ini[i] : r.ini[i + 1] - 1])) == 1


def test_sitios(pueblo):
    _, _, s, cuenta, _ = pueblo
    de = {(x.tipo, x.nombre): x for x in s}
    assert cuenta["repetidos"] == 1 and cuenta["bocas"] == 2
    assert ("farmacia", "") in de and not any("Fulana" in x.nombre for x in s)
    assert len(de["parque", "Parque"].x) == 1
    assert len(de["tren", "Metro Pueblo"].x) == 2
    assert len(de["cole", "Colegio Uno"].x) > 3


@pytest.mark.skipif(not shutil.which("node"), reason="hace falta Node para probar el cálculo de la web")
def test_minutos(pueblo):
    """Lo que calcula la web desde la plaza del pueblo."""
    d = pueblo[0]
    guion = f"""
import * as C from {json.dumps((WEB / "calculo.js").as_uri())};
import {{ readFile }} from "node:fs/promises";
const d = {json.dumps(d.as_posix())}, ind = JSON.parse(await readFile(d + "/indice.json"));
const lee = f => readFile(`${{d}}/casillas/${{f}}.bin`);
const trae = C.almacen(ind.ficheros, async (f, a, b) => new Uint8Array((await lee(f)).subarray(a, b)));
const cs = await trae(-3000000, 40000000, 1600), r = C.red(cs, -3000000, 40000000);
const al = C.alcance(r, C.calle(r, 0, 0, 300), 1400);
console.log(JSON.stringify(C.cerca(r, al, C.sitios(cs, r), 1400).map(s => [s.nombre || s.calle, s.metros])));
"""
    (d / "prueba.mjs").write_text(guion, "utf-8")
    sal = subprocess.run(["node", str(d / "prueba.mjs")], capture_output=True, text=True, encoding="utf-8")
    assert sal.returncode == 0, sal.stderr
    m = dict(json.loads(sal.stdout))
    curva = 2 * np.hypot(60, 50)
    a_mano = {
        "El de la esquina": 300 + 10,
        "Horno": 50 + 45,
        "Biblioteca": 900 + curva + 290,
        "Calle 0": 430,
        "Parque": 150 + 100 + 10,
        "Colegio Uno": 200 + 270,
        "Hospital": 210 + 310,
        "Metro Pueblo": 1100,
    }
    assert set(m) == set(a_mano)
    for k, v in a_mano.items():
        assert m[k] == pytest.approx(v, abs=2.5), k
