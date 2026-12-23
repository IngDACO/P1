"""🧾 Facturas — cuentas por cobrar (Fase 2 del módulo financiero).

Lista de facturas → detalle (líneas, cobros, estado). "Nueva factura": eliges un
cliente y, opcional, un proyecto (o todos), precarga las líneas con lo pendiente
de facturar (ingreso estimado − ya facturado) y las editas libremente antes de
emitir. Impuesto (GST/IVA) con el default del grupo, editable.
"""
import pandas as pd

from core.i18n import t, d, estado as _estado_txt
from datetime import timedelta as _timedelta

import streamlit as st

from core import edicion
from core import flash
from core.fallos import tras_guardar

from core import tenant
from core import auth, clock
from core import clientes as C
from core import invoices as I
from core import projects as P
from core.num import num as _num, pct as _pct, parse_date as _pdt
from core import tabla
from core import theme as _T0
from core import ui_common as ui
from core.maps import literal_md
import logging
logger = logging.getLogger(__name__)


def _creado_por() -> str:
    a = st.session_state.get("auth") or {}
    return str(a.get("usuario", "") or a.get("nombre", ""))


# ⚠️ Sin `t()`: este dict se construye al IMPORTAR el módulo, cuando todavía no hay
# sesión, así que la traducción quedaría CONGELADA en el idioma de ese instante (el
# fallo de `auth.SESION_OCUPADA`, v445 — y van cinco). Las CLAVES son además el DATO
# que devuelve `invoices.estado_cobro`. La traducción va en `_est_fmt()`, al pintar.
# ⚠️ v569 · las PALABRAS son las de `i18n.etiqueta` (pending · partial · collected ·
# overdue · voided), las mismas de la tabla, de Contacts y del PDF: el detalle decía
# «outstanding» / «paid» y la lista «pending» / «collected» (visto en el recorrido).
_EST_FMT = {
    "pendiente": (":gray[:material/schedule:]", "pending"),
    "parcial":   (":orange[:material/payments:]", "partial"),
    "cobrada":   (":green[:material/check_circle:]", "collected"),
    "vencida":   (":red[:material/warning:]", "overdue"),
    "anulada":   (":gray[:material/block:]", "voided"),
}
# v569 · en una TABLA no se pintan `:color[...]` ni `:material/…:` (salen literales): ahí
# el estado lleva un punto de color.
_EST_PUNTO = {"pendiente": "⚪", "parcial": "🟠", "cobrada": "🟢", "vencida": "🔴",
              "anulada": "⚫"}
# Filtro de la lista: ID interno → (estados que entran, rótulo)
_FILTROS = {"Todas": (None, "All"),
            # v782 · B28 (BB12 de Codex): lo que suma la tarjeta «Invoiced»; abría «All», con las anuladas dentro
            "Emitidas": (("pendiente", "parcial", "vencida", "cobrada"), "Invoiced"),
            "Pendientes": (("pendiente", "parcial", "vencida"), "Outstanding"),
            "Vencidas": (("vencida",), "Overdue"),
            "Cobradas": (("cobrada",), "Collected"),      # v765 · `filtrar` usa `con_cobro` (lo de la tarjeta)
            "Anuladas": (("anulada",), "Voided")}


def _est_fmt(est: str) -> str:
    """El estado de cobro, con su icono, en el idioma de la PANTALLA. v672 · con mayúscula (H5: «collected»)."""
    _ic, _tx = _EST_FMT.get(str(est), ("", str(est)))
    _txt = t(_tx)
    return f"{_ic} {_txt[:1].upper() + _txt[1:]}".strip()


def _est_celda(f) -> str:
    """El estado en una CELDA de tabla: punto de color + la etiqueta traducida (v569).
    ⚠️ Fuera del dict de la fila: verif_v452 mira que ninguna celda llame en crudo a lo
    que devuelve un DATO de la hoja. v672 · con mayúscula (H5)."""
    return f"{_EST_PUNTO.get(I.estado_cobro(f), '')} " + _estado_txt(I.estado_cobro(f))


def abrir(fid) -> None:
    """Deja ABIERTA esa factura (quien llama navega). ⚠️ v773 · XER-11: con «New invoice» a medias se pintaba el alta, no la
    factura pedida desde el buscador, la obra, la ficha del cliente, la certificación o el trabajo."""
    for _k in ("_fac_nueva", "_fac_cli_falta", "_fac_cli_sin_ficha", "_fac_prj_pending"):
        st.session_state.pop(_k, None)
    st.session_state["_fac_open"] = str(fid)


def _dmy(iso) -> str:
    """«2026-10-13» → «13/10/2026» (v569: la lista, los cobros y el PDF iban en ISO)."""
    s = str(iso or "").strip()[:10]
    try:
        y, m, dd = s.split("-")
        return f"{int(dd):02d}/{int(m):02d}/{y}"
    except Exception:
        return s or "—"


def render_facturas(grupo):
    # ⚠️ SIN cabecera propia: `home_ui._sub_header` ya pinta «Finanzas · X» encima.
    # Era el 5º título duplicado de la app (v212, v291, v314, v319 y este barrido).
    if not I.is_configured():
        st.info(t(":material/info: Configure Google Sheets to manage invoices."))
        return
    # ⚠️ v569 · ACCIÓN DIFERIDA (trampa 37): anular escribe en la hoja; el botón solo
    # apunta y relanza, y se hace aquí, antes de pintar nada. Y se AVISA: antes la
    # factura se anulaba sin ningún mensaje.
    _anu = st.session_state.pop("_fac_anular", None)
    if _anu:
        # v669 · (factura, adónde va lo cobrado): con cobros, `anular` exige destino (H20)
        _fid_a, _dest_a = _anu if isinstance(_anu, (tuple, list)) else (_anu, None)
        _ok, _msg = I.anular(_fid_a, _dest_a, quien=_creado_por())
        (flash.exito if _ok else flash.error)(_msg)
        # ⚠️ v570 · y RELANZA: la shell pinta los avisos (`flash.mostrar`) ANTES de la
        # sección, así que lo encolado aquí salía en el clic SIGUIENTE, ya en la lista
        # (visto en producción). Es lo que hacen Absences y Time fixes.
        st.rerun()
    # v669 · quitar el último cobro (H10) y resolver lo cobrado de una ANULADA (H20): también diferidas
    _qui = st.session_state.pop("_fac_quitar", None)
    if _qui:
        # v768 · D3: con el cobro que se confirmó (un reintento no quita otro)
        _qf, _qi = (_qui if isinstance(_qui, (tuple, list)) else (_qui, None))
        _ok, _msg = I.quitar_ultimo_cobro(_qf, quien=_creado_por(), indice=_qi)
        (flash.exito if _ok else flash.error)(_msg)
        st.rerun()
    _sac = st.session_state.pop("_fac_sacar", None)
    if _sac:
        _ok, _msg = I.sacar_cobros(_sac[0], _sac[1], quien=_creado_por())
        (flash.exito if _ok else flash.error)(_msg)
        st.rerun()
    if st.session_state.get("_fac_nueva"):
        _nueva_factura(grupo)
        return
    st.session_state.pop("_fac_cli_falta", None)              # v765 · solo vale mientras el alta está abierta
    if st.session_state.get("_fac_open"):
        _detalle_factura(grupo, st.session_state["_fac_open"])
        return

    facturas = I.list_facturas(grupo)
    cifras_cobro(facturas, "fac")

    if st.button(t(":material/add_circle: New invoice"), type="primary", key="fac_new_btn"):
        st.session_state["_fac_nueva"] = True
        st.rerun()

    if not facturas:
        st.caption(t("No invoices yet. Create the first one with «New invoice»."))
        return

    _rows = filtrar(facturas, "fac", "cpxseg_fac_filt")
    if not _rows:
        st.caption(t("No invoices in this filter."))
        return
    st.caption(t("Tap an invoice to see the detail and record payments."))
    _sel = tabla_facturas(_rows, "fac_tbl")
    if _sel:
        st.session_state["_fac_open"] = str(_sel.get("ID", ""))
        st.rerun()


