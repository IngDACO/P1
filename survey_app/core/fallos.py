# -*- coding: utf-8 -*-
"""Los fallos de la hoja que la pantalla DICE (v769). Módulo HOJA: no importa nada de la app.

`hojas` y `timeclock` se importan en círculo (el segundo resuelve el libro; el primero lee), así que el nombre común
del fallo vive aquí. `ui_common.avisa_si_ocupada` recoge los dos con el mismo aviso.
"""
import functools
import logging
import threading

logger = logging.getLogger(__name__)

_CERROJO = threading.Lock()
_SIN_LEER = {}            # {sesión: [hojas que no se pudieron leer en ESTA pasada, en orden]}


class HojaOcupada(Exception):
    """Otra escritura de la app lleva más de `hojas.CERROJO_S` s con esa hoja: no se escribe sin saber dónde (v768)."""


class LecturaFallida(HojaOcupada):
    """⚠️ v769 · No se pudo LEER, que no es «no hay filas» (auditoría del 22/12: DAT-03, ACC-02).

    Hasta v768 una lectura que fallaba (un 429, un 5xx, la red) se devolvía como una hoja VACÍA y se guardaba así 120 s
    en la caché de cada módulo. Con ese falso vacío se decidía: la nómina se generaba dos veces, las vacaciones no se
    pagaban, una ausencia borraba el resto de la semana en el tablero, y si la hoja era «Groups» la empresa entera pasaba
    al libro maestro. Una excepción no se guarda en caché, y quien decide algo se para."""


def texto_lectura() -> str:
    from core.i18n import t
    return t("The data could not be read right now — this is usually a temporary limit. Try again in a minute.")


# ── Lo que la pantalla NO pudo leer ──────────────────────────────────────────────────────────────────────────────
# ⚠️ v769 · INI-07: muchas pantallas envuelven lo secundario en un `except` para no caerse (la campana, un recuento del
# Home…), y con eso un fallo de lectura salía como «0», «Nothing needs you right now» o «All clear». El que falla se
# apunta AQUÍ, en el lector, y la shell lo dice arriba de la página (`home_ui.aviso_sin_leer`) aunque nadie más lo diga.
def _sesion() -> str:
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx
        c = get_script_run_ctx(suppress_warning=True)
        return c.session_id if c else ""
    except Exception:
        return ""


def empezar_pasada() -> None:
    with _CERROJO:
        _SIN_LEER.pop(_sesion(), None)


def anotar(hoja) -> None:
    s = _sesion()
    if not s:                              # un script sin pantalla: lo dice su registro
        return
    with _CERROJO:
        lista = _SIN_LEER.setdefault(s, [])
        if str(hoja) not in lista:
            lista.append(str(hoja))
        while len(_SIN_LEER) > 200:        # sesiones que ya no existen
            _SIN_LEER.pop(next(iter(_SIN_LEER)))


def sin_leer() -> list:
    with _CERROJO:
        return list(_SIN_LEER.get(_sesion(), []))


def si_no_se_lee(respuesta):
    """Decorador para una función que CONTESTA con un error en vez de lanzarlo: `respuesta(texto)` es lo que devuelve."""
    def deco(fn):
        @functools.wraps(fn)
        def envuelta(*a, **k):
            try:
                return fn(*a, **k)
            except LecturaFallida as e:
                return respuesta(str(e))
        return envuelta
    return deco


def tras_guardar(fn, *a, por_defecto=None, **k):
    """Una lectura que solo ADORNA lo que YA se guardó (el nombre para el aviso, a quién avisar, el total recalculado).

    ⚠️ v769 · Desde que un fallo de lectura se lanza, uno justo DESPUÉS de escribir sacaba «could not be read, try again»
    con lo escrito ya en la hoja: la persona lo repetía y salían dos (dos facturas, dos actividades). Aquí se apunta y se
    sigue. No sirve para una lectura que DECIDE algo: esa va antes de escribir."""
    try:
        return fn(*a, **k)
    except LecturaFallida as e:
        logger.warning("tras guardar: %s: %s", getattr(fn, "__name__", fn), e)
        return por_defecto
