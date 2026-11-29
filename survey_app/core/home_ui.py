"""
Nueva navegación del ADMIN (v190) — primer pase, "para ver cómo se va viendo".

- Menú lateral de iconos (en el sidebar): Home · Fichaje · Planificación · Proyectos ·
  Finanzas · Inventario · Herramientas · Contactos.
- Barra superior: buscador + campana de alertas (popover).
- HOME real (doble columna): mapa de proyectos en ejecución (izq) + agenda de hoy
  desde el roster (der).
- Los demás apartados son placeholders ("en construcción"); se integrarán uno a uno.

Alcance: SOLO el rol administrador (owner/campo siguen con su navegación actual).
El mapa geocodifica la `Ubicacion` de texto con OpenStreetMap/Nominatim (sin API key,
cacheado). Cuando se valide el look, se decide Google Maps y/o un campo de coordenadas.
"""
import logging
import re
import zlib

from core.i18n import t, etiqueta as _etq, estado as _estado_txt
import streamlit as st
from core import incrustar
import pandas as pd

logger = logging.getLogger(__name__)


# ── Menú lateral (iconos) ────────────────────────────────────────
# v232: iconos Material (profesionales, monocromo, azul COPEX vía CSS) en vez de emoji.
# Las labels son display; la lógica usa la CLAVE, así que cambiarlas es seguro.
_SECCIONES = [
    ("home",          ":material/home: Home"),
    ("fichaje",       ":material/schedule: Timeclock"),
    ("planificacion", ":material/calendar_month: Planning"),
    ("proyectos",     ":material/folder: Projects"),
    ("finanzas",      ":material/payments: Finance"),
    ("inventario",    ":material/inventory_2: Inventory"),
    ("herramientas",  ":material/build: Tools"),
    ("contactos",     ":material/contacts: Contacts"),
    # v472 · al FINAL a proposito: una seccion nueva no le reordena la nav
    # a quien ya la tenia (lo que afirma `verif_v297`, y como entro
    # «ausencias» en v430).
    ("biblioteca",    ":material/menu_book: Library"),
]
_LBL2KEY = {lbl: k for k, lbl in _SECCIONES}


# Sub-pestañas (nivel 2) de cada sección, centralizadas (v229): (clave_de_estado, [labels]).
# Antes estaban repartidas en cada `_seccion_*`; ahora también las usa el sidebar (acordeón).
# v232: cada sub = (id, display). El ID (con emoji) es el IDENTIFICADOR interno — lo usan
# los deep-links (`_ir_a`/`_admin_nav_pending`) y el match en `_seccion_*`, así que NO cambia.
# `display` es lo que se MUESTRA (icono Material). Solo cambia lo visible → cero riesgo.
_SUBSECCIONES = {
    "planificacion": ("adm_plan_sub", [
        ("🎛 Panel", ":material/dashboard: Panel"),
        ("🗺 Ruta del día", ":material/route: Day route"),
        # v430: la bandeja de ausencias vive AQUÍ, junto al tablero que va a modificar
        # — aprobar una escribe en el planificador, así que el sitio natural es este.
        ("🌴 Ausencias", ":material/event_busy: Absences"),
        # v461: las correcciones de fichaje son la misma clase de cosa —alguien
        # pide, el admin aprueba— así que van junto a la otra bandeja en vez de
        # esconderse en Finanzas, donde nadie entra a aprobar nada.
        ("⏱ Correcciones", ":material/schedule_send: Time fixes"),
        ("👷 Usuarios", ":material/badge: Users")]),
    "proyectos": ("adm_proy_sub", [
        ("📊 Proyectos", ":material/format_list_bulleted: Projects"),
        ("🗂 Agrupaciones", ":material/account_tree: Groupings"),
        # v423: sección PROPIA para las localizaciones internas (oficina/almacén/taller).
        # Decisión del usuario frente a mezclarlas en la cartera con un filtro: así la
        # cartera de obras queda limpia y ninguna vista futura tiene que acordarse de
        # excluirlas. ⚠️ El ID conserva el emoji porque ES el identificador que usan los
        # deep-links y el matching de `_seccion_*` (v232); el display es lo único nuevo.
        ("🏢 Localizaciones", ":material/business: Locations")]),
    "finanzas": ("adm_fin_sub", [
        ("📊 Resumen", ":material/insights: Summary"),
        ("💰 Gastos", ":material/receipt_long: Expenses"),
        ("🧾 Facturas", ":material/receipt: Invoices"),
        ("👥 Nóminas", ":material/payments: Payroll"),
        ("⏱ Horas", ":material/schedule: Hours"),
        ("📈 Rentabilidad", ":material/trending_up: Profitability"),
        ("📄 Cotizaciones", ":material/request_quote: Quotes"),
        ("📚 Catálogo", ":material/sell: Catalogue"),
        ("📤 Contable", ":material/sync_alt: Accounting")]),
    "herramientas": ("adm_herr_sub", [
        ("🧰 Inicio", ":material/apps: Home"),
        ("📐 Survey", ":material/architecture: Survey"),
        ("🔩 Plomada", ":material/straighten: Plumb line"),
        ("✂️ Rieles", ":material/content_cut: Rails"),
        ("🛡 Buffers", ":material/shield: Buffers"),
        ("🎗 Belting", ":material/swap_vert: Belting"),
        ("🦺 Pre-Start", ":material/health_and_safety: Pre-Start")]),
}
_SUBKEY = {k: v[0] for k, v in _SUBSECCIONES.items()}   # {seccion: clave_de_estado}


# ── La shell POR ROL (v297) ───────────────────────────────────────
# Hasta v296 esta shell era solo del administrador y propietario/campo seguían con
# la nav vieja de `app.py` (cabecera COPEX + radio horizontal). Para poder retirar
# aquella del todo, la shell pasa a servir a los tres roles.
#
# ⚠️ El rol se resuelve DENTRO (`_rol()`), no se pasa por parámetro: así NINGUNA
# firma cambia (`sidebar_menu()`, `render_admin_content(key, grupo)`, `_sub_header`)
# y el camino del admin queda byte a byte como estaba. Menos superficie, menos riesgo.

# CAMPO: se respeta su nav de siempre (Mis proyectos · Fichaje · Pre-Start · las 5
# técnicas · Mis credenciales · Mis colillas). El Pre-Start va SUELTO, no dentro de
# Herramientas: es seguridad de obra y su acción diaria (regla v154); enterrarlo un
# nivel le costaría un toque cada mañana justo a quien lo usa en el móvil.
_SECCIONES_CAMPO = [
    ("misproyectos", ":material/assignment: My projects"),
    ("fichaje",      ":material/schedule: Timeclock"),
    ("prestart",     ":material/health_and_safety: Pre-Start"),
    ("herramientas", ":material/build: Tools"),
    # v478 · Las tres pantallas «mías» bajo UN nivel (petición del usuario): la nav
    # del campo pasa de 8 a 6, que en un móvil es lo que separa ver el menú entero de
    # tener que buscarlo. ⚠️ v154/v430 las habían dejado sueltas a propósito —«costaría
    # un toque cada mañana a quien lo usa en el móvil»—, y eso sigue siendo cierto SOLO
    # para la acción urgente de ausencias (avisar de una baja), que por eso gana un
    # atajo desde Fichaje. Credenciales y colillas son consulta ocasional: ahí el toque
    # de más no le cuesta nada a nadie.
    ("autogestion",  ":material/account_circle: Self-service"),
    # v472 · igual que arriba: al final, sin mover lo que ya usaba.
    ("biblioteca",   ":material/menu_book: Library"),
]
# Sus Herramientas son las 5 TÉCNICAS: el Pre-Start ya es sección propia, y
# duplicarlo lo dejaría en dos sitios (el patrón de v140 que evitamos).
_SUBSECCIONES_CAMPO = {
    "herramientas": (_SUBSECCIONES["herramientas"][0],
                     [(_i, _d) for _i, _d in _SUBSECCIONES["herramientas"][1]
                      if _i != "🦺 Pre-Start"]),
    # ⚠️ El ID conserva el emoji porque ES el identificador con el que casa el
    # despachador y al que apunta el atajo desde Fichaje (v232); el display es lo
    # único que se traduce. Ausencias va PRIMERA: es la única de las tres con una
    # acción, y las otras dos son consulta.
    "autogestion": ("campo_auto_sub", [
        ("🌴 Ausencias", ":material/event_busy: My absences"),
        ("🎫 Credenciales", ":material/badge: My credentials"),
        ("💰 Colillas", ":material/payments: My payslips"),
        # v691 · D3 del usuario: lo que tiene a su cargo y la ficha de un equipo por su QR
        ("🧰 Equipo", ":material/construction: My equipment")]),
}

# PROPIETARIO (v298): su nav vieja era Administración · Pre-Start · las 5 técnicas
# (sin fichaje — no ficha, decisión de v93). Las 6 pestañas internas de su panel
# pasan a ser sub-secciones de la shell.
_SECCIONES_OWNER = [
    ("administracion", ":material/shield_person: Administration"),
    ("prestart",       ":material/health_and_safety: Pre-Start"),
    ("herramientas",   ":material/build: Tools"),
    ("biblioteca",     ":material/menu_book: Library"),
]
_SUBSECCIONES_OWNER = {
    # ⚠️ La clave de estado es `owner_sec`, LA MISMA del radio viejo, a propósito:
    # hay un deep-link (`survey_ui` al guardar un survey) que escribe
    # `owner_sec = "📁 Proyectos"`. Reutilizarla lo mantiene vivo sin tocarlo.
    "administracion": ("owner_sec", [
        ("🌐 Resumen",   ":material/dashboard: Summary"),
        ("🏢 Grupos",    ":material/business: Groups"),
        ("👥 Usuarios",  ":material/group: Users"),
        ("📁 Proyectos", ":material/folder: Projects"),
        ("🚆 Rieles",    ":material/train: Rails"),
        ("📚 Manuales",  ":material/menu_book: Manuals"),
        # v482 · al FINAL, para no reordenarle el menú a quien ya lo usa (v297).
        ("📈 Cuota",     ":material/speed: API quota")]),
    "herramientas": _SUBSECCIONES_CAMPO["herramientas"],   # las 5 técnicas, sin Pre-Start
}

_SECCIONES_ROL = {
    "administrator": _SECCIONES,
    "field":         _SECCIONES_CAMPO,
    "owner":   _SECCIONES_OWNER,
}
_SUBSECCIONES_ROL = {
    "administrator": _SUBSECCIONES,
    "field":         _SUBSECCIONES_CAMPO,
    "owner":   _SUBSECCIONES_OWNER,
}


def _rol() -> str:
    try:
        return str(st.session_state.get("auth", {}).get("rol", "")).strip().lower()
    except Exception:
        return ""


def _leer_version() -> str:
    import os
    try:
        ruta = os.path.join(os.path.dirname(os.path.dirname(__file__)), "VERSION")
        return open(ruta, encoding="utf-8-sig").read().strip()
    except Exception:
        return ""


# ⚠️ Se lee AL IMPORTAR el módulo, y esto NO es un descuido de caché — es el arreglo.
# Historia: v331 quitó un `@st.cache_data` sin ttl porque el topbar se quedaba
# anunciando una versión vieja. Leerlo fresco en cada run resultó ser PEOR: el
# fichero VERSION vive en disco y se actualiza con el deploy, pero los módulos
# `core.*` ya importados siguen en memoria hasta que el proceso reinicia. O sea que
# la barra anunciaba con toda confianza una versión cuyo código NO se estaba
# ejecutando — medido: la app decía «v333» sirviendo el `theme.py` de v332.
# Leyéndolo al importar, el número cambia exactamente cuando cambia el código que
# corre. Si la barra dice v333, es que se está ejecutando v333.
_VERSION = _leer_version()


def _version() -> str:
    """La versión del CÓDIGO QUE SE ESTÁ EJECUTANDO (ver `_VERSION` arriba)."""
    return _VERSION


# ⚠️ El default de los dos es el del CAMPO (menor privilegio), NO el del admin.
# Desde v299 la shell sirve a TODOS los roles, así que este default decide qué ve
# un `Rol` que no reconozcamos (un typo en la hoja Login, un rol futuro a medio
# añadir). Caer en la nav de gestión sería regalar acceso por un error de dato.
def _secciones():
    return _SECCIONES_ROL.get(_rol(), _SECCIONES_CAMPO)


def _subsecciones():
    return _SUBSECCIONES_ROL.get(_rol(), _SUBSECCIONES_CAMPO)


def _lbl2key():
    return {lbl: k for k, lbl in _secciones()}


def _subkey():
    return {k: v[0] for k, v in _subsecciones().items()}


def _chip_fichaje(grupo):
    """El estado del fichaje en la barra superior, para el campo (v480).

    ⚠️ **No añade lecturas**: `open_sessions` sale de `_cached_records`, cacheado 120 s,
    y es el MISMO dato que ya pinta la pantalla de Fichaje. Importa porque la barra se
    dibuja en todas las pantallas y el techo de la cuenta de servicio es duro (60/min).

    ⚠️ Los tres textos son los MISMOS de la banda de estado de Fichaje, a propósito:
    una sola forma de decir cada estado (v323), y ni una cadena nueva que quedaría sin
    traducir en las otras redes (v441-v452). Miden 71, 150 y 83 px con la fuente real de
    la app y la columna da 173, así que **caben sin recortar** — medido, no supuesto,
    porque un boton que no cabe parte la fila en dos y deshace lo de v479.
    """
    try:
        from core import timeclock
        if not timeclock.is_configured():
            return
        _a = st.session_state.get("auth", {}) or {}
        _ses = timeclock.open_sessions(_a.get("nombre", "") or _a.get("usuario", ""),
                                       grupo, _a.get("usuario", ""))
    except Exception:
        return                                  # la barra nunca puede tumbar la pantalla
    _prj = _ses.get(timeclock.TIPO_PROYECTO)
    _gen = _ses.get(timeclock.TIPO_GENERAL)
    # v621 · Una entrada de otro día abierta no es «estar en una obra»: la barra lleva a cerrarla
    _txt = (t("Entry left open") if timeclock.olvidos(_ses) else t("On a project") if _prj else
            (t("Workday open, no project") if _gen else t("Not clocked in")))
    if st.button(_txt, key="cpxtop_fichaje", width="stretch",
                 help=t(":material/schedule: Time clock")):
        navegar("fichaje")