# ── Lo COMÚN a Invoices y a la ficha del cliente (v570) ──────────
# ⚠️ La tabla de facturas de la ficha del cliente era una COPIA de esta y se quedó atrás
# (ISO, «Nº» sin traducir, casillas, dólares truncados, sin vencimiento ni saldo): visto
# verificando v569. Ahora las dos pantallas pintan con estas tres funciones.
def _saldo(f) -> float:
    """Lo que falta por cobrar. ⚠️ v570 · una ANULADA no debe nada: la tabla le ponía
    «Outstanding $44.00» (el detalle y el PDF ya decían 0)."""
    if I.estado_cobro(f) == "anulada":
        return 0.0
    return round(_num(f.get("Total")) - _num(f.get("Collected")), 2)


def cifras_cobro(facturas, pref):
    """Las 4 cifras de cobro como tarjetas-BOTÓN (v569): cada una aplica su filtro a la
    lista de abajo (`filtrar` con el mismo `pref`). Las anuladas no cuentan."""
    from core import theme as _T
    _fac = sum(_num(f.get("Total")) for f in facturas if str(f.get("Status", "")).lower() != "anulada")
    _cob = sum(_num(f.get("Collected")) for f in facturas if con_cobro(f))
    _venc = sum(_num(f.get("Total")) - _num(f.get("Collected"))
                for f in facturas if I.estado_cobro(f) == "vencida")
    _K = [("fac", t("Invoiced"), _T.dinero(_fac, 0), t("all invoices"), "Emitidas"),
          ("cob", t("Collected"), _T.dinero(_cob, 0), t("received so far"), "Cobradas"),
          ("pen", t("Outstanding"), _T.dinero(_fac - _cob, 0), t("still to collect"), "Pendientes"),
          ("ven", t("Overdue"), _T.dinero(_venc, 0), t("past the due date"), "Vencidas")]
    # 2 por fila bajo 700 px (`@container`, el mismo reparto medido en Gastos, v568)
    _c = f".st-key-cpx_{pref}_kpis"
    _css = (f"<style>{_c}{{container-type:inline-size}}"
            f"@container (max-width:700px){{{_c} [data-testid='stHorizontalBlock']"
            f"{{flex-wrap:wrap!important}}{_c} [data-testid='stHorizontalBlock']"
            ">[data-testid='stColumn']{flex:0 1 calc(50% - 0.5rem)!important;"
            "min-width:calc(50% - 0.5rem)!important;width:calc(50% - 0.5rem)!important}}")
    if _venc > 0:
        _css += (f".st-key-cpxkpi_{pref}_ven button{{border-left-color:#c0392b!important}}"
                 f".st-key-cpxkpi_{pref}_ven button p:nth-child(2):not(:last-child)"
                 "{color:#c0392b!important}")
    st.markdown(_css + "</style>", unsafe_allow_html=True)
    with st.container(key=f"cpx_{pref}_kpis"):
        for _col, (_s, _l, _v, _pie, _fl) in zip(st.columns(4), _K):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_{pref}_{_s}", width="stretch"):
                st.session_state[f"_{pref}_filt_pending"] = _fl
                st.rerun()


def filtrar(facturas, pref, clave):
    """All / Outstanding / Overdue / Collected / Voided, RECORDADO (`persist_state`), y
    las facturas que entran. La cifra pulsada (`cifras_cobro`) se aplica aquí, antes
    de crear el selector."""
    _pp = st.session_state.pop(f"_{pref}_filt_pending", None)
    if _pp in _FILTROS:
        st.session_state[clave] = _pp
    _filt = st.radio(t("Filter"), list(_FILTROS), format_func=lambda o: t(_FILTROS[o][1]),
                     horizontal=True, key=clave, label_visibility="collapsed",
                     persist_state="session")
    ui.cifras_del_total((_filt or "Todas") != "Todas")
    if _filt == "Cobradas":
        return [f for f in facturas if con_cobro(f)]
    _entran = _FILTROS.get(_filt or "Todas", (None, ""))[0]
    return [f for f in facturas if _entran is None or I.estado_cobro(f) in _entran]


def con_cobro(f) -> bool:
    """La factura entra en «Collected»: no anulada y con algo cobrado. ⚠️ v765 · A9 (BB02/BB11/BB16/BBL03): la
    tarjeta «Collected» suma los abonos PARCIALES y la lista solo enseñaba las cobradas ENTERAS: faltaban $10,126
    en la lista y la del cliente 4 salía vacía con $10,050 cobrados. Ahora la lista es la de la tarjeta, y la columna
    «Collected» dice lo cobrado de cada una."""
    return I.estado_cobro(f) != "anulada" and _num(f.get("Collected")) > 0.005


def tabla_facturas(facturas, clave, con_cliente=True):
    """La tabla de facturas; devuelve la TOCADA (o None) y quien llama decide adónde ir.
    `clave` lleva generación: soltar el estado del widget no llega al navegador
    (trampa 31) y al volver la tabla reabriría la misma factura."""
    _rows = sorted(facturas, key=lambda f: str(f.get("Created", "")), reverse=True)
    # ⚠️ v569 · lo que se mira primero, delante (la columna de estado salía cortada a 800
    # px con el menú), el Nº FIJADO, fechas DD/MM/YYYY y el estado con su punto de color.
    df = pd.DataFrame([{
        "Nº":        str(f.get("Number", "")),
        "Cliente":   str(f.get("ClientName", "") or "—"),
        "Estado":    _est_celda(f),
        "Outstanding": _saldo(f),
        "Vence":     _dmy(f.get("ExpiryDate")),
        "Total":     round(_num(f.get("Total")), 2),
        "Cobrado":   round(_num(f.get("Collected")), 2),
        "Fecha":     _dmy(f.get("Date")),
    } for f in _rows])
    if not con_cliente:
        df = df.drop(columns=["Cliente"])
    _gk = f"_{clave}_gen"
    _gen = st.session_state.get(_gk, 0)
    _ev = st.dataframe(
        df, width="stretch", hide_index=True,
        # v569 · un toque en cualquier celda abre la factura (antes, solo la casilla)
        on_select="rerun", selection_mode="single-cell",
        key=edicion.de_filas(f"{clave}_{_gen}", [f.get("ID", "") for f in _rows]),
        column_config=tabla.cfg(None, {
            "Nº":        st.column_config.TextColumn(t("No."), pinned=True),
            "Estado":    st.column_config.TextColumn(t("Status")),
            "Vence":     st.column_config.TextColumn(t("Due")),
            "Fecha":     st.column_config.TextColumn(t("Date")),
            "Total":     st.column_config.NumberColumn(t("Total"), format="$%,.2f"),
            "Cobrado":   st.column_config.NumberColumn(t("Collected"), format="$%,.2f"),
            "Outstanding": st.column_config.NumberColumn(t("Outstanding"), format="$%,.2f"),
        }))
    _s = getattr(_ev, "selection", None)
    _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    if _sr and 0 <= _sr[0] < len(_rows):
        st.session_state[_gk] = _gen + 1
        return _rows[_sr[0]]
    return None


