"""
UI de la pestaña de corte de rieles.
"""
import re

import streamlit as st

from core.i18n import t, d
import pandas as pd

from core.rail_cut import (extract_lf, compute_case1, compute_case2,
                           rail_cut_svg)
from core.tool_pdf import tool_pdf
from core.tool_save_ui import render_guardar
from core import tool_save_ui
from core import ascensores
from core import plan_store
from core import plan_ui
from core import estado_vivo
from core import tabla
from core.num import cota, finito, medida, num   # v762 · cota: A4, finito: A5 · v753 · una celda vacía (NaN) cuenta como 0
from core import glosario                # v753 · el (?) de cada sigla, de UN sitio (tracker #34/#37/#39/#44)
from core import incrustar
from core import clock
from core import theme as T
from core.num import nombre_archivo as _archivo


def _result_matrix(labels, per_elev_values, n):
    """DataFrame: filas = labels, columnas = Elevador 1..n. v763 · cada celda, el TEXTO de `cota(v, 1)` (al menos un
    decimal y hasta dos, los que tenga, A4): a 1 decimal, LFKK 1200.25 daba un corte «.3» (ver `tabla.mm1`)."""
    cols = {f"{d('Lift')} {i+1}": [cota(per_elev_values[i][lab], 1) for lab in labels]
            for i in range(n)}
    return pd.DataFrame(cols, index=labels)


# v753 · Las siglas de cada PDF → su tabla «Abbreviations» (`tool_pdf`, del glosario)
SIGLAS_PDF_1 = ["LFKK", "LFGK", "A", "L", "RC", "RCW", "CutRC", "CutRCW"]
SIGLAS_PDF_2 = ["LFKK", "LFGK", "RZ", "RO", "RF", "RB", "CutRZ", "CutRO", "CutRF", "CutRB"]


# v776 · HER-04: cómo se LLAMA cada resultado del caso 2 (la clave `CutRZ` se queda: es el dato guardado)
_LARGO = {"CutRZ": "RZ → length", "CutRO": "RO → length", "CutRF": "RF → length", "CutRB": "RB → length"}


def _cfg_mm(n, nombres=None):
    """v597 · Las columnas de cortes («Lift 1»…) con UN decimal, como el resumen guardado y el
    PDF (sin formato la tabla quitaba el «.0»: «650» junto a «650.5»). Con su etiqueta (v579).
    v763 · y hasta dos, los que tenga: las celdas vienen de `_result_matrix` como texto de `cota`.
    v753 · la etiqueta es el nombre del plano si lo da («Lift 1B.2»); la CLAVE de la columna no cambia."""
    return tabla.cfg(extra={f"{d('Lift')} {i+1}": tabla.mm1(plan_ui.nombre_ascensor(nombres, i))
                            for i in range(n)})


def _lect(v):
    """v730 · Una lectura de la matriz del caso 2: `None` si la celda está VACÍA (None, NaN o «») o no es un número,
    si no el número. ⚠️ B17 de Codex: la matriz nacía en 0 y un cero sin teclear pasaba por medida; ahora nace vacía
    y un 0 TECLEADO vale (la junta justo en el FFL). La celda es TEXTO (ver `_celda`): «200», «12,5», «».
    `float(x or 0)` no sirve: un NaN es verdadero y un None se vuelve 0."""
    if v is None:
        return None
    if isinstance(v, str):
        # ⚠️ v776 · HER-05: «1,250» es 1250 (el separador de miles de aquí) y «12,5» es 12.5: la regla de `num`. Era siempre un
        # decimal: 1,25 mm, y el corte salía con 1249 mm de error sin un aviso
        v = v.strip()
        if not v or not _NUMERO.fullmatch(v):
            return None
        v = num(v, None)
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    # ⚠️ v762 · A5 (Codex AQ22/AQ23/AQL04): «1e309» o «inf» se leían como infinito y el corte salía «−inf» en la
    # tabla y en el PDF. Un número que no es finito no es una lectura (`_no_es_numero` lo dice al calcular).
    return f if finito(f) else None


_NUMERO = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)?(?:[.,]\d+)?")


def _corte_de_mas(res, e, tr=t) -> str:
    """v762 · A11 (Codex AZ17) · Un corte (o lo que falta) más largo que el tramo más largo de la pila no se hace en
    el 1er riel: o L o el número de rieles está mal. El aviso (`tr` = `t` en pantalla, `d` en el PDF), o «»."""
    _largo = 5000 if int(e.get("n5000") or 0) > 0 else 2500
    _mal = [(i, x) for i, x in enumerate(res.get("elevadores") or [])
            if max(abs(float(x.get("CutRC") or 0)), abs(float(x.get("CutRCW") or 0))) > _largo]
    if not _mal:
        return ""
    _noms = e.get("nombres")
    return tr("The cut on {x} is longer than a whole {r} mm rail: check L and the number of rails.",
              x=", ".join(plan_ui.nombre_ascensor(_noms, i, tr) for i, _ in _mal), r=_largo)


