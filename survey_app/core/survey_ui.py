"""
Seccion 📐 Survey de elevador — UI completa.

Extraido de app.py en v125. Era el UNICO modulo grande que vivia dentro de
app.py (~1290 de sus ~1650 lineas), a diferencia de plumb_ui / prestart_ui /
timeclock_ui / projects_ui / auth_ui. Esa concentracion causo v118 y v120: un
error de indentacion dentro de un archivo enorme con dos fases anidadas, que
compilaba perfecto y rompia en produccion.

`render_survey_tab(_ROL, _GRUPO)` recibe rol y grupo del login. Los parametros
conservan esos nombres a proposito: el cuerpo movido los usa tal cual, asi la
extraccion no tuvo que renombrar nada.
"""

import logging

from core.i18n import t, d as _d
import streamlit as st

from core import flash
import pandas as pd
from extractors.schindler import extract_detalle, PARAMS as PDF_PARAMS
from core import glosario                  # v753 · el (?) de cada sigla, de UN sitio (tracker #34/#37/#39/#44)
from core import donde_se_mide_ui          # v753 · #29: «Where is it measured?»
from core.calculations import (calculate_limits, apply_offsets, analyze_matrix, validate_inputs, avisos_parametros,
                               aviso_raras)
from core import limites as LM
from core.calculations import aviso_matriz, niveles_sin_medir, celdas_a_cero   # v685 · la matriz sin medir no se calcula
from core.optimizer    import optimize
from core.bs_logic     import find_bs_step
from core.report       import generate_report
from core.excel_io     import export_survey_excel, import_survey_excel
from core.highlighting import cell_state, ctrl_applies_to_cell, streamlit_style, OR_OL_COLS
from core.interpretation  import generate_interpretation, generate_user_interpretation, USER_SCHEMA
from core.email_notify    import send_usage_notification
from core.user_report     import generate_user_report
from core.diagrams        import (render_floor_plans_html, floors_with_issues,
                                  floor_plans_pdf, shaft_iso_svg)
from core.schedule        import build_schedule, schedule_svg
from core.plumb           import (compute_plumb, plumb_svg, plumb_table, plumb_checks,
                                  plumb_iso_svg, plumb_detail_svg, plumb_card_svg)
from core                 import projects as projects_data
from core                 import drive_store
from core                 import toolruns
from core                 import plan_ui
from core                 import plan_store
from core                 import plan_data     # v751 · la regla de lo leído (#28) y las paradas (#32)
from core import dias_empresa               # v785 · festivos y cierres: el plan no los cuenta
from core.auth import can_reports
from core import clock
from core import tabla
from core import incrustar
from core import estado_vivo
from core import ui_common as _ui      # v751 · Right/Left, No/Yes en los selectores (#31)
from core import theme as T
from core.num import cota, nombre_archivo   # v762 · cota: A4
from core.maps import literal_md

logger = logging.getLogger(__name__)

# Opción neutra: sin ella el selectbox devuelve el primer proyecto y se
# escribiría sobre un elevador que nadie eligió.
_VACIO = "— choose the project —"

SURVEY_COLS = ["WR", "FR", "OR", "WL", "FL", "OL"]

def _cfg_from_state():
    """Configuración del survey leída de session_state (no de variables locales).

    Necesario porque el Survey se divide en fases: cuando estás en 'Resultados' los
    widgets del paso 2 NO se instancian, así que las variables locales no existirían.
    Los valores sí persisten en session_state, que es la fuente de verdad."""
    _wl = st.session_state.get("cfg_wall_yn", "N") == "Y"
    _ci = st.session_state.get("cfg_ctrl_yn", "N") == "Y"
    return {
        "omega_side":    st.session_state.get("cfg_omega_side", "R"),
        "offset_side":   st.session_state.get("cfg_offset_side", "R"),
        "wall_limiting": _wl,
        "wall_stop":     int(st.session_state.get("cfg_wall_stop", 1)) if _wl else None,
        "wall_side":     st.session_state.get("cfg_wall_side", "R") if _wl else None,
        "ctrl_in_frame": _ci,
        "ctrl_side":     st.session_state.get("cfg_ctrl_side", "R") if _ci else None,
        "ns":            int(st.session_state.get("ns", 2)),
    }

# ⚠️ SIN `t()`: es una constante de MODULO, evaluada al IMPORTAR — ahi todavia no
# hay idioma elegido y la etiqueta quedaria congelada. El texto va en BASE (ingles)
# y la traduccion se hace al PINTAR (ver `_GRUPOS_PARAM` mas abajo, `t(_titulo)`).
# Las CLAVES de agrupacion son las listas de parametros; el titulo es solo etiqueta.
_GRUPOS_PARAM = [
    (":material/crop_free: Shaft",            ["BS", "TS"]),
    (":material/elevator: Car",               ["BK", "TK", "BKS"]),
    (":material/door_front: Door / sill",     ["BT", "TKA", "TKS", "TSW"]),
    (":material/place: Front",                ["TKSW", "BKF1", "BKF2"]),
    (":material/swap_horiz: Sides",           ["SF1", "SF2"]),
    (":material/balance: Counterweight",      ["BGS", "SG", "TG"]),
]

USER_ONLY = {
    "BSR":            "Actual shaft width measured on site (mm)",
    "FS":             "Frame and sill (mm)",               # v753 · decía «Front safety distance» (ver `glosario`)
    "FRAME":          "Entrance door frame (mm)",
    "RAIL":           "Rail tooth height (mm)",            # v753 · es la altura del diente, no el ancho de la cabeza
    "OFFSET_CABIN":   "Car offset (mm)",
    "LengthTemplate": "Plumb template length (mm) — for the plumb layout",
}

# v543 · Marca del aviso «el survey empezó de cero» (cambio de obra): dura hasta que la
# pasada pasa del punto en que la matriz puede cortarla con `st.rerun()`.
_AVISO_CERO = "_sv_aviso_cero"

# Los valores con que nace la configuración (los usan `init_state` y «empezar de cero»).
_CFG_INICIAL = {"cfg_omega_side": "R", "cfg_wall_yn": "N", "cfg_offset_side": "R",
                "cfg_wall_stop": 1, "cfg_wall_side": "R", "cfg_ctrl_yn": "N",
                "cfg_ctrl_side": "R"}


def init_state():
    if "initialized" in st.session_state:
        return
    # PDF params
    for p in PDF_PARAMS:
        st.session_state[f"inp_{p}"] = 0.0
    # User params
    for p in USER_ONLY:
        st.session_state[f"inp_{p}"] = 0.0
    # Config defaults (con keys para que radios lean de session_state)
    for _k, _v in _CFG_INICIAL.items():
        st.session_state[_k] = _v
    # Otros
    st.session_state["pdf_extracted"]  = {}
    st.session_state["last_pdf_name"]  = None
    st.session_state["pdf_bytes"]      = None
    st.session_state["ns"]             = 2   # mínimo neutro; el NS real sale del plano (NUMBER OF STOPS)
    st.session_state["survey_df"]      = pd.DataFrame({c: [0.0]*2 for c in SURVEY_COLS})
    st.session_state["survey_original_input"] = None   # snapshot al momento del cálculo
    st.session_state["calc_results"]   = None
    st.session_state["chat_history"]   = []
    st.session_state["proyecto"]       = ""
    st.session_state["cliente"]        = ""
    st.session_state["ubicacion"]      = ""
    st.session_state["ingeniero"]      = ""
    st.session_state["initialized"]    = True

def _cota1(v):
    """v763 · Una celda de las matrices del Survey (ajustada, solución, registro): un float, con `cota(v, 1)` (al menos
    un decimal y hasta dos, los que tenga: A4); un entero (pisos, cuentas) o un texto, tal cual. ⚠️ Era
    `Styler.format(precision=1)`: los offsets llevan (BSR−BS)/2 y RAIL/2, y un WR de 31.25 salía «31.2» (visto al
    medir v762)."""
    return cota(v, 1) if isinstance(v, float) else v


def _por_paradas(df):
    """v682 · Una copia de la matriz con las filas numeradas como las PARADAS (1…NS), para pintarla. ⚠️ Solo para pintar:
    lo guardado y lo calculado siguen con su índice de siempre. El resaltado (`make_highlighter`) recorre `df.index`,
    así que vale con cualquier índice."""
    v = df.copy()
    v.index = pd.RangeIndex(1, len(v) + 1, name=t("Stop"))
    return v


_TOPE_DETALLE = 12           # v775 · las soluciones empatadas que se detallan en pantalla


def _limpiar_survey():
    """Empezar de cero: parámetros, configuración, matriz, resultados e identidad.

    v542 · Lo usan el botón «Clear everything and start over», el cambio de una obra a OTRA
    («no se mezcla información de proyectos», decisión del usuario) y el guardado del survey
    en un proyecto. Va ANTES de crear los widgets que toca.

    ⚠️ Los inp_*/cfg_* se ASIGNAN a su valor de partida, no se borran: el botón está en la
    misma pantalla que los campos, y Streamlit solo le manda un valor al navegador cuando el
    código lo asigna (trampa nº31). Borrados, el servidor quedaba a cero pero la pantalla
    seguía con los parámetros viejos y los devolvía en el clic siguiente.
    """
    _inicial = {f"inp_{p}": 0.0 for p in list(PDF_PARAMS) + list(USER_ONLY)}
    _inicial.update(_CFG_INICIAL)
    for _k in [k for k in list(st.session_state.keys())
               if k.startswith("inp_") or k.startswith("cfg_")]:
        if _k in _inicial:
            st.session_state[_k] = _inicial[_k]
        else:
            st.session_state.pop(_k, None)
    for _k, _v in _inicial.items():
        st.session_state.setdefault(_k, _v)
    estado_vivo.tabla_nueva("sv")       # la matriz, nueva también para el navegador
    # ⚠️ El RESTO se REINICIA a su valor por defecto, NO se borra: hay lecturas por
    # atributo (st.session_state.last_pdf_name…) que lanzan AttributeError si falta la clave.
    st.session_state["pdf_extracted"] = {}
    st.session_state["last_pdf_name"] = None
    st.session_state["pdf_bytes"]     = None
    st.session_state["ns"]            = 2
    st.session_state["survey_df"]     = pd.DataFrame({c: [0.0] * 2 for c in SURVEY_COLS})
    st.session_state["calc_results"]  = None
    for _k in ("proyecto", "cliente", "ubicacion", "ingeniero", "modelo"):
        st.session_state[_k] = ""
    # v530: la solución activa y los pisos ya no tienen clave fija (una por cálculo).
    for _k in ("last_excel_id", "_calc_sig", "ns_msg", "rail_ref_msg", "sched_rows", "_sv_pdf_huella",
               "sched_start", "_rebuilt_from", "_rebuilt_campo", "_diag_pdf", "_sv_ns_obra", "_sv_omega_obra",
               "_sv_cw_pdf", "_sv_pdf_det", "_sv_sol_guardada"):          # v775
        st.session_state.pop(_k, None)
    # ⚠️ v751 · #33 del tracker: el «Drawings PDF» conserva su archivo entre pasadas, y al vaciar `last_pdf_name` se
    # volvía a LEER en esta misma pasada y lo rellenaba todo otra vez. Con una clave nueva nace vacío.
    st.session_state["_sv_pdf_gen"] = int(st.session_state.get("_sv_pdf_gen", 0)) + 1


def _survey_para_la_oficina(prj, params, matriz, resumen, usuario, grupo) -> str:
    """v625 · El survey del campo en una obra que YA tiene uno: no lo pisa. Se archiva como
    cálculo nuevo y la oficina decide (campana → Files de la obra → cargarlo en el Survey,
    donde solo sustituye al guardado si ella lo guarda).

    ⚠️ Los parámetros y la matriz van en un JSON en Drive: en `DataJSON` no caben (se corta a
    4800 caracteres) y lo cortado no se podría cargar. Sin Drive no se guarda: una fila sin
    archivo le pediría a la oficina decidir sobre algo que no está.

    Devuelve el ID del cálculo, o "" si no se guardó (y lo ha dicho)."""
    import json as _json
    if not (drive_store.is_configured() and drive_store.is_available()):
        st.error(t("It could not be saved: Drive is not connected, and this survey is filed "
                   "there. Your results are still here: try again in a moment."))
        return ""
    _cuando = clock.now().strftime("%Y-%m-%d_%H%M")
    res = toolruns.registrar(
        pid=str(prj.get("ID", "")), grupo=str(prj.get("Group", grupo)), herramienta="survey",
        resumen=resumen,
        datos={"por_decidir": True, "ns": params.get("NS")}, usuario=usuario,
        pdf=_json.dumps({"params": params, "matriz": matriz}, ensure_ascii=False,
                        default=str).encode("utf-8"),
        # ⚠️ v688 · con la obra, como lo demás de Files (v682): era «Survey_2026-11-17_0601_campo000.json», con la
        # cuenta y sin la obra. Quién lo guardó va en la fila (User) y en «Uploaded by».
        filename=f"Field_survey_{nombre_archivo(prj.get('Name'), 'project')}_{_cuando}.json", mime="application/json")
    if not (res.get("ok") and res.get("drive_id")):
        st.error(t("It could not be saved: {e}", e=res.get("error") or t("the file did not "
                                                                         "reach Drive")))
        return ""
    return str(res.get("id"))


# ═════════════════════════════════════════════════════════════════
# v652 · Las interpretaciones, SIEMPRE de la solución ACTIVA (C) y revisadas por la oficina antes del PDF (D)
# ═════════════════════════════════════════════════════════════════
# Decisión del usuario (08/11/2026): al elegir otra solución se rehacían diagramas, tabla y plomado, pero el texto seguía
# siendo el de la recomendada, y el PDF del cliente salía con números de una y texto de otra. Y si la IA fallaba, para
# reintentar había que recalcular (y volver a mandar el correo interno).
_IU_TITULOS = {"resumen": "Summary", "desplazamientos": "Shifts — written by the app from the calculation",
               "cortes": "Opening cuts — written by the app from the calculation",
               "implementacion": "Implementation steps", "verificacion": "Final checks"}


def _calc_ia(r) -> dict:
    """Lo que leen las dos interpretaciones, del cálculo guardado (con la solución ACTIVA en `best`)."""
    return {"limits": r.get("limits"), "analysis": r.get("analysis"), "optimizer_result": r.get("optimizer_result"),
            "bs_result": r.get("bs_result"), "survey_adj": r.get("survey_adj")}


def _ia_vieja(r) -> bool:
    """¿El texto es de OTRA solución que la activa? ⚠️ Solo si sabe de cuál es (`_sol`, desde v652)."""
    from core.interpretation import solucion_de
    iu = r.get("interpretation_user") or {}
    return "_sol" in iu and iu.get("_sol") != solucion_de(_calc_ia(r))


def _reescribir_ia(r) -> None:
    """Las dos, de nuevo, para la solución activa: sin recalcular y sin volver a mandar el correo interno."""
    _c = _calc_ia(r)
    r["interpretation"] = generate_interpretation(_c, r["all_params"])
    r["interpretation_user"] = generate_user_interpretation(_c, r["all_params"])
    r["_iu_v"] = int(r.get("_iu_v", 0) or 0) + 1


def _clave_iu(r, k) -> str:
    """Una caja por cálculo y por versión del texto: al reescribirlo nace OTRA (trampa 31: con la misma clave el
    navegador devolvería lo que tenía)."""
    return "sv_iu_%s_%s_%s" % (k, r.get("_n", 0), r.get("_iu_v", 0))


