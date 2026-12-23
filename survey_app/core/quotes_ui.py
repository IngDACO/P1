"""📄 Cotizaciones — armar el precio desde el catálogo (v353). v580 · probada acción por acción.

⚠️ SIN cabecera propia: `home_ui._sub_header` ya pinta «Finanzas · Cotizaciones».
"""
import pandas as pd

from core.i18n import t, etiqueta as _etq, estado as _estado_txt
import streamlit as st

from core import edicion
from core import flash
from core.fallos import tras_guardar

from core import catalogo as CAT
from core import clock
from core import clientes as C
from core import quotes as Q
from core import projects as _PR
from core import tenant
from core import theme as T
from core.num import num as _num, dmy as _dmy
from core.num import pct as _pct_av      # v731 · el avance («<1», «99»); `_pct` ya es una variable local aquí
from core import tabla
from core.maps import literal_md

import logging
logger = logging.getLogger(__name__)

# ⚠️ SIN `t()`: se construye al IMPORTAR, cuando no hay sesión, así que la traducción
# quedaría congelada — el fallo de `invoices_ui._EST_FMT` (v449) y de otros cinco. Las
# CLAVES son el estado que guarda la hoja. El icono va aquí y la palabra la pone
# `_est_txt()` al PINTAR.
_EST_ICONO = {Q.BORRADOR: ":gray[:material/edit_note:]",
              Q.ENVIADA: ":blue[:material/send:]",
              Q.ACEPTADA: ":green[:material/check_circle:]",
              Q.RECHAZADA: ":gray[:material/block:]",
              Q.VENCIDA: ":red[:material/schedule:]",
              Q.SUSTITUIDA: ":gray[:material/layers:]"}           # v689 · H3
# v580 · el punto de color de la TABLA (el de Invoices, v569)
_EST_PUNTO = {Q.BORRADOR: "⚪", Q.ENVIADA: "🔵", Q.ACEPTADA: "🟢", Q.RECHAZADA: "⚫",
              Q.VENCIDA: "🔴", Q.SUSTITUIDA: "◻️"}
# Filtro de la lista: ID interno → (estados que entran, rótulo). Sin `t()` (se importa).
_FILTROS = {"Todas": (None, "All"),
            "Borrador": ((Q.BORRADOR,), "Draft"),
            "Enviadas": ((Q.ENVIADA, Q.VENCIDA), "Sent"),
            "Vencidas": ((Q.VENCIDA,), "Expired"),
            "Aceptadas": ((Q.ACEPTADA,), "Accepted"),
            "Rechazadas": ((Q.RECHAZADA,), "Rejected"),
            "Decididas": ((Q.ACEPTADA, Q.RECHAZADA), "Decided")}


def _est_txt(est) -> str:
    """El nombre del estado. ⚠️ v580 · una cotización VENCIDA es «expired»: `etiqueta` la da
    como «overdue» (el de las facturas) y la misma pantalla decía las dos cosas.
    v672 · con mayúscula (H5 del ciclo 2: la cabecera decía «accepted», «draft», «sent»)."""
    if str(est) == Q.SUSTITUIDA:                     # v689 · H3: una versión que ya no habla por su trato
        return t("Superseded")
    return t("Expired") if str(est) == Q.VENCIDA else _estado_txt(str(est))


def _est_fmt(est) -> str:
    """El estado de la cotización, con su icono, en el idioma de la PANTALLA."""
    return f"{_EST_ICONO.get(str(est), '')} {_est_txt(est)}".strip()


def _est_celda(c, vis=None) -> str:
    """El estado en una CELDA: punto de color + la palabra (fuera del dict de la fila:
    verif_v452 mira que ninguna celda pinte en crudo un DATO de la hoja).
    v689 · el estado que se ENSEÑA (`Q.vistas`): una versión vieja dice «Superseded»."""
    _e = (vis or {}).get(str(c.get("ID", ""))) or Q.vista(c)
    return f"{_EST_PUNTO.get(_e, '')} {_est_txt(_e)}"


def _motivo_txt(clave) -> str:
    """El motivo de un rechazo, en el idioma de la pantalla (v689, H16). La CLAVE es el dato."""
    return {"price": t("Price"), "timing": t("Timing"), "competitor": t("Went with a competitor"),
            "scope": t("Scope changed"), "no reply": t("No reply"), "other": t("Other"),
            "unknown": t("No reason recorded")}.get(str(clave), str(clave))


def _num_txt(c) -> str:
    """«0003», o «0003 v2» si es una versión posterior."""
    _v = int(_num(c.get("Version"), 1))
    return str(c.get("Number", "")) + (f" v{_v}" if _v > 1 else "")


def _creado_por() -> str:
    a = st.session_state.get("auth") or {}
    return str(a.get("usuario", "") or a.get("nombre", ""))


def render_cotizaciones(grupo):
    if not Q.is_configured():
        st.info(t(":material/info: Configure Google Sheets to create quotes."))
        return
    if st.session_state.get("_cot_nueva"):
        _nueva(grupo)
        return
    if st.session_state.get("_cot_open"):
        _detalle(grupo, st.session_state["_cot_open"])
        return

    # ── Las cifras, ACTIVAS (v580; eran HTML): cada una filtra la lista ──
    r = Q.resumen(grupo)
    _pe = r["por_estado"]
    _env, _ven = _pe.get(Q.ENVIADA, 0), _pe.get(Q.VENCIDA, 0)
    _K = [("calle", t("Out with clients"), T.dinero(r["en_calle"], 0),
           # ⚠️ v580 · el importe suma las VENCIDAS (siguen en la calle) y el pie no las
           # contaba: «$539 · 1 sent» con dos fuera
           (t("{n} sent · {v} expired", n=_env + _ven, v=_ven) if _ven
            else t("{n} sent, awaiting reply", n=_env)), "Enviadas"),
          ("gan", t("Won"), T.dinero(r["ganado"], 0),
           t("{n} accepted", n=_pe.get(Q.ACEPTADA, 0)), "Aceptadas"),
          # ⚠️ sin cotizaciones decididas la conversión NO es 0%: es que aún no se puede
          # calcular. Un 0% ahí sería la trampa de v320 («sin asignar» que mentía).
          ("conv", t("Conversion"), f"{r['conversion']:.0f}%" if r["conversion"] is not None else "—",
           t("of those decided") if r["conversion"] is not None else t("none decided yet"),
           "Decididas"),
          # v689 · y cuántas versiones ya no cuentan (H3)
          ("n", t("Quotes"), str(r["n"]),
           (t("{v} expired · {s} superseded", v=_ven, s=r.get("sustituidas", 0)) if r.get("sustituidas")
            else t("{v} expired", v=_ven)), "Todas")]
    _css = []
    if r["en_calle"] > 0:
        _css.append(f".st-key-cpxkpi_cot_calle button{{border-left-color:{T.AMBAR}!important}}")
    if r["ganado"] > 0:
        _css.append(f".st-key-cpxkpi_cot_gan button{{border-left-color:{T.VERDE}!important}}"
                    f".st-key-cpxkpi_cot_gan button p:nth-child(2):not(:last-child)"
                    f"{{color:{T.VERDE}!important}}")
    if _css:
        st.markdown("<style>" + "".join(_css) + "</style>", unsafe_allow_html=True)
    # una fila que parte sola: 4 por fila, 2 en estrecho (v578; salían 3 + 1 estirada)
    st.markdown(T.por_fila("cpx_cot_kpis", 4), unsafe_allow_html=True)
    with st.container(key="cpx_cot_kpis"):
        for _col, (_s, _l, _v, _pie, _fl) in zip(st.columns(len(_K)), _K):
            # v782 · B5 (U19 de Codex): la cifra va sin céntimos; el importe exacto, al pasar por encima
            _ex = {"calle": r["en_calle"], "gan": r["ganado"]}.get(_s)
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_cot_{_s}", width="stretch",
                           help=t("Exactly {x}. Shows them in the list.", x=T.dinero(_ex)) if _ex is not None else None):
                st.session_state["_cot_filt_pending"] = _fl
                st.session_state["_cot_bajar"] = True
                st.rerun()

    if st.button(t(":material/add_circle: New quote"), type="primary", key="cot_new_btn"):
        st.session_state["_cot_nueva"] = True
        st.rerun()

    cots = Q.list_cotizaciones(grupo)
    if not cots:
        st.caption(t("No quotes yet. Start with «New quote» — the items come from :material/sell: Catalogue."))
        return
    _vis = Q.vistas(cots)                        # v689 · H3: el estado que se enseña, una vez

    # v580 · cada vencida, un botón que la abre (antes, sus nombres como texto)
    # v689 · solo la que habla por su trato: una versión vieja vencida ya no pide nada
    _venc = [c for c in cots if _vis.get(str(c.get("ID", ""))) == Q.VENCIDA]
    if _venc:
        st.warning(t(":material/schedule: **{n} expired quote(s)** with no answer. Open one "
                     "to issue a new version if it still stands:", n=len(_venc)))
        for c in _venc[:8]:
            if st.button(f":material/open_in_new: {t('No.')} {_num_txt(c)} · "
                         f"{c.get('ClientName', '') or '—'} · {T.dinero_justo(c.get('Total'))}",
                         key=f"cotvenc_{c.get('ID')}", type="tertiary"):
                st.session_state["_cot_open"] = str(c.get("ID", ""))
                st.rerun()

    # ── El filtro (recordado) y la tabla: un toque abre ──
    _pp = st.session_state.pop("_cot_filt_pending", None)
    if _pp in _FILTROS:
        st.session_state["cpxseg_cot_filt"] = _pp
    _filt = st.radio(t("Filter"), list(_FILTROS), format_func=lambda o: t(_FILTROS[o][1]),
                     horizontal=True, key="cpxseg_cot_filt", label_visibility="collapsed",
                     persist_state="session")
    _entran = _FILTROS.get(_filt or "Todas", (None, ""))[0]
    _lista = [c for c in cots if _entran is None or _vis.get(str(c.get("ID", ""))) in _entran]
    # v689 · H16: por qué se pierden, donde se miran las perdidas
    if _filt in ("Rechazadas", "Decididas"):
        _mot = Q.rechazos_por_motivo(grupo)
        if _mot:
            st.caption(t(":material/block: Lost, by reason: {x}", x=" · ".join(
                f"{_motivo_txt(k)} {n}" for k, n in sorted(_mot.items(), key=lambda kv: -kv[1]))))
    with st.container(key="cpx_cot_tabla"):
        from core import projects_ui as _PU
        _PU._bajar_a("cpx_cot_tabla", "_cot_bajar")
        if not _lista:
            st.caption(t("No quotes in this filter."))
            return
        _gen = st.session_state.get("_cot_tbl_gen", 0)
        # ⚠️ v580 · lo que se mira primero, delante (Status y el % se quedaban fuera de la
        # vista a 846 px), el número FIJADO, fechas DD/MM/YYYY, el estado con su color, y
        # `single-cell`: con `single-row` tocar la celda solo la enmarcaba (visto).
        _ev = st.dataframe(pd.DataFrame([{
            "Nº":      _num_txt(c),
            "Cliente": c.get("ClientName", "") or "—",
            "Estado":  _est_celda(c, _vis),
            "Total":   round(_num(c.get("Total")), 2),
            "Vence":   _dmy(c.get("ValidUntil")),
            "Fecha":   _dmy(c.get("Date")),
            "Markup":  round(_num(c.get("MarginPct")), 1),
        } for c in _lista]), width="stretch", hide_index=True, on_select="rerun",
            selection_mode="single-cell", key=edicion.de_filas(f"cot_tbl_{_gen}", [c.get("ID", "") for c in _lista]),
            column_config=tabla.cfg(None, {
                "Nº":      st.column_config.TextColumn(t("No."), pinned=True),
                "Cliente": st.column_config.TextColumn(t("Client")),
                "Estado":  st.column_config.TextColumn(t("Status")),
                "Total":   st.column_config.NumberColumn(t("Total"), format="dollar"),
                "Vence":   st.column_config.TextColumn(t("Expires")),
                "Fecha":   st.column_config.TextColumn(t("Date")),
                # v580 · «Markup»: aquí es ganancia ÷ COSTO; el «Margin %» de Profitability y
                # del Resumen es ganancia ÷ ingreso, y con el mismo nombre se confundían
                "Markup":  st.column_config.NumberColumn(t("Markup %"), format="%.1f%%",
                                                         help=t("Profit ÷ cost."))}))
        st.caption(t(":material/touch_app: Tap a quote to see the detail, the PDF and record the outcome."))
    _s = getattr(_ev, "selection", None)
    _fs = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    if _fs and 0 <= _fs[0] < len(_lista):
        # ⚠️ otra generación de clave: soltar la selección no llega al navegador (trampa 31)
        st.session_state["_cot_tbl_gen"] = _gen + 1
        st.session_state["_cot_open"] = str(_lista[_fs[0]].get("ID", ""))
        st.rerun()


