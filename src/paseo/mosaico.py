"""Guarda calles y sitios en casillas comprimidas que la web pide una a una.

Cada fichero cubre 20 x 20 casillas. Empieza con 401 enteros de 32 bits (dónde empieza
cada casilla y dónde acaba la última) y sigue con las casillas comprimidas una detrás de
otra, así que el navegador puede pedir solo los bytes de la zona que necesita.
"""

import struct
import zlib
from pathlib import Path

import numpy as np

from . import rejilla
from .red import Red
from .sitios import NUMERO, Sitio


def zigzag(v):
    v = np.asarray(v, np.int64)
    return ((v << 1) ^ (v >> 63)).astype(np.uint64)


def varint(v) -> bytes:
    """Enteros sin signo en grupos de siete bits: los números pequeños ocupan un byte."""
    v = np.asarray(v, np.uint64)
    if not len(v):
        return b""
    largo = np.ones(len(v), np.int64)
    for k in range(1, 5):
        largo += v >= (1 << (7 * k))
    fin = np.cumsum(largo)
    sal = np.zeros(fin[-1], np.uint8)
    ini = fin - largo
    for k in range(5):
        q = largo > k
        b = (v[q] >> np.uint64(7 * k)) & np.uint64(127)
        sigue = (largo[q] > k + 1).astype(np.uint64) << np.uint64(7)
        sal[ini[q] + k] = (b | sigue).astype(np.uint8)
    return sal.tobytes()


def textos(lista) -> bytes:
    b = "\n".join(lista).encode()
    return varint([len(b)]) + b


def saltos(v, origen):
    return zigzag(np.diff(v.astype(np.int64), prepend=origen))


def comprime(b: bytes) -> bytes:
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return c.compress(b) + c.flush()


def casillas(red: Red):
    """La casilla de cada tramo, que es la de su primer punto."""
    return rejilla.casilla(red.x[red.ini[:-1]], red.y[red.ini[:-1]])


def empaqueta(red: Red, sitios: list[Sitio], destino: Path, provincia: dict | None = None) -> dict:
    """Escribe los ficheros y devuelve el resumen de lo guardado."""
    destino.mkdir(parents=True, exist_ok=True)
    suya = casillas(red)
    provincia = provincia or {}
    orden = np.argsort(suya, kind="stable")
    corte = np.flatnonzero(np.r_[True, np.diff(suya[orden]) != 0])
    tramos = dict(zip(suya[orden][corte].tolist(), np.split(orden, corte[1:]), strict=True))
    por_casilla: dict[int, list] = {}
    for i, s in enumerate(sitios):
        c = rejilla.casilla(s.x, s.y)
        for k in np.unique(c).tolist():
            por_casilla.setdefault(k, []).append((i, s, c == k))
    bloques: dict[tuple, dict[int, bytes]] = {}
    for c in sorted(set(tramos)):
        fichero, hueco = rejilla.bloque(c)
        b = comprime(varint([provincia.get(c, 0)]) + una(red, tramos[c], por_casilla.get(c, ()), *rejilla.origen(c)))
        bloques.setdefault(fichero, {})[hueco] = b
    total = 0
    for (bx, by), cas in bloques.items():
        n = rejilla.BLOQUE**2
        largo = [len(cas.get(i, b"")) for i in range(n)]
        ini = np.r_[0, np.cumsum(largo)] + 4 * (n + 1)
        datos = struct.pack(f"<{n + 1}I", *ini.tolist()) + b"".join(cas[i] for i in sorted(cas))
        (destino / f"{bx}-{by}.bin").write_bytes(datos)
        total += len(datos)
    return {"ficheros": sorted(f"{x}-{y}" for x, y in bloques), "casillas": len(tramos), "bytes": total,
            "tramos": len(red.largo), "km": round(float(red.largo.sum()) / 1e4),
            "mayor": max(len(b) for c in bloques.values() for b in c.values())}


def una(red, ts, sitios, ox, oy) -> bytes:
    n = red.ini[ts + 1] - red.ini[ts]
    idx = np.repeat(red.ini[ts] - np.r_[0, np.cumsum(n)[:-1]], n) + np.arange(n.sum())
    usados, cual = np.unique(red.nombre[ts], return_inverse=True)
    p = [
        textos([red.nombres[i] for i in usados]),
        varint([len(ts)]), varint(n), varint(red.clase[ts]), varint(cual),
        varint(saltos(red.x[idx], ox)), varint(saltos(red.y[idx], oy)),
    ]
    k = [int(q.sum()) for _, _, q in sitios]
    x = np.concatenate([s.x[q] for _, s, q in sitios]) if sitios else np.zeros(0, int)
    y = np.concatenate([s.y[q] for _, s, q in sitios]) if sitios else np.zeros(0, int)
    p += [
        varint([len(sitios)]), varint([i for i, _, _ in sitios]), varint([NUMERO[s.tipo] for _, s, _ in sitios]),
        varint(k), varint(saltos(x, ox)), varint(saltos(y, oy)), textos([s.nombre for _, s, _ in sitios]),
    ]
    return b"".join(p)
