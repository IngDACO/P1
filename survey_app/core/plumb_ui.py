"""
UI de la pestaña de líneas de plomada (Streamlit).
Herramienta independiente del survey.
"""
import streamlit as st

from core.i18n import t, d
import pandas as pd

from core.plumb import compute_plumb, plumb_table_doc, plumb_svg, plumb_iso_svg, plumb_detail_svg, plumb_card_svg, cierre_cuadra
from core import ascensores
from core import plan_store
from core import plan_ui
from core import estado_vivo
from core import ui_common as _ui
from core.tool_pdf import tool_pdf
from core.tool_save_ui import render_guardar
from core import tool_save_ui
from core import tabla
from core.num import cota, medida         # v762 · cota: A4 · v753 · una celda vacía (NaN) cuenta como 0
from core import glosario                # v753 · el (?) de cada sigla, de UN sitio (tracker #34/#37/#39/#44)
from core import incrustar
from core import flash
from core import clock
from core import theme as T
from core.num import nombre_archivo as _archivo


def _lado(s) -> str:
    """v592 · «L»/«R» de los textos, dichos con palabras (decía «towards the L side»)."""
    return d("left") if str(s) == "L" else d("right") if str(s) == "R" else str(s or "")


def _encaje_txt(disp) -> str:
    """Resumen accionable del encaje de un elevador (para la tabla, el PDF y lo guardado).

    ⚠️ v592 · Texto LIMPIO: llevaba `:orange[:material/warning:]`, que una tabla no interpreta —
    salía literal en pantalla, en el PDF y en el cálculo guardado (visto en producción). La
    fila que no cabe se marca en rojo en la tabla de pantalla. Y UN decimal, como los avisos
    (la tabla decía «6 mm» y el aviso «6.5 mm»; «83 > 81» frente a «82.7 > 81.0»).
    """
    if not disp:
        return d("no shift (BSR = BS)")
    if disp.get("centrado"):
        return d("centred · clearance {x} mm/side", x=cota(disp.get('holgura_lado', 0), 1))
    if disp.get("fuera_rango"):
        return d("DOES NOT FIT · Omega {a} > limit {b}", a=cota(disp.get('omega_sacrificio', 0), 1),
                 b=cota(disp.get('limit_ob', 0), 1))
    return _mover_txt(disp)


def _sentido(disp) -> str:
    """⚠️ v762 · A11 (Codex AJ31/AJ32/AJL08): hacia dónde se mueve el conjunto sale del SIGNO de `desp_conjunto`
    (X+ = derecha), no del lado Z. Cuando el lado Z no absorbe la mitad de la diferencia, el conjunto va hacia el
    OMEGA: con BSR 1930 y el Omega a la derecha, X pasó de 90 a 95 y el texto decía «left» — en obra, mover las
    plomadas al revés. «» si no se mueve (redondeado a la centésima, como se escribe)."""
    _x = round(float((disp or {}).get("desp_conjunto", 0) or 0), 2)
    return "R" if _x > 0 else "L" if _x < 0 else ""


def _mover_txt(disp) -> str:
    """v762 · «move X mm towards the left/right» por el signo; con 0, «no shift» (AJ27: «move 0.0 mm left»)."""
    _s = _sentido(disp)
    if not _s:
        return d("no shift (the assembly stays where it is)")
    return d("move {x} mm towards the {s}", x=cota(abs(disp.get('desp_conjunto', 0)), 1), s=_lado(_s))


def _firma(*vals) -> tuple:
    """v592 · Las ENTRADAS de un cálculo, para saber si lo de pantalla sigue valiendo."""
    out = []
    for v in vals:
        if isinstance(v, (list, tuple)):
            out.append(tuple(round(medida(x), 3) for x in v))
        elif isinstance(v, (int, float)):
            out.append(round(float(v), 3))
        else:
            out.append(str(v))
    return tuple(out)


# v753 · Las siglas del PDF de la plomada → su tabla «Abbreviations» (`tool_pdf`, del glosario)
SIGLAS_PDF = ["BKS", "RAIL", "TKSW", "LengthTemplate", "SF1", "SF2", "BS", "BSR", "DBP", "DBPW", "RW", "d1", "d2",
              "di", "dd"]


