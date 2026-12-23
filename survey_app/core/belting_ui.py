"""
UI de la pestaña de Belting (herramienta independiente).
Del plano del proyecto: HQ y HGP (v137). Del usuario: HGPR por elevador.
DSTS = HGPR − HGP − HQ/1000 (mm), por elevador.

v129/v130: los resultados vivían dentro de `if st.button(...)` y se perdían con
cualquier interacción (bug de v110). Ahora el botón solo calcula; el render,
el PDF y el guardado contra el proyecto van fuera.
"""
import pandas as pd

from core.i18n import t, d
import streamlit as st

from core.belting import compute_belting, belting_svg
from core import belting as BL
from core import plan_store
from core import plan_ui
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

_K = "belt_res"
# v738 · Los dos casos (decidido el 08/12: un selector DENTRO de Belting, oficina y campo). El valor es DATO, como
# `rc_caso` en Rieles; la pantalla lo traduce. El caso I es el de siempre y el que sale por defecto.
_C1, _C2 = "Case I", "Case II"
_CASOS = {_C1: "Case I · car on top", _C2: "Case II · CW on top"}
_K2 = "belt_res2"
# v738 · El dibujo del caso II mide 540 de ancho (su viewBox): en el móvil se encogía a ~335 px y la letra quedaba en
# ~5 px (visto en la maqueta). Con este ancho mínimo la letra va a su tamaño (9–12 px) y la caja se desplaza de lado.
_DIBUJO_MIN_PX = 540
_DIBUJO_HTML = ('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                '<div style="overflow-x:auto;-webkit-overflow-scrolling:touch">'
                '<div style="min-width:{w}px">{svg}</div></div></body></html>')


def _firma(hq, hgp, hgpr_list) -> tuple:
    """v595 · Las ENTRADAS de un cálculo, para saber si lo de pantalla sigue valiendo."""
    return (round(medida(hq), 3), round(medida(hgp), 3),
            tuple(round(medida(x), 3) for x in hgpr_list))


def _posicion(dsts) -> str:
    """v595 · «21.0 mm below the top FFL» (decía «21 mm below from the top FFL»: a entero —el
    DSTS lleva un decimal— y mal dicho)."""
    v = float(dsts)
    if abs(v) < 0.005:                                   # v763 · a la centésima, como la cifra (era 0.05)
        return d("at the top FFL")
    return (d("{x} mm below the top FFL", x=cota(abs(v), 1)) if v > 0
            else d("{x} mm above the top FFL", x=cota(abs(v), 1)))


