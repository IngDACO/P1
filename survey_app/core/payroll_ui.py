"""👥 Nóminas — cuentas por pagar a los usuarios (Fase 3 financiera).

Admin/propietario: generar nómina por periodo (horas × tarifa + conceptos de ley
editables), lista, detalle (editar conceptos, marcar pagada, colilla PDF, anular).
Campo: «Mis colillas» (solo lectura + descargar su colilla PDF).

v574 · probada acción por acción (Finance → Payroll): cifras que filtran, anuladas a la
vista, fechas DD/MM/YYYY, dinero con céntimos, anular con confirmación y aviso, deshacer
un pago, conceptos legibles y a la vista, y la colilla con el nombre legal y el ABN.
"""
from datetime import timedelta

from core.i18n import t, estado as _estado_txt

import pandas as pd
import streamlit as st

from core import tenant
from core import auth, clock, timeclock
from core import payroll
from core import edicion
from core import flash          # v365: mensajes que sobreviven al st.rerun()
from core.maps import literal_md
from core.num import num as _num, dmy as _dmy, parse_date as _pdt
from core import tabla
from core import ui_common as ui
import logging
logger = logging.getLogger(__name__)


def _creado_por() -> str:
    a = st.session_state.get("auth") or {}
    return str(a.get("usuario", "") or a.get("nombre", ""))


# Filtro de la lista: ID interno → (estados que entran, rótulo). ⚠️ Sin `t()` aquí: se
# construye al IMPORTAR (quedaría congelado en el idioma de ese instante, v445); el
# rótulo se traduce al pintar.
_FILTROS = {"Todas": (None, "All"),
            "PorPagar": (("emitida",), "To pay"),
            "Pagadas": (("pagada",), "Paid"),
            "Anuladas": (("anulada",), "Voided")}
# En una TABLA no se pintan `:color[]` ni `:material/…:` (v569): el estado, con un punto.
_EST_PUNTO = {"emitida": "🟠", "pagada": "🟢", "anulada": "⚫"}
_EST_ICONO = {"emitida": ":orange[:material/schedule:]", "pagada": ":green[:material/check_circle:]",
              "anulada": ":gray[:material/block:]"}


def _estado(x) -> str:
    return str(x.get("Status", "") or "emitida").lower()


def _est_celda(x) -> str:
    """El estado en una CELDA: punto + la etiqueta traducida (fuera del dict de la fila:
    verif_v452 no deja llamar en crudo a un DATO dentro de una celda)."""
    return f"{_EST_PUNTO.get(_estado(x), '')} " + _estado_txt(_estado(x))     # v672 · con mayúscula (H5)


_MAX_COLILLAS = 10         # las nóminas que se ven de entrada; el resto, con un botón


def _periodo(x) -> str:
    return f"{_dmy(x.get('PeriodFrom'))} → {_dmy(x.get('PeriodTo'))}"


def _nota_tarifa(r) -> str:
    return t("no rate — will be skipped") if _num(r) <= 0 else ""


def _accion_pendiente():
    """⚠️ v574 · ACCIÓN DIFERIDA (trampa 37): anular y deshacer un pago escriben en la
    hoja; el botón solo apunta y relanza, y se hace aquí, antes de pintar nada. Y se
    RELANZA para que el aviso salga en esta misma vista (v570): antes anular no avisaba."""
    _acc = st.session_state.pop("_nom_accion", None)
    if not _acc:
        return
    if _acc.get("accion") == "anular":
        _ok, _msg = payroll.anular(_acc.get("nid", ""))
    elif _acc.get("accion") == "saldar":          # v671 · H15: las horas fichadas tras la colilla
        _ok, _msg = payroll.saldar_horas(_acc.get("nid", ""), _acc.get("horas", 0), _creado_por(),
                                         aus_horas=_acc.get("aus", 0),      # v766 · ATL03: la ausencia que reemplazan
                                         en_colilla=_acc.get("en"))         # v768 · D3: lo que se vio, se comprueba
    else:
        _ok, _msg = payroll.deshacer_pago(_acc.get("nid", ""))
    (flash.exito if _ok else flash.error)(_msg)
    st.rerun()


def horas_sin_pagar_section(grupo, pref, desde=None, hasta=None):
    """Las horas fichadas DESPUÉS de generar la colilla de su periodo, con «Settle» (v671, H15 del ciclo 2): se
    suman a la colilla si no está pagada, o van en una colilla de ajuste si lo está. Con `desde`/`hasta`, solo ese
    periodo (la vista previa de «Generate»)."""
    try:
        _p = payroll.horas_sin_pagar(grupo)
    except Exception as e:
        logger.warning("horas_sin_pagar_section: %s", e)
        return
    if desde is not None:
        _p = [x for x in _p if x["desde"] == str(desde) and x["hasta"] == str(hasta)]
    if not _p:
        return
    st.warning(t(":material/schedule: **Hours clocked after their payslip was generated** — not paid by any "
                 "payslip yet:"))
    for x in _p[:10]:
        c1, c2 = st.columns([4, 2])
        c1.markdown(t("**{n}** · {d} → {h} · **+{x} h** (payslip {p}: {a} h; clocked now: {b} h){s}",
                      n=literal_md(x["nombre"]), d=_dmy(x["desde"]), h=_dmy(x["hasta"]), x=f"{x['dif']:.2f}",
                      p=x["nid"], a=f"{x['en_colilla']:.2f}", b=f"{x['ahora']:.2f}",
                      s=(" · " + t("already paid")) if x["pagada"] else ""))
        _aus = _num(x.get("aus_dif"))
        if _aus < 0:
            # v766 · Codex ATL03: un día vale UNA jornada; lo fichado ese día reemplaza la ausencia pagada
            c1.caption(t(":material/event_busy: Their paid absence on those days goes down by **{a} h** (it was "
                         "{b} h): one working day is paid per day.", a=f"{-_aus:.2f}", b=f"{_num(x.get('aus_en')):.2f}"))
        _lbl = (t(":material/add: Adjustment payslip (+{h} h)", h=f"{x['dif']:.2f}") if x["pagada"]
                else t(":material/add: Add +{h} h to {p}", h=f"{x['dif']:.2f}", p=x["nid"]))
        # v771 · por su colilla: con el puesto, saldada la primera, otro toque saldaba la siguiente
        if c2.button(_lbl, key=edicion.clave(pref, "saldar", x["nid"], x["desde"]), width="stretch"):
            st.session_state["_nom_accion"] = {"accion": "saldar", "nid": x["nid"],
                                               "horas": x.get("dif_exactas", x["dif"]), "aus": _aus,
                                               "en": x.get("en_exactas")}
            st.session_state.pop("_nom_gen", None)
            st.rerun()


