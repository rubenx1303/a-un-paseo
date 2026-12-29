"""Las calles por las que se puede ir a pie.

Lee el mapa de OpenStreetMap y devuelve tramos: trozos de calle entre dos cruces,
con su longitud real, su nombre y su clase.
"""

from dataclasses import dataclass

import numpy as np
import osmium

from . import rejilla

# De más a menos importante. El número es el que se guarda y el que usa la web al dibujar.
CLASES = {
    "primary": 1, "primary_link": 1, "trunk": 1, "trunk_link": 1,
    "secondary": 2, "secondary_link": 2, "tertiary": 2, "tertiary_link": 2,
    "residential": 3, "living_street": 3, "unclassified": 3, "road": 3, "busway": 3,
    "pedestrian": 4,
    "footway": 5, "path": 5, "steps": 6, "corridor": 5, "platform": 5, "cycleway": 5, "bridleway": 5,
    "service": 7, "track": 7,
}
SI = {"yes", "designated", "permissive", "official", "destination", "customers", "public"}
NO = {"no", "private", "use_sidepath", "military", "forestry", "agricultural", "agricultural;forestry", "delivery"}
ACERA = {"both", "left", "right", "yes", "separate"}
ACERAS = ("sidewalk", "sidewalk:both", "sidewalk:left", "sidewalk:right")


def travesia(e) -> bool:
    """Una carretera nacional que cruza un pueblo: va a 50 o menos y nadie dice que no tenga acera."""
    v = e.get("maxspeed") or ""
    return (e.get("highway") == "trunk" and v.isdigit() and int(v) <= 50
            and not e.get("tunnel") and not any(e.get(k) for k in ACERAS))


def clase(e) -> int:
    """La clase de una vía para quien va andando, o 0 si por ahí no se puede pasar."""
    v = e.get("highway")
    n = CLASES.get(v, 0)
    if not n:
        return 0
    pie = e.get("foot")
    if pie in NO:
        return 0
    if pie not in SI:
        if e.get("access") in NO:
            return 0
        # Por una autovía o un carril bici no se camina salvo que el mapa diga lo contrario.
        acera = any(e.get(k) in ACERA for k in ACERAS) or travesia(e)
        if v in ("trunk", "trunk_link", "cycleway", "bridleway", "busway") and not acera:
            return 0
        if e.get("motorroad") == "yes":
            return 0
        if v == "service" and e.get("service") == "drive-through":
            return 0
    return n


def cerrada(e) -> bool:
    """Una puerta o valla que corta el paso a quien va andando."""
    if e.get("foot") in SI:
        return False
    if e.get("barrier") in ("wall", "fence", "hedge"):
        return False
    return e.get("foot") in NO or e.get("access") in NO


@dataclass
class Red:
    """Tramos uno detrás de otro: el tramo i ocupa los puntos ini[i]:ini[i + 1]."""

    ini: np.ndarray
    x: np.ndarray  # millonésimas de grado
    y: np.ndarray
    largo: np.ndarray  # decímetros
    clase: np.ndarray
    nombre: np.ndarray
    nombres: list


def metros(x1, y1, x2, y2):
    """Distancia entre puntos cercanos, en metros, con el elipsoide GRS80."""
    lat = np.radians((y1 + y2) / 2e6)
    s2 = np.sin(lat) ** 2
    w = 1 - 0.00669438002290 * s2
    m = 6378137.0 * (1 - 0.00669438002290) / (w * np.sqrt(w))
    n = 6378137.0 / np.sqrt(w)
    k = np.pi / 180e6
    return np.hypot((x2 - x1) * k * n * np.cos(lat), (y2 - y1) * k * m)


