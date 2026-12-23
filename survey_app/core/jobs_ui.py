# -*- coding: utf-8 -*-
"""Projects → Jobs (v726): los trabajos que NO son obra — entregas, jaulas, andamios… (`core/jobs.py`).

Lo que se ve (la maqueta aprobada, `C:\\CopeX\\diseno\\trabajos`):
- la LISTA: cifras que se pulsan (filtran), el tipo, agrupada por estado, con su cuadrilla y sus horas;
- el ALTA: tipo, parte de una obra o servicio aislado (T3: precio del catálogo de servicios, editable, o escrito),
  qué, cuándo, franja, dirección, cuadrilla (con los avisos de credenciales y ausencias), checklist y adjuntos;
- la FICHA: dónde y cuándo, instrucciones, la constancia del campo, la línea de tiempo, horas, precio y las acciones
  (programar, editar, marcar hecho, cerrar —T4: lo cierra la OFICINA—, pausar, cancelar, archivar, verlo en el tablero);
- los TIPOS: la lista de cada empresa (D1: «pueden ser más»);
- y la TARJETA DEL CAMPO (`tarjetas_campo`, en «My projects»): fichar en el trabajo, navegar, y «Done» con foto y una
  línea (D4).

⚠️ Toda acción que ESCRIBE va diferida (trampa 37): el botón apunta `_job_accion` y relanza; `_hacer_pendiente` la
ejecuta arriba, antes de pintar nada, y deja su aviso con `flash` + `st.rerun()`.
"""
import html
import logging
from datetime import time, timedelta

import streamlit as st

from core import clock, edicion, flash, tenant
from core import jobs as J
from core import projects as P
from core import theme as T
from core.i18n import t
from core.num import dmy, num as _num, parse_date as _pdt
from core import ui_common as ui

logger = logging.getLogger(__name__)

_EST_COLOR = {J.POR_PROGRAMAR: T.AMBAR, J.PROGRAMADO: T.AZUL, J.EN_CURSO: "#16a085", J.HECHO: "#8e44ad",
              J.CERRADO: T.GRIS_TXT, J.EN_PAUSA: T.AMBAR, J.CANCELADO: T.ROJO, J.ARCHIVADO: T.GRIS_TXT}
_ORDEN_LISTA = (J.HECHO, J.EN_CURSO, J.PROGRAMADO, J.POR_PROGRAMAR, J.EN_PAUSA, J.CERRADO, J.CANCELADO, J.ARCHIVADO)
_MANUAL = "__typed__"          # «no está en el catálogo: el precio se escribe»
_SIN = "__none__"


def _esc(s) -> str:
    return html.escape(str(s or ""))


def _yo() -> str:
    return str((st.session_state.get("auth") or {}).get("usuario", ""))


def _mi_nombre() -> str:
    _a = st.session_state.get("auth") or {}
    return str(_a.get("nombre") or _a.get("usuario") or "")


def _etq_estado(est) -> str:
    return t(J.ETIQUETA_ESTADO.get(est, est))


def _chip_estado(job) -> str:
    est = J.estado(job)
    return T.chip(_etq_estado(est), _EST_COLOR.get(est, T.GRIS_TXT))


def _chip_tipo(job) -> str:
    return T.chip(str(job.get("Type", "")) or t("Job"), J.color_tipo(J.tipo_de(job)))


def _a_date(x):
    return _pdt(x)                     # v767 · A15: día primero, como toda fecha de la hoja


def _a_time(hhmm):
    try:
        hh, mm = str(hhmm).split(":")[:2]
        return time(int(hh), int(mm))
    except Exception:
        return None


def _cuando(job) -> str:
    a, b = J._iso(job.get("StartDate")), J._iso(job.get("EndDateEst"))
    if not a:
        return t("not scheduled yet")
    s = dmy(a) if (not b or b == a) else f"{dmy(a)} – {dmy(b)}"
    h1, h2 = J.franja(job)
    if h1 and h2:
        s += f" · {h1}–{h2}"
    return s


def _iniciales(nombre) -> str:
    p = str(nombre or "").replace(",", " ").split()
    return (p[0][0] + (p[1][0] if len(p) > 1 else p[0][1:2])).upper() if p else "?"


def _nombres(logins) -> dict:
    from core.projects_ui import _etq_us
    return _etq_us(list(logins))


def _horas(grupo) -> dict:
    try:
        return P.project_hours_bulk(grupo)
    except Exception:
        return {}


def _obras(grupo) -> dict:
    """{PRJ: proyecto} de las obras de la empresa (sin internas ni trabajos), las archivadas también (nombre)."""
    try:
        return {str(p.get("ID")): p for p in P.list_projects(grupo, incluir_archivados=True)
                if not P.es_interno(p)}
    except Exception:
        return {}


def _para(job, obras) -> str:
    """«part of Bondi Junction Tower — Lift 2 (PRJ-0027)» o «Meridian · standalone service»."""
    par = str(job.get("ParentID", "")).strip()
    if par:
        return t("part of {o} ({p})", o=str((obras.get(par) or {}).get("Name", "")) or par, p=par)
    cli = str(job.get("Client", "")).strip()
    return (cli + " · " if cli else "") + t("standalone service")


def _hm(h) -> str:
    try:
        from core import timeclock
        return timeclock.hm(float(h or 0))
    except Exception:
        return f"{float(h or 0):.1f} h"


# ── Acciones diferidas (trampa 37) ───────────────────────────────────────────
def _diferir(accion, jid, **kw) -> None:
    st.session_state["_job_accion"] = {"a": accion, "jid": jid, **kw}
    st.rerun()


def _facturado(jid, grupo) -> float:
    try:
        from core import invoices as INV
        return float(INV.facturado_por_proyecto(grupo).get(str(jid), 0) or 0)
    except Exception:
        logger.warning("jobs_ui: lo facturado de %s", jid, exc_info=True)
        return 0.0


def _drive_listo() -> bool:
    try:
        from core import drive_store
        return bool(drive_store.is_configured())
    except Exception:
        return False


def _enviar_hecho(jid, clave, nota, fotos, marcados=None) -> None:
    """v767 · Codex ALL04: «Done» con foto y Drive SIN conectar perdía la foto sin decirlo (el trabajo quedaba hecho
    y la foto en ninguna parte). Ahora se pregunta antes: seguir sin la foto o esperar."""
    _fot = [(f.name, f.getvalue(), getattr(f, "type", "") or "image/jpeg") for f in (fotos or [])]
    if _fot and not _drive_listo():
        st.session_state[f"_job_sinfoto_{clave}"] = True
        st.rerun()
    st.session_state.pop(f"_job_sinfoto_{clave}", None)
    _diferir("hecho", jid, nota=nota, marcados=marcados, fotos=_fot)


def _sin_foto_pendiente(jid, clave, nota, marcados=None) -> None:
    """v767 · ALL04 · La pregunta de `_enviar_hecho`, con la nota y lo marcado de AHORA."""
    if not st.session_state.get(f"_job_sinfoto_{clave}"):
        return
    with st.container(border=True, key=f"cpx_jobsf_{clave}"):
        st.warning(t(":material/cloud_off: Drive is not connected, so the photo cannot be saved with the job. "
                     "Send it without the photo, or try again later."))
        _a, _b = st.columns(2)
        if _a.button(t(":material/send: Send without the photo"), key=f"{clave}_sinfoto_si", type="primary",
                     width="stretch"):
            st.session_state.pop(f"_job_sinfoto_{clave}", None)
            _diferir("hecho", jid, nota=nota, marcados=marcados, fotos=[])
        if _b.button(t(":material/close: Cancel"), key=f"{clave}_sinfoto_no", width="stretch"):
            st.session_state.pop(f"_job_sinfoto_{clave}", None)
            st.rerun()