def render_belting_tab():
    for k in ("belt_hgp", "belt_hq"):
        st.session_state.setdefault(k, 0.0)
    st.session_state.setdefault("belt_ns", 1)
    st.session_state.setdefault("belt_caso", _C1)                     # v738

    # ── Proyecto: de aquí salen los datos del plano ya leídos ──
    # El admin elige el proyecto; al campo le sale del clock-in. Si el proyecto
    # tiene su plano cargado, los valores se rellenan solos y NO hace falta
    # volver a subir el PDF (antes cada herramienta lo reparseaba, 30-70 s).
    # Reabrir un calculo guardado: escribe claves de widget, asi que
    # va ANTES de instanciar ninguno (regla v111). ⚠️ v738 · también el CASO (va en sus entradas): por eso esto va
    # antes del título, que depende de él.
    _reab = tool_save_ui.aplicar_restauracion("belting")
    _c2 = st.session_state.get("belt_caso") == _C2
    if _c2:
        st.markdown(t("### :material/swap_vert: Belting — counterweight position for installing the STMs"))
    else:
        st.markdown(t("### :material/swap_vert: Belting — car position for installing the belts"))
    # v738 · el caso, arriba del todo (la maqueta del 08/12); `required`: siempre hay uno elegido
    st.segmented_control(t("Case"), [_C1, _C2], format_func=lambda c: t(_CASOS.get(c, c)), required=True,
                         key="belt_caso", label_visibility="collapsed")
    if _c2:
        st.caption(t("Works out **DTFFLCWS** = how far below the FFL of the top floor to set the counterweight striker "
                     "before installing the STMs, with the car at the bottom.  DTFFLCWS = [HSG − (HSS2 + HP)] − "
                     "[E + HGP] ± DCSFFLP (mm), per lift."))
    else:
        st.caption(t("Works out **DSTS** = how far to lower the car below the FFL of the top floor to install the belts while respecting the design travel.  DSTS = HGPR − HGP − HQ/1000 (mm), per lift."))
    if _reab:
        st.info(t(":material/replay: Reopened calculation **{x}**. Adjust whatever you need and "
                  "calculate again.", x=_reab))

    _prj, _plano = plan_ui.selector_proyecto("belt", usa=["hq", "hgp"])      # v752 · solo lo suyo
    _lifts = plan_ui.ascensores(_prj, _plano, "belt_ns", reabierto=bool(_reab))   # v753 · #36/#40: LIFT NUMBER (S)
    _pr = str((_prj or {}).get("Name", "") or "")     # v183: al diagrama y al PDF
    if _plano:
        _mapa = {"hq": "belt_hq", "hgp": "belt_hgp",
                 # v738 · lo del caso II (un plano leído antes de v738 no lo trae: a mano o subirlo)
                 "hsg": "belt_hsg", "hss2": "belt_hss2", "hp": "belt_hp", "hgp_tol": "belt_hgptol"}
        plan_ui.aplicar(_plano, _mapa, a_mano=("belt_pdf_name", _prj))
        # v595 · fijo; v776 · y mirando cada campo, solo los del caso en pantalla (HER-03)
        plan_ui.procedencia(_plano, _mapa if _c2 else {k: _mapa[k] for k in ("hq", "hgp")}, _prj, "belt", "belt_pdf_name")

    # ── PDF: autocompleta HQ ────────────────────────────────
    # Plan B, plegado: desde v137 el plano vive en el PROYECTO y sus valores
    # se rellenan arriba. Esto sigue haciendo falta para un proyecto creado
    # sin plano, o para calcular sin proyecto asignado.
    # v751 · #38 del tracker: solo si hace falta (sin obra, sin plano, o un plano que no trae HQ y HGP (y lo del caso II))
    _et_plano = plan_ui.etiqueta_otro_plano(_prj, _plano, ["hq", "hgp"] + (["hsg", "hss2", "hp"] if _c2 else []))
    if _et_plano:
      with st.expander(_et_plano, icon=":material/description:", key="exp_blt_plano"):
        if _c2:
            st.caption(t("HQ, HGP, HSG, HSS2 and HP will be read from this PDF. Normally they already come from the "
                         "project drawing."))
        else:
            st.caption(t("HQ and HGP will be read from this PDF. Normally they already come from the project drawing."))
        # v595 · por `t()` (en las cuatro herramientas iba sin traducir) y «HQ and HGP»: lee las dos
        pdf = plan_store.selector(t(":material/description: Drawing PDF (fills in HQ and HGP)"),
                                  "belt_pdf")
        _lifts = plan_ui.ascensores_pdf(pdf, "belt_ns", _lifts, reabierto=bool(_reab))  # v754 · también a mano
        _hf = plan_store.huella(pdf)          # v761 · A2: por el CONTENIDO (una revisión con el mismo nombre)
        if pdf is not None and _hf != st.session_state.get("belt_pdf_name"):
            from extractors.schindler import extract_belting
            with st.spinner(t("Reading the drawing...")):
                ex = extract_belting(pdf)
            # v761 · A3: lo que este plano no trae y venía del anterior, a 0 (el «Fill in» lo pide)
            _habia = bool(st.session_state.get("belt_pdf_name")) or bool(
                any((_plano or {}).get(_x) for _x in ("hq", "hgp", "hsg", "hss2", "hp")))
            st.session_state["belt_pdf_name"] = _hf
            plan_ui.marcar_a_mano("belt_pdf_name", _prj)            # v775 · SUR-04
            _mapa_b = {"HQ": "belt_hq", "HGP": "belt_hgp", "HSG": "belt_hsg", "HSS2": "belt_hss2", "HP": "belt_hp",
                       "HGP_TOL": "belt_hgptol"}
            plan_store.soltar(list(_mapa_b.values()), [v for k, v in _mapa_b.items() if ex.get(k) is not None],
                              _habia)
            _found = []
            if ex.get("HQ") is not None:
                st.session_state["belt_hq"] = float(ex["HQ"]);  _found.append(f"HQ={cota(ex['HQ'])}")
            if ex.get("HGP") is not None:
                st.session_state["belt_hgp"] = float(ex["HGP"]); _found.append(f"HGP={cota(ex['HGP'])}")
            # v738 · lo del caso II, del mismo plano (en el caso I no se enseñan: solo se dejan puestos)
            for _cl, _kw in (("HSG", "belt_hsg"), ("HSS2", "belt_hss2"), ("HP", "belt_hp"), ("HGP_TOL", "belt_hgptol")):
                if ex.get(_cl) is not None:
                    st.session_state[_kw] = float(ex[_cl])
                    if _c2:
                        _found.append(f"{_cl.replace('HGP_TOL', 'HGP −tol')}={cota(ex[_cl])}")
            # ⚠️ v595 · Por `flash`: iban con `st.success`/`st.warning` justo antes del
            # `st.rerun()` y no los veía nadie (como la plomada hasta v592).
            if _found and _c2:
                flash.exito(t(":material/check_circle: From the drawing: **{x} mm**. Measure the car sill "
                              "of each lift against the pit landing.", x=", ".join(_found)))
            elif _found:
                flash.exito(t(":material/check_circle: From the drawing: **{x} mm**. Enter the actual "
                              "HGPR for each lift.", x=", ".join(_found)))
            else:
                flash.aviso(t("HQ/HGP were not found in the drawing. Enter them by hand."))
            st.rerun()
        elif pdf is not None:
            st.caption(t(":material/description: Drawing loaded: **{x}**", x=pdf.name))

    if _c2:                                           # v738 · el caso II, en su función (el caso I sigue aquí)
        _render_caso2(_prj, _pr, _lifts)
        return

    # ── Datos del plano ─────────────────────────────────────
    # v595 · el mismo icono que llevan los campos (decía «✏️ = by hand» con otro lápiz)
    st.markdown(t("**Data**  ·  :material/description: = from the drawing · :material/edit: = by hand"))
    c1, c2 = st.columns(2)
    hq  = c1.number_input(t(":material/description: HQ — travel height (mm)"), step=1.0, key="belt_hq",
                          help=glosario.ayuda("HQ"))
    hgp = c2.number_input(t(":material/description: HGP — design striker↔buffer (mm)"), step=0.5, key="belt_hgp",
                          help=glosario.ayuda("HGP"))

    ne = st.number_input(t("Number of lifts"), min_value=1, max_value=12, step=1, key="belt_ns")
    plan_ui.pie_ascensores(st, _lifts, int(ne))

    st.markdown(t("**:material/edit: HGPR — ACTUAL striker↔buffer distance on the counterweight, per lift (mm)**"))
    _pide = _medido_en_su_ascensor(_lifts, int(ne))
    hgpr_list = []
    cols = st.columns(min(int(ne), 4))
    for i in range(int(ne)):
        v = cols[i % len(cols)].number_input(t("HGPR · {l}", l=plan_ui.nombre_ascensor(_lifts, i)), step=0.5,
                                             help=glosario.ayuda("HGPR"),
                                             key=f"belt_hgpr_{i}")
        hgpr_list.append(v)
    _ahora = _firma(hq, hgp, hgpr_list)

    # ── Cálculo (solo computa; el render va fuera) ──────────
    if st.button(t(":material/swap_vert: Calculate belting"), type="primary", width="stretch",
                 key="belt_calc"):
        # ⚠️ v595 · Sin medir no se calcula: un ascensor con HGPR 0 salía «DSTS −99 mm · above
        # FFL» —la orden de dejar la cabina 99 mm sobre el último piso sin haber medido—.
        _faltan = [x for x, val in (("HQ", hq), ("HGP", hgp)) if medida(val) <= 0]
        # ⚠️ v762 · A11 (Codex AN09): el caso II ya lo pedía; aquí «14.045» (metros) daba DSTS con HQ/1000 = 0.014
        if 0 < medida(hq) < 1000:
            _faltan.append(t("HQ in mm, not in metres ({x} mm is a travel of {m} m)", x=BL.mm_txt(hq),
                             m=f"{float(hq) / 1000:.3f}"))
        if _pide:
            _faltan.append(t("confirm that each value is on its lift (above)"))
        _sin = [i for i, x in enumerate(hgpr_list) if medida(x) <= 0]
        if _sin and _lifts:                    # v753 · con los nombres del plano
            _faltan.append(t("the HGPR measured on {x}", x=", ".join(plan_ui.nombre_ascensor(_lifts, i) for i in _sin)))
        elif _sin:
            _faltan.append(t("the HGPR measured on lift {x}", x=", ".join(str(i + 1) for i in _sin)))
        if _faltan:
            st.session_state.pop(_K, None)
            st.warning(t(":material/edit: Fill in before calculating: {x}.", x=", ".join(_faltan)))
        else:
            st.session_state[_K] = {"results": compute_belting(hgp, hq, hgpr_list),
                                    "hgp": hgp, "hq": hq, "firma": _ahora, "nombres": list(_lifts)}
            st.session_state["_bajar_cpx_belt_kpis"] = True   # v625 · al resultado, solo si lo hay

    est = st.session_state.get(_K)
    if not est:
        return
    results, _hgp, _hq = est["results"], est["hgp"], est["hq"]
    _nom = list(est.get("nombres") or [])            # v753 · los ascensores del plano, los del cálculo
    # ⚠️ v595 · Lo de abajo es del ÚLTIMO cálculo: si un dato cambió, se dice — y no se descarga
    # ni se guarda (visto en producción: HGPR 130 en pantalla y el dibujo con el de 120).
    _vig = est.get("firma") == _ahora and _nom == list(_lifts)      # v771 · y los mismos ascensores
    if not _vig:
        st.warning(t(":material/warning: You changed data since the last calculation. What is "
                     "below belongs to the previous one — press **Calculate belting** to update it."))

    # ── Resultado (persistente entre reruns) ────────────────
    # v595 · ACTIVAS (eran HTML): cada cifra lleva al diagrama.
    _K3 = [("hq", t("HQ (travel)"), f"{cota(_hq)} mm"), ("hgp", t("HGP (design)"), f"{cota(_hgp)} mm"),
           ("n", t("Lifts"), str(len(results)))]
    st.markdown(T.por_fila("cpx_belt_kpis", 3), unsafe_allow_html=True)
    from core import projects_ui as _PU
    with st.container(key="cpx_belt_kpis"):
        _PU._bajar_a("cpx_belt_kpis", "_bajar_cpx_belt_kpis", bloque="start")      # v625
        for _col, (_s, _l, _v) in zip(st.columns(len(_K3)), _K3):
            if _col.button(f"{_l}\n\n{_v}", key=f"cpxkpi_belt_{_s}", width="stretch",
                           help=t("See it on the diagram")):
                st.session_state["_bajar_cpx_belt_dibujo"] = True
                st.rerun()
    filas = [{
        d("Lift"):   plan_ui.fila_ascensor(_nom, int(r["elevador"]) - 1, d),     # v753 · el del plano, o 1, 2…
        # v597 · al décimo, como el DSTS; v763 · el texto de `cota(v, 1)`, hasta dos decimales (ver `tabla.mm1`)
        "HGPR (mm)": cota(r["hgpr"], 1),
        "DSTS (mm)": cota(r["dsts"], 1),
        d("Position"): _posicion(r["dsts"]),
    } for r in results]
    st.subheader(t(":material/table_rows: Results (DSTS per lift)"))
    # v596 · el DSTS con UN decimal, como la posición, el resumen y el PDF (salía «21» aquí y
    # «21.0» al lado). v597 · y el HGPR igual («120» y «70.5» en la misma columna, visto en
    # producción): `tabla.mm1`, con su etiqueta (regla de v579)
    st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True,
                 column_config=tabla.cfg(extra={"HGPR (mm)": tabla.mm1(t("HGPR (mm)")),
                                                "DSTS (mm)": tabla.mm1(t("DSTS (mm)"))}))
    _formula = d("DSTS = HGPR − HGP({a}) − HQ({b})/1000 = HGPR − {c} mm", a=cota(_hgp),
                 b=cota(_hq), c=cota(_hgp + _hq / 1000.0, 1))
    st.caption(_formula)

    svg = belting_svg(results, proyecto=_pr, nombres=_nom)
    with st.container(key="cpx_belt_dibujo"):        # v595 · destino de las cifras
        _PU._bajar_a("cpx_belt_dibujo", "_bajar_cpx_belt_dibujo", bloque="start")
        st.subheader(t(":material/architecture: Diagram"))
    incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
        + svg + '</body></html>', 330)

    # ── PDF + guardar contra el proyecto ────────────────────
    # v595 · «Lift 1: DSTS 21.0» (decía «E1: DSTS 21.0»)
    _resumen = ", ".join(d("{l}: DSTS {x}", l=plan_ui.nombre_ascensor(_nom, int(r["elevador"]) - 1, d),
                           x=cota(float(r['dsts']), 1)) for r in results)
    _hacer = lambda pr: tool_pdf(                          # noqa: E731  v776 · HER-12: el de la obra donde se guarda
        d("Belting — car position"),
        meta={d("Project"): pr or "—", d("HQ (travel)"): f"{cota(_hq)} mm",
              d("HGP (design)"): f"{cota(_hgp)} mm", d("Lifts"): str(len(results))},
        svgs=[belting_svg(results, proyecto=pr, nombres=_nom)],
        tablas=[(d("DSTS per lift"), filas)],
        notas=[_formula,
               d("DSTS > 0 = lower the car by that distance below the FFL of the top floor.")],
        siglas=["HQ", "HGP", "HGPR", "DSTS"])           # v753 · la tabla «Abbreviations», del glosario
    pdf_bytes = _hacer(_pr)
    render_guardar(herramienta="belting", titulo_pdf=d("belting"),
                   pdf_bytes=pdf_bytes, rehacer=_hacer, resumen=_resumen,
                   datos={"hgp": _hgp, "hq": _hq, "results": results},
                   # v595 · con la obra y la fecha (era «belting.pdf»)
                   nombre_archivo=f"Belting_{_archivo(_pr, 'shaft')}_"
                                  f"{clock.today().strftime('%Y-%m-%d')}.pdf",
                   key="belt", obra_id=str((_prj or {}).get("ID", "")),   # v592
                   vigente=_vig)                                           # v595