# ── Detalle de una factura ───────────────────────────────────────
def _detalle_factura(grupo, fid):
    if st.button(t(":material/arrow_back: Back to invoices"), key="fac_back"):
        st.session_state.pop("_fac_open", None)
        st.session_state.pop("_fac_anular_conf", None)
        st.session_state.pop("_fac_quitar_conf", None)        # v669
        st.rerun()
    f = I.get_factura(fid)
    if not f:
        st.warning(t("Invoice not found."))
        st.session_state.pop("_fac_open", None)
        return
    # v351: `get_factura` busca por ID en TODA la hoja, sin mirar el grupo.
    if not tenant.exigir(f, t("This invoice")):
        st.session_state.pop("_fac_open", None)
        return

    from core import theme as _T                          # v309: escapa el `$` (LaTeX)
    total, cob = _num(f.get("Total")), _num(f.get("Collected"))
    est = I.estado_cobro(f)
    _anulada = est == "anulada"
    st.markdown(t("## :material/receipt_long: Invoice No. {n}").replace("{n}", str(f.get("Number", ""))))
    # v569 · el cliente LLEVA a su ficha de Contacts (era texto)
    _cn = str(f.get("ClientName", "") or "")
    _c1, _c2 = st.columns([3, 2])
    if _cn and _c1.button(f":material/contacts: **{_cn}**", key=f"fac_cli_{fid}", type="tertiary"):
        # ⚠️ v765 · A9, BBL05: por su ID (el nombre, solo de respaldo). Por el NOMBRE guardado en la factura, un
        # cliente renombrado abría la ficha de otro que se llamara como él antes (o ninguna).
        st.session_state["_cli_open"] = str(f.get("ClientID", "") or "").strip() or C._norm(_cn)
        st.session_state.pop("_fac_open", None)
        st.session_state["_admin_nav_pending"] = ("contactos", None)
        st.rerun()
    _c2.markdown(_est_fmt(est))
    # ⚠️ v569 · CUÁNDO se emitió y CUÁNDO vence (no salía en ningún sitio: «overdue» sin
    # decir desde cuándo).
    _fecha = [t("Issued {f}").replace("{f}", _dmy(f.get("Date"))),
              t("due {v}").replace("{v}", _dmy(f.get("ExpiryDate")))]
    if est == "vencida":
        try:
            # ⚠️ v767 · A15 (Codex BBL04): `pd.Timestamp("03/12/2026")` es el 12 de marzo (281 días de retraso)
            _dias = (clock.today(grupo) - _pdt(f.get("ExpiryDate"))).days
            _fecha.append(":red[" + t("{n} days overdue").replace("{n}", str(_dias)) + "]")
        except Exception:
            pass
    st.caption(" · ".join(_fecha))

    izq, der = st.columns([3, 2])
    with izq:
        st.markdown(t("#### :material/list: Lines"))
        _ln = I.lineas_de(f)
        if _ln:
            st.dataframe(pd.DataFrame([{
                "Concepto": str(x.get("concepto", "")),
                "Importe":  round(_num(x.get("importe")), 2),
            } for x in _ln]), width="stretch", hide_index=True,
                # v773 · COB-14: «dollar», «-$2,500.00» (con printf, «$-2,500.00» en toda certificación con retención)
                column_config=tabla.cfg(None, {"Importe": st.column_config.NumberColumn(t("Amount"), format="dollar")}))
        _imp_pct = _num(f.get("TaxPct"))
        st.markdown(t("Subtotal: **{s}**  ·  Tax ({p}%): **{i}**  ·  Total: **{t}**")
                    .replace("{s}", _T.dinero(_num(f.get("Subtotal"))))
                    .replace("{p}", f"{_imp_pct:g}").replace("{i}", _T.dinero(_num(f.get("Tax"))))
                    .replace("{t}", _T.dinero(total)))
        if str(f.get("Note", "")).strip():
            st.caption(t("Note: {x}").replace("{x}", str(f.get("Note"))))
        try:
            from core import invoice_pdf
            _cli = C.get_cliente(str(f.get("ClientID", ""))) if f.get("ClientID") else {}
            _pdf = invoice_pdf.generate_invoice_pdf(f, _cli, grupo)
            # v569 · «Invoice_», no «Factura_» (el archivo lo recibe el cliente)
            st.download_button(t(":material/download: Download invoice (PDF)"), data=_pdf,
                               file_name=f"Invoice_{f.get('Number', '')}.pdf",
                               mime="application/pdf", key=f"fac_pdf_{fid}")
        except Exception as e:
            st.caption(t(":material/warning: The PDF could not be generated: {e}").replace("{e}", str(e)))
        # ⚠️ v664 · y al lado del PDF, si la empresa no tiene ABN (ver `_nueva_factura`)
        try:
            from core import contable as _CB
            _idn = _CB.identidad(grupo)
            if not str(_idn.get("abn") or "").strip():
                st.caption(t(":material/warning: This PDF says «TAX INVOICE» but the company has no ABN yet."))
            # v672 · y sin datos de pago no dice cómo pagar (H24). Solo si queda algo por cobrar.
            if (not _CB.tiene_datos_pago(_idn) and est not in ("cobrada", "anulada")):
                st.caption(t(":material/warning: This PDF doesn't say how to pay: the company has no bank details yet."))
        except Exception:
            pass
        # v488: la factura en Xero (o el botón para mandarla).
        from core import xero_ui
        xero_ui.boton_factura(grupo, f)

    with der:
        st.markdown(t("#### :material/payments: Payments received"))
        if _anulada:
            # ⚠️ v569 · una anulada NO debe nada: decía «OUTSTANDING $44.00»
            st.info(t(":material/block: Voided: there is nothing to collect."))
        else:
            # v309: el `help` llevaba DOS importes → perdía los símbolos de moneda.
            st.metric(t("Outstanding"), _T.dinero(total - cob),
                      help=t("Collected {c} of {t}").replace("{c}", _T.dinero(cob))
                      .replace("{t}", _T.dinero(total)))
        if not _anulada and cob < total:
            # v768 · D3 (Codex ABL03): una marca por cobro; solo cambia cuando sale bien (un reintento lleva la misma)
            _mk = f"_cobro_marca_{fid}"
            _marca = st.session_state.setdefault(_mk, I.marca_cobro())
            with st.form(f"cob_{fid}", enter_to_submit=False):
                _m = st.number_input(t("Record payment ($)"), min_value=0.0,
                                     max_value=float(round(total - cob, 2)),
                                     value=float(round(total - cob, 2)), step=50.0)
                _fch = st.date_input(t("Payment date"), value=clock.today(), format="DD/MM/YYYY")
                if st.form_submit_button(t(":material/check: Record payment"), type="primary"):
                    ok, msg = I.registrar_cobro(fid, _m, _fch.isoformat(), marca=_marca)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.session_state.pop(_mk, None)
                        st.rerun()
        elif est == "cobrada":
            st.success(t(":material/check_circle: Invoice fully collected."))
        # ⚠️ v669 · una ANULADA con dinero cobrado dentro: ese dinero no está en ninguna cuenta (ciclo 2, H20: la
        # 0003 con $3,000). Se resuelve aquí: devolverlo o pasarlo a otra factura del cliente.
        if _anulada and cob > 0.005:
            st.warning(t(":material/warning: Voided with **{m}** collected that is not counted anywhere: refund it "
                         "to the client, or move it to another invoice of theirs.", m=_T.dinero(cob)))
            _dest = _destino_cobros(f, f"fac_res_{fid}")
            if st.button(t(":material/check: Apply"), key=f"fac_res_ok_{fid}", type="primary"):
                st.session_state["_fac_sacar"] = (fid, _dest)
                st.rerun()
        _historial_cobros(f)
        # v669 · quitar el último cobro apuntado a mano (H10: uno metido por error no tenía arreglo)
        _iq, _cq = I.ultimo_cobro_quitable(f) if not _anulada else (None, None)
        if _iq is not None:
            if st.session_state.get("_fac_quitar_conf") == fid:
                st.warning(t("Remove the payment of {m} recorded on {f}? It stays in the history as removed.",
                             m=_T.dinero(_num(_cq.get("monto"))), f=_dmy(_cq.get("fecha", ""))))
                _y, _k = st.columns(2)
                if _y.button(t(":material/undo: Yes, remove it"), key=f"fac_qui_si_{fid}", type="primary"):
                    st.session_state.pop("_fac_quitar_conf", None)
                    st.session_state["_fac_quitar"] = (fid, _iq)
                    st.rerun()
                if _k.button(t("Keep it"), key=f"fac_qui_no_{fid}"):
                    st.session_state.pop("_fac_quitar_conf", None)
                    st.rerun()
            elif st.button(t(":material/undo: Remove the last payment ({m})", m=_T.dinero(_num(_cq.get("monto")))),
                           key=f"fac_qui_{fid}", type="tertiary"):
                st.session_state["_fac_quitar_conf"] = fid
                st.rerun()
        if not _anulada:
            with st.expander(t(":material/block: Void invoice"), key=f"exp_fac_anul_{fid}"):
                st.caption(t("It is taken out of accounts receivable. This cannot be undone."))
                # ⚠️ v703 · H26 del ciclo 7: la factura de una CERTIFICACIÓN se anula con ella (D3, v702), y la caja no
                # lo decía: se enteraba uno después, por el aviso «Its claim was cancelled too.»
                _cl_n = ""
                try:
                    _cids = sorted({str(ln.get("reclamacion", "")) for ln in I.lineas_de(f) if ln.get("reclamacion")})
                    if _cids:
                        from core import claims as _CL
                        _cl_n = ", #".join(str((_CL.es_ultima(c)[1] or {}).get("Number", "?")) for c in _cids)
                except Exception:
                    _cl_n = ""
                if _cl_n:
                    st.caption(t(":material/link: It is the invoice of claim #{n}: voiding it cancels that claim "
                                 "too, and it stops counting as claimed.", n=_cl_n))
                # v773 · XER-05: en Xero sigue por cobrar si no se anula también allí
                _ax = I.aviso_xero(f, cob > 0.005)
                if _ax:
                    st.warning(_ax)
                # v773 · COB-09: un depósito que las certificaciones ya descontaron
                try:
                    from core import claims as _CLd
                    for _pd in sorted({str(ln.get("proyecto_id", "")) for ln in I.lineas_de(f) if _CLd.es_linea_deposito(ln)
                                       and not ln.get("reclamacion") and ln.get("proyecto_id")}):
                        _rec = _num(_CLd.deposito_de(_pd, grupo)["recuperado"])
                        if _rec > 0.005:
                            st.warning(t(":material/savings: The claims of this project already took {x} of the deposit "
                                         "off: with this invoice voided, the next claim adds it back.", x=_T.dinero(_rec)))
                except Exception as e:
                    logger.warning("invoices_ui: el depósito de %s: %s", fid, e)
                # ⚠️ v669 · con dinero COBRADO, antes se dice adónde va (H20)
                _dest = None
                if cob > 0.005:
                    st.caption(t("It has **{m}** collected: choose what happens with that money.",
                                 m=_T.dinero(cob)))
                    _dest = _destino_cobros(f, f"fac_anul_dest_{fid}")
                # ⚠️ v569 · PREGUNTA antes (un clic anulaba, sin vuelta atrás) y la acción
                # va diferida a `render_facturas` (trampa 37).
                if st.session_state.get("_fac_anular_conf") == fid:
                    _y_cl = (" " + t("Claim #{n} is cancelled too.", n=_cl_n)) if _cl_n else ""
                    if cob > 0.005:
                        st.warning(t("Void invoice No. {n}, with {m} collected? It cannot be undone.",
                                     n=str(f.get("Number", "")), m=_T.dinero(cob)) + _y_cl)
                    else:
                        st.warning(t("Void invoice No. {n}? It cannot be undone.")
                                   .replace("{n}", str(f.get("Number", ""))) + _y_cl)
                    _y, _k = st.columns(2)
                    _sin_dest = cob > 0.005 and not _dest
                    if _sin_dest:
                        st.caption(t(":orange[Choose above what happens with the money collected.]"))
                    if _y.button(t(":material/block: Yes, void it"), key=f"fac_anul_si_{fid}",
                                 type="primary", disabled=_sin_dest):
                        st.session_state.pop("_fac_anular_conf", None)
                        st.session_state["_fac_anular"] = (fid, _dest)
                        st.rerun()
                    if _k.button(t("Keep it"), key=f"fac_anul_no_{fid}"):
                        st.session_state.pop("_fac_anular_conf", None)
                        st.rerun()
                elif st.button(t("Void this invoice"), key=f"fac_anul_{fid}"):
                    st.session_state["_fac_anular_conf"] = fid
                    st.rerun()