def _hacer_pendiente(grupo) -> None:
    p = st.session_state.pop("_job_accion", None)
    if not p:
        return
    a, jid, yo = p.get("a"), p.get("jid"), _yo()
    ok, msg, avisos = False, "", []
    # ⚠️ la empresa, otra vez AQUÍ (trampa 55): la ficha ya la mira, pero esta es la puerta de TODAS las acciones
    if a not in ("tipo_nuevo", "sembrar"):
        _de = J.get_tipo(jid) if a == "tipo_editar" else J.get(jid)
        if not _de or not tenant.puede_ver(_de.get("Group", "")):
            flash.error(t("That job is not yours."))
            st.rerun()
    try:
        if a == "cerrar":
            ok, msg = J.cerrar(jid, yo)
            msg = t("Job {j} closed.", j=jid) if ok else msg
        elif a == "cerrar_facturar":
            # v727 · E1: sin precio, se pide AQUÍ (con su coste a la vista) y se guarda antes de cerrar
            ok, msg = True, ""
            if p.get("precio"):
                _pr0 = dict(J.datos(J.get(jid)).get("precio") or {})
                _pr0.update({"origen": _pr0.get("origen") or "typed", "precio": round(float(p["precio"]), 2)})
                ok, msg = J.editar(jid, yo, precio=_pr0)
            if ok:
                ok, msg = J.cerrar(jid, yo)
            if ok:
                from core.projects_ui import _ir_a_facturar
                _ir_a_facturar(jid, grupo)
                msg = t("Job {j} closed. Its invoice, ready to check:", j=jid)
        elif a == "reabrir":
            _cerrado = J.estado(J.get(jid)) == J.CERRADO
            ok, msg = J.reabrir(jid, yo)
            msg = t("Job {j} reopened: back to «In progress».", j=jid) if ok else msg
            if ok and _cerrado and _facturado(jid, grupo) > 0:         # v777 · PLA-21
                avisos.append(t("It already has {x} invoiced: that invoice stays as it is.", x=T.dinero_justo(_facturado(jid, grupo))))
        elif a == "pausar":
            ok, msg = J.pausar(jid, yo)
            msg = t("Job {j} on hold.", j=jid) if ok else msg
        elif a == "reanudar":
            ok, msg = J.reanudar(jid, yo)
            msg = t("Job {j} resumed.", j=jid) if ok else msg
        elif a == "cancelar":
            ok, msg = J.cancelar(jid, yo, p.get("motivo", ""), avisos=avisos)
            msg = (t("Job {j} cancelled and taken off the board from today.", j=jid) if not avisos
                   else t("Job {j} cancelled.", j=jid)) if ok else msg
        elif a == "archivar":
            ok, msg = J.archivar(jid, yo)
            msg = t("Job {j} archived.", j=jid) if ok else msg
        elif a == "restaurar":
            ok, msg = J.restaurar(jid, yo)
            if ok:                        # v782 · B18 (AL21 de Codex): dónde ha quedado y qué toca ahora
                _ahora = J.estado(J.get(jid) or {})
                msg = t("Job {j} restored.", j=jid) + " " + (
                    t("It is cancelled, as before: press «Restore» again to bring it back to «To schedule».") if _ahora == J.CANCELADO
                    else t("It is in «To schedule»: give it a date and its crew.") if _ahora == J.POR_PROGRAMAR
                    else t("It is closed, as before."))
        elif a == "programar":
            ok, msg = J.programar(jid, yo, p.get("desde"), p.get("hasta"), p.get("h1"), p.get("h2"),
                                  p.get("crew") or [], al_tablero=p.get("tablero", True), avisos=avisos)
        elif a == "editar":
            ok, msg = J.editar(jid, yo, **(p.get("cambios") or {}))
            msg = t("Job {j} saved.", j=jid) if ok else msg
        elif a == "hecho":
            ok, msg = J.marcar_hecho(jid, yo, p.get("nota", ""), p.get("fotos") or [], p.get("marcados"))
            msg = t("Job {j} marked done. The office closes it.", j=jid) if ok else msg
        elif a == "tipo_nuevo":
            ok, msg = J.crear_tipo(grupo, **(p.get("datos") or {}), creado_por=yo)
            msg = t("Job type {x} created.", x=msg) if ok else msg
            if ok:                        # v782 · B18 (AL03 de Codex): el formulario se vacía al CREARLO; rechazado, conserva lo escrito
                st.session_state["_jobt_gen"] = st.session_state.get("_jobt_gen", 0) + 1
        elif a == "tipo_editar":
            ok, msg = J.actualizar_tipo(jid, p.get("cambios") or {})
        elif a == "sembrar":
            n = J.sembrar(grupo, yo)
            ok, msg = True, t("{n} job type(s) added.", n=n)
        elif a == "facturar":
            # v727 · un aislado ya cerrado con algo por facturar: la factura nueva, como «Invoice» de una obra
            from core.projects_ui import _ir_a_facturar
            _ir_a_facturar(jid, grupo)
            ok, msg = True, t("The new invoice for {j}, ready to check:", j=jid)
    except Exception as e:
        logger.warning("jobs_ui: la acción %s de %s falló: %s", a, jid, e)
        ok, msg = False, t("That could not be saved: {e}", e=str(e))
    (flash.exito if ok else flash.error)(str(msg))
    for _x in avisos:                                   # v777 · guardado, pero algo no salió (PLA-08): en ámbar, no con un tic
        flash.aviso(_x)
    st.rerun()


# ── La pantalla de la oficina ────────────────────────────────────────────────
def render(grupo) -> None:
    """Projects → Jobs. ⚠️ SIN título propio: `home_ui._sub_header` ya pinta «Projects · Jobs»."""
    _hacer_pendiente(grupo)
    if not J.is_configured():
        st.info(t("Google Sheets is not configured."))
        return
    if st.session_state.get("_job_nuevo"):
        _nuevo(grupo)
        return
    jid = st.session_state.get("_job_open")
    if jid:
        _detalle(str(jid), grupo)
        return
    if st.session_state.get("_jobt_open"):
        _tipos(grupo)
        return
    _lista(grupo)


def _kpis(jobs, grupo) -> None:
    hoy = clock.today(grupo)
    lunes = hoy - timedelta(days=hoy.weekday())
    dom = lunes + timedelta(days=6)
    mes = hoy.strftime("%Y-%m")

    def _semana(j):
        a, b = _a_date(j.get("StartDate")), _a_date(j.get("EndDateEst")) or _a_date(j.get("StartDate"))
        return bool(a) and J.estado(j) in (J.PROGRAMADO, J.EN_CURSO) and a <= dom and (b or a) >= lunes

    def _cerrado_mes(j):
        if J.estado(j) != J.CERRADO:
            return False
        h = [x for x in J.datos(j).get("historia", []) if x.get("e") == J.CERRADO]
        return bool(h) and str(h[-1].get("f", "")).startswith(mes)

    n = {e: sum(1 for j in jobs if J.estado(j) == e) for e in J.CICLO}
    kp = [("toschedule", t("To schedule"), n[J.POR_PROGRAMAR], t("no date or crew yet"), T.AMBAR),
          ("week", t("This week"), sum(1 for j in jobs if _semana(j)), t("scheduled or in progress"), T.AZUL),
          ("progress", t("In progress"), n[J.EN_CURSO], t("someone clocked in"), "#16a085"),
          ("done", t("Done — to close"), n[J.HECHO], t("the office closes it"), "#8e44ad"),
          ("closed", t("Closed"), sum(1 for j in jobs if _cerrado_mes(j)),
           t("this month · {n} in all", n=n[J.CERRADO]), T.GRIS_TXT)]
    _f = st.session_state.get("_jobs_f", "")
    _txt = {T.AMBAR: T.AMBAR_TXT}
    st.markdown("<style>" + "".join(
        ".st-key-cpxkpi_job_%s button{border-left-color:%s!important;%s}"
        ".st-key-cpxkpi_job_%s button p:nth-child(2){color:%s!important;}"
        % (k, c, "background:%s14!important;" % c if _f == k else "", k, _txt.get(c, c))
        for k, _l, _v, _p, c in kp) + "</style>" + T.dos_por_fila("jobs_kpis"), unsafe_allow_html=True)
    with st.container(key="jobs_kpis"):
        for col, (k, lbl, val, pie, _c) in zip(st.columns(len(kp)), kp):
            if col.button("%s\n\n%s\n\n%s" % (lbl, val, pie), key="cpxkpi_job_%s" % k, width="stretch",
                          help=t("Show only these (tap again to show all).")):
                st.session_state["_jobs_f"] = "" if _f == k else k
                st.rerun()


def _pasa_filtro(j, f, grupo) -> bool:
    if not f:
        return True
    e = J.estado(j)
    if f == "toschedule":
        return e == J.POR_PROGRAMAR
    if f == "progress":
        return e == J.EN_CURSO
    if f == "done":
        return e == J.HECHO
    if f == "closed":
        return e == J.CERRADO
    if f == "week":
        hoy = clock.today(grupo)
        lunes = hoy - timedelta(days=hoy.weekday())
        a, b = _a_date(j.get("StartDate")), _a_date(j.get("EndDateEst")) or _a_date(j.get("StartDate"))
        return bool(a) and e in (J.PROGRAMADO, J.EN_CURSO) and a <= lunes + timedelta(days=6) and (b or a) >= lunes
    return True


def _lista(grupo) -> None:
    st.markdown("<style>.cpx-jobsub{color:%s;font-size:%dpx}</style>" % (T.GRIS_TXT, T.FS_MD),
                unsafe_allow_html=True)
    tipos = J.list_tipos(grupo)
    ver_todo = st.session_state.get("jobs_ver_todo", False)
    jobs = J.list_jobs(grupo, incluir_archivados=ver_todo)
    if not ver_todo:
        jobs = [j for j in jobs if J.estado(j) not in (J.CANCELADO, J.ARCHIVADO)]

    if not tipos:
        st.info(t(":material/category: No job types yet. Start with the usual ones (Delivery, Cages, Scaffolding) "
                  "and add your own in Job types."))
        c1, c2 = st.columns(2)
        if c1.button(t(":material/playlist_add: Add the usual ones"), key="jobs_sembrar", type="primary",
                     width="stretch"):
            _diferir("sembrar", "")
        if c2.button(t(":material/category: Job types"), key="jobs_tipos_vacio", width="stretch"):
            st.session_state["_jobt_open"] = "1"
            st.rerun()
        return

    _kpis(jobs, grupo)
    st.caption(t("Deliveries, cages, scaffolding… jobs that are not a lift installation. Part of a project (its hours "
                 "and costs are the project's) or a standalone service (its own client and price). They don't count "
                 "in the portfolio's figures."))
    c1, c2, c3 = st.columns([4, 1.2, 1.2], vertical_alignment="center")
    _tn = {"": t("All")} | {str(tp.get("ID")): str(tp.get("Name")) for tp in tipos}
    ftipo = c1.radio(t("Type"), list(_tn), horizontal=True, key="jobs_tipo", label_visibility="collapsed",
                     format_func=lambda k: _tn.get(k, k))
    if c2.button(t(":material/add: New job"), type="primary", width="stretch", key="jobs_nuevo"):
        st.session_state["_job_nuevo"] = "1"
        st.rerun()
    if c3.button(t(":material/category: Job types"), width="stretch", key="jobs_tipos"):
        st.session_state["_jobt_open"] = "1"
        st.rerun()
    st.toggle(t("Show cancelled and archived"), key="jobs_ver_todo")

    f = st.session_state.get("_jobs_f", "")
    vis = [j for j in jobs if _pasa_filtro(j, f, grupo)
           and (not ftipo or str(J.tipo_de(j).get("ID", "")) == ftipo)]
    if not jobs:
        st.info(t(":material/handyman: No jobs yet. Create one with «New job», or from the board in Planning "
                  "(«New job here» on a person's day)."))
        return
    if not vis:
        st.caption(t("No jobs with this filter."))
        return
    obras, horas = _obras(grupo), _horas(grupo)
    noms = _nombres({u for j in vis for u in J.cuadrilla(j)})
    for est in _ORDEN_LISTA:
        js = [j for j in vis if J.estado(j) == est]
        if not js:
            continue
        T.section(_etq_estado(est), str(len(js)))
        for j in js:
            jid = str(j.get("ID", ""))
            with st.container(border=True):
                a, b, c, d = st.columns([1, 3.4, 2.2, 1.1], vertical_alignment="center")
                a.markdown(_chip_tipo(j), unsafe_allow_html=True)
                b.markdown("**%s** · %s  \n<span class='cpx-jobsub'>%s · %s</span>"
                           % (_esc(jid), _esc(j.get("Name", "")), _esc(_para(j, obras)), _esc(_cuando(j))),
                           unsafe_allow_html=True)
                crew = J.cuadrilla(j)
                _cr = " ".join('<span title="%s">%s</span>' % (_esc(noms.get(u, u)), T.chip(_iniciales(noms.get(u, u)),
                                                                                             T.AZUL_OSC))
                               for u in crew) or "<span class='cpx-jobsub'>%s</span>" % _esc(t("nobody yet"))
                _h = float(horas.get(jid, 0) or 0)
                c.markdown(_cr + ("<br><span class='cpx-jobsub'>%s</span>" % _esc(_hm(_h)) if _h else ""),
                           unsafe_allow_html=True)
                if d.button(t("Open"), key="jobs_o_" + jid, width="stretch"):
                    st.session_state["_job_open"] = jid
                    st.rerun()


