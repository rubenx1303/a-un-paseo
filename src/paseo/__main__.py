"""python -m paseo carpeta mapa.osm.pbf [otro.osm.pbf ...]"""

import sys

from .genera import main

if __name__ == "__main__":
    main(*sys.argv[1:])
