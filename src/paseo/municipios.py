"""python -m paseo.municipios pobmun.zip nombres.csv mapa.osm.pbf [otro.osm.pbf…]

Hace la lista de municipios del buscador, de más a menos habitantes. Se hace una vez al año
con el padrón del INE (https://www.ine.es/pob_xls/pobmun.zip) y los nombres en castellano de
Wikidata (columnas ine, nombre y punto), porque mucha gente escribe «La Coruña» o «San Sebastián»
y el oficial es otro. El centro del pueblo sale del mapa: el del término municipal cae en el campo.
"""

import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import osmium

from .sitios import llano

FUERA = Path(__file__).parents[2] / "web" / "municipios.json"
# Como se dicen y no están ni en el INE ni en Wikidata.
MOTES = {
    "07040": ["Palma de Mallorca"], "35016": ["Las Palmas"], "48020": ["Bilbo"], "31201": ["Iruña"], "01059": ["Vitoria"],
    "12040": ["Castelló", "Castellón"], "28115": ["Pozuelo"], "28005": ["Alcalá"], "15078": ["Santiago"],
    "38038": ["Santa Cruz", "Tenerife"], "08101": ["Hospitalet"], "28134": ["San Sebastián de los Reyes", "Sanse"],
}


def filas(xlsx: bytes):
    """Las filas de la primera hoja de un Excel."""
    z = zipfile.ZipFile(io.BytesIO(xlsx))
    texto = lambda t: re.sub(r"<[^>]+>", "", t).replace("&amp;", "&").replace("&apos;", "'").replace("&quot;", '"')  # noqa: E731
    comunes = [texto(t) for t in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    hoja = z.read("xl/worksheets/sheet1.xml").decode()
    for f in re.findall(r"<row[^>]*>(.*?)</row>", hoja, re.S):
        fila = []
        for atrib, v in re.findall(r"<c ([^>]*?)(?:/>|>(.*?)</c>)", f, re.S):
            m = re.search(r"<v>(.*?)</v>", v or "")
            fila.append("" if not m else comunes[int(m[1])] if 't="s"' in atrib else m[1])
        yield fila


def derecho(n: str) -> str:
    """«Coruña, A» pasa a «A Coruña», y «Palmas de Gran Canaria, Las» a «Las Palmas de Gran Canaria»."""
    def uno(p):
        m = re.fullmatch(r"(.+), ([\w']+)", p.strip())
        return p.strip() if not m else m[2] + ("" if m[2].endswith("'") else " ") + m[1]

    return "/".join(uno(p) for p in n.split("/"))


def centros(ruta: str) -> dict[str, tuple]:
    """El núcleo principal de cada municipio, según el mapa."""
    de = {}
    for r in osmium.FileProcessor(ruta, osmium.osm.RELATION).with_filter(osmium.filter.KeyFilter("admin_level")):
        ine = r.tags.get("ine:municipio") or r.tags.get("ref:ine")
        if r.tags.get("admin_level") == "8" and ine:
            nodos = {m.role: m.ref for m in r.members if m.type == "n"}
            if n := nodos.get("admin_centre") or nodos.get("label"):
                de.setdefault(n, []).append(ine[:5])
    quiero = osmium.filter.IdFilter(sorted(de))
    return {i: (n.location.lat, n.location.lon)
            for n in osmium.FileProcessor(ruta, osmium.osm.NODE).with_filter(quiero) for i in de[n.id]}


def main(padron: str, nombres: str, *mapas: str) -> None:
    z = zipfile.ZipFile(padron)
    ultimo = max((n for n in z.namelist() if re.search(r"pobmun[01234]\d\.xlsx$", n)), key=lambda n: n[-7:-5])
    otros: dict[str, set] = {}
    sitio = {}
    for f in csv.DictReader(io.StringIO(Path(nombres).read_text("utf-8"))):
        otros.setdefault(f["ine"], set()).add(f["nombre"])
        if p := re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", f["punto"]):
            sitio[f["ine"]] = float(p[2]), float(p[1])
    for m in mapas:
        sitio |= centros(m)
    lista = []
    for f in filas(z.read(ultimo)):
        if len(f) >= 5 and re.fullmatch(r"\d{1,2}", f[0]) and re.fullmatch(r"\d{1,3}", f[2]):
            ine, n = f"{int(f[0]):02}{int(f[2]):03}", derecho(f[3])
            suyos = {llano(p) for p in [n, *n.split("/")]}
            alias = sorted({a for a in otros.get(ine, set()) | set(MOTES.get(ine, [])) if llano(a) not in suyos})
            lista.append((int(float(f[4])), ine, n, derecho(f[1]), alias))
    lista.sort(key=lambda v: (-v[0], v[1]))
    provincias = sorted({v[3] for v in lista})
    fuera = {"provincias": provincias,
             "municipios": [[ine, n, provincias.index(p), *(round(v, 4) for v in sitio[ine]), *alias]
                            for _, ine, n, p, alias in lista]}
    FUERA.write_text(json.dumps(fuera, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(ultimo, len(lista), "municipios,", sum(v[0] for v in lista), "habitantes,", FUERA.stat().st_size, "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:])
