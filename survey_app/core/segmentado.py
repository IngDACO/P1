# -*- coding: utf-8 -*-
"""Los controles segmentados (`st.radio` con clave `cpxseg_*`) en filas REPARTIDAS cuando no caben (v760).

Visto al medir v759: a 375 px las pestañas de la obra partían «To-do» a una segunda línea, y medidos los 13
segmentados de producción (más los del campo y la ficha de Workers en una mini-app con el tema real) se partían
SEIS, siempre dejando una o dos opciones sueltas abajo. Decisión del usuario (21/12, maqueta en
`C:\\CopeX\\diseno\\segmentado_movil`): las filas repartidas, no una fila que se desliza.

- En el teléfono (≤ 640 px) el CSS del kit (`theme.py`) les da 8 px de relleno y 44 de alto; con eso las pestañas de
  la obra caben en una línea (328 px de 353).
- Si aun así no caben, van en filas IGUALES (6 → 3 + 3, 4 → 2 + 2, 7 → 4 + 3, 5 → 3 + 2) por el ancho del hueco de
  CADA control (`@container`, como la barra de dinero de v759): también en el escritorio con el menú abierto.
- El ancho de una línea sale de SUS textos: `ancho_texto` suma el ancho de cada carácter de «Source Sans» a 14 px
  (normal y negrita, medidos en el navegador con `measureText`) y 14 px por icono de Material. Comparado con lo que
  pinta el navegador en 36 textos reales (verif_v760): nunca por debajo, y como mucho 1,4 px por encima.

Se instala desde `botones.instalar()` envolviendo `radio` (como `dataframe` o `chat_input`): ninguna de las 21
llamadas cambia. La regla va en un `st.html` de solo estilo, que Streamlit manda al contenedor de eventos y no ocupa
sitio. Sin clave `cpxseg_*`, sin `horizontal=True` o si algo falla, el control se pinta igual y el CSS del kit llena
cada fila (sin repartir): nunca peor que antes.
⚠️ Un segmentado NO va dentro de un `st.container(horizontal=True)`: el bloque toma todo el ancho (verif_v760).
"""
import functools
import logging
import math
import re

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

logger = logging.getLogger(__name__)

PREFIJO = "cpxseg_"
ICONO_PX = 14.0           # una ligadura de Material Symbols a 14 px (medido)
RELLENO_PX = 14           # a cada lado de una opción (theme.py)
RELLENO_MOVIL_PX = 8      # en el teléfono
MOVIL_MAX_PX = 640        # el mismo corte que app.py y theme.py
HOLGURA_PX = 2            # para UNA línea: la estimación y el navegador difieren como mucho 1,4 px (medido)
# En las celdas no hay holgura: la estimación NUNCA se quedó corta (36 textos medidos) y con 2 px más, a 320 px,
# las 7 de Quotes iban 3 + 3 + 1 con «Accepted» (73 px) cabiendo en celdas de 73,25 (medido en v760).
_DESCONOCIDO_PX = 8.0     # un carácter que no está en la tabla
_ANCHO_PX = 18.0          # un emoji o un carácter ancho
_MARCA = "_copex_segmentado"