def ausencias_distintas_section(grupo):
    """v774 · GAS-07/HOR-06: una ausencia pagada registrada, aprobada o cancelada DESPUÉS de su colilla. No se ajusta sola:
    se dice cuánto, y dónde se arregla."""
    try:
        _l = payroll.ausencias_distintas(grupo)
    except Exception as e:
        logger.warning("ausencias_distintas_section: %s", e)
        return
    if not _l:
        return
    st.warning(t(":material/event_busy: **Paid absences that changed after the payslip** (recorded, approved or cancelled later). "
                 "To settle one, void its payslip and generate the period again, or add the item to it by hand:"))
    for x in _l[:8]:
        c1, c2 = st.columns([4, 2])
        _q = (t("**{h} h** of paid absence are not in it", h=f"{x['dif']:.2f}") if x["dif"] > 0
              else t("it pays **{h} h** of absence that no longer stand", h=f"{-x['dif']:.2f}"))
        c1.markdown(t("**{n}** · {d} → {h} · {p}: {q}", n=literal_md(x["nombre"]), d=_dmy(x["desde"]), h=_dmy(x["hasta"]),
                      p=x["nid"], q=_q))
        if c2.button(t(":material/open_in_new: Open {p}", p=x["nid"]), key=edicion.clave("nom_aus", x["nid"]), width="stretch"):
            st.session_state["_nom_open"] = x["nid"]
            st.rerun()


def sin_colilla_section(grupo):
    """v774 · GAS-11: quien se quedó fuera de un periodo ya generado (una jornada abierta, una de más de 16 h, sin tarifa).
    Al arreglarlo, nada volvía a nombrarlo: «Generate» propone ya el periodo siguiente."""
    try:
        _l = payroll.sin_colilla(grupo)
    except Exception as e:
        logger.warning("sin_colilla_section: %s", e)
        return
    if not _l:
        return
    st.warning(t(":material/person_alert: **No payslip yet in a period that was already generated:**"))
    for x in _l[:8]:
        c1, c2 = st.columns([4, 2])
        c1.markdown(t("**{n}** · {d} → {h} · {x}", n=literal_md(x["nombre"]), d=_dmy(x["desde"]), h=_dmy(x["hasta"]),
                      x=" + ".join(([t("{h} h worked", h=f"{x['horas']:.2f}")] if x["horas"] > 0 else [])
                                   + ([t("{h} h of paid absence", h=f"{x['aus_h']:.2f}")] if x["aus_h"] > 0 else []))))
        if c2.button(t(":material/payments: Generate that period"), key=edicion.clave("nom_falta", x["usuario"], x["desde"]),
                     width="stretch"):
            st.session_state["_nom_gen_periodo"] = (x["desde"], x["hasta"])
            st.session_state["_nom_gen"] = True
            st.rerun()


