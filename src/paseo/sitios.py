"""Los sitios que se buscan a pie: de qué tipo es cada uno y por dónde se llega."""

import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np
import osmium

from .red import cerrada, metros
from .rejilla import NADA

# Clave, grupo y nombre en plural. El orden es el de la web.
TIPOS = [
    ("super", "Comprar", "Supermercado"),
    ("barrio", "Comprar", "Tienda de alimentación"),
    ("pan", "Comprar", "Panadería"),
    ("farmacia", "Salud", "Farmacia"),
    ("salud", "Salud", "Centro de salud"),
    ("hospital", "Salud", "Hospital"),
    ("infantil", "Estudiar", "Escuela infantil"),
    ("cole", "Estudiar", "Colegio o instituto"),
    ("biblio", "Estudiar", "Biblioteca"),
    ("tren", "Moverse", "Metro, tren o tranvía"),
    ("bus", "Moverse", "Parada de autobús"),
    ("parque", "Aire libre", "Parque"),
    ("juegos", "Aire libre", "Zona de juegos"),
    ("deporte", "Aire libre", "Gimnasio o polideportivo"),
    ("banco", "El día a día", "Banco o cajero"),
    ("correos", "El día a día", "Correos"),
    ("bar", "El día a día", "Bar o cafetería"),
    ("comer", "El día a día", "Restaurante"),
]
NUMERO = {t[0]: i for i, t in enumerate(TIPOS)}