def _destino_cobros(f, clave):
    """Adónde va lo cobrado de `f` (v669, H20): devolverlo al cliente o pasarlo a otra factura suya con saldo."""
    from core import theme as _T
    _ops = [I.DEVOLVER] + [str(g.get("ID", "")) for g in I.destinos_de_cobro(f)]
    _num_de = {str(g.get("ID", "")): g for g in I.destinos_de_cobro(f)}

    def _rot(o):
        if o == I.DEVOLVER:
            return t("Refund it to the client")
        g = _num_de.get(o, {})
        return t("Move it to invoice No. {n} (outstanding {s})", n=str(g.get("Number", "")),
                 s=_T.dinero(round(_num(g.get("Total")) - _num(g.get("Collected")), 2)))
    # v782 · B10 (AB12 de Codex): sin nada elegido de antemano: «Refund it» venía puesto, y es una decisión de dinero
    return st.radio(t("What happens with the money collected"), _ops, format_func=_rot, key=clave, index=None)


def _nombre_de(login: str) -> str:
    """El NOMBRE de quien hizo el movimiento (v670: el historial decía «Admin2», el login). Sin cuenta, el login."""
    if not login:
        return ""
    try:
        return str((auth.get_user(login) or {}).get("Name") or login)
    except Exception:
        return login


def _historial_cobros(f):
    """Los cobros con sus movimientos (v669): quitado, devuelto, pasado a otra factura o desde ella, de Xero."""
    from core import theme as _T
    _cobros = I.cobros_de(f)
    if not _cobros:
        return
    _quitados = {c.get("quita") for c in _cobros if c.get("origen") == I.QUITADO}
    st.caption(t("Payments recorded:"))
    for i, cb in enumerate(_cobros):
        _o = str(cb.get("origen", "") or "")
        _nota = {I.QUITADO: t("payment removed"), I.DEVUELTO: t("refunded to the client"),
                 I.TRASPASO_SALE: t("moved to invoice No. {n}", n=str(cb.get("a", ""))),
                 I.TRASPASO_ENTRA: t("moved from invoice No. {n}", n=str(cb.get("de", ""))),
                 "xero": t("from Xero")}.get(_o, "")
        if i in _quitados:
            _nota = t("removed later")
        _por = _nombre_de(str(cb.get("por", "") or ""))
        _txt = f"- {_dmy(cb.get('fecha', ''))}: **{_T.dinero(_num(cb.get('monto')))}**"
        if _nota:
            _txt += " · " + _nota + (f" ({literal_md(_por)})" if _por else "")
        st.markdown(_txt)


def _adelanto(p, certificable, propuesto, texto) -> dict:
    """v782 · B14 (AF20 de Codex): el aviso de facturar por adelantado, con lo que hace falta para rehacerlo si se cambia el importe."""
    return {"pid": str(p.get("ID", "")), "nom": literal_md(str(p.get("Name", "") or p.get("ID", ""))), "cert": _num(certificable),
            "prop": _num(propuesto), "texto": texto}