# «Source Sans» a 14 px: ancho de cada carácter, NORMAL (medido con `measureText` en el navegador, 21/12/2026)
_NORMAL = {
    '0': 6.96, '1': 6.96, '2': 6.96, '3': 6.96, '4': 6.96, '5': 6.96, '6': 6.96, '7': 6.96, '8': 6.96, '9': 6.96,
    ' ': 2.8, '!': 4.05, '"': 5.96, '#': 6.96, '$': 6.96, '%': 11.54, '&': 8.53, "'": 3.49, '(': 4.24, ')': 4.24,
    '*': 5.85, '+': 6.96, ',': 3.49, '-': 4.35, '.': 3.49, '/': 4.9, ':': 3.49, ';': 3.49, '<': 6.96, '=': 6.96,
    '>': 6.96, '?': 5.95, '@': 11.86, 'A': 7.6, 'B': 8.23, 'C': 7.99, 'D': 8.61, 'E': 7.38, 'F': 6.92, 'G': 8.64,
    'H': 9.13, 'I': 3.68, 'J': 6.71, 'K': 8.11, 'L': 6.8, 'M': 10.18, 'N': 9.06, 'O': 9.3, 'P': 7.92, 'Q': 9.3,
    'R': 7.97, 'S': 7.48, 'T': 7.5, 'U': 9.03, 'V': 7.21, 'W': 11, 'X': 7.18, 'Y': 6.66, 'Z': 7.55, '[': 4.24,
    '\\': 4.9, ']': 4.24, '^': 6.96, '_': 7, '`': 7.59, 'a': 7.06, 'b': 7.74, 'c': 6.38, 'd': 7.77, 'e': 6.94,
    'f': 4.09, 'g': 7.06, 'h': 7.62, 'i': 3.46, 'j': 3.46, 'k': 6.93, 'l': 3.57, 'm': 11.61, 'n': 7.66, 'o': 7.59,
    'p': 7.77, 'q': 7.77, 'r': 4.86, 's': 5.87, 't': 4.73, 'u': 7.62, 'v': 6.54, 'w': 10.07, 'x': 6.24, 'y': 6.54,
    'z': 5.95, '{': 4.24, '|': 3.37, '}': 4.24, '~': 6.96, '·': 3.49, '—': 11.2, '–': 6.72, '’': 3.49, 'é': 6.94,
    'á': 7.06, 'í': 3.46, 'ó': 7.59, 'ú': 7.62, 'ñ': 7.66, 'Á': 7.6, 'É': 7.38, 'Í': 3.68, 'Ó': 9.3, 'Ú': 9.03,
    'Ñ': 9.06,
}
# … y en NEGRITA (700), la de la opción elegida
_NEGRITA = {
    '0': 7.39, '1': 7.39, '2': 7.39, '3': 7.39, '4': 7.39, '5': 7.39, '6': 7.39, '7': 7.39, '8': 7.39, '9': 7.39,
    ' ': 2.8, '!': 4.76, '"': 7.52, '#': 7.39, '$': 7.39, '%': 12, '&': 9.34, "'": 4.2, '(': 4.82, ')': 4.82,
    '*': 6.4, '+': 7.39, ',': 4.2, '-': 4.65, '.': 4.2, '/': 4.75, ':': 4.2, ';': 4.2, '<': 7.39, '=': 7.39,
    '>': 7.39, '?': 6.48, '@': 12.63, 'A': 8.02, 'B': 8.47, 'C': 8.15, 'D': 8.89, 'E': 7.67, 'F': 7.34, 'G': 8.93,
    'H': 9.44, 'I': 4.21, 'J': 7.13, 'K': 8.6, 'L': 7.25, 'M': 10.67, 'N': 9.31, 'O': 9.58, 'P': 8.34, 'Q': 9.58,
    'R': 8.58, 'S': 7.78, 'T': 7.78, 'U': 9.31, 'V': 7.78, 'W': 11.38, 'X': 7.94, 'Y': 7.35, 'Z': 7.57, '[': 4.82,
    '\\': 4.75, ']': 4.82, '^': 7.39, '_': 7, '`': 7.77, 'a': 7.38, 'b': 8.02, 'c': 6.55, 'd': 8.02, 'e': 7.25,
    'f': 4.77, 'g': 7.48, 'h': 7.99, 'i': 3.88, 'j': 3.89, 'k': 7.67, 'l': 4, 'm': 12, 'n': 8.01, 'o': 7.77,
    'p': 8.02, 'q': 8.02, 'r': 5.57, 's': 6.2, 't': 5.36, 'u': 7.95, 'v': 7.32, 'w': 10.86, 'x': 7.2, 'y': 7.29,
    'z': 6.44, '{': 4.82, '|': 3.75, '}': 4.82, '~': 7.39, '·': 4.2, '—': 11.2, '–': 6.72, '’': 4.2, 'é': 7.25,
    'á': 7.38, 'í': 3.88, 'ó': 7.77, 'ú': 7.95, 'ñ': 8.01, 'Á': 8.02, 'É': 7.67, 'Í': 4.21, 'Ó': 9.58, 'Ú': 9.31,
    'Ñ': 9.31,
}

_RE_ICONO = re.compile(r":material/[a-z0-9_]+:")
_RE_COLOR = re.compile(r":[a-z]+(?:-background)?\[([^\]]*)\]")


def ancho_texto(etiqueta, negrita=False) -> float:
    """Lo que mide (px) el texto de una opción: sus caracteres + 14 por icono. Sin relleno."""
    s = str(etiqueta or "")
    s = _RE_COLOR.sub(lambda m: m.group(1), s)          # `:red[:material/x:]` → `:material/x:`
    iconos = len(_RE_ICONO.findall(s))
    s = _RE_ICONO.sub("", s).replace("**", "").replace("\\", "")
    tabla = _NEGRITA if negrita else _NORMAL
    total = iconos * ICONO_PX
    for c in s:
        if c in tabla:
            total += tabla[c]
        else:
            total += _ANCHO_PX if ord(c) >= 0x2E80 else _DESCONOCIDO_PX
    return total


