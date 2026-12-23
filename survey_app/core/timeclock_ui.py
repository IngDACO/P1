"""
UI de la pestaña de fichaje (clock in / clock out).
La identidad viene del login; ya no se pide usuario + PIN.

DOS relojes para TODOS los roles (v150): la **jornada general** (el tiempo
pagado) y el **segmento de proyecto** (a qué se imputa). De ahí sale
`sin_asignar` = jornada − Σproyectos, que son traslados y espera.

Hasta v149 solo el conductor tenía los dos y el resto un único reloj de
proyecto, lo que producía datos incoherentes (gente con horas de proyecto y 0
de jornada). Ahora hay UNA función en vez de dos que divergían.
"""
import html
from datetime import datetime

from core.i18n import t

import pandas as pd
import streamlit as st

from core import flash

import logging

from core import timeclock
from core import projects as projects_data
from core import ui_common as ui
from core import clock
from core import correcciones

logger = logging.getLogger(__name__)
# v374: el recordatorio del Pre-Start del día. Sin ciclo: `prestart` importa
# `timeclock`/`clock`/`num`, nunca esta UI.
from core import prestart
from core import falsecar
from core import edicion, tabla
from core import theme
from core.maps import literal_md

# v717 · los tokens del manual: estaban escritos a mano (`_AZUL` era `MARINO`, y el gris no era ninguno)
_AZUL, _VERDE = theme.MARINO, theme.VERDE


# ⚠️ v717 · El reloj cuenta en la PÁGINA (`st.html` con su script), con la letra de la app: iba en un recuadro
# (`incrustar.dibujo`) con 'Courier New' y el rótulo en Arial, contra el § 3.1 del manual. Sin recuadro no hay
# altura fija que se quede corta (v534) ni un componente que, al montarse, relance la página (v375). El script vuelve a
# correr cada vez que se pinta (lleva los segundos de ESA pasada) y para su reloj anterior: uno por clave, siempre.
_JS_CRONO = """<script>
(function(){var k="%(k)s",t0=Date.now()-%(e)d*1000,w=window,n="_cpxcr_"+k;
function f(){var s=Math.max(0,Math.floor((Date.now()-t0)/1000)),h=Math.floor(s/3600),m=Math.floor(s%%3600/60),x=s%%60;
return String(h).padStart(2,"0")+":"+String(m).padStart(2,"0")+":"+String(x).padStart(2,"0");}
function p(){var nd=document.getElementById(k);if(!nd){clearInterval(w[n]);w[n]=0;return;}nd.textContent=f();}
if(w[n])clearInterval(w[n]);p();w[n]=setInterval(p,1000);})();
</script>"""


def _crono(clock_in_str, color, key, size=theme.FS_H1, etiqueta=""):
    """Cronómetro en vivo (v717): cuenta desde el Clock In sin recargar. Empieza ya con la hora de esta pasada (sin
    «--:--:--») y cifras de ancho fijo, para que no baile al contar."""
    e0 = max(0, int(timeclock.elapsed_seconds(clock_in_str) or 0))
    _lbl = (f"<div style='font-size:{theme.FS_XS}px;color:{theme.GRIS_TXT};white-space:nowrap;overflow:hidden;"
            f"text-overflow:ellipsis;line-height:1.3'>{html.escape(str(etiqueta))}</div>" if etiqueta else "")
    st.html(f"{_lbl}<span id='{key}' style='color:{color};font-size:{size}px;font-weight:800;line-height:1.1;"
            "font-variant-numeric:tabular-nums;letter-spacing:.02em;white-space:nowrap'>"
            f"{e0 // 3600:02d}:{e0 % 3600 // 60:02d}:{e0 % 60:02d}</span>" + _JS_CRONO % {"k": key, "e": e0},
            unsafe_allow_javascript=True)


def _chrono_mini(clock_in_str, label, color, key):
    """El cronómetro del menú lateral: el mismo `_crono`, más pequeño y con su rótulo encima."""
    _crono(clock_in_str, color, key, size=theme.FS_H3, etiqueta=label)


def _anotar(*a, **k) -> bool:
    """v742 · Apunta la corrección para el supervisor. El fichaje ya cambió y NO se deshace (criterio de v342: la sesión
    abierta sangraba horas); pero sin este apunte el supervisor no la ve, así que quien llama dice «tell them» en vez
    de «Your supervisor will review it». Antes se tiraba el `(False, …)`."""
    try:
        ok, msg = correcciones.registrar(*a, **k)
    except Exception as e:
        ok, msg = False, e
    if not ok:
        logger.warning("no se pudo anotar la corrección: %s", msg)
    return bool(ok)


def _ir_a_prestart(pid=""):
    """Salta a la pantalla del Pre-Start, que NO está en el mismo sitio según el rol.

    ⚠️ v623 · `pid`: la obra de la que se habla. Sin él, «Do it now» sobre la obra B dejaba elegida
    la A si ya se estaba en esa pantalla con ella, y el documento se archivaba en la A.

    ⚠️ Para el CAMPO es sección propia (`prestart`, v154: es su acción diaria y
    enterrarla un nivel le costaría un toque cada mañana en el móvil); para el
    admin es una sub-pestaña de Herramientas. El ID de la sub lleva el emoji a
    propósito: es el IDENTIFICADOR que usa el matching (v232), no un adorno.
    """
    from core import home_ui as _home
    if pid:
        st.session_state["_ps_proy_pending"] = str(pid)
    if str(st.session_state.get("auth", {}).get("rol", "")) == "field":
        _home.navegar("prestart")                       # `navegar` ya hace el rerun
    else:
        _home.navegar("herramientas", "🦺 Pre-Start")


def _ir_a_falsecar(pid=""):
    """Al checklist del false car, que vive dentro de la sección Pre-Start (v636)."""
    st.session_state["_ps_doc_pending"] = "falsecar"
    _ir_a_prestart(pid)


def _ps_descartar():
    """Deja de recordar el Pre-Start de esta obra en lo que queda de sesión."""
    p = st.session_state.get("_ps_aviso") or {}
    pid = str(p.get("pid", ""))
    if pid:
        st.session_state[f"_ps_visto_{pid}"] = True
    st.session_state.pop("_ps_aviso", None)


@st.dialog(t(":material/health_and_safety: Today's Pre-Start is missing"), width="small",
           on_dismiss=_ps_descartar)
@ui.avisa_si_ocupada                    # ⚠️ v768 · D3: una hoja ocupada más de `hojas.CERROJO_S` (`HojaOcupada`) dice «try again in a minute» aquí, no una traza (`ui.avisa_si_ocupada`)
def _dialogo_prestart(obra: str):
    """Pop-up tras fichar cuando la obra no tiene Pre-Start del día (v374/v375)."""
    st.markdown(t("You have just clocked in to **{o}** and there is still **no Pre-Start** "
                  "recorded on that site today.", o=literal_md(obra)))
    st.caption(t("It is the safety talk before starting: one per site per day. If you have already held it, record it so the signed PDF exists."))
    _nota_salida(st.session_state.get("_ps_aviso"))
    c1, c2 = st.columns(2)
    if c1.button(t(":material/health_and_safety: Do it now"), type="primary",
                 width="stretch", key="ps_dlg_ir"):
        _pid = (st.session_state.get("_ps_aviso") or {}).get("pid", "")
        _ps_descartar()
        _ir_a_prestart(_pid)
    if c2.button(t("Not now"), width="stretch", key="ps_dlg_no"):
        _ps_descartar()
        st.rerun()


def _pend_firma_de(pid, grupo) -> dict:
    """El Pre-Start de hoy de esa obra que a MÍ me falta firmar, o {} (v403)."""
    a = st.session_state.get("auth", {}) or {}
    try:
        # v717 · con el LOGIN, como `timeclock.requisitos_salida`: sin él, un homónimo que firmó apagaba el aviso
        return prestart.pendiente_de_firma(pid, grupo, a.get("nombre") or a.get("usuario", ""),
                                           a.get("usuario", "")) or {}
    except Exception:
        return {}


@st.dialog(t(":material/draw: Sign today's Pre-Start"), width="small",
           on_dismiss=_ps_descartar)
@ui.avisa_si_ocupada                    # v768 · D3: `HojaOcupada` → el aviso
def _dialogo_firmar(obra: str, quien: str = ""):
    """Pop-up cuando la charla YA está hecha pero tú no la has firmado (v403)."""
    st.markdown(t("You have just clocked in to **{o}**. Today's safety talk is already recorded, "
                  "but **you are not among those who signed it**.", o=literal_md(obra)))
    st.caption(t("The attendee list is the record of who received the talk. Your "
                 "signature is added to that same Pre-Start, on an annex sheet with "
                 "its time.")
               + (f" {t('Recorded by')} {quien}." if quien else ""))
    _nota_salida(st.session_state.get("_ps_aviso"))
    c1, c2 = st.columns(2)
    if c1.button(t(":material/draw: Sign it now"), type="primary",
                 width="stretch", key="ps_dlgf_ir"):
        _pid = (st.session_state.get("_ps_aviso") or {}).get("pid", "")
        _ps_descartar()
        _ir_a_prestart(_pid)
    if c2.button(t("Not now"), width="stretch", key="ps_dlgf_no"):
        _ps_descartar()
        st.rerun()


def _nota_salida(aviso):
    """v717 · En la ventana que salta al fichar: que sin firmarlo no se podrá salir de la obra (la regla del motor).
    Solo si la obra lo pide (una oficina o un almacén, no)."""
    p = aviso or {}
    a = st.session_state.get("auth", {}) or {}
    if timeclock.requisitos_salida(str(p.get("pid", "")), p.get("grupo", "") or a.get("grupo", ""),
                                   a.get("nombre") or a.get("usuario", ""), a.get("usuario", "")):
        st.caption(t(":material/lock: You won't be able to clock out of this site until it is done and signed by "
                     "you."))