def navegar(seccion, sub_label=None):
    """Deja pendiente saltar a una sección (y sub-pestaña) del admin. Lo usan los
    elementos ACTIVOS (indicadores del resumen, métricas, pines…). Reejecuta."""
    st.session_state["_admin_nav_pending"] = (seccion, sub_label)
    st.rerun()


def _aplicar_nav_pending():
    """Aplica un salto pendiente ANTES de instanciar los radios (regla v111): se
    escribe la clave del widget antes de crearlo, nunca después."""
    p = st.session_state.pop("_admin_nav_pending", None)
    if not p:
        return
    seccion, sub_label = p if isinstance(p, (tuple, list)) else (p, None)
    lbl = next((l for k, l in _secciones() if k == seccion), None)
    if lbl:
        st.session_state["admin_nav"] = lbl
        st.session_state["_admin_expanded"] = seccion   # v230: desplegar la sección navegada
    _sk = _subkey()
    if sub_label and _sk.get(seccion):
        st.session_state[_sk[seccion]] = sub_label


def _slug(sub_id: str) -> str:
    """ID de sub-pestaña → trozo de URL legible. «📊 Proyectos» → `proyectos`.

    El ID lleva emoji porque ES el identificador interno (v232) y no se puede tocar,
    pero en una URL sería ilegible y frágil de codificar. El slug se deriva, no se
    guarda: si mañana cambia el emoji, el enlace sigue funcionando.
    """
    import unicodedata
    _s = unicodedata.normalize("NFD", str(sub_id or "").lower())
    _s = "".join(c for c in _s if unicodedata.category(c) not in ("Mn", "So", "Cn"))
    return "-".join("".join(ch if ch.isalnum() else " " for ch in _s).split())


def _sub_por_slug(seccion: str, slug: str):
    """El ID de sub-pestaña cuyo slug coincide (o None)."""
    for _id, _d in (_subsecciones().get(seccion) or (None, []))[1]:
        if _slug(_id) == slug:
            return _id
    return None


def _url_a_estado():
    """Al abrir un enlace con estado, saltar a esa pantalla (v337).

    ⚠️ Solo en la PRIMERA pasada de la sesión: después manda la navegación normal,
    o cada rerun te devolvería a donde apuntaba la URL y no podrías moverte.
    ⚠️ Y solo si no hay ya un salto pendiente: los deep-links internos
    (`_admin_nav_pending`) son más específicos y tienen que ganar.
    """
    if st.session_state.get("_url_leida") or st.session_state.get("_admin_nav_pending"):
        st.session_state["_url_leida"] = True
        return
    st.session_state["_url_leida"] = True
    try:
        qp = st.query_params
        sec = qp.get("s")
        if not sec or sec not in {k for k, _l in _secciones()}:
            return
        sub = _sub_por_slug(sec, qp.get("t") or "")
        st.session_state["_admin_nav_pending"] = (sec, sub)
        if qp.get("p"):
            st.session_state["_admin_open_proj"] = str(qp.get("p"))
        # v563 · la agrupación abierta (su panel la busca entre las del grupo: un ID de
        # otra empresa da «Group not found», no la abre).
        if qp.get("g"):
            st.session_state["_admin_open_agr"] = str(qp.get("g"))
        # v564 · la localización abierta (su detalle pasa el cerrojo de `tenant`: una de
        # otra empresa no se abre).
        if qp.get("l"):
            st.session_state["_loc_open"] = str(qp.get("l"))
    except Exception as e:
        logger.warning("home_ui: no se pudo leer el estado de la URL: %s", e)


def _estado_a_url(seccion: str):
    """Refleja en la URL dónde estás, para poder mandar el enlace (v337).

    ⚠️ Solo escribe si CAMBIA. Reescribir los parámetros en cada rerun provoca una
    actualización de URL por pasada, y con ella el riesgo de un bucle.
    ⚠️ NO toca `activo`: es el deep-link del QR de inventario, que tiene su propio
    handler en `app.py` y se limpia solo.
    """
    try:
        qp = st.query_params
        # ⚠️ v338: esto era `st.session_state.get(_subkey().get(seccion) or "")`, y en
        # una sección SIN sub-pestañas (Home, Fichaje, Inventario, Contactos) quedaba
        # `get("")` → excepción, tragada por el `except` de abajo → la URL no se
        # actualizaba **solo en esas cuatro**. Finanzas o Proyectos sí funcionaban, que
        # es lo que despistaba: el fallo se veía intermitente, no roto.
        _sk = (_subkey() or {}).get(seccion)
        sub = st.session_state.get(_sk) if _sk else None
        quiero = {"s": seccion}
        if sub:
            quiero["t"] = _slug(sub)
        # ⚠️ v560 · también la obra PEDIDA (`_prjsel_pending`): «See the full project» del
        # Home y el nombre de obra de Day route la piden así, y la sección la convierte en
        # `_admin_open_proj` DESPUÉS de esto → la URL se quedaba sin `&p=` (visto en v544).
        prj = (st.session_state.get("_prjsel_pending")
               or st.session_state.get("_admin_open_proj"))
        # v563 · `&p=` solo en la lista de obras (en Groupings una obra abierta antes no
        # pinta nada) y `&g=` para la agrupación abierta: recargar o mandar el enlace la
        # perdía (visto en el recorrido de Groupings).
        if prj and seccion == "proyectos" and sub in (None, "📊 Proyectos"):
            quiero["p"] = str(prj)
        agr = st.session_state.get("_admin_open_agr")
        if agr and seccion == "proyectos" and sub == "🗂 Agrupaciones":
            quiero["g"] = str(agr)
        # v564 · `&l=` para la localización abierta (lo mismo que `&g=` en v563)
        loc = st.session_state.get("_loc_open")
        if loc and seccion == "proyectos" and sub == "🏢 Localizaciones":
            quiero["l"] = str(loc)
        if {k: qp.get(k) for k in ("s", "t", "p", "g", "l") if qp.get(k)} == quiero:
            return
        for k in ("s", "t", "p", "g", "l"):
            if k in quiero:
                qp[k] = quiero[k]
            elif qp.get(k) is not None:
                del qp[k]
    except Exception as e:
        logger.warning("home_ui: no se pudo reflejar el estado en la URL: %s", e)


def _donde(cur):
    """Dónde estás: (sección, sub-pestaña). v551 · El Atrás apilaba solo la SECCIÓN, así
    que dentro de una misma sección no había historia: Planning → Panel → Users y «←»
    no volvía al Panel (visto en el recorrido del Panel). La sub-pestaña es el ID
    interno (el mismo que usa `navegar`), y `None` en una sección sin sub-pestañas.
    ⚠️ Se normaliza COMO `_sub_header`: sin estado (o con uno que no existe) es la
    PRIMERA. Sin eso, la primera visita sería «None» y la siguiente pasada «Panel»: un
    falso cambio apilado, y «←» llevaría al mismo sitio (un Atrás que no hace nada)."""
    _par = (_subsecciones() or {}).get(cur)
    if not _par:
        return (cur, None)
    _sk, _subs = _par
    _ids = [_i for _i, _d in _subs]
    sub = st.session_state.get(_sk)
    return (cur, sub if sub in _ids else (_ids[0] if _ids else None))


def _track_history(cur):
    """Apila (sección, sub-pestaña) de la que venimos, para el botón Atrás (v204; con la
    sub-pestaña desde v551). NO apila cuando el cambio fue un 'atrás' (para no rebotar).
    Tope de 20."""
    cur = _donde(cur)
    prev = st.session_state.get("_nav_cur")
    if isinstance(prev, str):
        # ⚠️ Una sesión abierta ANTES de v551 guarda solo la sección: se lee como «esa
        # sección, en la sub-pestaña de ahora» para no apilar un falso cambio al desplegar.
        prev = (prev, cur[1] if prev == cur[0] else None)
    if prev is not None and tuple(prev) != cur:
        if st.session_state.pop("_nav_back", False):
            pass                                   # venimos de un 'atrás'
        else:
            hist = st.session_state.setdefault("_nav_hist", [])
            hist.append(prev)
            del hist[:-20]
    st.session_state["_nav_cur"] = cur


# v563 · lo que una sub-pestaña tiene «abierto» encima de su lista: tocarla en el menú
# estando ya en ella lo cierra (vuelve a la lista).
_ABIERTO_EN_SUB = {("proyectos", "📊 Proyectos"): "_admin_open_proj",
                   ("proyectos", "🗂 Agrupaciones"): "_admin_open_agr",
                   ("proyectos", "🏢 Localizaciones"): "_loc_open",      # v564
                   # v580 · una cotización abierta, o el alta de una nueva
                   ("finanzas", "📄 Cotizaciones"): ("_cot_open", "_cot_nueva"),
                   # v582 · con un artículo abierto, «Catalogue» se quedaba en él
                   ("finanzas", "📚 Catálogo"): "_cat_open"}


# v603 · lo ABIERTO encima de una sección (una ficha o un alta), por convención de nombre:
# `_cli_open`, `_admin_open_proj`, `_fac_nueva`, `_inv_nuevo`… — 14 claves hoy, todas de
# VISTA (ninguna cambia dentro de la misma pantalla). verif_v603 vigila que toda clave
# `_…_open…` de la app siga esta forma.
_RE_ABIERTO = re.compile(r"^_[a-z]+_(open(_[a-z]+)?|nuev[oa])$")


def _vista():
    """Dónde estás DE VERDAD: (sección, sub-pestaña), la búsqueda y lo abierto encima."""
    _ab = tuple(sorted((k, str(v)) for k, v in st.session_state.items()
                       if isinstance(k, str) and _RE_ABIERTO.match(k) and v))
    return (_donde(st.session_state.get("_admin_sec", "")),
            bool(str(st.session_state.get("topbar_search", "") or "").strip()), _ab)


def subir_si_cambia_la_vista():
    """v603 · Al final de la pasada: si CAMBIÓ la vista, la página empieza ARRIBA; si no, y
    hay un aviso nuevo de `flash` por encima de la pantalla, sube a él.

    ⚠️ Streamlit conserva el desplazamiento de la vista anterior (medido en producción: la
    ficha nueva de Contacts ~190 px abajo, en el móvil una ficha abierta 917 px abajo, una
    sección del menú donde estaba la anterior, «1 project linked.» a -488 px). Lo que se pidió
    BAJAR (`_bajar_a`) manda: esa pasada no se sube. La primera pasada de la sesión, tampoco.
    """
    from core import flash as _fl
    _nuevo = st.session_state.pop(_fl.NUEVO, False)
    v = _vista()
    ant = st.session_state.get("_vista_ant")
    st.session_state["_vista_ant"] = v
    if st.session_state.pop("_bajada_pedida", False):
        return
    from core import projects_ui as _PU
    if ant is not None and ant != v:
        _PU._subir_arriba()
        # v667 · y en el móvil se pliega el menú (ciclo 1, H36: se quedaba abierto tapando la pantalla)
        if ant[0] != v[0]:
            _plegar_menu_movil()
    elif _nuevo:
        _PU._subir_arriba(solo_si_aviso_oculto=True)


def _plegar_menu_movil():
    """v667 · Con la pantalla ESTRECHA (< 768 px, donde el menú lateral va encima del contenido), lo
    pliega al cambiar de sección. Ciclo 1 (H36, con clics reales a 375 px): tras tocar «Library» la
    página cambiaba y el menú seguía abierto (x=0, 300 px), y el campo tenía que cerrarlo a mano cada
    vez. Abierto = mide más de 50 px y no está fuera de la pantalla (en el Cloud no lleva aria-expanded,
    medido); se pliega con SU botón. En el escritorio no hace nada."""
    _n = st.session_state.get("_plegar_n", 0) + 1
    st.session_state["_plegar_n"] = _n
    with st.container(key="cpx_plegar"):
        st.markdown("<style>.st-key-cpx_plegar,[data-testid=\"stLayoutWrapper\"]:has(> "
                    ".st-key-cpx_plegar){position:absolute!important;width:1px;"
                    "height:1px;overflow:hidden;opacity:0;pointer-events:none;}"
                    "</style>", unsafe_allow_html=True)
        incrustar.script(
            "<script>/*" + str(_n) + "*/(function(){try{var W=window.parent,D=W.document,n=0;"
            "function ir(){if(W.innerWidth>=768)return;"
            "var a=D.querySelector('[data-testid=\"stApp\"]'),"
            "s=a?a.getAttribute('data-test-script-state'):'notRunning';"
            "if(s==='running'){if(++n<40)setTimeout(ir,100);return;}"
            "var sb=D.querySelector('[data-testid=\"stSidebar\"]');if(!sb)return;"
            "var r=sb.getBoundingClientRect();if(r.width<=50||r.right<=1)return;"
            "var b=sb.querySelector('[data-testid=\"stSidebarCollapseButton\"] button');if(b)b.click();}"
            "setTimeout(ir,150);}catch(e){}})();</script>")


def _foto_abierta() -> bool:
    """v629 · ¿Hay una pieza de Library abierta EN PANTALLA? Fuera de Library puede seguir
    apuntada, pero ahí «←» tiene que hacer lo de siempre: gastaría el toque en algo invisible."""
    return bool(st.session_state.get("_lib_open")
                and st.session_state.get("_admin_sec") == "biblioteca")


def puede_atras() -> bool:
    return bool(st.session_state.get("_nav_hist")) or _foto_abierta()


def ir_atras():
    # ⚠️ v629 · Con una foto abierta, atrás es la lista. Salía de Library a la pantalla anterior (y
    # el gesto de atrás del móvil pasa por este mismo botón, `_mobile_back_trap`).
    if _foto_abierta():
        from core import library_ui
        library_ui._volver()
        st.rerun()
    hist = st.session_state.get("_nav_hist") or []
    if hist:
        st.session_state["_nav_back"] = True       # que _track_history no lo re-apile
        _e = hist.pop()
        # v551 · (sección, sub-pestaña); una entrada de antes de v551 es solo la sección
        _sec, _sub = (_e[0], _e[1]) if isinstance(_e, (tuple, list)) else (_e, None)
        navegar(_sec, _sub)