# ── Nueva cotización ─────────────────────────────────────────────
def abrir(cid) -> None:
    """Deja ABIERTA esa cotización (quien llama navega). ⚠️ v773 · XER-11: el alta a medias se pinta DELANTE, así que desde
    el buscador, un trabajo o el catálogo salía «New quote» y no la pedida. Su borrador se conserva (v583)."""
    st.session_state.pop("_cot_nueva", None)
    st.session_state["_cot_open"] = str(cid)


def _editor_lineas(grupo, key: str, lineas: list) -> list:
    """Selector del catálogo + tabla editable (cantidad y **ganancia por línea**)."""
    from core import auth
    items = CAT.list_items(grupo)
    if not items:
        st.warning(t(":material/sell: The catalogue is empty. Add products and services in :material/sell: Catalogue before quoting."))
        return lineas
    etq = CAT.etiqueta_items(items)          # v306: el ID solo si el nombre se repite
    # v580 · el selector se VACÍA al añadir: otra generación de clave (soltar su estado no
    # llega al navegador, trampa 31) — se quedaba con lo elegido
    _sg = st.session_state.get(f"{key}_selgen", 0)
    _sel = st.multiselect(t("Add from the catalogue"), list(etq),
                          format_func=lambda i: etq.get(i, i), key=f"{key}_sel_{_sg}",
                          help=t("Choose the items; then adjust quantity and profit."))
    if _sel and st.button(t(":material/add: Add to the quote"), key=f"{key}_add"):
        _m = auth.group_margin_default(grupo)
        _ya = {l.get("catalogo_id") for l in lineas}
        lineas = list(lineas)
        for cid in _sel:
            if cid in _ya:
                # v782 · B19 (AX13 de Codex): no se añade dos veces, y se dice
                _hay = next(l for l in lineas if l.get("catalogo_id") == cid)
                flash.info(t("«{x}» is already on the quote, with quantity {n}: change it in the table.",
                             x=literal_md(str(_hay.get("concepto", ""))), n=f"{_num(_hay.get('cantidad')):g}"))
                continue
            lineas.append(Q.linea_de(CAT.get_item(cid), 1, _m))
        # ⚠️ v580 · lo añadido se GUARDA donde quien llama lo lee (`<key>_lineas`): en un
        # borrador ya creado nadie leía `ed<ID>_lineas` y la pasada siguiente volvía a las
        # líneas de la hoja — «Add to the quote» no añadía nada.
        st.session_state[f"{key}_lineas"] = lineas
        st.session_state[f"{key}_selgen"] = _sg + 1
        st.session_state[f"{key}_edgen"] = st.session_state.get(f"{key}_edgen", 0) + 1
        st.rerun()

    # v782 · B19 (AO20 de Codex): lo quitado se puede devolver a su sitio
    if f"{key}_lineas" not in st.session_state:                # guardada o descartada: ya no hay nada que deshacer
        st.session_state.pop(f"{key}_quitada", None)
    _quit = st.session_state.get(f"{key}_quitada")
    if _quit:
        _q1, _q2 = st.columns([3, 1], vertical_alignment="center")
        _q1.caption(t("«{x}» was removed from the quote.", x=literal_md(str(_quit["linea"].get("concepto", "")))))
        if _q2.button(t(":material/undo: Undo"), key=f"{key}_deshacer", width="stretch"):
            lineas = list(lineas)
            lineas.insert(min(_quit["en"], len(lineas)), _quit["linea"])
            st.session_state.pop(f"{key}_quitada", None)
            st.session_state[f"{key}_lineas"] = lineas
            st.session_state[f"{key}_edgen"] = st.session_state.get(f"{key}_edgen", 0) + 1
            st.rerun()
    if not lineas:
        st.caption(t("No lines yet."))
        return lineas

    st.markdown(t("**Lines** — enter **how much you want to make** on each item; the markup % and the price follow on their own"))
    # v757 · D7: las que salen del precio de venta por hora del catálogo, dichas (su ganancia no es el margen por defecto)
    _por_venta = [str(l.get("concepto", "")) for l in lineas if _num(l.get("tarifa_venta")) > 0]
    if _por_venta:
        st.caption(t(":material/sell: Priced at the sell price per hour of the catalogue (hours × sell price): {x}. "
                     "Type another profit to change it on this quote.", x=", ".join(_por_venta)))
    ed = st.data_editor(
        pd.DataFrame([{
            "Concepto": l.get("concepto", ""),
            "Cant.": _num(l.get("cantidad")),
            "Costo": _num(l.get("costo_total")),
            "Ganancia $": Q.ganancia_de(l),
            "Margen %": _num(l.get("margen_pct")),
            "Precio": _num(l.get("precio_total")),
            "Quitar": False,
        } for l in lineas]),
        hide_index=True, width="stretch",
        key=f"{key}_ed_{st.session_state.get(f'{key}_edgen', 0)}",
        # ⚠️ v355: lo único que se teclea del precio es la GANANCIA. El % y el precio son
        # consecuencia, y se muestran bloqueados para que quede claro.
        disabled=["Concepto", "Costo", "Margen %", "Precio"],
        column_config=tabla.cfg(None, {
            "Costo": st.column_config.NumberColumn(t("Cost"), format="$%,.2f",
                                                   help=t("What it costs you. The client does not see this.")),
            "Ganancia $": st.column_config.NumberColumn(
                t("Profit $"), format="$%,.2f", min_value=0.0,
                help=t("How much you want to make on this item. The markup % is worked out for you.")),
            "Margen %": st.column_config.NumberColumn(t("Markup %"), format="%.1f%%",
                                                      help=t("Worked out as profit ÷ cost.")),
            "Precio": st.column_config.NumberColumn(t("Price"), format="$%,.2f",
                                                    help=t("Cost + profit. This is what the client sees.")),
            "Cant.": st.column_config.NumberColumn(t("Qty"), min_value=0.0),
            "Quitar": st.column_config.CheckboxColumn(t("Remove"))}))

    # ⚠️ La cantidad se reaplica sobre el artículo del catálogo (el costo depende de
    # ella); la ganancia, sobre el costo ya congelado.
    nuevas = []
    _cambio_cant = False
    for i, l in enumerate(lineas):
        if i >= len(ed) or bool(ed.iloc[i]["Quitar"]):
            if i < len(ed):
                st.session_state[f"{key}_quitada"] = {"linea": dict(l), "en": i}
                _cambio_cant = True
            continue
        # ⚠️ v773 · XER-02: con cantidad 0 (la que el plano no dice, o la celda vaciada) la línea se QUEDA: se descartaba en
        # la misma pasada que la pintaba, y la cotización salía sin las puertas. Solo la quita «Remove».
        cant, gan = max(0.0, _num(ed.iloc[i]["Cant."])), _num(ed.iloc[i]["Ganancia $"])
        _c0, _g0 = _num(l.get("cantidad")), Q.ganancia_de(l)
        _gan_tecleada = abs(gan - _g0) >= 0.005 and cant > 0
        _cant_cambia = abs(cant - _c0) > 1e-9
        # ⚠️ v730 · E05 de Codex: con la GANANCIA tecleada pasaba lo de H1 del ciclo 7 con la cantidad — el «Markup %»
        # y el «Price» de la fila (bloqueados: son consecuencia) seguían en 20 % y $612 con el resumen ya en 10 % y $561.
        if _gan_tecleada or _cant_cambia:
            _cambio_cant = True
        if not _gan_tecleada and not _cant_cambia:
            # v764 · una fila sin tocar se queda TAL CUAL: recalcularla desde el costo unitario redondeado la cambiaba
            # (y «Save changes» salía sin que nadie hubiera cambiado nada)
            nuevas.append(dict(l))
            continue
        # ⚠️ v356: se escala sobre el costo unitario CONGELADO, sin volver al catálogo.
        # Antes se reconstruía desde el artículo, así que tocar una celda adoptaba en
        # silencio los precios nuevos. Adoptarlos es ahora un botón explícito.
        # ⚠️ v703 · D2 del ciclo 7 («Que escale»): al cambiar SOLO la cantidad se conserva la ganancia POR UNIDAD —
        # 8 puertas ganan 8 × $250—. ⚠️ v764 · A6d: desde la de UNA unidad sin redondear (`Q.escalar` sin ganancia):
        # escalarla desde la de la fila, ya redondeada, daba 33,33 → 8,33 → 33,32. Si la teclearon, manda lo tecleado.
        nuevas.append(Q.escalar(l, cant, ganancia=gan) if _gan_tecleada else Q.escalar(l, cant))
    if _cambio_cant:
        # ⚠️ v703 · H1 del ciclo 7: con la misma clave, la fila seguía enseñando el costo, el % y el precio de antes
        # mientras el total ya contaba lo nuevo. Otra generación de tabla, y se guarda donde el llamador lo lee.
        st.session_state[f"{key}_lineas"] = nuevas
        st.session_state[f"{key}_edgen"] = st.session_state.get(f"{key}_edgen", 0) + 1
        st.rerun()
    if Q.sin_cantidad(nuevas):
        st.error(Q.aviso_sin_cantidad(nuevas), icon=":material/priority_high:")
    return nuevas