def en_prestart() -> bool:
    """¿Está ya en la pantalla del Pre-Start? (v665) El campo la tiene como sección («prestart»); la
    oficina, dentro de Herramientas. Ciclo 1: la ventana «Today's Pre-Start is missing» saltaba DENTRO
    del Pre-Start que se estaba rellenando y tapaba el formulario (2 veces)."""
    try:
        from core import home_ui as _h
        sec, sub = _h._donde(st.session_state.get("_admin_sec", ""))
    except Exception:
        return False
    return sec == "prestart" or (sec == "herramientas" and sub == "🦺 Pre-Start")


def aviso_prestart_pendiente(grupo: str = ""):
    """El modal, evaluado como CONDICIÓN de estado y no como evento de un solo uso.

    ⚠️ v375 — FALLO REAL, visto en producción y no en la mini-app: el modal salía y
    **se cerraba solo**. La v374 consumía la bandera con `pop`, así que se pintaba en
    esa pasada y desaparecía en la siguiente. Y en la app real SIEMPRE hay una pasada
    siguiente justo ahí: los cronómetros del sidebar son `components.html` y al
    MONTARSE disparan un rerun — y solo existen en el estado «fichado», que es
    exactamente cuando el modal debe verse. La mini-app no los tenía, por eso dio OK.
    Evaluándolo como condición, cualquier rerun lo vuelve a pintar.

    Se deja de mostrar cuando: se descarta (los dos botones y la X, vía `on_dismiss`)
    o el Pre-Start ya está hecho.

    ⚠️ Va llamada al TOP LEVEL del script (desde `app.py`), NO dentro de
    `with st.sidebar:`: en Streamlit manda el contenedor activo.
    """
    p = st.session_state.get("_ps_aviso") or {}
    pid, nombre = str(p.get("pid", "")), str(p.get("nombre", ""))
    if not pid or st.session_state.get(f"_ps_visto_{pid}"):
        return
    _g = grupo or p.get("grupo", "")
    # ⚠️ El `try` cubre SOLO la consulta, no el diálogo. Antes envolvía las dos cosas y
    # eso tenía un modo de fallo feo: si algo reventaba al pedir la firma, se caía al
    # diálogo de «Falta el Pre-Start» y se le decía a alguien que la charla no estaba
    # hecha cuando sí lo estaba — invitándole a emitir un SEGUNDO documento del día,
    # que es justo lo que v403 viene a evitar. Lo destapó el guardián de v375.
    try:
        _hecho = prestart.hecho_hoy(pid, _g)
    except Exception:
        _hecho = False
    if _hecho:
        # v403: «ya lo hicieron» dejó de ser motivo suficiente para callarse. Si la
        # charla está hecha pero yo no la firmé, el aviso no desaparece: cambia de
        # motivo. Hasta v402 aquí se hacía `pop` y quien llegaba después de la charla
        # no volvía a saber nada de ella.
        _pf = _pend_firma_de(pid, _g)          # ya devuelve {} si algo falla
        if not _pf:
            st.session_state.pop("_ps_aviso", None)
            return
        # ⚠️ v665 · dentro del Pre-Start, no: ya lo tiene delante (la ventana tapaba el formulario).
        # Al salir sin hacerlo, vuelve. True: con la charla pendiente tampoco toca el false car.
        if en_prestart():
            return True
        _dialogo_firmar(nombre or t("this site"), str(_pf.get("facilitador", "")))
        return True
    if en_prestart():                           # v665 · ídem
        return True
    _dialogo_prestart(nombre or t("this site"))
    return True


def _fc_descartar():
    """Deja de recordar el checklist de esta obra en lo que queda de sesión."""
    p = st.session_state.get("_fc_aviso") or {}
    pid = str(p.get("pid", ""))
    if pid:
        st.session_state[f"_fc_visto_{pid}"] = True
    st.session_state.pop("_fc_aviso", None)


def _falsecar_toca(pid, grupo) -> str:
    """Lo que ME toca hoy con el checklist de esa obra: `HACER`, `FIRMAR` o nada (v636)."""
    a = st.session_state.get("auth", {}) or {}
    try:
        return falsecar.pendiente_hoy(projects_data.get_project(pid) or {}, grupo,
                                      a.get("nombre") or a.get("usuario", ""), a.get("usuario", ""))
    except Exception:
        return ""                    # nunca estorbar por un fallo del aviso


@st.dialog(t(":material/verified: Today's false car check"), width="small",
           on_dismiss=_fc_descartar)
@ui.avisa_si_ocupada                    # v768 · D3: `HojaOcupada` → el aviso
def _dialogo_falsecar(obra: str, toca: str):
    """Pop-up del checklist diario (v636), igual que el del Pre-Start."""
    if toca == falsecar.FIRMAR:
        st.markdown(t("Today's false car check for **{o}** is already recorded, but **you have not "
                      "signed it**.", o=literal_md(obra)))
    else:
        st.markdown(t("**{o}** still has **no false car check** today. It has to be done before "
                      "using the false car.", o=literal_md(obra)))
    _nota_salida(st.session_state.get("_fc_aviso"))
    c1, c2 = st.columns(2)
    if c1.button(t(":material/verified: Do it now"), type="primary", width="stretch", key="fc_dlg_ir"):
        _pid = (st.session_state.get("_fc_aviso") or {}).get("pid", "")
        _fc_descartar()
        _ir_a_falsecar(_pid)
    if c2.button(t("Not now"), width="stretch", key="fc_dlg_no"):
        _fc_descartar()
        st.rerun()


def aviso_falsecar_pendiente(grupo: str = ""):
    """El modal del checklist, como CONDICIÓN de estado, igual que el del Pre-Start (v375).

    ⚠️ Solo con el Pre-Start de esa obra hecho y firmado (decisión del usuario: primero la charla):
    al terminarlo aparece este, y mientras tanto no tapa el formulario que se está rellenando.
    ⚠️ `app.py` lo llama solo si no se abrió el otro: Streamlit admite un diálogo por pasada.
    """
    p = st.session_state.get("_fc_aviso") or {}
    pid, nombre = str(p.get("pid", "")), str(p.get("nombre", ""))
    if not pid or st.session_state.get(f"_fc_visto_{pid}"):
        return
    _g = grupo or p.get("grupo", "")
    try:
        if not prestart.hecho_hoy(pid, _g) or _pend_firma_de(pid, _g):
            return
    except Exception:
        return
    _toca = _falsecar_toca(pid, _g)
    if not _toca:
        st.session_state.pop("_fc_aviso", None)
        return
    _dialogo_falsecar(nombre or t("this site"), _toca)


def _chip_prestart(pid, nombre_obra, grupo):
    """Recordatorio PERSISTENTE mientras falte el Pre-Start de esa obra.

    El modal se puede cerrar y perderse; esto se queda en el sidebar hasta que el
    Pre-Start esté hecho. `hecho_hoy` sale de registros ya cacheados (0 llamadas).
    """
    try:
        if prestart.hecho_hoy(pid, grupo):
            # v403: hecha pero sin mi firma → el chip sigue, con otro motivo
            if not _pend_firma_de(pid, grupo):
                return
            st.warning(t(":material/draw: Sign today's **Pre-Start** for this site."))
            if st.button(t(":material/draw: Sign"), width="stretch",
                         key="sb_ps_firmar"):
                _ir_a_prestart(pid)
            return
    except Exception:
        return                       # sin pre-starts configurados: no se estorba
    st.warning(t(":material/warning: Today's **Pre-Start** is missing on this site."))
    if st.button(t(":material/health_and_safety: Do it now"), width="stretch",
                 key="sb_ps_ir"):
        _ir_a_prestart(pid)


def _chip_falsecar(pid, grupo):
    """El mismo recordatorio para el checklist del false car (v636), solo mientras haga falta."""
    _toca = _falsecar_toca(pid, grupo)
    if _toca == falsecar.FIRMAR:
        st.warning(t(":material/draw: Sign today's **false car check**."))
        if st.button(t(":material/draw: Sign"), width="stretch", key="sb_fc_firmar"):
            _ir_a_falsecar(pid)
    elif _toca:
        st.warning(t(":material/warning: Today's **false car check** is missing."))
        if st.button(t(":material/verified: Do it now"), width="stretch", key="sb_fc_ir"):
            _ir_a_falsecar(pid)


@ui.avisa_si_ocupada                    # v768 · D3: fichar con la hoja ocupada → el aviso, no una traza
def render_sidebar_chrono():
    """FICHAJE en el sidebar: cronómetros en vivo + fichar y cerrar desde aquí (v374).

    v202 lo dejó como MIRADOR («solo muestra; el fichaje se gestiona en la pestaña»)
    y solo aparecía si ya estabas fichado — o sea, que para la acción más repetida
    del día había que ir a la sección. Ahora:
      · sin fichar → botón de tu asignación de hoy (1 toque) + selector del resto;
      · fichado    → los cronómetros + salir del proyecto / cerrar la jornada;
      · y el recordatorio del Pre-Start del día mientras falte.

    ⚠️ Todo mensaje va por `flash`: estas acciones terminan en `st.rerun()`, que
    descarta los deltas de la pasada (v365) — un `st.success` aquí no se vería nunca.
    """
    if not timeclock.is_configured():
        return
    a = st.session_state.get("auth", {})
    nombre  = a.get("nombre") or a.get("usuario") or ""
    usuario = a.get("usuario", "")
    grupo   = a.get("grupo", "")
    rol     = a.get("rol", "")
    if not (nombre or usuario):
        return
    try:
        sess = timeclock.open_sessions(nombre, grupo, usuario)
    except Exception:
        return
    gen = sess.get(timeclock.TIPO_GENERAL)
    prj = sess.get(timeclock.TIPO_PROYECTO)

    if en_timeclock():
        _sidebar_estado(gen, prj, bool(timeclock.olvidos(sess)))
    elif timeclock.olvidos(sess):
        _sidebar_olvido()
    elif gen or prj:
        _sidebar_fichado(nombre, usuario, grupo, gen, prj)
    else:
        _sidebar_sin_fichar(nombre, usuario, grupo, rol)
    st.markdown("---")