def sidebar_menu() -> str:
    """Menú lateral de 2 niveles (v229): secciones (nivel 1) y, bajo la ACTIVA, sus
    sub-pestañas (nivel 2) indentadas y clickeables → se va DIRECTO desde el sidebar
    (acordeón: solo la activa despliega sus hijas). Los botones se estilan como ítems de
    menú vía CSS `.st-key-…` (verificado en vivo). Devuelve la clave de la sección activa."""
    _url_a_estado()                            # v337: un enlace compartido abre su pantalla
    _aplicar_nav_pending()                     # aplica saltos de los elementos activos
    _SECS, _SUBS = _secciones(), _subsecciones()
    _cur_lbl = st.session_state.get("admin_nav") or _SECS[0][1]
    # ⚠️ El default cae a la PRIMERA sección DEL ROL, no a "home": el campo no tiene
    # Home, así que un `admin_nav` heredado de otro rol dejaría la shell en blanco.
    _cur = _lbl2key().get(_cur_lbl, _SECS[0][0])
    # v230: sección DESPLEGADA en el sidebar. Puede diferir de la ACTIVA porque
    # "desplegar" ya NO navega (antes tocar la sección abría su 1ª sub-pestaña de una).
    # Por defecto la activa está desplegada; "" = todo plegado.
    _exp = st.session_state.get("_admin_expanded")
    if _exp is None:
        _exp = _cur

    # Botones como ítems de menú + resaltado del activo (sección y sub).
    # ⚠️ Prefijo `navsec_`/`navsub_` (NO `nav_`): `[class*="st-key-nav_"]` también matchearía
    # `st-key-nav_back_btn` (el botón ← del topbar, v205) y lo restylearía.
    _css = ["<style>",
            '[class*="st-key-navsec_"] button,[class*="st-key-navsub_"] button{'
            'border:none!important;background:transparent!important;box-shadow:none!important;'
            'justify-content:flex-start!important;padding:5px 12px!important;min-height:0!important;}',
            # ⚠️ v304: alinear el BOTÓN no basta y por eso el menú salía CENTRADO. El texto
            # vive en `button > div > span > div[stMarkdownContainer] > p`, y ese `div`
            # (234 px) y su `span` son flex con `justify-content:center` → recentraban.
            # Medido en vivo: la sangría del texto era 99 px en vez de los 12 del padding.
            # (El CSS de v229 funcionaba entonces; Streamlit metió después ese `span`.)
            '[class*="st-key-navsec_"] button>div,[class*="st-key-navsec_"] button>div>span,'
            '[class*="st-key-navsub_"] button>div,[class*="st-key-navsub_"] button>div>span{'
            'justify-content:flex-start!important;width:100%!important;}',
            '[class*="st-key-navsec_"] button p,[class*="st-key-navsub_"] button p{'
            'text-align:left!important;width:100%!important;}',
            # Cascada VISIBLE (v304): nivel 1 pegado a la izquierda y en seminegrita;
            # nivel 2 más adentro, más pequeño y más fino → 22 px de sangría entre niveles.
            '[class*="st-key-navsec_"] button{padding-left:8px!important;}',
            '[class*="st-key-navsec_"] button p{font-weight:600!important;}',
            '[class*="st-key-navsub_"] button{padding-left:30px!important;}',
            # ⚠️ El `font-size` estaba en el BOTÓN y NO llegaba al texto: medido, los dos
            # niveles salían a 16 px. Las propiedades de texto van en el `<p>`.
            '[class*="st-key-navsub_"] button p{'
            'font-size:14px!important;font-weight:400!important;}',
            # v232: el ICONO Material (único <span> del <p>) en azul COPEX; el texto, por defecto.
            '[class*="st-key-navsec_"] button p span,[class*="st-key-navsub_"] button p span{'
            'color:#2e6da4!important;}',
            # sección ACTIVA: highlight + azul oscuro (texto e icono).
            # ⚠️ El `font-weight` del activo iba en el BOTÓN y tampoco llegaba al texto
            # (medido: la sección activa salía a 400, igual que las demás). Va en el `<p>`.
            f'.st-key-navsec_{_cur} button{{background:#e8eef6!important;'
            'border-radius:8px!important;}',
            f'.st-key-navsec_{_cur} button p{{font-weight:700!important;color:#1e4e79!important;}}',
            f'.st-key-navsec_{_cur} button p span{{color:#1e4e79!important;}}']
    # La sub activa solo se resalta si la sección activa es además la desplegada.
    if _exp == _cur and _cur in _SUBS:
        _sk, _subs = _SUBS[_cur]
        _cursub = st.session_state.get(_sk) or _subs[0][0]
        _idx_sub = next((_i for _i, (_sid, _d) in enumerate(_subs) if _sid == _cursub), None)
        if _idx_sub is not None:
            _css.append(f'.st-key-navsub_{_cur}_{_idx_sub} button{{'
                        'background:#e8eef6!important;border-radius:8px!important;}'
                        f'.st-key-navsub_{_cur}_{_idx_sub} button p'
                        '{font-weight:600!important;color:#1e4e79!important;}'
                        f'.st-key-navsub_{_cur}_{_idx_sub} button p span'
                        '{color:#1e4e79!important;}')
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)

    st.markdown(t("###### NAVIGATION"))
    for _k, _lbl in _SECS:
        _has = _k in _SUBS
        _open = _has and _k == _exp
        _mark = ("  ▾" if _open else ("  ▸" if _has else ""))
        if st.button(_lbl + _mark, key=f"navsec_{_k}", width="stretch"):
            if _has:
                # v230: SOLO desplegar/plegar; NO navegar → no se carga el contenido de la
                # sub-pestaña hasta que se toca una hija (evita "abrir todo de una vez").
                st.session_state["_admin_expanded"] = ("" if _open else _k)
                st.rerun()
            else:
                st.session_state["_admin_expanded"] = _k    # sin hijas → navega directo
                # v629 · Tocar Library vuelve a su lista (como las sub-pestañas, v563): con una
                # foto abierta, el menú no hacía nada.
                if _k == "biblioteca" and st.session_state.get("_lib_open"):
                    from core import library_ui
                    library_ui._volver()
                navegar(_k)
        if _open:                              # acordeón: solo la DESPLEGADA muestra sus hijas
            _sk, _subs = _SUBS[_k]
            for _i, (_sid, _sdisp) in enumerate(_subs):
                if st.button(_sdisp, key=f"navsub_{_k}_{_i}", width="stretch"):
                    st.session_state["_admin_expanded"] = _k
                    # v563 · tocar la sub-pestaña en la que YA estás vuelve a su lista: con
                    # una obra o una agrupación abierta, el menú no hacía nada y solo se
                    # salía por «← Back» (decisión del usuario, recorrido de Groupings).
                    if _k == _cur and _sid == (st.session_state.get(_sk) or _subs[0][0]):
                        _abierto = _ABIERTO_EN_SUB.get((_k, _sid))
                        # v580 · una sub-pestaña puede tener MÁS de una cosa abierta
                        for _ab in (_abierto if isinstance(_abierto, tuple) else (_abierto,)):
                            if _ab:
                                st.session_state.pop(_ab, None)
                    navegar(_k, _sid)          # navega con el ID interno (deep-links intactos)
    _track_history(_cur)
    _estado_a_url(_cur)     # v337: la URL refleja dónde estás → el enlace se puede mandar
    return _cur


# ── Barra superior (buscador + campana) ──────────────────────────
def _mobile_back_trap():
    """Atrapa el gesto/botón de retroceso del móvil (que CERRABA la app, al ser una sola
    página) y lo redirige al botón '← Atrás' interno (v205). Corre en el iframe del
    componente pero toca `window.parent` (mismo origen: sandbox con allow-same-origin).
    Mantiene una entrada de historial 'trampa' para que el back nunca salga de la app."""
    incrustar.script("<script>(function(){try{var P=window.parent;if(P.__copexBack)return;"
        "P.__copexBack=true;P.history.pushState({c:1},'');"
        "P.addEventListener('popstate',function(){P.history.pushState({c:1},'');"
        "var b=P.document.querySelector('.st-key-nav_back_btn button');"
        "if(b&&!b.disabled){b.click();}});}catch(e){}})();</script>")


def render_topbar(grupo):
    # v201: la cabecera negra de Streamlit + el hueco superior quitaban espacio en la
    # vista del admin. La hacemos transparente (sin ocultarla, para no perder el botón
    # de desplegar el sidebar) y reducimos el padding superior del contenido.
    # v303: el padding era 2.4rem y se veía como una franja en blanco sobre el
    # buscador. Lo que tapaba la cabecera oscura es la regla de al lado
    # (`background:transparent`), no el hueco → 2.4rem → 1rem.
    st.markdown(
        "<style>header[data-testid='stHeader']{background:transparent;}"
        "div.block-container{padding-top:1rem !important;}"
        # ⚠️ v544 · La campana va EN UNA COLUMNA, donde Streamlit 1.64 recorta la etiqueta
        # en una línea: a 846 px la columna da 62 px y «🔔 4» pedía 27 de los 23 que le
        # dejaban 12+12 de relleno → se leía «🔔‥». Con 6+6 cabe (medido en producción).
        ".st-key-cpxtop [data-testid='stPopoverButton']{padding-left:6px !important;"
        "padding-right:6px !important;}"
        # ⚠️ v560 · …pero a 846 px CON EL MENÚ ABIERTO la columna daba 33 px y el «4»
        # tenía 7 de los 27 que pide (medido en producción). La campana lleva un ancho
        # FIJO de 64 px (y «←» 44, el mínimo táctil), sin saltar de línea: cede el
        # buscador. Probado en vivo con un estilo temporal: una fila, «🔔 4» entero.
        "@media (min-width:641px){"
        ".st-key-cpxtop [data-testid='stHorizontalBlock']{flex-wrap:nowrap !important;}"
        ".st-key-cpxtop [data-testid='stColumn']{min-width:0 !important;}"
        ".st-key-cpxtop [data-testid='stColumn']:nth-child(1){flex:0 0 44px !important;"
        "min-width:44px !important;}"
        ".st-key-cpxtop [data-testid='stColumn']:nth-child(4){flex:0 0 64px !important;"
        "min-width:64px !important;}"
        "}"
        # ⚠️ v478 · En un MOVIL, Streamlit apila las columnas: esta barra pasaba de una
        # fila de 44 px a TRES bandas de 112, y el titulo de la pantalla empezaba en
        # y=196 — el 24% del telefono en chrome. Medido con sesion de campo a 375x812.
        # Se fuerza a UNA fila por debajo de 640 px, con suelo de 44 px por boton: sin
        # ese suelo quedaban en 26 px de ancho, bajo el minimo de 36 de v326/v327, y en
        # el movil es donde peor se pulsa.
        "@media (max-width:640px){"
        ".st-key-cpxtop [data-testid='stHorizontalBlock']{flex-wrap:nowrap !important;"
        "align-items:center !important;gap:8px !important;}"
        ".st-key-cpxtop [data-testid='stColumn']{flex:0 0 44px !important;"
        "min-width:44px !important;}"
        ".st-key-cpxtop [data-testid='stColumn']:nth-child(2){flex:1 1 auto !important;"
        "min-width:0 !important;}"
        # v560 · en el móvil la campana tampoco cabía en 44 px («🔔·»): 64.
        ".st-key-cpxtop [data-testid='stColumn']:nth-child(4){flex:0 0 64px !important;"
        "min-width:64px !important;}"
        ".st-key-cpxtop button{width:100% !important;min-width:44px !important;}"
        "}</style>", unsafe_allow_html=True)
    # ⚠️ El contenedor se usa como OBJETO (`_top.columns`), no con `with`: asi los
    # bloques de abajo no hay que reindentarlos, que es la clase de cambio que rompio
    # v120 y v148.
    _top = st.container(key="cpxtop")
    cback, c1, cver, c2 = _top.columns([1, 7, 1.4, 1])
    with cback:
        if st.button("←", key="nav_back_btn", help=t("Go back"),
                     width="stretch", disabled=not puede_atras()):
            ir_atras()
    with c1:
        # v330: el buscador YA busca. Para el CAMPO sigue sin mostrarse: su nav es
        # corta y todo lo suyo cuelga de "Mis proyectos", así que sería ruido.
        # ⚠️ v480: pero entonces esta columna se quedaba VACIA para el campo —197 de los
        # 375 px de la fila sin decir nada, medido en el movil—, y encoger la fila solo
        # la habria hecho mas pequeña. Se LLENA con el dato que esa persona necesita de
        # un vistazo, y activo: su estado de fichaje, que lleva a Fichaje de un toque.
        if _rol() == "field":
            _chip_fichaje(grupo)
        else:
            # ⚠️ Limpiar la caja tras abrir un resultado hay que hacerlo ANTES de
            # instanciar el widget (regla v111): quien lo pide es el clic, que ocurre
            # más abajo en el MISMO run, así que deja la marca y la aplica el
            # siguiente. Escribirla después daría StreamlitAPIException.
            if st.session_state.pop("_search_clear", False):
                st.session_state["topbar_search"] = ""
            # v707 · corto: a 375 px la caja mide 175 y se leía «Search projects, people, as» (busca lo mismo que antes:
            # obras, personas, equipos, facturas…)
            st.text_input(t("Search"), key="topbar_search", label_visibility="collapsed",
                          placeholder=t("Search jobs, people…"))   # v667
    with cver:
        # v297: la versión vivía en la banda azul COPEX de la nav vieja. Esa banda no
        # vuelve (el admin lleva sin ella desde v190 y no se echó en falta), pero la
        # versión sí: se usa a diario para saber qué hay desplegado.
        st.markdown(f"<div style='text-align:right;padding-top:8px;font-size:12px;"
                    f"color:#667080;font-family:monospace'>{_version()}</div>",
                    unsafe_allow_html=True)
    with c2:
        _campana(grupo)
    st.markdown("<hr style='margin:2px 0 14px 0;border:none;border-top:1px solid #e6e9ef;'>",
                unsafe_allow_html=True)
    # v383: el aviso que no se va hasta que se haga. v636: si faltan los dos, primero la charla.
    if not _banda_prestart():
        _banda_falsecar()
    _mobile_back_trap()      # el back del móvil hace lo mismo que el botón '←'