# ═════════════════════════════════════════════════════════════════════════════════════════════════
# v738 · CASO II: el contrapeso ARRIBA y la cabina ABAJO (la maqueta del 08/12, `C:\CopeX\diseno\belting_caso2`, y las
# decisiones del usuario: lo medido por ascensor lo primero, los datos del plano comunes, la tabla de E solo aquí, más
# de 150 m → E a mano, y el mismo PDF y «guardar en la obra» que el caso I).
# ═════════════════════════════════════════════════════════════════════════════════════════════════
def _firma2(hsg, hss2, hp, hgp, tol, hq, e, lifts) -> tuple:
    """Las ENTRADAS del caso II (como `_firma`): si cambian, lo de pantalla es del cálculo anterior."""
    return (tuple(round(medida(x), 3) for x in (hsg, hss2, hp, hgp, tol, hq, e))
            + tuple((str(p or ""), round(BL.dcs_medido(p, v), 3)) for p, v in lifts))


def _tabla_e(tope) -> str:
    """La tabla de Schindler (HQ en metros → E), con el tramo que toca marcado en azul (el rojo es para lo urgente)."""
    celdas = []
    for _hasta, _e in BL.TABLA_E:
        if _hasta == tope:
            est = f"border:1.5px solid {T.AZUL};background:{T.FONDO_SUAVE};color:{T.AZUL_OSC};font-weight:700"
        else:
            est = f"border:1px solid {T.BORDE};color:{T.GRIS_TXT}"
        celdas.append(f"<td style='padding:4px 10px;text-align:center;white-space:nowrap;{est}'>"
                      f"≤ {int(_hasta)} m<br>{int(_e)} mm</td>")
    return ("<div style='overflow-x:auto'><table style='border-collapse:collapse;margin:6px 0 4px;"
            f"font-size:{T.FS_SM}px'><tr>{''.join(celdas)}</tr></table></div>")