CLAVES = ("shop", "amenity", "leisure", "railway", "highway", "healthcare", "public_transport")
TIENDAS = {
    "supermarket": "super", "bakery": "pan", "pastry": "pan",
    "convenience": "barrio", "greengrocer": "barrio", "butcher": "barrio", "seafood": "barrio",
    "deli": "barrio", "grocery": "barrio", "fishmonger": "barrio",
}
SERVICIOS = {
    "pharmacy": "farmacia", "hospital": "hospital", "kindergarten": "infantil", "school": "cole",
    "library": "biblio", "bus_station": "bus", "bank": "banco", "atm": "banco", "post_office": "correos",
    "bar": "bar", "cafe": "bar", "pub": "bar", "restaurant": "comer", "fast_food": "comer",
}
OCIO = {"park": "parque", "playground": "juegos", "fitness_centre": "deporte", "sports_centre": "deporte"}
# En el mapa, un centro de salud público y una clínica dental llevan la misma etiqueta:
# solo los distinguen el nombre y quién lo gestiona.
CENTRO = re.compile(
    r"cent(r[oe]|o) (de |d')?(salu[dt]|saude|atencion primaria|atencio primaria|assistencia primaria|assistencial|sanitari)"
    r"|atencion primaria|atencio primaria|\bconsultori(o|s|os)?\b|\bambulatori[oa]?\b|\bcap\b|\bpac\b|\bsuap\b"
    r"|kontsult(ategia|egia)|osasun[ -]?(etxe|zentro)|unitat (basica|sanitaria)|unidad basica de salud"
    r"|dispensari (medic|municipal)|centr[oe] medi(co|c) (municipal|local)"
    r"|casa del? medico|punto de atencion continuada|^c\.? ?s\.? [a-z]"
)
PUBLICO = re.compile(
    r"servicio (andaluz|murciano|canario|cantabro|extremeno|aragones|madrileno|riojano|navarro) de sa|servizo galego"
    r"|osakidetza|osasunbidea|sacyl|sergas|sescam|sespa|ib-?salut|cat-?salut|institut catala de la salut|^ics$|^sas$"
    r"|conselleria de sanita|consejeria de (salud|sanidad)|generalitat valenciana|murciasalud|salud madrid|ingesa"
)
NO_CENTRO = re.compile(
    r"dental|dentist|odonto|veterinar|estetic|psic|fisio|podolog|optic|mental|privad|capilar|especiali|h?ospital|externas|sociosanitar"
    r"|drogo|adicci|adiccio|laboral|comunitari|juridic|abogad|asesor|belleza|nutricion|homeopat|acupuntura|quiropr"
    r"|osteopat|dermat|oftalm|ginecolog|matrona|asepeyo|fremap|mutua|quiron|adeslas|sanitas|\basisa\b|\bdkv\b"
)
# Lo que lleva la etiqueta de un tipo pero no es lo que nadie busca con ese nombre.
AJENOS = {
    "cole": r"^(?!(colegio|col.legi|c\.?r\.?a)\b(?!.*adult))"
            r".*(adult|\b(cepa|cea|eoi)\b|idiomas|formacion (y|e|ocupacional|para el)|english|ingles\b|academia|autoescuela"
            r"|\besqui\b|\bvela\b|surf|danza|baile|musica|taller|deportiv|equitacion|cocina|repaso|refuerzo"
            r"|conservatori|universi(?!dad laboral)|estudios superiores|facultad)",
    "infantil": r"^(?!.*(guarder|escuela|escola|infantil|llar|haur)).*(ludoteca|parque)|campamento|parque de bolas",
    "hospital": r"dental|estetic|residenc|geriatr|capilar|veterin|animal|asamblea"
                r"|^(asamblea de )?(cruz roja|creu roja)|^torre \w$",
    "deporte": r"hipic|ecuestre|equitacion|tiro\b|karting|paintball|\bcaza\b|\bgolf|nautic|petanca"
               r"|campo (municipal )?de (futbol|tiro)|camp de futbol|aeroclub|ajedrez|billar|bolera",
    "biblio": r"universi|faculta|departament|\bcrai\b|campus|ludoteca|bibliobus|colegio|\bceip\b|\bies\b",
    "tren": r"museo|telecabina|telesilla|teleferic",
}
AJENOS = {t: re.compile(r) for t, r in AJENOS.items()}
ANTIGUO = re.compile(
    r"^(antigu[ao]|antic|antiga|vella|ex)[ -]+(escuela|escola|estacio|colegio|hospital|guarderia|biblioteca|instituto)"
)
PEQUES = re.compile(
    r"^(escuela (de educacion )?infantil|escola (infantil|bressol)|guarderia|llar d.infants|haurreskola|escoleta)|haurreskola$"
)
MENSAJERIA = re.compile(
    r"mail boxes|\b(gls|dhl|mrw|seur|ups|tipsa|nacex|ctt|sto|relay)\b|unipost|envialia|la poste|transitario|envios|posylki"
)
# Un jardín o un descampado verde solo cuenta como parque si se llama como tal.
VERDE = re.compile(
    r"^(parque|parc|parke|jardin(es)?|jardins?|xardin(s|es)?|alameda|lorategi)\b"
    r"(?!.*(natural|empresarial|industrial|tecnologic|tematic|forestal|\bcanin|infantil|trafico|abandonad|comercial))"
)
GUARDERIA = re.compile(r"^(?!.*(ludotec|ocio|terapia)).*(guarder|infantil|bressol|llar d.infants|haur|escoleta|\bnido\b)")
PISCINA = re.compile(r"^pis[cz]in.*(municip|public|cubiert|cobert|climatiz|udal|igeri)|^piscin(a|as|es)$")
PABELLON = re.compile(r"polideportiv|poliesportiu|polideportibo|pabellon|pavello|kiroldegi|gimnas")
# Edificios que solo tienen el nombre. Se cogen los que no dejan duda.
POR_NOMBRE = {
    "salud": r"^(centro|centre)( de)? (salud|salut|saude)\b(?!.*(mental|laboral|dental|animal))"
             r"|^consultorio (medico|local|municipal)",
    "biblio": r"^(biblioteca (publica )?municipal|biblioteca publica|udal liburutegia)",
    "cole": r"^(ceip|ies|cra|cpi)\b",
    "deporte": r"^(piscinas? (municipal|cubierta|climatizada)|polideportivo|poliesportiu"
               r"|pabellon (municipal|polideportivo))",
}
POR_NOMBRE = {t: re.compile(r) for t, r in POR_NOMBRE.items()}
FUERA = ("disused", "abandoned", "demolished", "removed")