def _banda_prestart():
    """Aviso SIEMPRE VISIBLE mientras falte el Pre-Start de la obra donde fichaste.

    Petición del usuario. El chip del sidebar (v374) se puede perder de vista —el
    sidebar se pliega en el móvil— y el modal se cierra y no vuelve. Esto va en la
    barra superior, se ve desde CUALQUIER sección y no se puede descartar: solo
    desaparece cuando el Pre-Start está hecho, que es justo lo que se pidió.

    ⚠️ 0 llamadas nuevas a Sheets: `open_sessions` y `prestart.hecho_hoy` salen de
    registros ya cacheados que viajan en el lote de v339.
    """
    a = st.session_state.get("auth") or {}
    if str(a.get("rol", "")) not in ("administrator", "field"):
        return                      # el propietario no ficha (v93)
    try:
        from core import timeclock, prestart
        if not timeclock.is_configured():
            return
        ses = timeclock.open_sessions(a.get("nombre") or a.get("usuario", ""),
                                      a.get("grupo", ""), a.get("usuario", ""))
        prj = ses.get(timeclock.TIPO_PROYECTO)
        if not prj or timeclock.olvidos(ses):
            return                  # sin obra fichada HOY no hay Pre-Start que reclamar (v621)
        pid = str(prj.get("proyecto_id", "") or "")
        if not pid:
            return
        # ⚠️ v403: dos motivos distintos para avisar, y antes solo se veía el primero.
        # Si la obra YA tiene Pre-Start hoy pero tú no estás entre los asistentes, el
        # aviso no desaparece: cambia a «fírmalo». Hasta v402, quien fichaba después
        # de la charla no recibía nada y acababa trabajando sin constar en el
        # documento de seguridad.
        _falta = not prestart.hecho_hoy(pid, a.get("grupo", ""))
        _porfirmar = {} if _falta else prestart.pendiente_de_firma(
            pid, a.get("grupo", ""), a.get("nombre") or a.get("usuario", ""))
        if not _falta and not _porfirmar:
            return
    except Exception:
        return                      # nunca estorbar por un fallo del aviso
    # v623 · El nombre va dentro de HTML (un «<» se comería la banda), y los textos, traducibles
    import html as _html
    _nom = _html.escape(str(prj.get("proyecto", "") or t("this job")))
    if not _falta:
        c1, c2 = st.columns([5, 1])
        with c1:
            st.markdown(
                '<div style="background:#fff4e5;border-left:5px solid #e67e22;'
                'border-radius:8px;padding:9px 14px;margin-bottom:10px;">'
                '<span style="font-weight:700;color:#a35b12;font-size:16px;">'
                + "⚠️ " + t("Sign today's Pre-Start") + "</span>"
                + '<span style="color:#7a5b3a;font-size:13px;"> · '
                + t("the talk for <b>{o}</b> is already recorded, but you are not among those "
                    "who signed it.", o=_nom)
                + "</span></div>", unsafe_allow_html=True)
        with c2:
            if st.button(t(":material/draw: Sign"), key="banda_ps_firmar",
                         type="primary", width="stretch"):
                from core.timeclock_ui import _ir_a_prestart
                _ir_a_prestart(pid)
        return True
    c1, c2 = st.columns([5, 1])
    with c1:
        st.markdown(
            '<div style="background:#fff4e5;border-left:5px solid #e67e22;'
            'border-radius:8px;padding:9px 14px;margin-bottom:10px;">'
            # ⚠️ 16px, no 15: la escala tipográfica de v333 tiene 9 pasos y su
            # guardián falla con cualquier tamaño fuera de ellos.
            '<span style="font-weight:700;color:#a35b12;font-size:16px;">'
            + "⚠️ " + t("Today's Pre-Start is missing") + "</span>"
            + '<span style="color:#7a5b3a;font-size:13px;"> · '
            + t("you are clocked in at <b>{o}</b> and nobody has recorded the safety talk today.",
                o=_nom)
            + "</span></div>", unsafe_allow_html=True)
    with c2:
        if st.button(t(":material/health_and_safety: Do it"), key="banda_ps_ir",
                     type="primary", width="stretch"):
            from core.timeclock_ui import _ir_a_prestart
            _ir_a_prestart(pid)
    return True


def _banda_falsecar():
    """La misma banda para el checklist diario del false car (v636), detrás de la del Pre-Start."""
    a = st.session_state.get("auth") or {}
    if str(a.get("rol", "")) not in ("administrator", "field"):
        return
    try:
        from core import falsecar, projects, timeclock
        if not timeclock.is_configured():
            return
        ses = timeclock.open_sessions(a.get("nombre") or a.get("usuario", ""),
                                      a.get("grupo", ""), a.get("usuario", ""))
        prj = ses.get(timeclock.TIPO_PROYECTO)
        if timeclock.olvidos(ses) or not prj:
            return
        pid = str(prj.get("proyecto_id", "") or "")
        if not pid:
            return
        _toca = falsecar.pendiente_hoy(projects.get_project(pid) or {}, a.get("grupo", ""),
                                       a.get("nombre") or a.get("usuario", ""), a.get("usuario", ""))
        if not _toca:
            return
    except Exception:
        return                      # nunca estorbar por un fallo del aviso
    import html as _html
    _obra = _html.escape(str(prj.get("proyecto", "") or t("this job")))
    _firmar = _toca == falsecar.FIRMAR
    _tit = t("Sign today's false car check") if _firmar else t("Today's false car check is missing")
    _txt = (t("the check for <b>{o}</b> is already recorded, but you have not signed it.", o=_obra)
            if _firmar else t("you are clocked in at <b>{o}</b> and nobody has recorded it today.", o=_obra))
    c1, c2 = st.columns([5, 1])
    with c1:
        st.markdown(
            '<div style="background:#fff4e5;border-left:5px solid #e67e22;'
            'border-radius:8px;padding:9px 14px;margin-bottom:10px;">'
            '<span style="font-weight:700;color:#a35b12;font-size:16px;">' + "⚠️ " + _tit + "</span>"
            + '<span style="color:#7a5b3a;font-size:13px;"> · ' + _txt + "</span></div>",
            unsafe_allow_html=True)
    with c2:
        if st.button(t(":material/draw: Sign") if _firmar else t(":material/verified: Do it"),
                     key="banda_fc_ir", type="primary", width="stretch"):
            from core.timeclock_ui import _ir_a_falsecar
            _ir_a_falsecar(pid)


def _norm_busq(s) -> str:
    """Minúsculas y sin acentos: buscar «grua» tiene que encontrar «grúa»."""
    import unicodedata
    _s = unicodedata.normalize("NFD", str(s or "").strip().lower())
    return "".join(c for c in _s if unicodedata.category(c) != "Mn")


def _num_documento(qn: str):
    """`(clase, número)` si lo buscado es el número de un documento: «invoice 0004» → ("factura", 4), «quote no. 6» →
    ("cotizacion", 6), «#4», «nº 4» o «0004» → (None, 4) (las dos clases). `None` si no lo es (v672, H26)."""
    import re
    m = re.match(r"^(?:(invoice|inv|factura|quote|cotizacion|presupuesto)\.?\s*)?"
                 r"(?:(?:no|n[º°o]|number|num)\.?\s*)?#?\s*(\d{1,8})$", str(qn or "").strip())
    if not m:
        return None
    _cl = m.group(1) or ""
    _cl = ("factura" if _cl in ("invoice", "inv", "factura")
           else "cotizacion" if _cl in ("quote", "cotizacion", "presupuesto") else None)
    return _cl, int(m.group(2))


def _es_ese_documento(doc, clase: str, numero) -> bool:
    """¿El `numero` guardado («0004») es el que se busca? Ignora los ceros a la izquierda y otras letras."""
    if not doc or (doc[0] and doc[0] != clase):
        return False
    _d = "".join(c for c in str(numero or "") if c.isdigit())
    return bool(_d) and int(_d) == doc[1]


def buscar(q: str, grupo) -> list:
    """Busca en proyectos, personas y trabajos. Devuelve [{tipo, titulo, pie, ...}].

    ⚠️ v330: hasta aquí el buscador de la barra superior era un `text_input` cuyo
    valor **no se leía en ningún punto del código** — 641 px del control más
    prominente de la pantalla, inertes. Lo detectó la auditoría de diseño.

    **0 lecturas nuevas a Sheets**: las tres fuentes ya están cacheadas y se usan
    en otras pantallas. Con el techo duro de 60 lecturas/min, eso era condición.

    Orden: primero lo que coincide por ID exacto, luego lo que EMPIEZA por el
    término, luego lo que lo contiene. Dentro de cada grupo, por tipo.
    """
    qn = _norm_busq(q)
    # v672 · «Invoice 0004», «no. 4», «#4» o «4» → el documento nº 4 (H26 del ciclo 2: «Invoice 0004», lo que se ve en
    # el resultado, daba «0 result(s)»). Con UN carácter solo se buscan números de documento: lo demás coincidiría todo.
    _doc = _num_documento(qn)
    if len(qn) < 2 and _doc is None:     # con 1 letra todo coincide: no es útil
        return []
    out = []

    def _rank(*campos) -> int:
        """0 = ID exacto · 1 = empieza por · 2 = contiene · None = no coincide."""
        if len(qn) < 2:
            return None
        mejor = None
        for c in campos:
            cn = _norm_busq(c)
            if not cn:
                continue
            if cn == qn:
                return 0
            if cn.startswith(qn):
                mejor = 1 if mejor is None else min(mejor, 1)
            elif qn in cn:
                mejor = 2 if mejor is None else min(mejor, 2)
        return mejor

    try:
        from core import projects as P
        # v422: el buscador encuentra también las localizaciones internas — buscar algo
        # es justo cuando no sabes en qué lista vive.
        for p in P.list_projects(grupo, incluir_archivados=True, incluir_internos=True):
            pid = str(p.get("ID", ""))
            r = _rank(pid, p.get("Name"), p.get("Client"), p.get("Location"))
            if r is None:
                continue
            _arch = "ARCHIV" in str(p.get("ManualStatus") or p.get("Status") or "").upper()
            _pie = " · ".join(x for x in [pid, str(p.get("Client", "")).strip(),
                                          t("archived") if _arch else ""] if x)   # v668 · era «archivado»
            out.append({"tipo": "proyecto", "icono": ":material/folder:", "orden": r,
                        "titulo": str(p.get("Name", "")) or pid, "pie": _pie, "id": pid})
    except Exception as e:
        logger.warning("buscar: proyectos falló: %s", e)

    try:
        from core import auth as A
        for u in A.list_users(grupo):
            usr = str(u.get("User", ""))
            r = _rank(usr, u.get("Name"), u.get("Email"))
            if r is None:
                continue
            _pie = " · ".join(x for x in [usr, str(u.get("Role", "")).strip(),
                                          str(u.get("Group", "")).strip()] if x)
            out.append({"tipo": "persona", "icono": ":material/badge:", "orden": r,
                        "titulo": str(u.get("Name", "")) or usr, "pie": _pie,
                        "id": usr, "nombre": str(u.get("Name", "")) or usr})
    except Exception as e:
        logger.warning("buscar: personas falló: %s", e)

    try:
        from core import roster as R
        # Solo el catálogo (TRB-####): los proyectos ya salen arriba y `trabajos_idx`
        # los mete como entradas sintéticas, así que usarlo aquí los duplicaría.
        for _trb in R.list_trabajos(grupo, incluir_inactivos=True):
            tid = str(_trb.get("ID", ""))
            r = _rank(tid, _trb.get("Name"), _trb.get("Number"))
            if r is None:
                continue
            # ⚠️ v472 · Estas tres lecturas decían `t.get(...)`, y `t` es la FUNCIÓN de
            # traducción del módulo: `AttributeError`, que el `except` de abajo se
            # tragaba → **el buscador no devolvía un trabajo NUNCA**, sin un solo error
            # en pantalla. Entró en v440, cuando se renombró la variable del bucle
            # `t` → `_trb` para dejarle el nombre al motor de idiomas: se cambió la
            # asignación y no todos los usos. Es el fallo que v446 y v447 documentan:
            # **renombrar son DOS pasos**, y el segundo se comprueba preguntándole al
            # AST por los `Name` que quedan, no con la vista.
            _num = str(_trb.get("Number", "")).strip()
            # v668 · «nº» e «inactivo» salían en español en la pantalla inglesa
            _pie = " · ".join(x for x in [tid, t("No. {n}", n=_num) if _num else "",
                                          "" if str(_trb.get("Active", "SI")).upper() == "SI"
                                          else t("inactive")] if x)
            out.append({"tipo": "trabajo", "icono": ":material/construction:", "orden": r,
                        "titulo": str(_trb.get("Name", "")) or tid, "pie": _pie, "id": tid})
    except Exception as e:
        logger.warning("buscar: trabajos falló: %s", e)

    try:
        from core import library as LIB
        # v472 · **0 llamadas nuevas**: la biblioteca es GLOBAL, o sea que vive en el
        # libro MAESTRO, cuyo lote ya viene caliente de la propia sesión (`Login` se
        # lee antes que nada). Añadirla solo suma dos rangos a ese `batchGet`.
        for _it in LIB.list_items():
            _lid = str(_it.get("ID", ""))
            r = _rank(_lid, _it.get("Title"), _it.get("Brand"), _it.get("Model"),
                      _it.get("Section"), _it.get("Notes"))
            if r is None:
                continue
            _pie = " · ".join(x for x in [str(_it.get("Brand", "")).strip(),
                                          str(_it.get("Model", "")).strip(),
                                          str(_it.get("Section", "")).strip()] if x)
            out.append({"tipo": "biblioteca", "icono": ":material/menu_book:", "orden": r,
                        "titulo": str(_it.get("Title", "")) or _lid, "pie": _pie,
                        "id": _lid})
    except Exception as e:
        logger.warning("buscar: biblioteca falló: %s", e)

    # ⚠️ v667 · activos, facturas y cotizaciones (ciclo 1: «ACT-0005» no daba nada). Solo la oficina: el
    # propietario no tiene Inventory ni Finance. Lecturas ya cacheadas por sus pantallas.
    if _rol() == "administrator":
        try:
            from core import inventory as INV
            for a in INV.list_activos(grupo, incluir_baja=True):
                aid = str(a.get("ID", ""))
                r = _rank(aid, a.get("Name"), a.get("Serial"), a.get("Brand"), a.get("Model"))
                if r is None:
                    continue
                _pie = " · ".join(x for x in [aid, _etq(str(a.get("Category", "")).strip()),
                                              _estado_txt(str(a.get("Status", "")).strip())] if x)   # v668 · v672
                out.append({"tipo": "activo", "icono": ":material/inventory_2:", "orden": r,
                            "titulo": str(a.get("Name", "")) or aid, "pie": _pie, "id": aid})
        except Exception as e:
            logger.warning("buscar: activos falló: %s", e)
        try:
            from core import invoices as INVC
            from core.num import dmy as _dmy
            from core import theme as _TH
            from core.num import num as _cifra     # ⚠️ `_num` ya es una variable LOCAL de esta función (el nº de un trabajo)
            for f in INVC.list_facturas(grupo):
                fid, num = str(f.get("ID", "")), str(f.get("Number", "")).strip()
                r = 0 if _es_ese_documento(_doc, "factura", num) else _rank(num, fid, f.get("ClientName"))
                if r is None:
                    continue
                # v672 · y su estado con el importe («Overdue · $250.00»), como el de una cotización (H26)
                _est = INVC.estado_cobro(f)
                _imp = (_cifra(f.get("Total")) - _cifra(f.get("Collected"))) if _est not in ("cobrada", "anulada") \
                    else _cifra(f.get("Total"))
                out.append({"tipo": "factura", "icono": ":material/receipt_long:", "orden": r,
                            "titulo": t("Invoice No. {n}", n=num or fid),
                            "pie": " · ".join(x for x in [str(f.get("ClientName", "")).strip(),
                                                          _dmy(f.get("Date", "")), _estado_txt(_est),
                                                          _TH.dinero(_imp)] if x), "id": fid})
        except Exception as e:
            logger.warning("buscar: facturas falló: %s", e)
        try:
            from core import quotes as QT
            _qcs = QT.list_cotizaciones(grupo)
            _qvis = QT.vistas(_qcs)                    # v689 · el estado que se enseña («Superseded»)
            for c in _qcs:
                cid, num = str(c.get("ID", "")), str(c.get("Number", "")).strip()
                r = 0 if _es_ese_documento(_doc, "cotizacion", num) else _rank(num, cid, c.get("ClientName"))
                if r is None:
                    continue
                _v = str(c.get("Version", "") or "").strip()
                out.append({"tipo": "cotizacion", "icono": ":material/request_quote:", "orden": r,
                            "titulo": t("Quote No. {n}", n=num or cid) + (f" v{_v}" if _v and _v != "1" else ""),
                            "pie": " · ".join(x for x in [str(c.get("ClientName", "")).strip(),
                                                          (t("Superseded") if _qvis.get(cid) == QT.SUSTITUIDA
                                                           else t("Expired") if _qvis.get(cid) == QT.VENCIDA
                                                           else _estado_txt(str(c.get("Status", "")).strip()))]
                                                         if x),
                            "id": cid})   # v668 · el estado con su etiqueta («Accepted», no «accepted»)
        except Exception as e:
            logger.warning("buscar: cotizaciones falló: %s", e)

    _peso = {"proyecto": 0, "persona": 1, "trabajo": 2, "biblioteca": 3, "activo": 4, "factura": 5, "cotizacion": 6}
    out.sort(key=lambda x: (x["orden"], _peso.get(x["tipo"], 9), _norm_busq(x["titulo"])))
    return out