def _sill(pos, dcs) -> str:
    """La columna «Car sill»: «12 above», «8.5 below» o «level»."""
    if pos == "Above":
        return d("{x} above", x=BL.mm_txt(dcs))
    if pos == "Below":
        return d("{x} below", x=BL.mm_txt(dcs))
    return d("level")


def _origen_e(e, tope, hq) -> str:
    """De dónde sale la E, para la pantalla, el PDF y lo guardado."""
    if tope:
        return d("E = {e} mm: HQ {h} m ≤ {tp} m in Schindler's table (STM installation, preparation)",
                 e=BL.mm_txt(e), h=f"{medida(hq) / 1000:.3f}", tp=tope)
    return d("E = {e} mm, by hand: HQ {h} m is over the {tp} m of Schindler's table",
             e=BL.mm_txt(e), h=f"{medida(hq) / 1000:.3f}", tp=BL.HQ_MAX_TABLA_M)


def _ancho_lift(nombres) -> int:
    """v753 · El ancho de la columna «Lift» de la tabla del caso II: 40 (v739) con «1, 2…»; con los nombres del plano,
    lo que pide el más largo a 14 px + el margen de la celda, hasta 110."""
    from core import texto_svg
    if not nombres:
        return 40
    return int(min(110, max(40, max(texto_svg.ancho(n, 14) for n in nombres) + 18)))