def llano(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def tipo(e) -> str | None:
    """El tipo de sitio que es, o None si no interesa."""
    t = segun_etiquetas(e)
    if t is None:
        return None
    n = llano(e.get("name") or "")
    if ANTIGUO.search(n):
        return None
    if t == "hospital" and CENTRO.search(n) and not NO_CENTRO.search(n):
        return "salud"
    if t == "cole" and PEQUES.search(n):
        return "infantil"
    if t == "correos" and MENSAJERIA.search(n):
        return None
    if t in AJENOS and AJENOS[t].search(n):
        return None
    return t


def segun_etiquetas(e) -> str | None:
    if e.get("access") in ("private", "no") and e.get("amenity") not in ("school", "kindergarten", "childcare"):
        # Hay farmacias de calle apuntadas como privadas. Las de los cuarteles sí lo son.
        de_calle = e.get("amenity") == "pharmacy" and "militar" not in llano(e.get("name") or "")
        if not de_calle:
            return None
    if any(e.get(k) == "yes" for k in FUERA):
        return None
    v = e.get("amenity")
    if v in ("clinic", "doctors") or e.get("healthcare") in ("centre", "clinic", "doctor", "yes"):
        n, de = llano(e.get("name") or ""), llano(e.get("operator") or "")
        if n and (CENTRO.search(n) or PUBLICO.search(de)) and not NO_CENTRO.search(n):
            return "salud"
    if v in SERVICIOS:
        return SERVICIOS[v]
    if v is None and e.get("healthcare") == "pharmacy":
        return "farmacia"
    if v == "childcare":
        return "infantil" if GUARDERIA.search(llano(e.get("name") or "")) else None
    v = e.get("shop")
    if v in TIENDAS:
        return TIENDAS[v]
    v = e.get("leisure")
    if v in OCIO:
        return OCIO[v]
    if v in ("garden", "swimming_pool", "sports_hall"):
        n = llano(e.get("name") or "")
        if v == "garden":
            return "parque" if VERDE.search(n) and e.get("fee") != "yes" else None
        if e.get("access") == "customers":
            return None
        return "deporte" if (PISCINA if v == "swimming_pool" else PABELLON).search(n) else None
    v = e.get("railway")
    if v in ("station", "halt", "tram_stop"):
        # Los trenes turísticos y de parque de atracciones no llevan a ningún sitio.
        if e.get("usage") == "tourism" or e.get("station") in ("miniature", "funicular_tourism"):
            return None
        return "tren"
    if e.get("highway") == "bus_stop":
        return "bus"
    if e.get("public_transport") == "platform" and e.get("bus") == "yes":
        return "bus"
    return None


def por_nombre(e) -> str | None:
    """El tipo de un sitio que en el mapa no lleva más pista que cómo se llama."""
    if any(k in e for k in (*CLAVES, *FUERA, "historic", "tourism", "place", "natural", "boundary", "office")):
        return None
    if e.get("access") in ("private", "no") or e.get("building") in ("ruins", "construction", "abandoned"):
        return None
    n = llano(e.get("name") or "")
    if ANTIGUO.search(n):
        return None
    if e.get("landuse") in ("recreation_ground", "grass", "village_green"):
        return "parque" if VERDE.search(n) else None
    if "building" in e or not e.get("landuse"):
        return next((t for t, r in POR_NOMBRE.items() if r.search(n)), None)
    return None


@dataclass
class Sitio:
    tipo: str
    nombre: str
    x: np.ndarray  # los puntos por los que se llega
    y: np.ndarray
    metro: bool = False
    marca: str = ""
    osm: str = ""
    refs: list = field(default_factory=list)


def etiqueta(e, t) -> str:
    if t == "farmacia":
        # Casi todas se llaman como su dueño. Con la calle basta para encontrarla.
        return ""
    n = " ".join((e.get("name") or e.get("brand") or "").split())
    if not n and t in ("banco", "correos"):
        n = " ".join((e.get("operator") or "").split())
    return n


def lee(ruta: str) -> tuple[list[Sitio], dict]:
    cuenta = {"bocas": 0, "repetidos": 0, "parques pequeños": 0}
    filtro = osmium.filter.KeyFilter(*CLAVES)
    sitios, bocas = [], []
    for n in osmium.FileProcessor(ruta, osmium.osm.NODE).with_filter(filtro):
        e = n.tags
        x, y = round(n.location.x / 10), round(n.location.y / 10)
        if e.get("railway") in ("subway_entrance", "train_station_entrance"):
            if e.get("access") not in ("no", "private", "emergency"):
                bocas.append((x, y))
            continue
        t = tipo(e)
        if t:
            sitios.append(Sitio(t, etiqueta(e, t), np.array([x]), np.array([y]),
                                e.get("station") == "subway" or e.get("subway") == "yes",
                                e.get("brand") or "", f"n{n.id}"))
    # Los sitios dibujados con su contorno: una vía cerrada o varias unidas en una relación.
    partes: dict[int, list[Sitio]] = {}
    for r in osmium.FileProcessor(ruta, osmium.osm.RELATION).with_filter(filtro):
        t = tipo(r.tags)
        if t and r.tags.get("type") in ("multipolygon", "site"):
            s = Sitio(t, etiqueta(r.tags, t), None, None, r.tags.get("station") == "subway",
                      r.tags.get("brand") or "", f"r{r.id}")
            for m in r.members:
                if m.type == "w" and m.role in ("outer", ""):
                    partes.setdefault(m.ref, []).append(s)
    areas = []
    for w in osmium.FileProcessor(ruta, osmium.osm.WAY).with_filter(filtro):
        t = tipo(w.tags)
        if t:
            s = Sitio(t, etiqueta(w.tags, t), None, None, w.tags.get("station") == "subway",
                      w.tags.get("brand") or "", f"w{w.id}")
            s.refs.append([n.ref for n in w.nodes])
            areas.append(s)
    for w in osmium.FileProcessor(ruta, osmium.osm.WAY).with_filter(osmium.filter.KeyFilter("name")):
        t = por_nombre(w.tags) if w.is_closed() else None
        if t:
            areas.append(Sitio(t, etiqueta(w.tags, t), None, None, osm=f"w{w.id}", refs=[[n.ref for n in w.nodes]]))
    if partes:
        de = osmium.filter.IdFilter(list(partes))
        for w in osmium.FileProcessor(ruta, osmium.osm.WAY).with_filter(de):
            for s in partes[w.id]:
                s.refs.append([n.ref for n in w.nodes])
    vistos = set()
    for ss in partes.values():
        for s in ss:
            if s.refs and id(s) not in vistos:
                vistos.add(id(s))
                areas.append(s)
    sitios += contornos(ruta, areas, cuenta)
    cuenta["bocas"] = len(bocas)
    estaciones(sitios, bocas)
    unicos = sin_repetir(sitios)
    cuenta["repetidos"] = len(sitios) - len(unicos)
    return unicos, cuenta


def contornos(ruta, areas, cuenta):
    if not areas:
        return []
    ids = np.unique(np.fromiter((r for s in areas for linea in s.refs for r in linea), np.int64))
    x = np.full(len(ids), NADA, np.int64)
    y = np.zeros(len(ids), np.int64)
    puerta = np.zeros(len(ids), np.int8)
    for n in osmium.FileProcessor(ruta, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(ids.tolist())):
        i = int(np.searchsorted(ids, n.id))
        x[i], y[i] = round(n.location.x / 10), round(n.location.y / 10)
        if n.tags:
            e = n.tags
            if (e.get("entrance") not in (None, "no", "emergency", "service", "garage", "exit")
                    or e.get("barrier") in ("gate", "entrance", "swing_gate", "kissing_gate")):
                puerta[i] = -1 if cerrada(e) else 1
    buenos = []
    for s in areas:
        px, py, entradas, superficie = [], [], [], 0.0
        for linea in s.refs:
            i = np.searchsorted(ids, np.array(linea, np.int64))
            i = i[x[i] != NADA]
            if not len(i):
                continue
            entradas += i[puerta[i] == 1].tolist()
            ax, ay = x[i], y[i]
            superficie += area(ax, ay)
            bx, by = reparte(ax, ay)
            px.append(bx)
            py.append(by)
        if not px:
            continue
        # Un trozo de césped sin nombre no es lo que nadie entiende por parque.
        if s.tipo == "parque" and (superficie or s.osm[0] == "w") and superficie < (1000 if s.nombre else 5000):
            cuenta["parques pequeños"] += 1
            continue
        if entradas:
            i = np.unique(entradas)
            s.x, s.y = x[i], y[i]
        else:
            s.x, s.y = np.concatenate(px), np.concatenate(py)
        s.refs = []
        buenos.append(s)
    return buenos


def area(x, y) -> float:
    """Metros cuadrados que encierra una línea cerrada."""
    if len(x) < 4 or x[0] != x[-1] or y[0] != y[-1]:
        return 0.0
    kx = 0.1113 * np.cos(np.radians(y[0] / 1e6))
    a, b = (x - x[0]) * kx, (y - y[0]) * 0.1113
    return abs(float(np.sum(a[:-1] * b[1:] - a[1:] * b[:-1]))) / 2


def reparte(x, y, paso=25.0):
    """Puntos cada pocos metros a lo largo del contorno, para dar con la calle más cercana."""
    if len(x) == 1:
        return x, y
    d = metros(x[:-1] * 1.0, y[:-1] * 1.0, x[1:] * 1.0, y[1:] * 1.0)
    s = np.r_[0, np.cumsum(d)]
    if s[-1] < 1:
        return x[:1], y[:1]
    donde = np.linspace(0, s[-1], max(5, int(s[-1] / paso) + 1))[:-1]
    return np.round(np.interp(donde, s, x)).astype(np.int64), np.round(np.interp(donde, s, y)).astype(np.int64)


def estaciones(sitios, bocas, radio=300.0):
    """A una estación de metro se llega por sus bocas, no por el punto que la marca."""
    est = [s for s in sitios if s.tipo == "tren"]
    if not est or not bocas:
        return
    cx = np.array([s.x.mean() for s in est])
    cy = np.array([s.y.mean() for s in est])
    metro = np.array([s.metro for s in est])
    suyas: dict[int, list] = {}
    for x, y in bocas:
        d = metros(cx, cy, float(x), float(y)) + np.where(metro, 0, 60)
        i = int(d.argmin())
        if d[i] < radio:
            # Un intercambiador tiene un punto por línea o empresa con el mismo nombre.
            n = llano(est[i].nombre)
            for j in np.flatnonzero(d < radio):
                if j == i or (n and llano(est[j].nombre) == n):
                    suyas.setdefault(int(j), []).append((x, y))
    for i, b in suyas.items():
        est[i].x = np.array([p[0] for p in b])
        est[i].y = np.array([p[1] for p in b])


def sin_repetir(sitios):
    """Une el mismo sitio apuntado dos veces: como punto y como edificio, o en las dos aceras."""
    orden = sorted(sitios, key=lambda s: (s.tipo, not s.nombre, s.osm[0] == "n", s.osm))
    rejas: dict = {}
    fuera = []
    for s in orden:
        gx, gy = int(s.x.mean()) // 2000, int(s.y.mean()) // 2000
        n = llano(s.nombre)
        gemelo = None
        for i in range(gx - 1, gx + 2):
            for j in range(gy - 1, gy + 2):
                for o, m in rejas.get((s.tipo, i, j), ()):
                    igual = n == m or not n or (s.marca and s.marca == o.marca)
                    lejos = 90 if n and n == m else 60 if igual and n else 25
                    if igual and separados(s, o) < lejos:
                        gemelo = o
                        break
                if gemelo:
                    break
            if gemelo:
                break
        if gemelo is None:
            rejas.setdefault((s.tipo, gx, gy), []).append((s, n))
            fuera.append(s)
        elif s.tipo in ("bus", "tren"):
            # Vale cualquiera de los dos andenes.
            gemelo.x, gemelo.y = np.r_[gemelo.x, s.x], np.r_[gemelo.y, s.y]
    return fuera


def separados(a, b) -> float:
    d = metros(a.x[:, None] * 1.0, a.y[:, None] * 1.0, b.x[None, :] * 1.0, b.y[None, :] * 1.0)
    return float(d.min())