# ── El precio de un trabajo aislado (T3) ─────────────────────────────────────
def _precio(grupo, tp, pref, actual=None):
    """El precio sale de la lista de servicios (Finance → Catalogue), editable; si el trabajo no está en ella, se
    escribe en el trabajo. Devuelve el dict que se guarda en `JobJSON.precio`, o **None** si no se tocó nada de él.

    ⚠️ v777 · PLA-07: lo guardado manda mientras no se cambie AQUÍ. «Edit details» devolvía siempre un precio nuevo: guardar una nota
    en un trabajo de cotización borraba la cotización, su número y su coste (la ganancia pasaba de $51 a $561), y en uno del
    catálogo lo recalculaba con la tarifa de HOY ($561 pactados → $621, también en uno ya facturado)."""
    from core import auth, catalogo as CAT
    actual = dict(actual or {})
    _de_cot = bool(actual.get("cotizacion"))
    if _de_cot:
        st.caption(t(":material/request_quote: From quote {n}: price {p}, cost {c}. It stays linked to it whatever you change here.",
                     n=str(actual.get("numero") or actual.get("cotizacion")), p=T.dinero_justo(_num(actual.get("precio"))),
                     c=T.dinero_justo(_num(actual.get("costo")))))
    serv = [i for i in CAT.list_items(grupo, tipo=CAT.SERVICIO)]
    sid = {str(i.get("ID")): i for i in serv}
    _def = str(actual.get("catalogo_id") or "") if actual else str((tp or {}).get("ServiceID", "") or "")
    if actual and actual.get("origen") == "typed":
        _def = _MANUAL
    ops = list(sid) + [_MANUAL]
    _nom_serv = CAT.etiqueta_items(serv) if serv else {}
    T.section(t("Price"), t("from the services you offer (Finance → Catalogue), or typed for this job"))
    a, b, c, d = st.columns([2.2, 0.8, 1.1, 1.2], vertical_alignment="bottom")
    el = a.selectbox(t("Service"), ops, index=ops.index(_def) if _def in ops else len(ops) - 1,
                     key=f"{pref}_serv", format_func=lambda k: t("— not in the catalogue: type the price —")
                     if k == _MANUAL else _nom_serv.get(k, str(sid.get(k, {}).get("Name", k))))
    if el != _MANUAL:
        it = sid[el]
        # ⚠️ v767 · Codex AL12/AL13/ALL03: la cantidad GUARDADA, también 0. Con `or 1` un 0 volvía a 1 y guardar
        # solo una nota ponía $510 por facturar. El 1 es solo para una línea que aún no tiene cantidad.
        _cant0 = _num((actual or {}).get("cantidad")) if "cantidad" in (actual or {}) else 1.0
        cant = b.number_input(t("Qty"), min_value=0.0, value=float(_cant0), step=1.0,
                              key=f"{pref}_cant_{el}")
        costo, horas = CAT.costo_de(it, cant), CAT.horas_de(it, cant)
        # lo PACTADO: el mismo servicio y la misma cantidad que se guardaron, con el coste de entonces
        _pactado = bool(actual) and actual.get("catalogo_id") == el and "costo" in actual and abs(float(cant) - float(_cant0)) < 1e-9
        _hoy_c = costo
        if _pactado:
            costo, horas = round(_num(actual.get("costo")), 2), _num(actual.get("horas"))
        try:
            _m = float(auth.group_margin_default(grupo) or 0)
        except Exception:
            _m = 0.0
        # v757 · D7: un servicio con precio de venta por hora empieza en horas × ese precio (no en el margen por
        # defecto): lo decidió la empresa en el catálogo
        _pv = CAT.precio_venta_de(it, cant)
        _g0 = float(actual["ganancia"]) if "ganancia" in actual and actual.get("catalogo_id") == el \
            else (round(_pv - costo, 2) if _pv > 0 else round(costo * _m / 100.0, 2))
        gan = c.number_input(t("Profit ($)"), value=_g0, step=10.0, key=f"{pref}_gan_{el}")
        precio = d.number_input(t("Price ex GST"), min_value=0.0, value=round(costo + gan, 2), step=10.0,
                                key=f"{pref}_prec_{el}_{round(costo + gan, 2)}",
                                help=t("Cost + profit. You can change it: what you type is the price."))
        if _pactado and abs(_hoy_c - costo) >= 0.01:
            st.caption(t("Agreed with a cost of **{c}** ({h} h). The catalogue would give {x} today: this job keeps its own, "
                         "unless you change the quantity.", c=T.dinero_justo(costo), h=f"{horas:g}", x=T.dinero_justo(_hoy_c)))
        else:
            st.caption(t("Cost from the catalogue: {h} h × {r} = **{c}** · the {h} h are what the job is measured "
                         "against (hours from the time clock).", h=f"{horas:g}", r=T.dinero_justo(it.get("HourlyRate")),
                         c=T.dinero_justo(costo)))
        if _pv > 0:
            st.caption(t(":material/sell: Sell price from the catalogue: {h} h × {v} = **{p}**.", h=f"{horas:g}",
                         v=T.dinero_justo(CAT.tarifa_venta(it)), p=T.dinero_justo(_pv)))
        if _pactado and abs(float(precio) - round(_num(actual.get("precio")), 2)) < 0.005:
            return None                                       # nada tocado: lo guardado se queda entero
        return {**({k: actual[k] for k in ("cotizacion", "numero") if k in actual} if _de_cot else {}),
                "origen": "catalogue", "catalogo_id": el, "concepto": str(it.get("Name", "")), "cantidad": cant,
                "horas": horas, "costo": costo, "ganancia": round(float(precio) - costo, 2),
                "precio": round(float(precio), 2)}
    b.empty()
    h_est = c.number_input(t("Est. hours"), min_value=0.0, value=float(actual.get("horas", 0) or 0), step=1.0,
                           key=f"{pref}_hest")
    precio = d.number_input(t("Price ex GST"), min_value=0.0, value=float(actual.get("precio", 0) or 0), step=50.0,
                            key=f"{pref}_precm")
    # v782 · B18 (AL10 de Codex): 0 es «sin precio todavía»; un trabajo que no se cobra se dice aquí
    gratis = not _de_cot and float(precio) <= 0 and st.checkbox(
        t("No charge: this job is not invoiced"), value=bool(actual.get("gratis")), key=f"{pref}_gratis")
    if not _de_cot:
        st.caption(t("Not in the catalogue: the price is set on this job. Add the service in Finance → Catalogue to "
                     "reuse it next time."))
    if actual and _def not in sid and abs(float(precio) - _num(actual.get("precio"))) < 0.005 and abs(float(h_est) - _num(actual.get("horas"))) < 1e-9 \
            and gratis == bool(actual.get("gratis")):
        return None
    if _de_cot:                                    # otro importe, la misma cotización: su número y su coste se quedan
        return {**actual, "horas": h_est, "precio": round(float(precio), 2)}
    if gratis:
        return {"origen": "typed", "horas": h_est, "precio": 0.0, "gratis": True}
    return {"origen": "typed", "horas": h_est, "precio": round(float(precio), 2)} if precio or h_est else {}