def en_timeclock() -> bool:
    """¿Está en la pantalla de Timeclock? (v717) La sección se llama igual para la oficina y para el campo."""
    try:
        from core import home_ui as _h
        return _h._donde(st.session_state.get("_admin_sec", ""))[0] == "fichaje"
    except Exception:
        return False


def _sidebar_olvido():
    """v621 · Una entrada de un día anterior abierta: ni cronómetro de 33 horas ni botones de
    cerrar «ahora». Lleva a Timeclock, que pide la hora real (`_aviso_olvido`)."""
    st.markdown(t("###### :material/schedule: TIME CLOCK"))
    st.warning(t(":material/warning: You have an entry from a previous day still open."))
    if st.button(t(":material/schedule: Close it now"), width="stretch", type="primary",
                 key="sb_tc_olvido"):
        from core.home_ui import navegar          # perezoso: evita el ciclo
        navegar("fichaje")


def _sidebar_fichado(nombre, usuario, grupo, gen, prj):
    """Estás fichado: cronómetros + las dos salidas + el aviso del Pre-Start."""
    st.markdown(t("###### :material/schedule: CLOCKED IN"))
    # v677 · DÓNDE y desde CUÁNDO, en texto (H8 del ciclo 3): desde cualquier otra pantalla solo se veía «CLOCKED IN» y
    # los botones; el nombre de la obra del cronómetro va dentro del dibujo, en 11 px y cortado
    # ⚠️ la hora de entrada por corchetes, como el resto del módulo: una sesión abierta siempre la trae
    if prj:
        st.caption(t(":material/apartment: {p} · since {h}", p=literal_md(prj.get("proyecto") or "—"),
                     h=str(prj["clock_in"])[11:16]))
    elif gen:
        st.caption(t(":material/schedule: Workday, no project · since {h}", h=str(gen["clock_in"])[11:16]))
    # ⚠️ v375: la etiqueta del cronómetro va DENTRO de HTML crudo (`components.html`),
    # donde `:material/...:` no es nada — es sintaxis de markdown de Streamlit. Desde
    # la migración de iconos (v233) se veía el literal «:material/schedule: Jornada»
    # en el sidebar. Se vio mirando la pantalla en producción, no leyendo el código.
    # ⚠️ v717 · de la obra no se sale sin su Pre-Start (y su checklist) firmados: el motor lo niega igual, aquí se dice
    _falta = (timeclock.falta_para_salir(str(prj.get("proyecto_id", "") or ""), grupo, nombre, usuario)
              if prj else [])
    if gen:
        _chrono_mini(gen["clock_in"], t("Workday"), _AZUL, "sb_chrono_gen")
    if prj:
        _chrono_mini(prj["clock_in"], str(prj.get("proyecto") or t("Project")), _VERDE, "sb_chrono_prj")
        if st.button(t(":material/cancel: Leave the project"), width="stretch",
                     key="sb_tc_prj_out", disabled=bool(_falta)):
            ok, msg = timeclock.clock_out(nombre, grupo,
                                          tipo=timeclock.TIPO_PROYECTO, usuario=usuario)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
    if gen:
        _lbl = (t("Close the workday") if not prj else t("Close workday and project"))
        if st.button(f":material/logout: {_lbl}", width="stretch",
                     key="sb_tc_gen_out", disabled=bool(_falta)):
            ok, msg = timeclock.cerrar_jornada(nombre, grupo, usuario)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
    if _falta:
        st.caption(":material/lock: " + timeclock.msg_salida(_falta))
    if prj:
        _chip_prestart(str(prj.get("proyecto_id", "") or ""),
                       str(prj.get("proyecto", "") or ""), grupo)
        _chip_falsecar(str(prj.get("proyecto_id", "") or ""), grupo)


def _sidebar_estado(gen, prj, olvido):
    """v717 · D2 del usuario: en la PROPIA pantalla de Timeclock el menú lateral solo dice el estado. Repetía los dos
    cronómetros y las dos salidas que la pantalla enseña al lado (en el escritorio, la misma cosa dos veces)."""
    st.markdown(t("###### :material/schedule: CLOCKED IN") if (gen or prj) and not olvido
                else t("###### :material/schedule: TIME CLOCK"))
    if olvido:
        st.caption(t(":material/warning: An entry from a previous day is still open: close it on this screen."))
    elif prj:
        st.caption(t(":material/apartment: {p} · since {h}", p=literal_md(prj.get("proyecto") or "—"),
                     h=str(prj["clock_in"])[11:16]))
    elif gen:
        st.caption(t(":material/schedule: Workday, no project · since {h}", h=str(gen["clock_in"])[11:16]))
    else:
        st.caption(t("Not clocked in"))


def _sidebar_sin_fichar(nombre, usuario, grupo, rol):
    """Sin fichar: la asignación de hoy a un toque, y el resto en un selector.

    ⚠️ El proyecto SIEMPRE de una lista y sin preselección silenciosa (v139/v150):
    escribirlo a mano dejaba el `ProyectoID` vacío y esas horas se caían del costo
    de mano de obra sin ningún aviso (v145).
    """
    st.markdown(t("###### :material/schedule: TIME CLOCK"))
    try:
        proys, _propios = _proyectos_para(rol, usuario, grupo)
    except Exception:
        proys = []
    if not proys:
        # Sin obras que imputar, al menos que pueda abrir su jornada (el tiempo pagado).
        if st.button(t(":material/play_circle: Open workday"), width="stretch",
                     type="primary", key="sb_tc_gen_in"):
            ok, msg = timeclock.clock_in(nombre, "", "", grupo,
                                         tipo=timeclock.TIPO_GENERAL, usuario=usuario)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
        return

    from core import projects as _P
    # ⚠️ v667 · con el ID y «location» a la vista: aquí se elige DÓNDE se trabaja (`etiqueta_con_id`)
    idmap = {_lbl: _pid for _pid, _lbl in _P.etiqueta_con_id(proys).items()}
    # ⚠️ El NOMBRE limpio va aparte de la etiqueta: la etiqueta puede llevar el ID
    # detrás (`prueba (PRJ-0007)`) y `fichar_proyecto` lo escribe TAL CUAL en la
    # columna `Proyecto` de la hoja — el fallo que v308 tuvo que corregir.
    nom_de = {str(p.get("ID", "")): str(p.get("Name", "")) for p in proys}

    # ── Atajo: tu asignación de hoy (del tablero) ──
    # Acción EXPLÍCITA (dice a qué fichará), no una preselección silenciosa (v138).
    _hechos = set()
    try:
        from core import roster
        if roster.is_configured():
            for _a in roster.asignaciones_dia(grupo, usuario):
                _rpid = (_a or {}).get("proyecto_id", "")
                if not _rpid or _rpid in _hechos or _rpid not in idmap.values():
                    continue
                _hechos.add(_rpid)
                if st.button(f"{t(':material/check_circle: Clock in to')} {_a['etiqueta']}",
                             width="stretch", type="primary",
                             key=f"sb_tc_roster_{_rpid}"):
                    _fichar(nombre, nom_de.get(_rpid, ""), grupo, usuario, _rpid)
    except Exception:
        pass
    if _hechos:
        st.caption(t("Your assignment for today. A different site?"))

    # v621 · Con UNA sola obra propia, un toque: como en la pantalla (v480), que aquí seguía
    # pidiendo elegir de una lista de uno.
    if _propios and len(idmap) == 1 and not _hechos:
        _lbl1, _p1 = next(iter(idmap.items()))
        if st.button(f"{t(':material/check_circle: Clock in to')} {literal_md(_lbl1)}",
                     width="stretch", type="primary", key="sb_tc_solo"):
            _fichar(nombre, nom_de.get(_p1, ""), grupo, usuario, _p1)
        return

    # v707 · en UNA fila, el selector (sin etiqueta: el título «TIME CLOCK» ya lo dice) y el botón: eran tres alturas
    # (etiqueta, selector y botón) y el fichaje empujaba el menú hacia abajo (decisión del usuario al repasar el marco)
    _c_sel, _c_bot = st.columns([3, 2], vertical_alignment="bottom", gap="small")
    with _c_sel:
        _pid = ui.elegir(t("Project"), idmap, key="sb_tc_prj_sel", vacio=t("— pick the site —"),
                         label_visibility="collapsed")
    if _c_bot.button(t(":material/check_circle: Clock in"), width="stretch",
                     type=("secondary" if _hechos else "primary"),
                     key="sb_tc_prj_in", disabled=(_pid is None)):
        _fichar(nombre, nom_de.get(_pid, ""), grupo, usuario, _pid)


def nota_obra(pid, grupo="") -> str:
    """Lo que hay que saber al fichar en esa obra, o "" (v677, H7 del ciclo 3): que aún no ha empezado («This job
    starts on Mon 16/11/2026») o que está en pausa. Sin bloquear —puede ser una visita antes de empezar—, pero que no se
    impute en silencio a una obra que no está en marcha."""
    try:
        p = projects_data.get_project(pid) or {}
    except Exception:
        return ""
    # v728 · se ficha en una obra o en un trabajo (JOB-####): el aviso dice cuál de los dos
    _job = projects_data.es_trabajo(pid)
    if str(p.get("Status", "")) == "On hold":
        return (t(":material/pause_circle: This job is on hold: these hours go to a paused job.") if _job else
                t(":material/pause_circle: This project is on hold: these hours go to a paused project."))
    from core.num import dmy as _dmy, parse_date as _pd
    _ini = _pd(p.get("StartDate"))
    if _ini and _ini > clock.today(grupo):
        _dd = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[_ini.weekday()]
        if _job:
            return t(":material/event_upcoming: This job starts on {d}: these hours go to a job that hasn't started yet.",
                     d=f"{t(_dd)} {_dmy(_ini)}")
        return t(":material/event_upcoming: This project starts on {d}: these hours go to a project that hasn't started yet.",
                 d=f"{t(_dd)} {_dmy(_ini)}")
    return ""