def _desde_plano(grupo):
    """Sembrar las líneas de la cotización leyendo el PDF del plano (v509).

    ⚠️ AÑADE, nunca reemplaza (decisión del usuario): lo que ya se escribió a mano se
    queda. Pulsar dos veces duplica líneas, y eso se ve; perder lo escrito, no.
    """
    from core import catalogo as _CAT
    from core import plan_data as _PD
    from core import quote_from_plan as _QP

    with st.expander(t(":material/architecture: Price it from the drawing"), expanded=False, key="exp_cot_plano"):
        st.caption(t("Reads the PDF and proposes the lines whose quantity comes from the "
                     "drawing. You review them before saving — this is a starting point, "
                     "not a price."))
        # ⚠️ v582 · ANTES de leer el plano y con su botón: el aviso de abajo decía «Set the
        # rule on the items in Catalogue» y ese campo no existía; ahora existe, y se avisa
        # aquí, siempre pintado (un botón que solo sale tras «Propose lines» pierde el toque)
        if not any(_CAT.regla_de(i) != _QP.MANUAL for i in (_CAT.list_items(grupo) or [])):
            st.warning(t(":material/info: No catalogue item takes its quantity from the "
                         "drawing yet: each item says it in «Quantity from the drawing»."))
            if st.button(t(":material/sell: Set it in Catalogue"), key="cot_plano_cat",
                         type="tertiary"):
                from core import projects_ui as _PU
                _PU._ir_a("finanzas", "📚 Catálogo")
        _pdf = st.file_uploader(t("Drawing (PDF)"), type=["pdf"], key="cot_plano_pdf")
        if not _pdf:
            return
        if not st.button(t(":material/auto_awesome: Propose lines"), key="cot_plano_go",
                         width="stretch"):
            return

        _barra = st.progress(0.0, text=t("Reading the drawing…"))
        try:
            _plano = _PD.extraer_todo(
                _pdf, lambda f, txt: _barra.progress(min(1.0, f), text=txt))
        except Exception as e:
            _barra.empty()
            st.error("%s: %s" % (t("The drawing could not be read"), e))
            return
        _barra.empty()

        _items = _CAT.list_items(grupo) or []
        # ⚠️ v664 · con el margen de la EMPRESA, como «Add to the quote»: sin él las líneas del
        # plano entraban a coste (0 %) y una cotización hecha desde el plano salía sin ganancia.
        from core import auth as _A
        _r = _QP.proponer(_plano, _items, _A.group_margin_default(grupo))

        # ⚠️ v664 · TODO lo que se dice aquí va por `flash`: se pintaba justo antes del
        # `st.rerun()` y se perdía (ciclo 1: ni «The drawing says…» ni «Not proposed…» ni las
        # cantidades por decidir llegaban a verse; solo «1 line(s) added»).
        _p = _r["plano"]
        flash.info(t("**The drawing says:** stops {n} · model {m} · rail {r}",
                     n=_p["ns"] or "—", m=_p["modelo"] or "—", r=_p["rail"] or "—"))

        if not _r["lineas"]:
            flash.aviso(t(":material/info: No catalogue item takes its quantity from the "
                          "drawing yet. Set the rule on the items in Catalogue."))
            st.rerun()

        # ⚠️ Lo que NO se pudo calcular va en rojo. Omitir esas líneas haría la cotización
        # más barata sin que nadie lo note — y sub-cotizar en silencio se descubre al facturar.
        for _i in _r["incompletas"]:
            flash.error(":material/priority_high: **%s** — %s. %s"
                        % (literal_md(_i["nombre"]), _i["motivo"], t("Set the quantity by hand.")))
        if _r["saltadas"]:
            flash.aviso(t(":material/info: Not proposed (their «Quantity from the drawing» is "
                          "Manual): {l}. Add them by hand, or set the rule in Catalogue.",
                          l=", ".join(literal_md(x) for x in _r["saltadas"][:8])))

        _st = st.session_state
        _ya = list(_st.get("new_lineas") or [])
        # ⚠️ v664 · AÑADE, nunca reemplaza (decisión del usuario, v509) — pero ya no en silencio:
        # un artículo que ya estaba queda DOS veces y se dice cuál quitar (ciclo 1: 1 + 10 cerraduras).
        _ids = {str(l.get("catalogo_id", "")): l for l in _ya if l.get("catalogo_id")}
        _dobles = [(l, _ids[str(l.get("catalogo_id"))]) for l in _r["lineas"]
                   if str(l.get("catalogo_id", "")) in _ids]
        for _nuevo, _viejo in _dobles:
            flash.aviso(t(":material/content_copy: **{c}** is now in the quote twice: {a} (already "
                          "there) and {b} (from the drawing). Tick «Remove» on the one you do not want.",
                          c=literal_md(_nuevo.get("concepto", "")), a=f"{_num(_viejo.get('cantidad')):g}",
                          b=f"{_num(_nuevo.get('cantidad')):g}"))
        _st["new_lineas"] = _ya + _QP.limpiar(_r["lineas"])
        _st["new_plano"] = _plano                    # v664: viaja a la cotización y a la obra
        _st["new_edgen"] = _st.get("new_edgen", 0) + 1
        flash.exito(t("{n} line(s) added. Review them before saving.",
                      n=len(_r["lineas"])))
        st.rerun()


_CLAVES_NUEVA = ("_cot_nueva", "new_lineas", "new_quitada", "new_plano", "cot_new_cli", "cot_new_cli_nom", "cot_new_cli_cto",
                 "cot_new_cli_tel", "cot_new_cli_mail", "_cot_borrador")
# v764 · la nota y el impuesto NO van en esta lista (v583): tras «Cancel» el alta no se pinta y Streamlit los borra
# solo; lo que hay que tirar es su RESPALDO, `_cot_borrador` (romper_v764 lo comprobó: quitarlos no cambiaba nada).
# ⚠️ v583 · el BORRADOR del alta sobrevive a salir de Quotes (a «Set it in Catalogue», al
# menú): Streamlit borra un widget en cuanto una pasada no lo pinta, y volvías con las
# líneas (`new_lineas` no es un widget) pero sin cliente ni nota.
# ⚠️ v764 · A6c (Codex BE15): y el IMPUESTO también. Llevaba `value=` (el de la empresa) y volvía a él: 0 % elegido,
# ir al catálogo y volver → 10 %, y la cotización se creaba con el 10. Ahora va sin `value=`: el de la empresa se pone
# en la sesión ANTES de crear el campo, solo si no hay otro.
_BORRADOR = ("cot_new_cli_nom", "cot_new_cli_cto", "cot_new_cli_tel", "cot_new_cli_mail",
             "cot_new_nota", "cot_new_imp")


