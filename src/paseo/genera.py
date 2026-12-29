"""Del mapa a los ficheros que lee la web."""

import json
import os
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import osmium

from . import mosaico, provincias, red, sitios

# Lo que se ve al abrir la página.
EJEMPLO = [40.42347, -3.70080, "Calle Fuencarral 45, Madrid"]


def calles(mapa: str) -> red.Red:
    return red.sin_islas(red.lee(mapa))


def fecha(mapa: str) -> str:
    return osmium.io.Reader(mapa).header().get("osmosis_replication_timestamp")[:10]


def main(destino: str, *mapas: str) -> None:
    t = time.time()

    def di(que):
        print(f"{time.time() - t:6.0f} s  {que}", flush=True)

    # Un proceso nuevo para cada tarea: así la memoria se devuelve al acabar.
    with ProcessPoolExecutor(min(3, os.cpu_count() or 1), get_context("spawn"), max_tasks_per_child=1) as p:
        # Las calles son lo que más tarda: se piden todas a la vez y lo demás mientras.
        rs = [p.submit(calles, m) for m in mapas]
        ss = [p.submit(sitios.lee, m) for m in mapas]
        bs = [p.submit(provincias.limites, m) for m in mapas]
        s = [x for f in ss for x in f.result()[0]]
        di(f"{len(s)} sitios {[f.result()[1] for f in ss]}")
        bordes = {k: v for f in bs for k, v in f.result().items()}
        di(f"{len(bordes)} provincias")
        r = red.junta([f.result() for f in rs])
    di(f"{len(r.largo)} tramos de calle, {len(r.x)} puntos")

    f = [x for x in s if x.tipo == "farmacia"]
    x, y = np.array([v.x.mean() for v in f]), np.array([v.y.mean() for v in f])
    cs = np.unique(mosaico.casillas(r)).tolist()
    de, cuantas = provincias.reparto(bordes, cs, x, y)
    lista = [[k, n, cuantas.get(k), oficial] for k, (n, oficial) in provincias.OFICIAL.items()]
    di(f"{len(de)} de {len(cs)} casillas caen enteras en una provincia")

    destino = Path(destino)
    numero = {p[0]: i + 1 for i, p in enumerate(lista)}
    resumen = mosaico.empaqueta(r, s, destino / "casillas", {c: numero[p] for c, p in de.items()})
    resumen |= {
        "fecha": min(fecha(m) for m in mapas),
        "tipos": sitios.TIPOS,
        "sitios": dict(Counter(x.tipo for x in s)),
        "provincias": [p[1:] for p in lista],
        "ejemplo": EJEMPLO,
    }
    (destino / "indice.json").write_text(json.dumps(resumen, ensure_ascii=False, separators=(",", ":")), "utf-8")
    di({k: v for k, v in resumen.items() if k not in ("ficheros", "tipos", "provincias", "ejemplo")})