def nota_credenciales(pid, grupo, usuario) -> str:
    """v694 · H4 del ciclo 6: fichar en una obra que exige una credencial que esta persona no cumple. Avisa, no
    bloquea (decisión del ciclo 1: avisar, no impedir). La oficina lo veía al asignar; el campo, nada."""
    try:
        from core import credentials as CR
        if not CR.is_configured():
            return ""
        _m = CR.incumplidas(usuario, CR.requeridos_de(projects_data.get_project(pid) or {}))
    except Exception as e:
        logger.warning("nota_credenciales %s: %s", pid, e)
        return ""
    if not _m:
        return ""
    if projects_data.es_trabajo(pid):                  # v728 · un trabajo (Cages, Scaffolding…) también exige
        return t(":material/badge: This job requires certificates you don't meet: {x}. Tell the office before doing "
                 "that work.", x=CR.texto_incumplidas(_m))
    return t(":material/badge: This project requires certificates you don't meet: {x}. Tell the office before doing "
             "that work.", x=CR.texto_incumplidas(_m))


def _fichar(nombre, nom_obra, grupo, usuario, pid):
    """Ficha al proyecto y deja pendiente el aviso del Pre-Start si falta.

    ⚠️ El aviso se deja como BANDERA y lo pinta `aviso_prestart_pendiente()` en la
    pasada siguiente: abrir el modal aquí no serviría de nada porque el
    `st.rerun()` de abajo descarta los deltas de esta pasada (v365).
    """
    ok, msg, auto = timeclock.fichar_proyecto(nombre, nom_obra, grupo, usuario, pid)
    if not ok:
        st.error(msg)
        return
    flash.exito(msg + (t("  :material/schedule: Your workday was opened too.") if auto else ""))
    _nota = nota_obra(pid, grupo)            # v677 · H7 del ciclo 3
    if _nota:
        flash.aviso(_nota)
    _nc = nota_credenciales(pid, grupo, usuario)     # v694 · H4 del ciclo 6
    if _nc:
        flash.aviso(_nc)
    # v694 · H5 del ciclo 6: «My projects» abre ESTA obra en la pasada siguiente (solo se elegía sola la primera vez)
    st.session_state["_fieldproj_pending"] = str(pid)
    _armar_aviso_prestart(pid, nom_obra, grupo)
    st.rerun()


def _armar_aviso_prestart(pid, nom_obra, grupo):
    """Deja pendiente el modal «falta el Pre-Start» de la obra a la que se acaba de fichar.

    ⚠️ v546 · Fichar es UNA acción y se avisa igual venga de donde venga (decisión del
    usuario): hasta aquí solo el menú lateral (v374) dejaba la bandera; fichar desde la
    pantalla de Fichaje —el selector, la obra única, el atajo del roster o «Switch»— no
    sacaba el modal (visto en producción).
    """
    try:
        # v726 · un TRABAJO cuyo tipo no pide Pre-Start (una entrega) no saca el aviso: tampoco se lo pide al salir
        if projects_data.es_trabajo(pid):
            from core import jobs as _JB
            if not _JB.necesita_prestart(_JB.get(pid)):
                return
        if not prestart.hecho_hoy(pid, grupo):
            st.session_state["_ps_aviso"] = {"pid": pid, "nombre": nom_obra, "grupo": grupo}
            # Re-armar: si lo descartaste antes y vuelves a fichar aquí, se recuerda.
            st.session_state.pop(f"_ps_visto_{pid}", None)
    except Exception:
        pass                          # sin pre-starts configurados: no se estorba
    # v636 · El checklist va por su cuenta: hay que recordarlo aunque la charla ya esté hecha.
    if _falsecar_toca(pid, grupo):
        st.session_state["_fc_aviso"] = {"pid": pid, "nombre": nom_obra, "grupo": grupo}
        st.session_state.pop(f"_fc_visto_{pid}", None)


def _es_hoy(clock_in_str) -> bool:
    try:
        return (datetime.strptime(str(clock_in_str), timeclock.FMT).date()
                == clock.now().date())
    except Exception:
        return True


def _privacidad():
    """⚠️ v621 · Decía que la oficina solo veía el resumen del grupo, y era falso: ve las horas de
    cada persona, en qué obra está y cuánto lleva fichada en vivo. Es un compromiso escrito hacia
    quien ficha."""
    st.caption(t(":material/lock: Other workers cannot see your time entries. The office sees "
                 "your hours and the sites you clock in to."))


def _aviso_olvido(nombre, grupo, usuario, sess) -> bool:
    """Sesión abierta de un día anterior: la cierra a la hora que el usuario indique. True si hay.

    Cerrarla «ahora» registraría como trabajadas todas las horas de la noche que
    nadie hizo. Por eso se pide la hora REAL de fin (v164) y se cierra con ella.
    """
    from datetime import datetime as _dt, timedelta as _td
    stale = timeclock.olvidos(sess)
    if not stale:
        return False
    lineas, ci_min, ci_max = [], None, None
    _sin = {}                       # v717 · R3: {tipo: lo que faltaba firmar ese día en esa obra}
    for tipo, s in stale.items():
        etq = (t("general workday") if tipo == timeclock.TIPO_GENERAL
               else f"{t('project')} «{literal_md(s['proyecto'] or '—')}»")
        # v621 · la fecha DD/MM/YYYY, como en toda la app: salía tal cual se guarda
        _ln = f"- **{etq}** {t('open since')} **{timeclock._ts_legible(s['clock_in'])}**"
        if tipo == timeclock.TIPO_PROYECTO:
            _sin[tipo] = _falta_ese_dia(s, grupo, nombre, usuario)
            if _sin[tipo]:
                _ln += f" · :orange[{_texto_falta(_sin[tipo])}]"
        lineas.append(_ln)
        try:
            # ⚠️ NO llamar `t` a esta variable: taparía la función de idioma en el
            # ámbito ENTERO de la función y las etiquetas de arriba darían
            # UnboundLocalError (el fallo del glosario de v437).
            _ci = _dt.strptime(s["clock_in"], timeclock.FMT)
            ci_min = _ci if ci_min is None or _ci < ci_min else ci_min
            ci_max = _ci if ci_max is None or _ci > ci_max else ci_max
        except Exception:
            pass
    st.warning(t(":material/warning: You have time entries from a previous day **still open**:\n")
               + "\n".join(lineas)
               + t("\n\nClose them stating **what time you actually finished** — "
                   "otherwise the overnight hours would count as worked.")
               + (t("\n\nThe office will see what was not signed that day when it reviews the time.")
                  if any(_sin.values()) else ""))
    sugerido = (min(max(ci_min + _td(hours=8), ci_max + _td(minutes=1)), clock.now())
                if ci_min else clock.now())
    c1, c2 = st.columns(2)
    # v771 · con los fichajes olvidados en la clave: tras cerrar uno, el siguiente nacía con el día y la hora del anterior
    _kolv = edicion.huella(sorted(str(s["clock_in"]) for s in stale.values()))
    d_fin = c1.date_input(t("Day you finished"), value=sugerido.date(), key=f"olv_d_{_kolv}", format="DD/MM/YYYY")
    t_fin = c2.time_input(t("Time"), value=sugerido.time().replace(second=0, microsecond=0),
                          key=f"olv_t_{_kolv}")
    fin = datetime.combine(d_fin, t_fin)
    # ⚠️ v621 · Después de la ÚLTIMA entrada: la jornada y la obra se cierran a la misma hora, y
    # antes de la de la obra (que empieza después) esta quedaría con horas negativas.
    ok_rango = ci_max is not None and ci_max < fin <= clock.now()
    if not ok_rango:
        st.caption(t(":orange[:material/warning:] The finish time must be between the clock-in and now."))
    if st.button(t(":material/cancel: Close forgotten session"), key="olv_btn", width="stretch",
                 disabled=not ok_rango):
        _mal, _sin_nota = [], False
        for tipo in stale:
            _s = stale[tipo]
            _ok, _m = timeclock.clock_out(nombre, grupo, tipo=tipo, usuario=usuario,
                                          out_ts=fin)
            if not _ok:
                _mal.append(_m)
            # ⚠️ Se anota DESPUÉS de cerrar y su fallo no deshace el cierre: la
            # sesión ya estaba sangrando horas contra el reloj y pararla es lo
            # urgente. Si el apunte falla, queda en el log (criterio de v342).
            if _ok and not _anotar(
                    grupo, usuario, nombre, tipo, _s.get("proyecto", ""),
                    correcciones.CAMPO_OUT, "", fin.strftime(timeclock.FMT),
                    motivo=t("Forgotten clock out (session left open)")
                    + (f" · {_texto_falta(_sin[tipo])}" if _sin.get(tipo) else "")):
                _sin_nota = True
        # ⚠️ v621 · El «cerrado» se decía aunque el cierre hubiera fallado.
        if _mal:
            flash.error(_mal[0])
        elif _sin_nota:
            flash.aviso(t("Session closed at the time given.") + " "
                        + t("The time was changed, but the note for your supervisor was not saved: tell them."))
        else:
            flash.exito(t("Session closed at the time given. Your supervisor will review it."))
        st.rerun()
    return True


def _falta_ese_dia(s, grupo, nombre, usuario) -> list:
    """v717 · R3: lo que esa persona no firmó EL DÍA de esa entrada de obra olvidada (`timeclock.falta_para_salir` con
    ese día). El olvido se cierra igual —exigirlo obligaría a hacer al día siguiente un documento de seguridad con fecha
    de ayer, y quien no pudiera no volvería a fichar—: lo que falta va en la corrección que revisa la oficina."""
    try:
        _d = datetime.strptime(str(s.get("clock_in", "")), timeclock.FMT).date()
    except (TypeError, ValueError):
        return []
    return timeclock.falta_para_salir(str(s.get("proyecto_id", "") or ""), grupo, nombre, usuario, dia=_d)


def _texto_falta(falta) -> str:
    """«without that day's Pre-Start signed» y sus variantes: lo que se lee en el aviso y en la corrección."""
    _d = {r.get("doc") for r in (falta or [])}
    if _d >= {timeclock.DOC_PRESTART, timeclock.DOC_FALSECAR}:
        return t("without that day's Pre-Start and false car check signed")
    if timeclock.DOC_FALSECAR in _d:
        return t("without that day's false car check signed")
    return t("without that day's Pre-Start signed")