# ── El alta ──────────────────────────────────────────────────────────────────
def _nuevo(grupo) -> None:
    from core import clientes as CL
    from core.projects_ui import _avisar_asignados, _field_users
    if st.button(t(":material/arrow_back: Back to jobs"), key="jobn_back"):
        st.session_state.pop("_job_nuevo", None)
        st.rerun()
    tipos = J.list_tipos(grupo)
    if not tipos:
        st.info(t(":material/category: No job types yet: create them first."))
        if st.button(t(":material/playlist_add: Add the usual ones"), key="jobn_sembrar", type="primary"):
            _diferir("sembrar", "")
        return
    g = st.session_state.get("_jobn_gen", 0)
    pref = f"jobn{g}"
    _pre = str(st.session_state.get("_job_nuevo", ""))
    obras = {k: v for k, v in _obras(grupo).items()
             if str(v.get("Status", "")) not in (P.ARCHIVADO,)}
    st.markdown("#### " + t(":material/add_task: New job"))
    with st.container(border=True):
        _tn = {str(tp.get("ID")): tp for tp in tipos}
        c1, c2 = st.columns(2)
        tid = c1.selectbox(t("Type"), list(_tn), key=f"{pref}_tipo",
                           format_func=lambda k: str(_tn[k].get("Name", k)))
        tp = _tn[tid]
        _modo0 = 0 if (_pre in obras or str(tp.get("Mode", "")) == J.MODO_OBRA) else 1
        modo = c2.radio(t("It is…"), [J.MODO_OBRA, J.MODO_AISLADO], horizontal=True, index=_modo0,
                        key=f"{pref}_modo_{tid}",
                        format_func=lambda m: t("Part of a project") if m == J.MODO_OBRA else t("A standalone service"),
                        help=t("Part of a project: its hours and costs go to the project, and it is invoiced with it. "
                               "Standalone: its own client, price and invoice, from request to close."))
        parent, cli, cli_id = "", "", ""
        if modo == J.MODO_OBRA:
            if not obras:
                st.warning(t("There are no projects yet: make it a standalone service."))
            else:
                _ops, _i = ui.opciones_con_actual(list(obras), _pre if _pre in obras else "")
                parent = c1.selectbox(t("Project"), _ops, index=_i, key=f"{pref}_obra",
                                      format_func=lambda p: f"{obras.get(p, {}).get('Name', p)} ({p})")
                c2.caption(t(":material/link: Its hours and costs add to the project's costs."))
        else:
            _cl = {str(c.get("ID")): str(c.get("Name", "")) for c in CL.list_clientes(grupo)}
            cli_id = c1.selectbox(t("Client"), [_SIN] + list(_cl), key=f"{pref}_cli",
                                  format_func=lambda k: t("— no client —") if k == _SIN else _cl.get(k, k))
            cli_id = "" if cli_id == _SIN else cli_id
            cli = _cl.get(cli_id, "")
            c2.caption(t(":material/receipt_long: Its own client, price and invoice — from request to close."))
        titulo = st.text_input(t("What"), key=f"{pref}_tit", placeholder=t("Old motor to the warehouse"))
        precio = _precio(grupo, tp, f"{pref}_p{tid}") if modo == J.MODO_AISLADO else None

        T.section(t("When and who"), t("optional: without a date it stays «To schedule»"))
        d1, d2, d3, d4 = st.columns(4)
        desde = d1.date_input(t("From"), value=None, key=f"{pref}_d1", format="DD/MM/YYYY")
        hasta = d2.date_input(t("To"), value=None, key=f"{pref}_d2", format="DD/MM/YYYY")
        h1 = d3.time_input(t("Starts at"), value=None, key=f"{pref}_h1", step=900)
        h2 = d4.time_input(t("Ends at"), value=None, key=f"{pref}_h2", step=900)
        campos = _field_users(grupo)
        _ne = _nombres(campos)
        crew = st.multiselect(t("Crew"), campos, key=f"{pref}_crew", select_all=False,
                              format_func=lambda u: _ne.get(u, u))
        _certs = [x for x in str(tp.get("Certs", "")).split(";") if x.strip()]
        if _certs:
            st.caption(t(":material/shield: {tipo} needs **{c}**.", tipo=str(tp.get("Name", "")), c=", ".join(_certs)))
        if crew:
            _avisar_asignados(crew, grupo, certs_req=_certs,
                              fechas=(desde, hasta or desde) if desde else None)

        T.section(t("Where"))
        direccion = ""
        if parent:
            _ub = str(obras.get(parent, {}).get("Location", "") or "")
            otra = st.toggle(t("Somewhere else (not at the project's address)"), key=f"{pref}_otra")
            if not otra:
                st.caption(t(":material/place: At the project: {x}", x=_ub or t("no address yet")))
            else:
                direccion = st.text_input(t("Address"), key=f"{pref}_dir")
        else:
            direccion = st.text_input(t("Address"), key=f"{pref}_dir",
                                      help=t("Where the crew goes. It shows on their route and «Navigate»."))

        T.section(t("Instructions"))
        chk = st.text_area(t("Checklist (one per line, from the type; change it for this job)"),
                           value="\n".join(J.checklist_de_tipo(tp)), key=f"{pref}_chk_{tid}", height=120)
        instr = st.text_area(t("Notes for the crew"), key=f"{pref}_ins", height=80,
                             placeholder=t("Who to call on site, what to bring, access…"))
        adj = st.file_uploader(t("Attachments (drawing, docket, photos)"), key=f"{pref}_adj",
                               accept_multiple_files=True)
        tablero = st.checkbox(t("Put it on the board for the crew on those days"), value=True, key=f"{pref}_tab")

        if st.button(t(":material/save: Create job"), type="primary", key=f"{pref}_crear", width="stretch"):
            _lat, _lng = _coords(direccion)
            ok, res = J.crear(
                grupo, tid, titulo, parent_id=parent, cliente=cli, cliente_id=cli_id, desde=desde or "",
                hasta=hasta or "", h_ini=h1.strftime("%H:%M") if h1 else "", h_fin=h2.strftime("%H:%M") if h2 else "",
                direccion=direccion, lat=_lat or "", lng=_lng or "", crew=crew,
                checklist=[x for x in chk.replace("\r", "").split("\n") if x.strip()], instrucciones=instr,
                precio=precio or None, creado_por=_yo(), al_tablero=tablero, avisos=(_mal := []))
            if not ok:
                st.error(res)
                return
            _subidos = _subir_adjuntos(res, adj)
            if adj and _subidos < len(adj):          # v742 · decirlo: antes solo contaba los que sí
                flash.aviso(t("{n} attachment(s) could not be saved: add them from the job's Files.",
                              n=len(adj) - _subidos))
            st.session_state["_jobn_gen"] = g + 1          # el alta nace vacía la próxima vez (trampa 31)
            st.session_state.pop("_job_nuevo", None)
            st.session_state["_job_open"] = res
            flash.exito(t("Job {j} created.", j=res) + (" " + t("{n} attachment(s) saved.", n=_subidos)
                                                         if _subidos else ""))
            for _x in _mal:                              # v777 · PLA-08
                flash.aviso(_x)
            st.rerun()


def _coords(direccion) -> tuple:
    """(lat, lng) de una dirección escrita, con el geocoder de la app (el mismo de Projects), o ("", "")."""
    if not str(direccion or "").strip():
        return "", ""
    try:
        from core import location_ui
        c = location_ui.geocode_candidates(direccion, limit=1)
        return (c[0]["lat"], c[0]["lon"]) if c else ("", "")
    except Exception as e:
        logger.warning("jobs_ui: no se pudo ubicar «%s»: %s", direccion, e)
        return "", ""


def _subir_adjuntos(jid, archivos) -> int:
    """Los que quedaron en Files. ⚠️ v742 · uno que falla no corta los demás, y uno subido a Drive sin su línea en
    Files no cuenta (decía «2 attachment(s) saved» con uno sin registrar); quien llama compara con los elegidos."""
    n = 0
    if not archivos:
        return 0
    try:
        from core import drive_store
        if not drive_store.is_configured():
            return 0
    except Exception as e:
        logger.warning("jobs_ui: adjuntos de %s: %s", jid, e)
        return 0
    for f in archivos:
        try:
            _mime = getattr(f, "type", "") or "application/octet-stream"
            _n = P.nombre_libre(jid, f.name)
            fid = drive_store.upload(jid, _n, f.getvalue(), _mime)
            _ok, _m = P.add_document(jid, _n, "foto" if _mime.startswith("image/") else "otro", fid, _yo())
            if _ok:
                n += 1
            else:
                logger.warning("jobs_ui: %s de %s está en Drive (%s) pero no en Files: %s", _n, jid, fid, _m)
        except Exception as e:
            logger.warning("jobs_ui: adjunto %s de %s: %s", getattr(f, "name", "?"), jid, e)
    return n


# ── La ficha ─────────────────────────────────────────────────────────────────
def _timeline(job) -> None:
    hist = J.datos(job).get("historia", [])
    noms = _nombres({str(h.get("u", "")) for h in hist if h.get("u")})

    def _ult(e):
        hs = [h for h in hist if h.get("e") == e]
        return hs[-1] if hs else None

    def _pie(h):
        f = str(h.get("f", ""))
        quien = noms.get(str(h.get("u", "")), str(h.get("u", "")))
        return " · ".join(x for x in (f"{dmy(f[:10])} {f[11:16]}".strip(), quien, str(h.get("n", ""))) if x)

    est = J.estado(job)
    aislado = J.es_aislado(job)
    pasos = [("Created", t("Created"), ""),
             (J.PROGRAMADO, t("Scheduled"), t("when it gets a date and a crew")),
             (J.EN_CURSO, t("In progress"), t("when the crew clocks in to it")),
             (J.HECHO, t("Done"), t("when they mark it done (a photo and a line)")),
             (J.CERRADO, t("Closed"), t("by the office: close (and invoice)") if aislado else t("by the office"))]
    _alcanzado = {J.POR_PROGRAMAR: 0, J.PROGRAMADO: 1, J.EN_CURSO: 2, J.HECHO: 3, J.CERRADO: 4}
    _nivel = _alcanzado.get(J.datos(job).get("antes", "") if est in J.MANUALES else est, 0)
    filas = []
    for i, (e, etq, falta) in enumerate(pasos):
        h = _ult(e)
        hecho = i <= _nivel
        col = T.VERDE if hecho else "#b6c0cd"
        filas.append("<div style='display:flex;gap:8px;align-items:baseline'><span style='color:%s;font-size:%dpx'>●"
                     "</span><b style='color:%s'>%s</b><span style='color:%s;font-size:%dpx'>%s</span></div>"
                     % (col, T.FS_LG, T.AZUL_OSC if hecho else "#9aa7b8", _esc(etq), T.GRIS_TXT, T.FS_MD,
                        _esc(_pie(h) if h else ("" if hecho else falta))))
    if est in J.MANUALES:
        h = _ult(est)
        filas.append("<div style='display:flex;gap:8px;align-items:baseline'><span style='color:%s;font-size:%dpx'>●"
                     "</span><b style='color:%s'>%s</b><span style='color:%s;font-size:%dpx'>%s</span></div>"
                     % (_EST_COLOR.get(est, T.GRIS_TXT), T.FS_LG, _EST_COLOR.get(est, T.GRIS_TXT),
                        _esc(_etq_estado(est)), T.GRIS_TXT, T.FS_MD, _esc(_pie(h) if h else "")))
    st.markdown("".join(filas), unsafe_allow_html=True)


