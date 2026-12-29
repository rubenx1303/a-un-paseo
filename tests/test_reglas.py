import numpy as np
import pytest

from paseo import mosaico, provincias, red, rejilla, sitios


@pytest.mark.parametrize("e, pasa", [
    ({"highway": "residential"}, True),
    ({"highway": "motorway"}, False),
    ({"highway": "motorway", "foot": "yes"}, False),
    ({"highway": "trunk"}, False),
    ({"highway": "trunk", "sidewalk": "both"}, True),
    ({"highway": "trunk", "maxspeed": "50"}, True),
    ({"highway": "trunk", "maxspeed": "30"}, True),
    ({"highway": "trunk", "maxspeed": "90"}, False),
    ({"highway": "trunk", "maxspeed": "50", "sidewalk": "no"}, False),
    ({"highway": "trunk", "maxspeed": "50", "tunnel": "yes"}, False),
    ({"highway": "trunk", "maxspeed": "50", "motorroad": "yes"}, False),
    ({"highway": "trunk", "maxspeed": "50", "foot": "no"}, False),
    ({"highway": "trunk_link", "maxspeed": "50"}, False),
    ({"highway": "cycleway"}, False),
    ({"highway": "cycleway", "foot": "designated"}, True),
    ({"highway": "service", "access": "private"}, False),
    ({"highway": "service", "access": "private", "foot": "yes"}, True),
    ({"highway": "track", "access": "agricultural"}, False),
    ({"highway": "path", "foot": "no"}, False),
    ({"highway": "primary", "motorroad": "yes"}, False),
    ({"highway": "construction"}, False),
    ({"highway": "steps"}, True),
])
def test_por_donde_se_anda(e, pasa):
    assert bool(red.clase(e)) == pasa