def _sesiones_de_hoy(nombre, grupo, usuario) -> list:
    """Los fichajes de HOY de esta persona, abiertos o cerrados."""
    try:
        return [r for r in timeclock.mis_fichajes(nombre, grupo, usuario, limite=20)
                if _es_hoy(r.get("entrada"))]
    except Exception as e:
        logger.warning("_sesiones_de_hoy: %s", e)
        return []


def _corregir_horas(nombre, grupo, usuario, sess):
    """«Se me olvidó fichar»: poner la hora REAL de entrada o de salida.

    Decisiones del usuario (v461): la hora nueva **se aplica ya** y el
    administrador la revisa después; y **solo el mismo día** — lo de ayer ya no se
    toca aquí (la excepción es cerrar una sesión que sigue ABIERTA, que hace
    `_aviso_olvido`, porque esa sigue acumulando horas contra el reloj).
    """
    _hoy = _sesiones_de_hoy(nombre, grupo, usuario)
    _gen = sess.get(timeclock.TIPO_GENERAL)
    _prj = sess.get(timeclock.TIPO_PROYECTO)
    # ⚠️ v546 · CON clave. Sin ella, cuando el aviso verde de arriba aparece o se va
    # (cada acción deja uno, por `flash`), Streamlit crea el desplegable de nuevo y nace
    # CERRADO: tras poner la hora había que reabrirlo para llegar al botón (visto 3 veces
    # en producción; comprobado en una mini-app 1.64 que con clave sigue abierto).
    with st.expander(t("Did you forget to clock in or out?"),
                     icon=":material/schedule_send:", key="tc_corregir"):
        st.caption(t("Put the time you actually started or finished. It applies "
                     "right away and your supervisor reviews it. Today only."))
        # ── (a) Empecé antes de fichar y AÚN NO he fichado ──
        if not _gen and not _prj:
            st.markdown(t("**I started earlier and had not clocked in**"))
            _c1, _c2 = st.columns([2, 1])
            _t0 = _c1.time_input(t("Time I actually started"),
                                 value=clock.now(grupo).time().replace(second=0,
                                                                      microsecond=0),
                                 key="cor_in_t")
            _ini = datetime.combine(clock.today(grupo), _t0)
            _ok_ini = _ini < clock.now(grupo)
            if not _ok_ini:
                st.caption(t(":orange[:material/warning:] That time is still to come."))
            if _c2.button(t(":material/play_circle: Open workday at that time"),
                          key="cor_in_btn", width="stretch", disabled=not _ok_ini):
                _ok, _msg = timeclock.clock_in(
                    nombre, "", "", grupo, tipo=timeclock.TIPO_GENERAL,
                    usuario=usuario, in_ts=_ini)
                if _ok:
                    if _anotar(grupo, usuario, nombre, timeclock.TIPO_GENERAL, "",
                               correcciones.CAMPO_IN,
                               clock.now(grupo).strftime(timeclock.FMT),
                               _ini.strftime(timeclock.FMT),
                               motivo=t("Forgot to clock in")):
                        flash.exito(t("Clocked in at the time given. Your supervisor "
                                      "will review it."))
                    else:
                        flash.aviso(t("Clocked in at the time given.") + " "
                                    + t("The time was changed, but the note for your supervisor was not saved: tell them."))
                else:
                    flash.error(_msg)
                st.rerun()
        # ── (b) Ya fiché, pero con la hora equivocada ──
        if not _hoy:
            return
        st.markdown(t("**Fix the time of one of today's entries**"))
        _et = {}
        for _i, _r in enumerate(_hoy):
            _lab = (f"{_r.get('proyecto') or t('Workday (general)')} · "
                    f"{str(_r.get('entrada'))[11:16]}"
                    + (f" → {str(_r.get('salida'))[11:16]}" if _r.get('salida')
                       else f" → {t('open')}"))
            # ⚠️ Dos fichajes del mismo proyecto entrados en el MISMO minuto dan
            # la misma etiqueta, y un dict la colapsa: una de las dos filas
            # quedaría IMPOSIBLE de corregir, sin ningún error. Es el fallo de
            # v147/v150/v413 — una clave hecha con datos del usuario tiene que ser
            # única DE VERDAD o pierde filas en silencio.
            if _lab in _et:
                _lab = f"{_lab}  ({_i + 1})"
            _et[_lab] = _r
        _sel = ui.elegir(t("Entry"), list(_et), key="cor_sel")
        if not _sel:
            return
        _r = _et[_sel]
        # ⚠️ Solo se ofrece corregir la SALIDA si existe: en una sesión abierta la
        # salida se pone al cerrar, y ofrecer las dos invitaría a inventarse una.
        _campos = [correcciones.CAMPO_IN] + ([correcciones.CAMPO_OUT]
                                             if _r.get("salida") else [])
        # v621 · Con una sola opción no hay nada que preguntar; con dos, el segmentado de la app.
        _cual = (st.radio(t("What was wrong?"), _campos, horizontal=True, key="cpxseg_cor_campo",
                          format_func=lambda c: t(c)) if len(_campos) > 1 else _campos[0])
        _act = str(_r.get("entrada") if _cual == correcciones.CAMPO_IN
                   else _r.get("salida"))
        try:
            _base = datetime.strptime(_act, timeclock.FMT)
        except Exception:
            st.caption(t("That entry has an unreadable time; ask your supervisor."))
            return
        _c1, _c2 = st.columns([2, 1])
        _nt = _c1.time_input(t("Correct time"), value=_base.time().replace(
            second=0, microsecond=0),       # v771 · la hora es de ESE fichaje y de ese campo: al elegir otro, seguía la anterior
            key="cor_new_t_" + edicion.huella(_r.get("entrada"), _r.get("proyecto"), _cual, _act))
        _nuevo = datetime.combine(clock.today(grupo), _nt)
        _motivo = st.text_input(t("Why (optional)"), key="cor_motivo",
                                placeholder=t("I forgot to clock in on arrival…"))
        # La entrada no puede ir por delante de la salida ni al revés.
        _otro = (_r.get("salida") if _cual == correcciones.CAMPO_IN
                 else _r.get("entrada"))
        _valido = _nuevo <= clock.now(grupo)
        if _valido and _otro:
            try:
                _o = datetime.strptime(str(_otro), timeclock.FMT)
                _valido = (_nuevo < _o if _cual == correcciones.CAMPO_IN
                           else _nuevo > _o)
            except Exception:
                pass
        if not _valido:
            st.caption(t(":orange[:material/warning:] The clock in must come before "
                         "the clock out, and neither can be in the future."))
        # ⚠️ v663 · una entrada de OBRA no puede salirse de su jornada (el motor lo impide,
        # `timeclock.fuera_de_jornada`). Si la hora nueva la saca, se ofrece mover también la
        # jornada: en el ciclo 1 la obra quedó en 14:30 con la jornada en 14:48 y se cargaron a
        # la obra 0,48 h con 0,17 h pagadas.
        _jor, _mover = _jornada_que_sale(_hoy, _r, _cual, _nuevo), False
        if _jor and _valido:
            _hj = str(_jor.get("entrada" if _cual == correcciones.CAMPO_IN else "salida"))[11:16]
            _mover = st.checkbox(
                (t("Move the workday start to {n} too (it started at {h})")
                 if _cual == correcciones.CAMPO_IN else
                 t("Move the workday end to {n} too (it ended at {h})")).replace(
                    "{n}", _nuevo.strftime("%H:%M")).replace("{h}", _hj),
                value=True, key="cor_mover_jornada")
        if st.button(t(":material/save: Apply the correct time"), key="cor_btn",
                     width="stretch", disabled=not _valido):
            _jornada_sin_nota = False
            if _jor and _mover:
                _jact = str(_jor.get("entrada" if _cual == correcciones.CAMPO_IN else "salida"))
                _okj, _msgj = timeclock.corregir_fichaje(
                    grupo=grupo, usuario=usuario, nombre=nombre, tipo=timeclock.TIPO_GENERAL,
                    campo=_cual, valor_actual=_jact, valor_nuevo=_nuevo)
                if not _okj:
                    flash.error(_msgj)
                    st.rerun()
                _jornada_sin_nota = not _anotar(
                    grupo, usuario, nombre, timeclock.TIPO_GENERAL, "",
                    _cual, _jact, _nuevo.strftime(timeclock.FMT), motivo=_motivo)
            _ok, _msg = timeclock.corregir_fichaje(
                grupo=grupo, usuario=usuario, nombre=nombre,
                tipo=_r.get("tipo"), campo=_cual, valor_actual=_act,
                valor_nuevo=_nuevo)
            if _ok:
                if _anotar(grupo, usuario, nombre, _r.get("tipo"), _r.get("proyecto", ""),
                           _cual, _act, _nuevo.strftime(timeclock.FMT), motivo=_motivo) and not _jornada_sin_nota:
                    flash.exito(t("Time corrected. Your supervisor will review it."))
                else:
                    flash.aviso(t("Time corrected.") + " "
                                + t("The time was changed, but the note for your supervisor was not saved: tell them."))
            else:
                flash.error(_msg)
            st.rerun()


def _jornada_que_sale(hoy, r, campo, nuevo):
    """La JORNADA de hoy de la que se saldría la entrada de obra `r` con la hora `nuevo`, o None (v663)."""
    if str(r.get("tipo", "")) != timeclock.TIPO_PROYECTO:
        return None
    try:
        p0 = datetime.strptime(str(r.get("entrada")), timeclock.FMT)
    except (TypeError, ValueError):
        return None
    for g in hoy:
        if str(g.get("tipo", "")) != timeclock.TIPO_GENERAL:
            continue
        try:
            g0 = datetime.strptime(str(g.get("entrada")), timeclock.FMT)
            g1 = (datetime.strptime(str(g.get("salida")), timeclock.FMT) if g.get("salida")
                  else datetime.max)
        except (TypeError, ValueError):
            continue
        if not (g0 <= p0 <= g1):
            continue
        if campo == correcciones.CAMPO_IN and nuevo < g0:
            return g
        if campo == correcciones.CAMPO_OUT and g.get("salida") and nuevo > g1:
            return g
        return None
    return None