def _constancia(job) -> None:
    hecho = J.datos(job).get("hecho") or {}
    if not hecho:
        st.caption(t("The crew marks it done from the phone: a photo and a line."))
        return
    _n = _nombres([hecho.get("u", "")]).get(hecho.get("u", ""), hecho.get("u", ""))
    f = str(hecho.get("f", ""))
    st.markdown("«%s» — %s · %s %s" % (_esc(hecho.get("nota", "")), _esc(_n), dmy(f[:10]), f[11:16]))
    if hecho.get("checklist") is not None:
        st.caption(t("Checklist ticked: {n} of {m}", n=len(hecho.get("checklist") or []),
                     m=len(J.datos(job).get("checklist") or [])))
    fotos = list(hecho.get("fotos") or [])[:4]
    if fotos:
        try:
            from core import drive_store
            cols = st.columns(len(fotos))
            for c, fid in zip(cols, fotos):
                c.image(drive_store.download(fid), width="stretch")
        except Exception:
            st.caption(t("{n} photo(s) in Files.", n=len(fotos)))


# ── El dinero de un trabajo (v727, la maqueta aprobada el 06/12) ─────────────
def _cifras(pref, items) -> str:
    """Cifras ACTIVAS, como las de la lista: cada una es un botón (`cpxkpi_{pref}_{slug}`). Devuelve la pulsada.
    items = (slug, etiqueta, valor, pie, color)."""
    _txt = {T.AMBAR: T.AMBAR_TXT}
    st.markdown("<style>" + "".join(
        ".st-key-cpxkpi_%s_%s button{border-left-color:%s!important}"
        ".st-key-cpxkpi_%s_%s button p:nth-child(2){color:%s!important}" % (pref, k, c, pref, k, _txt.get(c, c))
        for k, _l, _v, _p, c in items) + "</style>" + T.dos_por_fila("%s_kpis" % pref), unsafe_allow_html=True)
    out = ""
    with st.container(key="%s_kpis" % pref):
        for col, (k, lbl, val, pie, _c) in zip(st.columns(len(items)), items):
            if col.button("%s\n\n%s\n\n%s" % (lbl, val, pie), key="cpxkpi_%s_%s" % (pref, k), width="stretch"):
                out = k
    return out


def _facturas_de(jid, grupo) -> list:
    """Las facturas (no anuladas) con alguna línea de este trabajo, las más nuevas primero."""
    try:
        from core import invoices as INV
        out = [f for f in INV.list_facturas(grupo) if str(f.get("Status", "")).lower() != "anulada"
               and any(str(ln.get("proyecto_id", "")) == str(jid) for ln in INV.lineas_de(f))]
        return sorted(out, key=lambda f: str(f.get("Date", "")), reverse=True)
    except Exception as e:
        logger.warning("jobs_ui: facturas de %s: %s", jid, e)
        return []


def _abrir_obra_costes(pid) -> None:
    st.session_state["_prjsel_pending"] = str(pid)
    st.session_state["_prj_sec_pending"] = "💰 Costos"
    st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")
    st.rerun()


def _dinero(job, grupo, obras) -> None:
    """Money: lo que costó (horas del fichaje × la tarifa de cada uno + sus recibos) y, si es aislado, su precio, la
    ganancia y lo facturado (D3: «su propia trazabilidad… como cualquier servicio»). El de una obra no tiene precio:
    su coste va a ELLA (T5: sin tocar su avance)."""
    from core import expenses as E
    from core import finance as F
    jid = str(job.get("ID", ""))
    try:
        c = E.costo_trabajo(jid, grupo)
    except Exception as e:
        logger.warning("jobs_ui: el coste de %s: %s", jid, e)
        st.caption(t("The money could not be loaded right now."))
        return
    pr = J.datos(job).get("precio") or {}
    _est_h = float(pr.get("horas") or 0)
    par = str(job.get("ParentID", "")).strip()
    sel = st.session_state.get(f"_jobm_{jid}", "")
    if par:
        T.section(t("Money"), t("a job of a project has no price of its own"))
        k = _cifras(f"jobm_{jid}", [
            ("h", t("Hours"), _hm(c["horas"]), t("from the time clock"), T.AZUL),
            ("coste", t("Cost so far"), T.dinero_justo(c["total"]),
             t("labour {m} + purchases {c}", m=T.dinero_justo(c["mo"]), c=T.dinero_justo(c["compras"])), T.AMBAR),
            ("obra", t("Goes to"), par, t("its project's costs"), T.GRIS_TXT)])
        if k == "obra":
            _abrir_obra_costes(par)
        elif k:
            st.session_state[f"_jobm_{jid}"] = "" if sel == k else k
            st.rerun()
    else:
        precio = F.precio_trabajo(job)
        rev = F.project_revenue(jid, grupo, job)
        facs = _facturas_de(jid, grupo)
        try:
            from core import invoices as INV
            fact = round(float(INV.facturado_por_proyecto(grupo).get(jid, 0.0) or 0), 2)
        except Exception:
            fact = 0.0
        _org = (t("accepted quote {n}", n=pr.get("numero", "")) if pr.get("origen") == "quote"
                else t("catalogue: {s}", s=pr.get("concepto", "")) if pr.get("origen") == "catalogue"
                else t("typed on this job") if precio else t("no charge") if J.sin_cargo(job) else t("no price yet"))
        gan = rev.get("ganancia", 0.0)
        T.section(t("Money"), t("price, what it cost and what is left"))
        items = [("precio", t("Price ex GST"), T.dinero_justo(precio) if precio or J.sin_cargo(job) else "—", _org,
                  T.AZUL if precio or J.sin_cargo(job) else T.AMBAR),
                 ("coste", t("Cost so far"), T.dinero_justo(c["total"]), t("labour + receipts"), T.AMBAR),
                 ("gan", t("Profit"), T.dinero_justo(gan) if precio else "—",
                  (t("{p}% of the price", p=f"{100 * gan / precio:.0f}") if precio else t("set its price")),
                  (T.ROJO if gan < 0 else T.VERDE) if precio else T.GRIS_TXT),
                 ("fac", t("Invoiced"), T.dinero_justo(fact),
                  (t("{x} to invoice", x=T.dinero_justo(max(0.0, precio - fact))) if precio > fact + 0.005
                   else t("{n} invoice(s)", n=len(facs)) if facs else t("nothing yet")), "#8e44ad")]
        k = _cifras(f"jobm_{jid}", items)
        if k == "precio" and pr.get("origen") == "quote" and pr.get("cotizacion"):
            from core import quotes_ui as _QU
            _QU.abrir(pr.get("cotizacion"))               # v773 · XER-11
            st.session_state["_admin_nav_pending"] = ("finanzas", "📄 Cotizaciones")
            st.rerun()
        elif k == "fac" and facs and precio <= fact + 0.005:
            from core import invoices_ui as _IU
            _IU.abrir(facs[0].get("ID", ""))              # v773 · XER-11
            st.session_state["_admin_nav_pending"] = ("finanzas", "🧾 Facturas")
            st.rerun()
        elif k == "fac" and precio > fact + 0.005 and J.estado(job) in (J.HECHO,):
            st.session_state[f"_jobm_{jid}"] = "cyf"
            st.rerun()
        elif k == "fac" and precio > fact + 0.005:
            _diferir("facturar", jid)
        elif k:
            st.session_state[f"_jobm_{jid}"] = "" if sel == k else k
            st.rerun()
        if sel == "precio":
            st.caption(t(":material/sell: The price is {o}. Change it in «Edit details», below.", o=_org))
        elif sel == "gan":
            st.caption(t(":material/calculate: Profit = the price − what it cost. Until it is done, against the "
                         "larger of what it cost so far and the cost it was priced with ({x}).",
                         x=T.dinero_justo(rev.get("costo_estimado", c["total"]))))
    # Las horas, una línea por persona (en columnas el móvil la partía en cuatro renglones)
    noms = _nombres([str(x.get("usuario", "")) for x in c["personas"]])
    T.section(t("Labour"), t("{h} · from the time clock × each person's rate", h=_hm(c["horas"]))
              + (" · " + t("{h} estimated", h=_hm(_est_h)) if _est_h else ""))
    for x in c["personas"]:
        _u = str(x.get("usuario", ""))
        st.markdown(":material/person: %s <span style='color:%s'>· %s × %s/h</span> = **%s**"
                    % (_esc(noms.get(_u, _u)), T.GRIS_TXT, _esc(_hm(x.get("horas"))),
                       T.dinero_justo(x.get("tarifa"), html=True), T.dinero_justo(x.get("costo"), html=True)), unsafe_allow_html=True)
    if not c["personas"]:
        st.caption(t("Nobody has clocked in to it yet."))
    if c["sin_tarifa"]:
        st.caption(t(":material/warning: {x} with no hourly rate: their hours add $0 (set it in Planning → Workers).",
                     x=", ".join(noms.get(u, u) for u in c["sin_tarifa"])))
    if _est_h and c["horas"] > _est_h:
        st.caption(":orange[" + t(":material/schedule: {x} over the {e} estimated in the price.",
                                  x=_hm(c["horas"] - _est_h), e=_hm(_est_h)) + "]")
    # v744 · con los céntimos que tiene, como «Cost so far» encima (lo visto al medir v743: «$0.00» junto a «$0»)
    T.section(t("Purchases"), T.dinero_justo(c["compras"]) + (" · " + t("they count in {p}", p=par) if par else ""))
    try:
        from core.projects_ui import render_expenses
        render_expenses(jid, grupo, can_delete=True, key_prefix=f"jobg_{jid}", ver_costos=False)
    except Exception as e:
        logger.warning("jobs_ui: los recibos de %s: %s", jid, e)
        st.caption(t("The receipts could not be loaded right now."))