@pytest.mark.parametrize("e, tipo", [
    ({"shop": "supermarket"}, "super"),
    ({"amenity": "clinic", "name": "Centro de Salud Las Águilas"}, "salud"),
    ({"amenity": "doctors", "name": "Consultorio Local de Bercianos"}, "salud"),
    ({"amenity": "clinic", "name": "CAP Sant Martí"}, "salud"),
    ({"amenity": "clinic", "name": "Centre d'Atenció Primària Gòtic"}, "salud"),
    ({"healthcare": "centre", "name": "Centro de Saúde de Sar"}, "salud"),
    ({"amenity": "clinic", "name": "Amara Berri Osasun Zentroa"}, "salud"),
    ({"amenity": "doctors", "name": "Consultorio Alanís"}, "salud"),
    ({"amenity": "clinic", "name": "Loiuko Kontsultategia"}, "salud"),
    ({"amenity": "clinic", "name": "Aurizberriko osasun-zentroa"}, "salud"),
    ({"amenity": "doctors", "name": "Dispensari municipal"}, "salud"),
    ({"amenity": "clinic", "name": "Los Bermejales", "operator": "Servicio Andaluz de Salud"}, "salud"),
    ({"amenity": "clinic", "name": "Centro de Especialidades", "operator": "SESCAM"}, None),
    ({"amenity": "clinic", "name": "Centro Médico Adeslas"}, None),
    ({"amenity": "doctors", "name": "Consultorio dental López"}, None),
    ({"amenity": "clinic", "name": "Clínica Dental Sonrisas"}, None),
    ({"amenity": "clinic", "name": "Centro de Salud Dental"}, None),
    ({"amenity": "clinic"}, None),
    ({"amenity": "school", "name": "Autoescuela Rápida"}, None),
    ({"amenity": "school", "access": "private", "name": "Colegio"}, "cole"),
    ({"leisure": "playground", "access": "private"}, None),
    ({"railway": "station", "usage": "tourism"}, None),
    ({"railway": "station", "disused": "yes"}, None),
    ({"railway": "tram_stop"}, "tren"),
    ({"highway": "bus_stop"}, "bus"),
    ({"shop": "clothes"}, None),
    ({"amenity": "school", "name": "Centro de Educación de Personas Adultas"}, None),
    ({"amenity": "school", "name": "Escuela de Esquí"}, None),
    ({"amenity": "school", "name": "Colegio Inglés"}, "cole"),
    ({"amenity": "school", "name": "C.R.A. La Cepa - Cosuenda"}, "cole"),
    ({"amenity": "school", "name": "Colegio de Adultos"}, None),
    ({"amenity": "kindergarten", "name": "Llar d'infants El Parquet"}, "infantil"),
    ({"amenity": "post_office", "name": "Villaseca de la Sagra"}, "correos"),
    ({"amenity": "school", "name": "IES Universidad Laboral"}, "cole"),
    ({"amenity": "school", "name": "Centro Integrado de Formación Profesional La Flora"}, "cole"),
    ({"amenity": "school", "name": "Escuela Infantil de Zalla"}, "infantil"),
    ({"amenity": "kindergarten", "name": "Ludoteca Cucaña"}, None),
    ({"amenity": "kindergarten", "name": "Escuela Infantil El Parque"}, "infantil"),
    ({"amenity": "hospital", "name": "Centro de Salud Levante"}, "salud"),
    ({"amenity": "hospital", "name": "Cruz Roja"}, None),
    ({"amenity": "hospital", "name": "Hospital de la Cruz Roja"}, "hospital"),
    ({"amenity": "hospital", "name": "Clínica Ruber Internacional"}, "hospital"),
    ({"amenity": "library", "name": "Biblioteca de la Facultad de Medicina"}, None),
    ({"amenity": "post_office", "name": "DHL Express"}, None),
    ({"amenity": "post_office"}, "correos"),
    ({"railway": "station", "name": "Antigua Estación de Martos"}, None),
    ({"leisure": "sports_centre", "name": "Campo de Tiro los Faisanes"}, None),
    ({"leisure": "sports_centre", "name": "Piscina Municipal"}, "deporte"),
    ({"leisure": "swimming_pool", "name": "Piscina Municipal"}, "deporte"),
    ({"leisure": "swimming_pool", "name": "Piscina Casa Rural"}, None),
    ({"leisure": "swimming_pool"}, None),
    ({"leisure": "swimming_pool", "name": "Piscina Cubierta", "access": "customers"}, None),
    ({"leisure": "sports_hall", "name": "Polideportivo de Esteiro"}, "deporte"),
    ({"leisure": "sports_hall"}, None),
    ({"leisure": "garden", "name": "Jardines de Sabatini"}, "parque"),
    ({"leisure": "garden", "name": "Jardins de l'Àngel"}, "parque"),
    ({"leisure": "garden", "name": "Rotonda del Reloj"}, None),
    ({"leisure": "garden"}, None),
    ({"leisure": "garden", "name": "Jardín del Visir", "access": "private"}, None),
    ({"amenity": "childcare", "name": "Guardería Municipal"}, "infantil"),
    ({"amenity": "childcare", "name": "Escola Infantil Municipal da Ramallosa"}, "infantil"),
    ({"amenity": "childcare", "name": "Kids Club"}, None),
    ({"amenity": "childcare", "name": "Ludoteca Infantil"}, None),
    ({"leisure": "garden", "name": "Jardins d'Alfàbia", "fee": "yes"}, None),
    ({"healthcare": "yes", "name": "Centro de Salud Los Barreros"}, "salud"),
    ({"amenity": "clinic", "name": "Centro Médico Municipal"}, "salud"),
    ({"amenity": "clinic", "name": "Centro Médico Las Tablas"}, None),
    ({"healthcare": "pharmacy", "name": "Farmacia Nebulosas"}, "farmacia"),
    ({"amenity": "pharmacy", "access": "private", "name": "Farmàcia Tugas"}, "farmacia"),
    ({"amenity": "pharmacy", "access": "private", "name": "Farmacia Militar"}, None),
])
def test_que_es_cada_sitio(e, tipo):
    assert sitios.tipo(e) == tipo