def _no_es_numero(v) -> bool:
    """v762 · A5 · La celda tiene ALGO escrito y no es un número finito («abc», «inf», «1e309»): se dice como tal,
    no como «Fill in» (está llena)."""
    return _lect(v) is None and not (v is None or (isinstance(v, float) and v != v) or str(v).strip() == "")


def _celda(v) -> str:
    """v730 · Una lectura como TEXTO de la celda: «» si está vacía, «200» / «12.5» si no.
    ⚠️ La matriz va en TEXTO, no en una columna de números: Streamlit (1.67, medido en una mini-app) pinta una celda
    numérica vacía como «None» en gris —la regla de v486, `tabla.celda`—; una cadena vacía en una columna sin tipar sale
    en blanco, y lo tecleado vuelve como cadena («0», «12.5») o «» al borrarlo."""
    f = _lect(v)
    return "" if f is None else ("%.3f" % f).rstrip("0").rstrip(".")


def _firma(*vals) -> tuple:
    """v593 · Las ENTRADAS de un cálculo, para saber si lo de pantalla sigue valiendo.
    v730 · Una celda vacía no firma como 0 (vaciar un 0 ya calculado deja el resultado viejo)."""
    out = []
    for v in vals:
        if isinstance(v, (list, tuple)):
            out.append(tuple("—" if _lect(x) is None else round(_lect(x), 3) for x in v))
        elif isinstance(v, (int, float)):
            out.append(round(float(v), 3))
        else:
            out.append(str(v))
    return tuple(out)


def _cifras(items, pre):
    """v593 · Las cifras del resultado, ACTIVAS (eran HTML): cada una lleva al diagrama.

    v625 · Y son el comienzo del resultado: el botón de calcular baja hasta aquí."""
    from core import projects_ui as _PU
    st.markdown(T.por_fila(f"cpx_{pre}_kpis", len(items)), unsafe_allow_html=True)
    with st.container(key="cpx_rc_res"):
        _PU._bajar_a("cpx_rc_res", "_bajar_cpx_rc_res", bloque="start")
        with st.container(key=f"cpx_{pre}_kpis"):
            for _col, (_s, _l, _v) in zip(st.columns(len(items)), items):
                if _col.button(f"{_l}\n\n{_v}", key=f"cpxkpi_{pre}_{_s}", width="stretch",
                               help=t("See it on the diagram")):
                    st.session_state["_bajar_cpx_rc_dibujo"] = True
                    st.rerun()


def _titulo_diagrama():
    """v593 · El destino de las cifras: el bloque envuelve el TÍTULO del diagrama."""
    from core import projects_ui as _PU
    with st.container(key="cpx_rc_dibujo"):
        _PU._bajar_a("cpx_rc_dibujo", "_bajar_cpx_rc_dibujo", bloque="start")
        st.subheader(t(":material/architecture: Cutting diagram"))


def _aviso_viejo():
    st.warning(t(":material/warning: You changed data since the last calculation. What is below "
                 "belongs to the previous one — press **Calculate cuts** to update it."))