def _medido_en_su_ascensor(lifts, n) -> bool:
    """v771 · HER-01: el HGPR, la posición del sill y el DCSFFLP van por el NOMBRE del ascensor (los tres juntos: son del
    mismo). Se quedaban en su casilla cuando el plano nuevo los nombraba en otro orden, y salía el DSTS de uno en el otro.
    ¿Falta que la persona confirme?"""
    ahora = [plan_ui.nombre_ascensor(lifts, i) for i in range(n)]
    plan_ui.por_nombre("belt_", ("hgpr_", "pos_", "dcs_"), st.session_state.get("_belt_nombres"), ahora, (0.0, None, 0.0),
                       "_belt_confirmar")
    st.session_state["_belt_nombres"] = ahora
    return plan_ui.sin_confirmar("_belt_confirmar", "belt_nom_ok")


def _render_caso2(_prj, _pr, _lifts=()):
    """El caso II entero, debajo del selector de obra y del PDF (los comparte con el caso I)."""
    for k in ("belt_hsg", "belt_hss2", "belt_hp", "belt_hgptol", "belt_e"):
        st.session_state.setdefault(k, 0.0)

    # ── 1 · lo medido, lo primero: el sill de la cabina contra el del rellano del foso, por ascensor ──
    st.markdown(t("**:material/edit: 1 · Measure first: the car sill against the FFL of the pit landing sill, "
                  "per lift**"))
    n_el = int(st.number_input(t("Number of lifts"), min_value=1, max_value=12, step=1, key="belt_ns"))
    plan_ui.pie_ascensores(st, _lifts, n_el)
    _pide = _medido_en_su_ascensor(_lifts, n_el)
    lifts = []
    _cols_l = st.columns(min(n_el, 2))
    for i in range(n_el):
        with _cols_l[i % len(_cols_l)].container(border=True, key=f"cpx_belt2_lift_{i}"):
            _pos = st.segmented_control(t("{l} · car sill is", l=plan_ui.nombre_ascensor(_lifts, i)), list(BL.POSICIONES),
                                        format_func=t, key=f"belt_pos_{i}")
            if _pos == "Level" and st.session_state.get(f"belt_dcs_{i}"):
                st.session_state[f"belt_dcs_{i}"] = 0.0       # v782 · B25 (BD10 de Codex): a nivel es 0; se veían los 12,50 de antes
            _dcs = st.number_input(t("DCSFFLP · {l} (mm)", l=plan_ui.nombre_ascensor(_lifts, i)), min_value=0.0, step=0.5,
                                   key=f"belt_dcs_{i}", disabled=(_pos == "Level"),
                                   help=glosario.ayuda("DCSFFLP"))     # v753 · del glosario
            lifts.append((_pos, _dcs))

    # ── 2 · lo del plano ──
    st.markdown(t("**2 · Data**  ·  :material/description: = from the drawing · :material/edit: = by hand"))
    if _prj and not any(float(st.session_state.get(k) or 0) > 0 for k in ("belt_hsg", "belt_hss2", "belt_hp")):
        # un plano leído antes de v738 no trae lo del caso II: se dice (y cómo arreglarlo)
        st.caption(t(":material/info: This project's drawing was read before Case II existed: type HSG, HSS2 and HP "
                     "from the drawing, or upload it again below."))
    d1, d2, d3 = st.columns(3)
    hsg = d1.number_input(t(":material/description: HSG — pit depth (mm)"), min_value=0.0, step=1.0, key="belt_hsg",
                          help=glosario.ayuda("HSG"))
    hss2 = d2.number_input(t(":material/description: HSS2 — CW buffer pedestal (mm)"), min_value=0.0, step=1.0,
                           key="belt_hss2", help=glosario.ayuda("HSS2"))
    hp = d3.number_input(t(":material/description: HP — CW buffer fully extended (mm)"), min_value=0.0, step=1.0,
                         key="belt_hp", help=glosario.ayuda("HP"))
    d4, d5, d6 = st.columns(3)
    hgp2 = d4.number_input(t(":material/description: HGP — design CW striker↔buffer (mm)"), step=0.5, key="belt_hgp",
                           help=glosario.ayuda("HGP"))
    tol = d5.number_input(t(":material/description: HGP tolerance, minus (mm)"), min_value=0.0, step=1.0,
                          key="belt_hgptol",
                          help=t("«HGP 250 −30/0» on the drawing: it can be as low as 220. 0 = no tolerance."))
    hq2 = d6.number_input(t(":material/description: HQ — travel height (mm)"), step=1.0, key="belt_hq",
                          help=glosario.ayuda("HQ"))

    # ── E: de la tabla de Schindler con HQ en METROS (decidido: solo el caso II); pasados 150 m, a mano ──
    e_tab, tope = BL.elongacion(hq2)
    if e_tab is not None:
        e_val = e_tab
        st.markdown(t("**E — STM elongation: {e} mm** · HQ {h} m falls in **≤ {tp} m**", e=BL.mm_txt(e_tab),
                      h=f"{float(hq2) / 1000:.3f}", tp=tope)
                    + f" <span style='color:{T.GRIS_TXT}'>({t('Schindler · STM installation, preparation')})</span>"
                    + _tabla_e(tope), unsafe_allow_html=True)
    elif medida(hq2) > BL.HQ_MAX_TABLA_M * 1000:
        st.warning(t(":material/warning: HQ {h} m is over the {tp} m of Schindler's table: type **E**, the STM "
                     "elongation, by hand.", h=f"{float(hq2) / 1000:.3f}", tp=BL.HQ_MAX_TABLA_M))
        st.markdown(_tabla_e(None), unsafe_allow_html=True)
        e_val = st.number_input(t(":material/edit: E — STM elongation (mm)"), min_value=0.0, step=1.0, key="belt_e",
                                help=glosario.ayuda("E"))
    else:
        e_val = 0.0
        st.caption(t("**E** — the STM elongation — comes from Schindler's table with HQ in metres: type HQ."))
        st.markdown(_tabla_e(None), unsafe_allow_html=True)
    _ahora2 = _firma2(hsg, hss2, hp, hgp2, tol, hq2, e_val, lifts)

    # ── Cálculo (solo computa; el render va fuera, como el caso I) ──
    if st.button(t(":material/swap_vert: Calculate belting"), type="primary", width="stretch", key="belt_calc2"):
        # sin medir y sin el plano no se calcula: un cero que falta sale como una cota que parece buena
        _falta2 = [x for x, val in (("HSG", hsg), ("HSS2", hss2), ("HP", hp), ("HGP", hgp2), ("HQ", hq2))
                   if medida(val) <= 0]
        if 0 < medida(hq2) < 1000:
            _falta2.append(t("HQ in mm, not in metres ({x} mm is a travel of {m} m)", x=BL.mm_txt(hq2),
                             m=f"{float(hq2) / 1000:.3f}"))
        if _pide:
            _falta2.append(t("confirm that each value is on its lift (above)"))
        # v753 · con los nombres del plano, si los da: «… on Lift 1B.2»
        _ql = (lambda ix: ", ".join(plan_ui.nombre_ascensor(_lifts, i) for i in ix)) if _lifts else None
        _sinpos = [i for i, (p, _v) in enumerate(lifts) if p not in BL.POSICIONES]
        if _sinpos and _ql:
            _falta2.append(t("where the car sill is on {x} (above, level or below)", x=_ql(_sinpos)))
        elif _sinpos:
            _falta2.append(t("where the car sill is on lift {x} (above, level or below)",
                             x=", ".join(str(i + 1) for i in _sinpos)))
        _sindcs = [i for i, (p, v) in enumerate(lifts) if p in ("Above", "Below") and medida(v) <= 0]
        if _sindcs and _ql:
            _falta2.append(t("the DCSFFLP measured on {x}", x=_ql(_sindcs)))
        elif _sindcs:
            _falta2.append(t("the DCSFFLP measured on lift {x}", x=", ".join(str(i + 1) for i in _sindcs)))
        if medida(hq2) >= 1000 and medida(e_val) <= 0:
            _falta2.append("E")
        # ⚠️ v762 · A11 (Codex BD14): «HGP 85 −90/0» daba un HGP mínimo de −5 mm y la columna «With HGP −90» salía en
        # el PDF como si fuera una cota. La tolerancia de menos es menor que el HGP: se corrige antes de calcular.
        if BL.tolerancia_mal(hgp2, tol):                      # v776 · la misma que el asistente
            _falta2.append(t("an HGP tolerance smaller than the HGP (−{x} on {h} leaves a minimum HGP of {m} mm)",
                             x=BL.mm_txt(tol), h=BL.mm_txt(hgp2), m=BL.mm_txt(medida(hgp2) - medida(tol))))
        if _falta2:
            st.session_state.pop(_K2, None)
            st.warning(t(":material/edit: Fill in before calculating: {x}.", x=" · ".join(_falta2)))
        else:
            st.session_state[_K2] = {"r": BL.compute_caso2(hsg, hss2, hp, hgp2, tol, e_val, lifts),
                                     "hsg": hsg, "hss2": hss2, "hp": hp, "hgp": hgp2, "tol": tol, "hq": hq2,
                                     "e": e_val, "tope": tope if e_tab is not None else None, "firma": _ahora2,
                                     "nombres": list(_lifts)}
            st.session_state["_bajar_cpx_belt2_kpis"] = True       # al resultado, solo si lo hay

    est2 = st.session_state.get(_K2)
    if not est2:
        return
    r = est2["r"]
    _nom2 = list(est2.get("nombres") or [])          # v753 · los ascensores del plano, los del cálculo
    _vig2 = est2.get("firma") == _ahora2 and _nom2 == list(_lifts)      # v771 · y los mismos ascensores
    if not _vig2:
        st.warning(t(":material/warning: You changed data since the last calculation. What is below belongs to the "
                     "previous one: press **Calculate belting** to update it."))

    # ── Resultado: las tres cifras llevan al dibujo (tres líneas: la cifra grande, trampa 49) ──
    _tol = float(est2.get("tol") or 0)
    _pie_a = (t("HGP −{x}: {y} mm", x=BL.mm_txt(_tol), y=BL.mm_txt(r["a_tol"])) if _tol > 0
              else t("E {e} + HGP {h}", e=BL.mm_txt(r["e"]), h=BL.mm_txt(est2["hgp"])))
    _cifras = [("buf", t("Buffer total"), f"{BL.mm_txt(r['buf'])} mm", "HSS2 + HP"),
               ("b", t("B · pit FFL → CW buffer"), f"{BL.mm_txt(r['b'])} mm", "HSG − (HSS2 + HP)"),
               ("a", t("A · before DCSFFLP"), f"{BL.mm_txt(r['a'])} mm", _pie_a)]
    st.markdown(T.por_fila("cpx_belt2_kpis", 3), unsafe_allow_html=True)
    from core import projects_ui as _PU2
    with st.container(key="cpx_belt2_kpis"):
        _PU2._bajar_a("cpx_belt2_kpis", "_bajar_cpx_belt2_kpis", bloque="start")
        for _col, (_s, _l, _v, _p) in zip(st.columns(len(_cifras)), _cifras):
            if _col.button(f"{_l}\n\n{_v}\n\n{_p}", key=f"cpxkpi_belt2_{_s}", width="stretch",
                           help=t("See it on the diagram")):
                st.session_state["_bajar_cpx_belt2_dibujo"] = True
                st.rerun()

    # la tabla: 4 columnas (la maqueta pedía 6 y en el móvil se desplazaba; «Set the CW striker» repetía DTFFLCWS)
    _c_tol = d("With HGP −{x} (mm)", x=BL.mm_txt(_tol))
    filas2 = []
    for f in r["filas"]:
        _fila = {d("Lift"): plan_ui.fila_ascensor(_nom2, int(f["elevador"]) - 1, d),       # v753 · el del plano
                 d("Car sill"): _sill(f["pos"], f["dcs"]), "DTFFLCWS (mm)": cota(f["dtf"], 1)}   # v763 · texto
        if _tol > 0:
            _fila[_c_tol] = cota(f["dtf_tol"], 1)
        filas2.append(_fila)
    st.subheader(t(":material/table_rows: Results (DTFFLCWS per lift)"))
    # ⚠️ v739 · a 375 px la tabla pedía 362 px en 351 (la última cifra, cortada) y la cabecera «With HGP −30 (mm)»
    # sola pide ~129: anchos FIJOS que suman 340 (a 1280 se estiran igual que antes, medido) y, EN PANTALLA, la
    # cabecera corta «HGP −30 (mm)» (como el pie de la cifra A) con su ayuda; el PDF y el CSV siguen con la clave.
    _x = BL.mm_txt(_tol)
    st.dataframe(pd.DataFrame(filas2), width="stretch", hide_index=True,
                 column_config=tabla.cfg(extra={
                     # v753 · con los nombres del plano («Lift 1B.2») la columna se ensancha a lo que piden (40 si no)
                     d("Lift"): st.column_config.Column(t("Lift"), width=_ancho_lift(_nom2)),
                     d("Car sill"): st.column_config.Column(t("Car sill"), width=84),
                     "DTFFLCWS (mm)": tabla.mm1(t("DTFFLCWS (mm)"), width=108),
                     _c_tol: tabla.mm1(t("HGP −{x} (mm)", x=_x), width=108,
                                       help=t("DTFFLCWS with the HGP at its minimum (HGP −{x})", x=_x))}))
    _formula2 = d("DTFFLCWS = [{hsg} − ({hss2} + {hp})] − [{e} + {hgp}] ± DCSFFLP = {a} ± DCSFFLP mm · car sill "
                  "above: + · below: − · level: ±0", hsg=BL.mm_txt(est2["hsg"]), hss2=BL.mm_txt(est2["hss2"]),
                  hp=BL.mm_txt(est2["hp"]), e=BL.mm_txt(r["e"]), hgp=BL.mm_txt(est2["hgp"]), a=BL.mm_txt(r["a"]))
    _de_e = _origen_e(r["e"], est2.get("tope"), est2["hq"])
    st.caption(_formula2 + "  \n" + _de_e)
    _neg = BL.por_encima(r)
    # ⚠️ v762 · A11 (Codex AN23): el aviso salía en pantalla y el PDF, sin él, daba esas cifras por buenas. Se escribe
    # UNA vez (en el idioma del documento, `d`) y va a los dos sitios.
    _aviso_neg = ""
    if _neg and _nom2:                          # v753 · con los nombres del plano
        _aviso_neg = d("DTFFLCWS is 0 or less on {x}: the striker would be at or above the top FFL. Check HSG, HSS2, "
                       "HP and HGP against the drawing.", x=", ".join(plan_ui.nombre_ascensor(_nom2, i, d) for i in _neg))
    elif _neg:
        _aviso_neg = d("DTFFLCWS is 0 or less on lift {x}: the striker would be at or above the top FFL. Check HSG, "
                       "HSS2, HP and HGP against the drawing.", x=", ".join(str(i + 1) for i in _neg))
    if _aviso_neg:
        st.warning(":material/warning: " + _aviso_neg)

    svg2 = BL.caso2_svg(r, est2["hsg"], est2["hss2"], est2["hp"], est2["hgp"], est2["hq"], proyecto=_pr,
                        e_tope=est2.get("tope"), nombres=_nom2)
    with st.container(key="cpx_belt2_dibujo"):        # destino de las cifras
        _PU2._bajar_a("cpx_belt2_dibujo", "_bajar_cpx_belt2_dibujo", bloque="start")
        st.subheader(t(":material/architecture: Diagram"), anchor=False)
    # en el móvil el dibujo no se encoge (su letra quedaba en ~5 px): ancho mínimo y la caja se desplaza de lado
    incrustar.dibujo(_DIBUJO_HTML.replace("{w}", str(_DIBUJO_MIN_PX)).replace("{svg}", svg2), 330)

    # ── PDF + guardar contra el proyecto (los del caso I) ──
    _resumen2 = ", ".join(d("{l}: DTFFLCWS {x}", l=plan_ui.nombre_ascensor(_nom2, int(f["elevador"]) - 1, d),
                            x=cota(float(f['dtf']), 1)) for f in r["filas"])
    _hgp_txt = f"{BL.mm_txt(est2['hgp'])} mm" + (f" (−{BL.mm_txt(_tol)}/0)" if _tol > 0 else "")
    _hacer2 = lambda pr: tool_pdf(                         # noqa: E731  v776 · HER-12
        d("Belting case II — counterweight position"),
        meta={d("Project"): pr or "—", d("HSG (pit depth)"): f"{BL.mm_txt(est2['hsg'])} mm",
              d("HSS2 (CW buffer pedestal)"): f"{BL.mm_txt(est2['hss2'])} mm",
              d("HP (CW buffer extended)"): f"{BL.mm_txt(est2['hp'])} mm", d("HGP (design)"): _hgp_txt,
              d("HQ (travel)"): f"{cota(float(est2['hq']))} mm", d("E (STM elongation)"): f"{BL.mm_txt(r['e'])} mm",
              d("B (pit FFL → CW buffer)"): f"{BL.mm_txt(r['b'])} mm",
              d("A (before DCSFFLP)"): f"{BL.mm_txt(r['a'])} mm", d("Lifts"): str(len(filas2))},
        svgs=[BL.caso2_svg(r, est2["hsg"], est2["hss2"], est2["hp"], est2["hgp"], est2["hq"], proyecto=pr,
                           e_tope=est2.get("tope"), nombres=_nom2)],
        tablas=[(d("DTFFLCWS per lift"), filas2)],
        notas=([d("WARNING: {x}", x=_aviso_neg)] if _aviso_neg else []) + [_formula2, _de_e,
               d("DTFFLCWS = how far below the FFL of the top floor to set the counterweight striker before "
                 "installing the STMs, with the car at the bottom.")],
        # v753 · la tabla «Abbreviations», del glosario (sin A ni B: su ficha ya dice qué son, y la A del glosario
        # es la de Rails)
        siglas=["HSG", "HSS2", "HP", "HGP", "HQ", "E", "DCSFFLP", "DTFFLCWS"])
    pdf2 = _hacer2(_pr)
    render_guardar(herramienta="belting", titulo_pdf=d("belting case II"),
                   pdf_bytes=pdf2, rehacer=_hacer2, resumen=_resumen2,
                   datos={"caso": 2, "hsg": est2["hsg"], "hss2": est2["hss2"], "hp": est2["hp"],
                          "hgp": est2["hgp"], "hgp_tol": _tol, "hq": est2["hq"], "e": r["e"],
                          "e_tope": est2.get("tope"), "buf": r["buf"], "b": r["b"], "a": r["a"],
                          "a_tol": r["a_tol"], "results": r["filas"]},
                   nombre_archivo=f"Belting_case2_{_archivo(_pr, 'shaft')}_"
                                  f"{clock.today().strftime('%Y-%m-%d')}.pdf",
                   key="belt2", obra_id=str((_prj or {}).get("ID", "")), vigente=_vig2)