# ── Vista admin ──────────────────────────────────────────────────
def render_nominas(grupo):
    """Lista de nóminas + lo que la pantalla CALLABA (v319).

    ⚠️ SIN cabecera propia: `home_ui._sub_header` ya pinta «Finanzas · Nóminas». Es la
    4ª vez que aparecía este título duplicado (v212, v291, v314).
    """
    if not payroll.is_configured():
        st.info(t(":material/info: Configure Google Sheets to manage payroll."))
        return
    _accion_pendiente()
    if st.session_state.get("_nom_gen"):
        _generar(grupo)
        return
    if st.session_state.get("_nom_open"):
        _detalle(grupo, st.session_state["_nom_open"])
        return

    # (los mensajes de generar los pinta `flash`, desde la shell — ver core/flash.py)

    # ⚠️ v574 · CON las anuladas: antes desaparecían sin rastro (filtro «Voided»).
    noms = payroll.list_nominas(grupo, incluir_anuladas=True)
    r = payroll.resumen(grupo)
    _vivas = [x for x in noms if _estado(x) != "anulada"]
    _npag = sum(1 for x in _vivas if _estado(x) == "pagada")
    _peri = sorted({(str(x.get("PeriodFrom", "")), str(x.get("PeriodTo", "")))
                    for x in _vivas}, reverse=True)

    # ── Las 3 cifras, ACTIVAS (v574: eran HTML): cada una aplica su filtro ──
    from core import theme as T
    _K = [("apag", t("To pay"), T.dinero(r["a_pagar"], 2),
           t("{n} issued and unpaid", n=len(_vivas) - _npag), "PorPagar"),
          ("pag", t("Paid"), T.dinero(r["pagado"], 2), t("{n} paid", n=_npag), "Pagadas"),
          ("tot", t("Payslips"), str(r["n"]), t("{n} period(s)", n=len(_peri)), "Todas")]
    if r["a_pagar"] > 0:
        st.markdown("<style>.st-key-cpxkpi_nom_apag button{border-left-color:#c0392b!important}"
                    ".st-key-cpxkpi_nom_apag button p:nth-child(2):not(:last-child)"
                    "{color:#c0392b!important}</style>", unsafe_allow_html=True)
    st.markdown(T.dos_por_fila("cpx_nom_kpis"), unsafe_allow_html=True)   # v576 · 2 por fila en estrecho
    with st.container(key="cpx_nom_kpis"):
        for _col, (_s, _l, _v, _pie, _fl) in zip(st.columns(3), _K):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_nom_{_s}", width="stretch"):
                st.session_state["_nom_filt_pending"] = _fl
                st.rerun()

    if st.button(t(":material/add_circle: Generate payroll"), type="primary", key="nom_gen_btn"):
        st.session_state["_nom_gen"] = True
        st.rerun()

    horas_sin_pagar_section(grupo, "nom_lst")
    ausencias_distintas_section(grupo)
    sin_colilla_section(grupo)

    if not noms:
        st.caption(t("No payslips yet. Generate the first one with «Generate payroll»."))
        return

    # ── Filtros: estado (recordado) y periodo ────────────────────
    _pp = st.session_state.pop("_nom_filt_pending", None)
    if _pp in _FILTROS:
        st.session_state["cpxseg_nom_filt"] = _pp
    _filt = st.radio(t("Filter"), list(_FILTROS), format_func=lambda o: t(_FILTROS[o][1]),
                     horizontal=True, key="cpxseg_nom_filt", label_visibility="collapsed",
                     persist_state="session")
    ui.cifras_del_total((_filt or "Todas") != "Todas")
    _entran = _FILTROS.get(_filt or "Todas", (None, ""))[0]
    # Hoy son 5 filas del mismo periodo; en un año son 60 y la tabla deja de servir.
    # ⚠️ v574 · la opción «todos» es un ID interno (verif_v436: no se compara con un
    # texto traducido) y los periodos se leen DD/MM/YYYY (salían en ISO).
    _OPT_TODOS = "__todos__"
    _ids = {f"{d}|{h}": (d, h) for d, h in sorted({(str(x.get("PeriodFrom", "")),
                                                     str(x.get("PeriodTo", "")))
                                                    for x in noms}, reverse=True)}
    _sel = st.selectbox(t("Period"), [_OPT_TODOS] + list(_ids), key="nom_per_filt",
                        label_visibility="collapsed",
                        format_func=lambda o: t("All periods") if o == _OPT_TODOS else
                        f"{_dmy(_ids[o][0])} → {_dmy(_ids[o][1])}")
    _rows = [x for x in noms
             if (_entran is None or _estado(x) in _entran)
             and (_sel == _OPT_TODOS
                  or (str(x.get("PeriodFrom", "")), str(x.get("PeriodTo", ""))) == _ids.get(_sel))]
    _rows = sorted(_rows, key=lambda x: (str(x.get("PeriodTo", "")),
                                         str(x.get("Name", ""))), reverse=True)

    # ── Lo que la pantalla no decía ──────────────────────────────
    # (a) colillas de $0 porque esa persona no tenía tarifa/hora cuando se generó.
    #     ⚠️ Desde v346 ya NO se pueden crear (`generar` salta a quien no tiene tarifa),
    #     pero este aviso SE QUEDA: las de antes siguen en la hoja y hay que poder verlas
    #     para anularlas y regenerarlas una vez puesta la tarifa.
    _cero = sorted({str(x.get("Name", "")) for x in _rows if _estado(x) != "anulada"
                    and _num(x.get("Hours")) > 0 and _num(x.get("HourlyRate")) <= 0})
    if _cero:
        st.warning(t(":material/payments: **{n}** — hours worked but **zero base pay**: no hourly "
                     "rate. The payslip comes out at zero and the work does not count towards the cost.",
                     n=", ".join(_cero)))
        if st.button(t(":material/badge: Set rates in Workers"), key="nom_ir_users"):
            from core import home_ui
            home_ui.navegar("planificacion", "👷 Usuarios")

    # (b) gente con horas en el periodo y SIN nómina. Es el hueco que el resumen
    #     financiero marca como «Horas sin nómina», pero aquí es donde se arregla.
    if _sel != _OPT_TODOS and _sel in _ids:
        _d, _h = _ids[_sel]
        try:
            from core import timeclock, auth
            _hp = timeclock.jornada_y_proyecto(grupo, _pdt(_d), _pdt(_h))      # v767 · A15
            # ⚠️ v766 · Codex AT12: de TODAS las colillas del periodo, no de las del filtro de estado. Con «Paid»,
            # quien tenía la suya sin pagar salía «No payslip in this period despite having hours».
            _con = {str(x.get("User", "")) for x in noms if _estado(x) != "anulada"
                    and (str(x.get("PeriodFrom", "")), str(x.get("PeriodTo", ""))) == (_d, _h)}
            # ⚠️ NO `_etq`: ese nombre es la función `i18n.etiqueta` a nivel de módulo,
            # y asignarlo aquí la tapa en TODA la función (v437/v439/v440, cuarta vez).
            _etu = auth.etiqueta_usuarios(auth.list_users(grupo))
            _falta = [(_etu.get(u, u), v) for u, v in _hp.items()
                      if u not in _con and (v["jornada"] > 0 or v["proyecto"] > 0)]
        except Exception:
            _falta = []
        if _falta:
            st.error(t(":material/person_alert: No payslip in this period despite having hours: {l}",
                       l=" · ".join(t("**{n}** ({j} h on shift / {p} h on projects and jobs)", n=n,
                                      j=f"{v['jornada']:.1f}", p=f"{v['proyecto']:.1f}")
                                    for n, v in _falta)))

    if not _rows:
        st.caption(t("No payslips in this filter."))
        return

    # ── Tabla ────────────────────────────────────────────────────
    # ⚠️ El nombre PUEDE repetirse: `auth.etiqueta_usuarios` añade el login solo cuando
    # hace falta. ⚠️ v574 · UNA entrada por PERSONA: con una por colilla, quien tenía dos
    # contaba como dos homónimos y salía «ZZ Prueba nomina (zz_prueba_nomina)».
    from core import auth as _A
    _et = _A.etiqueta_usuarios(list({str(x.get("User", "")): {"User": x.get("User"), "Name": x.get("Name")}
                                     for x in noms}.values()))
    st.caption(t("Tap a payslip to see the detail, edit items and mark it paid."))
    _gen = st.session_state.get("_nom_tbl_gen", 0)
    # ⚠️ v574 · la persona FIJADA y lo que se mira primero delante (a 800 px el estado
    # quedaba fuera), dinero CON céntimos (salía «$321» por $320.78) y fechas DD/MM/YYYY.
    df = pd.DataFrame([{
        "Usuario":  _et.get(str(x.get("User", "")), str(x.get("Name", ""))),
        "Estado":   _est_celda(x),
        "Neto":     round(_num(x.get("Net")), 2),
        "Periodo":  _periodo(x),
        "Horas":    round(_num(x.get("Hours")), 2),          # v663: «8.0 h × 55 = 439.45» no cuadraba
        "Base":     round(_num(x.get("Base")), 2),
        # ⚠️ Cadena vacía, NO NaN: un nulo se pinta «None» en gris (ver el cuadro
        # en `tabla.celda`), y el pie de ESTA tabla promete que un «Rate/h» vacío
        # significa que esa persona no tiene tarifa puesta. Decía «None».
        "Rate/h": (tabla.celda(x.get("HourlyRate"), 2, "$")
                     if _num(x.get("HourlyRate")) > 0 else ""),
    } for x in _rows])
    _ev = st.dataframe(
        df, width="stretch", hide_index=True,
        # v574 · un toque en cualquier celda abre la colilla (antes, solo la casilla)
        on_select="rerun", selection_mode="single-cell",
        key=edicion.de_filas(f"nom_tbl_{_gen}", [x.get("ID", "") for x in _rows]),
        column_config=tabla.cfg(None, {"Usuario": st.column_config.TextColumn(t("Employee"), pinned=True),
                       "Estado": st.column_config.TextColumn(t("Status")),
                       "Periodo": st.column_config.TextColumn(t("Period")),
                       "Base": st.column_config.NumberColumn(t("Base pay"), format="$%,.2f"),
                       "Neto": st.column_config.NumberColumn(t("Net"), format="$%,.2f"),
                       "Rate/h": tabla.derecha(t("Rate/h"))}))
    _vv = [x for x in _rows if _estado(x) != "anulada"]
    st.caption(t("{n} payslip(s) · base pay {b} · net {nt} · voided ones do not count · an empty "
                 "«Rate/h» means that person has no rate set.", n=len(_rows),
                 b=T.dinero(sum(_num(x.get("Base")) for x in _vv), 2),
                 nt=T.dinero(sum(_num(x.get("Net")) for x in _vv), 2)))
    _s = getattr(_ev, "selection", None)
    _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    if _sr and 0 <= _sr[0] < len(_rows):
        # ⚠️ Otra generación de clave: soltar el estado del widget no llega al navegador
        # (trampa 31) y al volver la tabla reabriría la misma colilla.
        st.session_state["_nom_tbl_gen"] = _gen + 1
        st.session_state["_nom_open"] = str(_rows[_sr[0]].get("ID", ""))
        st.rerun()