def _abrir_resultado(res: dict):
    """Lleva a donde vive el resultado, reusando los deep-links que ya existen."""
    st.session_state["_search_clear"] = True          # se aplica en el próximo run
    if res["tipo"] == "proyecto":
        st.session_state["_admin_open_proj"] = res["id"]
        navegar("proyectos", "📊 Proyectos")
    elif res["tipo"] == "persona":
        st.session_state["gp_fichasel"] = f"{res['nombre']} ({res['id']})"
        navegar("planificacion", "👷 Usuarios")
    elif res["tipo"] == "biblioteca":
        # v472 · la biblioteca no tiene sub-pestañas: se abre la ficha directamente.
        st.session_state["_lib_open"] = res["id"]
        navegar("biblioteca")
    elif res["tipo"] == "activo":                     # v667 · como la alerta de un activo (v599)
        st.session_state.pop("_inv_nuevo", None)
        st.session_state["_inv_open"] = res["id"]
        navegar("inventario", None)
    elif res["tipo"] == "factura":                    # v667
        st.session_state["_fac_open"] = res["id"]
        navegar("finanzas", "🧾 Facturas")
    elif res["tipo"] == "cotizacion":                 # v667
        st.session_state["_cot_open"] = res["id"]
        navegar("finanzas", "📄 Cotizaciones")
    else:
        navegar("planificacion", "🎛 Panel")


def _pantalla_busqueda(q: str, grupo) -> bool:
    """Resultados de la búsqueda. Devuelve True si se ha hecho cargo de la pantalla."""
    qn = (q or "").strip()
    if not qn:
        return False
    # v673 · un número de documento de una cifra («4») sí se busca (visto verificando v672: la pantalla lo paraba)
    if len(_norm_busq(qn)) < 2 and _num_documento(_norm_busq(qn)) is None:
        st.caption(t(":material/search: Type at least two letters."))
        return True

    res = buscar(qn, grupo)
    _c1, _c2 = st.columns([6, 1])
    _c1.markdown(f"#### :material/search: {len(res)} result(s) for «{qn}»")
    if _c2.button(t("Clear"), key="busq_limpiar", width="stretch"):
        st.session_state["_search_clear"] = True
        st.rerun()

    if not res:
        st.info(t(":material/search_off: No matches in projects, people, jobs, the library, assets, invoices or quotes. The search covers name, ID, number, client, location, login, email, brand, model and serial."))
        return True

    _ETQ = {"proyecto": "Projects", "persona": "People", "trabajo": "Jobs",
            "biblioteca": "Library", "activo": "Assets", "factura": "Invoices", "cotizacion": "Quotes"}   # v667
    for _tipo in ("proyecto", "persona", "trabajo", "biblioteca", "activo", "factura", "cotizacion"):
        _grupo_res = [r for r in res if r["tipo"] == _tipo]
        if not _grupo_res:
            continue
        st.markdown(f"**{_ETQ[_tipo]}** · {len(_grupo_res)}")
        for _i, _r in enumerate(_grupo_res[:12]):
            if st.button(f"{_r['icono']} {_r['titulo']}\n\n{_r['pie']}",
                         key=f"busq_{_tipo}_{_i}", width="stretch"):
                _abrir_resultado(_r)
        if len(_grupo_res) > 12:
            st.caption(f"…and {len(_grupo_res) - 12} more. Narrow the term.")
    return True


def _alertas(grupo) -> list:
    """Los TEXTOS de la campana (lo que leen los guardianes de v297/v298/v443).
    La campana se pinta desde `_alertas_items`, que además sabe a dónde lleva cada una."""
    return [a["texto"] for a in _alertas_items(grupo)]


def _alertas_items(grupo) -> list:
    """Alertas de la campana: [{texto, destino}]. `destino` es a dónde lleva al tocarla
    (`("obra", pid)`, `("ficha", login)` o `("ir", sección, sub_id)`), o None si no lleva a nada.

    ⚠️ Para el CAMPO solo salen las SUYAS (v297): la lista del grupo son las
    credenciales de todos sus compañeros — dato de gestión, no suyo. Y el
    inventario (activos sin devolver, mantenimientos) es cosa del admin.

    ⚠️ v544 · Al ADMIN le entran también los URGENTES del resumen del día (retrasos,
    vencidos y alarmas: los mismos tres que suma su «N urgent»). Hasta aquí la campana
    decía «No alerts for now» con el resumen de la misma pantalla marcando 4 urgentes
    (visto en producción). Una línea por motivo, no por obra, para que el número de la
    campana sea el del resumen. Sale de `group_digest`, cacheado 120 s y armado con
    lecturas que ya viajan en el lote → 0 llamadas nuevas a Sheets.
    """
    out = []
    _es_campo = (_rol() == "field")
    _yo = str(st.session_state.get("auth", {}).get("usuario", "")).strip().lower()

    # ── PROPIETARIO (v298): no tiene UN grupo, así que se agrega por grupo ──
    # Reusa `owner_digest()` (v107, cacheado 60 s), que ya recorre todos los grupos:
    # no se inventa un recorrido nuevo ni se multiplican las lecturas de Sheets.
    if _rol() == "owner":
        try:
            from core import admin_digest
            for g in admin_digest.owner_digest():
                _p = []
                if g["retrasos"]:
                    _p.append(f"{g['retrasos']} behind schedule")
                # ⚠️ Fragmentos de f-string de UNA palabra: la red de etiquetas
                # cortas pide 2+, así que estos tres se le escaparon en v442 y
                # seguían en español. No se pueden envolver en `t()` (son trozos
                # de f-string, v441), así que van en el idioma BASE directamente.
                if g["alarmas"]:
                    _p.append(f"{g['alarmas']} alarms")
                if g["vencidos"]:
                    _p.append(f"{g['vencidos']} overdue")
                if g["cred_venc"]:
                    _p.append(f"{g['cred_venc']} credentials")
                if g["sobre_presupuesto"]:
                    _p.append(f"{g['sobre_presupuesto']} over budget")
                if _p:
                    out.append({"texto": f":material/business: **{g['grupo']}** — "
                                         + " · ".join(_p), "destino": None})
        except Exception:
            pass
        return out
    if _rol() == "administrator":
        try:
            from core import admin_digest
            from core.projects_ui import _fmt_fecha
            d = admin_digest.group_digest(grupo)
            for r in d.get("retrasos", []):
                out.append({"texto": t(":red[:material/error:] **{p}** — {n} d behind schedule")
                            .replace("{n}", str(r["dias"])).replace("{p}", str(r["nombre"])),
                            "destino": ("obra", r["id"])})
            for v in d.get("vencidos", []):
                out.append({"texto": t(":red[:material/block:] **{p}** — overdue since {f}")
                            .replace("{f}", _fmt_fecha(v["fin"])).replace("{p}", str(v["nombre"])),
                            "destino": ("obra", v["id"])})
            for a in d.get("alarmas", []):
                _txt = (t(":red[:material/notifications:] **{p}** — 1 open alarm")
                        .replace("{p}", str(a["nombre"]))
                        if a["n"] == 1 else
                        t(":red[:material/notifications:] **{p}** — {n} open alarms")
                        .replace("{n}", str(a["n"])).replace("{p}", str(a["nombre"])))
                if a.get("estado"):       # v694 · H26: la obra ya no está activa y la de seguridad sigue abierta
                    _txt = _txt.replace("**%s**" % a["nombre"], "**%s** (%s)" % (a["nombre"], _etq(a["estado"])), 1)
                out.append({"texto": _txt, "destino": ("obra", a["id"])})
        except Exception as e:
            logger.warning("campana: no se pudieron leer los urgentes: %s", e)
        # v625 · Un survey del campo en una obra que ya tenía uno: decide la oficina, y sin
        # esto nadie sabría que hay algo esperando en Files.
        try:
            from core import projects as P, toolruns as TR
            # v626 · Una línea por OBRA: dos en la misma salían como dos líneas idénticas.
            _esperan = {}
            for r in TR.survey_por_decidir(grupo):
                _pid = str(r.get("ProjectID", ""))
                _esperan[_pid] = _esperan.get(_pid, 0) + 1
            for _pid, _n in _esperan.items():
                _nom = str((P.get_project(_pid) or {}).get("Name") or _pid)
                _txt = (t(":orange[:material/rule:] **{p}** — a survey from the field is waiting "
                          "for your decision").replace("{p}", _nom)
                        if _n == 1 else
                        t(":orange[:material/rule:] **{p}** — {n} surveys from the field are "
                          "waiting for your decision").replace("{n}", str(_n)).replace("{p}", _nom))
                out.append({"texto": _txt, "destino": ("archivos", _pid)})
        except Exception as e:
            logger.warning("campana: no se pudieron leer los surveys por decidir: %s", e)
        # v689 · las cotizaciones que piden una llamada (ciclo 5, H21): enviadas sin respuesta a punto de vencer, o
        # vencidas hace poco. Antes nadie se enteraba hasta abrir Quotes.
        try:
            from core import quotes as _QT
            from core.maps import literal_md as _lmd         # el nombre del cliente es un DATO
            for _q in _QT.seguimiento(grupo)[:8]:
                _cq = _lmd(_q["cliente"]) or "—"
                if "vencida" in _q:
                    _txt = (t(":red[:material/request_quote:] **Quote No. {n}** · {c} — expired {d} d ago with no reply")
                            .replace("{n}", _q["numero"]).replace("{c}", _cq).replace("{d}", str(_q["vencida"])))
                else:
                    _txt = (t(":orange[:material/request_quote:] **Quote No. {n}** · {c} — no reply yet, valid "
                              "{d} more day(s)")
                            .replace("{n}", _q["numero"]).replace("{c}", _cq).replace("{d}", str(_q["quedan"])))
                out.append({"texto": _txt, "destino": ("cotizacion", _q["id"])})
        except Exception as e:
            logger.warning("campana: no se pudieron leer las cotizaciones por seguir: %s", e)
    try:
        from core import credentials as C
        if C.is_configured():
            for e in C.expiring(grupo)[:10]:
                if _es_campo and str(e.get("usuario", "")).strip().lower() != _yo:
                    continue
                est = (t(":red[:material/cancel:] expired") if e["dias"] < 0
                       else t(":orange[:material/schedule:] expires in {n} d")
                            .replace("{n}", str(e["dias"])))
                out.append({"texto": f":material/badge: {e['tipo']} · {e['usuario']} — {est}",
                            "destino": (("ir", "autogestion", "🎫 Credenciales")
                                        if _es_campo else ("ficha", e.get("usuario", "")))})
    except Exception:
        pass
    try:
        from core import inventory as INV
        if INV.is_configured() and _es_campo:
            # v691 · ciclo 5, H12: al CAMPO, la vuelta de lo que tiene a su cargo (2 días antes, o ya pasada)
            _u0 = str(st.session_state.get("auth", {}).get("usuario", "")).strip()
            from core.num import dmy as _dmy
            from core.maps import literal_md as _lmd_eq
            for a in INV.de_la_persona(grupo, _u0):
                _fd, _dd = INV.vuelta_de(a)
                if _fd is None or _dd > 2:
                    continue
                _na = _lmd_eq(str(a.get("Name", "")))
                _txt = (t(":red[:material/construction:] **{a}** — {n} d late to return")
                        .replace("{a}", _na).replace("{n}", str(-_dd)) if _dd < 0 else
                        t(":orange[:material/construction:] **{a}** — back by {f}")
                        .replace("{a}", _na).replace("{f}", _dmy(_fd.isoformat())))
                out.append({"texto": _txt,
                            "destino": ("equipo", str(a.get("ID", "")))})
        if INV.is_configured() and not _es_campo:
            # v691 · D3: lo que el campo dijo de un equipo, para confirmarlo
            from core import admin_digest as _AD
            _nm = _AD.nombres_usuarios()
            for x in INV.avisos_pendientes(grupo)[:8]:
                _q = _nm.get(x["usuario"], x["usuario"])
                _que = {"has it": t("says they have it"), "returned": t("says they returned it"),
                        "problem": t("reports a problem")}.get(x["tipo"], "")
                from core.maps import literal_md as _lmd_av        # nombres = DATOS
                out.append({"texto": f":orange[:material/campaign:] **{_lmd_av(x['activo'])}** — {_lmd_av(_q)} {_que}",
                            "destino": ("activo", x["aid"])})
            for e in INV.alertas(grupo)[:10]:
                if e["tipo"] == "mantenimiento":
                    _txt = (f":material/build: {e['activo']} — "
                            f":red[{t('maintenance overdue by')} {e['dias']} d]")
                else:
                    # v691 · la persona por su NOMBRE (ciclo 5, H10: salía la cuenta)
                    _txt = (f":material/inventory_2: {e['activo']} — "
                            f":red[{t('not returned for')} {e['dias']} d]"
                            + (f" ({_nm.get(e['usuario'], e['usuario'])})" if e.get("usuario") else ""))
                # v599 · al ACTIVO (llevaba a la lista general, con el ID en la mano)
                out.append({"texto": _txt, "destino": ("activo", e.get("id", ""))})
    except Exception:
        pass
    if _es_campo:
        # v694 · D4 del ciclo 6 (decisión del usuario): la oficina resolvió una alarma de SEGURIDAD que levantó él, con
        # lo que se hizo. Antes no se enteraba: la nota solo quedaba en la obra.
        try:
            from core import alerts as _AL4
            from core import projects as _P4
            from core.maps import literal_md as _lmd4
            for a in _AL4.resueltas_para(_yo, dias=2)[:5]:
                _pid4 = str(a.get("ProjectID", ""))
                _nom4 = str((_P4.get_project(_pid4) or {}).get("Name") or _pid4)
                _nota4 = str(a.get("Resolution", "") or "").strip()
                _txt = (t(":green[:material/task_alt:] **{p}** — the office resolved your alert: {n}")
                        .replace("{p}", _lmd4(_nom4)).replace("{n}", _lmd4(_nota4[:120]) or "—"))
                out.append({"texto": _txt, "destino": ("obra_campo", _pid4)})
        except Exception as e:
            logger.warning("campana: no se pudieron leer las alarmas resueltas: %s", e)
    return out