def _se_puede(bks, rail, tksw, lt, bs, bsr_list, nombres=(), sg=None, tg=None) -> bool:
    """⚠️ v594 · Sin datos no se calcula: con un BSR en 0 (un ascensor sin medir) la plomada
    calculaba igual y daba un replanteo sin sentido — como Rails (v593) y Buffers (v594). Si
    falta algo, lo dice, quita el resultado anterior y devuelve False."""
    _faltan = [x for x, v in (("BKS", bks), ("RAIL", rail), ("TKSW", tksw),
                              ("LengthTemplate", lt), ("BS", bs)) if medida(v) <= 0]
    _sin = [i for i, x in enumerate(bsr_list) if medida(x) <= 0]
    if _sin and nombres:                  # v753 · con los nombres del plano: «… on Lift 1B.2»
        _faltan.append(t("the BSR measured on {x}", x=", ".join(plan_ui.nombre_ascensor(nombres, i) for i in _sin)))
    elif _sin:
        _faltan.append(t("the BSR measured on lift {x}", x=", ".join(str(i + 1) for i in _sin)))
    # ⚠️ v776 · HER-06: con un hueco más estrecho que el plano (BSR < BS), cuánto puede ceder el lado Omega sale de SG − TG/2: sin
    # TG daba por bueno uno que no cabe (13,6 mm cortos, con la ficha «CHECK» en verde), y sin SG, «DOES NOT FIT» por 1 mm
    if sg is not None and medida(bs) > 0 and any(0 < medida(x) < medida(bs) for x in bsr_list):
        _sin2 = [x for x, v in (("SG", sg), ("TG", tg)) if medida(v) <= 0]
        if _sin2:
            _faltan.append(t("{x} (Fit data: a BSR is smaller than BS)", x=t(" and ").join(_sin2)))
        elif medida(sg) <= medida(tg) / 2:
            _faltan.append(t("SG or TG again (Fit data): SG has to be more than half of TG"))
    if st.session_state.get("_plb_bsr_confirmar"):
        # v761 · A3 (Codex AUL04): los ascensores cambiaron y su BSR no se pudo emparejar por el nombre: antes de
        # calcular, la persona confirma que cada BSR está en su ascensor (el aviso y el botón, encima de la tabla)
        st.session_state.pop("plb_res_multi", None)
        st.warning(t(":material/warning: Confirm first that each BSR is on its lift (above the table)."))
        return False
    if not _faltan:
        return True
    st.session_state.pop("plb_res_multi", None)
    st.warning(t(":material/edit: Fill in before calculating: {x}.", x=", ".join(_faltan)))
    return False


def _survey_guardado(prj) -> dict:
    """v682 · Los parámetros del Survey guardado en la obra (`ParamsJSON`), o {}."""
    import json
    try:
        d = json.loads(str((prj or {}).get("ParamsJSON") or "{}") or "{}")
    except Exception:
        return {}
    return d if isinstance(d, dict) else {}


def bsr_por_ascensor(nombres_antes, bsr_antes, nombres) -> tuple:
    """v761 · A3 (Codex AU10/AU11/AU12/AUL04) · Los BSR medidos, en la tabla de ascensores NUEVA. `(valores, confirmar)`.

    Iban por POSICIÓN de fila: un plano con los ascensores en otro orden les cambiaba el ancho (40 mm de más a uno y 40
    de menos al otro, y el PDF salía así). Ahora por el NOMBRE del ascensor: el que sigue, conserva el suyo; uno nuevo,
    0. Si ninguno se puede emparejar y había algo medido (los nombres cambiaron del todo: «Lift 1» → «Lift 1B.1»), se
    quedan por posición y `confirmar` = True: la pantalla lo pide antes de calcular. Sin nombres antes (la tabla nueva,
    o el BSR del Survey), por posición sin preguntar: no hay nada que emparejar."""
    return ascensores.por_ascensor(nombres_antes, [medida(x) for x in (bsr_antes or [])], nombres)      # v771 · compartida


def _rail_a_mano(plano, pid) -> bool:
    """v756 · ¿RAIL se teclea? Con el plano de la obra: si el catálogo no tiene su riel (y nadie puso la altura) o si
    la puso la oficina a mano (v754, D6). Con un PDF subido a mano para ESTA obra (o sin obra), lo que dio ese PDF.
    Sin plano ninguno, como los demás campos: «del plano»."""
    _m = bool(plano) and (not float((plano or {}).get("rail_altura") or 0) or bool((plano or {}).get("rail_mano")))
    _pdf = st.session_state.get("_plb_rail_mano_pdf")
    if _pdf and _pdf[0] == st.session_state.get("plb_pdf_name") and _pdf[1] == pid:
        _m = bool(_pdf[2])
    return _m