def _limpiar_nueva():
    for k in _CLAVES_NUEVA:
        st.session_state.pop(k, None)
    for k in ("new_selgen", "new_edgen"):            # widgets nuevos para la próxima
        st.session_state[k] = st.session_state.get(k, 0) + 1


def _nueva(grupo):
    from core import auth
    if st.button(t(":material/arrow_back: Cancel"), key="cot_new_back"):
        _limpiar_nueva()
        st.rerun()
    st.markdown(t("## :material/request_quote: New quote"))
    # v583 · lo que Streamlit borró al salir, de vuelta (ANTES de crear los widgets)
    _borr = st.session_state.get("_cot_borrador") or {}
    for _k in _BORRADOR:
        if _k in _borr and _k not in st.session_state:
            st.session_state[_k] = _borr[_k]

    # ⚠️ v420: el cliente se puede crear AQUÍ. Antes, si era nuevo, había que salir a
    # Contactos, darlo de alta y volver a empezar la cotización — y si no había NINGÚN
    # cliente, esta pantalla ni siquiera dejaba entrar (`return`), así que el primer
    # presupuesto de una instalación nueva era imposible sin pasar antes por otra
    # sección. Cotizar es lo primero que se hace con un cliente nuevo: pedirle la ficha
    # de antemano es el orden al revés.
    fichas = C.list_clientes(grupo)
    _NUEVO = t("➕ New client")
    _map = {f"{f.get('Name','')}": f for f in fichas}
    # v583 · el cliente elegido, de vuelta solo si sigue siendo una opción (una ficha
    # borrada entretanto no se fuerza)
    if "cot_new_cli" not in st.session_state and _borr.get("cot_new_cli") in list(_map) + [_NUEVO]:
        st.session_state["cot_new_cli"] = _borr["cot_new_cli"]
    # ⚠️ v689 · SIN preselección (la regla de v139, ciclo 5 H4): nacía con el primer cliente de la lista y era
    # fácil cotizar al equivocado. Sin fichas, la única opción es «New client».
    _cli = st.selectbox(t("Client"), list(_map) + [_NUEVO], key="cot_new_cli",
                        index=None if fichas else 0, placeholder=t("— choose the client —"))
    _nuevo_cli = {}
    if _cli == _NUEVO:
        with st.container(border=True):
            st.caption(t(":material/person_add: Their record will be created in Contacts when the quote is saved, and linked to it."))
            n1, n2 = st.columns(2)
            _nuevo_cli["nombre"] = n1.text_input(t("Client name *"),
                                                 key="cot_new_cli_nom")
            _nuevo_cli["contacto"] = n2.text_input(t("Contact person"),
                                                   key="cot_new_cli_cto")
            _nuevo_cli["telefono"] = n1.text_input(t("Phone"), key="cot_new_cli_tel")
            _nuevo_cli["email"] = n2.text_input(t("Email"), key="cot_new_cli_mail")

    _desde_plano(grupo)                         # v509: sembrar líneas leyendo el PDF

    lineas = st.session_state.get("new_lineas", [])
    lineas = _editor_lineas(grupo, "new", lineas)
    st.session_state["new_lineas"] = lineas

    if "cot_new_imp" not in st.session_state:          # v764 · A6c: el de la empresa, solo si no hay otro
        st.session_state["cot_new_imp"] = float(auth.group_tax_default(grupo))
    imp = st.number_input(t("Tax %"), min_value=0.0, step=1.0, key="cot_new_imp",
                          help=t("Taken from the company default."))
    nota = st.text_area(t("Notes for the client (optional)"), key="cot_new_nota",
                        help=t("They appear on the quote PDF."))
    # v583 · el borrador, en una clave que NO es de widget (esa no la borra nadie)
    st.session_state["_cot_borrador"] = {
        k: st.session_state[k] for k in ("cot_new_cli",) + _BORRADOR if k in st.session_state}

    if lineas:
        _tot = Q.totales(lineas, imp)
        _totales_html(_tot, imp)
        if st.button(t(":material/save: Create quote"), type="primary",
                     key="cot_new_save", width="stretch"):
            # ⚠️ v420: si el cliente es nuevo, su ficha se crea PRIMERO y solo si sale
            # bien se crea la cotización. Al revés quedaría una cotización sin
            # `ClienteID`, y ese enlace es el que usa `aceptar_y_crear_proyecto` (v354)
            # para que la obra nazca con su cliente — sin él, luego facturarla no
            # encuentra la ficha (el fallo que costó v357).
            _aviso_cli = None
            if _cli == _NUEVO:
                _nom = str(_nuevo_cli.get("nombre", "")).strip()
                if not _nom:
                    st.error(t("The client name is required."))
                    return
                _ok_c, _res = C.create_cliente(
                    grupo, _nom, contacto=_nuevo_cli.get("contacto", ""),
                    telefono=_nuevo_cli.get("telefono", ""),
                    email=_nuevo_cli.get("email", ""), creado_por=_creado_por())
                if _ok_c:
                    f = {"ID": _res, "Name": _nom}
                else:
                    # ⚠️ El nombre ya existía: `create_cliente` no deja duplicados por
                    # grupo. En vez de dejar al usuario en un callejón —con la
                    # cotización entera escrita y sin poder guardarla—, se REUTILIZA esa
                    # ficha y se dice. Es coherente con la regla que la propia función
                    # impone: dentro de un grupo, ese nombre es UNO.
                    _ya = next((x for x in C.list_clientes(grupo, incluir_inactivos=True)
                                if C._norm(x.get("Name")) == C._norm(_nom)), None)
                    if not _ya:
                        st.error(t("The client could not be created: {e}", e=_res))
                        return
                    f = _ya
                    # ⚠️ se AVISA solo si la cotización se crea (abajo): encolado aquí, si
                    # crearla fallaba salía un clic tarde, en otra pantalla (trampa 41)
                    _aviso_cli = t(":material/info: A record already existed for **{n}**; "
                                   "the quote is linked to that one.", n=_nom)
            elif _cli in _map:
                f = _map[_cli]
            else:                                   # v689 · aún sin elegir
                st.error(t("Choose who the quote is for."))
                return
            ok, msg = Q.crear(grupo, f.get("ID", ""), f.get("Name", ""), lineas,
                              impuesto_pct=imp, nota=nota, creado_por=_creado_por(),
                              plano=st.session_state.get("new_plano"))      # v664
            if ok:
                _limpiar_nueva()
                st.session_state["_cot_open"] = msg
                if _aviso_cli:
                    flash.info(_aviso_cli)
                # v580 · crear AVISA (salía la cotización sin decir nada)
                flash.exito(t("Quote No. {n} created.",
                              n=(Q.get_cotizacion(msg) or {}).get("Number", "")))
                st.rerun()
            else:
                if _aviso_cli:
                    st.info(_aviso_cli)
                st.error(msg)


def _totales_html(_tot: dict, imp_pct):
    """Totales + lo que el cliente NO ve (costo y ganancia), que es lo que te interesa.

    ⚠️ v730 · K08 y E11 de Codex: CON CÉNTIMOS, como el PDF que recibe el cliente. En dólares redondos (y Python
    redondea al par) $15 + $2 salía «$16»: 15,00 + 1,50 = 16,50; y «impuesto 28 / total 589» con 28,05 y 589,05."""
    _it = [
        (t("Subtotal"), T.dinero(_tot["subtotal"], 2), t("before tax")),
        (t("Tax"), T.dinero(_tot["impuesto"], 2), f"{_num(imp_pct):g}%"),
        (t("Total to client"), T.dinero(_tot["total"], 2), t("what they are charged"), T.AZUL),
        (t("Your profit"), T.dinero(_tot["ganancia"], 2),
         t("effective markup {p}%", p=f"{_tot['margen_pct']:.1f}"), T.VERDE),
    ]
    # ⚠️ v731 · con céntimos «$81,061.20» no cabe en una tarjeta de 152 px y salía «$81,061.2 / 0» (0009 v2, medido en
    # producción a 700 px): la base de la tarjeta sale de la cifra más larga
    T.kpi_row(_it, minimo=T.ancho_cifras([x[1] for x in _it]))
    if _tot["horas"]:
        st.caption(t(":material/schedule: The quote includes **{h} service hours**. Once "
                     "accepted you can compare them against the hours clocked.",
                     h=f"{_tot['horas']:g}"))