def _detalle(jid, grupo) -> None:
    job = J.get(jid)
    if not job:
        _alias = J.por_alias(jid)
        if _alias:
            st.session_state["_job_open"] = _alias
            st.rerun()
        st.warning(t("The job was not found."))
        st.session_state.pop("_job_open", None)
        return
    if not tenant.exigir(job, t("This job")):
        return
    if st.button(t(":material/arrow_back: Back to jobs"), key="jobd_back"):
        st.session_state.pop("_job_open", None)
        st.rerun()
    obras = _obras(grupo)
    d = J.datos(job)
    st.markdown("### %s · %s" % (_esc(jid), _esc(job.get("Name", ""))))
    st.markdown(_chip_tipo(job) + " " + _chip_estado(job) + " <span style='color:%s;font-size:%dpx'>%s</span>"
                % (T.GRIS_TXT, T.FS_MD, _esc(_para(job, obras))), unsafe_allow_html=True)
    par = str(job.get("ParentID", "")).strip()
    if par:
        c1, c2 = st.columns([4, 1.3], vertical_alignment="center")
        c1.info(t(":material/link: Part of **{o}** — its hours and costs add to that project's costs, and it is "
                  "invoiced with it.", o=str((obras.get(par) or {}).get("Name", par))))
        if c2.button(t(":material/open_in_new: Open the project"), key="jobd_obra", width="stretch"):
            st.session_state["_prjsel_pending"] = par
            st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")
            st.rerun()

    izq, der = st.columns([1.4, 1], gap="large")
    with izq:
        T.section(t("Where and when"))
        _ub = str(job.get("Location", "") or "")
        from core import maps
        noms = _nombres(J.cuadrilla(job))
        _donde = (":material/place: " + maps.maps_link_md(_ub)) if _ub else (":material/place: " + t("no address yet"))
        st.markdown("%s  \n:material/event: %s  \n:material/groups: %s"
                    % (_donde, _esc(_cuando(job)),
                       _esc(", ".join(noms.get(u, u) for u in J.cuadrilla(job)) or t("nobody yet"))))
        _dinero(job, grupo, obras)
        _ins = str(job.get("Instructions", "") or "").strip()
        _chk = list(d.get("checklist") or [])
        T.section(t("Instructions"), t("{n} to check", n=len(_chk)) if _chk else "")
        _marc = set((d.get("hecho") or {}).get("checklist") or [])
        for i, x in enumerate(_chk):
            # v771 · por lo que dice (y su puesto, por si se repite): la oficina puede cambiar la lista
            st.checkbox(x, value=x in _marc, key=f"jobd_ck_{jid}_{i}_{edicion.huella(x)}", disabled=True)
        if _ins:
            st.markdown(_esc(_ins).replace("\n", "  \n"))
        if not _chk and not _ins:
            st.caption(t("No instructions yet."))
        T.section(t("Proof from the field"))
        _constancia(job)
    with der:
        T.section(t("Progress"))
        _timeline(job)
        # v727 · las horas y el precio, en «Money» (a la izquierda), con lo que costó y lo facturado
        _acciones(job, grupo)

    _editar(job, grupo, obras)
    T.section(t("Files"))
    try:
        from core.projects_ui import _archivos_section
        _archivos_section(jid)
    except Exception as e:
        logger.warning("jobs_ui: los archivos de %s: %s", jid, e)
        st.caption(t("The files could not be loaded right now."))


def _acciones(job, grupo) -> None:
    jid = str(job.get("ID", ""))
    est = J.estado(job)
    T.section(t("Actions"))
    aislado = J.es_aislado(job)
    if est == J.HECHO:
        if aislado and not J.sin_cargo(job):
            # v727 · «Close and invoice»: cierra y abre la factura nueva con su cliente, su línea y su precio. E1: sin
            # precio, lo pide aquí con su coste a la vista (que nada salga a $0)
            from core import finance as F
            _abierto = st.session_state.get(f"_jobm_{jid}") == "cyf"
            if st.button(t(":material/receipt_long: Close and invoice"), type="primary", width="stretch",
                         key=f"jobd_cyf_{jid}",
                         help=t("Closes the job and opens the new invoice with its client, its line and its price.")):
                if F.precio_trabajo(job) > 0:
                    _diferir("cerrar_facturar", jid)
                st.session_state[f"_jobm_{jid}"] = "" if _abierto else "cyf"
                st.rerun()
            if _abierto and F.precio_trabajo(job) <= 0:
                _pedir_precio(job, grupo)
            elif _abierto:
                if st.button(t(":material/receipt_long: Close and invoice {x}", x=T.dinero_justo(F.precio_trabajo(job))),
                             width="stretch", key=f"jobd_cyf2_{jid}"):
                    _diferir("cerrar_facturar", jid)
        if st.button(t(":material/check_circle: Close"), type="secondary" if aislado else "primary", width="stretch",
                     key=f"jobd_cerrar_{jid}",
                     help=(t("Without invoicing now: it stays in Finance → Summary as «done and not invoiced».")
                           if aislado else t("The office closes it once the work is done and checked."))):
            _diferir("cerrar", jid)
        if st.button(t(":material/undo: Reopen"), width="stretch", key=f"jobd_reabrir_{jid}"):
            _diferir("reabrir", jid)
    if aislado and est in (J.CERRADO, J.ARCHIVADO):
        try:
            from core import invoices as INV
            _pend = INV.pendiente_de_facturar(jid, grupo, job)
        except Exception:
            _pend = 0.0
        if _pend > 0:
            if st.button(t(":material/receipt_long: Invoice {x}", x=T.dinero_justo(_pend)), type="primary",
                         width="stretch", key=f"jobd_fac_{jid}",
                         help=t("Opens the new invoice with its client, its line and what is left of its price.")):
                _diferir("facturar", jid)
    if est in (J.POR_PROGRAMAR, J.PROGRAMADO, J.EN_CURSO):
        _programar(job, grupo, abierto=(est == J.POR_PROGRAMAR))
        _marcar_hecho_oficina(job)
    if est == J.EN_PAUSA:
        if st.button(t(":material/play_arrow: Resume"), type="primary", width="stretch", key=f"jobd_reanudar_{jid}"):
            _diferir("reanudar", jid)
    elif est in (J.POR_PROGRAMAR, J.PROGRAMADO, J.EN_CURSO):
        if st.button(t(":material/pause: Put on hold"), width="stretch", key=f"jobd_pausar_{jid}"):
            _diferir("pausar", jid)
    if est == J.CERRADO:                          # v777 · PLA-21: se cerró por error, o falta una visita
        if st.button(t(":material/undo: Reopen"), width="stretch", key=f"jobd_reabrir_{jid}",
                     help=t("Back to «In progress»: the crew sees it again. An invoice already made stays as it is.")):
            _diferir("reabrir", jid)
    if est in (J.CERRADO, J.CANCELADO):
        if st.button(t(":material/archive: Archive"), width="stretch", key=f"jobd_archivar_{jid}"):
            _diferir("archivar", jid)
    if est in (J.ARCHIVADO, J.CANCELADO):         # v340 · lo que se archiva o se cancela tiene camino de vuelta
        if st.button(t(":material/unarchive: Restore"), width="stretch", key=f"jobd_restaurar_{jid}",
                     help=t("An archived job goes back to how it was; a cancelled one, to «To schedule».")):
            _diferir("restaurar", jid)
    if J._iso(job.get("StartDate")):
        if st.button(t(":material/calendar_view_week: See it on the board"), width="stretch", key=f"jobd_tab_{jid}"):
            _f = _a_date(job.get("StartDate")) or clock.today(grupo)
            st.session_state["ros_lunes"] = (_f - timedelta(days=_f.weekday())).isoformat()
            st.session_state["_admin_nav_pending"] = ("planificacion", "🎛 Panel")
            st.rerun()
    if est not in J.FUERA:
        with st.expander(t("Cancel the job"), icon=":material/cancel:", key=f"exp_jobd_cancel_{jid}"):
            motivo = st.text_input(t("Why (optional)"), key=f"jobd_motivo_{jid}")
            st.caption(t("It is taken off the board from today. The hours already worked stay on it."))
            if st.button(t(":material/cancel: Cancel the job"), key=f"jobd_cancelar_{jid}", width="stretch"):
                _diferir("cancelar", jid, motivo=motivo)


def _pedir_precio(job, grupo) -> None:
    """E1 (aprobada el 06/12): un aislado SIN precio no sale a $0. «Close and invoice» lo pide aquí, con lo que costó
    a la vista; se guarda en el trabajo (tecleado) antes de cerrarlo."""
    from core import expenses as E
    from core import finance as F
    jid = str(job.get("ID", ""))
    try:
        _c = E.costo_trabajo(jid, grupo)["total"]
    except Exception:
        _c = 0.0
    # v757 · D7 del tracker: lo que saldría por el OFICIO de cada uno (horas × su precio de venta + recibos a costo).
    # Es una propuesta: la caja la trae puesta y la oficina la cambia; se guarda solo con el botón.
    try:
        _po = F.precio_por_oficios(jid, grupo)
    except Exception:
        _po = {"total": 0.0, "personas": [], "sin_oficio": [], "compras": 0.0}
    with st.container(border=True, key=f"jobd_precio_box_{jid}"):
        st.markdown(t(":material/sell: **This job has no price yet.** It cost {c} so far: what do you charge for it?",
                      c=T.dinero_justo(_c)))     # v744 · como «Cost so far» de la ficha
        if _po["personas"]:
            _ne = _nombres([x["usuario"] for x in _po["personas"]] + list(_po["sin_oficio"]))
            st.caption(t(":material/engineering: From their trades: {x}{r} = **{p}**.", x="; ".join(
                f"{_ne.get(x['usuario'], x['usuario'])} {x['horas']:g} h × {T.dinero_justo(x['venta'])} "
                f"({x['oficio']})" for x in _po["personas"]),
                r=(t(" + receipts at cost {c}", c=T.dinero_justo(_po["compras"])) if _po["compras"] > 0 else ""),
                p=T.dinero_justo(_po["total"])))
        if _po["sin_oficio"]:
            _ne = _nombres(list(_po["sin_oficio"]))
            st.caption(t(":material/person_alert: No trade with a sell price, so their hours are not in that figure: "
                         "{x} (set it in Planning → Workers).", x=", ".join(_ne.get(u, u) for u in _po["sin_oficio"])))
        v = st.number_input(t("Price ex GST"), min_value=0.0, value=float(_po["total"] if _po["personas"] else 0.0),
                            step=50.0, key=f"jobd_precio_{jid}")
        if st.button(t(":material/receipt_long: Save the price, close and invoice"), type="primary", width="stretch",
                     key=f"jobd_precio_ok_{jid}", disabled=v <= 0):
            _diferir("cerrar_facturar", jid, precio=float(v))