def _texto_adelanto(n, lineas) -> str:
    """Con la línea como se propuso, el aviso de siempre. Con otro importe, el de ESE importe: seguía diciendo el precio entero con un
    depósito de $500 ya tecleado. "" si lo que suman las líneas de la obra cabe en lo hecho."""
    suma = round(sum(_num(ln.get("importe")) for ln in lineas or [] if str(ln.get("proyecto_id", "")) == n["pid"]), 2)
    if abs(suma - n["prop"]) < 0.005:
        return n["texto"]
    de_mas = round(suma - max(0.0, n["cert"]), 2)
    if de_mas <= 0.005:
        return ""
    return t(":material/warning: **{p}**: {x} of these lines is **in advance** (the work done and not invoiced yet is worth {c}).",
             p=n["nom"], x=_T0.dinero(de_mas), c=_T0.dinero(max(0.0, n["cert"])))


def avisos_de_mas(lineas, grupo, pend_de=None, prjs=None) -> list:
    """Los avisos de facturar POR ENCIMA de lo que queda en cada obra (v669, H29).

    Ciclo 2: una línea de $100 en PRJ-0039, facturada entera, se emitía sin decir nada, aunque el pie de la tabla
    promete que enlazar la obra evita facturar dos veces. No se BLOQUEA: un extra o un cargo por cancelar existen;
    se avisa, con cuánto y qué hacer. `pend_de` = {ID: pendiente} ya calculado (el resto se calcula aquí)."""
    pend_de = dict(pend_de or {})
    _por = {}
    for ln in lineas or []:
        pid = str(ln.get("proyecto_id", "") or "")
        if pid:
            _por[pid] = round(_por.get(pid, 0.0) + _num(ln.get("importe")), 2)
    _prj = {str(p.get("ID", "")): p for p in (prjs or [])}
    out = []
    for pid, suma in _por.items():
        p = _prj.get(pid) or P.get_project(pid) or {}
        if pid not in pend_de:
            try:
                pend_de[pid] = I.pendiente_de_facturar(pid, grupo, p)
            except Exception:
                continue
        pend = _num(pend_de[pid])
        if suma <= pend + 0.005:
            continue
        _nom = literal_md(str(p.get("Name", "") or pid))
        if P.es_cancelada(p):
            out.append(t(":material/warning: **{p}** is cancelled, so nothing is left of its price: these lines "
                         "({s}) are a charge outside it (a cancellation charge, for instance).",
                         p=_nom, s=_T0.dinero(suma)))
        elif I.es_cotizada(pid):
            out.append(t(":material/warning: **{p}**: only {r} is left to invoice and these lines add {s} — "
                         "**{o} over the agreed price**. If it is extra work, record it as a variation first "
                         "(Costs → Progress claims) so the price includes it.",
                         p=_nom, r=_T0.dinero(pend), s=_T0.dinero(suma), o=_T0.dinero(round(suma - pend, 2))))
        else:
            # v670 · sin cotización no hay variaciones: su precio es costo + la ganancia puesta en Costs
            out.append(t(":material/warning: **{p}**: only {r} is left to invoice and these lines add {s} — "
                         "**{o} over its price**. It has no quote, so its price is its cost plus the profit set in "
                         "Costs: if the client agreed to pay this, add it there as a fixed profit first.",
                         p=_nom, r=_T0.dinero(pend), s=_T0.dinero(suma), o=_T0.dinero(round(suma - pend, 2))))
    return out


# ── Nueva factura ────────────────────────────────────────────────
def _cot_num(c) -> str:
    """«0008», o «0008 v2» (v690)."""
    _v = int(_num(c.get("Version"), 1))
    return str(c.get("Number", "")) + (f" v{_v}" if _v > 1 else "")