def render_rail_cut_tab():
    st.markdown(t("### :material/content_cut: Rail cutting"))
    st.caption(t("Works out the rail cut for each lift in the shaft. LFKK and LFGK come from the project drawing; if it is missing, they are entered by hand."))

    # ── 1. PDF → LFKK / LFGK ────────────────────────────────
    # ── Proyecto: de aquí salen los datos del plano ya leídos ──
    # El admin elige el proyecto; al campo le sale del clock-in. Si el proyecto
    # tiene su plano cargado, los valores se rellenan solos y NO hace falta
    # volver a subir el PDF (antes cada herramienta lo reparseaba, 30-70 s).
    # Reabrir un calculo guardado: escribe claves de widget, asi que
    # va ANTES de instanciar ninguno (regla v111).
    _reab = tool_save_ui.aplicar_restauracion("rieles")
    if _reab:
        st.info(t(":material/replay: Reopened calculation **{x}**. Adjust whatever you need and "
                  "calculate again.", x=_reab))

    _prj, _plano = plan_ui.selector_proyecto("rc", usa=["lfkk", "lfgk"])     # v752 · solo lo suyo
    _pr = str((_prj or {}).get("Name", "") or "")     # v180: al diagrama y al PDF
    _lifts = plan_ui.ascensores(_prj, _plano, "rc_n", reabierto=bool(_reab))      # v753 · #36/#40: LIFT NUMBER (S)
    if _plano:
        _mapa = {"lfkk": "rc_lfkk", "lfgk": "rc_lfgk"}
        plan_ui.aplicar(_plano, _mapa, a_mano=("rc_pdf_name", _prj))
        plan_ui.procedencia(_plano, _mapa, _prj, "rc", "rc_pdf_name")        # v593 · fijo; v776 · y mirando el campo (HER-03)

    st.markdown(t("**1. Drawing parameters (LFKK, LFGK)**"))
    # Plan B, plegado: desde v137 el plano vive en el PROYECTO y sus valores
    # se rellenan arriba. Esto sigue haciendo falta para un proyecto creado
    # sin plano, o para calcular sin proyecto asignado.
    # v751 · #38 del tracker: solo si hace falta (sin obra, sin plano, o un plano que no trae LFKK y LFGK)
    _et_plano = plan_ui.etiqueta_otro_plano(_prj, _plano, ["lfkk", "lfgk"])
    if _et_plano:
      with st.expander(_et_plano, icon=":material/description:", key="exp_rail_plano"):
        st.caption(t("LFKK and LFGK will be read from this PDF. Normally they already come from the project drawing."))
        pdf = plan_store.selector(t("Drawing PDF (for LFKK / LFGK)"), "rc_pdf")   # v595 · por `t()`
        _lifts = plan_ui.ascensores_pdf(pdf, "rc_n", _lifts, reabierto=bool(_reab))     # v754 · también a mano
        _hf = plan_store.huella(pdf)          # v761 · A2: por el CONTENIDO (una revisión con el mismo nombre)
        if pdf is not None and _hf != st.session_state.get("rc_pdf_name"):
            with st.spinner(t("Reading LFKK / LFGK from the PDF...")):
                lf = extract_lf(pdf)
            # v761 · A3 (Codex AE10/AEL04): un plano sin LFGK conservaba el LFGK del anterior
            _habia = bool(st.session_state.get("rc_pdf_name")) or bool((_plano or {}).get("lfkk")
                                                                         or (_plano or {}).get("lfgk"))
            st.session_state["rc_pdf_name"] = _hf
            plan_ui.marcar_a_mano("rc_pdf_name", _prj)            # v775 · SUR-04
            if lf.get("LFKK") is not None:
                st.session_state["rc_lfkk"] = float(lf["LFKK"])
            if lf.get("LFGK") is not None:
                st.session_state["rc_lfgk"] = float(lf["LFGK"])
            plan_store.soltar(["rc_lfkk", "rc_lfgk"],
                              [k for k, x in (("rc_lfkk", "LFKK"), ("rc_lfgk", "LFGK")) if lf.get(x) is not None],
                              _habia)
            # ⚠️ v597 · «no encontrado» es un AVISO, no un éxito: salía en verde «Found in the PDF:
            # none.» (visto en producción); y si falta una de las dos, se dice cuál.
            found = [f"{k}={cota(lf[k])}" for k in ("LFKK", "LFGK") if lf.get(k) is not None]
            _falta = [k for k in ("LFKK", "LFGK") if lf.get(k) is None]
            if not found:
                st.warning(t("LFKK and LFGK were not found in the drawing. Enter them by hand."))
            elif _falta:
                st.warning(t("From the drawing: **{x} mm**. {y} was not found: enter it by hand.",
                             x=", ".join(found), y=_falta[0]))
            else:
                st.success(t("From the drawing: **{x} mm**. Check or complete below.",
                             x=", ".join(found)))

    c1, c2 = st.columns(2)
    lfkk = c1.number_input(t("LFKK (mm)"), value=float(st.session_state.get("rc_lfkk", 0.0)),
                           step=0.5, key="rc_lfkk", help=glosario.ayuda("LFKK"))
    lfgk = c2.number_input(t("LFGK (mm)"), value=float(st.session_state.get("rc_lfgk", 0.0)),
                           step=0.5, key="rc_lfgk", help=glosario.ayuda("LFGK"))

    # ── 2. Nº de elevadores ─────────────────────────────────
    st.markdown(t("**2. Lifts in the shaft**"))
    n = int(st.number_input(t("How many lifts are there in the shaft?"), min_value=1, max_value=12,
                            step=1, value=int(st.session_state.get("rc_n", 1)), key="rc_n"))
    plan_ui.pie_ascensores(st, _lifts, n)
    _filas_n = [plan_ui.nombre_ascensor(_lifts, i) for i in range(n)]     # v753 · el nombre del plano, o «Lift N»

    # ── 3. Caso ─────────────────────────────────────────────
    st.markdown(t("**3. Cutting case**"))
    # ⚠️ La opción se guarda en una CONSTANTE y la rama compara contra ella. Antes el
    # texto estaba escrito dos veces —en el radio y en el `startswith`— y al traducir
    # solo el del radio (v441) la rama del Caso 1 quedó MUERTA: la herramienta caía
    # siempre al Caso 2, sin dar ningún error. Con la constante no pueden divergir.
    _C1 = "Case 1 — first installed (the bottom one)"
    _C2 = "Case 2 — last installed (the top one)"
    # ⚠️ v776 · HER-04, decidido por el usuario (23/12): el número del caso 2 es LA MEDIDA QUE DEBE QUEDAR en el riel de arriba, no lo
    # que se le quita (para eso haría falta saber si es de 2500 o de 5000). Decía «the cut (mm) goes on the TOP rail»: quien le
    # quitara 1050 a uno de 2500 lo dejaba 400 mm largo. Y en negativo, el penúltimo YA pasa del final: sobra, no falta.
    caso = st.radio(t("Which rail is cut?"), [_C1, _C2], key="rc_caso", format_func=t)

    st.markdown("---")
    _hoy = clock.today().strftime("%Y-%m-%d")

    # ════════════════════════════════════════════════════════
    # CASO 1
    # ════════════════════════════════════════════════════════
    if caso == _C1:
        st.markdown(t("**Case 1 — data**"))
        d1, d2 = st.columns(2)
        n2500 = int(d1.number_input(t("No. of 2500 mm rails"), min_value=0, step=1, help=glosario.ayuda("A"),
                                    value=int(st.session_state.get("rc_n2500", 0)), key="rc_n2500"))
        n5000 = int(d2.number_input(t("No. of 5000 mm rails"), min_value=0, step=1, help=glosario.ayuda("A"),
                                    value=int(st.session_state.get("rc_n5000", 0)), key="rc_n5000"))
        A = n2500 * 2500 + n5000 * 5000
        st.caption(f"A = {n2500}×2500 + {n5000}×5000 = **{cota(A)} mm**")

        st.markdown(t("**L for each lift** (FFL of the top floor → bottom of the shaft):"))
        base = st.session_state.get("rc_L_df")
        if base is None or len(base) != n or (list(base["Elevador"]) if "Elevador" in base else []) != _filas_n:
            # ⚠️ v593 · Cambiar el nº de ascensores CONSERVA lo tecleado (antes la tabla nacía
            # entera en 0) y estrena la tabla editable (v542: si no, Streamlit reaplica lo
            # tecleado en la tabla anterior sobre la nueva forma).
            _prev = [medida(x) for x in (list(base["L (mm)"]) if base is not None else [])]
            # ⚠️ v771 · HER-01: por el NOMBRE del ascensor. «Lift 1A · Lift 1B» → «Lift 1B · Lift 1A» dejaba las L en su fila:
            # el corte de 1A salía −600 en vez de +700, con ese nombre en el PDF y sin avisar
            _hubo = bool(_prev)
            _prev, st.session_state["_rc_L_confirmar"] = ascensores.por_ascensor(
                [str(x) for x in base["Elevador"]] if base is not None and "Elevador" in base else [], _prev, _filas_n)
            # v534 · El rótulo de cada fila salía en español («Elevador 1») en una pantalla
            # en inglés. Es solo lo que se LEE: la columna sigue llamándose igual.
            # v782 · B24 (AZ15 de Codex): bajar a 1 ascensor y volver a 3 perdía las longitudes: la de un ascensor que sale de la
            # tabla se guarda con su nombre (en la misma tabla recordada, que la obra nueva olvida) y vuelve con él
            _fuera = dict(getattr(st.session_state.get("rc_L_df"), "attrs", {}).get("fuera") or {})
            if base is not None and "Elevador" in base:
                _fuera.update({str(e): medida(x) for e, x in zip(base["Elevador"], base["L (mm)"])
                               if str(e) not in _filas_n and medida(x)})
            _prev = [x or medida(_fuera.pop(f, 0.0)) for f, x in zip(_filas_n, _prev)]
            base = pd.DataFrame({"Elevador": _filas_n,
                                 "L (mm)": _prev})
            base.attrs["fuera"] = _fuera
            if _hubo:
                estado_vivo.tabla_nueva("rc")
        _pide = plan_ui.sin_confirmar("_rc_L_confirmar", "rc_L_ok")
        L_edit = st.data_editor(base, width="stretch", hide_index=True,
                                num_rows="fixed", disabled=["Elevador"],
                                # v540 · Clave con generación: al cambiar de obra, tabla nueva.
                                key=estado_vivo.clave_tabla("rc", "rc_L_editor"),
                                column_config=tabla.cfg(extra={"L (mm)": st.column_config.Column(
                                    "L (mm)", help=glosario.ayuda("L"))}))
        st.session_state["rc_L_df"] = L_edit
        L_list = [medida(x) for x in L_edit["L (mm)"].tolist()]
        _ahora = _firma(1, lfkk, lfgk, n, n2500, n5000, L_list)

        # El boton SOLO computa: antes todo el resultado colgaba de aqui y se
        # perdia con cualquier interaccion (bug estructural de v110).
        if st.button(t(":material/content_cut: Calculate cuts (Case 1)"), type="primary",
                     width="stretch", key="rc_calc1"):
            # ⚠️ v593 · Sin datos no se calcula: con todo en 0 daba «A 0 mm» y unos cortes sin
            # sentido, y ofrecía el PDF y guardarlo (visto en producción).
            _faltan = []
            if lfkk <= 0 or lfgk <= 0:
                _faltan.append(t("LFKK and LFGK (from the drawing, or by hand)"))
            if A <= 0:
                _faltan.append(t("how many 2500 and 5000 mm rails are installed (A = 0)"))
            if _pide:
                _faltan.append(t("confirm that each value is on its lift (above the table)"))
            _sin_l = [i for i, x in enumerate(L_list) if x <= 0]
            if _sin_l and _lifts:               # v753 · con los nombres del plano: «L for Lift 1B.2»
                _faltan.append(t("L for {x}", x=", ".join(_filas_n[i] for i in _sin_l)))
            elif _sin_l:
                _faltan.append(t("L for lift {x}", x=", ".join(str(i + 1) for i in _sin_l)))
            # ⚠️ v762 · A11 (Codex AZ17): una L de 9.2 (metros) daba cortes de −7 000 mm con el PDF ofrecido. L va del
            # FFL de arriba al fondo del foso: por debajo de 1000 mm es una L en metros.
            _en_m = [i for i, x in enumerate(L_list) if 0 < x < 1000]
            if _en_m:
                _faltan.append(t("L in mm, not in metres, for {x} ({v} mm is {m} m)",
                                 x=", ".join(_filas_n[i] for i in _en_m), v=cota(L_list[_en_m[0]]),
                                 m=f"{L_list[_en_m[0]] / 1000:.3f}"))
            if _faltan:
                st.session_state.pop("rc_res", None)
                st.warning(t(":material/edit: Fill in before calculating: {x}.", x="; ".join(_faltan)))
            else:
                st.session_state["rc_res"] = {
                    "caso": 1, "res": compute_case1(lfkk, lfgk, n2500, n5000, L_list),
                    "n2500": int(n2500), "n5000": int(n5000), "n": int(n), "nombres": list(_lifts),
                    "lfkk": float(lfkk), "lfgk": float(lfgk), "firma": _ahora}
                st.session_state["_bajar_cpx_rc_res"] = True  # v625 · al resultado, solo si lo hay

        _e = st.session_state.get("rc_res")
        if _e and _e.get("caso") == 1:
            res = _e["res"]
            # ⚠️ v593 · Lo de abajo es del ÚLTIMO cálculo: si un dato cambió, se dice — y no se
            # descarga ni se guarda. Y sus cifras y el PDF llevan LFKK/LFGK DEL CÁLCULO (antes
            # los de ahora: «LFKK 1150» junto a unos cortes hechos con 0, visto en producción).
            _vig = _e.get("firma") == _ahora and list(_e.get("nombres") or []) == list(_lifts)      # v771 · y los mismos ascensores
            if not _vig:
                _aviso_viejo()
            _lk, _lg = _e.get("lfkk", lfkk), _e.get("lfgk", lfgk)
            _cifras([("a", t("A (stack installed)"), f"{cota(res['A'])} mm"),
                     ("lfkk", t("LFKK"), cota(_lk)), ("lfgk", t("LFGK"), cota(_lg)),
                     ("n", t("Lifts"), str(_e["n"]))], "rc")
            mat = _result_matrix(["CutRC", "CutRCW"], res["elevadores"], _e["n"])
            st.subheader(t("Result — cuts (mm)"))
            st.dataframe(mat, width="stretch", column_config=_cfg_mm(_e["n"], _e.get("nombres")))
            # v593 · el signo, dicho junto a la tabla (solo lo decía la leyenda del diagrama)
            st.caption(t("The cut goes on the 1st rail (the bottom one, first installed). "
                         "**Negative = trim** that much off it · **positive = it falls short**: "
                         "add that much. Same signed value as the diagram."))
            _aviso_largo = _corte_de_mas(res, _e, d)          # el del PDF; en pantalla, con `t`
            if _aviso_largo:
                st.warning(":material/warning: " + _corte_de_mas(res, _e))
            with st.expander(t("Detail (RC, RCW)")):
                det = _result_matrix(["RC", "RCW"], res["elevadores"], _e["n"])
                st.dataframe(det, width="stretch", column_config=_cfg_mm(_e["n"], _e.get("nombres")))

            svg = rail_cut_svg(res, caso=1, n2500=_e["n2500"], n5000=_e["n5000"], proyecto=_pr,
                               nombres=_e.get("nombres"))
            _titulo_diagrama()
            incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                + svg + '</body></html>', 390)

            # v763 · el texto de `cota(v, 1)`, como la tabla de la pantalla (era `round(…, 1)`: perdía la centésima)
            _filas = [{d("Lift"): plan_ui.fila_ascensor(_e.get("nombres"), i, d), "L (mm)": cota(x["L"], 1),
                       "RC (mm)": cota(x["RC"], 1), "CutRC (mm)": cota(x["CutRC"], 1),
                       "RCW (mm)": cota(x["RCW"], 1), "CutRCW (mm)": cota(x["CutRCW"], 1)}
                      for i, x in enumerate(res["elevadores"])]
            _hacer = lambda pr: tool_pdf(                                       # noqa: E731  v776 · HER-12
                d("Rail cutting — Case 1"),
                meta={d("Project"): pr or "—",
                      d("A (installed stack)"): f"{cota(res['A'])} mm",
                      d("Make-up"): f"{_e['n2500']}×2500 + {_e['n5000']}×5000",
                      "LFKK / LFGK": f"{cota(_lk)} / {cota(_lg)} mm"},
                svgs=[rail_cut_svg(res, caso=1, n2500=_e["n2500"], n5000=_e["n5000"], proyecto=pr, nombres=_e.get("nombres"))],
                tablas=[(d("Cuts per lift"), _filas)],
                notas=([d("WARNING: {x}", x=_aviso_largo)] if _aviso_largo else []) + [
                       d("Case 1: the rail to cut is the first one installed (at the bottom). "
                         "CutRC = RC − A, CutRCW = RCW − A."),
                       d("Negative = trim that much off the 1st rail; positive = it falls short: "
                         "add that much.")],
                siglas=SIGLAS_PDF_1)                     # v753 · la tabla «Abbreviations», del glosario
            _pdf = _hacer(_pr)
            render_guardar(herramienta="rieles", titulo_pdf=d("rail cutting"),
                           pdf_bytes=_pdf, rehacer=_hacer,
                           # v593 · en inglés (decía «Caso 1 · … E1: …»). ⚠️ v597 · con el
                           # decimal de la tabla: redondeaba a entero y un corte de 650.5 se
                           # guardaba como «650» (redondeo al par) con «650.5» en pantalla
                           # ⚠️ v762 · A11 (Codex AZL05): con la composición de A (decía solo «A 12500»)
                           resumen=d("Case 1 · A {a} ({m}) · {x}", a=cota(res['A']),
                                     m=f"{_e['n2500']}×2500 + {_e['n5000']}×5000", x=", ".join(
                               d("{l}: {c}/{w}", l=plan_ui.nombre_ascensor(_e.get("nombres"), i, d),
                                 c=cota(x['CutRC'], 1), w=cota(x['CutRCW'], 1))
                               for i, x in enumerate(res["elevadores"]))),
                           datos=dict(res, n2500=_e["n2500"], n5000=_e["n5000"]),   # v762 · AZL05
                           nombre_archivo=f"Rail_cutting_case1_{_archivo(_pr, 'shaft')}_{_hoy}.pdf",
                           key="rc1", obra_id=str((_prj or {}).get("ID", "")),   # v592
                           vigente=_vig)                                         # v593

    # ════════════════════════════════════════════════════════
    # CASO 2
    # ════════════════════════════════════════════════════════
    else:
        st.markdown(t("**Case 2 — sub-case**"))
        # ⚠️ v593 · Constantes, como el caso (ver arriba): la rama se decidía con
        # `sub.startswith("Above")` sobre el TEXTO — la trampa que dejó muerto el Caso 1 en v441.
        _S1 = "Above the FFL (subtract)"
        _S2 = "Below the FFL (add)"
        sub = st.radio(t("The second-to-last rail is…"), [_S1, _S2], key="rc_sub", format_func=t)
        subcaso = "encima" if sub == _S1 else "debajo"      # código del motor (`compute_case2`)

        st.markdown(t("**Input matrix** (fill in RZ, RO, RF, RB for each lift):"))
        st.caption(t("RZ, RO = car rails · RF, RB = counterweight rails · in mm, measured on site."))
        rieles = ["RZ", "RO", "RF", "RB"]
        base = st.session_state.get("rc_in_df")
        cols_expected = ["Riel"] + [f"Elevador {i+1}" for i in range(n)]
        _nom_in = list(st.session_state.get("_rc_in_nombres") or []) if base is not None else []
        if base is None or list(base.columns) != cols_expected or (_nom_in and _nom_in != _filas_n):
            # ⚠️ v593 · Las columnas que ya había CONSERVAN lo tecleado (antes, todo a 0).
            # ⚠️ v730 · B17 de Codex: nacen VACÍAS («», en texto: ver `_celda`), no en 0: «RZ 0» sin teclear calculaba
            # un corte como si se hubiera medido. Lo conservado guarda también el vacío.
            _prev = [[_celda(x) for x in base[c]] for c in base.columns if c != "Riel"] if base is not None else []
            _hubo = bool(_prev)
            # ⚠️ v771 · HER-01: cada columna, con el NOMBRE de su ascensor (la clave de la columna es su puesto)
            _prev, st.session_state["_rc_in_confirmar"] = ascensores.por_ascensor(
                _nom_in, _prev, _filas_n, vacio=[""] * 4, medido=lambda v: any(str(x).strip() for x in v))
            base = pd.DataFrame({"Riel": rieles, **{f"Elevador {i+1}": _prev[i] for i in range(n)}})
            if _hubo:
                estado_vivo.tabla_nueva("rc")
        st.session_state["_rc_in_nombres"] = list(_filas_n)
        _pide = plan_ui.sin_confirmar("_rc_in_confirmar", "rc_in_ok")
        # v534 · «Elevador N» es la CLAVE de la columna (se lee de vuelta al calcular y
        # vive en la sesión): se le cambia la etiqueta, no el nombre (v450).
        in_edit = st.data_editor(base, width="stretch", hide_index=True,
                                 num_rows="fixed", disabled=["Riel"],
                                 key=estado_vivo.clave_tabla("rc", "rc_in_editor"),
                                 column_config=tabla.cfg(extra={
                                     # v753 · el (?) de RZ, RO, RF y RB (las filas), del glosario
                                     "Riel": st.column_config.Column(
                                         t("Rail"), help=glosario.ayuda_varias(("RZ", "RO", "RF", "RB"))),
                                     **{f"Elevador {i+1}": tabla.derecha(_filas_n[i])     # v753 · el nombre del plano
                                        for i in range(n)}}))
        st.session_state["rc_in_df"] = in_edit
        st.caption(t("An empty cell has not been measured yet; type 0 only if the reading really is 0."))
        rows = []
        for i in range(n):
            col = in_edit[f"Elevador {i+1}"].tolist()
            rows.append({"RZ": col[0], "RO": col[1], "RF": col[2], "RB": col[3]})
        _ahora = _firma(2, lfkk, lfgk, n, subcaso,
                        [r[k] for r in rows for k in ("RZ", "RO", "RF", "RB")])

        if st.button(t(":material/content_cut: Calculate cuts (Case 2)"), type="primary",
                     width="stretch", key="rc_calc2"):
            # ⚠️ v593 · Sin datos no se calcula (todo en 0 daba los LF a pelo, 1150 y 980).
            # ⚠️ v730 · B17 de Codex: tampoco con UNA celda vacía (antes solo se paraba si las cuatro eran 0, y con
            # RO y RB tecleados calculaba RZ y RF con su 0 de partida). Se dice cuáles faltan, ascensor por ascensor.
            _faltan = []
            if lfkk <= 0 or lfgk <= 0:
                _faltan.append(t("LFKK and LFGK (from the drawing, or by hand)"))
            if _pide:
                _faltan.append(t("confirm that each value is on its lift (above the table)"))
            _R4 = ("RZ", "RO", "RF", "RB")
            _sin = [[k for k in _R4 if _lect(r[k]) is None] for r in rows]
            # v593 sigue: las CUATRO en 0 tampoco son una medida (las cuatro juntas justo en el FFL no pasa)
            _sin = [s if (s or any(_lect(r[k]) for k in _R4)) else list(_R4) for s, r in zip(_sin, rows)]
            _vacios = [i for i, s in enumerate(_sin) if len(s) == 4]
            if _vacios and _lifts:              # v753 · con los nombres del plano
                _faltan.append(t("RZ, RO, RF and RB for {x}", x=", ".join(_filas_n[i] for i in _vacios)))
            elif _vacios:
                _faltan.append(t("RZ, RO, RF and RB for lift {x}", x=", ".join(str(i + 1) for i in _vacios)))
            for i, s in enumerate(_sin):
                if 0 < len(s) < 4 and _lifts:
                    _faltan.append(t("{r} for {x}", r=", ".join(s), x=_filas_n[i]))
                elif 0 < len(s) < 4:
                    _faltan.append(t("{r} for lift {x}", r=", ".join(s), x=str(i + 1)))
            # ⚠️ v762 · A5 (Codex AQ22/AQ23): lo ESCRITO que no es un número finito («inf», «1e309», «abc») se dice como
            # tal, celda por celda, y no se calcula (salía «−inf» en la tabla y en el PDF)
            _malas = [(i, k) for i, r in enumerate(rows) for k in _R4 if _no_es_numero(r[k])]
            if _malas:
                st.session_state.pop("rc_res", None)
                st.error(t(":material/error: Not a number: {x}. Type the reading in mm.", x="; ".join(
                    t("{r} of {x}", r=k, x=_filas_n[i] if _lifts else t("lift {n}", n=i + 1)) for i, k in _malas)))
            elif _faltan:
                st.session_state.pop("rc_res", None)
                st.warning(t(":material/edit: Fill in before calculating: {x}.", x="; ".join(_faltan)))
            else:
                st.session_state["rc_res"] = {
                    "caso": 2, "res": compute_case2(lfkk, lfgk, [{k: _lect(r[k]) for k in _R4} for r in rows], subcaso),
                    "lecturas": [{k: _lect(r[k]) for k in _R4} for r in rows],
                    "subcaso": subcaso, "sub": sub, "n": int(n), "nombres": list(_lifts),
                    "lfkk": float(lfkk), "lfgk": float(lfgk), "firma": _ahora}
                st.session_state["_bajar_cpx_rc_res"] = True  # v625 · al resultado, solo si lo hay

        _e = st.session_state.get("rc_res")
        if _e and _e.get("caso") == 2:
            res = _e["res"]
            _vig = _e.get("firma") == _ahora and list(_e.get("nombres") or []) == list(_lifts)      # v771 · y los mismos ascensores
            if not _vig:
                _aviso_viejo()
            _lk, _lg = _e.get("lfkk", lfkk), _e.get("lfgk", lfgk)
            _lecturas = _e.get("lecturas") or []
            signo = "LFKK/LFGK − R" if _e["subcaso"] == "encima" else "LFKK/LFGK + R"
            _cifras([("f", t("Formula"), signo), ("lfkk", t("LFKK"), cota(_lk)),
                     ("lfgk", t("LFGK"), cota(_lg)), ("n", t("Lifts"), str(_e["n"]))], "rc2")
            _sub_txt = t(_S1) if _e["subcaso"] == "encima" else t(_S2)
            st.caption(t("Sub-case: {x}", x=_sub_txt))
            mat = _result_matrix(["CutRZ", "CutRO", "CutRF", "CutRB"], res, _e["n"])
            mat.index = [_LARGO[k] for k in mat.index]
            st.subheader(t("Result — length the top rail must have (mm)"))
            st.dataframe(mat, width="stretch", column_config=_cfg_mm(_e["n"], _e.get("nombres")))
            st.caption(t("**Cut the top rail of each line TO this length**: it is what must be LEFT, not what to take off. Car RZ, "
                         "RO · counterweight RF, RB."))
            # ⚠️ v682 · H14 del ciclo 4: «CutRF Lift 2 = −290» salía sin una palabra (y así se guardaba, CAL-0019). v776: en el
            # Caso 2 un negativo es que el PENÚLTIMO ya pasa del final de diseño (decía que el de arriba se quedaba corto).
            _neg = [(i, k[3:], float(x.get(k) or 0)) for i, x in enumerate(res)        # v753 · i = el índice
                    for k in ("CutRZ", "CutRO", "CutRF", "CutRB") if float(x.get(k) or 0) < 0]
            if _neg:
                st.warning(t(":material/warning: A negative value means the second-to-last rail ALREADY passes the design end "
                             "by that much: no rail goes on top. Check the measurement on site, and the sub-case (above or "
                             "below the FFL): {x}.", x=", ".join(t("{i} {r} {v} mm", r=r, v=cota(v, 1),
                                                                   i=plan_ui.nombre_ascensor(_e.get("nombres"), i))
                                                                  for i, r, v in _neg)))

            svg = rail_cut_svg({"elevadores": res}, caso=2, proyecto=_pr, nombres=_e.get("nombres"))
            _titulo_diagrama()
            incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                + svg + '</body></html>', 330)

            _filas = [{d("Lift"): plan_ui.fila_ascensor(_e.get("nombres"), i, d),
                       # v776 · HER-05: con la lectura de obra al lado (el PDF llevaba solo el resultado)
                       **{q: v for k, r in (("CutRZ", "RZ"), ("CutRO", "RO"), ("CutRF", "RF"), ("CutRB", "RB"))
                          for q, v in ((r, cota(_lecturas[i].get(r) or 0) if i < len(_lecturas) else "—"),
                                       (_LARGO[k], cota(float(x.get(k) or 0), 1)))}}            # v763 · como la pantalla
                      for i, x in enumerate(res)]
            _sub_doc = d("above the FFL") if _e["subcaso"] == "encima" else d("below the FFL")
            _hacer = lambda pr: tool_pdf(                                       # noqa: E731  v776 · HER-12: el de la obra donde se guarda
                d("Rail cutting — Case 2"),
                meta={d("Project"): pr or "—", d("Sub-case"): _sub_doc, d("Formula"): signo,
                      "LFKK / LFGK": f"{cota(_lk)} / {cota(_lg)} mm"},
                svgs=[rail_cut_svg({"elevadores": res}, caso=2, proyecto=pr, nombres=_e.get("nombres"))],
                tablas=[(d("Length of the top rail, per lift (mm)"), _filas)],
                notas=[d("Case 2: the last rail installed (the top one) is cut TO the length given: it is what must be left, not "
                         "what to take off.")]
                + ([d("A negative value means the second-to-last rail already passes the design end by that much: no rail goes on "
                      "top. Check the measurement on site, and the sub-case (above or below the FFL).")] if _neg else []),
                siglas=SIGLAS_PDF_2)                     # v753 · la tabla «Abbreviations», del glosario
            _pdf = _hacer(_pr)
            render_guardar(herramienta="rieles", titulo_pdf=d("rail cutting"),
                           pdf_bytes=_pdf, rehacer=_hacer,
                           # v593 · en inglés y con su plural (decía «(encima) · 2 lift(s)»)
                           resumen=(d("Case 2 ({s}) · {n} lift", s=_sub_doc, n=len(res)) if len(res) == 1
                                    else d("Case 2 ({s}) · {n} lifts", s=_sub_doc, n=len(res)))
                           # v682 · H14: el aviso, también en lo guardado (lo lee el historial y el asistente)
                           + (d(" · CHECK: negative length on {x}", x=", ".join(
                               d("{i} {r}", i=plan_ui.nombre_ascensor(_e.get("nombres"), i, d), r=r)
                               for i, r, _v in _neg)) if _neg else ""),
                           # v776 · qué es el número: lo guardado antes decía «corte» (el historial y el asistente lo leen)
                           datos={"subcaso": _e["subcaso"], "elevadores": res, "es": "largo"},
                           nombre_archivo=f"Rail_cutting_case2_{_archivo(_pr, 'shaft')}_{_hoy}.pdf",
                           key="rc2", obra_id=str((_prj or {}).get("ID", "")),   # v592
                           vigente=_vig)                                         # v593