def clase(clave: str) -> str:
    """La clase que el navegador da al bloque de un control con clave (Streamlit 1.67: `st-key-` + la clave con lo
    que no sea letra, cifra, «_» o «-» cambiado por «-»)."""
    return "st-key-" + re.sub(r"[^a-zA-Z0-9_-]", "-", str(clave).strip())


def repartos(etiquetas, relleno=RELLENO_PX) -> list:
    """[(umbral_px, por_fila)]: por debajo de cada umbral, `por_fila` opciones por fila (el último que aplique manda).

    La primera regla es el ancho de UNA línea (las opciones + la negrita de la elegida + 1 px entre ellas + el marco);
    las siguientes, el ancho por debajo del cual `por_fila` celdas iguales ya no alojan la opción más ancha. Cada
    umbral, como mucho el anterior: nunca se apila un control que cabe en una línea.
    """
    n = len(etiquetas)
    if n < 2:
        return []
    norm = [ancho_texto(e) + 2 * relleno for e in etiquetas]
    neg = [ancho_texto(e, True) + 2 * relleno for e in etiquetas]
    extra = max(b - a for a, b in zip(norm, neg))
    mayor = max(neg)
    umbral = sum(norm) + extra + (n - 1) + 2 + HOLGURA_PX
    out, previo = [], n
    for filas in range(2, n + 1):
        k = math.ceil(n / filas)
        if k >= previo:
            continue
        out.append((round(umbral, 2), k))
        previo = k
        if k == 1:
            break
        umbral = min(umbral, k * mayor + (k - 1) + 2)
    return out


def css(clave, etiquetas) -> str:
    """Las reglas `@container` de UN control (sin `<style>`), para el teléfono y para lo demás; vacío si no hace falta."""
    rep_m, rep_e = repartos(etiquetas, RELLENO_MOVIL_PX), repartos(etiquetas, RELLENO_PX)
    if not rep_m and not rep_e:
        return ""
    c = clase(clave)
    sel = f".{c}.{c}"                                   # la clase dos veces: gana al CSS del kit
    g = f"{sel} div[role='radiogroup']"

    def _bloque(rep):
        return "".join(f"@container (max-width:{u - 0.02:.2f}px){{{g}{{display:flex!important;width:100%}}"
                       f"{g}>div{{flex:1 1 calc({100 / k:.4f}% - 1px)!important}}}}" for u, k in rep)
    return (f"@media (max-width:{MOVIL_MAX_PX}px){{{_bloque(rep_m)}}}"
            f"@media (min-width:{MOVIL_MAX_PX + 0.02:.2f}px){{{_bloque(rep_e)}}}")


def _opciones(options):
    try:
        from streamlit.dataframe_util import convert_anything_to_list
        return convert_anything_to_list(options)
    except Exception:
        return list(options)


def _envolver(orig):
    @functools.wraps(orig)
    def _radio(self, label, options=(), *args, **kwargs):
        key = kwargs.get("key", args[2] if len(args) > 2 else None)
        if isinstance(key, str) and key.startswith(PREFIJO) and kwargs.get("horizontal"):
            # un iterador se consume al leerlo: Streamlit recibe la lista ya leída
            ops = _opciones(options)
            try:
                ff = kwargs.get("format_func", args[1] if len(args) > 1 else str) or str
                regla = css(key, [str(ff(o)) for o in ops])
                if regla:
                    st.html(f"<style>{regla}</style>")
            except Exception as e:                      # el control se pinta igual, sin repartir
                logger.warning("segmentado: sin reparto para %s: %s", key, e)
            return orig(self, label, ops, *args, **kwargs)
        return orig(self, label, options, *args, **kwargs)
    setattr(_radio, _MARCA, True)
    return _radio


def instalar() -> bool:
    """Envuelve `radio` (idempotente) y vuelve a ligar `st.radio` al principal. True si quedó puesto."""
    orig = getattr(DeltaGenerator, "radio", None)
    if orig is None:
        return False
    if not getattr(orig, _MARCA, False):
        setattr(DeltaGenerator, "radio", _envolver(orig))
    _p = getattr(getattr(st, "radio", None), "__self__", None)
    if isinstance(_p, DeltaGenerator):
        st.radio = getattr(_p, "radio")
    return True