# ── Detalle ──────────────────────────────────────────────────────
def _detalle(grupo, cid):
    if st.button(t(":material/arrow_back: Back to quotes"), key="cot_back"):
        # ⚠️ v689 · en un BORRADOR primero se mira si hay cambios sin guardar (ciclo 5, H6: cambiado el impuesto,
        # «Back to quotes» los tiraba sin avisar). Se sabe más abajo, al pintar el editor: se pregunta en
        # `_aviso_salir`, justo bajo este botón.
        _c0 = Q.get_cotizacion(cid)
        if _c0 and Q.estado_de(_c0) == Q.BORRADOR:
            st.session_state[f"_cot_salir_{cid}"] = True
        else:
            st.session_state.pop("_cot_open", None)
        st.rerun()
    _aviso_salir = st.container()
    c = Q.get_cotizacion(cid)
    if not c:
        st.warning(t("Quote not found."))
        st.session_state.pop("_cot_open", None)
        return
    # v351: `get_cotizacion` busca por ID en toda la hoja, sin mirar el grupo.
    if not tenant.exigir(c, t("This quote")):
        st.session_state.pop("_cot_open", None)
        return

    est = Q.estado_de(c)
    if est != Q.BORRADOR:
        st.session_state.pop(f"_cot_salir_{cid}", None)
        st.session_state.pop(f"_cot_ed_{cid}", None)          # v764 · lo sin guardar de un borrador que ya no lo es
    st.markdown(f"## :material/request_quote: {t('Quote No.')} {_num_txt(c)}")
    # v580 · fechas DD/MM/YYYY, la emisión, y de qué versión sale (decía «from COT-0003»,
    # el ID interno, sin traducir)
    _orig = Q.get_cotizacion(c.get("Source")) if str(c.get("Source", "")).strip() else {}
    st.markdown(f"**{c.get('ClientName', '') or '—'}**  ·  {_est_fmt(est)}"
                f"  ·  {t('issued')} {_dmy(c.get('Date'))}"
                f"  ·  {t('valid until')} {_dmy(c.get('ValidUntil'))}"
                + (f"  ·  {t('new version of v{v}', v=int(_num(_orig.get('Version'), 1)))}"
                   if _orig else ""))

    # ── v689 · ciclo 5 H3 / D1: lo que esta versión es dentro de su trato ──
    _rep = Q.version_vigente(c)
    _pid_t, _acep_t = Q.obra_del_trato(c)
    _pnom_t = (str((_PR.get_project(_pid_t) or {}).get("Name") or _pid_t) if _pid_t else "")
    if est == Q.RECHAZADA:
        _mk, _mn = Q.motivo_de(c)
        if _mk:
            st.caption(t(":material/block: Reason: {m}", m=_motivo_txt(_mk))
                       + (f" — {literal_md(_mn)}" if _mn else ""))
    if Q.vista(c) == Q.SUSTITUIDA and _rep:
        st.info(t(":material/layers: **Superseded** by v{v} ({e}): this version no longer counts in the figures.",
                  v=Q._ver(_rep), e=_est_txt(Q.estado_de(_rep))))
        if st.button(t(":material/open_in_new: Open v{v}", v=Q._ver(_rep)), key=f"cot_rep_{cid}", type="tertiary"):
            st.session_state["_cot_open"] = str(_rep.get("ID", ""))
            st.rerun()
    elif est in (Q.ENVIADA, Q.VENCIDA, Q.BORRADOR) and _pid_t:
        st.info(t(":material/change_circle: This is a **variation** of the accepted v{a}, which created **{p}**. If "
                  "the client accepts it, {p} goes by this version's price and its quoted cost becomes the budget: "
                  "no new project is created.", a=Q._ver(_acep_t), p=literal_md(_pnom_t)))

    _base = Q.lineas_de(c)
    _cambia = False                 # v764 · A6a: lo mira el PDF (fuera de un borrador no hay nada sin guardar)

    if est == Q.BORRADOR:
        _des = Q.desactualizadas(c)
        # v764 · A6e: el aviso va AQUÍ, pero se llena abajo, cuando ya se sabe si hay cambios sin guardar
        _caja_cat = st.container() if _des else None
        _k = f"ed{cid}"
        # ⚠️ v580 · lo añadido sin guardar vive en `ed<ID>_lineas` (antes nadie lo leía)
        _trab = st.session_state.get(f"{_k}_lineas")
        nuevas = _editor_lineas(grupo, _k, _trab if _trab is not None else _base)
        # v580 · en el borrador también se cambian el impuesto y la nota
        _imp0, _nota0 = _num(c.get("TaxPct")), str(c.get("Note", "") or "")
        # ⚠️ sin `value=`: el valor inicial va a la sesión ANTES de crear el campo, y
        # «Discard» lo repone por el mismo camino (asignarlo después revienta, y con
        # `value=` + sesión Streamlit pinta un aviso)
        # ⚠️ v764 · A6c (Codex BE15, W12, W15): lo SIN guardar del impuesto y la nota vive también en una clave que no
        # es de un control (`_cot_ed_<ID>`, como las líneas en `ed<ID>_lineas`): Streamlit borra el estado de un control
        # en cuanto una pasada no lo pinta, y al volver de otra sección el impuesto cambiado volvía al guardado mientras
        # las líneas cambiadas seguían ahí. Se ASIGNA (al servidor y al navegador) solo cuando el control no está; y si
        # el navegador lo recreó con su valor por defecto tras una pantalla que PARA la app (salir y volver a entrar),
        # `estado_vivo.al_parar` ya lo soltó (trampa 63): «Tax 0» y la nota vacía con el 7,5 % guardado.
        _ki, _kn, _kb = f"cot_imp_{cid}", f"cot_nota_{cid}", f"_cot_ed_{cid}"
        if st.session_state.pop(f"_cot_desc_{cid}", False):
            st.session_state[_ki] = float(_imp0)
            st.session_state[_kn] = _nota0
            st.session_state.pop(_kb, None)
        _bk = st.session_state.get(_kb) or {}
        if _ki not in st.session_state:
            st.session_state[_ki] = float(_num(_bk.get("imp"), _imp0)) if "imp" in _bk else float(_imp0)
        if _kn not in st.session_state:
            st.session_state[_kn] = str(_bk.get("nota", _nota0))
        _e1, _e2 = st.columns([1, 2])
        imp = _e1.number_input(t("Tax %"), min_value=0.0, step=1.0, key=_ki)
        nota = _e2.text_area(t("Notes for the client (optional)"), key=_kn,
                             height=68, help=t("They appear on the quote PDF."))
        if _num(imp) != _imp0 or str(nota) != _nota0:
            st.session_state[_kb] = {"imp": float(_num(imp)), "nota": str(nota)}
        else:
            st.session_state.pop(_kb, None)
        _cambia = nuevas != _base or _num(imp) != _imp0 or str(nota) != _nota0
        if _des:
            with _caja_cat:
                # v764 · A6f: y si cambian las HORAS de un servicio, cuántas pide hoy el catálogo
                _txt = " · ".join(
                    str(d["linea"].get("concepto", "")) + ": "
                    + T.dinero(d["linea"].get("costo_total"))
                    + ((" → " + T.dinero(d["costo_hoy"])
                        + (" (" + d["motivo"] + ")" if d.get("horas_hoy") is not None else ""))
                       if d["costo_hoy"] is not None else " (" + d["motivo"] + ")")
                    for d in _des[:6])
                st.warning(t(":material/sync_problem: **The catalogue changed** since you built "
                             "this quote: {x}. The quote's prices do NOT change on their own.")
                           .replace("{x}", _txt))
                # ⚠️ v764 · A6e (Codex BEL05): «Refresh» trabaja sobre lo GUARDADO, así que con cambios sin guardar los
                # tiraba (3 unidades volvieron a 1). Con cambios, primero guardarlos o descartarlos.
                if _cambia:
                    st.caption(t(":material/info: Save or discard your changes first: refreshing works on the saved "
                                 "quote and would throw them away."))
                if st.button(t(":material/sync: Refresh prices from the catalogue"),
                             key="cot_upd_" + str(cid), disabled=_cambia,
                             help=t("Brings today's costs (and the hours of a service) across while keeping what you "
                                    "want to make on each line, and the name and description the client saw.")):
                    ok, msg = Q.actualizar_precios(cid)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()
        # v689 · H6: «Back to quotes» con cambios sin guardar pregunta (bajo el propio botón)
        if st.session_state.get(f"_cot_salir_{cid}"):
            if not _cambia:
                st.session_state.pop(f"_cot_salir_{cid}", None)
                st.session_state.pop("_cot_open", None)
                st.rerun()
            with _aviso_salir.container(border=True, key=f"cpx_cot_salir_{cid}"):
                st.warning(t(":material/warning: This draft has **changes that are not saved**. Going back "
                             "without saving throws them away."))
                _g1, _g2, _g3 = st.columns(3)
                if _g1.button(t(":material/save: Save and go back"), key=f"cot_salir_g_{cid}",
                              type="primary", width="stretch"):
                    ok, msg = Q.guardar_lineas(cid, nuevas, impuesto_pct=imp, nota=nota)
                    if ok:
                        st.session_state.pop(f"{_k}_lineas", None)
                        st.session_state.pop(_kb, None)
                        st.session_state[f"{_k}_edgen"] = st.session_state.get(f"{_k}_edgen", 0) + 1
                        st.session_state.pop(f"_cot_salir_{cid}", None)
                        st.session_state.pop("_cot_open", None)
                        flash.exito(msg)
                        st.rerun()
                    else:
                        st.error(msg)
                if _g2.button(t(":material/undo: Discard and go back"), key=f"cot_salir_d_{cid}",
                              width="stretch"):
                    st.session_state.pop(f"{_k}_lineas", None)
                    st.session_state.pop(_kb, None)
                    st.session_state[f"{_k}_edgen"] = st.session_state.get(f"{_k}_edgen", 0) + 1
                    st.session_state[f"_cot_desc_{cid}"] = True
                    st.session_state.pop(f"_cot_salir_{cid}", None)
                    st.session_state.pop("_cot_open", None)
                    st.rerun()
                if _g3.button(t(":material/close: Stay"), key=f"cot_salir_q_{cid}", width="stretch"):
                    st.session_state.pop(f"_cot_salir_{cid}", None)
                    st.rerun()
        if _cambia:
            _s1, _s2 = st.columns(2)
            if _s1.button(t(":material/save: Save changes"), key=f"cot_save_{cid}",
                          type="primary", width="stretch"):
                ok, msg = Q.guardar_lineas(cid, nuevas, impuesto_pct=imp, nota=nota)
                if ok:
                    st.session_state.pop(f"{_k}_lineas", None)
                    st.session_state.pop(_kb, None)
                    st.session_state[f"{_k}_edgen"] = st.session_state.get(f"{_k}_edgen", 0) + 1
                    flash.exito(msg)
                    st.rerun()
                else:
                    st.error(msg)
            if _s2.button(t(":material/undo: Discard changes"), key=f"cot_desc_{cid}",
                          width="stretch"):
                st.session_state.pop(f"{_k}_lineas", None)
                st.session_state.pop(_kb, None)
                st.session_state[f"{_k}_edgen"] = st.session_state.get(f"{_k}_edgen", 0) + 1
                st.session_state[f"_cot_desc_{cid}"] = True
                st.rerun()
        _tot = Q.totales(nuevas, imp)
        _totales_html(_tot, imp)
        if Q.sin_importe(nuevas):                   # v764 · A6b: no se guarda ni se envía así (lo para el motor)
            st.warning(t(":material/warning: A quote needs at least one line with an amount: without one it cannot be "
                         "saved or sent."))
    else:
        st.dataframe(pd.DataFrame([{
            "Concepto": l.get("concepto", ""),
            "Cant.": _num(l.get("cantidad")),
            "Precio": round(_num(l.get("precio_total")), 2),
        } for l in _base]), hide_index=True, width="stretch",
            column_config=tabla.cfg(None, {"Precio": st.column_config.NumberColumn(t("Price"), format="$%,.2f")}))
        _tot = Q.totales(_base, _num(c.get("TaxPct")))
        _totales_html(_tot, c.get("TaxPct"))
        if str(c.get("Note", "") or "").strip():
            st.caption(t(":material/sticky_note_2: Note for the client: {n}", n=str(c.get("Note"))))

    # ⚠️ v580 · la obra que nació de ella ya no existe: decirlo y dejar soltarla (la
    # cotización se quedaba «aceptada», atada a nada, sin poder cambiar de estado)
    _perdida = Q.proyecto_perdido(c)
    if _perdida:
        st.warning(t(":material/link_off: The project {p} created from this quote no longer "
                     "exists.", p=str(c.get("ProjectID"))))
        if st.button(t(":material/link_off: Unlink it"), key=f"cot_unlink_{cid}"):
            ok, msg = Q.desvincular_proyecto(cid)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
    _con_obra = bool(str(c.get("ProjectID", "")).strip()) and not _perdida

    # ── Acciones según el estado ─────────────────────────────────
    st.markdown("---")
    a1, a2, a3 = st.columns(3)
    if est == Q.BORRADOR:
        # ⚠️ v670 · con cambios SIN guardar, enviar los GUARDA antes (ciclo 2, H6: rebajado el beneficio en la tabla,
        # «Mark as sent» la marcó enviada con el precio viejo y el cliente recibía ese)
        _lbl_env = (t(":material/send: Save and mark as sent") if _cambia
                    else t(":material/send: Mark as sent"))
        if a1.button(_lbl_env, key=f"cot_env_{cid}", type="primary", width="stretch"):
            ok, msg = True, ""
            if _cambia:
                ok, msg = Q.guardar_lineas(cid, nuevas, impuesto_pct=imp, nota=nota)
                if ok:
                    st.session_state.pop(f"{_k}_lineas", None)
                    st.session_state.pop(_kb, None)
                    st.session_state[f"{_k}_edgen"] = st.session_state.get(f"{_k}_edgen", 0) + 1
            if ok:
                ok, msg = Q.set_estado(cid, Q.ENVIADA)
                if ok and _cambia:
                    msg = t("Changes saved and marked as sent.")
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
    elif est in (Q.ENVIADA, Q.VENCIDA):
        if a1.button(t(":material/check_circle: The client accepted it"), key=f"cot_ok_{cid}",
                     type="primary", width="stretch"):
            if Q.extras_aprobados(c):                # v773 · COB-10: primero, si los extras ya van en esta versión
                st.session_state[f"_cot_extras_{cid}"] = True
                st.rerun()
            ok, msg = Q.set_estado(cid, Q.ACEPTADA)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
        # v689 · H16: rechazar pide el MOTIVO (abajo), que es lo que deja leer la conversión
        if a2.button(t(":material/block: They rejected it"), key=f"cot_no_{cid}",
                     width="stretch"):
            st.session_state[f"_cot_rech_{cid}"] = True
            st.rerun()
    elif est in (Q.ACEPTADA, Q.RECHAZADA) and not str(c.get("ProjectID", "")).strip():
        # ⚠️ v580 · la vuelta atrás: un toque la aceptaba o rechazaba y no había forma de
        # deshacerlo (con obra ya creada, no: el motor lo impide)
        if a1.button(t(":material/undo: Undo — back to sent"), key=f"cot_undo_{cid}",
                     width="stretch"):
            ok, msg = Q.set_estado(cid, Q.ENVIADA)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
    if est in (Q.ENVIADA, Q.VENCIDA) and st.session_state.get(f"_cot_extras_{cid}"):
        _ext = Q.extras_aprobados(c)
        with st.container(border=True, key=f"cpx_cot_extras_{cid}"):
            st.markdown(t("**Does this version already include the approved variations of {p}?**", p=literal_md(_pnom_t)))
            for _v in _ext:
                st.markdown("- **#%s** %s — %s" % (_v.get("Number", "?"), T.dinero(_num(_v.get("Amount"))),
                                                   literal_md(str(_v.get("Description", "")))))
            _sv, _tv = _num(c.get("Subtotal")), sum(_num(v.get("Amount")) for v in _ext)
            _x1, _x2, _x3 = st.columns(3)
            _inc = (True if _x1.button(t("Yes: the contract is {x}", x=T.dinero(_sv)), key=f"cot_ext_si_{cid}",
                                       type="primary", width="stretch") else
                    False if _x2.button(t("No, add them: {x}", x=T.dinero(_sv + _tv)), key=f"cot_ext_no_{cid}",
                                        width="stretch") else None)
            if _inc is not None:
                ok, msg = Q.set_estado(cid, Q.ACEPTADA, incluye_variaciones=_inc)
                st.session_state.pop(f"_cot_extras_{cid}", None)
                (flash.exito if ok else flash.error)(msg)
                st.rerun()
            if _x3.button(t(":material/close: Cancel"), key=f"cot_ext_x_{cid}", width="stretch"):
                st.session_state.pop(f"_cot_extras_{cid}", None)
                st.rerun()
    if est in (Q.ENVIADA, Q.VENCIDA) and st.session_state.get(f"_cot_rech_{cid}"):
        with st.container(border=True, key=f"cpx_cot_rech_{cid}"):
            st.markdown(t("**Why did they reject it?** It is what lets you read the conversion."))
            _rm = st.selectbox(t("Reason"), list(Q.MOTIVOS_RECHAZO), index=None, format_func=_motivo_txt,
                               placeholder=t("— choose the reason —"), key=f"cot_rech_mot_{cid}")
            _rn = st.text_input(t("Note (optional)"), key=f"cot_rech_nota_{cid}",
                                placeholder=t("e.g. their budget was $10,000"))
            _r1, _r2 = st.columns(2)
            if _r1.button(t(":material/block: Record the rejection"), key=f"cot_rech_ok_{cid}", type="primary",
                          width="stretch", disabled=not _rm):
                ok, msg = Q.set_estado(cid, Q.RECHAZADA, motivo=_rm, nota_motivo=_rn)
                if ok:
                    for _kk in (f"_cot_rech_{cid}", f"cot_rech_mot_{cid}", f"cot_rech_nota_{cid}"):
                        st.session_state.pop(_kk, None)
                    flash.exito(msg)
                    st.rerun()
                else:
                    st.error(msg)
            if _r2.button(t(":material/close: Cancel"), key=f"cot_rech_no_{cid}", width="stretch"):
                st.session_state.pop(f"_cot_rech_{cid}", None)
                st.rerun()
    if est != Q.BORRADOR:
        # v689 · D1: de una ACEPTADA con obra, la versión nueva es una VARIACIÓN de esa obra
        _con_obra_v = _con_obra or (est == Q.ACEPTADA and bool(_pid_t))
        _pv = str(c.get("ProjectID") or _pid_t or "")
        _pnv = str((_PR.get_project(_pv) or {}).get("Name") or _pv) if _con_obra_v else ""
        if a3.button(t(":material/content_copy: New version"), key=f"cot_v2_{cid}",
                     width="stretch",
                     help=(t("Clones this quote as a draft: a variation of {p}. When the client accepts it, {p} goes "
                             "by its price — no new project is created.", p=_pnv) if _con_obra_v else
                           t("Clones this quote as a draft so you can change it. The current one is kept."))):
            ok, msg = Q.nueva_version(cid, creado_por=_creado_por())
            if ok:
                st.session_state["_cot_open"] = msg
                _nv = tras_guardar(Q.get_cotizacion, msg) or {}
                flash.exito(t("Version {v} of No. {n} created.",
                              v=int(_num(_nv.get("Version"), 1)), n=_nv.get("Number", "") or msg))
                st.rerun()
            else:
                st.error(msg)

    # ── PDF ──────────────────────────────────────────────────────
    # ⚠️ v764 · A6a (Codex W08/WL02): el PDF es el de lo GUARDADO; con cambios sin guardar salía otra cotización que la
    # de la pantalla (61,21 más). Con cambios pendientes no se ofrece.
    if _cambia:
        st.caption(t(":material/picture_as_pdf: Save the changes to download the PDF: it is made from the saved "
                     "quote, not from what is on the screen."))
    else:
        try:
            from core import quote_pdf
            cli = next((x for x in C.list_clientes(grupo, incluir_inactivos=True)
                        if str(x.get("ID", "")) == str(c.get("ClientID", ""))), None)
            pdf = quote_pdf.generate_quote_pdf(c, cli, grupo)
            st.download_button(t(":material/download: Download quote (PDF)"), data=pdf,
                               file_name=f"Quote_{_num_txt(c).replace(' ', '_')}.pdf",
                               mime="application/pdf", key=f"cot_pdf_{cid}")
        except Exception as e:
            st.warning(t(":material/warning: The PDF could not be generated: {e}", e=e))
        # v689 · H5: sin razón social el PDF sale con el identificador interno de la empresa (como avisa la factura, v672)
        # ⚠️ v765 · y solo junto al PDF: con cambios sin guardar el PDF no se ofrece, y el aviso hablaba de un PDF que
        # no estaba en la pantalla (visto al medir v764)
        try:
            from core import contable as _CB
            # ⚠️ v691 · `tiene_razon_social`: `identidad()["legal"]` cae al nombre del grupo y el aviso no salía nunca
            if not _CB.tiene_razon_social(grupo):
                st.caption(t(":material/warning: This PDF shows «{g}» as the issuer: the company has no legal name yet. "
                             "The account owner sets it in Administration → Groups → «Tax identity and payment terms».",
                             g=str(grupo)))
        except Exception as e:
            logger.warning("quotes_ui: no se pudo leer la identidad de %s: %s", grupo, e)

    # ── Fase 3: de cotización ganada a obra ──────────────────────
    if est == Q.ACEPTADA and not _con_obra and not _perdida:
        if _pid_t:
            # ⚠️ v689 · D1: otra versión ya creó la obra; esta no crea otra (H3b: ofrecía el formulario entero)
            st.warning(t(":material/link: Another version of this quote already created **{p}**: this one does not "
                         "create another project. Undo it back to sent and accept it again to update {p} with its "
                         "price.", p=literal_md(_pnom_t)))
        else:
            _crear_proyecto(grupo, c, _tot)
    elif _con_obra:
        _comparacion(cid, c)