def _proyectos_para(rol, usuario, grupo):
    """Proyectos que esta persona puede fichar. Devuelve (lista, son_suyos).

    ⚠️ Siempre una LISTA, nunca texto libre. Escribir el proyecto a mano dejaba
    el `ProyectoID` vacío (v145) y entonces las horas dependían de que el nombre
    coincidiera exacto: con un dedazo **no contaban para ningún proyecto** y
    desaparecían del costo de mano de obra, sin ningún aviso.

    ⚠️ v422 — quién puede fichar en una LOCALIZACIÓN interna (oficina/almacén), que es
    distinto de quién puede fichar en una obra. Dos vías, y solo dos:

      1. **Perfil de oficina** = estar asignado de forma permanente a ella
         (`CampoAsignados`). No hay rol nuevo ni columna nueva: el mecanismo que ya
         decide qué proyectos ve cada quien sirve igual, y un almacenero no puede ser
         rol `administrador` porque vería las finanzas.
      2. **Asignado puntualmente por la planificación**: si el roster le pone hoy esa
         localización, la ve HOY. Se añade aquí, al selector, y no solo como el botón
         de atajo — si no, quien pasa la mañana en el almacén tiene que acordarse de
         pulsarlo antes de que el día avance.

    ⚠️ Y el FALLBACK deja de regalarlas: un usuario de campo sin ninguna asignación
    recibía **todos** los proyectos del grupo, así que la oficina se le colaría a
    cualquiera. Ese agujero ya existía para las obras; aquí se cierra al menos para lo
    interno, que es lo que se acaba de crear.
    """
    # ⚠️ v667 · ni completadas, ni canceladas, ni localizaciones cerradas: ahí no se trabaja (ciclo 1: la
    # oficina las veía al fichar). UN sitio para la barra lateral y la pantalla de Fichaje.
    def _abiertas(lst):
        return [p for p in lst if str(p.get("Status", "")) not in projects_data.CERRADAS]
    try:
        _hoy = _asignadas_hoy(usuario, grupo)
        if rol == "field":
            # v726 · y sus TRABAJOS (es de su cuadrilla): fichar en una entrega o en un andamio imputa sus horas a él
            asignados = projects_data.list_projects_for_field(
                usuario, grupo=grupo, incluir_internos=True, incluir_trabajos=True)
            if asignados or _hoy:
                return _abiertas(_mezclar(asignados, _hoy)), True
            # Sin nada asignado: las obras del grupo, NUNCA las localizaciones.
            return _abiertas(projects_data.list_projects(grupo=grupo)), False
        # Gestión (administrador/propietario) sí ficha en la oficina.
        if rol == "owner":
            return _abiertas(projects_data.list_projects(incluir_internos=True, incluir_trabajos=True)), True
        return _abiertas(projects_data.list_projects(grupo=grupo, incluir_internos=True,
                                                     incluir_trabajos=True)), True
    except Exception:
        return [], True


def _asignadas_hoy(usuario, grupo) -> list:
    """Proyectos que el ROSTER le asigna hoy a esta persona (v422).

    Es la segunda vía de acceso a una localización: «asignado en un momento
    particular mediante la planificación». Sale de `roster.asignaciones_dia`, el
    mismo dato que ya alimenta el atajo de v274/v374 → **0 lecturas nuevas**.
    """
    out = []
    try:
        from core import roster
        if not roster.is_configured():
            return []
        for _a in roster.asignaciones_dia(grupo, usuario):
            _pid = str(_a.get("proyecto_id") or "").strip()
            if not _pid:
                continue
            _p = projects_data.get_project(_pid)
            if _p and str(_p.get("Group", "")) == str(grupo):
                out.append(_p)
    except Exception:
        return []
    return out


def _mezclar(a, b) -> list:
    """Une dos listas de proyectos sin repetir, conservando el orden (a manda)."""
    vistos, out = set(), []
    for p in list(a) + list(b):
        pid = str(p.get("ID", ""))
        if pid and pid not in vistos:
            vistos.add(pid)
            out.append(p)
    return out


def _fila_hist(f) -> dict:
    """Un fichaje en una fila que quepa en el móvil (v621): antes salían Tipo y Obra delante, y la
    entrada, la salida y las horas se quedaban fuera de la pantalla a 375 px. La obra va la
    última, y la salida lleva su día si no es el de la entrada (decía solo «16:23» del día siguiente)."""
    _e, _s = f["entrada"], f["salida"]
    _h = _s[11:16] if _s[:10] == _e[:10] else f"{_s[8:10]}/{_s[5:7]} {_s[11:16]}"
    return {t("Day"): f"{_e[8:10]}/{_e[5:7]}",
            t("Time"): f"{_e[11:16]} → {_h if _s else t('in progress')}",
            t("Hours"): timeclock.hm(f["horas"]) if _s else "—",       # v717 · D1: como el reloj
            t("Entry"): f["proyecto"] or t("Workday")}


# ═════════════════════════════════════════════════════════════════
# La pantalla (v717 · diseño visual, parte 4; maqueta aprobada el 01/12/2026)
# ═════════════════════════════════════════════════════════════════
# Cabecera · el RELOJ en una caja (el estado y lo que se hace ahora) | HOY (cuatro cifras sin caja, que se pulsan, y lo
# cargado a cada obra) · abajo, lo de días pasados («Your latest time entries» | «Did you forget…»). Medido en la
# maqueta, a 375×812 como el campo: sin fichar, de 4 botones azules a 2 y la 1ª asignación de y=605 a y≈250; fichado,
# «Leave the site» de y=798 a y=485.
DIAS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
ALTO_TOQUE = 44       # lo que se toca en el reloj: con el dedo, en la obra (manual § 8: 36 como mínimo, 44 lo ideal)
# v718 · las cifras de «Today» van de una en una solo por debajo de 280 px de caja. Con 340 (v717), en el teléfono
# (caja de 310 px) salían de una en una y en la maqueta van de dos en dos; la etiqueta más larga mide 105 px y la
# columna deja 123. Un teléfono de 320 px (caja de 256) sí las apila: ahí no caben.

_CSS_TC = f"""<style>
.tc-head .tit{{font-size:{theme.FS_H3}px;font-weight:800;color:{theme.MARINO};line-height:1.2}}
.tc-head .sub{{font-size:{theme.FS_MD}px;color:{theme.GRIS_TXT};margin-top:2px}}
.st-key-tc_top{{border-bottom:1px solid {theme.BORDE};padding-bottom:8px;margin-bottom:4px}}
.st-key-tc_clock,.st-key-tc_today{{background:#fff;border:1px solid {theme.BORDE};border-radius:10px;padding:12px 16px}}
.st-key-tc_clock{{border-left:4px solid var(--tc-acc,{theme.GRIS_SUAVE})}}
.tc-lbl{{font-size:{theme.FS_XS}px;font-weight:700;color:{theme.GRIS_TXT};text-transform:uppercase;letter-spacing:.05em}}
.tc-lbl b{{color:var(--tc-acc,{theme.GRIS_TXT})}}
.tc-site{{font-size:{theme.FS_XL}px;font-weight:800;color:{theme.TXT};line-height:1.25;margin-top:2px}}
.tc-note{{font-size:{theme.FS_SM}px;color:{theme.GRIS_TXT};line-height:1.4}}
.tc-h{{font-size:{theme.FS_XL}px;font-weight:800;color:{theme.TXT};margin:0}}
.tc-hrow{{display:flex;justify-content:space-between;align-items:baseline;gap:2px 12px;flex-wrap:wrap;margin-bottom:4px}}
.tc-cap{{font-size:{theme.FS_SM}px;color:{theme.GRIS_TXT}}}
.tc-bar{{display:flex;align-items:center;gap:10px;margin:4px 0;font-size:{theme.FS_MD}px}}
.tc-bar .n{{flex:0 1 46%;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:{theme.TXT}}}
.tc-bar .t{{flex:1;height:8px;background:{theme.PISTA};border-radius:20px}}
.tc-bar .t div{{height:8px;background:{theme.VERDE};border-radius:20px}}
.tc-bar .h{{flex:none;width:64px;text-align:right;font-weight:700;color:{theme.TXT}}}
.st-key-tc_clock [data-testid="stButton"] button{{min-height:{ALTO_TOQUE}px!important}}
[class*="st-key-tc_roster_in_"] button p,.st-key-tc_prj_solo button p{{font-size:{theme.FS_LG}px!important;font-weight:700!important}}
.st-key-tc_figs{{container-type:inline-size}}
.st-key-tc_figs [data-testid="stHorizontalBlock"]{{flex-wrap:wrap!important;row-gap:.3rem!important}}
.st-key-tc_figs [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{{flex:0 1 calc(50% - 1rem)!important;
  min-width:calc(50% - 1rem)!important;width:calc(50% - 1rem)!important}}
.st-key-tc_figs [data-testid="stColumn"]:nth-child(odd){{border-right:1px solid {theme.BORDE}}}
[class*="st-key-tcfig_"] button{{background:transparent!important;border:0!important;box-shadow:none!important;
  justify-content:flex-start!important;text-align:left!important;padding:2px 8px!important;min-height:36px!important;width:100%!important}}
[class*="st-key-tcfig_"] button>div{{justify-content:flex-start!important;width:100%!important}}
[class*="st-key-tcfig_"] button p{{margin:0!important;text-align:left!important}}
[class*="st-key-tcfig_"] button p:first-child{{font-size:{theme.FS_H2}px!important;font-weight:800!important;color:{theme.TXT}!important;
  line-height:1.2!important;font-variant-numeric:tabular-nums;white-space:nowrap!important}}
[class*="st-key-tcfig_"] button p:last-child{{font-size:{theme.FS_MD}px!important;color:{theme.GRIS_TXT}!important;
  white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important}}
[class*="st-key-tcfig_"] button:hover p:first-child{{color:{theme.AZUL}!important}}
[class*="st-key-tcz_"] button p:first-child{{color:{theme.GRIS_SUAVE}!important}}
@container (max-width:280px){{.st-key-tc_figs [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{{flex:0 1 100%!important;
  min-width:100%!important;width:100%!important;border-right:0!important}}}}
.st-key-tc_req{{background:{theme.FONDO_SUAVE};border:1px solid {theme.BORDE};border-radius:8px;padding:8px 12px;margin:6px 0 2px}}
.tc-req{{display:flex;align-items:center;gap:8px;font-size:{theme.FS_BASE}px;color:{theme.TXT};line-height:1.3;min-height:{ALTO_TOQUE}px}}
.tc-req .q{{font-size:{theme.FS_SM}px;color:{theme.GRIS_TXT}}}
.tc-req.ok{{min-height:0;padding:2px 0}}
.st-key-tc_req [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap!important;gap:8px!important}}
.st-key-tc_req [data-testid="stColumn"]{{min-width:0!important;width:auto!important;flex:1 1 auto!important}}
.st-key-tc_req [data-testid="stColumn"]:nth-child(2){{flex:0 0 112px!important}}
.tc-lock{{font-size:{theme.FS_SM}px;color:{theme.AMBAR_TXT};margin:2px 0 4px;line-height:1.4}}
.st-key-tc_main{{container-type:inline-size}}
@container (max-width:720px){{.st-key-tc_main>[data-testid="stLayoutWrapper"]>[data-testid="stHorizontalBlock"]{{flex-wrap:wrap!important}}
.st-key-tc_main>[data-testid="stLayoutWrapper"]>[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{{flex:1 1 100%!important;
  min-width:100%!important;width:100%!important}}}}
</style>"""


