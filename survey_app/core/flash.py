"""Mensajes que SOBREVIVEN a un `st.rerun()`.

⚠️ El problema que resuelve (v365): `st.rerun()` **descarta los deltas del run en
curso**, así que un `st.success(...)` emitido justo antes nunca llega a la pantalla. El
patrón `mensaje → rerun` estaba en **19 sitios** del repo, y en todos la app hacía la
acción y no la confirmaba:

  · el fichaje  → «✅ Clock OUT … Horas trabajadas: 8.0»
  · nóminas     → el aviso de v346 sobre quien no tiene tarifa (¡la razón de ser de
                  esa versión!) y el bloqueo de solape de v364
  · usuarios, clientes, catálogo, cotizaciones, proyectos, planificación, survey

Es el mismo principio que v222 documentó con `components.html`: lo que se emite justo
antes de un rerun se tira. Se descubrió porque, verificando v364 en el navegador, el
mensaje no aparecía **y no era culpa del clic**.

## Cómo se usa
    from core import flash
    flash.exito("Documento subido.")
    st.rerun()                       # el mensaje sobrevive y lo pinta la shell

`mostrar()` se llama UNA vez, en la shell (`home_ui.render_admin_content`) y en el
login, así que sirve a cualquier pantalla sin que cada una tenga que acordarse.

⚠️ **Módulo HOJA**: solo importa streamlit. Nada de `core.*` → no puede haber ciclos,
y cualquier módulo puede usarlo (es lo mismo que se hizo con `num.py` y `tenant.py`).
⚠️ `st.toast` NO necesita esto: es una notificación flotante del navegador y sobrevive
al rerun por su cuenta.
"""
import time

import streamlit as st

from core import sin_cortes

_CLAVE = "_flash_cola"
_TIPOS = ("success", "warning", "error", "info")
# v560 · lo ya pintado se REPITE en las pasadas que lleguen enseguida (ver `mostrar`).
_VISTOS = "_flash_vistos"
_GRACIA_S = 2.5
# v603 · el bloque donde se pintan (lo busca la subida de la shell) y la marca de «nuevo»
BLOQUE = "cpx_flash"
NUEVO = "_flash_recien"   # ⚠️ sin «_nuevo»: casaría con «lo abierto» de la shell (v603)
# v734 · la ranura de DENTRO alterna «_a»/«_b» con cada aviso nuevo (ver `mostrar`)
_PAR = "_flash_par"


def poner(tipo: str, texto: str) -> None:
    """Encola un mensaje para pintarlo DESPUÉS del rerun."""
    if not texto:
        return
    if tipo not in _TIPOS:
        tipo = "info"
    # ⚠️ Se acumulan en LISTA: una acción puede dejar varios (crear nóminas deja el
    # «N creadas» + el aviso de sin-tarifa + el de solape). Con una sola ranura, los
    # dos últimos se perderían igual que antes.
    st.session_state.setdefault(_CLAVE, []).append((tipo, str(texto)))


def exito(texto: str) -> None:
    poner("success", texto)


def aviso(texto: str) -> None:
    poner("warning", texto)


def error(texto: str) -> None:
    poner("error", texto)


def info(texto: str) -> None:
    poner("info", texto)


def mostrar() -> int:
    """Pinta y VACÍA la cola. Devuelve cuántos mensajes se pintaron.

    ⚠️ Se vacía siempre, aunque falle el pintado: una cola que no se limpia dejaría el
    mensaje pegado en todas las pantallas siguientes.

    ⚠️ v560 · y lo recién pintado se REPITE en las pasadas que lleguen en los
    `_GRACIA_S` segundos siguientes, si no hay mensajes nuevos. Un componente que se
    monta (la firma `st_canvas` del Pre-Start, un mapa) manda su valor y RELANZA la
    página ~100 ms después: esa pasada encontraba la cola vacía y el aviso desaparecía
    sin que se llegara a leer (visto en producción: cerrar la jornada estando en
    Pre-Start enseñaba «Clock OUT…» un instante). Pasado el margen, se olvida.

    ⚠️ v734 · El bloque se emite SIEMPRE, vacío si no hay aviso (el CSS de `theme` lo oculta):
    Streamlit coloca cada elemento por su POSICIÓN, y un bloque que solo existía en la pasada
    con aviso desplazaba una posición todo lo que venía detrás. En el cambio, la página se
    encogía un instante y la vista saltaba (medido en producción a 375 px: de 1142 a 970 y a
    806 al tocar «Save the renewed one», y a 0 al resolver una alarma desde el Home; en una
    mini-app, el botón tocado de 300 a 593 px; con el bloque fijo, 0 px).
    ⚠️ …y con el bloque fijo, Streamlit REUSA sus nodos de una pasada a otra: el desvanecido
    de 9 s (una animación CSS) no volvía a empezar y el segundo aviso salía ya invisible
    (medido: el mismo nodo en los dos avisos). Cada aviso nuevo va en una ranura `_a`/`_b`
    alterna, y el CSS cambia el nombre de la animación con ella: un nombre nuevo la reinicia.
    La repetición de v560 conserva la suya (es el mismo aviso).
    """
    cola = st.session_state.pop(_CLAVE, None) or []
    # v770 · un segundo toque del mismo botón mientras se guardaba: no se repitió. Se dice si nadie dice otra cosa (lo
    # normal es que el primero haya dejado su aviso).
    if st.session_state.pop(sin_cortes.REPETIDO, False) and not cola:
        from core.i18n import t
        cola = [("info", t(":material/info: It was already being saved: the second tap did nothing."))]
    ahora = time.monotonic()
    # ⚠️ v603 · ¿hay aviso NUEVO? (no la repetición de v560): la shell, al acabar la pasada,
    # sube a él si quedó por encima de la pantalla — al actuar al final de una página larga,
    # «1 project linked.» se pintaba arriba, a -488 px, y nadie lo veía.
    st.session_state[NUEVO] = bool(cola)
    if cola:
        st.session_state[_VISTOS] = (list(cola), ahora)
        st.session_state[_PAR] = not st.session_state.get(_PAR, False)
    else:
        _prev = st.session_state.get(_VISTOS)
        if _prev and ahora - _prev[1] <= _GRACIA_S:
            cola = list(_prev[0])
        else:
            st.session_state.pop(_VISTOS, None)
    with st.container(key=BLOQUE):
        if cola:
            with st.container(key=BLOQUE + ("_b" if st.session_state.get(_PAR) else "_a")):
                for tipo, texto in cola:
                    getattr(st, tipo, st.info)(texto)
    return len(cola)
