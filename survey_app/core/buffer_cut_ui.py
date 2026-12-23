"""
UI de la pestaña de corte de buffers.

⚠️ v129: los resultados se calculaban y dibujaban DENTRO de `if st.button(...)`,
así que desaparecían con cualquier interacción posterior — el mismo bug
estructural que se corrigió en el Survey en v110, y que además hacía imposible
añadir un botón de "guardar en el proyecto" (al pulsarlo se perdía todo).
Ahora el botón solo CALCULA y guarda en session_state; el render vive fuera.
"""
import streamlit as st

from core.i18n import t, d
import pandas as pd

from core.buffer_cut import compute_buffer_cut, buffer_cut_svg
from core import buffer_cut as BC
from extractors.schindler import extract_hkp, extract_belting
from core import plan_store
from core import plan_ui
from core import estado_vivo
from core.tool_pdf import tool_pdf
from core.tool_save_ui import render_guardar
from core import tool_save_ui
from core import tabla
from core.num import cota, finito, medida   # v762 · cota: A4, finito · v753 · una celda vacía (NaN) cuenta como 0
from core import glosario                # v753 · el (?) de cada sigla, de UN sitio (tracker #34/#37/#39/#44)
from core import incrustar
from core import clock
from core import theme as T
from core.num import nombre_archivo as _archivo

_K = "bc_res"


def _firma(hkp, n, hkpr_list, tipo="car", clase="std") -> tuple:
    """v594 · Las ENTRADAS de un cálculo, para saber si lo de pantalla sigue valiendo. v752 · con el buffer y su tipo."""
    return (round(medida(hkp), 3), int(n), tuple(round(medida(x), 3) for x in hkpr_list), tipo, clase)


# v752 · D2/D4 del tracker: qué buffer (el de la cabina o el del contrapeso) y de qué tipo (estándar: se corta;
# hidráulico: NUNCA se corta, se suplementa por debajo)
_TIPOS = {"car": "Car buffer", "cw": "Counterweight buffer"}
_CLASES = {"std": "Standard", "hyd": "Hydraulic"}


def _es_del_plano(valor, plano, clave, cw) -> bool:
    """v762 · A11 · ¿El HKP/HGP con que se calcula es el del plano (el de la obra, o el leído del PDF suelto)?
    Tecleado a mano —o cambiado tras leerlo— no lo es, y el resultado no debe decir «(drawing)»."""
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return False
    _de_obra = (plano or {}).get("hgp" if cw else "hkp")
    _leidos = [x for x in (_de_obra, st.session_state.get("bc_leido_" + clave)) if x not in (None, "")]
    return any(abs(v - float(x)) < 1e-6 for x in _leidos if finito(x))