def fin_de_mes_desde(d):
    """El último día de un mes que empieza en `d`: el anterior al mismo día del mes siguiente (01/12 → 31/12; 15/01 → 14/02;
    31/01 → 27/02, porque el 31 de febrero es el 28). La cuenta de `xero_nomina.periodo_de`."""
    import calendar
    a, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return d.replace(year=a, month=m, day=min(d.day, calendar.monthrange(a, m)[1])) - timedelta(days=1)


def _generar(grupo):
    if st.button(t(":material/arrow_back: Cancel"), key="nom_gen_back"):
        st.session_state.pop("_nom_gen", None)
        st.session_state.pop("_nom_gen_periodo", None)
        st.rerun()
    st.markdown(t("## :material/add_circle: Generate payroll"))

    hoy = clock.today(grupo)
    # v574 · el SEGMENTADO del kit (`cpxseg_*`), como el resto de «una de N»
    per = st.radio(t("Frequency"), ["Semanal", "Quincenal", "Mensual", "Personalizado"],
                   format_func=lambda o: t({"Semanal": "Weekly", "Quincenal": "Fortnightly",
                                            "Mensual": "Monthly",
                                            "Personalizado": "Custom"}.get(o, o)),
                   horizontal=True, key="cpxseg_nom_per")
    # ⚠️ v663 · el periodo por defecto acaba AYER: acabar hoy pagaba un día a medias (en el ciclo 1,
    # lo que campo000 fichó esa tarde quedó dentro de un periodo ya pagado y fuera de toda colilla).
    _h0 = hoy - timedelta(days=1)
    _len = {"Semanal": 6, "Quincenal": 13}.get(per, 6)
    # ⚠️ v774 · GAS-14: «Monthly» es un MES, no 30 días: proponía 01/12 → 30/12 y el 31 caía en la nómina siguiente. Sin
    # ninguna antes, el mes natural anterior
    _d0 = (_h0 - timedelta(days=_len)) if per != "Mensual" else (hoy.replace(day=1) - timedelta(days=1)).replace(day=1)
    if per == "Mensual":
        _h0 = fin_de_mes_desde(_d0)
    # ⚠️ v671 · el periodo SIGUIENTE al último generado (H15 del ciclo 2: proponía 03/11–09/11, ya generado y pagado
    # en parte, y al generar decía «0 created. 2 already existed»)
    try:
        _ult = payroll.ultimo_hasta(grupo)
    except Exception as e:
        logger.warning("payroll_ui._generar ultimo_hasta: %s", e)
        _ult = None
    if _ult is not None:
        _d0 = _ult + timedelta(days=1)
        _h0 = fin_de_mes_desde(_d0) if per == "Mensual" else _d0 + timedelta(days=_len)
        st.caption(t(":material/event_available: Payroll is generated up to {u}: the next period starts on {d}.",
                     u=_ult.strftime("%d/%m/%Y"), d=_d0.strftime("%d/%m/%Y")))
    # v774 · GAS-11: desde «No payslip yet», el periodo de esa persona ya puesto (en la clave: v771)
    _ped = st.session_state.get("_nom_gen_periodo")
    if _ped:
        _d0, _h0 = _pdt(_ped[0]), _pdt(_ped[1])
        per = f"{per}_{_ped[0]}_{_ped[1]}"
    c1, c2 = st.columns(2)
    desde = c1.date_input(t("From"), value=_d0, key=f"nom_desde_{per}", format="DD/MM/YYYY")
    hasta = c2.date_input(t("To"), value=_h0, key=f"nom_hasta_{per}", format="DD/MM/YYYY")
    if hasta >= hoy:
        st.warning(t(":material/today: The period reaches **today**: whatever is clocked later today "
                     "will fall in a period that is already paid. Finish it yesterday unless the day is over."))

    _sup = auth.group_num_setting(grupo, "DefaultSuper", payroll.SUPER_DEFECTO)
    _ret = auth.group_num_setting(grupo, "DefaultWithholding", 0.0)
    c3, c4 = st.columns(2)
    sup = c3.number_input(t("Superannuation % (employer contribution)"), min_value=0.0, max_value=100.0,
                          value=float(_sup), step=0.5, key="nom_sup")
    ret = c4.number_input(t("Tax withholding % (deduction)"), min_value=0.0, max_value=100.0,
                          value=float(_ret), step=1.0, key="nom_ret")
    st.caption(t(":material/info: The super and withholding percentages come from the company and can be edited here and on each payslip. This is not a certified tax calculation; check the amounts."))

    # v663 · lo mismo que pagará `payroll.generar`: solo jornadas cerradas, y quién se queda fuera
    horas = payroll.calculo(grupo, desde, hasta)
    horas = {k: v for k, v in horas.items() if v["horas"] > 0 or v["aus_h"] > 0}
    _ab = timeclock.jornadas_abiertas(grupo, desde, hasta)
    _abiertas = sorted(_ab.values())
    if _abiertas:
        st.warning(t(":material/schedule: **Workday still open:** {l}. They are left out until it is closed (its hours keep "
                     "growing). They close it in Timeclock, or you do in Finance → Hours; then generate the same period: it "
                     "takes them without duplicating.", l=", ".join(literal_md(x) for x in _abiertas)))
        if st.button(t(":material/build: Close it in Hours"), key="nom_gen_ir_abiertas"):
            from core import home_ui
            home_ui.navegar("finanzas", "⏱ Horas")
    # ⚠️ v671 · una jornada CERRADA imposible (más de 16 h) en el periodo deja a esa persona fuera (H27 del ciclo 2)
    try:
        _lg = timeclock.jornadas_largas(grupo, desde=desde, hasta=hasta)
    except Exception as e:
        logger.warning("payroll_ui._generar jornadas_largas: %s", e)
        _lg = []
    if _lg:
        st.error(t(":material/error: **Workday of more than 16 h to fix first:** {l}. Those people are left out "
                   "until it is fixed (a forgotten clock-out closed late would be paid as work).",
                   l=", ".join(f"{literal_md(j['nombre'])} ({j['horas']:.2f} h, {_dmy(j['entrada'][:10])})"
                               for j in _lg[:6])))
        if st.button(t(":material/build: Fix them in Hours"), key="nom_gen_ir_horas"):
            from core import home_ui
            home_ui.navegar("finanzas", "⏱ Horas")
    # v671 · lo ya generado de ESE periodo, y las horas que entraron después (H15)
    _ya = {str(n.get("User", "")): n for n in payroll.list_nominas(grupo)
           if str(n.get("PeriodFrom", "")) == desde.isoformat() and str(n.get("PeriodTo", "")) == hasta.isoformat()}
    horas_sin_pagar_section(grupo, "nom_gen", desde.isoformat(), hasta.isoformat())
    # v704 · V3 del ciclo 7: un periodo que SOLAPA con una colilla ya emitida, dicho en la nota (Generate la salta)
    try:
        _sol = payroll.solapes_de(grupo, desde.isoformat(), hasta.isoformat())
    except Exception:
        _sol = {}
    # ⚠️ v703 · H9 del ciclo 7: la vista previa solo multiplicaba horas × tarifa, y la colilla salió con un día de
    # vacaciones pagadas ($14.85 en la vista previa, $454.85 la colilla); y con alguien SOLO de vacaciones el botón
    # ni se activaba («Nobody has workday hours»). Las ausencias pagadas, de la MISMA función que usa `generar`.
    _aus = {k: v for k, v in horas.items() if v["aus_h"] > 0}            # v774 · de `payroll.calculo`, como la colilla
    if horas:
        st.markdown(t("**{n} user(s)** with workday hours in the period:", n=len(horas)))
        # ⚠️ v574 · quien no tiene tarifa se dice ANTES de generar (salía a $0 en la
        # vista previa y el aviso llegaba después, cuando ya se había saltado).
        _sin = sorted(str(v["nombre"]) for k, v in horas.items() if v["sin_tarifa"])
        if _sin:
            st.warning(t(":material/person_off: No hourly rate: **{l}** — they will be skipped "
                         "(their payslip would be zero). Set the rate first, or generate and add "
                         "them later: the same period takes them without duplicating.",
                         l=", ".join(_sin)))
            if st.button(t(":material/badge: Set rates in Workers"), key="nom_gen_ir_users"):
                from core import home_ui
                home_ui.navegar("planificacion", "👷 Usuarios")
        # ⚠️ v672 · quien deja fuera una jornada de más de 16 h NO lleva base en la tabla: la vista previa lo
        # enseñaba con sus 180.65 h y su base mientras el aviso de arriba decía que se quedaba fuera (visto
        # verificando v671). Misma clave que `payroll.generar` (`usuario`).
        _fuera = {str(j.get("usuario", "")) for j in _lg} | set(_ab)
        # ⚠️ v574 · `$%,d` TRUNCA (trampa 20): una tarifa de $30.55 salía «$30». Céntimos.
        st.dataframe(pd.DataFrame([{
            "Usuario": v["nombre"], "Horas": round(v["horas"], 2),            # v663: 2 decimales
            "Rate/h": round(_num(v["tarifa"]), 2),
            "Base": (None if (k in _fuera and k not in _ya) else v["base"]),
            # v703 · H9: lo que la colilla pagará además, de ausencias pagadas (vacaciones, baja). Las dos columnas solo
            # si alguien tiene ausencias pagadas en el periodo (una columna entera vacía se pinta «None», verif_v467)
            **({"Leave": v["aus_h"], "LeavePay": v["aus_monto"]} if _aus else {}),
            # v671 · H15: ya tiene colilla de ESE periodo (no se duplica: «already exists»)
            "Nota": (t("already on {n} ({h} h)", n=_ya[k].get("ID", ""), h=f"{_num(_ya[k].get('Hours')):.2f}")
                     if k in _ya else t("Left out: their workday is still open") if k in _ab
                     else t("Left out: fix the workday of more than 16 h first") if k in _fuera
                     else t("Overlaps {n} ({d} → {a}): it will be skipped", n=_sol[k][0]["id"],
                            d=_dmy(_sol[k][0]["desde"]), a=_dmy(_sol[k][0]["hasta"])) if _sol.get(k)
                     else t("Two rates in the period: {l}", l=" + ".join(f"{x['horas']:.2f} h × ${x['tarifa']:,.2f}" for x in v["tramos"]))
                     if v["tramos"] else _nota_tarifa(v["tarifa"])),
        } for k, v in sorted(horas.items())]), width="stretch", hide_index=True,
            column_config=tabla.cfg(None, {"Usuario": st.column_config.TextColumn(t("Employee")),
                           "Rate/h": st.column_config.NumberColumn(t("Rate/h"), format="$%,.2f"),
                           "Base": st.column_config.NumberColumn(t("Base pay"), format="$%,.2f"),
                           "Leave": st.column_config.NumberColumn(t("Paid leave (h)")),
                           "LeavePay": st.column_config.NumberColumn(t("Leave pay"), format="$%,.2f"),
                           "Nota": st.column_config.TextColumn(t("Note"))}))
    else:
        st.info(t("Nobody has workday hours in that period."))

    # v774 · HOR-14 (D10 del usuario): la oficina puede aprobarse sus propias horas, pero se dice antes de pagarlas
    try:
        from core import correcciones as _CO
        _prop = sorted({str(r.get("Name") or r.get("User")) for r in _CO.list_group(grupo) if _CO.propia(r)
                        and str(r.get("Status", "")) == _CO.APROBADA and _pdt(str(r.get("NewValue", ""))[:10])
                        and desde <= _pdt(str(r.get("NewValue", ""))[:10]) <= hasta})
    except Exception as e:
        logger.warning("payroll_ui._generar propias: %s", e)
        _prop = []
    if _prop:
        st.caption(t(":material/how_to_reg: With time fixes in this period approved by themselves: {l}.",
                     l=", ".join(literal_md(x) for x in _prop)))

    # ⚠️ v633 · Una baja sobre el saldo sin decidir: esos días no se pagan, y se dice ANTES de generar.
    try:
        from core import ausencias as _AU
        _exc = _AU.excesos_por_decidir(grupo, desde, hasta)
    except Exception:
        _exc = []                  # es un AVISO: que falle no puede impedir generar la nómina
    if _exc:
        st.warning(t(":material/rule: **Sick leave over the balance with no decision:** {l}. Those "
                     "days are not paid until you decide.",
                     l=", ".join(sorted(f"{literal_md(x['nombre'])} ({len(x['dias'])} d)" for x in _exc))))
        if st.button(t(":material/event_busy: Decide in Absences"), key="nom_gen_ir_aus"):
            from core import home_ui
            home_ui.navegar("planificacion", "🌴 Ausencias")

    if st.button(t(":material/payments: Generate payslips"), type="primary", disabled=not horas,
                 key="nom_do"):
        res = payroll.generar(grupo, desde.isoformat(), hasta.isoformat(), sup, ret, _creado_por())
        if res.get("error"):
            st.error(res["error"])          # este SÍ se ve: no hay rerun detrás
            return
        # ⚠️ v365: los mensajes NO se pintan aquí. El `st.rerun()` de abajo descarta los
        # deltas del run en curso, así que se perdían TODOS. Van a `flash`, que los pinta
        # la shell del otro lado del rerun (mecanismo ÚNICO para toda la app).
        flash.exito(t("{n} payslip(s) created.", n=res.get("creadas", 0))
                    + ((" " + t("{n} already existed for that period.", n=res["omitidas"]))
                       if res.get("omitidas") else ""))
        # ⚠️ v346: ya NO se crea una colilla de $0. Se salta y se dice a quién, con el
        # camino para arreglarlo; al ponerle la tarifa y regenerar el mismo periodo
        # entra sin duplicar (no dejó fila).
        if res.get("largas"):         # v671 · H27
            flash.aviso(t(":material/error: Left out because they have a workday of more than 16 h to fix first: "
                          "**{l}**. Fix it in Finance → Hours and generate this same period again — it will be "
                          "added without duplicating.", l=", ".join(literal_md(x) for x in res["largas"])))
        if res.get("abiertas"):
            flash.aviso(t(":material/schedule: Left out because their workday is still open: **{l}**. "
                          "Close it and generate this same period again — it will be added without "
                          "duplicating.", l=", ".join(literal_md(x) for x in res["abiertas"])))
        _st = res.get("sin_tarifa") or []
        if _st:
            flash.aviso(t(":material/person_off: **No payslip was generated for {l}**: they have no "
                          "hourly rate, so their payslip would come out at zero. Set the rate in "
                          ":material/build: Planning → Workers and generate this same period again — "
                          "they will be included without duplicating.", l=", ".join(_st)))
        # ⚠️ v364: periodos que SOLAPAN con una nómina ya emitida. Se bloquea y se NOMBRA
        # la nómina que estorba, porque el error es invisible después.
        _sol = res.get("solapadas") or []
        if _sol:
            _líneas = "\n".join(t("- **{n}** already has `{i}` from {d} to {h}", n=s["nombre"],
                                  i=s["id"], d=_dmy(s["desde"]), h=_dmy(s["hasta"])) for s in _sol)
            flash.error(t(":material/event_repeat: **No payslip for these people**, because the chosen "
                          "period overlaps payslips already issued — the same hours would be paid "
                          "twice:")
                        + "\n\n" + _líneas + "\n\n"
                        + t("Adjust the dates so they do not overlap, or void those payslips in "
                            "the list below and generate again."))
        for _x in res.get("ajustes_sueltos") or []:                    # v774 · GAS-09
            flash.error(t(":material/event_repeat: **{n}** was not generated: `{a}` was voided, but its adjustment payslip "
                          "`{b}` is still there. Void it and generate this same period again.", n=literal_md(_x["nombre"]),
                          a=_x["de"], b=_x["id"]))
        # ⚠️ v432: días en que la persona tenía ausencia pagada Y además fichó. Un día
        # vale UNA jornada, así que la ausencia paga solo lo que falta — y se DICE.
        _rec = res.get("recortes") or []
        if _rec:
            _l = "\n".join(
                t("- **{n}** on {f}: clocked {c} h, so their absence pays {p} h (not the whole "
                  "working day)", n=r["nombre"], f=_dmy(r["fecha"]), c=f"{r['fichadas']:g}",
                  p=f"{r['pagadas']:g}")
                for r in _rec[:12])
            flash.info(t(":material/schedule: **Days with both an absence and a clock-in** — only "
                         "one working day is paid per day:") + "\n\n" + _l
                       + (("\n\n" + t("…and more.")) if len(_rec) > 12 else ""))
        st.session_state.pop("_nom_gen", None)
        st.session_state.pop("_nom_gen_periodo", None)
        st.rerun()


