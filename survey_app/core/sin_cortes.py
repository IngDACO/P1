# -*- coding: utf-8 -*-
"""Un guardado que empieza, TERMINA; y un segundo toque del mismo botón no lo repite (v770, auditoría del 22/12).

## Qué pasaba

Streamlit para la pasada en marcha en cuanto llega otra cosa: un segundo clic, un componente que se monta, o el móvil que
pierde la conexión (`request_script_stop`). La para en el siguiente PUNTO DE CONTROL, que es cualquier `st.algo` y cualquier
acceso a `st.session_state`, con una excepción que ningún `except Exception` ve. Y la app lee la sesión hasta para saber en
qué libro escribe, así que un guardado de varios pasos se quedaba a medias: la fila del Pre-Start escrita y su alarma de
near miss sin abrir (CAM-01), la certificación emitida sin su factura (COB-02). Con el doble toque, además, la pasada nueva
lleva el mismo clic y empieza ENSEGUIDA, en paralelo con la que se está parando: dos facturas (COB-03), dos obras, dos
recibos.

## Qué se hace

1. Desde la PRIMERA escritura de una pasada (`marcar`, que llaman las capas de abajo: la hoja, Drive, Xero, los avisos),
   esa pasada ya no se corta: llega a su final, o a su `st.rerun()` / `st.stop()`. Una pasada que solo lee se sigue cortando
   como siempre: cambiar de pantalla mientras otra carga es igual de rápido.
2. La pasada que llega mientras otra de la MISMA sesión está escribiendo ESPERA a que acabe (antes de ejecutar nada).
3. Si trae el MISMO botón que se estaba atendiendo, ese clic no cuenta: se dice que ya se estaba guardando.

⚠️ Parchea `ScriptRunner` y `SafeSessionState` (Streamlit va FIJO, `==1.67.0`). Si una versión futura no tiene esas piezas,
`instalar` devuelve False y no toca nada: verif_v770 lo pone en rojo.
"""
import functools
import logging
import threading
import time

logger = logging.getLogger(__name__)

ESPERA_S = 120.0          # lo más que espera una pasada a la que está escribiendo
PEGADO_S = 0.25           # una pasada que empieza así de cerca del final de la otra se pidió MIENTRAS corría
REPETIDO = "_toque_repetido"
_MARCA = "_copex_sin_cortes"
_CERROJO = threading.Lock()
_POR_HILO = {}            # {id del hilo: _Pasada en marcha}
_ULTIMA = {}              # {sesión: la última _Pasada que ESCRIBIÓ (en marcha o ya terminada)}


class _Pasada:
    __slots__ = ("sesion", "hilo", "clics", "escribio", "protegida", "fin", "t_fin")

    def __init__(self, sesion, clics=()):
        self.sesion, self.hilo, self.clics = sesion, threading.current_thread(), frozenset(clics)
        self.escribio = self.protegida = False
        self.fin, self.t_fin = threading.Event(), 0.0


def _sesion() -> str:
    from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx
    c = get_script_run_ctx(suppress_warning=True)
    return c.session_id if c else ""


def marcar() -> None:
    """Esta pasada va a ESCRIBIR: desde aquí no se corta. Fuera de la pasada (otro hilo, un script) no hace nada."""
    p = _POR_HILO.get(threading.get_ident())
    if p is None or p.protegida:
        return
    p.escribio = p.protegida = True
    with _CERROJO:
        _ULTIMA[p.sesion] = p
        for s in [s for s, x in _ULTIMA.items() if x.fin.is_set() and time.monotonic() - x.t_fin > 600]:
            _ULTIMA.pop(s, None)


def soltar() -> None:
    """Lo que había que guardar ya está entero y lo que queda tarda (una lectura con IA): vuelve a poder cortarse. Un segundo
    toque del mismo botón sigue sin repetirlo."""
    p = _POR_HILO.get(threading.get_ident())
    if p is not None:
        p.protegida = False


# ── Las piezas de Streamlit ──────────────────────────────────────────────────────────────────────────────────────
_DISPAROS = ("trigger_value", "string_trigger_value", "chat_input_value", "json_trigger_value")