def _ubicar_obra(pid: str, direccion: str) -> None:
    """v667 · Pone el punto en el mapa de una obra recién creada desde una cotización, con su dirección.

    Ciclo 1 (H44): PRJ-0042 nació con la dirección de la ficha del cliente pero SIN punto, así que no
    salía en el mapa de Home ni en la ruta del día. El texto se queda tal cual (H10): solo se añade el
    punto. Best-effort: sin encontrarla, se dice y se pone a mano en Data, como antes."""
    if not str(direccion or "").strip() or not str(pid or "").startswith(("PRJ-", "JOB-")):     # v727 · y un trabajo
        return
    try:
        from core import location_ui as LU, projects as _P
        _ll = LU.geocode(direccion)
        if _ll and not _P.update_project(pid, {"Lat": _ll[0], "Lng": _ll[1]})[0]:      # v742 · también si no se guarda
            flash.aviso(t(":material/wrong_location: The address was found, but its point could not be saved: set "
                          "it in the project's Data."))
        elif not _ll:
            flash.aviso(t(":material/wrong_location: The address could not be placed on the map: set the point in "
                          "the project's Data."))
    except Exception as e:
        logger.warning("quotes_ui._ubicar_obra %s: %s", pid, e)


def _ns_por_parada(lineas) -> int:
    """Las paradas que dice una cotización SIN plano: la cantidad mayor de sus líneas «por parada» (la unidad «stop»
    o «per stop», o «per stop» en el concepto), o 0. v703 · H3 del ciclo 7: C7 llevaba «Landing door set (per stop)»
    ×8 y el alta de la obra proponía 2 paradas."""
    ns = 0
    for _l in lineas or []:
        _uni = str(_l.get("unidad", "") or "").strip().lower()
        _u = (_uni + " " + str(_l.get("concepto", "") or "")).lower()
        if "per stop" in _u or _uni in ("stop", "stops"):
            ns = max(ns, int(_num(_l.get("cantidad"))))
    return ns