def render_plumb_tab():
    st.markdown(t("### :material/straighten: Plumb line calculation"))
    st.caption(t("One **template** for the shaft; the **BSR is measured per lift**. The values from the drawing fill themselves in; RAIL comes from the catalogue."))

    # ── Inicializar en 0 (BSR ya NO es global: se mide por elevador) ──
    _keys = ["plb_bks", "plb_rail", "plb_tksw", "plb_lt", "plb_sf1", "plb_sf2",
             "plb_bs", "plb_sg", "plb_tg"]
    for _k in _keys:
        st.session_state.setdefault(_k, 0.0)

    # Reabrir un calculo guardado: escribe claves de widget, va ANTES de crearlos (v111).
    _reab = tool_save_ui.aplicar_restauracion("plomada")
    if _reab:
        st.info(t(":material/replay: Reopened calculation **{x}**. Adjust whatever you need and "
                  "calculate again.", x=_reab))

    # ── Proyecto: el plano ya leído ──
    _prj, _plano = plan_ui.selector_proyecto("plb", usa=[f"params.{_c}" for _c in    # v752 · solo lo suyo
                                                          ("BKS", "TKSW", "SF1", "SF2", "BS", "SG", "TG")] + ["rail"])
    _pr_base = str((_prj or {}).get("Name", "") or "")     # v179: el proyecto SÍ se conoce
    # v751 · D1 del tracker: el lado del contrapeso del plano = el lado Omega, una vez por obra. Un cálculo reabierto
    # trae el suyo: no se pisa.
    _cw = (_plano or {}).get("cw_lado")
    _pid_plb = str((_prj or {}).get("ID", ""))
    _lifts = plan_ui.ascensores(_prj, _plano, "plb_n", reabierto=bool(_reab))    # v753 · #36/#40: LIFT NUMBER (S)
    if _prj and _cw in ("R", "L") and st.session_state.get("_plb_omega_obra") != _pid_plb:
        if not _reab:
            st.session_state["plb_omega"] = _cw
        st.session_state["_plb_omega_obra"] = _pid_plb
        st.session_state.pop("_plb_cw_pdf", None)        # el de un PDF subido antes a mano ya no es el que manda
    if _plano:
        _mapa = {"params.BKS": "plb_bks", "params.TKSW": "plb_tksw",
                 "params.SF1": "plb_sf1", "params.SF2": "plb_sf2",
                 "params.BS": "plb_bs", "params.SG": "plb_sg", "params.TG": "plb_tg",
                 "rail_altura": "plb_rail"}   # RAIL = altura del diente, del catálogo
        plan_ui.aplicar(_plano, _mapa, a_mano=("plb_pdf_name", _prj))
        # ⚠️ v592 · FIJO, como en el Survey (v591): «8 value(s) taken from the project drawing»
        # salía solo en la pasada que rellenaba y se iba al tocar cualquier otro campo.
        plan_ui.procedencia(_plano, _mapa, _prj, "plb", "plb_pdf_name", medidos=True)        # v776 · mirando cada campo (HER-03)

    # ⚠️ v682 · Lo que el Survey de la obra ya midió (la plantilla y el BSR) se pedía otra vez a mano: la Plomada de
    # PRJ-0045 salía con LengthTemplate 0 y el BSR a 0, con 600 y 1840 guardados (ciclo 4). Solo se rellena lo VACÍO.
    _sv_prj = _survey_guardado(_prj)
    if _sv_prj:
        if float(st.session_state.get("plb_lt") or 0) <= 0 and float(_sv_prj.get("LengthTemplate") or 0) > 0:
            st.session_state["plb_lt"] = float(_sv_prj["LengthTemplate"])
        _bdf = st.session_state.get("plb_bsr_df")
        if float(_sv_prj.get("BSR") or 0) > 0 and (_bdf is None
                                                   or not any(medida(x) for x in _bdf["BSR (mm)"])):
            # la tabla se rehace abajo, en su ÚNICO sitio (las filas «Lift N»), con este BSR de primero
            st.session_state["plb_bsr_df"] = None
            st.session_state["_plb_bsr_sv"] = float(_sv_prj["BSR"])
        if float(_sv_prj.get("LengthTemplate") or 0) > 0 or float(_sv_prj.get("BSR") or 0) > 0:
            st.caption(t(":material/architecture: From the project's survey (when empty): LengthTemplate {lt} mm · BSR of "
                         "lift 1 {b} mm.", lt=f"{float(_sv_prj.get('LengthTemplate') or 0):g}",
                         b=f"{float(_sv_prj.get('BSR') or 0):g}"))

    # v751 · #38 del tracker: solo si hace falta (sin obra, sin plano, o un plano que no trae lo de la plomada)
    _et_plano = plan_ui.etiqueta_otro_plano(_prj, _plano, [f"params.{_c}" for _c in
                                                           ("BKS", "TKSW", "SF1", "SF2", "BS", "SG", "TG")])
    if _et_plano:
      with st.expander(_et_plano, icon=":material/description:", key="exp_plb_plano"):
        st.caption(t("BKS, TKSW, SF1, SF2, BS, SG and TG will be read from this PDF."))
        pdf = plan_store.selector(t(":material/description: Drawing PDF (fills in from the drawing)"),
                                  "plb_pdf")   # v595 · por `t()`
        _lifts = plan_ui.ascensores_pdf(pdf, "plb_n", _lifts, reabierto=bool(_reab))   # v754 · también a mano
        _hf = plan_store.huella(pdf)          # v761 · A2: por el CONTENIDO (una revisión con el mismo nombre)
        if pdf is not None and _hf != st.session_state.get("plb_pdf_name"):
            from extractors.schindler import extract_detalle
            with st.spinner(t("Reading the drawing...")):
                _det = extract_detalle(pdf)
            ex = _det["valores"]
            # v761 · A3/D6: ¿había otro plano? (el subido antes, o el de la obra) → lo que este no trae, a 0
            _habia = bool(st.session_state.get("plb_pdf_name")) or bool((_plano or {}).get("params"))
            st.session_state["plb_pdf_name"] = _hf
            plan_ui.marcar_a_mano("plb_pdf_name", _prj)            # v775 · SUR-04
            mapping = {"BKS": "plb_bks", "TKSW": "plb_tksw", "SF1": "plb_sf1", "SF2": "plb_sf2",
                       "BS": "plb_bs", "SG": "plb_sg", "TG": "plb_tg"}
            found = []
            for src, key in mapping.items():
                if ex.get(src) is not None:
                    st.session_state[key] = float(ex[src]); found.append(src)
            plan_store.soltar(list(mapping.values()), [mapping[x] for x in found], _habia)
            # v751 · D1: también subido a mano, el lado del contrapeso → «Omega side»
            st.session_state["_plb_cw_pdf"] = plan_ui.lado_de_pdf(pdf)
            st.session_state["_plb_pdf_det"] = {"params": {k: v for k, v in ex.items() if v is not None}, "cabina": None,
                                                **{k: _det[k] for k in ("dudosas", "distintas", "cabinas")}}       # v775
            if st.session_state["_plb_cw_pdf"]["cw_lado"] in ("R", "L"):
                st.session_state["plb_omega"] = st.session_state["_plb_cw_pdf"]["cw_lado"]
                found.append(t("Omega side"))
            # ⚠️ v755 · (lo visto al medir v754) subido a mano, RAIL NO salía del código del riel y el aviso decía que
            # sí: con un riel fuera del catálogo quedaba en 0 con el icono de «del plano». Ahora, la regla del Survey.
            _rc, _ra = plan_ui.riel_de_pdf(pdf)
            from core.maps import literal_md
            # v756 · si RAIL hay que teclearlo, su etiqueta lo dice (el icono era fijo, «del plano»; visto al medir v755)
            st.session_state["_plb_rail_mano_pdf"] = (_hf, _pid_plb, not _ra)
            if _ra:
                st.session_state["plb_rail"] = float(_ra)
                found.append(f"RAIL ({_rc})")
            elif _rc:
                st.session_state["plb_rail"] = 0.0       # la del plano de antes no es la de este riel
            elif _habia:
                # ⚠️ v761 · D6 (Codex AU18/AU19/AUL03): sin código de riel, tampoco se queda el RAIL que venía de OTRO
                # plano (leído o tecleado para él): salía un PDF con 21 mm de más
                st.session_state["plb_rail"] = 0.0       # D6: de otro plano
            # ⚠️ v592 · Por `flash`: iban con `st.success`/`st.warning` justo antes del
            # `st.rerun()` y no los veía nadie.
            if found:
                flash.exito(t(":material/check_circle: From the drawing: **{x}**. Fill in "
                              "LengthTemplate; the BSR is measured per lift.", x=", ".join(found)))
            else:
                flash.aviso(t("No values were found in the drawing. Enter them by hand."))
            if _rc and not _ra:
                flash.aviso(t(":material/warning: Rail **{r}** is not in the rail catalogue: type RAIL (its tooth "
                              "height from the back) by hand.", r=literal_md(_rc)))
            elif not _rc:
                flash.info(t(":material/info: The drawing does not give the car guide rail: type RAIL by hand."))
            st.rerun()
        elif pdf is not None:
            st.caption(t(":material/description: Drawing loaded: **{x}**", x=pdf.name))

    # v775 · SUR-02/SUR-13: lo que hay que mirar del PDF subido, y cuál de los dos ascensores es
    _det_plb = st.session_state.get("_plb_pdf_det") if plan_ui.plano_a_mano("plb_pdf_name", _prj) else None
    if _det_plb:
        plan_ui.avisar_dudas(_det_plb, {"BKS", "TKSW", "SF1", "SF2", "BS", "SG", "TG"})
    plan_ui.cual_ascensor(_det_plb or _plano, "plb_cabina", {"BKS": "plb_bks", "SF1": "plb_sf1", "SF2": "plb_sf2"})

    # ── Entradas COMPARTIDAS del shaft (la plantilla es una sola) ──
    # v592 · el mismo icono que llevan los campos (decía «✏️ = by hand» con otro lápiz)
    st.markdown(t("**Shaft template (shared)**  ·  :material/description: = from the drawing · "
                  ":material/edit: = by hand"))
    c1, c2, c3, c4 = st.columns(4)
    bks  = c1.number_input(t(":material/description: BKS (mm)"),            step=0.5, key="plb_bks",
                           help=glosario.ayuda("BKS"))
    rail = c2.number_input(t(":material/edit: RAIL (mm)") if _rail_a_mano(_plano, _pid_plb)
                           else t(":material/description: RAIL (mm)"), step=0.5, key="plb_rail",
                           help=glosario.ayuda("RAIL"))
    tksw = c3.number_input(t(":material/description: TKSW (mm)"),           step=0.5, key="plb_tksw",
                           help=glosario.ayuda("TKSW"))
    lt   = c4.number_input(t(":material/edit: LengthTemplate (mm)"), step=0.5, key="plb_lt",
                           help=glosario.ayuda("LengthTemplate"))
    g1, g2, g3, _g4 = st.columns(4)
    sf1 = g1.number_input(t(":material/description: SF1 (mm)"), step=0.5, key="plb_sf1", help=glosario.ayuda("SF1"))
    sf2 = g2.number_input(t(":material/description: SF2 (mm)"), step=0.5, key="plb_sf2", help=glosario.ayuda("SF2"))
    bs  = g3.number_input(t(":material/description: BS (mm)"),  step=0.5, key="plb_bs", help=glosario.ayuda("BS"))

    with st.expander(t("Fit data (SG, TG, Omega side) — used when a BSR < BS"), key="exp_plb_ajuste"):
        e1, e2, e3 = st.columns(3)
        sg    = e1.number_input(t(":material/description: SG (mm)"), step=0.5, key="plb_sg", help=glosario.ayuda("SG"))
        tg    = e2.number_input(t(":material/description: TG (mm)"), step=0.5, key="plb_tg", help=glosario.ayuda("TG"))
        omega = e3.radio(t(":material/edit: Omega side"), ["R", "L"], horizontal=True, key="plb_omega",
                         format_func=_ui.lado)   # v751 · #31
        plan_ui.lado_contrapeso(e3, st.session_state.get("_plb_cw_pdf") or _plano, "plb_omega")       # v751 · D1

    # ── BSR por elevador (lo que varía entre huecos) ──
    st.markdown(t("**BSR measured on each lift (mm)**"))
    n = int(st.number_input(t("How many lifts are there in the shaft?"), min_value=1, max_value=12,
                            step=1, value=int(st.session_state.get("plb_n", 1)), key="plb_n"))
    plan_ui.pie_ascensores(st, _lifts, n)
    _filas_n = [plan_ui.nombre_ascensor(_lifts, i) for i in range(n)]     # v753 · el nombre del plano, o «Lift N»
    base = st.session_state.get("plb_bsr_df")
    if base is None or len(base) != n or (list(base["Elevador"]) if "Elevador" in base else []) != _filas_n:
        # ⚠️ v593 · Cambiar el nº de ascensores CONSERVA los BSR tecleados (antes la tabla
        # nacía entera en 0) y estrena la tabla editable (v542).
        _prev = [medida(x) for x in (list(base["BSR (mm)"]) if base is not None else [])]
        _prev_nom = [str(x) for x in (list(base["Elevador"]) if base is not None and "Elevador" in base else [])]
        if not _prev and st.session_state.get("_plb_bsr_sv"):         # v682 · el BSR del Survey de la obra
            _prev = [float(st.session_state.pop("_plb_bsr_sv"))]
        _hubo = bool(_prev)
        _prev, _confirmar = bsr_por_ascensor(_prev_nom, _prev, _filas_n)    # v761 · A3: por el NOMBRE del ascensor
        st.session_state["_plb_bsr_confirmar"] = _confirmar
        # v534 · «Elevador 1» salía en español; solo cambia lo que se lee (ver rail_cut_ui).
        base = pd.DataFrame({"Elevador": _filas_n,
                             "BSR (mm)": (_prev + [0.0] * n)[:n]})
        if _hubo:
            estado_vivo.tabla_nueva("plb")
    if st.session_state.get("_plb_bsr_confirmar"):
        # v761 · A3 (Codex AU10–AU12/AUL04): los ascensores cambiaron y no se pueden emparejar por su nombre
        st.warning(t(":material/warning: The lifts changed and their BSR could not be matched by name: they are kept "
                     "in the same rows. Check that each BSR is on its lift, then confirm."))
        if st.button(t(":material/check: The BSR are on the right lifts"), key="plb_bsr_ok"):
            st.session_state["_plb_bsr_confirmar"] = False
            st.rerun()
    bsr_edit = st.data_editor(base, width="stretch", hide_index=True,
                              num_rows="fixed", disabled=["Elevador"],
                              # v540 · Clave con generación: al cambiar de obra, tabla nueva.
                              key=estado_vivo.clave_tabla("plb", "plb_bsr_editor"),
                              column_config=tabla.cfg(extra={"BSR (mm)": st.column_config.Column(
                                  t("BSR (mm)"), help=glosario.ayuda("BSR"))}))
    st.session_state["plb_bsr_df"] = bsr_edit
    bsr_list = [medida(x) for x in bsr_edit["BSR (mm)"].tolist()]
    _ahora = _firma(bks, rail, tksw, lt, sf1, sf2, bs, sg, tg, omega, n, bsr_list)

    if st.button(t(":material/straighten: Calculate plumb lines"), type="primary", width="stretch",
                 key="plb_calc") and _se_puede(bks, rail, tksw, lt, bs, bsr_list, _lifts, sg, tg):
        st.session_state["plb_res_multi"] = {"n": n, "firma": _ahora, "nombres": list(_lifts),
                                             "results": [compute_plumb({
            "BKS": bks, "RAIL": rail, "TKSW": tksw, "LengthTemplate": lt,
            "SF1": sf1, "SF2": sf2, "BSR": b, "BS": bs,
            "SG": sg, "TG": tg, "OMEGA_SIDE": omega,
        }) for b in bsr_list]}
        st.session_state["_bajar_cpx_plb_res"] = True         # v625 · al resultado, solo si lo hay

    data = st.session_state.get("plb_res_multi")
    if not data:
        return
    results, n = data["results"], data["n"]
    _nom_calc = list(data.get("nombres") or [])          # v753 · los ascensores del plano, los del cálculo
    r0 = results[0]                       # la plantilla es la misma para todos
    # ⚠️ v592 · Lo de abajo es del ÚLTIMO cálculo: si un dato cambió después, se dice — y no
    # se descarga ni se guarda (se mezclarían las entradas nuevas con los resultados viejos:
    # visto en producción, plantilla 350 en pantalla y RW de la de 300).
    _vigente = data.get("firma") == _ahora and _nom_calc == list(_lifts)      # v771 · y los mismos ascensores
    if not _vigente:
        st.warning(t(":material/warning: You changed data since the last calculation. What is "
                     "below belongs to the previous one — press **Calculate plumb lines** to "
                     "update it."))

    def _et(i) -> str:
        """El ascensor del CÁLCULO («Lift 3 of 3»): la obra ya puede llamarse «… — Lift 1». v753 · con el nombre
        del plano si lo da («Lift 1B.2 (2 of 2)»)."""
        if _nom_calc:                    # v771 · también el que el plano no nombra: su rótulo es el de la tabla
            _x = plan_ui.nombre_ascensor(_nom_calc, i - 1)
            return t("{x} ({i} of {n})", x=_x, i=i, n=n) if n > 1 else _x
        return t("Lift {i} of {n}", i=i, n=n) if n > 1 else t("Lift {i}", i=i)

    def _nombre(i, base=None) -> str:
        """v592 · El cajetín: «Bondi Junction Tower — Lift 1 · lift 3 of 3» (decía «… Lift 1 · Lift 3»)."""
        suf = (plan_ui.nombre_ascensor(_nom_calc, i - 1, d) if _nom_calc      # v753 · el nombre del plano
               else (d("lift {i} of {n}", i=i, n=n) if n > 1 else ""))
        return " · ".join(x for x in (_pr_base if base is None else base, suf) if x) or d("Lift {i}", i=i)

    def _lift_doc(i) -> str:
        return plan_ui.nombre_ascensor(_nom_calc, i - 1, d) if _nom_calc else d("Lift {i}", i=i)

    # ── La plantilla (compartida, UNA vez) ──
    from core import projects_ui as _PU
    with st.container(key="cpx_plb_res"):      # v625 · el destino tras calcular: el título
        _PU._bajar_a("cpx_plb_res", "_bajar_cpx_plb_res", bloque="start")
        st.markdown(t("#### :material/architecture: The template (the same for every lift)"))
    # ⚠️ v592 · ACTIVAS (eran HTML): cada cifra lleva al dibujo donde se ve y se mide.
    _K = [("dbp", t("DBP"), cota(r0['dbp'], 1), t("between the plumb lines")),
          ("dbpw", t("DBPW"), cota(r0['dbpw'], 1), t("front wall → plumb")),
          ("rw", "RW", cota(r0['rw'], 1), t("front wall → template")),
          ("d1", "d1", cota(r0['d1'], 1), t("template → plumb C1")),
          ("d2", "d2", cota(r0['d2'], 1), t("template → plumb C2"))]
    if float(r0["rw"]) < 0:                 # v782 · B33 (BH17, BHL05 de Codex): qué quiere decir el signo
        st.info(t(":material/info: **RW is negative**: the template is longer than the distance from the front wall to the plumb lines, "
                  "so its end (P) is {x} mm past the front wall, towards the landing.", x=cota(abs(float(r0["rw"])), 1)))
    st.markdown(T.por_fila("cpx_plb_kpis", 5), unsafe_allow_html=True)
    with st.container(key="cpx_plb_kpis"):
        for _col, (_s, _l, _v, _pie) in zip(st.columns(len(_K)), _K):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_plb_{_s}", width="stretch",
                           help=t("See it on the drawing")):
                st.session_state["_bajar_cpx_plb_dibujo"] = True
                st.rerun()
    st.caption(t("DBP = spacing between the plumb points · d1/d2 = template→plumb diagonals (measured with a tape)."))

    _bs = r0.get("bs_check") or {}
    if _bs and not _bs.get("ok", True):
        st.error(t(":material/warning: **BS does not add up:** the drawing says **{a}** but "
                   "SF1+BKS+2·RAIL+SF2 = **{b}** (diff {c} mm). With this mismatch the plumb points "
                   "end up in the wrong place. Check BS, SF1, SF2, BKS or RAIL.",
                   a=cota(_bs['bs_plano']), b=cota(_bs['bs_componentes']),
                   c=cota(_bs['dif'], signo=True)))

    # ── Tabla por elevador ──
    st.markdown(t("#### :material/elevator: Per lift — fit and check"))
    # ⚠️ v592 · La COMPROBACIÓN delante y el texto del encaje al final: a 1024 px «dd» y
    # «di+DBP+dd» quedaban fuera de la vista (la columna «Fit» se comía el ancho).
    _rows = []
    for i, r in enumerate(results):
        v = r.get("verif") or {}
        cierre = (r.get("cierre") or {}).get("suma", 0.0)
        _rows.append({
            d("Lift"): plan_ui.fila_ascensor(_nom_calc, i, d),                # v753 · el del plano, o 1, 2…
            # ⚠️ v762 · A4 (Codex AU17/BH19): al décimo, di y dd redondeados no sumaban el «di+DBP+dd» impreso (le faltaba
            # 0,1). Con la centésima que tengan, y escritos con `num.cota` (abajo): la suma que se lee cuadra.
            "BSR (mm)": round(r.get("bsr", 0), 2),
            d("di (left wall→plumb)"): round(v.get("plomo_izq_pared_izq", 0), 2),
            d("dd (plumb→right wall)"): round(v.get("plomo_der_pared_der", 0), 2),
            "di+DBP+dd": round(cierre, 2),
            d("Fit"): _encaje_txt(r.get("displacement")),
        })
    # la fila del ascensor que NO cabe, en rojo (por su índice: el texto es dato); v730 · y la que NO cierra
    # (di + DBP + dd ≠ BSR: el diagrama y el PDF ya lo dicen en rojo, A19 de Codex)
    _mal = {i for i, r in enumerate(results) if (r.get("displacement") or {}).get("fuera_rango")
            or not cierre_cuadra(r.get("cierre"))}
    _df = pd.DataFrame(_rows)
    _MM_PLB = ["BSR (mm)", d("di (left wall→plumb)"), d("dd (plumb→right wall)"), "di+DBP+dd"]
    st.dataframe(
        _df.style.apply(lambda fila: (["color:#c0392b;font-weight:600"] * len(fila)
                                      if fila.name in _mal else [""] * len(fila)),
                        axis=1).format(lambda x: cota(x, 1), subset=_MM_PLB),
        width="stretch", hide_index=True,
        column_config=tabla.cfg(None, {d("Lift"): (st.column_config.TextColumn(t("Lift"), pinned=True) if _nom_calc
                                                   else st.column_config.NumberColumn(t("Lift"), format="%d",
                                                                                      pinned=True))}))
    st.caption(t("On-site check: **di + DBP + dd = BSR**. If it does not add up, there is a measurement error."))

    # ── Diagramas de un elevador ──
    from core import projects_ui as _PU
    with st.container(key="cpx_plb_dibujo"):     # v592 · destino de las cifras de la plantilla
        _PU._bajar_a("cpx_plb_dibujo", "_bajar_cpx_plb_dibujo", bloque="start")
        st.markdown(t("#### :material/architecture: Diagrams for one lift"))
    # v749 · «Lift 2 of 3» → «of 4» al cambiar el número de ascensores: sin esto el clic siguiente volvía al 1
    _ui.etiquetas_al_dia("plb_sel_e", list(range(1, n + 1)), _et)
    sel = st.selectbox(t("View the setting out for lift"), list(range(1, n + 1)),
                       format_func=_et, key="plb_sel_e")
    r = results[sel - 1]
    _pr = _nombre(sel)

    disp = r.get("displacement")
    if disp and disp.get("centrado"):
        st.success(t("{l}: BSR > BS → the assembly is **centred** (clearance {x} mm/side).",
                     l=_et(sel), x=cota(disp['holgura_lado'], 1)))
    elif disp:
        if disp.get("fuera_rango"):
            # ⚠️ v592 · SOLO el aviso: debajo salía también «move the assembly 33.7 mm towards
            # the L side», una instrucción para algo que no cabe. Se dice cuánto falta y qué hacer.
            st.error(t(":material/warning: {l}: **DOES NOT FIT.** The shaft is {dif} mm narrower "
                       "than the drawing (BS − BSR): after {z} mm on the Z side, the Omega side would "
                       "have to give {o} mm and its limit is {lim} mm — **{f} mm short**. Re-measure "
                       "the BSR or review the fit with the office.",
                       l=_et(sel), dif=cota(disp['dif_bs'], 1), z=cota(disp['z_sacrificio'], 1),
                       o=cota(disp['omega_sacrificio'], 1), lim=cota(disp['limit_ob'], 1),
                       f=cota(disp['omega_sacrificio'] - disp['limit_ob'], 1)))
        elif not _sentido(disp):
            # v762 · A11 (AJ27): decía «move 0.0 mm left»
            st.info(t("{l}: BSR < BS → the assembly **stays where it is**: the Z side gives exactly half the "
                      "difference (the Omega is on the {o}).", l=_et(sel), o=_lado(disp['omega_side'])))
        # ⚠️ v762 · A11 (AJ31/AJ32): el sentido, por el SIGNO del desplazamiento (iba siempre hacia el lado Z)
        else:
            st.info(t("{l}: BSR < BS → **move the assembly {x} mm towards the {s}** (the Omega "
                      "is on the {o}).", l=_et(sel), x=cota(abs(disp['desp_conjunto']), 1),
                      s=_lado(_sentido(disp)), o=_lado(disp['omega_side'])))
        with st.expander(t("Fit detail (internal thresholds)")):
            st.caption(t("DIF = {a} · LIMIT_ZB = {b} · LIMIT_OB = {c} · Z give-up = {e} · "
                         "Omega give-up = {f}", a=cota(disp['dif_bs'], 1), b=cota(disp['limit_zb'], 1),
                         c=cota(disp['limit_ob'], 1), e=cota(disp['z_sacrificio'], 1),
                         f=cota(disp['omega_sacrificio'], 1)))
    else:
        st.success(t("{l}: BSR = BS → no shift.", l=_et(sel)))

    incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                    + plumb_svg(r, proyecto=_pr) + '</body></html>', 500)
    _v3d, _vfi = st.columns(2)
    with _v3d.expander(t("3D views of the setting out"), icon=":material/view_in_ar:", expanded=False):
        incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                        + plumb_iso_svg(r, proyecto=_pr) + '</body></html>', 650)
        incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                        + plumb_detail_svg(r, proyecto=_pr) + '</body></html>', 500)
    with _vfi.expander(t("Setting-out card (for site)"), icon=":material/assignment:", expanded=False):
        st.caption(t("The numbers to measure with a tape. Print it or open it on your phone."))
        incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                        + plumb_card_svg(r, proyecto=_pr) + '</body></html>', 430)

    # ── PDF (con el nombre del proyecto) + guardar contra el proyecto ──
    def _dibujos(pr):
        _svgs = []
        for i, rr in enumerate(results):
            _lbl = _nombre(i + 1, pr)
            _svgs.append(plumb_svg(rr, proyecto=_lbl))
            _svgs.append((plumb_card_svg(rr, proyecto=_lbl), 0.60))
        return _svgs
    _hacer = lambda pr: tool_pdf(                          # noqa: E731  v776 · HER-12: el de la obra donde se guarda
        d("Plumb setting-out"),
        meta={d("Project"): pr or "—", d("Lifts"): str(n),
              "DBP": f"{cota(r0['dbp'], 1)} mm", "DBPW": f"{cota(r0['dbpw'], 1)} mm",
              "RW": f"{cota(r0['rw'], 1)} mm", "d1 / d2": f"{cota(r0['d1'], 1)} / {cota(r0['d2'], 1)} mm"},
        svgs=_dibujos(pr),
        tablas=[(d("Per lift — fit and check"), _rows),
                # ⚠️ v597 · con cabeceras del DOCUMENTO (salía «Línea · X inicial (mm) ·
                # Desplazada»: `tool_pdf` imprime las claves, y las de `plumb_table` son dato)
                # ⚠️ v776 · HER-07: una por ascensor, con su nombre: las X van desde la pared real y dependen de SU BSR. Iba solo la
                # del primero, sin decirlo (20 mm de error si se replantea con ella el segundo)
                *[(d("Template — line positions") + (" · " + _lift_doc(i + 1) if len(results) > 1 else ""), plumb_table_doc(rr))
                  for i, rr in enumerate(results)]],
        notas=[d("The template (DBP, d1, d2) is the same for the whole shaft; the BSR is measured "
                 "per lift and sets its fit and its check."),
               d("Site check: di + DBP + dd = BSR.")],
        siglas=SIGLAS_PDF)                       # v753 · la tabla «Abbreviations», del glosario
    render_guardar(herramienta="plomada", titulo_pdf=d("plumb setting-out"),
                   pdf_bytes=_hacer(_pr_base), rehacer=_hacer,
                   resumen=(d("Template DBP {a} · d1 {b}/d2 {c} · {n} lift", a=cota(r0['dbp'], 1),
                              b=cota(r0['d1'], 1), c=cota(r0['d2'], 1), n=n) if n == 1 else
                            d("Template DBP {a} · d1 {b}/d2 {c} · {n} lifts", a=cota(r0['dbp'], 1),
                              b=cota(r0['d1'], 1), c=cota(r0['d2'], 1), n=n)),
                   datos={"n": n,
                          "plantilla": {k: r0.get(k) for k in ("dbp", "dbpw", "rw", "d1", "d2")},
                          "elevadores": _rows},
                   # v592 · con la obra y la fecha (todos se llamaban «plumb_setout.pdf»)
                   nombre_archivo=f"Plumb_setout_{_archivo(_pr_base, 'shaft')}_"
                                  f"{clock.today().strftime('%Y-%m-%d')}.pdf",
                   key="plb", obra_id=str((_prj or {}).get("ID", "")), vigente=_vigente)