def _programar(job, grupo, abierto=False) -> None:
    from core.projects_ui import _avisar_asignados, _field_users
    jid = str(job.get("ID", ""))
    with st.expander(t("Schedule"), icon=":material/event:", expanded=abierto, key=f"exp_jobd_prog_{jid}_{abierto}"):
        h1, h2 = J.franja(job)
        a, b = st.columns(2)
        desde = a.date_input(t("From"), value=_a_date(job.get("StartDate")), key=f"jobd_d1_{jid}",
                             format="DD/MM/YYYY")
        hasta = b.date_input(t("To"), value=_a_date(job.get("EndDateEst")), key=f"jobd_d2_{jid}",
                             format="DD/MM/YYYY")
        c, d = st.columns(2)
        t1 = c.time_input(t("Starts at"), value=_a_time(h1), key=f"jobd_h1_{jid}", step=900)
        t2 = d.time_input(t("Ends at"), value=_a_time(h2), key=f"jobd_h2_{jid}", step=900)
        campos = _field_users(grupo)
        campos = campos + [u for u in J.cuadrilla(job) if u not in campos]
        _ne = _nombres(campos)
        crew = st.multiselect(t("Crew"), campos, default=J.cuadrilla(job), key=f"jobd_crew_{jid}",
                              select_all=False, format_func=lambda u: _ne.get(u, u))
        _certs = [x for x in str(job.get("RequiredCerts", "")).split(";") if x.strip()]
        if crew:
            _avisar_asignados(crew, grupo, exclude_pid=jid, certs_req=_certs,
                              fechas=(desde, hasta or desde) if desde else None)
        tab = st.checkbox(t("Put it on the board for the crew on those days"), value=True, key=f"jobd_tab_ck_{jid}")
        if st.button(t(":material/event_available: Save the plan"), type="primary", key=f"jobd_prog_{jid}",
                     width="stretch"):
            _diferir("programar", jid, desde=desde.isoformat() if desde else "",
                     hasta=hasta.isoformat() if hasta else "", h1=t1.strftime("%H:%M") if t1 else "",
                     h2=t2.strftime("%H:%M") if t2 else "", crew=list(crew), tablero=tab)


def _marcar_hecho_oficina(job) -> None:
    jid = str(job.get("ID", ""))
    with st.expander(t("Mark it done"), icon=":material/task_alt:", key=f"exp_jobd_hecho_{jid}"):
        st.caption(t("Usually the crew does it from the phone. From the office, when they told you by phone or "
                     "the docket came in."))
        nota = st.text_input(t("One line"), key=f"jobd_nota_{jid}",
                             placeholder=t("Delivered, docket signed by the site manager"))
        fotos = st.file_uploader(t("Photos (optional)"), key=f"jobd_fotos_{jid}", accept_multiple_files=True,
                                 type=["jpg", "jpeg", "png", "webp"])
        if st.button(t(":material/task_alt: Mark done"), type="primary", key=f"jobd_hecho_{jid}", width="stretch"):
            _enviar_hecho(jid, f"jobd_{jid}", nota, fotos)
        _sin_foto_pendiente(jid, f"jobd_{jid}", nota)


def _editar(job, grupo, obras) -> None:
    from core import clientes as CL
    jid = str(job.get("ID", ""))
    d = J.datos(job)
    with st.expander(t("Edit details"), icon=":material/edit:", key=f"exp_jobd_edit_{jid}"):
        tipos = {str(tp.get("ID")): tp for tp in J.list_tipos(grupo, incluir_inactivos=True)}
        _tid0 = str(d.get("tipo_id") or J.tipo_de(job).get("ID", ""))
        if _tid0 and _tid0 not in tipos:
            tipos[_tid0] = J.get_tipo(_tid0) or {"ID": _tid0, "Name": job.get("Type", _tid0)}
        c1, c2 = st.columns(2)
        _ops, _i = ui.opciones_con_actual(list(tipos), _tid0)
        tid = c1.selectbox(t("Type"), _ops, index=_i, key=f"jobe_tipo_{jid}",
                           format_func=lambda k: str(tipos.get(k, {}).get("Name", k)))
        titulo = c2.text_input(t("What"), value=str(job.get("Name", "")), key=f"jobe_tit_{jid}")
        modo = st.radio(t("It is…"), [J.MODO_OBRA, J.MODO_AISLADO], horizontal=True,
                        index=0 if str(job.get("ParentID", "")).strip() else 1, key=f"jobe_modo_{jid}",
                        format_func=lambda m: t("Part of a project") if m == J.MODO_OBRA else t("A standalone service"))
        cambios = {"tipo_id": tid, "titulo": titulo}
        if modo == J.MODO_OBRA:
            _po = [p for p in obras if str(obras[p].get("Status", "")) != P.ARCHIVADO
                   or p == str(job.get("ParentID", ""))]
            if _po:
                _po, _i = ui.opciones_con_actual(_po, str(job.get("ParentID", "")))
                cambios["parent_id"] = st.selectbox(t("Project"), _po, index=_i, key=f"jobe_obra_{jid}",
                                                    format_func=lambda p: f"{obras.get(p, {}).get('Name', p)} ({p})")
        else:
            cambios["parent_id"] = ""
            _cl = {str(c.get("ID")): str(c.get("Name", "")) for c in CL.list_clientes(grupo)}
            _c0 = str(job.get("ClientID", ""))
            # ⚠️ v487: el cliente guardado se ANTEPONE aunque ya no esté activo (si no, «Save» lo borraba)
            _co, _i = ui.opciones_con_actual([_SIN] + list(_cl), _c0)
            _cid = st.selectbox(t("Client"), _co, index=_i, key=f"jobe_cli_{jid}",
                                format_func=lambda k: t("— no client —") if k == _SIN
                                else _cl.get(k, str(job.get("Client", "")) or k))
            cambios["cliente_id"] = "" if _cid == _SIN else _cid
            if cambios["cliente_id"]:
                cambios["cliente"] = _cl.get(_cid) or (str(job.get("Client", "")) if _cid == _c0 else "")
            else:
                cambios["cliente"] = "" if _c0 else str(job.get("Client", ""))
            _px = _precio(grupo, tipos.get(tid), f"jobe_p_{jid}", d.get("precio") or {})
            if _px is not None:
                cambios["precio"] = _px
        cambios["direccion"] = st.text_input(t("Address"), value=str(job.get("Location", "")), key=f"jobe_dir_{jid}")
        if cambios["direccion"] != str(job.get("Location", "")):
            cambios["lat"], cambios["lng"] = "", ""
        cambios["checklist"] = [x for x in st.text_area(
            t("Checklist (one per line)"), value="\n".join(d.get("checklist") or []), key=f"jobe_chk_{jid}",
            height=110).replace("\r", "").split("\n") if x.strip()]
        cambios["instrucciones"] = st.text_area(t("Notes for the crew"), value=str(job.get("Instructions", "")),
                                                key=f"jobe_ins_{jid}", height=80)
        if st.button(t(":material/save: Save"), type="primary", key=f"jobe_guardar_{jid}", width="stretch"):
            _diferir("editar", jid, cambios=cambios)


# ── Los tipos ────────────────────────────────────────────────────────────────
def _campos_tipo(grupo, pref, tp=None) -> dict:
    from core import catalogo as CAT, credentials
    tp = tp or {}
    c1, c2, c3 = st.columns([2, 1, 2])
    nombre = c1.text_input(t("Name"), value=str(tp.get("Name", "")), key=f"{pref}_nom",
                           placeholder=t("Lift car protection"))
    color = c2.color_picker(t("Colour"), value=J.color_tipo(tp, "#2e6da4"), key=f"{pref}_col")
    modo = c3.radio(t("Usually…"), [J.MODO_OBRA, J.MODO_AISLADO], horizontal=True,
                    index=1 if str(tp.get("Mode", "")) == J.MODO_AISLADO else 0, key=f"{pref}_modo",
                    format_func=lambda m: t("Part of a project") if m == J.MODO_OBRA else t("Standalone"))
    _c0 = [x for x in str(tp.get("Certs", "")).split(";") if x.strip()]
    certs = st.multiselect(t("Certificates it needs"), sorted(set(credentials.CATALOGO) | set(_c0)), default=_c0,
                           key=f"{pref}_certs", select_all=False)
    serv = CAT.list_items(grupo, tipo=CAT.SERVICIO)
    _s = {str(i.get("ID")): str(i.get("Name", "")) for i in serv}
    _s0 = str(tp.get("ServiceID", "") or "")
    _so, _i = ui.opciones_con_actual([_SIN] + list(_s), _s0)      # v487: uno ya inactivo no se borra al guardar
    sid = st.selectbox(t("Price when standalone (a service from Finance → Catalogue)"), _so,
                       index=_i, key=f"{pref}_serv",
                       format_func=lambda k: t("— typed on each job —") if k == _SIN else _s.get(k, k))
    chk = st.text_area(t("Checklist (one per line)"), value=str(tp.get("Checklist", "")), key=f"{pref}_chk", height=110)
    ps = st.toggle(t("Needs the Pre-Start to clock out (like a project)"),
                   value=J.pide_prestart(tp) if tp else True, key=f"{pref}_ps")
    return {"Name": nombre, "Color": color, "Mode": modo, "Certs": ";".join(certs), "Checklist": chk.strip(),
            "ServiceID": "" if sid == _SIN else sid, "PreStart": "SI" if ps else "NO"}