def _detalle(grupo, nid):
    if st.button(t(":material/arrow_back: Back to payroll"), key="nom_back"):
        st.session_state.pop("_nom_open", None)
        st.session_state.pop("_nom_conf", None)
        st.rerun()
    f = payroll.get_nomina(nid)
    if not f:
        st.warning(t("Payslip not found."))
        st.session_state.pop("_nom_open", None)
        return
    if not tenant.exigir(f, t("This payslip")):        # v351
        st.session_state.pop("_nom_open", None)
        return
    base = _num(f.get("Base"))
    est = _estado(f)
    # ⚠️ v309: dos importes en la misma línea → Streamlit lo renderizaba como LaTeX
    # (la tarifa y la base salían como fórmula). `theme.dinero` escapa el `$`.
    from core import theme as _T
    st.markdown(t("## :material/payments: Payslip — {n}", n=f.get("Name", "")))
    # ⚠️ v574 · fechas DD/MM/YYYY y el estado TRADUCIDO (decía «status: **emitida**»)
    # ⚠️ v774 · GAS-17: las horas con los decimales que tienen («7.5167 h × $48.00 = $360.80»): con dos, la cuenta impresa no
    # daba. Y con dos tarifas en el periodo (GAS-05), cada tramo
    _tr = payroll.tramos_de(f)
    _cuenta = (" + ".join(f"{payroll.horas_txt(x['horas'])} h × {_T.dinero(x['tarifa'])}" for x in _tr) if _tr
               else f"{payroll.horas_txt(f.get('Hours'))} h × {_T.dinero(f.get('HourlyRate'))}")
    st.markdown(t("Period **{p}** · {c} = base pay **{b}** · {e}", p=_periodo(f), c=_cuenta,
                  b=_T.dinero(base), e=f"{_EST_ICONO.get(est, '')} {_estado_txt(est)}".strip()))   # v672 · H5

    # ⚠️ v574 · arriba lo que se decide (neto, PDF, pagar/deshacer/anular) y los conceptos
    # a TODO el ancho: en la columna de 3/5 la tabla medía 601 px en 376 y el importe y el
    # tipo quedaban fuera de la vista.
    izq, der = st.columns([2, 3])
    with izq:
        st.metric(t("Net pay"), f"${_num(f.get('Net')):,.2f}")
        try:
            from core import payslip_pdf
            _pdf = payslip_pdf.generate_payslip_pdf(f, grupo)
            # v574 · «Payslip_», no «Colilla_» (el archivo lo recibe la persona)
            st.download_button(t(":material/download: Download payslip (PDF)"), data=_pdf,
                               # v766 · Codex ATL04: con el ID, la colilla y su ajuste del mismo periodo se llamaban igual
                               file_name=f"Payslip_{f.get('Name', '')}_{f.get('PeriodTo', '')}_{nid}.pdf",
                               mime="application/pdf", key=f"nom_pdf_{nid}")
            # ⚠️ v671 · lo que a la colilla le FALTA, al lado del PDF (H25 del ciclo 2: salía «cliente1» sin ABN y
            # sin el fondo de super). El PDF ya los imprime cuando están puestos.
            _faltan = []
            try:
                from core import contable as _CB
                _id = _CB.identidad(grupo)
                if not str(_id.get("abn") or "").strip():
                    _faltan.append(t("the company's ABN (the account owner sets it in Administration → Groups → «Tax "
                                     "identity and payment terms»)"))
            except Exception:
                pass
            if not payslip_pdf.fondo_super(f):
                # ⚠️ v672 · la ficha de un ADMINISTRADOR no está en Planning → Users (esa lista es la del campo): la
                # gestiona el propietario (visto verificando v671 con la colilla de Bobo)
                try:
                    from core import auth as _AU
                    _rol_de = str((_AU.get_user(str(f.get("User", ""))) or {}).get("Role", "")).strip().lower()
                except Exception:
                    _rol_de = ""
                if _rol_de in ("administrator", "owner"):
                    _faltan.append(t("{n}'s super fund (the account owner sets it in Administration → Users → their "
                                     "record)", n=literal_md(str(f.get("Name", "")))))
                else:
                    _faltan.append(t("{n}'s super fund (Planning → Workers → their record)",
                                     n=literal_md(str(f.get("Name", "")))))
            if _faltan:
                st.caption(t(":material/warning: This payslip is missing {x}.", x="; ".join(_faltan)))
        except Exception as e:
            st.caption(t(":material/warning: The PDF could not be generated: {e}", e=str(e)))
    with der:
        _conf = st.session_state.get("_nom_conf")
        if est == "anulada":
            st.info(t(":material/block: Voided: it is not paid and does not count towards the cost."))
        elif est == "pagada":
            st.success(t(":material/check_circle: Paid on {f}.", f=_dmy(f.get("PaymentDate"))))
            # ⚠️ v574 · «Mark as paid» por error no tenía vuelta atrás
            with st.expander(t(":material/undo: Undo payment"), key=f"exp_nom_desh_{nid}"):
                st.caption(t("Back to unpaid, e.g. if it was marked by mistake. A paid payslip "
                             "cannot be voided: undo the payment first."))
                if _conf == ("deshacer", nid):
                    st.warning(t("Undo the payment of this payslip?"))
                    _y, _k = st.columns(2)
                    if _y.button(t(":material/undo: Yes, undo it"), key=f"nom_desh_si_{nid}", type="primary"):
                        st.session_state.pop("_nom_conf", None)
                        st.session_state["_nom_accion"] = {"accion": "deshacer", "nid": nid}
                        st.rerun()
                    if _k.button(t("Keep it"), key=f"nom_desh_no_{nid}"):
                        st.session_state.pop("_nom_conf", None)
                        st.rerun()
                elif st.button(t("Undo the payment"), key=f"nom_desh_{nid}"):
                    st.session_state["_nom_conf"] = ("deshacer", nid)
                    st.rerun()
        else:
            with st.form(f"nom_pay_{nid}"):
                _fch = st.date_input(t("Payment date"), value=clock.today(grupo), format="DD/MM/YYYY")
                if st.form_submit_button(t(":material/check: Mark as paid"), type="primary"):
                    ok, msg = payroll.marcar_pagada(nid, _fch.isoformat())
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()
            # ⚠️ v574 · PREGUNTA antes (un clic anulaba, sin aviso y sin vuelta atrás) y la
            # acción va diferida a `render_nominas` (trampa 37)
            with st.expander(t(":material/block: Void payslip"), key=f"exp_nom_anul_{nid}"):
                st.caption(t("It no longer counts as payroll to pay. This cannot be undone."))
                if _conf == ("anular", nid):
                    st.warning(t("Void this payslip? It cannot be undone."))
                    _y, _k = st.columns(2)
                    if _y.button(t(":material/block: Yes, void it"), key=f"nom_anul_si_{nid}", type="primary"):
                        st.session_state.pop("_nom_conf", None)
                        st.session_state["_nom_accion"] = {"accion": "anular", "nid": nid}
                        st.rerun()
                    if _k.button(t("Keep it"), key=f"nom_anul_no_{nid}"):
                        st.session_state.pop("_nom_conf", None)
                        st.rerun()
                elif st.button(t("Void this payslip"), key=f"nom_anul_{nid}"):
                    st.session_state["_nom_conf"] = ("anular", nid)
                    st.rerun()

    st.markdown(t("#### :material/list: Items (earnings, deductions, employer contributions)"))
    # ⚠️ v574 · el TIPO con su nombre (salía el valor interno «deduccion» / «aporte»); se
    # traduce para el editor y se devuelve al DATO al guardar.
    _TL = {"devengo": t("Earning"), "deduccion": t("Deduction"), "aporte": t("Employer contribution")}
    _inv = {v: k for k, v in _TL.items()}
    _cs = payroll.conceptos_de(f)
    _pre = [{"Concepto": c.get("concepto", ""),
             "Type": _TL.get(str(c.get("tipo", "deduccion")), str(c.get("tipo", ""))),
             "Monto": _num(c.get("monto"))} for c in _cs] or \
           [{"Concepto": "", "Type": _TL["deduccion"], "Monto": 0.0}]
    # Solo se edita una EMITIDA: cambiar los conceptos de una pagada movería un neto que
    # ya se pagó (v574).
    _editable = est == "emitida"
    _ed = st.data_editor(
        pd.DataFrame(_pre), num_rows="dynamic" if _editable else "fixed", width="stretch",
        key=f"nom_ed_{nid}", disabled=not _editable,
        column_config=tabla.cfg(None, {
            "Concepto": st.column_config.TextColumn(t("Item")),
            "Type": st.column_config.SelectboxColumn(t("Type"), options=list(_TL.values()),
                                                     required=True, width="medium"),
            "Monto": st.column_config.NumberColumn(t("Amount"), format="$%,.2f", min_value=0.0,
                                                   width="small"),
        }))
    if not _editable:
        st.caption(t(":material/lock: Paid or voided: the items can no longer be edited."))
    elif st.button(t(":material/save: Save items"), key=f"nom_save_{nid}"):
        conceptos = []
        for _ix, rr in _ed.iterrows():
            con = str(rr.get("Concepto", "")).strip()
            mon = _num(rr.get("Monto"))
            if not con and mon == 0:
                continue
            _tp = str(rr.get("Type", "") or "")
            _c = {"concepto": con, "tipo": _inv.get(_tp, _tp or "deduccion"), "monto": mon}
            # ⚠️ v766 · Codex ADL03: lo que la tabla no enseña (`origen` = la ausencia pagada, `pct` = el % del super o
            # de la retención, `horas`) se perdía al guardar, y el pago tardío volvía a sumar las horas de ausencia. Se
            # conserva por FILA (el editor mantiene el índice de las que ya estaban) si el tipo no cambió; con otro
            # importe, el `pct` ya no es el suyo y se quita, y las `horas` de una ausencia se escalan.
            try:
                _i = int(_ix)                    # el índice de pandas es numpy.int64, no `int`
            except (TypeError, ValueError):
                _i = -1
            if 0 <= _i < len(_cs) and str(_cs[_i].get("tipo", "")) == _c["tipo"]:
                _o = _cs[_i]
                for _k in ("origen", "pct", "horas"):
                    if _k in _o:
                        _c[_k] = _o[_k]
                if round(mon, 2) != round(_num(_o.get("monto")), 2):
                    _c.pop("pct", None)
                    if "horas" in _c and _num(_o.get("monto")):
                        _c["horas"] = round(_num(_o["horas"]) * mon / _num(_o.get("monto")), 4)
            conceptos.append(_c)
        ok, msg = payroll.update_conceptos(nid, conceptos)
        (flash.exito if ok else st.error)(msg)
        if ok:
            st.rerun()