def lee(ruta: str) -> Red:
    refs, cortes, clases, noms = [], [0], [], []
    indice, nombres = {"": 0}, [""]
    total = 0
    vias = osmium.FileProcessor(ruta, osmium.osm.WAY).with_filter(osmium.filter.KeyFilter("highway"))
    for w in vias:
        c = clase(w.tags)
        if not c:
            continue
        r = [n.ref for n in w.nodes]
        if len(r) < 2:
            continue
        nom = w.tags.get("name") or ""
        i = indice.get(nom)
        if i is None:
            i = indice[nom] = len(nombres)
            nombres.append(nom)
        refs.append(np.array(r, np.int64))
        total += len(r)
        cortes.append(total)
        clases.append(c)
        noms.append(i)
    refs = np.concatenate(refs)
    cortes = np.array(cortes, np.int64)
    ids, inv, veces = np.unique(refs, return_inverse=True, return_counts=True)
    del refs
    # Son setenta millones de puntos: cada lista se suelta en cuanto deja de hacer falta.
    inv, cruce = inv.astype(np.int32), veces > 1
    del veces
    x, y, corta = coordenadas(ruta, ids)
    del ids
    x, y, cruce, corta = x[inv], y[inv], cruce[inv], corta[inv]
    del inv
    r = tramos(cortes, np.array(clases, np.uint8), np.array(noms, np.int32), nombres, x, y, cruce, corta)
    del x, y, cruce, corta, cortes, clases, noms
    return aligera(r)


def coordenadas(ruta, ids):
    x = np.full(len(ids), rejilla.NADA, np.int32)
    y = np.zeros(len(ids), np.int32)
    corta = np.zeros(len(ids), bool)
    quiero = osmium.filter.IdFilter(map(int, ids))
    i = 0
    for n in osmium.FileProcessor(ruta, osmium.osm.NODE).with_filter(quiero):
        # Los puntos vienen ordenados por número, igual que «ids».
        while ids[i] < n.id:
            i += 1
        if ids[i] != n.id:
            i = int(np.searchsorted(ids, n.id))
        lo = n.location
        x[i], y[i] = round(lo.x / 10), round(lo.y / 10)
        if n.tags and cerrada(n.tags):
            corta[i] = True
    return x, y, corta


def tramos(cortes, clases, noms, nombres, x, y, cruce, corta) -> Red:
    """Parte las vías en los cruces y donde cambian de casilla."""
    n = len(x)
    via = np.repeat(np.arange(len(clases), dtype=np.int32), np.diff(cortes))
    seg = (via[1:] == via[:-1]) & (x[1:] != rejilla.NADA) & (x[:-1] != rejilla.NADA)
    seg &= ~(corta[1:] | corta[:-1])
    casilla = rejilla.casilla(x, y)
    nodo = cruce.copy()
    nodo[1:] |= ~seg | (casilla[1:] != casilla[:-1])
    nodo[:-1] |= ~seg
    nodo[0] = nodo[-1] = True
    # El tramo del segmento k empieza en el último nodo que hay en k o antes.
    ks = np.flatnonzero(seg)
    empieza = np.maximum.accumulate(np.where(nodo, np.arange(n, dtype=np.int32), 0))[ks]
    cambia = np.flatnonzero(np.r_[True, empieza[1:] != empieza[:-1]])
    a = ks[cambia]
    b = np.r_[ks[cambia[1:] - 1], ks[-1]] + 1
    del empieza, casilla, nodo
    # A trozos, que en toda España son setenta millones y no caben a la vez en decimales.
    d = np.empty(len(ks), np.float32)
    for i in range(0, len(ks), 2_000_000):
        k = ks[i : i + 2_000_000]
        d[i : i + len(k)] = metros(*(v.astype(float) for v in (x[k], y[k], x[k + 1], y[k + 1])))
    largo = np.add.reduceat(d, cambia, dtype=float)
    del ks, d, seg, cambia
    cuantos = b - a + 1
    ini = np.r_[0, np.cumsum(cuantos)]
    idx = np.repeat((a - ini[:-1]).astype(np.int32), cuantos)
    idx += np.arange(ini[-1], dtype=np.int32)
    return Red(ini, x[idx], y[idx], np.round(largo * 10).astype(np.int32), clases[via[a]], noms[via[a]], nombres)


