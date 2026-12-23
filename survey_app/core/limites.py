# -*- coding: utf-8 -*-
"""El límite de cada celda del Survey y cuándo un valor está FUERA: una sola definición (v775, auditoría del 22/12/2026).

Cinco sitios comparaban por su cuenta (el optimizador, el análisis, el color de la celda, los dibujos y los informes), y no decían
lo mismo: el optimizador contaba el último piso contra su límite con el controlador en el marco (−70 mm) y los resúmenes contra el
normal («1 value out of limit» arriba y «OR · 0 out of limit» debajo, SUR-15), y sin tolerancia un 814,9999999999999 contra 815 era
«fuera» («worst 0.0 mm against a minimum of 815.0 mm», SUR-05).

WR, WL, FR y FL tienen un MÍNIMO; OR y OL, un MÁXIMO. Módulo HOJA."""

COLS = ("WR", "FR", "OR", "WL", "FL", "OL")
MAXIMO = ("OR", "OL")
EPS = 1e-6                # las cuentas van en coma flotante: por debajo de esto, el valor está EN su límite
CONTROLADOR_MM = 70.0     # lo que baja el límite de OR/OL en la última parada, del lado del controlador en el marco


def fuera(v, lim, col) -> bool:
    return v > lim + EPS if col in MAXIMO else v < lim - EPS


def con_controlador(col, i, n, params) -> bool:
    """¿Esa celda (piso `i` de 0 a n−1) lleva el límite reducido del controlador?"""
    p = params or {}
    return bool(p.get("CTRL_IN_FRAME")) and i == n - 1 and col == {"R": "OR", "L": "OL"}.get(str(p.get("CTRL_SIDE", "")))


def efectivo(lim, col, i, n, params) -> float:
    return lim - CONTROLADOR_MM if con_controlador(col, i, n, params) else lim


def resumen_columna(valores, col, lim, params=None, muro=None) -> dict:
    """`{extremo, dif, pisos}` de una columna: el máximo (OR/OL) o el mínimo, lo que más se pasa de SU límite (positivo = fuera) y
    los pisos fuera (1…n). `muro` = (parada, columna) ya librado: no cuenta."""
    n = len(valores)
    dif, pisos = None, []
    for i, v in enumerate(valores):
        if muro and muro == (i + 1, col):
            continue
        e = efectivo(lim, col, i, n, params)
        d = v - e if col in MAXIMO else e - v
        dif = d if dif is None else max(dif, d)
        if fuera(v, e, col):
            pisos.append(i + 1)
    return {"extremo": max(valores) if col in MAXIMO else min(valores), "dif": 0.0 if dif is None else dif, "pisos": pisos}