def render_buffer_cut_tab():
    st.markdown(t("### :material/shield: Buffer cutting"))

    # ── Proyecto: de aquí salen los datos del plano ya leídos ──
    # El admin elige el proyecto; al campo le sale del clock-in. Si el proyecto
    # tiene su plano cargado, los valores se rellenan solos y NO hace falta
    # volver a subir el PDF (antes cada herramienta lo reparseaba, 30-70 s).
    # Reabrir un calculo guardado: escribe claves de widget, asi que
    # va ANTES de instanciar ninguno (regla v111).
    _reab = tool_save_ui.aplicar_restauracion("buffers")

    # v752 · D2/D4: el buffer y su tipo, ARRIBA (como el caso del Belting): se eligen antes de la obra y deciden qué
    # se lee del plano (HKP o HGP) y qué se calcula (cortar o suplementar). `required`: siempre hay uno elegido.
    st.session_state.setdefault("bc_tipo", "car")
    st.session_state.setdefault("bc_clase", "std")
    _c_t, _c_c = st.columns(2)
    _c_t.segmented_control(t("Which buffer?"), list(_TIPOS), format_func=lambda k: t(_TIPOS.get(k, k)),
                           required=True, key="bc_tipo")
    _c_c.segmented_control(t("Buffer type"), list(_CLASES), format_func=lambda k: t(_CLASES.get(k, k)),
                           required=True, key="bc_clase",
                           help=t("A standard (spring or polyurethane) buffer is cut to height. A hydraulic buffer "
                                  "is never cut: shims under it set its height."))
    _cw = st.session_state.get("bc_tipo") == "cw"
    _hyd = st.session_state.get("bc_clase") == "hyd"
    _S, _M = ("HGP", "HGPR") if _cw else ("HKP", "HKPR")
    _kd = "bc_hgp" if _cw else "bc_hkp"
    # v752 · los buffers del contrapeso son OTROS: su número y su tabla de lo medido, aparte (al cambiar de buffer, la
    # tabla de la cabina salía como HGPR del contrapeso)
    _kn, _kdf = ("bc_cw_n", "bc_cw_df") if _cw else ("bc_n", "bc_df")
    if _hyd:
        st.caption(t("Works out the shims under each hydraulic buffer: **{s}** comes from the project drawing; you "
                     "enter the actual **{m}** measured on each buffer. It is never cut.", s=_S, m=_M))
    else:
        st.caption(t("Works out how much to cut off each buffer. **{s}** comes from the project drawing; you enter "
                     "the actual **{m}** measured on each buffer.", s=_S, m=_M))
    if _reab:
        st.info(t(":material/replay: Reopened calculation **{x}**. Adjust whatever you need and "
                  "calculate again.", x=_reab))

    _prj, _plano = plan_ui.selector_proyecto("bc", usa=["hgp" if _cw else "hkp"])     # v752 · solo lo suyo
    _pr = str((_prj or {}).get("Name", "") or "")     # v181: al diagrama y al PDF
    if _plano:
        plan_ui.aplicar(_plano, {"hkp": "bc_hkp", "hgp": "bc_hgp"}, a_mano=("bc_pdf_name", _prj))
        # v594 · fijo; v776 · y mirando el campo (HER-03)
        plan_ui.procedencia(_plano, {"hgp": "bc_hgp"} if _cw else {"hkp": "bc_hkp"}, _prj, "bc", "bc_pdf_name")

    # ── 1. PDF → HKP ────────────────────────────────────────
    st.markdown(t("**1. Drawing parameter ({s})**", s=_S))
    # Plan B, plegado: desde v137 el plano vive en el PROYECTO y sus valores
    # se rellenan arriba. Esto sigue haciendo falta para un proyecto creado
    # sin plano, o para calcular sin proyecto asignado.
    # v751 · #38 del tracker: solo si hace falta (sin obra, sin plano, o un plano que no trae HKP)
    _et_plano = plan_ui.etiqueta_otro_plano(_prj, _plano, ["hgp" if _cw else "hkp"])
    if _et_plano:
      with st.expander(_et_plano, icon=":material/description:", key="exp_buf_plano"):
        st.caption(t("{s} will be read from this PDF. Normally it already comes from the project drawing.", s=_S))
        pdf = plan_store.selector(t("Drawing PDF (for {s})", s=_S), "bc_pdf")   # v595 · por `t()`
        _hf = plan_store.huella(pdf)          # v761 · A2: por el CONTENIDO (Codex AR20/AR21: 30 mm por fila del viejo)
        if pdf is not None and (_hf, _S) != st.session_state.get("bc_pdf_name"):
            with st.spinner(t("Reading {s} from the PDF...", s=_S)):
                # v752 · D2: el HGP con la regla del belting (la misma que el plano de la obra); el texto ya está leído
                ex = {"HKP": extract_hkp(pdf).get("HKP")} if not _cw else {"HGP": extract_belting(pdf).get("HGP")}
            # v761 · A3: sin el valor en este plano, el del plano anterior no se queda
            _habia = bool(st.session_state.get("bc_pdf_name")) or bool((_plano or {}).get("hgp" if _cw else "hkp"))
            st.session_state["bc_pdf_name"] = (_hf, _S)
            plan_ui.marcar_a_mano("bc_pdf_name", _prj)            # v775 · SUR-04
            plan_store.soltar([_kd], [_kd] if ex.get(_S) is not None else [], _habia)
            if ex.get(_S) is not None:
                st.session_state[_kd] = float(ex[_S])
                st.session_state["bc_leido_" + _kd] = float(ex[_S])   # v762 · A11: el «(drawing)» del resultado
                st.success(t("{s} found in the PDF: {x} mm. Check below.", s=_S, x=cota(ex[_S])))
            else:
                st.warning(t("{s} was not found in the PDF. Enter it by hand.", s=_S))

    # v752 · D3: «CAR STRIKER» se queda (así lo llama el plano y la obra), con su (?) — y el del contrapeso igual
    if _cw:
        hkp = st.number_input(t("HGP (mm) — counterweight striker ↔ counterweight buffer"),
                              value=float(st.session_state.get("bc_hgp", 0.0)), step=0.5, key="bc_hgp",
                              help=glosario.ayuda("HGP"))          # v753 · del glosario (era un texto propio)
    else:
        hkp = st.number_input(t("HKP (mm) — car striker ↔ buffer serving the 1st level"),
                              value=float(st.session_state.get("bc_hkp", 0.0)),
                              step=0.5, key="bc_hkp",
                              help=glosario.ayuda("HKP"))          # v753 · del glosario (era un texto propio)

    # ── 2. Nº de buffers ────────────────────────────────────
    st.markdown(t("**2. Buffers**"))
    n = int(st.number_input(t("How many buffers are there?"), min_value=1, max_value=12, step=1,
                            value=int(st.session_state.get(_kn, 1)), key=_kn))

    # ── 3. HKPR real de cada buffer ─────────────────────────
    st.markdown(t("**3. Actual {m} of each buffer (mm)**", m=_M))
    base = st.session_state.get(_kdf)
    if base is None or len(base) != n:
        # ⚠️ v594 · Cambiar el nº de buffers CONSERVA lo medido (antes nacía todo en 0) y
        # estrena la tabla editable (v542).
        _prev = [medida(x) for x in (list(base["HKPR (mm)"]) if base is not None else [])]
        base = pd.DataFrame({"Buffer": [t("Buffer {n}", n=i + 1) for i in range(n)],
                             "HKPR (mm)": (_prev + [0.0] * n)[:n]})
        if _prev:
            estado_vivo.tabla_nueva("bc")
    edit = st.data_editor(base, width="stretch", hide_index=True,
                          num_rows="fixed", disabled=["Buffer"],
                          # v540 · Clave con generación: al cambiar de obra, tabla nueva.
                          key=estado_vivo.clave_tabla("bc", "bc_cw_editor" if _cw else "bc_editor"),
                          # v752 · la columna se llama por lo que es (HGPR en el contrapeso); la clave de los datos no
                          column_config=tabla.cfg(extra={"HKPR (mm)": st.column_config.NumberColumn(
                              f"{_M} (mm)", help=glosario.ayuda("HGPR" if _cw else "HKPR"))}))   # v753 · su (?)
    if _cw:                       # las dos claves, literales: cada tabla es de su buffer (y `estado_vivo.TABLAS` las ve)
        st.session_state["bc_cw_df"] = edit
    else:
        st.session_state["bc_df"] = edit
    hkpr_list = [medida(x) for x in edit["HKPR (mm)"].tolist()]
    _ahora = _firma(hkp, n, hkpr_list, "cw" if _cw else "car", "hyd" if _hyd else "std")

    # ── 4. Calcular (solo computa; el render va fuera) ──────
    if st.button(t(":material/shield: Calculate the shims") if _hyd else t(":material/shield: Calculate cuts"),
                 type="primary", width="stretch", key="bc_calc"):
        # ⚠️ v594 · Sin medir no se calcula: un buffer con HKPR 0 salía «Cut 520 mm · OK» —la
        # orden de cortar el HKP entero sin haber medido nada (visto en producción, tres así).
        _faltan = []
        if hkp <= 0:
            _faltan.append(t("{s} (from the drawing, or by hand)", s=_S))
        _sin = [str(i + 1) for i, x in enumerate(hkpr_list) if x <= 0]
        if _sin:
            _faltan.append(t("the {m} measured on buffer {x}", m=_M, x=", ".join(_sin)))
        if _faltan:
            st.session_state.pop(_K, None)
            st.warning(t(":material/edit: Fill in before calculating: {x}.", x="; ".join(_faltan)))
        else:
            st.session_state[_K] = dict(compute_buffer_cut(hkp, hkpr_list, contrapeso=_cw, hidraulico=_hyd),
                                        firma=_ahora, del_plano=_es_del_plano(hkp, _plano, _kd, _cw))
            st.session_state["_bajar_cpx_bc_kpis"] = True     # v625 · al resultado, solo si lo hay

    res = st.session_state.get(_K)
    if not res:
        return

    # ── 5. Resultado (persistente entre reruns) ─────────────
    # ⚠️ v594 · Lo de abajo es del ÚLTIMO cálculo: si un dato cambió, se dice — y no se
    # descarga ni se guarda (se mezclarían las entradas nuevas con los resultados viejos).
    _vig = res.get("firma") == _ahora
    # v752 · lo de abajo habla del buffer y el tipo DEL CÁLCULO (uno guardado antes de v752: de cabina, estándar)
    _rS, _rM = BC.siglas(res)
    _rhyd = BC.es_hidraulico(res)
    if not _vig:
        st.warning(t(":material/warning: You changed data since the last calculation. What is "
                     "below belongs to the previous one — press **{b}** to update it.",
                     b=t("Calculate the shims") if _hyd else t("Calculate cuts")))
    # v782 · B27 (AR12 de Codex): un hidráulico no «se revisa»: se le ponen o quitan suplementos. Decía 0 con tres por ajustar
    _n_warn = sum(1 for b in res["buffers"] if b["warn"] or (_rhyd and BC.accion(b, res) in ("quitar", "poner")))
    # v594 · ACTIVAS (eran HTML): HKP lleva al diagrama; los buffers y «To check», a la tabla.
    # ⚠️ v762 · A11 (Codex AR12/AR13): «(drawing)» solo si el valor SALIÓ del plano; tecleado, «(by hand)»
    _origen = res.get("del_plano", True)          # uno guardado antes de v762 decía «(drawing)»
    _K3 = [("hkp", t("{s} (drawing)", s=_rS) if _origen else t("{s} (by hand)", s=_rS),
            f"{cota(res['HKP'])} mm", "cpx_bc_dibujo"),
           ("n", t("Buffers"), str(len(res["buffers"])), "cpx_bc_tabla"),
           ("rev", t("To adjust") if _rhyd else t("To check"), str(_n_warn), "cpx_bc_tabla")]
    st.markdown(T.por_fila("cpx_bc_kpis", 3)
                + ("<style>.st-key-cpxkpi_bc_rev button{border-left-color:#c0392b!important}</style>"
                   if _n_warn else ""), unsafe_allow_html=True)
    from core import projects_ui as _PU
    with st.container(key="cpx_bc_kpis"):
        # v625 · Tras calcular, el resultado quedaba debajo del borde en el móvil y parecía que
        # el botón no había hecho nada.
        _PU._bajar_a("cpx_bc_kpis", "_bajar_cpx_bc_kpis", bloque="start")
        for _col, (_s, _l, _v, _dest) in zip(st.columns(len(_K3)), _K3):
            if _col.button(f"{_l}\n\n{_v}", key=f"cpxkpi_bc_{_s}", width="stretch",
                           help=t("Go to it")):
                st.session_state["_bajar_" + _dest] = True
                st.rerun()
    if _rhyd:
        st.caption(t("Shims = {s} − {m} (per buffer): positive = remove that many mm of shims, negative = add them. "
                     "A hydraulic buffer is never cut.", s=_rS, m=_rM))
    else:
        st.caption(t("Cut = {s} − {m} (per buffer).", s=_rS, m=_rM))
    # v752 · D4/#46: cada buffer dice QUÉ hacer, en palabras («No cut — 3.0 mm below HKP: check it on site»)
    _col_mm = d("Shims (mm)") if _rhyd else d("Cut (mm)")
    filas = [{
        "Buffer":     d("Buffer {n}", n=b["n"]),
        # v763 · el texto de `cota(v, 1)`, como el PDF y el resumen («420.25», «19.75», «20.0»): ver `tabla.mm1`
        f"{_rM} (mm)":  cota(b["HKPR"], 1),
        _col_mm: cota(b["CutBuffer"], 1),
        d("What to do"): BC.que_hacer(b, res),
        # v682 · con mayúscula, como los estados (v672); v752 · un hidráulico con suplementos por cambiar, «Adjust»
        d("Status"):   d("Check") if b["warn"] else (d("Adjust") if BC.accion(b, res) in ("quitar", "poner") else "OK"),
    } for b in res["buffers"]]
    # v594 · los destinos de las cifras: cada bloque envuelve su TÍTULO (claves literales,
    # para que verif_v585 lo compruebe)
    with st.container(key="cpx_bc_tabla"):
        _PU._bajar_a("cpx_bc_tabla", "_bajar_cpx_bc_tabla", bloque="start")
        # v753 · el hidráulico NUNCA se corta (D4): su título decía «cuts» sobre una tabla de suplementos (visto al medir v752)
        st.subheader(t("Result — shims (mm)") if _rhyd else t("Result — cuts (mm)"))
    # v597 · UN decimal, como el resumen y el PDF (salía «20» y «7.5» en la misma columna y
    # «Buffer 1: 20.0» en lo guardado, visto en producción); v763 · y hasta dos, los que tenga
    st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True,
                 column_config=tabla.cfg(extra={f"{_rM} (mm)": tabla.mm1(f"{_rM} (mm)"),
                                                _col_mm: tabla.mm1(t("Shims (mm)") if _rhyd else t("Cut (mm)")),
                                                d("What to do"): st.column_config.TextColumn(t("What to do"),
                                                                                             width="large")}))

    svg = buffer_cut_svg(res, proyecto=_pr)
    with st.container(key="cpx_bc_dibujo"):
        _PU._bajar_a("cpx_bc_dibujo", "_bajar_cpx_bc_dibujo", bloque="start")
        # v762 · A11 (Codex AR14/AR15): un hidráulico no se corta: «Shims diagram» (decía «Cutting diagram»)
        st.subheader(t(":material/architecture: Shims diagram") if _rhyd else t(":material/architecture: Cutting diagram"))
    incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
        + svg + '</body></html>', 330)

    if any(b["warn"] for b in res["buffers"]):
        # v752 · #46: ya no habla de un «corte negativo»
        st.warning(t(":material/warning: A buffer below {s} (its measured {m} is greater than the {s} on the drawing) "
                     "has nothing to cut: check it on site.", s=_rS, m=_rM))

    # ── 6. PDF + guardar contra el proyecto ─────────────────
    _meta = {d("Project"): _pr or "—",
             d("Buffer"): d(_TIPOS["cw" if BC.es_contrapeso(res) else "car"]),
             d("Type"): d(_CLASES["hyd" if _rhyd else "std"]),
             (d("{s} from the drawing", s=_rS) if _origen else d("{s} entered by hand", s=_rS)): f"{cota(res['HKP'])} mm",
             "Buffers": str(len(res["buffers"]))}
    if _rhyd:
        _notas = [d("Shims = {s} − {m}. A hydraulic buffer is never cut: a positive value is the mm of shims to remove "
                    "under it (it sits too high), a negative one the mm to add (too low).", s=_rS, m=_rM)]
    else:
        _notas = [d("Cut = {s} − {m}. A buffer below {s} (the measured value is greater than the drawing's) has "
                    "nothing to cut: check it on site.", s=_rS, m=_rM)]
    _hacer = lambda pr: tool_pdf(                                  # noqa: E731  v776 · HER-12: el de la obra donde se guarda
        d("Buffer shims") if _rhyd else d("Buffer cutting"),       # v762 · A11
        meta={**_meta, d("Project"): pr or "—"},
        svgs=[buffer_cut_svg(res, proyecto=pr)],
        tablas=[(d("Shims per buffer") if _rhyd else d("Cuts per buffer"), filas)],
        notas=_notas,
        siglas=(["HGP", "HGPR"] if BC.es_contrapeso(res) else ["HKP", "HKPR"]))   # v753 · «Abbreviations»
    # v594 · «Buffer 1: 20.0» (decía «B1: 20.0»); v752 · lo que no es un corte, en palabras, y el tipo si no es el
    # de siempre («HGP 150 · hydraulic · Buffer 1: remove 10.0 shims»)
    _pref = [f"{_rS} {cota(res['HKP'])}"] + ([d("hydraulic")] if _rhyd else [])
    render_guardar(herramienta="buffers", titulo_pdf=d("buffer shims") if _rhyd else d("buffer cutting"),
                   pdf_bytes=_hacer(_pr), rehacer=_hacer,
                   resumen=" · ".join(_pref + [", ".join(
                       d("Buffer {i}: {c}", i=b["n"], c=BC.resumen_buffer(b, res))
                       for b in res["buffers"])]),
                   datos={k: v for k, v in res.items() if k != "firma"},
                   # v594 · con la obra y la fecha (era «corte_buffers.pdf»)
                   nombre_archivo=f"{'Buffer_shims' if _rhyd else 'Buffer_cutting'}_{_archivo(_pr, 'shaft')}_"
                                  f"{clock.today().strftime('%Y-%m-%d')}.pdf",
                   key="bc", obra_id=str((_prj or {}).get("ID", "")),   # v592
                   vigente=_vig)                                         # v594