def _cajas_editadas(r) -> list:
    """v685 · Los títulos de las cajas del texto del cliente que la oficina CAMBIÓ: «Rewrite the interpretation» las
    sustituye (nacen otras, `_clave_iu`) y antes lo tiraba sin decirlo."""
    iu = r.get("interpretation_user") or {}
    out = []
    for k in USER_SCHEMA:
        v = st.session_state.get(_clave_iu(r, k))
        if v is not None and str(v).strip() != str(iu.get(k) or "").strip():
            out.append(t(_IU_TITULOS[k]))
    return out


def _iu_final(r) -> dict:
    """Lo que va al PDF y a la obra: lo que dejó la oficina en las cajas, o el texto tal cual si no se pintaron."""
    iu = dict(r.get("interpretation_user") or {})
    for k in USER_SCHEMA:
        v = st.session_state.get(_clave_iu(r, k))
        if v is not None:
            iu[k] = str(v).strip() or None
    return iu


def render_survey_tab(_ROL, _GRUPO):
    # v534 · Las entradas se conservan desde `app.py` en CADA pasada (`estado_vivo.pasada`):
    # hacerlo solo aquí las salvaba al pasar de «Survey data» a «Results», pero no al salir
    # del Survey — en esas pasadas esta función no corre. Se repite aquí por si alguien la
    # pinta sin pasar por `app.py`; es la MISMA lista, no una copia.
    estado_vivo.mantener()

    # ── Empezar de cero (se procesa ANTES de crear los widgets) ──
    if st.session_state.pop("_reset_survey", False):
        _limpiar_survey()
        # ⚠️ v751 · #33 del tracker: con una obra elegida, su plano volvía a rellenar los campos. Empezar de cero suelta
        # también la obra (ASIGNADO, para que el navegador lo vea: trampa 31). El campo no elige (manda su fichaje, o
        # su única obra): ahí la obra se queda, y se dice.
        if st.session_state.get("pl_prj_sv") not in (None, plan_ui.SIN_PROYECTO):
            st.session_state["pl_prj_sv"] = plan_ui.SIN_PROYECTO
        st.session_state["_sv_de_cero"] = True

    # ── Duplicar para el siguiente elevador (conserva parámetros, limpia la matriz) ──
    if st.session_state.pop("_dup_survey", False):
        _nsd = int(st.session_state.get("ns", 2))
        st.session_state["survey_df"]    = pd.DataFrame({c: [0.0] * _nsd for c in SURVEY_COLS})
        estado_vivo.tabla_nueva("sv")       # v542 · si no, las celdas tecleadas reaparecen
        st.session_state["calc_results"] = None
        for _k in ("_calc_sig", "sched_rows", "sched_start", "_diag_pdf", "_rebuilt_from", "_rebuilt_campo",
                   "_sv_sol_guardada"):          # v775 · la solución elegida era del ascensor anterior
            st.session_state.pop(_k, None)
        # v542 · Lo duplicado es para el SIGUIENTE ascensor: lo adopta la siguiente obra
        # (no empieza de cero al elegirla) y su plano manda. El selector del admin vuelve a
        # «sin proyecto» (asignado, para que el navegador lo vea) y se elige a propósito.
        estado_vivo.adoptar_siguiente("sv")
        if "pl_prj_sv" in st.session_state:
            st.session_state["pl_prj_sv"] = plan_ui.SIN_PROYECTO
        st.session_state["_dup_msg"] = True
        st.session_state["_fase_pending"] = "📝 Survey data"

    _pend = st.session_state.pop("_import_pending", None)
    if _pend:
        if _pend.get("df") is not None:
            st.session_state["survey_df"] = _pend["df"]
            estado_vivo.tabla_nueva("sv")   # v542 · si no, lo tecleado pisa lo importado
        if _pend.get("ns"):
            st.session_state["ns"] = int(_pend["ns"])
        for _k, _v in (_pend.get("params") or {}).items():
            st.session_state[f"inp_{_k}"] = float(_v)
        for _k, _v in (_pend.get("cfg") or {}).items():
            st.session_state[_k] = _v
        st.success(t(":material/check_circle: Matrix, parameters and settings loaded from the Excel file.")
                   if _pend.get("todo") else
                   t(":green[:material/check_circle:] Matrix loaded from the Excel file (the drawing's parameters are kept)."))

    # v681 · H13: la configuración guardada en la obra al reabrirla («Load this project into the Survey» y el Survey de
    # campo, `projects_ui._cargar_en_survey`). Va AQUÍ, antes de crear los controles, como la del Excel (regla v111): las
    # `cfg_*` son claves de controles que en la ficha de la obra no se pintan.
    for _k, _v in (st.session_state.pop("_cfg_pendiente_sv", None) or {}).items():
        st.session_state[_k] = _v

    if st.session_state.pop("_dup_msg", False):
        st.success(t(":material/summarize: Survey duplicated: parameters and configuration were kept. Enter the matrix for the next lift and calculate."))

    # Aviso cuando se llega desde "Reconstruir proyecto" (Mi grupo → detalle)
    # ⚠️ v688 · y si lo cargado es el Survey que guardó el CAMPO (Files → «Load it into the Survey»), lo dice: decía
    # «You loaded project C4 — …», igual que al cargar el de la obra, con los dos en juego (visto cerrando el ciclo 4).
    _campo_sv = st.session_state.get("_rebuilt_campo") if st.session_state.get("_rebuilt_from") else None
    if _campo_sv:
        st.info(t(":material/download: You loaded the survey that **{q}** saved from the field on **{c}** for **{x}**. "
                  "Press **:material/play_arrow: Calculate** to see its results: the project's survey only changes "
                  "if you then save this one.",
                  q=_campo_sv.get("quien", ""), c=_campo_sv.get("cuando", ""), x=st.session_state['_rebuilt_from']))
    elif st.session_state.get("_rebuilt_from"):
        st.info(t(":material/download: You loaded project **{x}**. Press "
                  "**:material/play_arrow: Calculate** to regenerate diagrams and reports.",
                  x=st.session_state['_rebuilt_from']))

    # ── Cerrar el ciclo: llevar al proyecto ──
    # v542 · Arriba, y no junto al botón de guardar: al guardarse en un proyecto el survey
    # empieza de cero, y el botón para ir al proyecto tiene que seguir a mano.
    _pc = st.session_state.get("_prj_creado")
    if _pc:
        _c1, _c2 = st.columns([3, 1])
        # v590 · Ya no repite el «guardado» (lo dice el aviso de `flash`, verde, encima):
        # aquí queda lo que ese aviso no dice, y el botón, que sigue a mano.
        _c1.caption(t(":material/cleaning_services: This survey was cleared so the next one "
                      "starts from zero — **{x}** keeps the one you saved.",
                      x=f"{_pc['id']} · {_pc['nombre']}"))
        if _c2.button(t("Open project ➜"), width="stretch",
                      key="ir_al_proyecto"):
            st.session_state["_prjsel_pending"] = _pc["id"]
            # v299: la nav vieja (`_nav_pending` + el radio `main_nav`) se
            # borró; el salto va por el mecanismo de la shell. Cada rol
            # tiene su sección de proyectos: el propietario dentro de
            # Administración, el administrador en la suya.
            st.session_state["_admin_nav_pending"] = (
                ("administracion", "📁 Proyectos") if _ROL == "owner"
                else ("proyectos", "📊 Proyectos"))
            st.session_state.pop("_prj_creado", None)
            st.rerun()

    # ── Identificación del proyecto ───────────────────────
    # NO se teclea: el survey alimenta un proyecto que YA existe (v135) y ese
    # proyecto trae proyecto/cliente/ubicación/ingeniero. Se toman de él al
    # elegirlo (en el selector del plano, más abajo) y se usan en el informe.
    # En modo «sin proyecto» el informe va sin ellos.
    with st.expander(t(":material/cleaning_services: Start a new survey"), key="exp_sv_nuevo"):
        st.caption(t("Clears the project choice, parameters, matrix, configuration and results of this session. It does not affect projects already saved."))
        if st.button(t(":material/cleaning_services: Clear everything and start over"), key="btn_reset_survey"):
            st.session_state["_reset_survey"] = True
            # v682 · no decía nada al terminar (ciclo 4)
            flash.info(t(":material/cleaning_services: Survey cleared: parameters, matrix, configuration and results "
                         "start from zero."))
            st.rerun()

    # ══════════════════════════════════════════════════════

    # ══════════════════════════════════════════════════════
    # FASES DEL SURVEY: 📝 Datos (pasos 1-3) · 📊 Resultados (4-7)
    # ══════════════════════════════════════════════════════
    # El cambio de fase se aplica ANTES de crear el radio (no se puede escribir la
    # clave de un widget ya instanciado).
    _fp = st.session_state.pop("_fase_pending", None)
    if _fp:
        st.session_state["survey_fase"] = _fp
    _FASE_DATOS, _FASE_RES = "📝 Survey data", "📊 Resultados e informes"
    _fase = st.radio(t("Phase"), [_FASE_DATOS, _FASE_RES], horizontal=True,
                     format_func=lambda o: {_FASE_DATOS: t(":material/edit: Survey data"),
                                            _FASE_RES: t(":material/insights: Results and reports")}.get(o, o),
                     key="survey_fase", label_visibility="collapsed")
    st.markdown("---")

    # Helper: highlight para DataFrames de Streamlit
    # ══════════════════════════════════════════════════════
    def make_highlighter(lim_map, min_vals, max_vals, cut_cols, ctrl_in_frame_, ctrl_side_):
        """Devuelve una función que aplica CSS de highlight a un DataFrame."""
        def _highlight(df):
            styles = pd.DataFrame("", index=df.index, columns=df.columns)
            total_rows = len(df)
            for ri_off, idx in enumerate(df.index):
                for col in df.columns:
                    if col not in lim_map:
                        continue
                    val = df.at[idx, col]
                    state = cell_state(
                        value       = val,
                        col         = col,
                        lim         = lim_map[col],
                        min_val     = min_vals.get(f"MIN_{col}"),
                        max_val     = max_vals.get(f"MAX_{col}"),
                        in_cut_cols = col in cut_cols,
                        ctrl_applies= ctrl_applies_to_cell(ri_off, total_rows, col, ctrl_in_frame_, ctrl_side_),
                    )
                    styles.at[idx, col] = streamlit_style(state)
            return styles
        return _highlight

    # ══════════════════════════════════════════════════════
    def _survey_signature():
        """Huella de las entradas (parámetros + configuración + matriz).
        Si cambia respecto al último cálculo, los resultados en pantalla están obsoletos."""
        _c = _cfg_from_state()
        import hashlib, json as _json
        base = {
            "params": {p: st.session_state.get(f"inp_{p}", 0.0)
                       for p in list(PDF_PARAMS) + list(USER_ONLY.keys())},
            "cfg": [_c["omega_side"], _c["offset_side"], _c["wall_limiting"], _c["wall_stop"], _c["wall_side"],
                    _c["ctrl_in_frame"], _c["ctrl_side"], _c["ns"]],
            "matriz": st.session_state.survey_df.to_dict("records"),
        }
        return hashlib.md5(_json.dumps(base, sort_keys=True, default=str).encode()).hexdigest()

    def _calc_desactualizado() -> bool:
        """v761 · A8 · ¿Lo calculado es de OTRAS entradas? (la huella del último cálculo no es la de ahora)."""
        return bool(st.session_state.get("_calc_sig")) and st.session_state["_calc_sig"] != _survey_signature()

    def _leyenda_matriz():
        """Clave de color de las tablas.

        Se quito del sidebar en v93 y nunca se repuso: desde entonces las celdas
        salian coloreadas sin que nada explicara que significan. Usa las MISMAS
        palabras que los planos ("fuera de limite") para que tabla y dibujo se
        lean como un solo lenguaje.
        """
        # v590 · los textos por `t()` (iban sueltos dentro del HTML)
        _cuad = ('<span style="display:inline-block;width:11px;height:11px;background:{c};'
                 'border-radius:2px;vertical-align:-1px"></span> ')
        st.markdown(
            '<div style="display:flex;flex-wrap:wrap;gap:14px;align-items:center;font-size:12px;'
            'color:#5f6b7a;margin:-6px 0 10px 2px">'
            f'<span>{_cuad.format(c="#c0392b")}{t("out of limit — the most critical value in its column")}</span>'
            f'<span>{_cuad.format(c="#f1948a")}{t("out of limit")}</span>'
            f'<span>{_cuad.format(c="#e67e22")}{t("needs cutting (OR/OL)")}</span>'
            '<span style="opacity:.85">'
            + t("WR·WL·FR·FL fail <b>below</b> the limit; OR·OL fail <b>above</b> it.")
            + '</span></div>', unsafe_allow_html=True)

    def _render_survey_results(r):
        """Dibuja TODOS los resultados del cálculo leyendo de `calc_results`.

        Vive FUERA del botón a propósito: antes todo esto se dibujaba dentro del
        `if st.button("Calcular")`, así que cualquier interacción posterior (cambiar
        un dato, descargar un informe, abrir un desplegable) borraba los resultados
        y obligaba a recalcular. Ahora persisten entre reruns.
        """
        all_params = r["all_params"]
        limits     = r["limits"]
        analysis   = r["analysis"]
        lim_map    = r["lim_map"]
        opt_result = r.get("optimizer_result") or {}
        # ⚠️ v530 · La solución activa y los pisos del diagrama llevan una clave POR CÁLCULO
        # (`_n`, ver `_do_calculo`). Tras un cálculo nuevo nacen como widgets NUEVOS y el
        # navegador no tiene nada guardado para ellos, así que enseña lo que se usa. Hasta
        # v529 se borraban con `pop`: el servidor volvía a los de por defecto y el navegador
        # seguía enseñando —y DEVOLVIENDO en el siguiente clic— la selección anterior. Ni
        # asignar antes de pintar basta: «Recalculate» corta la pasada con `st.rerun()` antes
        # de pintarlos, y los pisos ni siquiera están en pantalla en la pasada siguiente.
        _n_calc = r.get("_n", 0)
        bs_result  = r.get("bs_result") or {}
        plumb_res  = r.get("plumb")
        interpretation = r.get("interpretation") or {}

        survey_adj_df = r["survey_adj"]
        survey_adj    = survey_adj_df.to_dict("records")
        wall_limiting_ = bool(all_params.get("WALL_LIMITING"))
        ctrl_in_frame_ = bool(all_params.get("CTRL_IN_FRAME"))
        ctrl_side_     = all_params.get("CTRL_SIDE")
        cut_cols       = ["OR", "OL"] if not wall_limiting_ else []
        min_vals = {f"MIN_{c}": analysis[f"MIN_{c}"] for c in SURVEY_COLS}
        max_vals = {f"MAX_{c}": analysis.get(f"MAX_{c}", analysis[f"MIN_{c}"]) for c in SURVEY_COLS}
        highlight = make_highlighter(lim_map, min_vals, max_vals, cut_cols,
                                     ctrl_in_frame_, ctrl_side_)

        # ── Resumen ejecutivo: lo importante de un vistazo ──
        _b = opt_result.get("best")
        if _b:
            _off = int(_b.get("total_off", 0))
            _cols_off = [c for c in SURVEY_COLS if (_b.get("off_by_col") or {}).get(c, 0)]
            _nsol = len(opt_result.get("all_solutions", []))
            # ⚠️ v590 · ACTIVAS (eran `st.metric`, pasivas): cada cifra lleva al INICIO de lo
            # que resume — el desplazamiento a la plomada, lo fuera de límite a los pisos con
            # problemas, las soluciones a la optimización.
            # v763 · RL y FB van en pasos de 0.5 desde un radio que puede llevar centésimas (−3.25, −2.75…): con
            # `cota`, los decimales que tienen (A4; `:+.1f` daba «-3.2» con un −3.25 calculado)
            _K = [("rl", t("Lateral (RL)"), f"{cota(_b['rl'], 1, signo=True)} mm", t("see the plumb setting"),
                   "cpx_sv_plomo"),
                  ("fb", t("Front (FB)"), f"{cota(_b.get('fb_applied', _b['fb']), 1, signo=True)} mm",
                   t("see the plumb setting"), "cpx_sv_plomo"),
                  ("off", t("Out of limit"), str(_off),
                   t("in {c}", c=", ".join(_cols_off)) if _cols_off else t("all within limit"),
                   "cpx_sv_planta"),
                  ("sol", t("Optimal solutions"), str(_nsol), t("see them all"), "cpx_sv_opt")]
            st.markdown(T.por_fila("cpx_sv_kpis", 4)
                        + ("<style>.st-key-cpxkpi_sv_off button{border-left-color:#c0392b!important}"
                           "</style>" if _off else ""), unsafe_allow_html=True)
            with st.container(key="cpx_sv_kpis"):
                for _col, (_s, _l, _v, _pie, _dest) in zip(st.columns(len(_K)), _K):
                    if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_sv_{_s}",
                                   width="stretch", help=t("Go to it")):
                        if _s == "off":
                            # el radio de los pisos se pinta MÁS ABAJO: aún se puede asignar
                            st.session_state["diag_modo"] = "With issues"
                        st.session_state[f"_bajar_{_dest}"] = True
                        st.rerun()
            if _off == 0:
                st.success(t(":material/check_circle: Solution found **with no values out of limit**."))
            else:
                # v590 · con su plural y por `t()` (era un f-string con «value(s)»)
                st.warning((t(":material/warning: The active solution leaves **1 value out of limit**")
                            if _off == 1 else
                            t(":material/warning: The active solution leaves **{n} values out of "
                              "limit**", n=_off))
                           + (t(" in: **{c}**.", c=", ".join(_cols_off)) if _cols_off else "."))
        else:
            st.error(t(":material/cancel: No valid combination was found with these parameters."))

        with st.expander(t("Calculated parameters"), icon=":material/calculate:", expanded=False):
            st.dataframe(
                pd.DataFrame([
                    # v537 · TODO texto: con números y letras mezclados («L») la tabla no
                    # pasaba a Arrow, Streamlit la arreglaba sola y dejaba una traza de error
                    # en los logs en cada cálculo (vista en los del Cloud).
                    {"Parameter": k, "Valor": str(round(v, 3)) if isinstance(v, (int, float))
                     else str(v)}
                    for k, v in limits.items()
                ]),
                width="stretch", hide_index=True
            , column_config=tabla.cfg())

        st.subheader(t("Adjusted SURVEY matrix"))
        # v534 · Sin `format`, un Styler manda cada número con SEIS decimales («76.000000»): la
        # matriz no cabía y había que desplazarla de lado para leer un milímetro.
        # v682 · numerada como las paradas (1…NS), como la matriz de entrada (H5, visto verificando v681: decía 0…11)
        st.dataframe(_por_paradas(survey_adj_df).style.apply(highlight, axis=None).format(_cota1),
                     width="stretch", column_config=tabla.cfg())
        _leyenda_matriz()

        st.subheader(t("Column summary — initial state"))
        summary = []
        for col in SURVEY_COLS:
            lim_c = lim_map[col]
            _rc = LM.resumen_columna([x[col] for x in survey_adj], col, lim_c, all_params)         # v775 · SUR-15
            viols = [str(x) for x in _rc["pisos"]]
            ext = round(analysis.get(f"MAX_{col}", analysis[f"MIN_{col}"]), 2) \
                  if col in OR_OL_COLS else round(analysis[f"MIN_{col}"], 2)
            summary.append({
                "Columna":             col,
                "Limit (mm)":         round(lim_c, 2),
                "Out of limit":        len(viols),
                "Niveles incumplidos": ", ".join(viols) if viols else "—",
                "Min / Max (mm)":      ext,
                "Diferencia (mm)":     round(analysis[f"DIF_{col}"], 2),
            })
        st.dataframe(pd.DataFrame(summary), width="stretch", hide_index=True, column_config=tabla.cfg())

        st.info(t(
            "**MAX OFF RL:** {a} mm  |  **MAX OFF FB:** {b} mm  |  **BC_CALC:** {c} mm  |  "
            "**DIF TSW-FS:** {e} mm  |  **FB max. backwards:** {f} mm",
            a=f"{analysis['MAX_OFF_RL']:.2f}", b=f"{analysis['MAX_OFF_FB']:.2f}",
            c=f"{limits.get('BC_CALC', 0):.2f}", e=f"{limits.get('DIF_TSW_FS', 0):.2f}",
            f=f"{limits.get('FB_MAX_BACK', 0):.2f}"))

        # ── Optimización ──────────────────────────────────────
        # v590 · destino de la cifra «Optimal solutions» (el bloque ENVUELVE el título)
        from core import projects_ui as _PU
        with st.container(key="cpx_sv_opt"):
            _PU._bajar_a("cpx_sv_opt", "_bajar_cpx_sv_opt", bloque="start")
            st.subheader(t(":material/search: Optimisation"))
        best          = opt_result.get("best")
        all_solutions = opt_result.get("all_solutions", [])
        step_log      = opt_result.get("step_log", [])

        if best:
            # v590 · con sus plurales y por `t()` (decía «10 optimal solution(s) with 8 value(s)»)
            _nb = int(best["total_off"])
            st.success(
                ":green[:material/check_circle:] "
                + (t("Found **1 optimal solution**") if len(all_solutions) == 1
                   else t("Found **{n} optimal solutions**", n=len(all_solutions)))
                + " " + (t("with **1 value out of limit**") if _nb == 1
                         else t("with **{n} values out of limit**", n=_nb)))
            # ⚠️ v530 · El ORDEN sale de la RECOMENDADA del cálculo, que no cambia, y no de la
            # ACTIVA. Hasta v529 se ordenaba con la activa primero: al elegir otra, la lista se
            # reordenaba y la POSICIÓN guardada en el desplegable pasaba a señalar OTRA
            # solución, que el código tomaba como una elección nueva, y vuelta a empezar — un
            # bucle de pasadas sin fin desde el 19/07. Medido con el survey real: más de 25
            # pasadas seguidas eligiendo la 2.ª o la 3.ª (`verif_v530`).
            _reco = opt_result.setdefault("recomendada", best)
            reco_pair = (_reco["rl"], _reco["fb"])
            sorted_solutions = sorted(
                all_solutions,
                key=lambda s: (
                    0 if (s["rl"], s["fb"]) == reco_pair else 1,
                    abs(s["rl"]) + abs(s.get("fb_applied", s["fb"]))
                )
            )

            # ── Solución ACTIVA: el optimizador propone, pero decide el ingeniero ──
            # La activa se busca por IDENTIDAD (es el mismo dict que se eligió) y solo si no
            # aparece, por su par RL/FB: dos soluciones con el mismo par no pueden confundirse.
            _idx_act = next((k for k, s in enumerate(sorted_solutions) if s is best),
                            next((k for k, s in enumerate(sorted_solutions)
                                  if (s["rl"], s["fb"]) == (best["rl"], best["fb"])), 0))
            if len(sorted_solutions) > 1:
                # ⚠️ .1f obligatorio: el optimizador barre en pasos de 0.5 mm, así que
                # RL/FB pueden ser x.5. Con .0f, RL −6.0 y RL −6.5 daban la MISMA
                # etiqueta y las soluciones no se podían distinguir en el desplegable.
                # v534 · «fuera» salía en español en el desplegable (un trozo de f-string,
                # invisible para las redes de i18n). Con placeholder, como pide `t()`.
                _lbl = [f"RL {cota(s['rl'], 1, signo=True)} · FB {cota(s.get('fb_applied', s['fb']), 1, signo=True)} · "
                        + t("{n} out of limit", n=s["total_off"]) for s in sorted_solutions]
                _sel = st.selectbox(
                    t(":material/star: Active solution — used in diagrams, plumb setting and reports"),
                    range(len(_lbl)), index=_idx_act, format_func=lambda k: _lbl[k],
                    key=f"sol_activa_{_n_calc}",
                )
                if _sel != _idx_act:
                    _nueva = sorted_solutions[_sel]
                    r["optimizer_result"]["best"] = _nueva
                    st.session_state["_sv_sol_guardada"] = None        # v775 · ya no manda la guardada en la obra
                    try:   # el plomado depende del desplazamiento → recalcular
                        r["plumb"] = compute_plumb(
                            {"BKS": all_params["BKS"],  "RAIL": all_params["RAIL"],
                             "TKSW": all_params["TKSW"],
                             "LengthTemplate": all_params.get("LengthTemplate", 0.0),
                             "SF1": all_params["SF1"], "SF2": all_params["SF2"],
                             "BSR": all_params["BSR"], "BS": all_params["BS"]},
                            survey_disp={"rl": _nueva["rl"], "fb": _nueva["fb_applied"]})
                    except Exception:
                        r["plumb"] = None
                    st.rerun()

                with st.expander(t("Compare solutions side by side"), icon=":material/compare:", expanded=False):
                    _comp = []
                    for k, s in enumerate(sorted_solutions):
                        _obc = s.get("off_by_col", {}) or {}
                        _comp.append({
                            "": t("active") if k == _idx_act else "",   # v590 · era «activa»
                            "#": k + 1, "RL": s["rl"], "FB": s["fb"],
                            "FB aplic.": s.get("fb_applied", s["fb"]),
                            "Fuera": s["total_off"],
                            **{c: _obc.get(c, 0) for c in SURVEY_COLS},
                        })
                    st.dataframe(pd.DataFrame(_comp), hide_index=True, width="stretch", column_config=tabla.cfg())
            # v775 · SUR-16: con una errata son miles, y cada una son dos tablas. La activa va siempre
            _detalle = [k for k in range(len(sorted_solutions)) if k < _TOPE_DETALLE or k == _idx_act]
            if len(sorted_solutions) > len(_detalle):
                st.caption(t("{n} solutions tie: the {k} with the smallest shift are detailed here; the list above has them all.",
                             n=len(sorted_solutions), k=_TOPE_DETALLE))
            for idx_sol in _detalle:
                sol = sorted_solutions[idx_sol]
                # ⚠️ v530 · La estrella y el desplegado van con la ACTIVA, como siempre; hasta
                # v529 la activa iba primera, ahora el orden es fijo y puede estar en cualquiera.
                is_best   = idx_sol == _idx_act
                fb_ap     = sol.get("fb_applied", sol["fb"])
                # v590 · «FB applied» (salía «FB aplic.» en el título de la solución)
                fb_suffix = ("  |  " + t("FB applied = {x} mm", x=cota(fb_ap, 1))      # v763 · A4
                             if abs(fb_ap - sol["fb"]) > 0.01 else "")
                sol_label = (f"{':material/star: ' if is_best else ''}{t('Solution')} {idx_sol+1} — "
                             f"RL = {cota(sol['rl'], 1, signo=True)} mm  |  FB = {cota(sol['fb'], 1, signo=True)} mm{fb_suffix}")
                with st.expander(sol_label, expanded=is_best):
                    sol_df  = pd.DataFrame(sol["matrix"])
                    sol_min = {f"MIN_{c}": min(sol_df[c]) for c in SURVEY_COLS}
                    sol_max = {f"MAX_{c}": max(sol_df[c]) for c in SURVEY_COLS}
                    # ⚠️ v681 · H3 del ciclo 4 (decidido por el usuario): con muro limitante TAMBIÉN se cortan las
                    # aperturas, todas menos la del muro. Las columnas de corte salen en los dos casos, con la MISMA
                    # definición que el informe del cliente (`interpretation.cortes_por_piso`: el muro nunca, y el
                    # último piso contra el límite reducido del controlador, como aquí antes).
                    from core.interpretation import cortes_por_piso as _cpp
                    _cps = {c["piso"]: c for c in _cpp(limits, sol, all_params)}
                    # v537 · en texto, por lo mismo: «» y números mezclados.
                    sol_df.insert(3, "CUT OR", [cota(_cps[i + 1]['cortar_OR_mm'], 1)                # v763 · A4
                                                if _cps.get(i + 1, {}).get("cortar_OR_mm") else ""
                                                for i in range(len(sol_df))])
                    sol_df.insert(7, "CUT OL", [cota(_cps[i + 1]['cortar_OL_mm'], 1)
                                                if _cps.get(i + 1, {}).get("cortar_OL_mm") else ""
                                                for i in range(len(sol_df))])
                    sol_highlighter = make_highlighter(lim_map, sol_min, sol_max, cut_cols,
                                                       ctrl_in_frame_, ctrl_side_)
                    st.dataframe(_por_paradas(sol_df).style.apply(sol_highlighter, axis=None).format(_cota1),
                                 width="stretch", column_config=tabla.cfg())        # v682 · 1…NS
                    _leyenda_matriz()
                    st.caption(t("CUT OR / CUT OL: how much to cut if OR/OL exceeds the limit (OR/OL − LIMIT). Positive = a cut is needed. Blank = within the limit."))
                    if wall_limiting_:
                        # v681 · H3: el muro, nunca como corte; lo que se hizo con él, dicho
                        from core.interpretation import muro_de as _mdf, texto_muro as _txm
                        if _mdf(all_params):
                            st.caption(t(":material/block: {x}", x=_txm(_mdf(all_params), sol)))
                    from core.interpretation import muro_librado as _mlib
                    sol_sum = []
                    for col in SURVEY_COLS:
                        lim_c = lim_map[col]
                        # v775 · SUR-15: con el −70 del controlador en el último piso, como cuenta el optimizador
                        _rc = LM.resumen_columna([x[col] for x in sol["matrix"]], col, lim_c, all_params, _mlib(all_params, sol))
                        ext_c, dif_c, viols_s = _rc["extremo"], _rc["dif"], [str(x) for x in _rc["pisos"]]
                        off_c = len(viols_s)
                        lbl   = "Máximo (mm)" if col in OR_OL_COLS else "Mínimo (mm)"
                        sol_sum.append({
                            "Columna":       col,
                            "Limit (mm)":   round(lim_c, 2),
                            "Out of limit":  off_c,
                            "Niveles":       ", ".join(viols_s) if viols_s else "—",
                            lbl:             round(ext_c, 2),
                            "Diff vs Limit": round(dif_c, 2),
                        })
                    st.dataframe(pd.DataFrame(sol_sum), width="stretch", hide_index=True, column_config=tabla.cfg())

            # El log expone la traza del optimizador (pasos, descartes y por que).
            # Es logica propietaria: misma regla que ya aplica el agente IA y que
            # excluye el informe del cliente. Solo el propietario lo ve.
            if _ROL == "owner":
                with st.expander(t("Optimiser log ({n} steps evaluated)", n=len(step_log)), icon=":material/list_alt:", expanded=False):
                    valid_steps  = [s for s in step_log if s.get("status") == "VALID"]
                    skip_steps   = [s for s in step_log if s.get("status") == "SKIP"]
                    skip_phys    = [s for s in skip_steps if s.get("skip_type", "").startswith("physical")]
                    skip_wall    = [s for s in skip_steps if s.get("skip_type") == "wall"]
                    skip_frame   = [s for s in skip_steps if s.get("skip_type") == "frame_opening"]
                    st.caption(t(
                        "Valid: {a}  |  Skipped for physical limit (RL/FB): {b}  |  "
                        "Skipped for the wall: {c}  |  Skipped for a blocked opening: {e}",
                        a=len(valid_steps), b=len(skip_phys), c=len(skip_wall), e=len(skip_frame)))
                    if valid_steps:
                        opt_pairs = {(s["rl"], s["fb"]) for s in all_solutions}
                        best_p    = (best["rl"], best["fb"])
                        log_rows  = []
                        for s in valid_steps:
                            obc  = s.get("off_by_col", {})
                            pair = (s["rl"], s["fb"])
                            if pair == best_p:        estado = "SELECTED"
                            elif pair in opt_pairs:   estado = "OPTIMAL"
                            else:                     estado = ""
                            log_rows.append({
                                "RL": s["rl"], "FB": s["fb"],
                                "FB aplic.": s.get("fb_applied", s["fb"]),
                                "Total OFF": s["total_off"],
                                "WR": obc.get("WR", 0), "FR": obc.get("FR", 0),
                                "OR": obc.get("OR", 0), "WL": obc.get("WL", 0),
                                "FL": obc.get("FL", 0), "OL": obc.get("OL", 0),
                                "Status": estado,
                            })
                        log_rows = (
                            [x for x in log_rows if x["Status"] == "SELECTED"] +
                            [x for x in log_rows if x["Status"] == "OPTIMAL"] +
                            [x for x in log_rows if x["Status"] == ""]
                        )
                        df_log = pd.DataFrame(log_rows)
                        def _hl(row):
                            if row["Status"] == "SELECTED":
                                return ["background-color:#7b5c00;color:white;font-weight:bold"] * len(row)
                            if row["Status"] == "OPTIMAL":
                                return ["background-color:#1a3a2a;color:#a8e6cf"] * len(row)
                            return [""] * len(row)
                        st.dataframe(df_log.style.apply(_hl, axis=1).format(_cota1),
                                     width="stretch", hide_index=True, column_config=tabla.cfg())
        else:
            st.error(t("No valid combination was found."))

        # ── Diagrama físico — planta por piso ─────────────────
        with st.container(key="cpx_sv_planta"):     # v590 · destino de «Out of limit»
            _PU._bajar_a("cpx_sv_planta", "_bajar_cpx_sv_planta", bloque="start")
            st.subheader(t(":material/architecture: Positioning diagram — plan view per floor"))
        st.caption(t("Top view of how the car fits in the shaft on each floor (matrix of the selected solution). Green = within limit, orange = at the limit, red = out."))
        if best and best.get("matrix"):
            n_floors = len(best["matrix"])
            _prob = floors_with_issues(best, lim_map, ctrl_in_frame_, ctrl_side_, all_params)    # v761 · el límite efectivo

            with st.expander(t("Isometric view of the shaft"), icon=":material/view_in_ar:", expanded=False):
                incrustar.dibujo(shaft_iso_svg(all_params, limits, best, n_floors, lim_map,
                                  proyecto=str(st.session_state.get("proyecto", ""))), 730)

            # ⚠️ Se comparan abajo → se traduce el display, no la opción.
            _MODO = {"With issues": "With issues", "Todos": "All", "Elegir": "Choose"}
            _modo = st.radio(
                t("Floors to show"),
                list(_MODO), format_func=lambda o: t(_MODO[o]),
                horizontal=True, key="diag_modo", label_visibility="collapsed",
            )
            if _modo == "With issues":
                _floors = _prob or list(range(n_floors))
                st.caption(t("Showing {a} of {b} floors", a=len(_floors), b=n_floors)
                           + ("" if _prob else t(" (none has any issue: all are shown)")))
            elif _modo == "Todos":
                _floors = list(range(n_floors))
            else:
                # ⚠️ v530 · Clave por cálculo, como la solución activa (ver arriba).
                _floors = st.multiselect(
                    t("Floors"), list(range(n_floors)),
                    default=_prob[:1] or [0], key=f"diag_pisos_{_n_calc}",
                    format_func=lambda i: t("Floor {n}", n=i + 1),
                )
            if _floors:
                incrustar.dibujo(
                    render_floor_plans_html(all_params, limits, best, lim_map,
                                            ctrl_in_frame_, ctrl_side_, floors=_floors),
                    min(500 * len(_floors) + 20, 8000), scroll=True)
                # Exportar los diagramas sueltos (para mandar a obra sin el informe)
                # ⚠️ v761 · A8 (Codex ZL05): con el cálculo desactualizado, el PDF esperaba a recalcular; y A1: lo
                # preparado va con su huella (el cálculo, las plantas elegidas y las entradas), o se ofrecía otro
                from core import preparado as _PREP
                _viejo_d = _calc_desactualizado()
                _h_diag = lambda: _PREP.huella(r.get("_n"), best.get("rl"), best.get("fb"),     # noqa: E731
                                               list(_floors), _survey_signature())
                if st.button(t(":material/picture_as_pdf: Prepare a PDF of these diagrams"), key="btn_diag_pdf",
                             disabled=_viejo_d):
                    with st.spinner(t("Generating the diagrams PDF...")):
                        _PREP.guardar("_diag_pdf", floor_plans_pdf(
                            all_params, limits, best, lim_map, ctrl_in_frame_, ctrl_side_,
                            floors=_floors,
                            titulo=_d("Positioning diagrams — {x}",
                                      x=all_params.get('PROYECTO') or 'Survey')), _h_diag())
                _dpdf, _dcad, _ = _PREP.vigente("_diag_pdf", _h_diag)
                if _dpdf and not _viejo_d:
                    st.download_button(t(":material/download: Download diagrams (PDF)"),
                                       data=_dpdf,
                                       file_name="positioning_diagrams.pdf",
                                       mime="application/pdf", key="dl_diag_pdf")
                elif _dcad:
                    st.caption(t(":material/update: The floors or the calculation changed since you prepared the "
                                 "PDF: prepare it again."))

        # ── BSR vs BS ─────────────────────────────────────────
        st.subheader(t(":material/straighten: BSR vs BS analysis"))
        if not bs_result.get("needed"):
            st.success(t("BSR ≥ BS — no shaft adjustment is needed."))
        elif bs_result.get("step") is None:
            st.error(t("No step was found. DIF BS = {x} mm", x=cota(bs_result.get('dif_original'), 1)))    # v763 · A4
        else:
            st.success(t(":green[:material/check_circle:] Step: **{s} mm**  |  Range: **{r}**  |  "
                         "Zone: **{z}**", s=cota(bs_result['step'], 1), r=bs_result['range'],
                         z=bs_result['range_name']))

        # ── Plomado definitivo (con el desplazamiento del survey) ──
        with st.container(key="cpx_sv_plomo"):      # v590 · destino de RL y FB
            _PU._bajar_a("cpx_sv_plomo", "_bajar_cpx_sv_plomo", bloque="start")
            st.subheader(t(":material/straighten: Final plumb setting (from the survey)"))
        st.caption(t("Plumb layout with the shifts the survey worked out. The assembly (plumb points + theoretical walls + template) moves; the real walls stay fixed (zero axis = real left wall)."))
        if plumb_res and best:
            st.info(t("Shift applied:  lateral (rl) = **{a} mm**  ·  front (fb) = **{b} mm**.",
                      a=cota(best['rl'], 1), b=cota(best['fb_applied'], 1)))       # v763 · A4
            pm1, pm2, pm3 = st.columns(3)
            pm1.metric(t("DBP"),  f"{cota(plumb_res['dbp'], 1)} mm")
            pm2.metric(t("DBPW"), f"{cota(plumb_res['dbpw'], 1)} mm")
            pm3.metric("RW",   f"{cota(plumb_res['rw'], 1)} mm")
            # v597 · las posiciones con UN decimal, como las cifras de arriba y los dibujos
            st.dataframe(pd.DataFrame(plumb_table(plumb_res)),
                         width="stretch", hide_index=True,
                         column_config=tabla.cfg(extra={"X inicial (mm)": tabla.mm1(t("X start (mm)")),
                                                        "X final (mm)": tabla.mm1(t("X end (mm)"))}))
            _pr_ = str(st.session_state.get("proyecto", ""))
            _bs = plumb_res.get("bs_check") or {}
            if _bs and not _bs.get("ok", True):
                st.error(t(
                    ":orange[:material/warning:] **BS does not add up:** the drawing says **{a}** but "
                    "SF1+BKS+2·RAIL+SF2 = **{b}** (diff {c} mm). The fit uses (BSR−BS)/2, so with "
                    "this mismatch the plumb points end up in the wrong place. Check BS, SF1, SF2, "
                    "BKS or RAIL.", a=cota(_bs['bs_plano']), b=cota(_bs['bs_componentes']),
                    c=cota(_bs['dif'], signo=True)))   # v762 · A4
            incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                + plumb_svg(plumb_res, proyecto=_pr_) + '</body></html>', 500)
            _v3d, _vfi = st.columns(2)
            with _v3d.expander(t("3D views of the setting out"), icon=":material/view_in_ar:", expanded=False):
                incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                    + plumb_iso_svg(plumb_res, proyecto=_pr_) + '</body></html>', 650)
                incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                    + plumb_detail_svg(plumb_res, proyecto=_pr_) + '</body></html>', 500)
            with _vfi.expander(t("Setting-out card (for site)"), icon=":material/assignment:", expanded=False):
                st.caption(t("The numbers to measure with a tape. Print it or open it on your phone."))
                incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                    + plumb_card_svg(plumb_res, proyecto=_pr_) + '</body></html>', 430)
            st.markdown(t("**:material/straighten: On-site check — plumb ↔ real wall distances**"))
            st.dataframe(pd.DataFrame(plumb_checks(plumb_res)),
                         width="stretch", hide_index=True,
                         column_config=tabla.cfg(extra={"Distancia (mm)": tabla.mm1(t("Distance (mm)"))}))
            if float(all_params.get("LengthTemplate", 0.0)) <= 0:
                st.info(t(":material/lightbulb: Enter **LengthTemplate** in the parameters to see the full template (point P, cuts C1/C2 and diagonals)."))
        else:
            st.caption(t("It will be shown once the survey finds a valid solution."))

        # ── Estado de las interpretaciones IA ─────────────────
        if not interpretation.get("_ok"):
            st.error(t(
                ":orange[:material/warning:] **The technical interpretation could not be "
                "generated:** {e}\n\nThe reports **require** the AI interpretation. Check that "
                "`ANTHROPIC_API_KEY` is configured in the **Streamlit Cloud Secrets**.",
                e=interpretation.get('_error')))

    def _do_calculo():

        # Snapshot del survey ANTES de hacer cualquier ajuste
        _c = _cfg_from_state()
        # v590 · Un cálculo nuevo deja viejo el aviso «guardado en …» de arriba.
        st.session_state.pop("_prj_creado", None)
        survey_original_input = st.session_state.survey_df.copy()

        # Build de parámetros
        all_params = {p: st.session_state.get(f"inp_{p}", 0.0) for p in list(PDF_PARAMS) + list(USER_ONLY.keys())}
        all_params["OMEGA_SIDE"]    = _c["omega_side"]
        all_params["WALL_LIMITING"] = _c["wall_limiting"]
        all_params["WALL_STOP"]     = _c["wall_stop"]
        all_params["WALL_SIDE"]     = _c["wall_side"]
        all_params["OFFSET_SIDE"]   = _c["offset_side"]
        all_params["CTRL_IN_FRAME"] = _c["ctrl_in_frame"]
        all_params["CTRL_SIDE"]     = _c["ctrl_side"]
        all_params["NS"]            = _c["ns"]
        all_params["PROYECTO"]      = st.session_state.get("proyecto", "")
        all_params["INGENIERO"]     = st.session_state.get("ingeniero", "")
        all_params["CLIENTE"]       = st.session_state.get("cliente", "")
        all_params["UBICACION"]     = st.session_state.get("ubicacion", "")
        # v681 · H12b del ciclo 4: el informe del cliente lee MODELO y nadie lo ponía («Model —» siempre)
        all_params["MODELO"]        = st.session_state.get("modelo", "")

        # Totales = última fila de la matriz
        last = survey_original_input.iloc[-1]
        for col in SURVEY_COLS:
            all_params[f"{col[0]}{col[1]}T"] = float(last[col])

        # ── Validación de inputs ─────────────────────────────
        # v685 · y la matriz: un nivel sin medir para aquí, antes del correo interno y de las interpretaciones
        issues = validate_inputs(all_params) + aviso_matriz(survey_original_input, SURVEY_COLS)
        if issues:
            # v686 · decía «Problems in the parameters» también cuando lo que falla es la matriz (v685)
            st.error(t(":material/warning: To fix before calculating:"))
            for issue in issues:
                st.error(f"  • {issue}")
            # ⚠️ v764 · `return False`, no `st.stop()`: una pasada PARADA no limpia el estado de los controles que no
            # pinta (trampa 63), y el resto de la pantalla se queda como estaba; quien llama no pasa a resultados
            return False

        try:
            limits = calculate_limits(all_params)
        except Exception as e:
            st.error(t("Error in the calculation: {e}", e=e))
            return False                                   # v764 · como arriba (trampa 63)

        all_params.update(limits)

        # Matriz ajustada + análisis
        survey_adj    = apply_offsets(survey_original_input.to_dict("records"), limits)
        survey_adj_df = pd.DataFrame(survey_adj)
        analysis      = analyze_matrix(survey_adj, limits, wall_limiting=_c["wall_limiting"], params=all_params)
        all_params.update(analysis)
        limits.update(analysis)
        lim_map = {c: limits[f"LIMIT_{c}"] for c in SURVEY_COLS}

        # ── Optimización ──────────────────────────────────────
        with st.spinner(t(":material/search: Searching for the optimal combination...")):
            opt_result = optimize(survey_adj, limits, all_params)
        best_sol = opt_result.get("best")
        if not best_sol:
            opt_result = {"best": None, "all_solutions": [],
                          "step_log": opt_result.get("step_log", [])}
        # ⚠️ v530 · La que propone el optimizador, aparte de la ACTIVA (`best`, que cambia si
        # el ingeniero elige otra): de ella sale el orden fijo del desplegable.
        opt_result["recomendada"] = best_sol
        # ⚠️ v775 · SUR-10: la que se guardó en la obra, si sigue entre las óptimas. (Un cálculo nuevo de esta sesión vuelve a la
        # recomendada, como siempre: v530.)
        _sg = st.session_state.get("_sv_sol_guardada")
        if best_sol and _sg:
            from core.survey_calc import solucion_guardada
            _suya = solucion_guardada(opt_result.get("all_solutions"), *_sg)
            if _suya is not None:
                opt_result["best"] = best_sol = _suya
            else:
                st.session_state["_sv_sol_guardada"] = None
                flash.aviso(t(":material/info: The solution saved on the project (RL {a} · FB {b}) is no longer one of the best with these "
                              "data: the recommended one is active.", a=cota(_sg[0], 1, signo=True), b=cota(_sg[1], 1, signo=True)))

        # ── BSR vs BS ─────────────────────────────────────────
        bs_result = find_bs_step(
            all_params["BSR"], all_params["BS"],
            limits["LIMIT_ZB"], limits["LIMIT_OB"]
        )

        # ── Plomado definitivo (con el desplazamiento del survey) ──
        plumb_res = None
        if best_sol is not None:
            try:
                _plumb_inp = {
                    "BKS":  all_params["BKS"],  "RAIL": all_params["RAIL"],
                    "TKSW": all_params["TKSW"], "LengthTemplate": all_params.get("LengthTemplate", 0.0),
                    "SF1":  all_params["SF1"],  "SF2":  all_params["SF2"],
                    "BSR":  all_params["BSR"],  "BS":   all_params["BS"],
                }
                _sdisp    = {"rl": best_sol["rl"], "fb": best_sol["fb_applied"]}
                plumb_res = compute_plumb(_plumb_inp, survey_disp=_sdisp)
            except Exception as e:
                plumb_res = None
                # v590 · por `flash`: el cálculo termina en `st.rerun()` y un `st.warning` se perdía
                flash.aviso(t("The final plumb setting could not be generated: {e}", e=e))

        # ── Interpretaciones IA (admin + usuario) ─────────────
        _calc_for_ia = {
            "limits":           limits,
            "analysis":         analysis,
            "optimizer_result": opt_result,
            "bs_result":        bs_result,
            "survey_adj":       survey_adj_df,      # v652 · los pisos fuera de límite ANTES de desplazar
        }
        with st.spinner(t(":material/smart_toy: Generating the technical interpretation with AI...")):
            interpretation = generate_interpretation(_calc_for_ia, all_params)
        with st.spinner(t(":material/smart_toy: Generating the client report's interpretation...")):
            interpretation_user = generate_user_interpretation(_calc_for_ia, all_params)

        # ── Persistir para el render y los reportes ───────────
        st.session_state.calc_results = {
            "all_params":          all_params,
            "limits":              limits,
            "survey_orig":         survey_original_input,
            "survey_adj":          survey_adj_df,
            "lim_map":             lim_map,
            "analysis":            analysis,
            "optimizer_result":    opt_result,
            "bs_result":           bs_result,
            "interpretation":      interpretation,
            "interpretation_user": interpretation_user,
            "plumb":               plumb_res,
            # v590 · la obra de ESTE cálculo: «Save to the project» la trae elegida
            "prj_id":              str(st.session_state.get("_sv_prj_id", "") or ""),
        }
        st.session_state["_calc_sig"] = _survey_signature()
        st.session_state.pop("_rebuilt_from", None)
        st.session_state.pop("_rebuilt_campo", None)
        # El nº de soluciones y los diagramas cambian: descartar lo derivado del cálculo previo.
        # ⚠️ v530 · La solución activa y los pisos NO se borran con `pop`: el navegador seguía
        # enseñando —y devolviendo— la selección anterior (el fallo de la caja del parte,
        # v529). Cada cálculo lleva su número (`_n`) y sus widgets, una clave nueva.
        st.session_state["_calc_n"] = int(st.session_state.get("_calc_n", 0) or 0) + 1
        st.session_state.calc_results["_n"] = st.session_state["_calc_n"]
        st.session_state.pop("_diag_pdf", None)

        # ── Cronograma automático según el proyecto ───────────
        # ⚠️ v515: sale del CATÁLOGO, como la cotización y el alta. Hasta aquí este era
        # el último sitio que le pedía las 11 fases viejas a `PHASES`, así que el informe
        # que se le entrega al cliente —y que se archiva en la carpeta de la obra— llevaba
        # un calendario del que NI UNA actividad existía en la obra real (0 de 11 nombres
        # en común, medido). El survey mide un hueco para instalar, así que el tipo es
        # `Installation`: si además hay desmontaje se decide al COTIZAR, que es donde vive
        # esa pregunta desde v512 y donde el catálogo sabe preguntarla.
        _auto = build_schedule(_c["ns"], clock.today(), cal=dias_empresa.calendario(_GRUPO, clock.today()))
        st.session_state.calc_results["schedule"] = _auto
        st.session_state["sched_rows"] = [
            {"Actividad": a["nombre"], "Duración (d)": int(a["duracion"]), "Peso (%)": a["peso"]}
            for a in _auto["activities"]
        ]
        st.session_state["sched_start"] = clock.today()

        # ── Informe ADMIN (completo) → correo interno ─────────
        admin_pdf = None
        if interpretation.get("_ok"):
            try:
                with st.spinner(t(":material/description: Preparing the internal admin report...")):
                    admin_pdf = generate_report(
                        project_params   = all_params,
                        calculated       = limits,
                        survey_original  = survey_original_input,
                        survey_adjusted  = survey_adj_df,
                        lim_map          = lim_map,
                        analysis         = analysis,
                        optimizer_result = opt_result,
                        bs_result        = bs_result,
                        survey_cols      = SURVEY_COLS,
                        interpretation   = interpretation,
                        schedule         = _auto,
                        plumb            = plumb_res,
                    )
            except Exception as e:
                flash.aviso(t("The admin report for the email could not be generated: {e}", e=e))

        # ── Notificación por correo (con informe admin adjunto) ─
        _enviado = send_usage_notification(
            proyecto        = st.session_state.get("proyecto", ""),
            ingeniero       = st.session_state.get("ingeniero", ""),
            all_params      = all_params,
            analysis        = analysis,
            opt_result      = opt_result,
            bs_result       = bs_result,
            survey_df       = survey_original_input,
            pdf_bytes       = st.session_state.get("pdf_bytes"),
            pdf_name        = st.session_state.get("last_pdf_name"),
            admin_report    = admin_pdf,
        )
        # ⚠️ v590 · Por `flash`: los dos llamadores relanzan (`st.rerun()`) justo después, y
        # estos tres avisos —pintados con `st.info`/`st.success`— no los vio NUNCA nadie
        # (medido en producción: entre el último spinner y el fin de la pasada, ningún aviso).
        # Y el del correo dice lo que PASÓ: antes salía con tener el PDF, aunque no se enviara.
        if _enviado:
            flash.info(t(":material/mail: Internal management report sent by email.") if admin_pdf
                       else t(":material/mail: Internal email sent, without the management "
                              "report (it needs the AI interpretation)."))
        else:
            flash.aviso(t(":material/mail: The internal management email was not sent "
                          "(email is not configured, or sending failed)."))
        if interpretation.get("_ok"):
            flash.exito(t(":material/check_circle: Calculation and interpretation completed."))
        else:
            flash.exito(t(":material/check_circle: Calculation completed."))
        return True

    if _fase == _FASE_DATOS:
        # PASO 1 — CARGAR PDF
        # ══════════════════════════════════════════════════════
        st.header(t(":material/description: Lift drawing"))

        # ── Proyecto: sus datos del plano, ya leídos ─────────
        # Desde v137 el plano se lee UNA vez al crear el proyecto. Aquí solo se
        # vuelcan sus valores: el técnico no tiene que volver a subir el PDF ni
        # esperar la extracción (que cuesta ~80 s).
        _prj_sv, _plano_sv = plan_ui.selector_proyecto("sv", usa=plan_ui.usa_survey())
        # ⚠️ v542 · De una obra REAL a otra (sin salir o volviendo): el survey empieza de cero
        # y manda el plano de la nueva — no se mezcla información de proyectos (decisión del
        # usuario). Va ANTES de que el plano rellene y de crear los campos. De «sin obra» a
        # una obra no: lo tecleado no viene de ningún proyecto. Y un duplicado lo adopta.
        if estado_vivo.cambio_de_obra("sv"):
            _limpiar_survey()
            st.session_state[_AVISO_CERO] = True
        # v543 · El aviso, AQUÍ y en esta misma pasada, mientras dure la marca: con otro nº de
        # paradas la matriz se redimensiona con `st.rerun()` y se llevaría lo pintado, así que
        # la marca se quita solo DESPUÉS de ese punto (más abajo) y, si la pasada se corta, el
        # aviso sale en la siguiente. Por `flash` llegaba una pasada TARDE (visto en
        # producción): la shell pinta la cola antes de que el Survey encole.
        if st.session_state.get(_AVISO_CERO):
            st.info(t(":material/cleaning_services: Different project: the survey started "
                      "from zero — nothing from the previous project is carried over."))
        if st.session_state.get("_sv_de_cero") and _prj_sv:
            # v751 · #33: la obra no se pudo soltar (la del fichaje del campo): su plano vuelve a dar los campos. La marca
            # se quita con la de `_AVISO_CERO`, tras redimensionar la matriz (con otras paradas relanza: v543).
            st.info(t(":material/cleaning_services: Started over. **{x}** is still your project, so "
                      "its drawing fills in the drawing fields again.", x=literal_md(_prj_sv.get("Name"))))
        # Identidad del informe TOMADA del proyecto elegido (ya no se teclea).
        # Seguro escribir estas claves: dejaron de ser widgets al quitar los
        # text_input de arriba (habría sido el error de v111 si aún lo fueran).
        # v590 · el ID de la obra elegida: el cálculo lo guarda y «Save to the project» la trae
        # elegida (antes había que volver a buscarla, y la primera que casaba con «Lift 1» era
        # una obra CANCELADA).
        st.session_state["_sv_prj_id"] = str((_prj_sv or {}).get("ID", "") or "")
        if _prj_sv:
            st.session_state["proyecto"]  = str(_prj_sv.get("Name", ""))
            st.session_state["cliente"]   = str(_prj_sv.get("Client", ""))
            st.session_state["ubicacion"] = str(_prj_sv.get("Location", ""))
            st.session_state["modelo"]    = str(_prj_sv.get("Model", ""))      # v681 · H12b
            # ⚠️ El NOMBRE, no los login. La columna guarda «campo1;mchen» (v459) y
            # esta clave es la que pintan el informe del CLIENTE y el correo: sin
            # resolver, el documento que se le manda al cliente diría «campo1;mchen».
            _ing_sv = projects_data.head_installers_label(
                _prj_sv, str(_prj_sv.get("Group", _GRUPO)))
            st.session_state["ingeniero"] = _ing_sv
            _rep = " · ".join(x for x in (str(_prj_sv.get("Client", "")),
                                          str(_prj_sv.get("Location", "")),
                                          _ing_sv) if x)
            st.caption(t(":material/info: The report will use this project's details: {x}.", x=_rep)
                       if _rep else t(":material/info: The report will use this project's details."))
            if str(_prj_sv.get("Location", "")).strip():
                from core import maps as _maps
                st.caption(":material/place: " + _maps.maps_link_md(_prj_sv.get("Location"), t("see on Maps")))
        else:
            # Sin proyecto: cálculo suelto, el informe va sin identidad (al GUARDARLO en una obra, la de ella: v681).
            for _kid in ("proyecto", "cliente", "ubicacion", "ingeniero", "modelo"):
                st.session_state[_kid] = ""
        # v751 · #32 del tracker: las paradas del PLANO; si el plano no las trae, las de la OBRA; si no, el 2.
        _ns_sv, _ns_fuente_sv = plan_data.ns_y_fuente(_prj_sv, _plano_sv) if _prj_sv else (0, "")
        if _plano_sv or _ns_sv:
            _mapa_sv = {f"params.{_p}": f"inp_{_p}" for _p in PDF_PARAMS} if _plano_sv else {}
            _mapa_sv["ns"] = "ns"
            if _plano_sv:
                _mapa_sv["rail_altura"] = "inp_RAIL"   # altura del diente, del catálogo
            # v535 · El NS del plano manda sobre el 2 neutro, pero UNA vez por obra: si el
            # 2 contara siempre como vacío, quien pusiera 2 a mano lo vería volver al del
            # plano en cada pasada.
            _pid_sv = str((_prj_sv or {}).get("ID", ""))
            _neutro_sv = ({"ns": 2} if st.session_state.get("_sv_ns_obra") != _pid_sv
                          else None)
            if plan_ui.plano_a_mano("_sv_pdf_huella", _prj_sv):       # v775 · SUR-04: manda el PDF subido; de la obra, solo NS
                _mapa_sv = {"ns": "ns"}
            plan_ui.aplicar({**(_plano_sv or {}), "ns": _ns_sv or None}, _mapa_sv, neutros=_neutro_sv, prj=_prj_sv)
            st.session_state["_sv_ns_obra"] = _pid_sv
        # v751 · D1 del tracker: el lado del contrapeso del plano es el lado OMEGA. UNA vez por obra (como las paradas:
        # quien lo cambie a mano no lo ve volver); un survey cargado de la obra ya trae el suyo (`_cargar_en_survey`
        # marca la obra).
        _cw_sv = (_plano_sv or {}).get("cw_lado")
        if _prj_sv and _cw_sv in ("R", "L") and st.session_state.get("_sv_omega_obra") != str(_prj_sv.get("ID", "")):
            st.session_state["cfg_omega_side"] = _cw_sv
            st.session_state["_sv_omega_obra"] = str(_prj_sv.get("ID", ""))
            st.session_state.pop("_sv_cw_pdf", None)     # el de un PDF subido antes a mano ya no es el que manda
        if _plano_sv and not plan_ui.plano_a_mano("_sv_pdf_huella", _prj_sv):
            # ⚠️ v591 · FIJO mientras esté el plano de la obra. Antes salía solo en la pasada que
            # RELLENABA los campos («17 values taken…»), y esa misma pasada cambia NS de 2 a 8 y
            # relanza para redimensionar la matriz: no lo vio nadie (ni en v589 ni en v590, en
            # producción). La cifra ya la da la línea del plano de arriba («17/17 parameters»).
            # v776 · HER-03: y mirando cada campo (un survey reabierto, o tecleado encima, no es el del plano)
            plan_ui.procedencia(_plano_sv, {k: v for k, v in _mapa_sv.items() if k != "ns"}, _prj_sv, "sv", medidos=True)
            if _plano_sv.get("rail"):
                st.caption(t(":material/train: Rail from the drawing: **{r}** — adjust RAIL if "
                             "the catalogue does not have it.", r=_plano_sv['rail']))

        col_brand, col_pdf = st.columns([1, 3])
        col_brand.selectbox(t("Brand"), ["Schindler"], key="brand")   # placeholder p/ futura expansión
        # ⚠️ v751 · #33: con CLAVE, que cambia al empezar de cero (`_limpiar_survey`): sin ella conservaba el archivo
        # y lo volvía a leer. #28: con el plano de la obra leído, plegado («Use another drawing», como las otras).
        _k_pdf = f"sv_pdf_{int(st.session_state.get('_sv_pdf_gen', 0))}"
        if _plano_sv and plan_data.calidad(_plano_sv) != "nada":
            with col_pdf.expander(t("Use another drawing (PDF)"), icon=":material/description:",
                                  key="exp_sv_otro_plano"):
                pdf_file = st.file_uploader(t("Drawings PDF"), type=["pdf"], key=_k_pdf)
        else:
            pdf_file = col_pdf.file_uploader(t("Drawings PDF"), type=["pdf"], key=_k_pdf)

        # ⚠️ v761 · A2 (Codex Z06/ZL03 y los de las otras herramientas): la identidad es el CONTENIDO, no el nombre
        _hf_sv = plan_store.huella(pdf_file)
        if pdf_file is not None and _hf_sv != st.session_state.get("_sv_pdf_huella"):
            with st.spinner(t(":material/hourglass_empty: Extracting data from the PDF...")):
                _det_sv = extract_detalle(pdf_file)
            extracted = _det_sv["valores"]
            # v761 · A3/D6: ¿había otro plano? (uno subido antes, o el de la obra) → lo que este no trae, a 0
            _habia_sv = bool(st.session_state.get("_sv_pdf_huella")) or bool((_plano_sv or {}).get("params"))
            st.session_state.pdf_extracted = extracted
            st.session_state["_sv_pdf_huella"] = _hf_sv
            plan_ui.marcar_a_mano("_sv_pdf_huella", _prj_sv)            # v775 · SUR-04
            st.session_state["_sv_pdf_det"] = {"params": {k: v for k, v in extracted.items() if v is not None}, "cabina": None,
                                               **{k: _det_sv[k] for k in ("dudosas", "distintas", "cabinas")}}
            st.session_state.last_pdf_name = pdf_file.name     # el NOMBRE, para el correo (ya no es la identidad)
            st.session_state.pdf_bytes     = pdf_file.getvalue()   # guardar para adjuntar en correo
            # Plano de la sesion: lo heredan Plomadas, Cortes y Belting,
            # que hasta v127 pedian cada una su propio PDF.
            plan_store.guardar(pdf_file.name, st.session_state.pdf_bytes)
            for p in PDF_PARAMS:
                if extracted.get(p) is not None:
                    st.session_state[f"inp_{p}"] = float(extracted[p])
            plan_store.soltar([f"inp_{p}" for p in PDF_PARAMS],
                              [f"inp_{p}" for p in PDF_PARAMS if extracted.get(p) is not None], _habia_sv)
            # ── Riel de cabina: leer referencia del plano → autocompletar RAIL del catálogo ──
            st.session_state["rail_ref_msg"] = ""
            try:
                from extractors.schindler import extract_car_guide_rail
                from core import rails
                _code = extract_car_guide_rail(pdf_file)
                if _code:
                    _info = rails.get_rail(_code) if rails.is_configured() else None
                    if _info and _info.get("altura"):
                        st.session_state["inp_RAIL"] = float(_info["altura"])
                        st.session_state["rail_ref_msg"] = t(
                            ":green[:material/check_circle:] Car guide rail **{c}** → RAIL = **{a} mm** "
                            "(tooth height from the back, from the catalogue).",
                            c=_code, a=_info['altura'])
                    else:
                        # v761 · D6: el RAIL de antes era de OTRO riel (lo que v755 hizo en Plumb)
                        st.session_state["inp_RAIL"] = 0.0
                        st.session_state["rail_ref_msg"] = t(
                            ":orange[:material/warning:] Rail **{c}** was detected but **it is not in "
                            "the Rails catalogue**. Enter RAIL by hand or add it to the catalogue.",
                            c=_code)
                else:
                    # ⚠️ v761 · D6 (Codex AU18/AU19/AUL03, decidido por el usuario el 21/12): sin código de riel, el
                    # RAIL que venía de otro plano (leído o tecleado para él) se vacía; sin plano anterior, se queda
                    if _habia_sv:
                        st.session_state["inp_RAIL"] = 0.0
                    st.session_state["rail_ref_msg"] = t(
                        ":blue[:material/info:] The car guide rail code was not detected; enter RAIL by hand.")
            except Exception:
                pass
            # ── Número de paradas: NUMBER OF STOPS del plano → NS ──
            st.session_state["ns_msg"] = ""
            try:
                from extractors.schindler import extract_number_of_stops
                _ns = extract_number_of_stops(pdf_file)
                if _ns and 2 <= _ns <= 50:
                    st.session_state["ns"] = int(_ns)
                    st.session_state["ns_msg"] = t(":green[:material/check_circle:] NUMBER OF STOPS "
                                                   "from the drawing → NS = **{n}**.", n=_ns)
                else:
                    st.session_state["ns_msg"] = t(":blue[:material/info:] NUMBER OF STOPS was not "
                                                   "detected on the drawing; enter NS by hand.")
            except Exception:
                pass
            # v751 · D1: también subido a mano, el lado del contrapeso del plano → «Omega side»
            st.session_state["_sv_cw_pdf"] = plan_ui.lado_de_pdf(pdf_file)
            if st.session_state["_sv_cw_pdf"]["cw_lado"] in ("R", "L"):
                st.session_state["cfg_omega_side"] = st.session_state["_sv_cw_pdf"]["cw_lado"]
            found   = sum(1 for v in extracted.values() if v is not None)
            flash.exito(t(":material/check_circle: {a}/{b} parameters found.",
                          a=found, b=len(extracted)))
            # v590 · fuera el `st.warning` de los que faltan: iba antes del `st.rerun()` y no se
            # veía nunca. Los dice, y se quedan, «Fill in by hand» de los parámetros (abajo).
            st.rerun()
        elif pdf_file and _hf_sv == st.session_state.get("_sv_pdf_huella"):
            # v590 · sin «— see the sidebar»: ese panel lateral se quitó en v93
            st.info(t(":material/description: Data from: **{f}**.", f=pdf_file.name))

        if st.session_state.get("rail_ref_msg"):
            _m = st.session_state["rail_ref_msg"]
            # ⚠️ v590 · por el COLOR con que empieza: los mensajes empiezan por «:green[» /
            # «:orange[», así que `startswith(":material/…")` no casaba nunca y un riel que NO
            # está en el catálogo salía como `st.info` (azul), no como aviso.
            (st.success if _m.startswith(":green[") else
             st.warning if _m.startswith(":orange[") else st.info)(_m)

        # v775 · SUR-02/SUR-13: lo que hay que mirar del PDF subido (el de la obra lo dice su cabecera), y cuál de los dos es
        _det_act = st.session_state.get("_sv_pdf_det") if plan_ui.plano_a_mano("_sv_pdf_huella", _prj_sv) else None
        if _det_act:
            plan_ui.avisar_dudas(_det_act)
        plan_ui.cual_ascensor(_det_act or _plano_sv, "sv_cabina", {"BKS": "inp_BKS", "SF1": "inp_SF1", "SF2": "inp_SF2"})

        # ══════════════════════════════════════════════════════
        # PASO 2 — PARÁMETROS
        # ══════════════════════════════════════════════════════
        st.header(t(":material/tune: Parameters"))

        # Marca por campo: ✅ leído del plano · ✏️ a completar a mano.
        # (Recupera la señal que se perdió al quitar el panel del sidebar en v93.)
        _ext = st.session_state.get("pdf_extracted") or {}

        def _mark(p):
            if not _ext or p not in _ext:
                return ""
            return ":green[:material/check_circle:] " if _ext.get(p) is not None else "✏️ "

        if _ext:
            _found = [p for p, v in _ext.items() if v is not None]
            # v775 · SUR-01: y siguen vacías (una ya tecleada seguía en «Fill in by hand» y en el chip naranja)
            _miss  = [p for p, v in _ext.items() if v is None and not float(st.session_state.get(f"inp_{p}") or 0)]
            _r1, _r2 = st.columns([1, 2])
            _r1.metric(t("Read from the drawing"), f"{len(_found)}/{len(_ext)}")
            if _miss:
                _r2.warning(t(":material/edit: Fill in by hand: {x}",
                              x="**" + "**, **".join(_miss) + "**"))
            else:
                _r2.success(t(":green[:material/check_circle:] The drawing supplied every parameter."))

        with st.expander(t("Drawing parameters (editable)"), icon=":material/description:", expanded=True, key="exp_sv_plano"):
            _pendientes = list(PDF_PARAMS)
            for _titulo, _lista in _GRUPOS_PARAM:
                _ps = [p for p in _lista if p in _pendientes]
                if not _ps:
                    continue
                st.markdown(f"**{t(_titulo)}**")
                _cols = st.columns(4)
                for j, p in enumerate(_ps):
                    _cols[j % 4].number_input(
                        label = f"{_mark(p)}{p} (mm)",
                        step  = 0.5,
                        help  = glosario.ayuda(p),
                        key   = f"inp_{p}",
                    )
                    _pendientes.remove(p)
            if _pendientes:      # cualquier parámetro nuevo que no esté agrupado
                st.markdown(t("**Others**"))
                _cols = st.columns(4)
                for j, p in enumerate(_pendientes):
                    _cols[j % 4].number_input(
                        label = f"{_mark(p)}{p} (mm)", step = 0.5,
                        help  = glosario.ayuda(p), key = f"inp_{p}",
                    )

        with st.expander(t("Parameters measured on site"), icon=":material/straighten:", expanded=True, key="exp_sv_medidos"):
            # ⚠️ v589 · de 3 en 3, como los del plano van de 4 en 4: en una sola fila de seis
            # (89 px a 1024) «FRAME», «OFFSET_CABIN» y «LengthTemplate» partían el rótulo en dos
            # líneas y sus casillas quedaban 20 px más abajo que las otras (medido).
            cols = st.columns(3)
            for j, (p, desc) in enumerate(USER_ONLY.items()):
                cols[j % 3].number_input(
                    label = f"{p} (mm)",
                    step  = 0.5,
                    help  = glosario.ayuda(p) or t(desc),
                    key   = f"inp_{p}",
                )
            # v753 · #29 (D11, maqueta M1): DÓNDE se toma BSR, FS y LengthTemplate, dibujado con los valores de la obra
            donde_se_mide_ui.render(str(st.session_state.get("_sv_prj_id", "") or ""))

        st.markdown(t("**:material/tune: Configuration**"))
        c1, c2, c3 = st.columns(3)
        c1.radio(t("Omega side"),        ["R", "L"], horizontal=True, key="cfg_omega_side", format_func=_ui.lado)
        plan_ui.lado_contrapeso(c1, st.session_state.get("_sv_cw_pdf") or _plano_sv,   # v751 · D1: de dónde salió
                                "cfg_omega_side")
        c2.radio(t("Is there a limiting wall?"), ["N", "Y"], horizontal=True, key="cfg_wall_yn", format_func=_ui.si_no)
        c3.radio(t("Car offset side"),    ["R", "L"], horizontal=True, key="cfg_offset_side", format_func=_ui.lado)

        wall_limiting = (st.session_state.cfg_wall_yn == "Y")
        if wall_limiting:
            wc1, wc2 = st.columns(2)
            wc1.number_input(t("Limiting stop"), min_value=1, step=1, key="cfg_wall_stop")
            wc2.radio(t("Wall side"),        ["R", "L"], horizontal=True, key="cfg_wall_side", format_func=_ui.lado)
            # v681 · H4: dicho AQUÍ, junto al campo (también bloquea Calculate: `validate_inputs`). Sin `max_value`: con
            # menos paradas después, el valor quedaría por encima del tope y Streamlit lanza una excepción.
            _ns_ws = int(st.session_state.get("ns", 2) or 2)
            if int(st.session_state.get("cfg_wall_stop", 1) or 1) > _ns_ws:
                wc1.error(t(":material/error: Stop {s} does not exist: the survey has {n} stops.",
                            s=int(st.session_state.get("cfg_wall_stop", 1)), n=_ns_ws))

        cc1, cc2 = st.columns(2)
        cc1.radio(t("Is the controller part of the frame?"), ["N", "Y"], horizontal=True, key="cfg_ctrl_yn",
                  format_func=_ui.si_no)
        ctrl_in_frame = (st.session_state.cfg_ctrl_yn == "Y")
        if ctrl_in_frame:
            cc2.radio(t("Controller side"), ["R", "L"], horizontal=True, key="cfg_ctrl_side", format_func=_ui.lado)

        # Lectura final de configuración para resto del flujo
        omega_side  = st.session_state.cfg_omega_side
        offset_side = st.session_state.cfg_offset_side
        wall_stop   = st.session_state.cfg_wall_stop if wall_limiting else None
        wall_side   = st.session_state.cfg_wall_side if wall_limiting else None
        ctrl_side   = st.session_state.cfg_ctrl_side if ctrl_in_frame else None

        # ══════════════════════════════════════════════════════
        # PASO 3 — MATRIZ SURVEY
        # ══════════════════════════════════════════════════════
        st.header(t(":material/grid_on: Survey matrix"))

        sc1, sc2, sc3 = st.columns([1, 2, 2])

        # v589 · «Stops (NS)» (como en la cotización): «Number of stops (NS)» partía en dos líneas
        sc1.number_input(t("Stops (NS)"), min_value=2, max_value=50, step=1, key="ns",
                         help=glosario.ayuda("NS"))                                  # v753 · del glosario
        if st.session_state.get("ns_msg"):
            sc1.caption(st.session_state["ns_msg"])
        elif _ns_sv and int(st.session_state.get("ns") or 0) == _ns_sv:
            # v751 · #32: de dónde salió el número (sin decirlo, parecía que «preguntaba otra vez»)
            sc1.caption(t(":material/description: From the drawing") if _ns_fuente_sv == "drawing"
                        else t(":material/folder: From the project"))

        # Ajustar tamaño si NS cambió
        current_ns = len(st.session_state.survey_df)
        if int(st.session_state.ns) != current_ns:
            old_df    = st.session_state.survey_df.copy()
            new_ns    = int(st.session_state.ns)
            new_df    = pd.DataFrame({c: [0.0]*new_ns for c in SURVEY_COLS})
            rows_keep = min(len(old_df), new_ns)
            new_df.iloc[:rows_keep] = old_df.iloc[:rows_keep].values
            st.session_state.survey_df = new_df
            st.rerun()
        # La pasada ya no se corta por el tamaño: el aviso de «empezó de cero» se ha visto.
        st.session_state.pop(_AVISO_CERO, None)
        st.session_state.pop("_sv_de_cero", None)

        # Cargar Excel
        # ⚠️ v761 · A8 (Codex Z11/ZL04): «Clear all» volvía a cargar el Excel: `_limpiar_survey` sube la generación del
        # PDF y este cargador tenía la clave fija. Con la MISMA generación nace vacío.
        uploaded_excel = sc2.file_uploader(t(":material/folder_open: Load matrix (.xlsx)"), type=["xlsx"],
                                           key=f"excel_uploader_{int(st.session_state.get('_sv_pdf_gen', 0))}")
        # Por defecto solo se importa la MATRIZ: si ya cargaste el plano, los parámetros del
        # PDF mandan y no deben ser pisados por los que venían guardados en el Excel.
        # v589 · corto: «Also restore parameters and con…» se cortaba con «…»
        _imp_todo = sc2.checkbox(t("Also load its parameters"),
                                 value=False, key="excel_imp_todo",
                                 help=t("Ticked, the Excel file's drawing parameters and configuration "
                                        "replace the ones on screen. Unticked, only the measurement "
                                        "matrix is imported."))
        # v782 · B23 (AV05 de Codex): marcarlo DESPUÉS de cargar el archivo no hacía nada, sin decirlo
        if uploaded_excel is not None and _imp_todo and st.session_state.get("last_excel_id") and not st.session_state.get("_xls_todo", True):
            sc2.info(t("The file is already loaded without its parameters. Press «Import the Excel again» to bring them too."))
        # v761 · A8 (Codex Z12): solo con un archivo en el cargador (salía con el cargador vacío y no hacía nada)
        if (uploaded_excel is not None and st.session_state.get("last_excel_id")
                and sc2.button(t(":material/refresh: Import the Excel again"), key="btn_reimport_xls")):
            st.session_state.pop("last_excel_id", None)
            st.rerun()
        # ⚠️ GUARDA obligatoria: el file_uploader conserva el archivo entre reruns, así que
        # sin esta condición el import se repetiría en CADA rerun y pisaría los valores del
        # PDF o los que escriba el usuario. Mismo patrón que la carga de PDF.
        _xls_id = plan_store.huella(uploaded_excel) or None      # v761 · A2: por el CONTENIDO (era nombre:tamaño)
        if uploaded_excel is not None and _xls_id != st.session_state.get("last_excel_id"):
            try:
                imported = import_survey_excel(uploaded_excel)
                # Nada se modifica hasta tener TODO parseado; se aplica en el próximo rerun.
                _params = {k: float(v) for k, v in (imported.get("info") or {}).items()
                           if k in PDF_PARAMS or k in USER_ONLY}
                # v681 · la MISMA equivalencia que al reabrir el Survey desde la obra (`survey_calc.cfg_de_params`)
                from core.survey_calc import cfg_de_params
                _cfg = cfg_de_params(imported.get("config", {}))

                st.session_state["_import_pending"] = {
                    "ns": len(imported["df"]),
                    "params": _params if _imp_todo else {},
                    "cfg":    _cfg    if _imp_todo else {},
                    "df": imported["df"].copy(),
                    "todo": bool(_imp_todo),
                }
                st.session_state["last_excel_id"] = _xls_id
                st.session_state["_xls_todo"] = bool(_imp_todo)
                st.rerun()
            except Exception as e:
                st.session_state["last_excel_id"] = _xls_id   # no reintentar en bucle
                sc2.error(t("Error importing the Excel file: {e}", e=e))

        st.caption(t("Enter or edit the measurements taken on site (mm)."))
        # ⚠️ v681 · H5 del ciclo 4: las filas salían numeradas 0…NS−1 y «Limiting stop» y los pisos del resultado van
        # 1…NS: quien veía el choque en la fila «3» marcaba el nivel equivocado. Se numeran como las paradas SOLO al
        # pintar; la matriz guardada sigue con su índice de siempre (`reset_index` abajo).
        _df_ed = st.session_state.survey_df.copy()
        _df_ed.index = pd.RangeIndex(1, len(_df_ed) + 1, name=t("Stop"))
        edited_df = st.data_editor(
            _df_ed,
            width="stretch",
            num_rows="fixed",
            # ⚠️ v542 · Clave con generación (`tabla_nueva`): con clave fija y filas fijas,
            # Streamlit re-aplica lo tecleado sobre la matriz que ponga el código.
            key=estado_vivo.clave_tabla("sv", "survey_editor")
        , column_config=tabla.cfg(extra={c: st.column_config.Column(c, help=glosario.ayuda(c))   # v753 · su (?)
                                         for c in SURVEY_COLS}))
        st.session_state.survey_df = edited_df.reset_index(drop=True)

        # Exportar Excel
        info_dict   = {p: st.session_state.get(f"inp_{p}", 0.0) for p in list(PDF_PARAMS) + list(USER_ONLY.keys())}
        config_dict = {
            "OMEGA_SIDE":    omega_side,
            "WALL_LIMITING": wall_limiting,
            "WALL_STOP":     wall_stop,
            "WALL_SIDE":     wall_side,
            "OFFSET_SIDE":   offset_side,
            "CTRL_IN_FRAME": ctrl_in_frame,
            "CTRL_SIDE":     ctrl_side,
            "NS":            int(st.session_state.ns),
        }
        excel_bytes = export_survey_excel(edited_df, info_dict, config_dict)
        sc3.download_button(
            label     = t(":material/download: Save matrix (.xlsx)"),
            data      = excel_bytes,
            file_name = "survey_matrix.xlsx",
            mime      = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch"
        )

        # ══════════════════════════════════════════════════════

        st.markdown("---")

        # ── ¿Listo para calcular? Estado de cada entrada ──
        # ⚠️ v590 · El plano puede venir del PDF subido O de los datos guardados en la obra:
        # con Bondi L1 (17/17 del plano de la obra) el chip decía «No drawing (parameters by
        # hand)» y «Manual parameters» (solo miraba `pdf_extracted`). Y todo por `t()`.
        _ex   = st.session_state.get("pdf_extracted") or {}
        _falt = [p for p, v in _ex.items() if v is None and not float(st.session_state.get(f"inp_{p}") or 0)] if _ex else []
        if not _ex and _plano_sv:
            _falt = list(_plano_sv.get("faltan") or [])
        _hay_plano = bool(_ex) or bool(_plano_sv)
        _nsv  = int(st.session_state.get("ns", 2))
        _chips = [
            (t(":green[:material/check_circle:] Drawing loaded") if _ex else
             t(":green[:material/check_circle:] Drawing from the project") if _plano_sv else
             t(":gray[:material/radio_button_unchecked:] No drawing (parameters by hand)")),
            (t(":green[:material/check_circle:] Parameters complete") if (_hay_plano and not _falt)
             else (t(":orange[:material/warning:] 1 parameter not read") if len(_falt) == 1
                   else t(":orange[:material/warning:] {n} parameters not read", n=len(_falt)))
             if _falt else t(":material/edit: Manual parameters")),
            t(":green[:material/check_circle:] Matrix: {n} levels", n=_nsv),
        ]
        # v685 · En verde también con la matriz a ceros (la de «Duplicate for the next lift»): dice cuántos faltan
        try:
            _filas_sv = st.session_state.survey_df.to_dict("records")
            _sin_med, _a_medias = niveles_sin_medir(_filas_sv, SURVEY_COLS), celdas_a_cero(_filas_sv, SURVEY_COLS)
        except Exception:
            _sin_med, _a_medias = [], []
        if _sin_med or _a_medias:
            _falta = ([t("{k} without measurements", k=len(_sin_med))] if _sin_med else []) \
                + ([t("{k} incomplete", k=len(_a_medias))] if _a_medias else [])
            _chips[-1] = t(":orange[:material/warning:] Matrix: {n} levels, {x}", n=_nsv, x=", ".join(_falta))
        st.markdown("  ·  ".join(_chips))

        # Validación temprana: avisar ANTES de pulsar Calcular
        try:
            _c0  = _cfg_from_state()
            _ap0 = {p: st.session_state.get(f"inp_{p}", 0.0)
                    for p in list(PDF_PARAMS) + list(USER_ONLY.keys())}
            _ap0.update({"OMEGA_SIDE": _c0["omega_side"], "WALL_LIMITING": _c0["wall_limiting"],
                         "WALL_STOP": _c0["wall_stop"], "WALL_SIDE": _c0["wall_side"],
                         "OFFSET_SIDE": _c0["offset_side"], "CTRL_IN_FRAME": _c0["ctrl_in_frame"],
                         "CTRL_SIDE": _c0["ctrl_side"], "NS": _c0["ns"]})
            _last0 = st.session_state.survey_df.iloc[-1]
            for _col in SURVEY_COLS:
                _ap0[f"{_col[0]}{_col[1]}T"] = float(_last0[_col])
            _iss0 = validate_inputs(_ap0) + aviso_matriz(st.session_state.survey_df, SURVEY_COLS)   # v685
            # v775 · lo que conviene mirar y no impide calcular: el ancho que no cuadra, FRAME a 0, una medida rara
            _mira0 = avisos_parametros(_ap0) + aviso_raras(st.session_state.survey_df, SURVEY_COLS)
        except Exception:
            _iss0, _mira0 = [], []
        if _iss0:
            # v589 · con su plural (decía «8 warning(s)»). v685 · «before calculating»: también avisa de la matriz sin medir
            with st.expander(t(":material/warning: 1 warning before calculating") if len(_iss0) == 1 else
                             t(":material/warning: {n} warnings before calculating", n=len(_iss0)),
                             expanded=False):
                for _x in _iss0:
                    st.warning(_x)

        for _x in _mira0:
            st.warning(":material/search: " + _x)

        if st.button(t(":material/play_arrow: Calculate and see the results"), type="primary",
                     width="stretch", key="btn_calc_datos"):
            # v764 · False = no se pudo: se queda aquí, con el porqué. En una variable y luego `if`: así la red de v570
            # ve que los avisos de `flash` del cálculo (solo en el camino True) llevan su `st.rerun()` detrás
            _calc_ok = _do_calculo()
            if _calc_ok:
                st.session_state["_fase_pending"] = _FASE_RES
                st.rerun()
        # v710 · calcular también manda el informe interno por correo (v33/v46), y el botón no lo decía: una prueba
        # mandaba un correo sin que nadie lo esperara (reportes de uso, PLA-01)
        from core import email_notify as _EN
        if _EN.configurado():
            st.caption(t(":material/mail: Calculating also emails the internal management report to the office."))

        with st.expander(t(":material/summarize: Duplicate for the next lift"), key="exp_sv_dup"):
            st.caption(t("Keeps this survey's parameters and configuration and clears the matrix and the results. Useful when there are several lifts in the same shaft."))
            if st.button(t(":material/summarize: Duplicate survey"), key="btn_dup_survey"):
                st.session_state["_dup_survey"] = True
                st.rerun()


    else:

        st.header(t(":material/insights: Results"))
        if not st.session_state.calc_results:
            # ⚠️ v589 · UN aviso y un botón: antes, cuatro cabeceras (Results, Schedule, Client
            # report, Save to the project) cada una con su «do the calculation first».
            st.info(t("No calculation yet. Fill in the survey data and press **:material/play_arrow: "
                      "Calculate and see the results**: the solutions, the schedule and saving "
                      "to the project appear here.") if _ROL == "field" else
                    t("No calculation yet. Fill in the survey data and press **:material/play_arrow: "
                      "Calculate and see the results**: the solutions, the schedule, the client "
                      "report and saving to the project appear here."))
            if st.button(t(":material/edit: Go to Survey data"), key="btn_sv_ir_datos"):
                st.session_state["_fase_pending"] = _FASE_DATOS
                st.rerun()
            return
        else:
            _calc_viejo = _calc_desactualizado()
            if _calc_viejo:
                # v761 · A8 (Codex ZL05): se avisaba, pero se podía guardar y sacar el PDF de lo viejo
                st.warning(t(":material/warning: You changed data since the last calculation. What is below belongs "
                             "to the previous one — recalculate to update it. Saving and the PDFs wait until you do."))
            if st.button(t(":material/sync: Recalculate with the current data"), width="stretch",
                         key="btn_recalc"):
                _calc_ok = _do_calculo()                   # v764 · False = no se pudo (lo dice arriba)
                if _calc_ok:
                    st.rerun()
            _render_survey_results(st.session_state.calc_results)

        # PASO 5 — GESTIÓN DE PROYECTO (cronograma + curva S)
        # ══════════════════════════════════════════════════════
        st.header(t(":material/calendar_month: Schedule"))
        if st.session_state.calc_results:
            st.caption(t("Schedule and S-curve generated automatically for the project (scaled by NS and by what the analysis found). Adjust durations and weights if you need to — the S-curve recalculates itself."))

            if "sched_start" not in st.session_state:
                st.session_state["sched_start"] = clock.today()

            gc1, gc2 = st.columns([1, 2])
            start = gc1.date_input(t("Project start date"), key="sched_start", format="DD/MM/YYYY")

            # Editor de actividades (nombre bloqueado; duración y peso editables)
            sched_rows = st.session_state.get("sched_rows", [])
            if sched_rows:
                edited = st.data_editor(
                    pd.DataFrame(sched_rows),
                    width="stretch", hide_index=True, num_rows="fixed",
                    disabled=["Actividad"], key="sched_editor",
                column_config=tabla.cfg())
                st.session_state["sched_rows"] = edited.to_dict("records")

                custom = [{"nombre": r["Actividad"],
                           "duracion": r.get("Duración (d)", 1),
                           "peso":     r.get("Peso (%)", 1)}
                          for r in st.session_state["sched_rows"]]
                sched = build_schedule(int(st.session_state.ns), start, {}, custom_rows=custom,
                                       cal=dias_empresa.calendario(_GRUPO, start))
                st.session_state.calc_results["schedule"] = sched

                m1, m2, m3 = st.columns(3)
                m1.metric(t("Total duration"), t("1 day") if sched['total_dias'] == 1
                          else t("{n} days", n=sched['total_dias']))
                m2.metric(t("Start"),       sched["start_date"].strftime("%d/%m/%Y"))
                m3.metric(t("Estimated finish"), sched["fecha_fin"].strftime("%d/%m/%Y"))

                incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                    + schedule_svg(sched, animar=True)      # v336: pantalla
                    + '</body></html>', 140 + len(sched["activities"]) * 22 + 200)
        else:
            st.info(t("Do the calculation first to generate the schedule."))

        # ══════════════════════════════════════════════════════
        # PASO 6 — INFORME DEL CLIENTE  (solo propietario / administrador)
        # ══════════════════════════════════════════════════════
        # v625 · Al campo ni se le nombra: una cabecera entera para decirle que no es para él.
        if can_reports(_ROL):
            st.header(t(":material/description: Client report"))
            st.caption(t("A professional report to hand to the client (final solution, diagrams and implementation instructions). The internal technical report is emailed to management automatically."))

            if st.session_state.calc_results:
                r          = st.session_state.calc_results
                # v685 · «Rewrite the interpretation» (o su «Yes, rewrite it»), ANTES de pintar las cajas: el botón solo
                # lo apunta (acción diferida, trampa 37), y al terminar se dice (antes no decía nada).
                if st.session_state.get("_sv_rw_hacer") is not None:
                    if st.session_state.pop("_sv_rw_hacer") == r.get("_n", 0):
                        with st.spinner(t(":material/smart_toy: Rewriting the interpretation for the active solution...")):
                            _reescribir_ia(r)
                        if (r.get("interpretation_user") or {}).get("_ok"):
                            flash.exito(t(":material/smart_toy: Interpretation rewritten for the active solution: "
                                          "check the text before the PDF."))
                        st.rerun()
                # v652 · C: el texto es de la solución ACTIVA. Si se eligió otra, se reescribe antes de enseñarlo.
                if _ia_vieja(r):
                    with st.spinner(t(":material/smart_toy: Rewriting the interpretation for the active solution...")):
                        _reescribir_ia(r)
                interp     = r.get("interpretation") or {}
                interp_usr = r.get("interpretation_user") or {}
                _gen_cli = False
                if not interp_usr.get("_ok"):
                    st.error(t(
                        ":red[:material/block:] **The report cannot be generated without the AI "
                        "interpretation.**\n\nReason: {e}.\n\nPress «Rewrite the interpretation» to try again: "
                        "it does not recalculate or send the internal email again.",
                        e=interp_usr.get('_error', interp.get('_error', t('not available')))))
                else:
                    # v652 · D: lo que el asistente dejó sin escribir (o no casaba con el cálculo), dicho
                    for _av in interp_usr.get("_avisos") or []:
                        st.warning(":material/warning: " + literal_md(_av))
                    with st.expander(t(":material/edit_note: Text of the client report — check it before the PDF"),
                                     expanded=True, key="exp_sv_iu"):
                        st.caption(t("This is what goes into the client's PDF. The shifts and the cuts come straight "
                                     "from the calculation; the rest is the assistant's draft. Change anything you need."))
                        for _k in USER_SCHEMA:
                            st.text_area(t(_IU_TITULOS[_k]), value=interp_usr.get(_k) or "", key=_clave_iu(r, _k),
                                         height=170 if _k in ("implementacion", "verificacion", "cortes") else 120)
                    _gen_cli = st.button(t(":material/description: Generate the client report"), width="stretch",
                                         key="sv_gen_informe_cliente", disabled=_calc_viejo)
                # ⚠️ v685 · Con cambios de la oficina en las cajas, pregunta antes: reescribir los sustituye (y antes
                # los tiraba sin decirlo). Sin cambios, reescribe sin más.
                _edit_iu = _cajas_editadas(r) if interp_usr.get("_ok") else []
                _rw_pide = bool(_edit_iu) and st.session_state.get("_sv_rw_pide") == r.get("_n", 0)
                if st.button(t(":material/refresh: Rewrite the interpretation"), key="sv_reescribir_ia",
                             type="tertiary", disabled=_rw_pide,
                             help=t("Writes both interpretations again for the active solution, without recalculating "
                                    "or sending the internal email.")):
                    st.session_state["_sv_rw_pide" if _edit_iu else "_sv_rw_hacer"] = r.get("_n", 0)
                    st.rerun()
                if _rw_pide:
                    st.warning(t(":material/warning: Rewriting replaces what you changed in: {cajas}. Rewrite it anyway?",
                                 cajas=", ".join(_edit_iu)))
                    _rw1, _rw2 = st.columns(2)
                    if _rw1.button(t(":material/refresh: Yes, rewrite it"), key="sv_rw_si", width="stretch"):
                        st.session_state.pop("_sv_rw_pide", None)
                        st.session_state["_sv_rw_hacer"] = r.get("_n", 0)
                        st.rerun()
                    if _rw2.button(t(":material/undo: Keep my changes"), key="sv_rw_no", width="stretch"):
                        st.session_state.pop("_sv_rw_pide", None)
                        st.rerun()
                if _gen_cli:
                    with st.spinner(t("Generating the client report...")):
                        user_pdf = generate_user_report(
                            project_params      = r["all_params"],
                            calculated          = r["limits"],
                            optimizer_result    = r["optimizer_result"],
                            lim_map             = r["lim_map"],
                            survey_cols         = SURVEY_COLS,
                            interpretation_user = _iu_final(r),       # v652 · D: lo que dejó la oficina
                            schedule            = r.get("schedule"),
                            plumb               = r.get("plumb"),
                        )
                    # v590 · «Client_report_Bondi_Junction_Tower_Lift_1.pdf» (era
                    # «informe_Bondi_Junction_Tower_—_Lift_1.pdf», con la raya larga dentro)
                    proj = nombre_archivo(r["all_params"].get("PROYECTO"), "survey")
                    st.download_button(
                        label     = t(":material/download: Download the client report"),
                        data      = user_pdf,
                        file_name = f"Client_report_{proj}.pdf",
                        mime      = "application/pdf",
                        width="stretch"
                    )
            else:
                st.info(t("Do the calculation first so the report can be generated."))

        # ══════════════════════════════════════════════════════
        # PASO 7 — GUARDAR COMO PROYECTO  (solo administrador / propietario)
        # ══════════════════════════════════════════════════════
        # ══════════════════════════════════════════════════════
        # GUARDAR EN EL PROYECTO  (v135: el survey ya NO crea proyectos)
        # ══════════════════════════════════════════════════════
        # El survey pasa a ser una herramienta que ALIMENTA un proyecto, igual
        # que Plomadas, Cortes o Belting. El proyecto se crea aparte, en
        # 🛠 Mi grupo → ➕ Nuevo proyecto. Motivo: la obra existe antes que el
        # survey, y atar la creación al survey obligaba a tenerlo hecho para
        # poder dar de alta el proyecto.
        # ⚠️ v625 · El campo también guarda (mide en la obra y su survey se perdía al salir), en
        # la obra de este cálculo y SIN PISAR uno guardado: `_survey_para_la_oficina`.
        _es_campo = _ROL == "field"
        if _ROL in ("administrator", "owner", "field"):
            st.header(t(":material/save: Save to the project"))
            if not st.session_state.get("calc_results"):
                st.info(t("Calculate first so the survey can be saved to a project."))
            elif not projects_data.is_configured():
                st.caption(t(":material/lock: This needs Google Sheets configured."))
            else:
                r  = st.session_state.calc_results
                ap = r["all_params"]
                _usr = st.session_state.get("auth", {}).get("usuario", "")
                _proys = (projects_data.list_projects() if _ROL == "owner"
                          else projects_data.list_projects_for_field(_usr, grupo=_GRUPO)
                          if _es_campo else projects_data.list_projects(_GRUPO))
                # ⚠️ v590 · Solo obras donde un survey tiene sentido (instalaciones abiertas: el
                # MISMO filtro que el selector del plano, `plan_ui.es_de_herramientas`) más la de
                # ESTE cálculo, y esa YA ELEGIDA. Antes salían todas sin elegir ninguna, y al
                # teclear «Lift 1» la primera que casaba era Penrith, una obra CANCELADA.
                _dest = str(r.get("prj_id", "") or "")
                _proys = [p for p in _proys
                          if plan_ui.es_de_herramientas(p) or str(p.get("ID", "")) == _dest]
                # El campo puede haber fichado en una obra a la que no está asignado
                if _es_campo and _dest and not any(str(p.get("ID", "")) == _dest for p in _proys):
                    _proys += [p for p in [projects_data.get_project(_dest)] if p]
                if not _proys and _es_campo:
                    st.info(t("You have no open installation project to attach this survey to. Ask "
                              "the office to assign you to the project."))
                elif not _proys:
                    # v590 · un botón, no una ruta («My company → …», que ya no existe)
                    st.info(t("There are no open installation projects to attach this survey to. "
                              "Create one in Projects and come back here."))
                    if st.button(t(":material/folder: Open Projects"), key="sv_ir_proyectos"):
                        st.session_state["_admin_nav_pending"] = (
                            ("administracion", "📁 Proyectos") if _ROL == "owner"
                            else ("proyectos", "📊 Proyectos"))
                        st.rerun()
                else:
                    # v626 · Al campo no: nombra el informe que no ve, y con un survey ya guardado
                    # es falso (lo suyo NO se adjunta). Abajo se le dice lo que va a pasar.
                    if not _es_campo:
                        st.caption(t("The parameters, the matrix and the interpretations are attached to the project, and the drawing, the matrix and the client report are filed. The project's schedule and progress are NOT touched."))
                    _idmap = {f"{p.get('Name')} ({p.get('ID')})": p for p in _proys}
                    _lbl_dest = next((k for k, p in _idmap.items()
                                      if str(p.get("ID", "")) == _dest), None)
                    if _es_campo and _lbl_dest:
                        # v625 · El campo no elige: es la obra donde midió.
                        _prj = _idmap[_lbl_dest]
                        st.caption(t(":material/save: It will be saved to **{x}**.",
                                     x=literal_md(_prj.get("Name"))))
                    else:
                        # Se ASIGNA (trampa 31) una vez por cálculo, o si el widget es nuevo; si
                        # quien guarda elige otra, se respeta. Un valor que ya no está, fuera.
                        if (_lbl_dest and ("sv_prj_sel" not in st.session_state
                                           or st.session_state.get("_sv_dest_n") != r.get("_n"))):
                            st.session_state["sv_prj_sel"] = _lbl_dest
                            st.session_state["_sv_dest_n"] = r.get("_n")
                        elif st.session_state.get("sv_prj_sel") not in [_VACIO, *_idmap]:
                            st.session_state["sv_prj_sel"] = _lbl_dest or _VACIO
                        _sel = st.selectbox(t("Target project"),
                                            [_VACIO] + list(_idmap.keys()),
                                            key="sv_prj_sel")
                        if not _sel or _sel == _VACIO:
                            st.caption(t("Choose which project to attach this survey to."))
                            _prj = None
                        else:
                            _prj = _idmap[_sel]

                    # v625 · Lo que va a pasar, dicho ANTES de tocar el botón
                    _ya_hay = _es_campo and _prj is not None and projects_data.tiene_survey(_prj)
                    if _ya_hay:
                        st.info(t(":material/info: **{x}** already has a saved survey, and this "
                                  "one will not replace it: it is saved as a new calculation and "
                                  "the office decides which one stays.",
                                  x=literal_md(_prj.get("Name"))))

                    # v682 · La oficina SÍ sustituye el Survey de la obra al guardar: se dice antes (lo hacía en silencio)
                    if not _es_campo and _prj is not None and projects_data.tiene_survey(_prj):
                        st.info(t(":material/info: **{x}** already has a saved survey: saving this one replaces it. The "
                                  "previous client report stays in Files.", x=literal_md(_prj.get("Name"))))

                    # NS del plano vs NS del proyecto: avisar, nunca pisar en silencio
                    # (protegido: _prj es None mientras no se elija destino)
                    try:
                        assert _prj is not None
                        _ns_prj = int(float(_prj.get("NS") or 0))
                        _ns_sv  = int(float(ap.get("NS") or 0))
                        if _ns_prj and _ns_sv and _ns_prj != _ns_sv:
                            st.warning(t(":material/warning: The project has **NS = {a}** and this "
                                         "survey has **NS = {b}**. Check which one is right: the "
                                         "project schedule was worked out with its own.",
                                         a=_ns_prj, b=_ns_sv))
                    except Exception:
                        pass

                    if _calc_viejo:
                        st.caption(t(":material/sync: Recalculate first: what would be saved is the previous calculation."))
                    if st.button(t(":material/save: Save as a new calculation") if _ya_hay else
                                 t(":material/save: Save the survey to this project"),
                                 width="stretch", key="sv_save_prj",
                                 disabled=(_prj is None) or _calc_viejo):
                        _pid = str(_prj.get("ID", ""))
                        from core import tenant
                        tenant.quedarse_en(_prj.get("Group"))      # v769 · ACC-05
                        # ⚠️ v681 · H2 del ciclo 4: lo que se archiva en la obra lleva la identidad de ESA obra. Calculado
                        # sin obra arriba (cálculo suelto) y guardado aquí, el informe del cliente archivado salía con
                        # «Project / Client / Model —» y ParamsJSON con PROYECTO y CLIENTE vacíos.
                        ap.update({"PROYECTO": str(_prj.get("Name", "")), "CLIENTE": str(_prj.get("Client", "")),
                                   "UBICACION": str(_prj.get("Location", "")), "MODELO": str(_prj.get("Model", "")),
                                   "INGENIERO": projects_data.head_installers_label(
                                       _prj, str(_prj.get("Group", _GRUPO)))})
                        # ⚠️ v775 · SUR-10: y la solución ACTIVA, para que al recalcular la obra salga la misma
                        _b10 = (r.get("optimizer_result") or {}).get("best") or {}
                        ap.update({"SOL_RL": _b10.get("rl"), "SOL_FB": _b10.get("fb_applied", _b10.get("fb"))} if _b10 else {})
                        # v652 · C: lo que se guarda es de la solución ACTIVA (el campo no ve el informe del cliente,
                        # donde se reescribe; si eligió otra, aquí).
                        if _ia_vieja(r):
                            with st.spinner(t(":material/smart_toy: Rewriting the interpretation for the active solution...")):
                                _reescribir_ia(r)
                        _matriz = (r["survey_orig"].to_dict("records")
                                   if hasattr(r.get("survey_orig"), "to_dict") else [])
                        _best = (r.get("optimizer_result") or {}).get("best") or {}
                        _resumen = (f"RL {cota(_best.get('rl', 0), 1, signo=True)} · "              # v763 · A4
                                    f"FB {cota(_best.get('fb_applied', _best.get('fb', 0)), 1, signo=True)} · "
                                    f"{_best.get('total_off', 0)} out of limit")
                        # La pregunta de verdad, FRESCA (lo de arriba sale de la caché): otro
                        # instalador puede haber guardado el suyo hace un momento.
                        _a_oficina = _es_campo and not projects_data.survey_libre(_pid)
                        ok, msg = ((_survey_para_la_oficina(_prj, ap, _matriz, _resumen, _usr,
                                                            _GRUPO), "") if _a_oficina else
                                   projects_data.attach_survey(
                                       _pid, params=ap, matriz=_matriz,
                                       interp={"admin": r.get("interpretation"),
                                               "user":  _iu_final(r)}))
                        if _a_oficina:
                            if ok:
                                flash.exito(t(":material/check_circle: Saved in **{x}** as a new "
                                              "calculation ({i}). The office decides whether it "
                                              "replaces the survey already there.",
                                              x=literal_md(_prj.get("Name")), i=ok))
                        elif not ok:
                            st.error(t("It could not be saved: {e}", e=msg))
                        else:
                            # v625 · Su botón lleva a la ficha de la oficina: el campo no la tiene
                            if not _es_campo:
                                st.session_state["_prj_creado"] = {
                                    "id": _pid, "nombre": str(_prj.get("Name", ""))}

                            # Registro en el historial de cálculos del proyecto
                            try:
                                toolruns.registrar(
                                    pid=_pid, grupo=str(_prj.get("Group", _GRUPO)),
                                    herramienta="survey", resumen=_resumen,
                                    # v681 · H16: el FB APLICADO (el del resumen); guardaba el del barrido
                                    datos={"rl": _best.get("rl"),
                                           "fb": _best.get("fb_applied", _best.get("fb")),
                                           "total_off": _best.get("total_off"),
                                           "ns": ap.get("NS")},
                                    usuario=_usr)
                            except Exception as e:
                                # El survey YA quedó guardado en el proyecto; esto solo
                                # alimenta el historial de cálculos (v131). No se avisa
                                # en pantalla para no ensuciar el éxito, pero deja rastro.
                                logger.warning(
                                    "survey_ui: el cálculo no entró al historial "
                                    "del proyecto %s: %s", _pid, e)

                            # Documentos base en Drive (best-effort)
                            if drive_store.is_configured() and drive_store.is_available():
                                _fallos = []
                                # ⚠️ v590 · Los NOMBRES de archivo en inglés («plano.pdf»,
                                # «matriz_survey.csv», «informe_cliente.pdf» salían así en
                                # Files) y lo que falla, también. El TIPO («plano»,
                                # «matriz_survey», «informe_cliente») es la clave de permisos
                                # y orden (`projects_ui._TIPO_*`): NO cambia.
                                with st.spinner(t("Filing documents in Drive...")):
                                    # ⚠️ v682 · H8/H9 del ciclo 4: con la obra y la fecha en el NOMBRE, como las
                                    # herramientas: salían «drawing.pdf», «survey_matrix.csv» y «client_report.pdf», y al
                                    # guardar otra vez quedaban DOS de cada sin forma de saber cuál vale. Y el plano, solo
                                    # si la obra aún no tiene uno: guardar el Survey lo volvía a archivar.
                                    _nom_f = nombre_archivo(_prj.get("Name"), _pid)
                                    _marca_f = clock.now().strftime("%Y-%m-%d_%H%M")
                                    try:
                                        _ya_plano = any(str(_dd.get("Type", "")) == "plano"
                                                        for _dd in projects_data.list_documents(_pid))
                                    except Exception:
                                        _ya_plano = False
                                    try:
                                        pb = st.session_state.get("pdf_bytes")
                                        if pb and not _ya_plano:
                                            _n_pl = f"Drawing_{_nom_f}.pdf"
                                            fid = drive_store.upload(_pid, _n_pl, pb, "application/pdf")
                                            projects_data.registrar_documento(_pid, _n_pl, "plano", fid, _usr)
                                    except Exception:
                                        _fallos.append(t("the drawing"))
                                    try:
                                        from core import csv_seguro
                                        csv = csv_seguro.tabla(r["survey_orig"]).to_csv(index=False).encode("utf-8")   # v654
                                        _n_mx = f"Survey_matrix_{_nom_f}_{_marca_f}.csv"
                                        fid = drive_store.upload(_pid, _n_mx, csv, "text/csv")
                                        projects_data.registrar_documento(_pid, _n_mx, "matriz_survey", fid, _usr)
                                    except Exception:
                                        _fallos.append(t("the matrix"))
                                    try:
                                        if _iu_final(r).get("_ok"):
                                            pdfb = generate_user_report(
                                                project_params=r["all_params"],
                                                calculated=r["limits"],
                                                optimizer_result=r["optimizer_result"],
                                                lim_map=r["lim_map"],
                                                survey_cols=SURVEY_COLS,
                                                interpretation_user=_iu_final(r),
                                                schedule=r.get("schedule"), plumb=r.get("plumb"))
                                            _n_ic = f"Client_report_{_nom_f}_{_marca_f}.pdf"
                                            fid = drive_store.upload(_pid, _n_ic, pdfb, "application/pdf")
                                            projects_data.registrar_documento(_pid, _n_ic, "informe_cliente", fid, _usr)
                                    except Exception:
                                        _fallos.append(t("the client report"))
                                # v542 · Por `flash`: el guardado termina en `st.rerun()`
                                # (el survey empieza de cero) y un caption se perdería.
                                if _fallos:
                                    flash.aviso(t(":material/attach_file: Documents filed, except: {x}.",
                                                  x=", ".join(_fallos)))
                                else:
                                    flash.info(t(":material/attach_file: Documents filed in Drive."))
                            elif drive_store.is_configured():
                                flash.aviso(t(":material/attach_file: Documents not filed: Drive is not connected."))

                            flash.exito(t(":material/check_circle: Survey saved to **{x}**.",
                                          x=f"{_pid} · {literal_md(_prj.get('Name'))}"))
                        if ok:
                            # ⚠️ v542 · Guardado en su proyecto, el survey EMPIEZA DE CERO
                            # (decisión del usuario: no se mezcla información de proyectos):
                            # el siguiente no puede arrastrar nada de este. El selector del
                            # admin vuelve a «sin proyecto» (asignado) y se vuelve a los datos.
                            st.session_state["_reset_survey"] = True
                            st.session_state["pl_prj_sv"] = plan_ui.SIN_PROYECTO
                            st.session_state["_fase_pending"] = _FASE_DATOS
                            st.rerun()