def _nueva_factura(grupo):
    # v782 · B11 (AB20 de Codex): con el borrador empezado, se pregunta: un toque sin querer tiraba las líneas
    _sale = st.button(t(":material/arrow_back: Cancel"), key="fac_new_back")
    if _sale and st.session_state.get("_fac_borrador"):
        st.session_state["_fac_salir_conf"] = True
        _sale = False
    if st.session_state.get("_fac_salir_conf") and st.session_state.get("_fac_borrador"):
        st.warning(t("Leave this invoice? What you typed is lost."))
        _s1, _s2 = st.columns(2)
        _sale = _s1.button(t("Yes, leave it"), key="fac_salir_si", type="primary", width="stretch")
        if _s2.button(t("Keep editing"), key="fac_salir_no", width="stretch"):
            st.session_state.pop("_fac_salir_conf", None)
            st.rerun()
    if _sale:
        for _x in ("_fac_salir_conf", "_fac_borrador"):
            st.session_state.pop(_x, None)
        st.session_state.pop("_fac_nueva", None)
        st.session_state.pop("_fac_cli_sin_ficha", None)      # v558
        st.session_state.pop("_fac_cli_falta", None)          # v765
        st.rerun()
    st.markdown(t("## :material/add_circle: New invoice"))

    fichas = C.list_clientes(grupo)
    if not fichas:
        # ⚠️ v558 · era un callejón: «Invoice» desde la tarjeta de una obra cuyo cliente es
        # TEXTO («Cliente de prueba», sin ficha) llegaba aquí con un «Create a client
        # first» sin botón ni nombre (visto en producción). Y el atajo dejaba colgados
        # su aviso y su obra, que salían más tarde en otra factura.
        # ⚠️ El nombre se GUARDA mientras se está aquí: el clic del botón es otra pasada,
        # y en ella el aviso del atajo ya se habría consumido (lo cazó verif_v558).
        _av0 = st.session_state.pop("_fac_aviso_cli", None)
        if _av0:
            st.session_state["_fac_cli_sin_ficha"] = _av0
        _cli_obra = st.session_state.get("_fac_cli_sin_ficha")
        st.session_state.pop("_fac_prj_pending", None)
        if _cli_obra and _cli_obra != "—":
            st.info(t(":material/info: Invoices need a client record, and this company has none yet. The client **{c}** only exists as text on the project or job: create its record and come back — it is matched by name.",
                      c=_cli_obra))
            if st.button(t(":material/contacts: Create the record for {c}", c=_cli_obra),
                         key="fac_ir_cli", type="primary"):
                # El detalle de Contacts de un cliente SIN ficha ya sabe crearla (v255):
                # se abre por su nombre normalizado.
                st.session_state["_cli_open"] = C._norm(_cli_obra)
                st.session_state.pop("_fac_nueva", None)
                st.session_state.pop("_fac_cli_sin_ficha", None)
                st.session_state["_admin_nav_pending"] = ("contactos", None)
                st.rerun()
        else:
            st.info(t(":material/info: Invoices need a client record, and this company has none yet."))
            if st.button(t(":material/contacts: Go to Contacts"), key="fac_ir_cli", type="primary"):
                st.session_state.pop("_fac_nueva", None)
                st.session_state.pop("_fac_cli_sin_ficha", None)
                st.session_state["_admin_nav_pending"] = ("contactos", None)
                st.rerun()
        return
    st.session_state.pop("_fac_cli_sin_ficha", None)          # ya hay fichas: no aplica
    # (Por NOMBRE es seguro aquí: `create_cliente` no deja dos clientes con el mismo
    # nombre en un grupo.)
    _by_name = {c.get("Name", ""): c for c in fichas}
    # ⚠️ v765 · A9, AK20/AK22: «New invoice for this client» desde un cliente ARCHIVADO dejaba su nombre en `fac_cli`,
    # que no está entre las opciones (solo las fichas activas), y Streamlit elegía la PRIMERA: la factura salía con
    # OTRO cliente sin decir nada. Ahora, si lo preseleccionado no está, se dice y no se elige ninguno (la clave es la
    # identidad del control: cambiar `index` no lo rehace).
    _pre = st.session_state.get("fac_cli")
    if _pre is not None and _pre not in _by_name:
        st.session_state.pop("fac_cli", None)
        st.session_state["_fac_cli_falta"] = str(_pre)
    _falta = st.session_state.get("_fac_cli_falta")
    cli_sel = st.selectbox(t(":material/contacts: Client"), list(_by_name.keys()), key="fac_cli",
                           index=None if _falta else 0, placeholder=t("Choose the client"))
    if cli_sel is None:
        if _falta:
            st.warning(t(":material/warning: **{c}** is not one of this company's active clients (it may be "
                         "archived), so no client was chosen for you. Choose the client, or restore that record in "
                         "Contacts to invoice it.", c=_falta))
        return
    cli = _by_name.get(cli_sel, {})
    cid = str(cli.get("ID", ""))
    cnorm = C._norm(cli.get("Name"))

    # Proyectos del cliente (para precargar y para el desplegable de líneas)
    # v727 · y sus trabajos AISLADOS (E2: se facturan solos, a su precio); el de una obra se factura con ella
    prjs = [p for p in P.list_projects(grupo=grupo, incluir_trabajos=True) if C.es_del_cliente(p, cid, cnorm)
            and not (P.es_trabajo(p) and str(p.get("ParentID", "")).strip())]
    # ⚠️ v369: `list_projects` oculta los ARCHIVADOS (v149) y **archivar no es no-cobrar**:
    # lo normal es archivar al terminar y facturar después. Hasta ahora solo entraban por
    # el atajo desde la ficha del proyecto (v358); desde el alta manual eran inalcanzables.
    # Misma pieza que ya usan la cartera (v149), Contactos e Inventario (v340): casilla +
    # cuántas hay ocultas. Va ANTES del radio porque cambia sus opciones (regla v111).
    _arch = [p for p in P.list_projects(grupo=grupo, incluir_archivados=True, incluir_trabajos=True)
             if C.es_del_cliente(p, cid, cnorm)
             and not (P.es_trabajo(p) and str(p.get("ParentID", "")).strip())
             and str(p.get("ID", "")) not in {str(x.get("ID", "")) for x in prjs}]
    if _arch:
        if st.checkbox(t(":material/archive: Include archived sites ({n})").replace("{n}", str(len(_arch))),
                       key="fac_ver_arch",
                       help=t("Archiving is not the same as not charging: the usual thing is to archive when the project ends and invoice afterwards.")):
            prjs = prjs + _arch

    # ⚠️ v358: si el atajo desde el proyecto apunta a una obra que no está en la lista, se
    # añade igualmente — si no, el formulario se abría sin esa opción y la preselección no
    # hacía nada, en silencio. Se conserva aunque exista la casilla: el atajo debe
    # funcionar sin obligar a marcar nada.
    _peek = st.session_state.get("_fac_prj_pending")
    if _peek and str(_peek) not in {str(p.get("ID", "")) for p in prjs}:
        _extra = P.get_project(str(_peek)) or {}
        if _extra and str(_extra.get("Group", "")) == str(grupo):
            prjs = prjs + [_extra]
    # ⚠️ v306: por ID, no por nombre. Antes el alcance y la línea de la factura se casaban
    # con `{Nombre: ID}`: con dos proyectos homónimos el radio mostraba DOS opciones
    # idénticas, el filtro casaba con AMBOS y el importe se enlazaba al proyecto
    # equivocado — es decir, se facturaba mal, no solo se veía mal.
    _lbl = P.etiqueta_proyectos(prjs)              # {ID: etiqueta única}
    # Se marca cuál está archivada: si no, en el radio son indistinguibles de las activas
    # y no se ve por qué aparece una obra que se creía cerrada.
    _ids_arch = {str(p.get("ID", "")) for p in _arch}
    _lbl = {k: (v + " " + t("· archived") if k in _ids_arch else v) for k, v in _lbl.items()}
    # v727 · un trabajo se distingue de una obra (en el radio y en la columna «Project» de las líneas)
    _lbl = {k: (f"{k} · {v} " + t("· job") if P.es_trabajo(k) else v) for k, v in _lbl.items()}
    _pid_by_lbl = {v: k for k, v in _lbl.items()}
    prj_names = [_lbl[str(p.get("ID", ""))] for p in prjs]

    # ⚠️ Al DESMARCAR la casilla, la opción elegida puede desaparecer. Un `st.radio` cuyo
    # valor guardado ya no está entre las opciones revienta (es el fallo que v358 evitó al
    # no preseleccionar una etiqueta inexistente). Se suelta ANTES de instanciarlo.
    # v569 · la opción «todo el cliente» es un ID interno: se TRADUCE al pintarla, y
    # comparar con un texto traducido es lo que verif_v436 prohíbe.
    if st.session_state.get("fac_scope") not in ["__todo__"] + prj_names:
        st.session_state.pop("fac_scope", None)

    # v357: atajo desde el proyecto. Llega el ID y AQUÍ se resuelve su etiqueta, que es
    # donde se conoce el conjunto con el que se calculó (v306). Se aplica ANTES de
    # instanciar el radio: escribir la clave de un widget ya creado revienta (v111).
    _av = st.session_state.pop("_fac_aviso_cli", None)
    if _av:
        st.warning(t(":material/contacts: That project has the client **{c}**, which is not a "
                     ":material/contacts: Contacts record. Choose the client by hand, or link the "
                     "project to its record so the shortcut works next time.").replace("{c}", str(_av)))
    _pend_pid = st.session_state.pop("_fac_prj_pending", None)
    if _pend_pid:
        _et = _lbl.get(str(_pend_pid))
        if _et in prj_names:
            st.session_state["fac_scope"] = _et
        else:
            # ⚠️ Antes, si el proyecto no estaba en la lista, `_et` era None y NO se
            # decía nada: el usuario acababa en «Todo el cliente» sin saber por qué.
            st.info(t(":material/info: That project could not be preselected for this client (check which client it is linked to). Choose the scope by hand."))
    # ⚠️ v569 · sin obras, un «Scope» de UNA sola opción no deja elegir nada: se dice en
    # una línea. El radio sigue aquí (detrás de la casilla y del reset, regla v111).
    if prj_names:
        _scope = st.radio(t("Scope"), ["__todo__"] + prj_names, horizontal=True, key="fac_scope",
                          format_func=lambda o: t("The whole client") if o == "__todo__" else o)
    else:
        _scope = "__todo__"
        st.caption(t(":material/info: This client has no projects or jobs: the invoice lines are free text."))
    _scope_prjs = (prjs if _scope == "__todo__"
                   else [p for p in prjs if _lbl.get(str(p.get("ID", ""))) == _scope])

    # Precarga: una línea por proyecto. ⚠️ v664 · con avance, LO CERTIFICABLE (lo hecho que aún no se
    # facturó); sin avance, lo pendiente, diciendo que eso es cobrar por adelantado (ciclo 1: proponía
    # el 100 % del contrato con la obra al 0 %, sin decirlo).
    _pre, _notas = [], []
    _pend_de = {}                       # v669 · {ID: lo que queda por facturar}, para el aviso de facturar de más
    # ⚠️ v690 · ciclo 5, H19: UNA obra cotizada sin nada facturado se puede facturar con las LÍNEAS de la cotización
    # aceptada (el desglose que el cliente aceptó) o con un DEPÓSITO en %; antes, solo una línea con todo el precio.
    _modo, _dep, _cot1, _pid1 = "resto", 0.0, {}, ""
    if len(_scope_prjs) == 1:
        _p1 = _scope_prjs[0]
        _pid1 = str(_p1.get("ID", ""))
        _dep1 = {}
        try:
            from core import quotes as _Q
            from core import claims as _CL
            # ⚠️ v702 · D3 del ciclo 7 (H17): también con un DEPÓSITO facturado (y nada más): las líneas de la
            # cotización salen con el depósito restado. Antes, tras el depósito solo quedaba una línea con el resto.
            _dep1 = _CL.deposito_de(_pid1, grupo) if I.es_cotizada(_pid1) else {}
            _solo_dep = (_num(I.facturado_por_proyecto(grupo).get(_pid1, 0)) <= 0.005
                         or (_dep1 and _dep1["otras"] <= 0.005 and _dep1["recuperado"] <= 0.005
                             and abs(_num(I.facturado_por_proyecto(grupo).get(_pid1, 0)) - _dep1["deposito"]) <= 0.01))
            if I.es_cotizada(_pid1) and _solo_dep:
                _cot1 = _Q.cotizacion_de_proyecto(_pid1) or {}
        except Exception as e:
            logger.warning("invoices_ui: la cotización de %s no se pudo leer: %s", _pid1, e)
            _cot1 = {}
        if _cot1 and I.por_certificar(_pid1, grupo, _p1)["pendiente"] > 0:
            _modo = st.radio(t("Invoice it as"), ["resto", "lineas", "deposito"], horizontal=True,
                             key=f"fac_modo_{_pid1}",
                             format_func=lambda o: {"resto": t("The price still to invoice"),
                                                    "lineas": t("The quote's lines"),
                                                    "deposito": t("A deposit (%)")}[o])
            if _modo == "deposito":
                _dep = float(st.number_input(t("Deposit %"), min_value=1.0, max_value=100.0, value=30.0, step=5.0,
                                             key=f"fac_dep_{_pid1}"))
    for p in _scope_prjs:
        _c = I.por_certificar(str(p.get("ID", "")), grupo, p)
        pend = _c["pendiente"]
        _pend_de[str(p.get("ID", ""))] = pend
        _nom_p = literal_md(str(p.get("Name", "")))
        # ⚠️ v773 · COB-04: la retención que guarda el cliente no se pide con una factura normal: se LIBERA (si no, se cobra
        # dos veces). Se dice, y la línea sale sin ella.
        if _num(_c.get("retenido")) > 0.005:
            _notas.append(t(":material/lock: **{x}** of **{p}** is retention the client holds: it is not invoiced here. When "
                            "the work is complete, release it in the project (Costs → Progress claims → Retention).",
                            x=_T0.dinero(_c["retenido"]), p=_nom_p))
            pend = round(pend - _num(_c["retenido"]), 2)
            _pend_de[str(p.get("ID", ""))] = max(0.0, pend)
            if pend <= 0.005:
                continue
        if pend <= 0:
            # ⚠️ v669 · con UNA obra elegida y nada por facturar, la tabla salía con una línea vacía sin decir por
            # qué (ciclo 2, H29: PRJ-0039 facturada entera); una cancelada lo dice a su manera (H19)
            if len(_scope_prjs) == 1:
                if P.es_cancelada(p):
                    _notas.append(t(":material/block: **{p}** is cancelled: nothing is left to invoice on it. A "
                                    "cancellation charge can go as a line.", p=_nom_p))
                else:
                    _notas.append(t(":material/check_circle: Nothing left to invoice on **{p}**: its price is "
                                    "invoiced in full.", p=_nom_p))
            continue
        # ⚠️ v669 · el aviso de ADELANTO mira lo certificable, no el avance: en una obra por horas lo trabajado
        # ya está ganado aunque el avance sea 0 (ciclo 2, H23: «$0.45 in advance» de 0.01 h trabajadas)
        # v690 · H19: las líneas de la cotización aceptada, o un depósito, en vez de una línea con todo el precio
        if _modo == "lineas" and str(p.get("ID", "")) == _pid1:
            from core import quotes as _Q
            for _l in _Q.lineas_de(_cot1):
                _cant = _num(_l.get("cantidad"))
                _pre.append({"Concepto": str(_l.get("concepto", "")) + (f" × {_cant:g}" if _cant and _cant != 1 else ""),
                             "Importe": round(_num(_l.get("precio_total")), 2),
                             "Project": _lbl.get(str(p.get("ID", "")), "")})
            _notas.append(t(":material/request_quote: The lines of the accepted quote **No. {n}**, as the client "
                            "accepted them ({x} before tax).", n=_cot_num(_cot1),
                            x=_T0.dinero(_num(_cot1.get("Subtotal")))))
            # v702 · D3 (H17): el depósito ya facturado se RESTA, como se hace (si no, se cobraría dos veces)
            if _num((_dep1 or {}).get("pendiente")) > 0:
                _pre.append({"Concepto": t("Less deposit (invoice No. {n})", n=", ".join(_dep1.get("numeros") or [])),
                             "Importe": -round(_num(_dep1["pendiente"]), 2),
                             "Project": _lbl.get(str(p.get("ID", "")), "")})
                _notas.append(t(":material/savings: Less the deposit already invoiced ({x}).",
                                x=_T0.dinero(_num(_dep1["pendiente"]))))
            continue
        if _modo == "deposito" and str(p.get("ID", "")) == _pid1:
            _pre.append({"Concepto": f"{d('Deposit')} {_dep:g}% — {p.get('Name', '')}",
                         "Importe": round(pend * _dep / 100.0, 2), "Project": _lbl.get(str(p.get("ID", "")), "")})
            _notas.append(t(":material/savings: A deposit of **{p}%** of the {x} still to invoice.",
                            p=f"{_dep:g}", x=_T0.dinero(pend)))
            continue
        if P.es_trabajo(p):
            # v727 · un trabajo aislado: UNA línea con su precio (lo que queda); antes de hecho, es un adelanto
            imp = pend
            from core import jobs as _J
            _prj = _J.concepto_factura(p)
            if _c["certificable"] <= 0.005:
                _notas.append(_adelanto(p, 0.0, imp, t(
                    ":material/warning: **{p}** is not done yet: invoicing it now is **in advance**.", p=_nom_p)))
            _pre.append({"Concepto": _prj, "Importe": imp, "Project": _lbl.get(str(p.get("ID", "")), "")})
            continue
        if _c["certificable"] <= 0.005:
            imp = pend
            if _c["avance"] <= 0:
                _tx = (t(":material/warning: **{p}** has no progress yet: its line invoices the whole "
                         "price still to invoice ({x}) **in advance**. For a deposit, type its amount.",
                         p=_nom_p, x=_T0.dinero(pend))
                       if not _cot1 else
                       t(":material/warning: **{p}** has no progress yet: its line invoices the whole "
                         "price still to invoice ({x}) **in advance**. For a deposit or the quote's lines, "
                         "choose it above.", p=_nom_p, x=_T0.dinero(pend)))
            else:
                _tx = t(":material/warning: **{p}** is at {a}% and what it has earned is already invoiced: "
                        "its line ({x}) would be invoiced **in advance**.",
                        p=_nom_p, a=_pct(_c['avance']), x=_T0.dinero(pend))
            _notas.append(_adelanto(p, _c["certificable"], imp, _tx))
        elif _c["certificable"] + 0.5 < pend:
            imp = _c["certificable"]
            _notas.append(_adelanto(p, imp, imp, t(
                ":material/info: **{p}** is at {a}%: the work done is worth {g}, so **{c}** is "
                "claimable now (the line takes that). The other {r} would be invoiced in advance.",
                p=_nom_p, a=_pct(_c['avance']), g=_T0.dinero(_c["ganado"]),
                c=_T0.dinero(_c["certificable"]), r=_T0.dinero(round(pend - _c["certificable"], 2)))))
        else:
            imp = pend
        _pre.append({"Concepto": f"{d('Works')} — {p.get('Name', '')}",
                     "Importe": imp, "Project": _lbl.get(str(p.get("ID", "")), "")})
    if not _pre:
        _pre = [{"Concepto": "", "Importe": 0.0, "Project": "(none)"}]
    _hueco = st.container()                       # v782 · B14: se llena cuando se sabe lo que dicen las líneas

    st.caption(t("Invoice lines — edit, add or remove. The «Project» links the line so it is not invoiced twice."))
    # ⚠️ v664 · el IMPORTE de segunda columna: tras «Item» (ancho) y «Project», a 1024 px quedaba fuera
    # de la vista y había que desplazar la tabla para ver cuánto se factura.
    # v690 · otra CLAVE por modo: un data_editor con clave conserva sus filas aunque cambien los datos (trampa 31)
    _klin = "fac_lineas" if _modo == "resto" else f"fac_lineas_{_modo}_{_dep:g}"
    _ed = st.data_editor(
        pd.DataFrame(_pre), num_rows="dynamic", width="stretch",
        key=_klin,
        column_config=tabla.cfg(None, {
            "Concepto": st.column_config.TextColumn(t("Item"), width="medium"),
            # v702 · D3: sin mínimo 0 — «Less deposit» resta (y un descuento también)
            # v703 · H24 del ciclo 7: con «$%,.2f» (printf) el negativo salía «$-20,811.60»; «dollar», «-$20,811.60»
            "Importe":  st.column_config.NumberColumn(
                t("Amount"), format="dollar",
                help=t("Negative to take something off, like the deposit already invoiced.")),
            "Project": st.column_config.SelectboxColumn(
                t("Project"), options=["(none)"] + prj_names, required=False),
        }))

    from core import contable
    _plazo = contable.plazo_pago(grupo)               # sin plazo configurado, el estándar de la casa (v773: el 0 vale)

    c1, c2, c3 = st.columns(3)
    _fecha = c1.date_input(t("Date"), value=clock.today(), key="fac_fecha", format="DD/MM/YYYY")
    # ⚠️ v483 — el vencimiento nacía HOY, o sea que toda factura entraba VENCIDA el
    # mismo día: el «vencido» del resumen financiero y el estado de la lista se
    # disparaban al instante, y al exportarla a la contabilidad llegaba en mora sin
    # haberla mandado. Ahora sale del plazo de pago del grupo (14 días por defecto).
    _venc = c2.date_input(t("Due date"),
                          value=clock.today() + _timedelta(days=_plazo),
                          key="fac_venc", format="DD/MM/YYYY")
    # ⚠️ v773 · COB-07: con UNA obra cotizada, el impuesto que el cliente ACEPTÓ (el de su cotización, como hace la
    # certificación), no el de la empresa: una aceptada al 0 % por $1,000 salía a $1,100. La obra, en la clave (v771).
    _imp0, _kimp, _cimp = float(auth.group_tax_default(grupo)), "fac_imp", {}
    if len(_scope_prjs) == 1:
        try:
            from core import quotes as _Qi
            _cimp = _Qi.cotizacion_de_proyecto(_pid1) or {}
        except Exception as e:
            logger.warning("invoices_ui: el impuesto de la cotización de %s: %s", _pid1, e)
        if _cimp:
            _imp0, _kimp = float(_num(_cimp.get("TaxPct"))), f"fac_imp_{_pid1}"
    _imp = c3.number_input(t("Tax % (GST/VAT)"), min_value=0.0, max_value=100.0, step=1.0, value=_imp0, key=_kimp,
                           help=(t("The tax of the accepted quote No. {n}.", n=_cot_num(_cimp)) if _cimp else None))
    if _cimp and abs(_num(_imp) - _imp0) > 1e-9:
        st.warning(t(":material/warning: The client accepted this quote with {a}% tax and this invoice uses {b}%.",
                     a=f"{_imp0:g}", b=f"{_num(_imp):g}"))
    _nota = st.text_input(t("Note (optional)"), key="fac_nota")
    # v782 · B11: ¿hay algo tecleado que se perdería al salir?
    st.session_state["_fac_borrador"] = bool(str(_nota or "").strip()) or edicion._con_ediciones(_klin)

    # Vista previa de totales
    _lineas, _sin_concepto = [], 0
    for _, r in _ed.iterrows():
        imp = round(_num(r.get("Importe")), 2)            # v773 · COB-14: en céntimos, como se emite
        # ⚠️ v773 · COB-08: una celda vacía llega como None (o NaN) y `str(None)` es «None»: así salía en la factura
        con = "" if pd.isna(r.get("Concepto")) else str(r.get("Concepto")).strip()
        if imp == 0 and not con:
            continue
        _sin_concepto += 0 if con else 1
        pnom = "" if pd.isna(r.get("Project")) else str(r.get("Project"))
        _lineas.append({"concepto": con, "importe": imp,
                        "proyecto_id": _pid_by_lbl.get(pnom, "")})
    with _hueco:
        for _n in _notas:
            _tx = _n if isinstance(_n, str) else _texto_adelanto(_n, _lineas)
            if _tx:
                st.markdown(_tx)
    _sub = round(sum(l["importe"] for l in _lineas), 2)
    _impv = round(_sub * _imp / 100.0, 2)
    # ⚠️ `theme.dinero` escapa el `$`: con dos importes en la misma línea Streamlit
    # renderizaba esto como una FÓRMULA LaTeX ilegible (v309).
    from core import theme as _T
    st.markdown(t("Subtotal **{s}**  ·  Tax **{i}**  ·  Total **{t}**")
                .replace("{s}", _T.dinero(_sub)).replace("{i}", _T.dinero(_impv))
                .replace("{t}", _T.dinero(_sub + _impv)))
    for _av in avisos_de_mas(_lineas, grupo, _pend_de, prjs):
        st.warning(_av)

    # ⚠️ v664 · sin ABN, aquí y no solo en Accounting: el PDF dice «TAX INVOICE» (ciclo 1)
    try:
        from core import contable as _CB
        _idn = _CB.identidad(grupo)
        _sin_abn = not str(_idn.get("abn") or "").strip()
        _sin_pago = not _CB.tiene_datos_pago(_idn)            # v672 · H24
    except Exception:
        _sin_abn = _sin_pago = False
    if _sin_abn:
        st.warning(t(":material/warning: This company has no ABN: this invoice will say «TAX INVOICE» "
                     "without one, and Australia requires it above $82.50. The account owner sets it in "
                     "Administration → Groups → «Tax identity and payment terms»."))
    if _sin_pago:
        st.warning(_CB.aviso_sin_pago(icono=True))
    if st.button(t(":material/receipt_long: Issue invoice"), type="primary", key="fac_emit"):
        if not _lineas:
            st.error(t("Add at least one line with an amount."))
            return
        if _sin_concepto:                             # v773 · COB-08
            st.error(t("Say what each line is for: {n} line(s) have an amount and no item.", n=_sin_concepto))
            return
        # v702 · ya admite líneas negativas (D3): una factura que en total no cobra nada no es una factura
        if _sub <= 0:
            st.error(t("The invoice total must be more than $0: a credit to the client is a credit note, not an "
                       "invoice."))
            return
        # v770 · COB-03: una marca por alta abierta; un reintento tras un error lleva la misma y no emite otra
        ok, res = I.create_factura(
            grupo=grupo, cliente_id=cid, cliente_nombre=cli.get("Name", ""),
            lineas=_lineas, impuesto_pct=_imp, fecha=_fecha.isoformat(),
            vencimiento=_venc.isoformat(), nota=_nota, creado_por=_creado_por(),
            marca=st.session_state.setdefault("_fac_marca", I.marca_cobro()))
        if ok:
            st.session_state.pop("_fac_marca", None)
            st.session_state.pop("_fac_nueva", None)
            st.session_state.pop("_fac_cli_falta", None)      # v765
            st.session_state["_fac_open"] = res
            # v603 · emitir AVISA (abría la factura sin decir nada, como archivar en v602)
            flash.exito(t("Invoice No. {n} issued.",
                          n=(tras_guardar(I.get_factura, res) or {}).get("Number", "") or res))
            st.rerun()
        else:
            st.error(res)