def render_timeclock_tab():
    if not timeclock.is_configured():
        st.markdown(t("### :material/schedule: Timeclock"))
        st.warning(t(":material/warning: Time tracking is not connected to Google Sheets yet. Configure the Secrets."))
        return
    st.html(_CSS_TC)
    a       = st.session_state.get("auth", {})
    rol     = a.get("rol", "")
    nombre  = a.get("nombre") or a.get("usuario") or ""
    usuario = a.get("usuario", "")
    grupo   = a.get("grupo", "")

    sess = timeclock.open_sessions(nombre, grupo, usuario)
    gen  = sess.get(timeclock.TIPO_GENERAL)
    prj  = sess.get(timeclock.TIPO_PROYECTO)
    hoy  = timeclock.resumen_hoy(nombre, grupo, usuario)
    try:
        sem = timeclock.resumen_semana(nombre, grupo, usuario)
    except Exception:
        sem = {"general": 0.0, "proyecto": 0.0, "dias": 0}

    _cabecera(grupo)
    # ⚠️ v621 · Con una entrada de otro día abierta, lo ÚNICO que hay es cerrarla: los botones de siempre la cerrarían
    # «ahora» y las cifras enseñarían 16 h de hoy que nadie trabajó.
    if _aviso_olvido(nombre, grupo, usuario, sess):
        _privacidad()
        return
    # ⚠️ Por el ancho de la CAJA (manual § 8): con menos de 720 px de contenido (800 de ventana con el menú abierto)
    # el reloj medía 280 y «Switch» se partía letra a letra; ahí van uno debajo del otro, como en el móvil.
    with st.container(key="tc_main"):
        izq, der = st.columns([1.55, 1], gap="medium")
        with izq:
            _reloj(rol, nombre, usuario, grupo, gen, prj, hoy)
        with der:
            _hoy_caja(nombre, usuario, grupo, hoy, sem)

    # ── Lo de días pasados, abajo: el historial y «Did you forget…» (iba LO PRIMERO, antes del estado) ──
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(key="tc_hist_box"):
            from core import projects_ui as _PU
            _PU._bajar_a("tc_hist_box", "_tc_bajar", bloque="start")
            _mios = timeclock.mis_fichajes(nombre, grupo, usuario, 14)
            if _mios:
                # La clave lleva generación: una cifra lo vuelve a abrir aunque se haya cerrado a mano
                _g = int(st.session_state.get("_tc_hist_gen", 0))
                _abrir = _g > 0
                with st.expander(t(":material/history: Your latest time entries"), expanded=_abrir,
                                 key=f"exp_tc_hist_{_g}_{_abrir}"):
                    st.dataframe(pd.DataFrame([_fila_hist(f) for f in _mios]), hide_index=True,
                                 width="stretch", column_config=tabla.cfg(extra={
                                     t("Day"): st.column_config.TextColumn(width=56),
                                     t("Time"): st.column_config.TextColumn(width=112),
                                     t("Hours"): st.column_config.TextColumn(width=64)}))
    with c2:
        _corregir_horas(nombre, grupo, usuario, sess)
    _privacidad()


def _cabecera(grupo):
    """«Timeclock» (21 px, 800, `MARINO`, como la cabecera del Home) con el día y la hora debajo. Decía «Time clock»
    con el menú en «Timeclock», y un pie con el nombre y el grupo que ya están en el menú lateral."""
    from core.num import dmy
    n = clock.now(grupo)
    with st.container(key="tc_top"):
        st.html(f"<div class='tc-head'><div class='tit'>{theme.icono('schedule', theme.AZUL, '22px')} "
                f"{html.escape(t('Timeclock'))}</div><div class='sub'>{html.escape(t(DIAS[n.weekday()]))} "
                f"{dmy(n)} · {n.strftime('%H:%M')}</div></div>")


def _reloj(rol, nombre, usuario, grupo, gen, prj, hoy):
    """La caja del RELOJ: el estado (acento gris, azul o verde) y lo que se hace ahora."""
    acc = _VERDE if prj else (theme.AZUL if gen else theme.GRIS_SUAVE)
    st.html(f"<style>.st-key-tc_clock{{--tc-acc:{acc}}}</style>")
    proys, propios = _proyectos_para(rol, usuario, grupo)
    # ⚠️ Un dict por NOMBRE descartaría homónimos (v147): la etiqueta lleva el ID y «location» (v667, `etiqueta_con_id`)
    idmap = {_lbl: _pid for _pid, _lbl in projects_data.etiqueta_con_id(proys).items()}
    # ⚠️ v308: el NOMBRE limpio, aparte de la etiqueta: `fichar_proyecto` lo escribe TAL CUAL en la hoja
    _nom_de = {str(p.get("ID", "")): str(p.get("Name", "")) for p in proys}
    with st.container(key="tc_clock"):
        if prj:
            _en_obra(nombre, usuario, grupo, gen, prj, hoy, idmap, _nom_de)
            return
        if gen:
            st.html(f"<div class='tc-lbl'><b>{html.escape(t('Workday open'))}</b> · {html.escape(t('since'))} "
                    f"{html.escape(str(gen['clock_in'])[11:16])} · {html.escape(t('no site yet'))}</div>")
            _crono(gen["clock_in"], theme.AZUL, "tc_crono_gen")
        else:
            st.html(f"<div class='tc-lbl'><b>{html.escape(t('Not clocked in'))}</b></div>")
        _entrar(nombre, usuario, grupo, propios, idmap, _nom_de)
        c1, c2 = st.columns(2)
        if gen:
            if c1.button(t(":material/cancel: Close the workday"), key="tc_gen_close", width="stretch"):
                ok, msg = timeclock.cerrar_jornada(nombre, grupo, usuario)
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
        elif c1.button(t(":material/schedule: Workday only, no site"), key="tc_gen_in", width="stretch",
                       help=t("The workday opens by itself when you clock in to a site.")):
            ok, msg = timeclock.clock_in(nombre, "", "", grupo, tipo=timeclock.TIPO_GENERAL, usuario=usuario)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
        # ── «Hoy no puedo ir» (v478): la ÚNICA acción urgente de las pantallas «mías» del campo, en la pantalla que
        # esa persona abre esa mañana. ⚠️ Solo sin fichar, y v621: ni quien ya ha trabajado hoy.
        if rol == "field" and not gen and not prj and hoy["general"] <= 0 and hoy["proyecto"] <= 0:
            if c2.button(t(":material/sick: I can't make it today"), key="tc_baja", width="stretch"):
                from core.home_ui import navegar          # perezoso: evita el ciclo
                navegar("autogestion", "🌴 Ausencias")


def _entrar(nombre, usuario, grupo, propios, idmap, _nom_de):
    """Fichar en una obra: un botón azul por asignación del tablero de hoy, la obra única (v480) y el resto en un
    selector. ⚠️ El proyecto SIEMPRE de una lista y sin preselección silenciosa (v138/v145)."""
    if not idmap:
        st.info(t("No projects available to clock in to. Ask your administrator to assign you one."))
        return
    if not propios:
        st.caption(t("You have no projects assigned; your group's projects are shown."))
    # ⚠️ v480: `_hechos` FUERA del try (el NameError latente de v370/v423)
    asig = []
    _hechos = set()
    try:
        from core import roster
        if roster.is_configured():
            for _a in roster.asignaciones_dia(grupo, usuario):     # v274: varias por día
                _rpid = (_a or {}).get("proyecto_id", "")
                if _rpid and _rpid not in _hechos and _rpid in idmap.values():
                    _hechos.add(_rpid)
                    asig.append(_a)
    except Exception:
        pass
    if asig:
        st.html(f"<div class='tc-note' style='margin-top:6px'>{html.escape(t('Your sites today, from the board'))}"
                "</div>")
        for _a in asig:
            _rpid = _a["proyecto_id"]
            if st.button(f":material/login: {_a['etiqueta']}", key=f"tc_roster_in_{_rpid}", type="primary",
                         width="stretch"):
                _fichar(nombre, _nom_de.get(_rpid, ""), grupo, usuario, _rpid)     # v546: = lateral
    # v480 · Con UNA sola obra propia, un toque: un botón que dice a qué se ficha (no una preselección)
    if propios and len(idmap) == 1 and not _hechos:
        _lbl1, _pid1 = next(iter(idmap.items()))
        if st.button(f"{t(':material/login: Clock in to')} {literal_md(_lbl1)}", key="tc_prj_solo", type="primary",
                     width="stretch"):
            _fichar(nombre, _nom_de.get(_pid1, ""), grupo, usuario, _pid1)
        return
    _otros = {k: v for k, v in idmap.items() if v not in _hechos}
    if not _otros:
        return
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    with c1:
        _pid = ui.elegir(t("Another site") if asig else t("Which site are you working on?"), _otros,
                         key="tc_prj_sel", vacio=t("— pick the site —"))
    if c2.button(t(":material/login: Clock in"), key="tc_prj_in", width="stretch",
                 type="secondary" if asig else "primary", disabled=(_pid is None)):
        _fichar(nombre, _nom_de.get(_pid, ""), grupo, usuario, _pid)