def _crear_proyecto(grupo, c, _tot):
    """Aceptada y sin obra todavía: darla de alta con lo ya pactado. v727 · E2: como OBRA o como TRABAJO aislado."""
    from core import projects as P
    st.markdown("---")
    st.markdown(t("### :material/construction: Turn it into"))
    _k = str(c.get("ID"))
    _que = st.radio(t("Turn it into"), ["obra", "trabajo"], key=f"cot_que_{_k}", label_visibility="collapsed",
                    format_func=lambda o: (t("A project — a lift installation, with its schedule") if o == "obra"
                                           else t("A job — a delivery, cages, scaffolding, a repair…")))
    if _que == "trabajo":
        _crear_trabajo(grupo, c, _tot)
        return
    st.caption(t("It starts with the client, the budget and the margin you have just quoted. From there the usual flow follows: costs, hours and invoice."))
    from core import projects_ui as _PU
    # ⚠️ v580 · los tipos de la APP (los del alta normal): aquí iban los valores viejos
    # «Instalación», «Otro», y una instalación nacía SIN cronograma (PRJ-0024)
    # ⚠️ v587 · El TIPO y la pregunta de desmontaje FUERA del form, como en el alta normal
    # (v306): dentro no escriben hasta el envío, así que no se podía preguntar tracción o
    # hidráulico ni cambiar NS por la fecha de fin según el tipo.
    tipo = st.selectbox(t("Type"), list(P.TIPOS), format_func=_etq, key=f"cot_prj_tipo_{_k}")
    _kalta = f"cot_{_k}"
    _pend = _PU._pregunta_etapas(tipo, _kalta)
    # ⚠️ v664 · lo que ya se sabe, ya puesto: las paradas del PLANO con que se cotizó y la dirección
    # de la FICHA del cliente (ciclo 1: NS venía a 2 con un plano de 10 y la ubicación vacía).
    from core import quote_from_plan as _QP
    _ns_pl = _QP._ns(Q.plano_de(c))
    # ⚠️ v703 · H3 del ciclo 7: sin plano, las paradas de una línea POR PARADA (C7: «Landing door set (per stop)» ×8
    # proponía 2 paradas)
    _ns_ln = _ns_por_parada(Q.lineas_de(c)) if _ns_pl < 2 else 0
    if _ns_ln >= 2:
        _ns_pl = _ns_ln
    try:
        _dir0 = str((C.get_cliente(str(c.get("ClientID", ""))) or {}).get("Address", "") or "")
    except Exception:
        _dir0 = ""                        # sin ficha legible, se escribe a mano como antes
    with st.form("cot_prj_" + _k, enter_to_submit=False):
        # v580 · «No.», no «Nº»: el nombre se GUARDA en la obra
        nombre = st.text_input(t("Project name"),
                               value=str(c.get("ClientName", "")) + " — No. "
                                     + str(c.get("Number", "")))
        c3, c4 = st.columns(2)
        ini = c3.date_input(t("Start date"), value=clock.today(grupo), format="DD/MM/YYYY")
        # ⚠️ v587 · NS ≥ 2 (con 0 nacían SIN plan y la ayuda decía «no activities» cuando nacían con una).
        # ⚠️ v726 · y SIEMPRE: desde aquí solo se crean OBRAS y todas llevan cronograma (`P.TIPOS`); una entrega es un
        # TRABAJO (Projects → Jobs). La rama de la fecha de fin, para los tipos sin plan, quedó muerta y se quitó (ninguna
        # prueba podía llegar a ella); el motor (`quotes.aceptar_y_crear_proyecto`) la conserva para quien la pida.
        ns = c4.number_input(t("Stops (NS) *"), min_value=2, max_value=50, step=1,
                             value=min(50, _ns_pl) if _ns_pl >= 2 else 2,
                             help=t("It sets the schedule: which activities and how long they take."))
        if _ns_pl >= 2 and _ns_ln >= 2:
            c4.caption(t(":material/architecture: From the «per stop» lines of the quote."))
        elif _ns_pl >= 2:
            c4.caption(t(":material/architecture: From the drawing this quote was priced with."))
        fin = None
        ubic = st.text_input(t("Location (optional)"), value=_dir0,
                             help=t("Taken from the client's record; change it if the site is elsewhere."))
        st.info(t(":material/savings: Project budget: **{a}** — that is your quoted **cost**, "
                  "not the price to the client ({b}). That way the over-budget alert fires when "
                  "you are eating into the margin, not when you are already losing money.")
                .replace("{a}", T.dinero(_tot["costo"], 0))
                .replace("{b}", T.dinero(_tot["subtotal"], 0)))
        if st.form_submit_button(t(":material/add_circle: Create the project"),
                                 type="primary", width="stretch"):
            # v587 · sin la respuesta, no: la demolición se quedaría fuera del plan
            if _pend:
                st.error(t("Answer this first: {q}",
                           q=" · ".join(t(p["pregunta"]) for p in _pend)))
                return
            ok, msg = Q.aceptar_y_crear_proyecto(
                c.get("ID"), nombre=nombre, tipo=tipo, fecha_inicio=ini,
                ns=ns, ubicacion=ubic, creado_por=_creado_por(),
                condicionales=_PU._cond_elegidas(_kalta), fecha_fin=fin)
            if ok:
                flash.exito(t("Project") + " " + str(msg) + " " + t("created from this quote."))
                _ubicar_obra(str(msg), ubic)          # v667 · que salga en el mapa
                st.rerun()
            else:
                st.error(msg)


