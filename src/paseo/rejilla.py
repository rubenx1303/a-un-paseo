"""El reparto de España en casillas, para que el navegador baje solo la zona que mira."""

import numpy as np

NADA = -(2**31)
LADO = 25_000  # millonésimas de grado: unos 2,8 km de alto y 2,1 de ancho
OESTE, SUR = -18_500_000, 27_500_000
COLUMNAS, FILAS = 1000, 700
BLOQUE = 20  # casillas de lado de cada fichero


def casilla(x, y):
    """Número de casilla de cada punto."""
    cx = (np.asarray(x, np.int64) - OESTE) // LADO
    cy = (np.asarray(y, np.int64) - SUR) // LADO
    return cy * COLUMNAS + cx


def origen(c):
    """Esquina suroeste de una casilla."""
    return OESTE + int(c) % COLUMNAS * LADO, SUR + int(c) // COLUMNAS * LADO


def bloque(c):
    """El fichero en el que va una casilla, y su sitio dentro."""
    cx, cy = int(c) % COLUMNAS, int(c) // COLUMNAS
    return (cx // BLOQUE, cy // BLOQUE), cy % BLOQUE * BLOQUE + cx % BLOQUE