def sobra(x, y, i, holgura):
    """De los puntos «i», los que caen casi en la recta entre el anterior y el siguiente."""
    ky = 0.1113
    kx = ky * np.cos(np.radians(y[i] / 1e6))
    ax, ay = (x[i - 1] - x[i]) * kx, (y[i - 1] - y[i]) * ky
    bx, by = (x[i + 1] - x[i]) * kx, (y[i + 1] - y[i]) * ky
    base = np.hypot(bx - ax, by - ay)
    alto = np.abs(ax * by - ay * bx) / np.maximum(base, 1e-9)
    return (alto < holgura) & ((ax * bx + ay * by) <= 0) & (base < 250)


def aligera(r: Red, holgura=0.6, pasadas=4) -> Red:
    """Quita los puntos que no cambian el dibujo. La longitud ya está medida y no se toca."""
    x, y = r.x, r.y
    tramo = np.repeat(np.arange(len(r.largo), dtype=np.int32), np.diff(r.ini))
    for p in range(pasadas):
        dentro = np.zeros(len(x), bool)
        dentro[1:-1] = (tramo[1:-1] == tramo[:-2]) & (tramo[1:-1] == tramo[2:])
        i = np.flatnonzero(dentro)
        i = i[(i % 2) == (p % 2)]
        q = np.ones(len(x), bool)
        for c in range(0, len(i), 2_000_000):
            j = i[c : c + 2_000_000]
            q[j[sobra(x, y, j, holgura)]] = False
        x, y, tramo = x[q], y[q], tramo[q]
    ini = np.r_[0, np.cumsum(np.bincount(tramo, minlength=len(r.largo)))]
    return Red(ini, x, y, r.largo, r.clase, r.nombre, r.nombres)


def sin_islas(r: Red, minimo=1500.0) -> Red:
    """Quita los caminos sueltos que no llevan a ninguna parte, como los de dentro de un edificio."""
    clave = r.x.astype(np.int64) * 2**32 + r.y.astype(np.int64)
    a, b = clave[r.ini[:-1]], clave[r.ini[1:] - 1]
    _, inv = np.unique(np.r_[a, b], return_inverse=True)
    a, b = inv[: len(a)], inv[len(a):]
    grupo = np.arange(inv.max() + 1)
    while True:
        # Cada nodo toma el número más bajo de sus vecinos hasta que nadie cambia.
        m = np.minimum(grupo[a], grupo[b])
        antes = grupo.copy()
        np.minimum.at(grupo, grupo[a], m)
        np.minimum.at(grupo, grupo[b], m)
        while True:
            g = grupo[grupo]
            if (g == grupo).all():
                break
            grupo = g
        if (grupo == antes).all():
            break
    total = np.bincount(grupo[a], weights=r.largo / 10, minlength=len(grupo))
    return elige(r, total[grupo[a]] >= minimo)


def elige(r: Red, q) -> Red:
    n = np.diff(r.ini)
    p = np.repeat(q, n)
    return Red(np.r_[0, np.cumsum(n[q])], r.x[p], r.y[p], r.largo[q], r.clase[q], r.nombre[q], r.nombres)


def junta(redes: list[Red]) -> Red:
    """Varios mapas en uno: Canarias viene en un fichero aparte."""
    ini, nombre, nombres, puntos = [np.zeros(1, np.int64)], [], [], 0
    for r in redes:
        ini.append(r.ini[1:] + puntos)
        nombre.append(r.nombre + len(nombres))
        nombres += r.nombres
        puntos += len(r.x)
    une = np.concatenate
    return Red(une(ini), une([r.x for r in redes]), une([r.y for r in redes]), une([r.largo for r in redes]),
               une([r.clase for r in redes]), une(nombre), nombres)