def _tipo_de_lineas(tipos, lineas) -> str:
    """v728 · El tipo de trabajo que ya dice la cotización: el que se valora con un servicio del catálogo
    (`JobTypes.ServiceID`) que está en sus líneas; con varios, el de la línea que más vale. Sin ninguno, "" (el
    primero de la lista). Antes nacía siempre en el primero por orden alfabético: una entrega salía «Cages»."""
    _por_serv = {}
    for tp in tipos:
        _s = str(tp.get("ServiceID", "") or "").strip()
        if _s and _s not in _por_serv:
            _por_serv[_s] = str(tp.get("ID", ""))
    _mejor, _valor = "", -1.0
    for li in lineas or []:
        _tid = _por_serv.get(str(li.get("catalogo_id", "") or "").strip())
        if _tid and _num(li.get("precio_total")) > _valor:
            _mejor, _valor = _tid, _num(li.get("precio_total"))
    return _mejor


def _crear_trabajo(grupo, c, _tot):
    """v727 · E2: la cotización pasa a un TRABAJO aislado (Projects → Jobs), que se factura solo, a su precio. Lo de
    más en una obra en curso es una VARIACIÓN de esa obra (la versión nueva), no un trabajo."""
    from core import jobs as J
    _k = str(c.get("ID"))
    tipos = J.list_tipos(grupo)
    if not tipos:
        st.info(t(":material/info: There are no job types yet. Add them in Projects → Jobs → Types (or «Add the usual "
                  "ones») and come back."))
        if st.button(t(":material/handyman: Go to the job types"), key=f"cot_job_tipos_{_k}"):
            from core import home_ui
            st.session_state["_jobt_open"] = True
            home_ui.navegar("proyectos", "🧰 Trabajos")
        return
    st.caption(t("It is invoiced by itself, at this quote's price. Work on top of a running project is a Variation "
                 "of that project (New version), not a job."))
    _lineas = Q.lineas_de(c)
    _hrs = round(sum(_num(li.get("horas")) for li in _lineas), 2)
    _c0 = str((_lineas[0] if _lineas else {}).get("concepto", "") or "").strip()
    _cli = str(c.get("ClientName", "") or "")
    try:
        _dir0 = str((C.get_cliente(str(c.get("ClientID", ""))) or {}).get("Address", "") or "")
    except Exception:
        _dir0 = ""
    with st.form("cot_job_" + _k, enter_to_submit=False):
        c1, c2 = st.columns(2)
        _ids = [str(x.get("ID", "")) for x in tipos]
        _nom = {str(x.get("ID", "")): str(x.get("Name", "")) for x in tipos}
        tipo = c1.selectbox(t("Type of job"), _ids, index=_ids.index(_tipo_de_lineas(tipos, _lineas) or _ids[0]),
                            format_func=lambda i: _nom.get(i, i), key=f"cot_job_tipo_{_k}")
        titulo = c2.text_input(t("What it is (one line)"),
                               value=(f"{_c0} · {_cli}" if _c0 else f"{_cli} — No. {c.get('Number', '')}"))
        c1.text_input(t("Client"), value=_cli, disabled=True)
        ubic = c2.text_input(t("Location (optional)"), value=_dir0,
                             help=t("Taken from the client's record; change it if the site is elsewhere."))
        _it = [(t("Price ex GST"), T.dinero(_tot["subtotal"], 2), t("from this quote"), T.VERDE),
               (t("Estimated hours"), f"{_hrs:g} h", t("the quote's labour lines"), T.AZUL),
               (t("When"), t("To schedule"), t("set the day and crew in the job"), T.AMBAR)]
        T.kpi_row(_it, minimo=T.ancho_cifras([x[1] for x in _it]))      # v731 · el precio con céntimos, en una línea
        if st.form_submit_button(t(":material/add_circle: Create the job"), type="primary", width="stretch"):
            ok, msg = Q.aceptar_y_crear_trabajo(c.get("ID"), tipo_id=tipo, titulo=titulo, ubicacion=ubic,
                                                creado_por=_creado_por())
            if ok:
                flash.exito(t("Job {j} created from this quote.", j=str(msg)))
                _ubicar_obra(str(msg), ubic)          # que salga en el mapa y en la ruta del día
                st.rerun()
            else:
                st.error(msg)


def _comparacion(cid, c):
    """Cotizado contra real: lo que hace que cotizar sirva para gestionar."""
    st.markdown("---")
    comp = Q.comparacion(cid)
    if not comp:
        st.caption(t("Linked to project {x}.").replace("{x}", str(c.get("ProjectID"))))
        return
    _es_job = bool(comp.get("trabajo"))           # v728 · un trabajo (JOB-####): su regla, su ID y su ficha
    _quien = (f"{comp['proyecto']} ({comp['proyecto_id']})" if _es_job else comp["proyecto"])
    st.markdown(t("### :material/compare_arrows: Quoted vs. actual —") + " " + _quien)

    def _tarj(etq, d, unidad=""):
        _col = T.VERDE if d["dif"] <= 0 else T.ROJO
        _sig = "+" if d["dif"] > 0 else ""
        _val = (("%g " % d["real"]) + unidad).strip() if unidad else T.dinero(d["real"], 0)
        _cot = (("%g " % d["cotizado"]) + unidad).strip() if unidad else T.dinero(d["cotizado"], 0)
        # ⚠️ v580 · sin nada gastado todavía el % sale «-100%» y no dice nada: se dice eso
        if not _num(d["real"]):
            return (etq, _val, t("you quoted {x} · nothing yet", x=_cot), None)
        _pct = (" (" + _sig + ("%.0f" % d["pct"]) + "%)") if d["pct"] is not None else ""
        return (etq, _val, t("you quoted {x}", x=_cot) + _pct, _col)

    # ⚠️ La GANANCIA no se compara «real vs cotizada» a mitad de obra: hasta terminar,
    # lo no gastado parece ganancia. Se muestra la PROYECCIÓN al ritmo actual (v144) y
    # solo se llama «real» cuando el proyecto está al 100%.
    _gc = comp["ganancia_cotizada"]
    if _es_job and comp["terminado"]:
        _g, _lbl_g, _pie = comp["ganancia_real"], t("Actual profit"), t("the job is done · you quoted {x}",
                                                                          x=T.dinero(_gc, 0))
    elif _es_job:
        # la de su ficha: precio − el mayor entre lo gastado y el coste cotizado, hasta que esté hecho
        _g, _lbl_g = comp.get("ganancia_trabajo"), t("Expected profit")
        _pie = t("price − the quoted cost until it is done · you quoted {x}", x=T.dinero(_gc, 0))
    elif comp["terminado"]:
        _g, _lbl_g, _pie = comp["ganancia_real"], t("Actual profit"), t("finished")
    elif comp["ganancia_proyectada"] is not None:
        _g, _lbl_g = comp["ganancia_proyectada"], t("Projected profit")
        _pie = t("at the current rate · you quoted {x}", x=T.dinero(_gc, 0))
    else:
        _g, _lbl_g, _pie = None, t("Projected profit"), t("there is no progress and no cost yet")
    _cg = T.VERDE if (_g is not None and _g >= _gc) else (T.ROJO if _g is not None else None)
    T.kpi_row([
        _tarj(t("Hours"), comp["horas"], "h"),
        _tarj(t("Cost"), comp["costo"]),
        (t("Revenue"), T.dinero(comp["ingreso"], 0), t("what the client accepted")),
        (_lbl_g, T.dinero(_g, 0) if _g is not None else "—", _pie, _cg),
    ])
    if comp["costo_proyectado"] is not None and not _es_job:          # v728 · un trabajo no se proyecta
        st.caption(t(":material/trending_up: At the current rate it will cost {a} "
                     "against the {b} quoted.")
                   .replace("{a}", T.dinero(comp["costo_proyectado"], 0))
                   .replace("{b}", T.dinero(comp["costo"]["cotizado"], 0)))
    _av = comp["avance"]
    if _es_job:
        # un trabajo no va «al X %»: está hecho o no (v728)
        if comp["costo"]["dif"] > 0:
            st.warning(t(":material/warning: It has cost **{m} more** than quoted.",
                         m=T.dinero(comp["costo"]["dif"], 0)))
    elif comp["costo"]["dif"] > 0 and _av < 100:
        st.warning(t(":material/warning: You are at **{m} above** what was quoted, with the "
                     "project at **{p}%**. At this rate the final profit will be lower than quoted.")
                   .replace("{m}", T.dinero(comp["costo"]["dif"], 0))
                   .replace("{p}", _pct_av(_av)))
    elif comp["costo"]["dif"] <= 0 and _av > 0:
        st.success(t(":material/check_circle: You are at **{m} below** what was quoted, with "
                     "the project at **{p}%**.")
                   .replace("{m}", T.dinero(abs(comp["costo"]["dif"]), 0))
                   .replace("{p}", _pct_av(_av)))
    if _es_job:
        if st.button(":material/handyman: " + t("Open") + " " + _quien, key="cot_job_open_" + str(cid)):
            from core import home_ui
            st.session_state["_job_open"] = comp["proyecto_id"]          # su ficha, en Projects → Jobs
            home_ui.navegar("proyectos", "🧰 Trabajos")
        return
    if st.button(":material/folder: " + t("Open") + " " + comp["proyecto"], key="cot_prj_open_" + str(cid)):
        from core import home_ui
        st.session_state["_prjsel_pending"] = comp["proyecto_id"]
        st.session_state["_admin_open_proj"] = comp["proyecto_id"]
        home_ui.navegar("proyectos", "📊 Proyectos")