def _ir_alerta(destino, grupo):
    """Lleva a donde se resuelve una alerta de la campana (v544: nada pasivo)."""
    # ⚠️ El popover se quedaba ABIERTO encima de la pantalla de destino (visto en
    # producción): su estado abierto vive en el navegador. Con otra clave nace cerrado.
    st.session_state["_bell_gen"] = st.session_state.get("_bell_gen", 0) + 1
    if destino[0] == "obra":
        st.session_state["_admin_open_proj"] = str(destino[1])
        navegar("proyectos", "📊 Proyectos")
    elif destino[0] == "archivos":                # v625 · a los archivos de ESA obra
        st.session_state["_prjsel_pending"] = str(destino[1])
        st.session_state["_prj_sec_pending"] = "📎 Archivos"
        st.session_state["_bajar_cpx_arch_espera"] = True    # v633 · al aviso, no arriba de la obra
        navegar("proyectos", "📊 Proyectos")
    elif destino[0] == "ficha":
        _u = str(destino[1])
        try:
            from core import auth as A
            _nom = next((str(x.get("Name") or _u) for x in A.list_users(grupo)
                         if str(x.get("User", "")) == _u), _u)
        except Exception:
            _nom = _u
        st.session_state["gp_fichasel"] = f"{_nom} ({_u})"     # pre-selecciona la persona
        navegar("planificacion", "👷 Usuarios")
    elif destino[0] == "obra_campo":              # v694 · D4: al campo, las alarmas de ESA obra
        st.session_state["_fieldproj_pending"] = str(destino[1])
        st.session_state["cpxseg_fld_sec"] = "🚨 Avisos"
        navegar("misproyectos")
    elif destino[0] == "equipo":                  # v691 · al campo, la ficha de SU equipo
        st.session_state["_equipo_open"] = str(destino[1])
        navegar("autogestion", "🧰 Equipo")
    elif destino[0] == "cotizacion":              # v689 · H21: a ESA cotización
        st.session_state.pop("_cot_nueva", None)
        st.session_state["_cot_open"] = str(destino[1])
        navegar("finanzas", "📄 Cotizaciones")
    elif destino[0] == "activo":
        # v599 · abre la ficha de ESE activo (la alerta llevaba a la lista general)
        st.session_state.pop("_inv_nuevo", None)
        st.session_state["_inv_open"] = str(destino[1])
        navegar("inventario", None)
    else:
        navegar(destino[1], destino[2])


def _campana(grupo):
    try:
        alerts = _alertas_items(grupo)
    except Exception:
        alerts = []
    label = (f":material/notifications: {len(alerts)}" if alerts
             else ":material/notifications:")
    with st.popover(label, width="stretch", key=f"cpxbell_{st.session_state.get('_bell_gen', 0)}"):
        st.markdown(t(":material/notifications: **Alerts**"))
        if not alerts:
            st.caption(t("No alerts for now."))
            return
        # ⚠️ El texto del botón vive en `button > div > span > div[stMarkdownContainer]`,
        # flex centrado (lo mismo que tuvo el menú lateral en v304): sin esto se centra.
        st.markdown('<style>[class*="st-key-bell_"] button,[class*="st-key-bell_"] button>div,'
                    '[class*="st-key-bell_"] button>div>span{justify-content:flex-start!important;}'
                    '[class*="st-key-bell_"] button p{text-align:left!important;}</style>',
                    unsafe_allow_html=True)
        _vistas = set()
        for a in alerts:
            if not a.get("destino"):
                st.markdown(f"- {a['texto']}")
                continue
            # La clave sale del TEXTO, no de la posición: si la lista cambia entre que se
            # pinta y se toca (la caché es de 120 s), el clic sigue yendo a la alerta tocada.
            # Dos alertas con el mismo texto (dos taladros iguales) se distinguen por orden.
            _k = "bell_%08x" % (zlib.crc32(a["texto"].encode("utf-8")) & 0xffffffff)
            while _k in _vistas:
                _k += "_"
            _vistas.add(_k)
            if st.button(a["texto"], key=_k, width="stretch"):
                _ir_alerta(a["destino"], grupo)


# ── Router de contenido ──────────────────────────────────────────
def render_admin_content(key, grupo):
    # ── Mensajes que sobrevivieron al rerun (v365) ────────────────
    # ⚠️ Va ANTES de la búsqueda y de cualquier sección: un `st.rerun()` descarta los
    # deltas del run en curso, así que TODA confirmación emitida justo antes de un
    # rerun se perdía (19 sitios: fichaje, usuarios, clientes, proyectos, nóminas…).
    # Se pinta aquí, una sola vez, y sirve a cualquier pantalla sin que cada una
    # tenga que acordarse.
    from core import flash
    # v603 · lo que pida bajar lo apunta ESTA pasada (una cortada por `st.rerun()` no bajó)
    st.session_state.pop("_bajada_pedida", None)
    flash.mostrar()

    # ── Búsqueda (v330): manda sobre la sección ───────────────────
    # Va aquí y no en `app.py` para que el enganche sea de UNA línea y ningún
    # llamador cambie. Si hay término escrito, los resultados OCUPAN la pantalla:
    # se ha ido a buscar algo, no a mirar la sección que había debajo.
    if _rol() != "field" and _pantalla_busqueda(
            st.session_state.get("topbar_search", ""), grupo):
        return

    # ── Secciones propias del CAMPO (v297) ───────────────────────
    # Se cablean a las MISMAS funciones que ya usaba su nav vieja: es una
    # reconexión, no una reescritura (igual que hizo v191 con el admin).
    if key == "administracion":            # PROPIETARIO (v298)
        from core.auth_ui import render_owner_seccion
        render_owner_seccion(_sub_header("administracion"))
        return

    if key in ("misproyectos", "prestart", "autogestion"):
        _usr = st.session_state.get("auth", {}).get("usuario", "")
        if key == "misproyectos":
            from core.projects_ui import render_field_projects
            render_field_projects(_usr, grupo)
        elif key == "prestart":
            from core.prestart_ui import render_prestart_tab
            render_prestart_tab()
        else:
            # v478 · las tres «mías», bajo un solo nivel. ⚠️ Se compara contra el ID
            # EXACTO (con su emoji), que es lo que guarda el estado y a lo que apunta
            # el atajo de Fichaje — comparar contra el display navega a ninguna parte
            # y no da ningún error (el fallo real de v303).
            _sub = _sub_header("autogestion")
            if _sub == "🎫 Credenciales":
                from core.auth_ui import render_my_credentials
                render_my_credentials()
            elif _sub == "💰 Colillas":
                from core.payroll_ui import render_mis_colillas
                render_mis_colillas(_usr, grupo)
            elif _sub == "🧰 Equipo":                # v691 · D3
                from core.inventory_ui import render_equipo_campo
                render_equipo_campo(_usr, grupo)
            else:
                from core import ausencias_ui
                ausencias_ui.render_mis_ausencias()
        return

    if key == "home":
        render_home(grupo)
    elif key == "fichaje":
        from core.timeclock_ui import render_timeclock_tab
        render_timeclock_tab()
    elif key == "planificacion":
        _seccion_planificacion(grupo)
    elif key == "proyectos":
        _seccion_proyectos(grupo)
    elif key == "finanzas":
        _seccion_finanzas(grupo)
    elif key == "inventario":
        from core.inventory_ui import render_inventario
        render_inventario(grupo)
    elif key == "herramientas":
        _seccion_herramientas(grupo)
    elif key == "contactos":
        from core.clientes_ui import render_contactos
        render_contactos(grupo)
    elif key == "biblioteca":
        # v472 · GLOBAL y para los TRES roles: todos consultan, solo el
        # propietario sube (la pantalla resuelve el rol por dentro).
        from core.library_ui import render_biblioteca
        render_biblioteca(grupo)
    else:
        # ⚠️ El fallback NO puede ser `render_home`: es del admin (KPIs del grupo,
        # mapa, agenda) y el campo no tiene esa sección. Cae a la PRIMERA de su rol.
        _prim = _secciones()[0][0]
        if _prim != key:
            render_admin_content(_prim, grupo)


def _sub_header(seccion):
    """Cabecera del contenido con la sub-pestaña ACTUAL. El selector de nivel 2 vive en el
    sidebar; esto solo da contexto. Devuelve el ID de la sub activa (default = la primera) y
    muestra su display con icono. Título = la label de la sección (de `_SECCIONES`). v232."""
    titulo = next((l for k, l in _secciones() if k == seccion), seccion)
    _sk, _subs = _subsecciones()[seccion]
    _ids = [_i for _i, _d in _subs]
    sub = st.session_state.get(_sk)
    if sub not in _ids:
        sub = _ids[0]
    _disp = next((_d for _i, _d in _subs if _i == sub), sub)
    st.markdown(f"## {titulo}  ·  {_disp}")
    st.markdown("---")
    return sub


def _seccion_planificacion(grupo):
    # v191: la gestión de usuarios vive aquí (decisión del usuario), junto al tablero.
    sub = _sub_header("planificacion")
    if sub == "🎛 Panel":
        from core import roster_ui
        roster_ui.render_planificacion(grupo)
    elif sub == "🗺 Ruta del día":
        from core import route_ui
        route_ui.render_ruta_dia(grupo)
    elif sub == "🌴 Ausencias":
        from core import ausencias_ui
        ausencias_ui.render_bandeja(grupo)
    elif sub == "⏱ Correcciones":
        from core import correcciones_ui
        correcciones_ui.render_bandeja(grupo)
    else:
        from core.auth_ui import _grupo_usuarios
        _grupo_usuarios(grupo)


def _seccion_proyectos(grupo):
    from core import projects_ui as PU
    sub = _sub_header("proyectos")
    if sub == "🏢 Localizaciones":
        PU.render_localizaciones(grupo)
    elif sub == "🗂 Agrupaciones":
        PU._panel_agrupaciones(grupo)
    else:
        # El default sigue siendo la cartera de obras: es la pantalla de trabajo, y un
        # valor desconocido (un deep-link viejo) debe caer ahí, no en Agrupaciones.
        PU._panel_proyectos(grupo)


