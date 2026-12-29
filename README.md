# A un paseo

**Qué hay a quince minutos andando de una casa.** Escribes una dirección y ves cuánto se tarda a pie en llegar al supermercado, la farmacia, el colegio, el parque o el metro. Si dudas entre dos pisos, los comparas. Sirve para cualquier dirección de España.

**[Abrir la web](https://rubenx1303.github.io/a-un-paseo/)**

![La portada](docs/img/portada.png)

## Qué resuelve

Cuando buscas piso, el anuncio dice «cerca de todo». Un mapa normal te da la ruta hasta un sitio, pero no te dice de una vez todo lo que tienes a mano ni si el otro piso gana.

Aquí sale una lista con dieciocho cosas, de la compra al transporte, con las tres más cercanas de cada una y los minutos que se tarda. Al pinchar en una se marcan todas en el mapa. Con dos direcciones salen dos columnas, y en cada línea se resalta la que gana.

![Dos direcciones comparadas](docs/img/comparar.png)

## Los datos

| | |
|---|---|
| Calles y caminos por los que se puede andar | Más de 1,7 millones de km |
| Sitios | Más de 400.000 |
| Territorio | Toda España: península, Baleares, Canarias, Ceuta y Melilla |
| Fecha del mapa | La de la última semana. La web la enseña al pie |
| Lo que baja el navegador en cada consulta | Entre 100 y 700 KB |

## Cómo funciona

```mermaid
flowchart LR
    A[Mapa de España<br/>OpenStreetMap] --> B[Calles por las que<br/>se puede andar]
    A --> C[Sitios de<br/>18 clases]
    B --> D[(Casillas de<br/>unos 2 km)]
    C --> D
    D --> E{¿Pasa las<br/>comprobaciones?}
    E -->|sí| F[Web]
    E -->|no| G[Se avisa y la web<br/>se queda como estaba]
    F --> H[El navegador baja solo<br/>las casillas de alrededor<br/>y calcula los caminos]
```

No hay servidor ni base de datos. España entera ocupa unos 240 MB repartidos en ficheros que nadie baja enteros: el navegador pide solo el trozo que rodea la casa y busca allí mismo el camino más corto a cada sitio.

Una acción de GitHub lo rehace todo cada lunes: baja el mapa, saca calles y sitios, comprueba el resultado y publica.

| Módulo | Qué hace |
|---|---|
| `red.py` | Saca las calles, decide por dónde se puede andar y las parte en los cruces |
| `sitios.py` | Decide qué es cada sitio y quita repetidos |
| `provincias.py` | Compara las farmacias del mapa con las que hay en cada provincia |
| `mosaico.py` | Parte España en casillas y las comprime |
| `municipios.py` | Hace la lista de municipios, con sus nombres en cada lengua |
| `web/calculo.js` | Monta la red alrededor de la casa y calcula los minutos |
| `web/direcciones.js` | Encuentra la dirección escrita |

## Cuánto te puedes fiar

- **Los minutos.** Comparados con [Valhalla](https://github.com/valhalla/valhalla), otro calculador de rutas a pie, en 3.290 recorridos de 329 municipios de Baleares, Canarias y La Rioja, la diferencia típica es de un metro. En 97 de cada 100 no llega a un minuto. Los dos usan el mismo mapa, así que esto prueba el cálculo, no que el mapa esté completo.
- **Los sitios.** OpenStreetMap lo hacen voluntarios y no está completo. Por eso la web dice, para cada provincia, cuántas farmacias tiene el mapa y cuántas hay de verdad: es lo único que se puede contrastar en toda España. En total son unas 18.200 de 22.273.
- **Una prueba a fondo.** En la Comunidad de Madrid se comparó con el registro oficial de farmacias desde 6.000 puntos. La web acierta si hay una farmacia a quince minutos en 96 de cada 100, y da el mismo tiempo, minuto arriba o abajo, en 82. Cuando falla, casi siempre es porque la pone más lejos de lo que está.
- **En los pueblos, menos.** En Castilla y León hay 755 pueblos con farmacia según el registro de la Junta. Desde el centro del pueblo, la web la encuentra en 67 de cada 100.
- **Lo que está mal etiquetado.** Un mismo tipo de sitio puede estar puesto en el mapa de muchas maneras: hay parques apuntados como jardín y centros de salud que solo llevan el nombre. Las reglas de `sitios.py` recogen los casos que no dejan duda. Los parques sin nombre de menos de media hectárea no se cuentan, porque casi siempre son trozos de césped.
- **Lo que no cuenta.** Ni las cuestas ni la espera en los semáforos.

Antes de decidir por un colegio, un centro de salud o una farmacia, compruébalo.

## Privacidad

La dirección que escribes se consulta en CartoCiudad, el buscador público del Instituto Geográfico Nacional, para saber dónde está. Los tiempos se calculan en tu navegador y la web no guarda nada. Si prefieres no escribirla, puedes pinchar en el mapa.

## Ejecutarlo en tu ordenador

Hacen falta [uv](https://docs.astral.sh/uv/) y Node. Con una sola provincia va en un minuto:

```bash
git clone https://github.com/rubenx1303/a-un-paseo
cd a-un-paseo
curl -L -o rioja.osm.pbf https://download.geofabrik.de/europe/spain/la-rioja-latest.osm.pbf
PYTHONPATH=src uv run python -m paseo web/datos rioja.osm.pbf
npx serve web
```

El ejemplo de la portada es de Madrid, así que con otra provincia saldrá vacío hasta que busques una dirección. Para toda España hacen falta unos 8 GB de memoria y unos diez minutos.

Pruebas, con un pueblo inventado y sin internet:

```bash
uv run pytest
```

## Fuentes y licencias

- Calles y sitios: © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright), licencia ODbL. Los datos que genera este proyecto llevan esa misma licencia. Descarga de [Geofabrik](https://download.geofabrik.de/).
- Direcciones: [CartoCiudad](https://www.cartociudad.es/), CC-BY 4.0 scne.es.
- Municipios: padrón a 1 de enero de 2026 del [INE](https://www.ine.es/); nombres en castellano de Wikidata.
- Farmacias por provincia: Consejo General de Colegios Farmacéuticos, informe de 2025.
- Letra: [Overpass](https://github.com/RedHatOfficial/Overpass), licencia SIL OFL 1.1.