@pytest.mark.parametrize("e, tipo", [
    ({"building": "hospital", "name": "Centro de Salud Daroca"}, "salud"),
    ({"building": "yes", "name": "Centre de Salut Mental Nord"}, None),
    ({"building": "hospital", "name": "Hospital de San Antón"}, None),
    ({"building": "yes", "name": "Biblioteca Municipal"}, "biblio"),
    ({"building": "school", "name": "Escuela Rural de Ponga"}, None),
    ({"building": "school", "name": "CEIP Miguel Hernández"}, "cole"),
    ({"building": "yes", "name": "Biblioteca Municipal", "disused": "yes"}, None),
    ({"building": "yes", "name": "Antigua Biblioteca Municipal"}, None),
    ({"building": "yes", "amenity": "library", "name": "Biblioteca Municipal"}, None),
    ({"landuse": "recreation_ground", "name": "Parque Lineal"}, "parque"),
    ({"landuse": "industrial", "name": "Parque Empresarial de Bobes"}, None),
    ({"landuse": "grass", "name": "Parque Natural"}, None),
    ({"landuse": "grass", "name": "Parque Infantil de Tráfico"}, None),
])
def test_edificios_que_solo_tienen_nombre(e, tipo):
    assert sitios.por_nombre(e) == tipo


def test_metros():
    # Un minuto de arco de meridiano a 40° mide 1.850,7 m, y de paralelo, 1.423,3.
    assert red.metros(-3e6, 40e6, -3e6, 40e6 + 1e6 / 60) == pytest.approx(1850.7, abs=0.5)
    assert red.metros(-3e6, 40e6, -3e6 + 1e6 / 60, 40e6) == pytest.approx(1423.3, abs=0.5)


def test_varint():
    v = [0, 1, 127, 128, 300, 16383, 16384, 2**31]
    b = mosaico.varint(v)
    fuera, i = [], 0
    while i < len(b):
        n = k = 0
        while True:
            n |= (b[i] & 127) << (7 * k)
            k += 1
            i += 1
            if b[i - 1] < 128:
                break
        fuera.append(n)
    assert fuera == v


def test_casilla_ida_y_vuelta():
    for lon, lat in [(-3703790, 40416775), (-17920000, 27640000), (4327000, 39865000), (-9300000, 43900000)]:
        c = int(rejilla.casilla(lon, lat))
        x, y = rejilla.origen(c)
        assert x <= lon < x + rejilla.LADO and y <= lat < y + rejilla.LADO


def test_aligera_no_mueve_las_puntas():
    x = np.array([0, 10, 20, 30, 40, 500], np.int32) - 3000000
    y = np.array([0, 0, 0, 0, 0, 500], np.int32) + 40000000
    r = red.aligera(red.Red(np.array([0, 6]), x, y, np.array([1]), np.array([3]), np.array([0]), [""]))
    assert r.x[0] == x[0] and r.x[-1] == x[-1] and len(r.x) < 6


def test_provincias():
    """Un cuadrado con un hueco: los bordes no hace falta que vengan en orden."""
    def lados(a, b):
        p = [(a, a), (b, a), (b, b), (a, b), (a, a)]
        return [(*p[i], *p[i + 1]) for i in range(4)]

    s = np.array(lados(0, 10) + lados(4, 6)[::-1], np.int64).T
    assert provincias.cerrado(s) and not provincias.cerrado(s[:, 1:])
    assert provincias.dentro(s, [5, 1, 11, 7, -1], [5, 1, 5, 5, 5]).tolist() == [False, True, False, True, False]


def test_farmacias_oficiales():
    assert len(provincias.OFICIAL) == 52
    assert sum(n for _, n in provincias.OFICIAL.values()) == 22273


def test_junta_dos_mapas():
    def una(lon, nombre):
        return red.Red(np.array([0, 2]), np.array([lon, lon + 100]), np.array([40000000, 40000000]), np.array([85]),
                       np.array([3]), np.array([1]), ["", nombre])

    r = red.junta([una(-3000000, "Calle A"), una(-16000000, "Calle B")])
    assert [r.nombres[i] for i in r.nombre] == ["Calle A", "Calle B"]
    assert r.ini.tolist() == [0, 2, 4] and r.x[2] == -16000000