def _clics(estados) -> set:
    out = set()
    for w in getattr(estados, "widgets", None) or []:
        k = w.WhichOneof("value")
        if k in _DISPAROS and (k != "trigger_value" or w.trigger_value):
            out.add(w.id)
    return out


def _sin(estados, fuera):
    nuevo = type(estados)()
    nuevo.CopyFrom(estados)
    del nuevo.widgets[:]
    nuevo.widgets.extend(w for w in estados.widgets if w.id not in fuera)
    return nuevo


def _antes_de_empezar(estados):
    """Al principio de cada pasada con datos del navegador, antes de los `on_click`: espera a la que escribe y quita el clic
    repetido. Devuelve los estados con que sigue."""
    s, yo = _sesion(), threading.current_thread()
    clics = _clics(estados)
    p = _ULTIMA.get(s) if s else None
    repetidos = set()
    if p is not None:
        t0 = time.monotonic()
        a_la_vez = not p.fin.is_set()
        while p.hilo is not yo and not p.fin.wait(0.05):
            if not p.hilo.is_alive() or time.monotonic() - t0 > ESPERA_S:
                break
        if a_la_vez or time.monotonic() - p.t_fin < PEGADO_S:
            repetidos = clics & p.clics
    if repetidos:
        estados = _sin(estados, repetidos)
        clics -= repetidos
        logger.info("sin_cortes: un segundo toque del mismo botón, mientras se guardaba, no se repite")
    _POR_HILO[threading.get_ident()] = _Pasada(s, clics)
    return estados, bool(repetidos)


def _al_acabar() -> None:
    p = _POR_HILO.pop(threading.get_ident(), None)
    if p is not None:
        p.protegida = False
        p.t_fin = time.monotonic()
        p.fin.set()


def _original(f):
    return getattr(f, "__wrapped__", f) if hasattr(f, _MARCA) else f


def instalar() -> bool:
    import streamlit as st
    try:
        from streamlit.runtime.scriptrunner.script_runner import ScriptRunner
        from streamlit.runtime.state.safe_session_state import SafeSessionState
        cortar, acabar = ScriptRunner._maybe_handle_execution_control_request, ScriptRunner._on_script_finished
        empezar = SafeSessionState.on_script_will_rerun
    except (ImportError, AttributeError) as e:
        logger.error("sin_cortes: esta versión de Streamlit no tiene lo que hace falta: %s", e)
        return False
    # ⚠️ Tras un despliegue sin reiniciar, app.py vuelve a importar los módulos (v536) y ESTE nace otra vez, con otra tabla
    # de pasadas: lo puesto por el anterior se quita y se pone lo de ahora (con lo viejo, `marcar` no protegía nada).
    if getattr(cortar, _MARCA, None) is _POR_HILO:
        return True
    cortar, acabar, empezar = _original(cortar), _original(acabar), _original(empezar)

    @functools.wraps(cortar)
    def _cortar(self):
        p = _POR_HILO.get(threading.get_ident())
        if p is not None and p.protegida and self._is_in_script_thread():
            return None
        return cortar(self)

    @functools.wraps(acabar)
    def _acabar(self, *a, **k):
        try:
            return acabar(self, *a, **k)
        finally:
            _al_acabar()

    @functools.wraps(empezar)
    def _empezar(self, fresh_widget_states, *a, **k):
        repetido = False
        if fresh_widget_states is not None:
            fresh_widget_states, repetido = _antes_de_empezar(fresh_widget_states)
        if repetido:
            self[REPETIDO] = True
        return empezar(self, fresh_widget_states, *a, **k)

    for f in (_cortar, _acabar, _empezar):
        setattr(f, _MARCA, _POR_HILO)
    ScriptRunner._maybe_handle_execution_control_request = _cortar
    ScriptRunner._on_script_finished = _acabar
    SafeSessionState.on_script_will_rerun = _empezar
    # `st.rerun()` y `st.stop()` cortan la pasada por el MISMO punto de control: son su final, se sueltan antes
    for nom in ("rerun", "stop", "switch_page"):
        orig = _original(getattr(st, nom))

        def _final(*a, _orig=orig, **k):
            soltar()
            return _orig(*a, **k)
        functools.update_wrapper(_final, orig)
        setattr(_final, _MARCA, _POR_HILO)
        setattr(st, nom, _final)
    return True
