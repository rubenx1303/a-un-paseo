"""En qué provincia cae cada punto, para decir lo completo que está el mapa en cada una."""

import json
from pathlib import Path

import numpy as np
import osmium

from . import rejilla

OFICIAL = json.loads((Path(__file__).parents[2] / "datos" / "farmacias.json").read_text("utf-8"))["provincias"]


def limites(ruta: str) -> dict[str, tuple]:
    """Los segmentos del borde de cada provincia: x1, y1, x2, y2."""
    vias: dict[int, list] = {}
    filtro = osmium.filter.TagFilter(("boundary", "administrative"))
    for r in osmium.FileProcessor(ruta, osmium.osm.RELATION).with_filter(filtro):
        iso = (r.tags.get("ISO3166-2") or "").removeprefix("ES-")
        nivel = r.tags.get("admin_level")
        # Ceuta y Melilla no tienen provincia: se usa la ciudad autónoma.
        if iso in OFICIAL and nivel == ("4" if iso in ("CE", "ML") else "6"):
            for m in r.members:
                if m.type == "w" and m.role in ("outer", "inner", ""):
                    vias.setdefault(m.ref, []).append(iso)
    if not vias:
        return {}
    lineas = {
        w.id: np.array([n.ref for n in w.nodes], np.int64)
        for w in osmium.FileProcessor(ruta, osmium.osm.WAY).with_filter(osmium.filter.IdFilter(list(vias)))
    }
    ids = np.unique(np.concatenate(list(lineas.values())))
    x, y = np.full(len(ids), rejilla.NADA, np.int64), np.zeros(len(ids), np.int64)
    for n in osmium.FileProcessor(ruta, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(ids.tolist())):
        i = int(np.searchsorted(ids, n.id))
        x[i], y[i] = round(n.location.x / 10), round(n.location.y / 10)
    trozos: dict[str, list] = {}
    for w, refs in lineas.items():
        i = np.searchsorted(ids, refs)
        for iso in vias[w]:
            trozos.setdefault(iso, []).append(np.stack([x[i[:-1]], y[i[:-1]], x[i[1:]], y[i[1:]]]))
    fuera = {}
    for iso, t in trozos.items():
        s = np.concatenate(t, axis=1)
        if (s != rejilla.NADA).all() and cerrado(s):
            fuera[iso] = s
    return fuera


def cerrado(s) -> bool:
    """Un borde bien cerrado pasa un número par de veces por cada punto."""
    p = np.r_[s[0] * 2**32 + s[1], s[2] * 2**32 + s[3]]
    return bool((np.unique(p, return_counts=True)[1] % 2 == 0).all())


def dentro(s, x, y):
    """Qué puntos caen dentro: se cuentan los bordes que cruza una línea hacia el este."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    sal = np.zeros(len(x), bool)
    x1, y1, x2, y2 = s
    caben = (x >= x1.min()) & (x <= x1.max()) & (y >= y1.min()) & (y <= y1.max())
    for i in np.flatnonzero(caben):
        q = (y1 > y[i]) != (y2 > y[i])
        c = x1[q] + (y[i] - y1[q]) * (x2[q] - x1[q]) / (y2[q] - y1[q])
        sal[i] = np.count_nonzero(c > x[i]) % 2 == 1
    return sal


def reparto(bordes, casillas, x, y):
    """Las casillas que caen enteras en una provincia, y cuántos puntos hay en cada una."""
    casillas = np.asarray(sorted(casillas), np.int64)
    ox = rejilla.OESTE + casillas % rejilla.COLUMNAS * rejilla.LADO + rejilla.LADO // 2
    oy = rejilla.SUR + casillas // rejilla.COLUMNAS * rejilla.LADO + rejilla.LADO // 2
    de, cuantos = {}, {}
    for iso, s in bordes.items():
        cuantos[iso] = int(dentro(s, x, y).sum())
        toca = set()
        for t in np.linspace(0, 1, 9):
            toca |= set(np.unique(rejilla.casilla(s[0] + (s[2] - s[0]) * t, s[1] + (s[3] - s[1]) * t)).tolist())
        for c in casillas[dentro(s, ox, oy)].tolist():
            if c not in toca:
                de[c] = iso
    return de, cuantos