def _en_obra(nombre, usuario, grupo, gen, prj, hoy, idmap, _nom_de):
    """Fichado en una obra: la obra en grande, su cronómetro, la jornada en una línea, «Before you leave this site»
    y las salidas, bloqueadas mientras falte una firma (regla del usuario, v717; el motor lo niega igual)."""
    _pid_actual = str(prj.get("proyecto_id", "") or "")
    st.html(f"<div class='tc-lbl'><b>{html.escape(t('On site'))}</b> · {html.escape(t('since'))} "
            f"{html.escape(str(prj['clock_in'])[11:16])}</div>"
            f"<div class='tc-site'>{html.escape(prj.get('proyecto') or '—')}</div>")
    _crono(prj["clock_in"], _VERDE, "tc_crono_prj")
    st.html(f"<div class='tc-note'>{html.escape(t('Workday'))} <b>{timeclock.hm(hoy['general'])}</b> · "
            f"{html.escape(t('open since'))} {html.escape(str(gen['clock_in'])[11:16]) if gen else '—'}. "
            f"{html.escape(t('Closing the workday also takes you off the site.'))}</div>")
    libre = _antes_de_salir(_pid_actual, grupo, nombre, usuario)
    c1, c2 = st.columns(2)
    if c1.button(t(":material/logout: Leave the site"), key="tc_prj_out", width="stretch", disabled=not libre):
        ok, msg = timeclock.clock_out(nombre, grupo, tipo=timeclock.TIPO_PROYECTO, usuario=usuario)
        (flash.exito if ok else st.error)(msg)
        if ok:
            st.rerun()
    if c2.button(t(":material/cancel: Close the workday"), key="tc_gen_out", width="stretch", disabled=not libre):
        ok, msg = timeclock.cerrar_jornada(nombre, grupo, usuario)
        (flash.exito if ok else st.error)(msg)
        if ok:
            st.rerun()
    # ⚠️ v308: la obra de ahora fuera por ID, no por la etiqueta (con homónimos no coincidían nunca)
    _otros = {k: v for k, v in idmap.items()
              if (v != _pid_actual if _pid_actual else k != prj.get("proyecto"))}
    if not _otros:
        return
    # v631 · el selector en su fila, con sitio para el nombre de la obra (en media columna medía 64 px)
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    with c1:
        _nuevo = ui.elegir(t("Moving to another site?"), _otros, key="tc_switch", vacio=t("— pick the site —"))
    if c2.button(t(":material/sync: Switch"), key="tc_switch_btn", width="stretch",
                 disabled=(_nuevo is None) or not libre):
        _nom = _nom_de.get(_nuevo, "")
        ok, msg = timeclock.switch_project(nombre, grupo, _nom, usuario=usuario, new_pid=_nuevo)
        (flash.exito if ok else st.error)(msg)
        if ok:
            if nota_obra(_nuevo, grupo):                    # v677 · H7: también al cambiar de obra
                flash.aviso(nota_obra(_nuevo, grupo))
            _nc = nota_credenciales(_nuevo, grupo, usuario)   # v694 · H4
            if _nc:
                flash.aviso(_nc)
            st.session_state["_fieldproj_pending"] = str(_nuevo)   # v694 · H5
            _armar_aviso_prestart(_nuevo, _nom, grupo)   # otra obra: su charla
            st.rerun()


def _antes_de_salir(pid, grupo, nombre, usuario) -> bool:
    """«Before you leave this site» (v717): el Pre-Start y, si la obra usa el false car, su checklist, cada uno con
    «Do it» o «Sign». True si se puede salir. Lee lo MISMO que niega el motor (`timeclock.requisitos_salida`)."""
    reqs = timeclock.requisitos_salida(pid, grupo, nombre, usuario)
    if not reqs:
        return True
    _nom = {timeclock.DOC_PRESTART: t("Pre-Start"), timeclock.DOC_FALSECAR: t("False car check")}
    if all(r["estado"] == timeclock.SAL_OK for r in reqs):
        st.html(f"<div class='tc-req ok'>{theme.icono('check_circle', _VERDE, '18px')}<span>"
                + html.escape(" · ".join(_nom[r["doc"]] for r in reqs))
                + f" <span class='q'>· {html.escape(t('done and signed by you'))}</span></span></div>")
        return True
    with st.container(key="tc_req"):
        st.html(f"<div class='tc-lbl'>{html.escape(t('Before you leave this site'))}</div>")
        for r in reqs:
            if r["estado"] == timeclock.SAL_OK:
                ic, q = theme.icono("check_circle", _VERDE, "18px"), t("done and signed by you")
            elif r["estado"] == timeclock.SAL_FIRMAR:
                ic = theme.icono("draw", theme.AMBAR, "18px")
                q = (t("done by {p}, you have not signed it", p=r["quien"]) if r["quien"]
                     else t("done, you have not signed it"))
            else:
                ic, q = theme.icono("radio_button_unchecked", theme.AMBAR, "18px"), t("not done today")
            c1, c2 = st.columns([3, 1], vertical_alignment="center")
            c1.html(f"<div class='tc-req'>{ic}<span><b>{html.escape(_nom[r['doc']])}</b> "
                    f"<span class='q'>· {html.escape(q)}</span></span></div>")
            if r["estado"] == timeclock.SAL_OK:
                continue
            _firmar = r["estado"] == timeclock.SAL_FIRMAR
            if c2.button(t(":material/draw: Sign") if _firmar else t(":material/health_and_safety: Do it"),
                         key=f"tc_req_{r['doc']}", type="primary", width="stretch"):
                (_ir_a_falsecar if r["doc"] == timeclock.DOC_FALSECAR else _ir_a_prestart)(pid)
    st.html(f"<div class='tc-lock'>{theme.icono('lock', theme.AMBAR_TXT, '15px')} "
            + html.escape(t("Leaving the site unlocks once they are done and signed by you.") if len(reqs) > 1
                          else t("Leaving the site unlocks once it is done and signed by you.")) + "</div>")
    return False


def _hoy_caja(nombre, usuario, grupo, hoy, sem):
    """HOY: cuatro cifras sin caja que se pulsan (el historial) y lo cargado a cada obra. Las horas como el reloj (D1:
    «7 h 40»; decía «7.67 h» al lado de un reloj en «07:40:14»)."""
    with st.container(key="tc_today"):
        st.html(f"<div class='tc-hrow'><div class='tc-h'>{html.escape(t('Today'))}</div>"
                f"<div class='tc-cap'>{html.escape(t('Tap a figure for your entries'))}</div></div>")
        figs = [("jorn", timeclock.hm(hoy["general"]), t("Workday (paid)"), hoy["general"]),
                # v782 · B22 (AYL03 de Codex): el almacén o la oficina, aparte
                ("proy", timeclock.hm(round(hoy["proyecto"] - hoy.get("interno", 0.0), 2)),
                 t("On sites · {h} in the office or store", h=timeclock.hm(hoy["interno"])) if hoy.get("interno") else t("On sites"),
                 hoy["proyecto"]),
                ("sina", timeclock.hm(hoy["sin_asignar"]), t("Travel or waiting"), hoy["sin_asignar"]),
                ("sem", timeclock.hm(sem["general"]), t("This week · {n} day(s)", n=sem["dias"]), sem["general"])]
        if hoy["sin_asignar"] > 2:            # más de 2 h sin obra: se ve (lo hacía la tarjeta)
            st.html(f"<style>.st-key-tcfig_sina button p:first-child{{color:{theme.ROJO}!important}}</style>")
        with st.container(key="tc_figs"):
            for col, (s, v, e, n) in zip(st.columns(4), figs):
                with col:
                    with st.container(key=f"tcz_{s}" if not n else f"tcw_{s}"):
                        if st.button(f"{v}\n\n{e}", key=f"tcfig_{s}", width="stretch"):
                            st.session_state["_tc_hist_gen"] = int(st.session_state.get("_tc_hist_gen", 0)) + 1
                            st.session_state["_tc_bajar"] = True
        if hoy["por_proyecto"]:
            tot = sum(hoy["por_proyecto"].values()) or 1
            st.html(f"<div class='tc-lbl' style='margin-top:8px'>{html.escape(t('On each site today'))}</div>" + "".join(
                f"<div class='tc-bar'><div class='n'>{html.escape(n)}</div><div class='t'><div style='width:"
                f"{100 * h / tot:.0f}%'></div></div><div class='h'>{timeclock.hm(h)}</div></div>"
                for n, h in sorted(hoy["por_proyecto"].items(), key=lambda x: -x[1])))
        else:
            ult = timeclock.mis_fichajes(nombre, grupo, usuario, 1)
            if ult:
                f = _fila_hist(ult[0])
                # ⚠️ v730 · C09 de Codex: con una jornada de HOY sin obra decía «Nothing clocked today yet» y, en la misma
                # línea, ese fichaje de hoy. Aquí solo se sabe que no hay horas EN UNA OBRA: si lo último es de hoy, eso.
                _de_hoy = str(ult[0].get("entrada", ""))[:10] == clock.today().isoformat()
                _txt = (t("No time on a site today yet. Last entry") if _de_hoy
                        else t("Nothing clocked today yet. Last entry"))
                st.html(f"<div class='tc-note' style='margin-top:8px'>"
                        f"{html.escape(_txt)}: "
                        + html.escape(" · ".join(str(x) for x in f.values() if str(x).strip())) + "</div>")