def _tipos(grupo) -> None:
    if st.button(t(":material/arrow_back: Back to jobs"), key="jobt_back"):
        st.session_state.pop("_jobt_open", None)
        st.rerun()
    st.markdown("#### " + t(":material/category: Job types"))
    st.caption(t("Each company keeps its own list. A type brings its defaults (colour on the board, certificates, "
                 "checklist, price, Pre-Start); every job can change them."))
    tipos = J.list_tipos(grupo, incluir_inactivos=True)
    if not tipos:
        if st.button(t(":material/playlist_add: Add the usual ones"), key="jobt_sembrar", type="primary"):
            _diferir("sembrar", "")
    try:
        from core import catalogo as CAT
        _sn = {str(i.get("ID")): str(i.get("Name", "")) for i in CAT.list_items(grupo, tipo=CAT.SERVICIO,
                                                                                    incluir_inactivos=True)}
    except Exception:
        _sn = {}
    for tp in tipos:
        tid = str(tp.get("ID", ""))
        activo = str(tp.get("Active", "SI")).strip().upper() in J._SI
        with st.container(border=True):
            a, b, c, e, f = st.columns([1.2, 1.3, 1.5, 1.6, 3], vertical_alignment="center")
            a.markdown(T.chip(str(tp.get("Name", "")), J.color_tipo(tp)) +
                       ("" if activo else " " + T.chip(t("inactive"), T.GRIS_TXT)), unsafe_allow_html=True)
            _sub = "<span style='color:%s;font-size:%dpx'>%s</span><br>%s"
            b.markdown(_sub % (T.GRIS_TXT, T.FS_SM, _esc(t("usually")),
                               _esc(t("Part of a project") if tp.get("Mode") == J.MODO_OBRA else t("Standalone"))),
                       unsafe_allow_html=True)
            c.markdown(_sub % (T.GRIS_TXT, T.FS_SM, _esc(t("needs")),
                               _esc(str(tp.get("Certs", "")).replace(";", ", ") or "—") + "<br>"
                               + _esc(t("Pre-Start: yes") if J.pide_prestart(tp) else t("Pre-Start: no"))),
                       unsafe_allow_html=True)
            e.markdown(_sub % (T.GRIS_TXT, T.FS_SM, _esc(t("price if standalone")),
                               _esc(_sn.get(str(tp.get("ServiceID", "")), "") or t("typed on each job"))),
                       unsafe_allow_html=True)
            f.markdown(_sub % (T.GRIS_TXT, T.FS_SM, _esc(t("checklist")),
                               _esc(" · ".join(J.checklist_de_tipo(tp)) or "—")), unsafe_allow_html=True)
            with st.expander(t("Edit"), icon=":material/edit:", key=f"exp_jobt_ed_{tp.get('ID', '')}"):
                datos = _campos_tipo(grupo, f"jobt_{tid}", tp)
                datos["Active"] = "SI" if st.toggle(t("Active (offered in new jobs)"), value=activo,
                                                    key=f"jobt_{tid}_act") else "NO"
                if st.button(t(":material/save: Save"), type="primary", key=f"jobt_{tid}_guardar", width="stretch"):
                    _diferir("tipo_editar", tid, cambios=datos)
    g = st.session_state.get("_jobt_gen", 0)
    with st.expander(t("New type"), icon=":material/add:", expanded=not tipos, key=f"exp_jobt_nuevo_{g}_{not tipos}"):
        datos = _campos_tipo(grupo, f"jobtn{g}")
        if st.button(t(":material/add: Create type"), type="primary", key=f"jobtn{g}_crear", width="stretch"):
            _diferir("tipo_nuevo", "", datos={
                "nombre": datos["Name"], "color": datos["Color"], "modo": datos["Mode"], "certs": datos["Certs"],
                "checklist": datos["Checklist"], "servicio_id": datos["ServiceID"],
                "prestart": datos["PreStart"] == "SI"})


# ── El campo: «My jobs» en My projects ───────────────────────────────────────
def tarjetas_campo(usuario, grupo) -> int:
    """Las tarjetas de los trabajos de esta persona (de hoy a 7 días, y los sin fecha), para «My projects». Devuelve
    cuántas pintó. Fichar en el trabajo, navegar, ver las instrucciones y darlo por hecho con una foto y una línea."""
    try:
        jobs = J.de_persona(grupo, usuario)
    except Exception as e:
        logger.warning("jobs_ui.tarjetas_campo: %s", e)
        return 0
    _hacer_pendiente(grupo)
    if not jobs:
        return 0
    hoy = clock.today(grupo)
    obras = _obras(grupo)
    T.section(t("My jobs"), t("deliveries, cages, scaffolding…"))
    for j in jobs:
        _tarjeta_campo(j, usuario, grupo, obras, hoy)
    return len(jobs)


def _tarjeta_campo(j, usuario, grupo, obras, hoy) -> None:
    from core import maps
    jid = str(j.get("ID", ""))
    est = J.estado(j)
    with st.container(border=True):
        h1, h2 = J.franja(j)
        _chips = [_chip_tipo(j), _chip_estado(j)]
        if J.del_dia(j, hoy):
            _chips.append(T.chip(t("today") + (f" · {h1}–{h2}" if h1 and h2 else ""), T.AZUL))
        st.markdown(" ".join(_chips), unsafe_allow_html=True)
        par = str(j.get("ParentID", "")).strip()
        _para_q = (t("for {o}", o=str((obras.get(par) or {}).get("Name", par))) if par
                   else str(j.get("Client", "")))
        st.markdown("**%s**  \n<span style='color:%s;font-size:%dpx'>%s · %s</span>"
                    % (_esc(j.get("Name", "")), T.GRIS_TXT, T.FS_MD, _esc(_para_q), _esc(_cuando(j))),
                    unsafe_allow_html=True)
        _ub = str(j.get("Location", "") or "")
        if _ub:
            st.markdown(":material/place: " + _esc(_ub))
            st.link_button(t("Navigate"), maps.maps_url(_ub), icon=":material/navigation:", width="stretch")
        otros = [u for u in J.cuadrilla(j) if u != usuario]
        if otros:
            _n = _nombres(otros)
            st.caption(t("With {x}", x=", ".join(_n.get(u, u) for u in otros)))
        _chk = list(J.datos(j).get("checklist") or [])
        _ins = str(j.get("Instructions", "") or "").strip()
        marcados = []
        if _chk or _ins:
            with st.expander(t("Instructions ({n})", n=len(_chk)) if _chk else t("Instructions"),
                             key=f"exp_jobc_ins_{jid}"):
                for i, x in enumerate(_chk):
                    if st.checkbox(x, key=f"jobc_ck_{jid}_{i}_{edicion.huella(x)}", disabled=est in (J.HECHO,)):
                        marcados.append(x)
                if _ins:
                    st.markdown(_esc(_ins).replace("\n", "  \n"))
        if est == J.HECHO:
            st.caption(t(":material/task_alt: Done — the office closes it."))
            return
        if est == J.EN_PAUSA:
            st.caption(t(":material/pause: On hold: the office will tell you when it resumes."))
            return
        if st.button(t(":material/login: Clock in to this job"), type="primary", width="stretch", key=f"jobc_in_{jid}"):
            from core import timeclock_ui
            timeclock_ui._fichar(_mi_nombre(), str(j.get("Name", "")), grupo, usuario, jid)
        with st.expander(t("Done"), icon=":material/task_alt:", key=f"exp_jobc_hecho_{jid}"):
            foto = st.file_uploader(t("Photo"), key=f"jobc_foto_{jid}", accept_multiple_files=True,
                                    type=["jpg", "jpeg", "png", "webp"])
            nota = st.text_input(t("One line"), key=f"jobc_nota_{jid}",
                                 placeholder=t("Delivered, docket signed by Greg"))
            if st.button(t("Send"), type="primary", width="stretch", key=f"jobc_env_{jid}"):
                _enviar_hecho(jid, f"jobc_{jid}", nota, foto, marcados)
            _sin_foto_pendiente(jid, f"jobc_{jid}", nota, marcados)


# ── La obra: «Jobs in this project» (pestaña Costs) ──────────────────────────
def bloque_obra(pid, grupo) -> None:
    """Los trabajos que forman parte de la obra `pid` (T5: sus horas y costes son de ella), y crear uno para ella."""
    try:
        jobs = J.de_obra(grupo, pid)
    except Exception as e:
        logger.warning("jobs_ui.bloque_obra %s: %s", pid, e)
        return
    T.section(t("Jobs in this project"), t("deliveries, scaffolding… — their hours and costs are this project's"))
    # v727 · y lo que costó cada uno (está en el coste de la obra: la cifra «Jobs» de arriba)
    try:
        from core import expenses as E
        _cj = {x["id"]: x for x in E.costo_trabajos(pid, grupo)["items"]}
    except Exception as e:
        logger.warning("jobs_ui.bloque_obra: costes de %s: %s", pid, e)
        _cj = {}
    for j in jobs:
        jid = str(j.get("ID", ""))
        a, b, c, e, d = st.columns([1, 3.2, 1.3, 1.1, 1], vertical_alignment="center")
        a.markdown(_chip_tipo(j), unsafe_allow_html=True)
        b.markdown("**%s** · %s <span style='color:%s;font-size:%dpx'>· %s</span>"
                   % (_esc(jid), _esc(j.get("Name", "")), T.GRIS_TXT, T.FS_MD, _esc(_cuando(j))),
                   unsafe_allow_html=True)
        _x = _cj.get(jid) or {}
        _h = float(_x.get("horas", 0) or 0)
        c.markdown(_chip_estado(j) + ("<br><span style='color:%s;font-size:%dpx'>%s</span>"
                                      % (T.GRIS_TXT, T.FS_MD, _esc(_hm(_h))) if _h else ""), unsafe_allow_html=True)
        e.markdown("**%s**" % T.dinero_html(_x.get("total", 0), 0), unsafe_allow_html=True)
        if d.button(t("Open"), key=f"jobo_{pid}_{jid}", width="stretch"):
            st.session_state["_job_open"] = jid
            st.session_state["_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")
            st.rerun()
    if not jobs:
        st.caption(t("No jobs for this project yet (a delivery, a scaffold…)."))
    if st.button(t(":material/add: New job for this project"), key=f"jobo_nuevo_{pid}"):
        st.session_state["_job_nuevo"] = str(pid)
        st.session_state["_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")
        st.rerun()