def _seccion_finanzas(grupo):
    from core import projects_ui as PU
    sub = _sub_header("finanzas")
    if sub == "📊 Resumen":
        PU.render_pnl(grupo)
    elif sub == "💰 Gastos":
        PU.render_group_expenses(grupo)
    elif sub == "🧾 Facturas":
        from core.invoices_ui import render_facturas
        render_facturas(grupo)
    elif sub == "👥 Nóminas":
        from core.payroll_ui import render_nominas
        render_nominas(grupo)
    elif sub == "📈 Rentabilidad":
        PU.render_group_profitability(grupo)
    elif sub == "📄 Cotizaciones":
        from core.quotes_ui import render_cotizaciones
        render_cotizaciones(grupo)
    elif sub == "📚 Catálogo":
        from core.catalogo_ui import render_catalogo
        render_catalogo(grupo)
    elif sub == "📤 Contable":
        from core.contable_ui import render_contable
        render_contable(grupo)
    elif sub == "⏱ Horas":
        PU.render_group_hours(grupo)
    else:
        # ⚠️ v577 · Horas era el «si no, lo que sea» de Finanzas: un ID mal escrito en un
        # deep-link o en el menú enseñaba Horas sin avisar. Ahora tiene su rama y lo
        # desconocido se DICE.
        st.error(t(":material/error: This Finance section does not exist: {s}", s=sub))


# v588 · la clave de cada herramienta: la de su tarjeta (`cpxtool_*`) y la que guarda
# `toolruns` en la hoja (`HERRAMIENTAS`).
_CLAVE_HERR = {"📐 Survey": "survey", "🔩 Plomada": "plomada", "✂️ Rieles": "rieles",
               "🛡 Buffers": "buffers", "🎗 Belting": "belting", "🦺 Pre-Start": "prestart"}


def _ultimos_usos(grupo, ids) -> dict:
    """v588 · El pie de cada tarjeta: «Last used DD/MM/YYYY · obra» (su cálculo más reciente
    en el grupo) y, en el Pre-Start, cuántos se han hecho HOY. Lo que falle no tumba la
    portada: esa tarjeta sale sin pie de uso.

    ⚠️ v625 · Para el CAMPO, solo sus obras: a un instalador le decía dónde había calculado
    otra persona, en una obra que no es suya."""
    out = {}
    pids = None
    try:
        from core import toolruns as TR, projects as P
        from core.num import dmy
        if _rol() == "field":
            _usr = str(st.session_state.get("auth", {}).get("usuario", ""))
            pids = {str(p.get("ID", "")) for p in P.list_projects_for_field(
                _usr, grupo=grupo, incluir_internos=True)}
        ult = TR.ultimos_por_herramienta(grupo, pids=pids)
        for _id in ids:
            r = ult.get(_CLAVE_HERR.get(_id, ""))
            if r:
                # v682 · con su ID (decía solo el nombre, que puede repetirse: regla «el ID es la identidad»)
                _pid_u = str(r.get("ProjectID", ""))
                _nm_u = (P.get_project(_pid_u) or {}).get("Name")
                _p = f"{_nm_u} ({_pid_u})" if _nm_u else _pid_u
                out[_id] = t("Last used {d} · {p}", d=dmy(str(r.get("Date", ""))[:10]), p=_p)
    except Exception as e:
        logger.warning("home_ui: último uso de las herramientas: %s", e)
    if "🦺 Pre-Start" in ids:
        try:
            from core import prestart as PS
            n = len([r for r in PS.de_hoy(grupo)
                     if pids is None or str(r.get("ProjectID", "")) in pids])
            out["🦺 Pre-Start"] = (t("None done today") if not n else
                                   t("1 done today") if n == 1 else t("{n} done today", n=n))
        except Exception as e:
            logger.warning("home_ui: pre-start de hoy: %s", e)
    return out


def _hub_herramientas(grupo=""):
    """Hub/entrada de Herramientas (v231): una tarjeta por herramienta.

    v588 · La tarjeta ENTERA es el botón (antes solo un «Open →» pequeño), dice su último
    uso, y van por ANCHO (`T.por_fila`): tres por fila, dos cuando el contenedor mide ≤700
    px. Medido en producción a 846 px con el menú: tres de 136 px partían «Plumb line» y
    «Pre-Start» («Pre- / Start») y cada tarjeta medía distinto (228 · 225 · 183), con los
    «Open →» a alturas distintas; en el móvil, una por fila y 1.259 px de página."""
    from core import theme as T
    st.caption(t("Choose a tool:"))
    _desc = {
        "📐 Survey": "Shaft positioning and solution matrix; generates the client and site reports.",
        "🔩 Plomada": "Plumb lines and setting-out; check distances for the site.",
        "✂️ Rieles": "How much to cut off each guide rail (Case 1 / Case 2).",
        "🛡 Buffers": "How much to cut off each buffer (HKP − HKPR).",
        "🎗 Belting": "The height to leave the car at to install the belts (DSTS).",
        "🦺 Pre-Start": "Daily site safety talk (Daily Pre-Start).",
    }
    # display (icono) desde _SUBSECCIONES (consistente con el sidebar); navega con el ID.
    _herr = [(_id, _d) for _id, _d in _subsecciones()["herramientas"][1] if _id != "🧰 Inicio"]
    _uso = _ultimos_usos(grupo, [i for i, _ in _herr])
    st.markdown(T.por_fila("cpx_herr_hub", 3), unsafe_allow_html=True)
    with st.container(key="cpx_herr_hub"):
        for _col, (_id, _dispv) in zip(st.columns(len(_herr), gap="small"), _herr):
            # título · para qué sirve (v566 · con `t()`) · su último uso
            _lbl = "%s\n\n%s\n\n%s" % (t(_dispv), t(_desc.get(_id, "")),
                                         _uso.get(_id) or t("Not used yet"))
            if _col.button(_lbl, key=f"cpxtool_{_CLAVE_HERR.get(_id, _id)}", width="stretch"):
                navegar("herramientas", _id)


def _seccion_herramientas(grupo):
    rol = st.session_state.get("auth", {}).get("rol", "administrador")
    sub = _sub_header("herramientas")
    if sub == "🧰 Inicio":
        _hub_herramientas(grupo)
    elif sub == "📐 Survey":
        from core.survey_ui import render_survey_tab
        render_survey_tab(rol, grupo)
    elif sub == "🔩 Plomada":
        from core.plumb_ui import render_plumb_tab
        render_plumb_tab()
    elif sub == "✂️ Rieles":
        from core.rail_cut_ui import render_rail_cut_tab
        render_rail_cut_tab()
    elif sub == "🛡 Buffers":
        from core.buffer_cut_ui import render_buffer_cut_tab
        render_buffer_cut_tab()
    elif sub == "🎗 Belting":
        from core.belting_ui import render_belting_tab
        render_belting_tab()
    elif sub == "🦺 Pre-Start":
        from core.prestart_ui import render_prestart_tab
        render_prestart_tab()
    else:
        # ⚠️ v588 · el Pre-Start era el «si no, lo que sea» de Tools (el fallo que Finance
        # tuvo con Horas hasta v577): una sub-sección desconocida lo enseñaba sin avisar.
        st.error(t(":material/error: This Tools section does not exist: {s}", s=sub))


# ── HOME ─────────────────────────────────────────────────────────
def render_home(grupo):
    # v192: el "Centro de control del grupo" (KPIs + resumen del día) vivía en la
    # cabecera de "Mi grupo"; al reorganizar la nav quedó sin sitio → se reubica aquí,
    # que es la nueva landing. Reusa la función tal cual (no se duplica lógica).
    # v303: TRES columnas en vez de [3, 2] + toggle. El toggle (v203) obligaba a
    # elegir entre proyectos Y agenda, y lo elegido quedaba en el 40% del ancho:
    # de ahí venía lo de "arrinconados", y el ancho sobrante de ahí venía lo de
    # "vacía". La interfaz del admin es de PC (decisión del usuario), así que el
    # único contra —que en móvil las 3 columnas se apilan— no aplica aquí.
    # ⚠️ v561 · …pero «PC» también es 1024 o 1280 px CON el menú abierto, y ahí las tres
    # columnas no caben: medido en producción, a 840 px las tarjetas KPI medían 37 px
    # (etiquetas cortadas), la lista de obras partía palabras y la agenda iba palabra por
    # línea; a 1280, el pie de las tarjetas aún se recortaba («no progress yet» 78 de 65).
    # Las tres columnas piden una fila de ~1140 px (tarjetas de 124, v303). Por debajo,
    # KPI + mapa a todo el ancho y Projects | agenda debajo, a medias; por debajo de 520,
    # una columna. Va por el ancho de la FILA (`@container`), no de la ventana: el menú
    # abierto o cerrado cambia 300 px. `st.html` con solo estilo no ocupa sitio.
    st.html("<style>"
            ".st-key-cpx_home_fila{container-type:inline-size;}"
            "@container (max-width:1140px){"
            ".st-key-cpx_home_fila [data-testid='stHorizontalBlock']"
            ":not([data-testid='stColumn'] *){column-gap:2rem !important;"
            "row-gap:1.5rem !important;}"
            ".st-key-cpx_home_fila [data-testid='stHorizontalBlock']"
            ":not([data-testid='stColumn'] *)>[data-testid='stColumn']:nth-child(1)"
            "{flex:1 1 100% !important;}"
            ".st-key-cpx_home_fila [data-testid='stHorizontalBlock']"
            ":not([data-testid='stColumn'] *)>[data-testid='stColumn']:nth-child(n+2)"
            "{flex:1 1 calc(50% - 1rem) !important;}}"
            "@container (max-width:520px){"
            ".st-key-cpx_home_fila [data-testid='stHorizontalBlock']"
            ":not([data-testid='stColumn'] *)>[data-testid='stColumn']"
            "{flex:1 1 100% !important;}}"
            "</style>")
    from core import projects_ui as PU
    _lectura = PU.render_group_header(grupo)
    with st.container(key="cpx_home_fila"):
        col_map, col_pro, col_ag = st.columns([2, 1.5, 1.5], gap="large")
        with col_map:
            PU.render_kpis(grupo)          # los 3 KPIs son la cabecera de esta columna
            st.markdown(t("#### :material/map: Active projects"))
            _mapa_proyectos(grupo)
        with col_pro:
            st.markdown(t("#### :material/folder: Projects"))
            _proyectos_home(grupo)
        with col_ag:
            st.markdown(t("#### :material/list: Today's schedule"))
            _agenda_hoy(grupo)
    # v647 · El resumen del día, AL FINAL y en su sitio de arriba: la primera vez del día el modelo tarda unos
    # segundos, y así lo demás de Home ya se ve mientras tanto.
    if _lectura is not None:
        with _lectura:
            PU.lectura_ia(grupo)


# ── Mapa de proyectos ────────────────────────────────────────────
def _mapa_proyectos(grupo):
    from core import projects as P
    from core import location_ui
    # v195: "activos" = Planificado + En progreso. Antes filtraba solo "En progreso",
    # así que un proyecto recién creado (avance 0 → Planificado) nunca aparecía.
    _ACTIVOS = ("Planned", "In progress")
    try:
        proys = [p for p in P.list_projects(grupo)
                 if str(p.get("Status", "")) in _ACTIVOS]
    except Exception:
        proys = []
    if not proys:
        st.info(t("There are no active projects right now."))
        return

    filas, sin_ubic = [], []
    for p in proys:
        # v193: coordenadas guardadas (preciso). Respaldo para proyectos viejos aún
        # sin fijar: geocodificar su Ubicacion de texto (transición sin romper).
        lat = location_ui.to_float(p.get("Lat"))
        lng = location_ui.to_float(p.get("Lng"))
        if lat is None or lng is None:
            coord = location_ui.geocode(str(p.get("Location", "")))
            if coord:
                lat, lng = coord
        if lat is not None and lng is not None:
            filas.append({"lat": lat, "lon": lng, "nombre": str(p.get("Name", "")),
                          "pid": str(p.get("ID", ""))})
        else:
            sin_ubic.append(str(p.get("Name", "")))

    if filas:
        try:
            import folium
            from streamlit_folium import st_folium
            clat = sum(f["lat"] for f in filas) / len(filas)
            clon = sum(f["lon"] for f in filas) / len(filas)
            m = folium.Map(location=[clat, clon], zoom_start=11)
            for f in filas:
                # v710 · `title`: el nombre ACCESIBLE del pin (Leaflet lo pone en el botón); con solo el `tooltip`, un
                # lector de pantalla oía «botón» sin saber qué obra (reportes de uso, HOM-02)
                folium.Marker([f["lat"], f["lon"]], popup=f["nombre"], tooltip=f["nombre"], title=f["nombre"],
                              icon=folium.Icon(color="red")).add_to(m)
            # v307: `use_container_width` — el defecto de st_folium es `width=500`
            # FIJO, así que el mapa no llenaba su columna (medido en vivo).
            # ⚠️ v544 · La clave lleva GENERACIÓN. `st_folium` devuelve el ÚLTIMO clic en
            # cada pasada, así que `_home_map_click` lo descarta cuando se repite — y con
            # eso el MISMO pin no se podía volver a abrir: pin → «Back to the list» → mismo
            # pin = nada (visto en producción; un pin distinto sí abría). Al cerrar el
            # resumen sube la generación: el mapa nace sin clic y el recuerdo se borra.
            _out = st_folium(m, key=f"home_map_{st.session_state.get('_home_map_gen', 0)}",
                             height=380, use_container_width=True,
                             returned_objects=["last_object_clicked"])
            st.caption(t(":material/place: Tap a pin to open the project."))
            # v199: pin ACTIVO → abre ese proyecto (reusa _prjsel_pending del panel)
            _clk = (_out or {}).get("last_object_clicked")
            if not _clk:
                # El mapa vuelve sin clic (generación nueva, o se volvió al Home desde otra
                # pantalla y Streamlit soltó su estado): el último clic ya no está en
                # pantalla, así que tocar ese pin otra vez es un clic NUEVO.
                st.session_state.pop("_home_map_click", None)
            if _clk:
                _cc = (round(float(_clk["lat"]), 6), round(float(_clk["lng"]), 6))
                if st.session_state.get("_home_map_click") != _cc:
                    st.session_state["_home_map_click"] = _cc
                    _best = min(filas, key=lambda r: (r["lat"] - _cc[0]) ** 2
                                + (r["lon"] - _cc[1]) ** 2)
                    if (abs(_best["lat"] - _cc[0]) < 1e-3
                            and abs(_best["lon"] - _cc[1]) < 1e-3 and _best["pid"]):
                        # v206: el pin abre el RESUMEN del proyecto en la columna de
                        # Proyectos, sin salir de HOME. El "ver completo" va dentro.
                        # v303: ya no hay que cambiar de pestaña — esa columna está
                        # siempre a la vista, así que `home_right_view` desaparece.
                        st.session_state["_home_proj_sel"] = _best["pid"]
                        st.rerun()
        except Exception:
            st.map(pd.DataFrame(filas), latitude="lat", longitude="lon",
                   color="#c0392b", size=80)
            st.caption(":material/place: " + "  ·  ".join(f["nombre"] for f in filas))
    else:
        st.info(t("None of the running projects has a location yet. Set it by editing the project → :material/map: Location on the map."))
    if sin_ubic:
        st.caption(":orange[:material/warning:] No location on the map: " + ", ".join(sin_ubic))