# ── Vista del campo: Mis colillas ────────────────────────────────
def _pdf_colilla(f, grupo) -> bytes:
    from core import payslip_pdf
    return payslip_pdf.generate_payslip_pdf(f, grupo)


def render_mis_colillas(usuario, grupo):
    """⚠️ Sin título propio (v627): `_sub_header` ya pinta «Self-service · My payslips»."""
    if not payroll.is_configured():
        st.info(t(":material/info: Not available yet."))
        return
    noms = payroll.list_nominas(grupo, usuario=usuario)
    if not noms:
        st.caption(t("You have no payslips yet."))
        return
    _orden = sorted(noms, key=lambda x: str(x.get("PeriodTo", "")), reverse=True)
    _vis = _orden if st.session_state.get("_mis_colillas_todas") else _orden[:_MAX_COLILLAS]
    for f in _vis:
        with st.container(border=True):
            # v574 · DD/MM/YYYY (iban en ISO)
            st.markdown(f"**{_periodo(f)}**")
            st.markdown(t("Net **${m}** · {h} h", m=f"{_num(f.get('Net')):,.2f}",
                          h=f"{_num(f.get('Hours')):.2f}"))                                     # v663
            _est = _estado(f)
            _pago = str(f.get("PaymentDate", "")).strip()
            st.caption(f"{_EST_ICONO.get(_est, '')} " + (
                t("Paid on {d}", d=_dmy(_pago)) if _est == "pagada" and _pago else _estado_txt(_est)))   # v672 · H5
            # ⚠️ v627 · DIFERIDA (`data` es una función, v623): con los bytes se generaban TODAS en
            # cada pasada. 411 ms cada una (medido): un año de nómina semanal, 21 s por cada toque.
            st.download_button(t(":material/download: Download payslip"),
                               data=lambda f=f: _pdf_colilla(f, grupo),
                               file_name=f"Payslip_{f.get('PeriodTo', '')}_{f.get('ID', '')}.pdf",   # v766 · con el ID
                               mime="application/pdf", key=f"myp_{f.get('ID', '')}",
                               on_click="ignore")
    if len(_vis) < len(_orden) and st.button(t("Show all ({n})", n=len(_orden)), key="myp_todas"):
        st.session_state["_mis_colillas_todas"] = True
        st.rerun()