def _mapa_sin_clic():
    """Al cerrar el resumen de una obra, el mapa vuelve a nacer sin clic (v544): sube la
    generación de su clave y olvida el último pin, para que ese pin se pueda volver a abrir."""
    st.session_state["_home_map_gen"] = st.session_state.get("_home_map_gen", 0) + 1
    st.session_state.pop("_home_map_click", None)


# ── Proyectos (vista compacta de HOME) ───────────────────────────
def _resumen_proyecto_home(grupo, pid):
    """Resumen de UN proyecto en la columna derecha de HOME (v206): datos clave + botón
    para ir al proyecto completo. Se abre al tocar un pin del mapa o un proyecto de la lista."""
    from core import projects as P
    from core import alerts
    from core import auth
    from core.projects_ui import _fmt_fecha
    if st.button(t("← Back to the list"), key="hpr_back"):
        st.session_state.pop("_home_proj_sel", None)
        _mapa_sin_clic()
        st.rerun()
    # v422: resolución por ID — mapa de identidad, no lista de obras.
    prj = next((p for p in P.list_projects(grupo, incluir_archivados=True,
                                           incluir_internos=True)
                if str(p.get("ID", "")) == str(pid)), None)
    if not prj:
        st.warning(t("Project not found."))
        return
    av = max(0, min(100, int(P._num(prj.get("Progress")))))
    try:
        dl = P.delays_of_group(grupo).get(str(pid), 0)
        ah = P.aheads_of_group(grupo).get(str(pid), 0)
        al = (alerts.open_counts_all() if alerts.is_configured() else {}).get(str(pid), 0)
    except Exception:
        dl = ah = al = 0
    _sem = ":red[:material/cancel:]" if dl else (":green[:material/check_circle:]" if ah else ":orange[:material/schedule:]")
    _bar = "#c0392b" if dl else ("#1e8449" if ah else "#2e6da4")

    def _e(s):
        return str(s or "").replace("&", "&amp;").replace("<", "&lt;")

    st.markdown(f"### {_e(prj.get('Name'))}")
    st.markdown(
        f"<div style='background:#f0f2f5;border-radius:8px;height:14px;overflow:hidden;"
        f"margin:2px 0 8px;'><div style='background:{_bar};height:100%;width:{av}%;'></div></div>",
        unsafe_allow_html=True)
    bits = [f":material/bar_chart: **{av}%**", f"{_sem} {_e(_etq(str(prj.get('Status', ''))))}"]
    if prj.get("Client"):
        bits.append(f":material/business: {_e(prj.get('Client'))}")
    # ⚠️ v544 · Los días llegan como float (`delays_of_group`) y se pintaban «18.0 d»;
    # el resumen del día ya decía «18d». Y «paradas»/«alarma(s)» salían en español en
    # la pantalla inglesa (vistos en producción).
    if dl:
        bits.append(t(":red[:material/schedule:] {n} d behind").replace("{n}", str(int(round(dl)))))
    elif ah:
        bits.append(t(":green[:material/schedule:] {n} d ahead").replace("{n}", str(int(round(ah)))))
    if al:
        bits.append(t(":material/notifications: 1 alarm") if al == 1 else
                    t(":material/notifications: {n} alarms").replace("{n}", str(al)))
    st.markdown("  ·  ".join(bits))
    # Fechas como en Proyectos (dd/mm/aaaa), no en ISO.
    _fi = _fmt_fecha(prj.get("StartDate")) or "—"
    _ff = _fmt_fecha(prj.get("EndDateEst")) or "—"
    _ns = int(P._num(prj.get("NS")))
    _stops = ""
    if _ns:
        _stops = "  ·  " + (t(":material/elevator: 1 stop") if _ns == 1 else
                            t(":material/elevator: {n} stops").replace("{n}", str(_ns)))
    st.caption(f":material/calendar_month: {_fi} → {_ff}" + _stops)
    # `FieldAssigned` guarda LOGINS (la identidad); en pantalla va el nombre.
    _asg = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]
    if _asg:
        try:
            _nom = {str(u.get("User", "")): str(u.get("Name") or u.get("User", ""))
                    for u in auth.list_users(grupo)}
        except Exception:
            _nom = {}
        st.caption(f":material/engineering: {', '.join(_nom.get(x, x) for x in _asg[:6])}")
    _ub = str(prj.get("Location", "") or "")
    if _ub:
        try:
            from core import maps
            st.markdown(":material/place: " + maps.maps_link_md(_ub))
        except Exception:
            st.caption(f":material/place: {_ub}")
    st.markdown("")
    if st.button(t("→ See the full project"), key="hpr_full", type="primary",
                 width="stretch"):
        st.session_state.pop("_home_proj_sel", None)
        _mapa_sin_clic()
        st.session_state["_prjsel_pending"] = str(pid)
        navegar("proyectos", "📊 Proyectos")


def _proyectos_home(grupo):
    """Datos importantes de los proyectos activos, compacto y clickeable (v203). Al tocar
    un proyecto (o un pin del mapa) se abre su RESUMEN aquí mismo (v206), con botón para ir
    al proyecto completo. Ordenados por urgencia."""
    if st.session_state.get("_home_proj_sel"):
        _resumen_proyecto_home(grupo, str(st.session_state["_home_proj_sel"]))
        return
    from core import projects as P
    from core import alerts
    try:
        proys = [p for p in P.list_projects(grupo) if P.es_activa(p)]     # v667 · la de la tarjeta «Active»
    except Exception:
        proys = []
    if not proys:
        st.info(t("There are no active projects right now."))
        return
    try:
        delays = P.delays_of_group(grupo)
        aheads = P.aheads_of_group(grupo)
        alarmas = alerts.open_counts_all() if alerts.is_configured() else {}
    except Exception:
        delays, aheads, alarmas = {}, {}, {}

    # urgencia: primero los de más retraso, luego más alarmas, luego menor avance
    def _urg(p):
        _pid = str(p.get("ID", ""))
        return (-delays.get(_pid, 0), -alarmas.get(_pid, 0), P._num(p.get("Progress")))
    proys.sort(key=_urg)

    st.caption(t("{n} active · sorted by urgency", n=len(proys)))
    _css = ["<style>"]
    for _i, p in enumerate(proys):
        _pid = str(p.get("ID", ""))
        _av = max(0, min(100, int(P._num(p.get("Progress")))))
        _dl, _ah = delays.get(_pid, 0), aheads.get(_pid, 0)
        _col = "#c0392b" if _dl else ("#1e8449" if _ah else "#2e6da4")
        _tint = "#fdecec" if _dl else ("#e8f5ee" if _ah else "#e8eef6")
        _css.append(
            f".st-key-hp_{_i} button{{background:linear-gradient(to right,"
            f"{_tint} {_av}%, #f4f6f9 {_av}%)!important;border-left:4px solid {_col}!important;"
            "justify-content:flex-start!important;text-align:left!important;}")
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)

    for _i, p in enumerate(proys):
        _pid = str(p.get("ID", ""))
        _av = max(0, min(100, int(P._num(p.get("Progress")))))
        _dl, _ah, _al = delays.get(_pid, 0), aheads.get(_pid, 0), alarmas.get(_pid, 0)
        _extra = ""
        # v544 · enteros: llegan como float y se leía «18.0d» (el resumen dice «18d»)
        # v697 · H18 del ciclo 6: «2d» decía lo mismo adelantada que retrasada (solo el tinte lo distinguía)
        if _dl:
            _extra += " · " + t(":material/schedule: {n}d behind", n=int(round(_dl)))
        elif _ah:
            _extra += " · " + t(":material/schedule: {n}d ahead", n=int(round(_ah)))
        if _al:
            _extra += f" · :material/notifications: {_al}"
        _lbl = f"{p.get('Name', '')} · {_av}%{_extra}"
        if st.button(_lbl, key=f"hp_{_i}", width="stretch"):
            st.session_state["_home_proj_sel"] = _pid      # v206: abre el resumen aquí
            st.rerun()


# ── Agenda de hoy (desde el roster) ──────────────────────────────
def _agenda_hoy(grupo):
    from core import roster as R
    from core import auth
    from core import clock
    from core import projects as P

    hoy = clock.today()
    # ⚠️ v390: ya no se corta en seco el fin de semana. Desde que se puede añadir
    # sábado o domingo a una semana, cortar aquí escondería la agenda del día en
    # que la cuadrilla SÍ está trabajando. Si nadie tiene nada, se dice abajo.
    dia = R.DIAS_TODOS[hoy.weekday()]
    lunes = R.lunes_de(hoy)
    try:
        sem = R.get_semana(grupo, lunes)
        tidx = R.trabajos_idx(grupo)
    except Exception:
        sem, tidx = {}, {}
    if dia in R.DIAS_EXTRA and not R.dia_tiene_datos(sem, dia):
        # ⚠️ v711 · el día ENTERO: con `DIAS_LABEL[dia].lower()` decía «Today is sun» (visto midiendo v710 un domingo)
        st.info(t("Today is {d} and nothing is planned. The normal week is Monday to Friday; the weekend is added "
                  "from the Board when it is needed.", d=t(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                                                           "Saturday", "Sunday")[hoy.weekday()])))
        return

    staff = [u for u in auth.list_users(grupo) if str(u.get("Role", "")).lower() == "field"]
    if not staff:
        st.info(t("There is no field staff in this company."))
        return

    try:
        # v422: mapa ID→nombre de la agenda. Con las internas: si alguien tiene el
        # almacén asignado hoy, su fila saldría sin nombre.
        pmap = {str(p.get("ID", "")): str(p.get("Name", ""))
                for p in P.list_projects(grupo, incluir_archivados=True, incluir_internos=True)}
    except Exception:
        pmap = {}

    st.caption(f"{R.DIAS_LABEL[dia]} · {len(staff)} people")

    n_asig = n_off = n_leave = n_sin = 0
    filas = []
    for u in staff:
        usr = u["User"]
        nombre = u.get("Name") or usr
        items = R.celda_items(sem, usr, dia)          # v277: varias por día, con franja
        asigs = [it["asig"] for it in items]
        nota = R.celda(sem, usr, dia).get("nota", "").strip()
        reales = [a for a in asigs if a not in R.ESTADOS]
        if reales:
            n_asig += 1
        elif "OFF" in asigs:
            n_off += 1
        elif "LEAVE" in asigs:
            n_leave += 1
        else:
            n_sin += 1
        _etqs = []
        for it in items:
            _fl = R.franja_label(it["ini"], it["fin"])
            _etqs.append(R.etiqueta_de(it["asig"], tidx) + (f" {_fl}" if _fl else ""))
        filas.append({
            "usuario": usr,
            "nombre": nombre,
            "etqs": _etqs,
            "color": R.color_de(asigs[0] if asigs else "", tidx),
            "nota": nota,
            "proys": [p for p in (pmap.get(R.proyecto_de(a, tidx), "") for a in asigs) if p],
            "con_dia": bool(items),                   # v710 · tiene algo HOY en el tablero (obra, OFF o Leave)
        })

    # resumen
    st.markdown(
        f"<div style='margin:2px 0 8px 0;font-size:14px;color:#374151;'>"
        f"<b>{n_asig}</b> assigned &nbsp;·&nbsp; <b>{n_off}</b> OFF &nbsp;·&nbsp; "
        f"<b>{n_leave}</b> leave &nbsp;·&nbsp; <b>{n_sin}</b> unassigned</div>",
        unsafe_allow_html=True)

    # v199: cada persona es un BOTÓN → su ficha (Planificación · Usuarios). El borde
    # izquierdo del botón lleva el color de su trabajo (mantiene el lenguaje visual).
    _css = ["<style>"]
    for _i, f in enumerate(filas):
        _css.append(f".st-key-agper_{_i} button{{border-left:5px solid {f['color']}!important;"
                    "justify-content:flex-start!important;text-align:left!important;}")
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)

    for _i, f in enumerate(filas):
        _etqs = " · ".join(x for x in f.get("etqs", []) if x)
        _lbl = f"{f['nombre']} · {_etqs or "unassigned"}"
        _hlp = " · ".join(list(f.get("proys", [])) + ([f["nota"]] if f.get("nota") else [])) or None
        if st.button(_lbl, key=f"agper_{_i}", width="stretch", help=_hlp):
            _u = f.get("usuario", "")
            _nom = f.get("nombre", "") or _u
            if f.get("con_dia"):
                # ⚠️ v710 · con algo hoy, a SU DÍA en el tablero (Planning → Panel → Week, «View the day», v387), y la
                # vista baja hasta él. Reportes de uso (H-05): llevaba a su ficha en Users, sin turno ni tablero.
                st.session_state["ros_lunes"] = lunes.isoformat()
                st.session_state["cpxseg_vista"] = "📋 Tablero"
                st.session_state["_dia_abierto"] = {"u": _u, "d": dia, "wk": lunes.isoformat()}
                st.session_state["_ros_dia_bajar"] = True
                navegar("planificacion", "🎛 Panel")
            else:
                st.session_state["gp_fichasel"] = f"{_nom} ({_u})"   # pre-selecciona la persona
                navegar("planificacion", "👷 Usuarios")
