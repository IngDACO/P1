# -*- coding: utf-8 -*-
"""v751 · el Pending Items Tracker del 07/12 validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 1ª tanda:
las herramientas y el plano. «Correcto / Ya puedes continuar con todo y no dejes nada pendiente».

#31  Survey → Configuration y Plumb preguntaban con R/L y N/Y → Right/Left y No/Yes (el valor guardado NO cambia).
#28  El Survey ofrecía subir el PDF con el plano de la obra ya leído → plegado en «Use another drawing (PDF)».
#33  «Start a new survey» no borraba lo leído: el «Drawings PDF» sin clave conservaba el archivo y se LEÍA otra vez, y
     la obra elegida volvía a rellenar los campos → clave nueva al limpiar y la obra se suelta («No project»); el campo
     no elige (manda su fichaje): se dice.
#32  Sin NUMBER OF STOPS en el plano el Survey se quedaba en 2 con la obra en 10 → plano, si no la obra, si no 2; y bajo
     «Stops (NS)» de dónde salió.
#35  Un plano del que no se leyó NADA decía en las herramientas «PRJ · 0/17 parameters» y una lista larga → la regla de
     v710 (`plan_data.calidad`) con su camino («upload a readable PDF in Files» + el botón).
#38  «Does the project have no drawing? Upload it here» salía con el plano de la obra → solo si hace falta.
D1   El lado del contrapeso del plano («COUNTERWEIGHT LOCATION (LIFT HANDING) SIDE (LEFT)») = el lado Omega.
D5   `page_texts` lee cada página UNA vez (antes, dos): el texto, carácter por carácter igual (los 451 PDF reales).

Sin red ni escrituras: lo sustituido vive dentro de los guiones de AppTest (cada uno arranca con su `from_string`).
"""
import ast
import io
import os
import sys
import tokenize

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS = []
N_OK = [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read().replace("\r\n", "\n")


def sin_comentarios(src):
    """El código sin comentarios ni docstrings (trampa 2: un comentario mío no es uso)."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            continue
        out.append(tok.string if tok.type != tokenize.STRING or not tok.string.startswith(('"""', "'''")) else '""')
    return " ".join(out)


from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import plan_data, plan_ui                                           # noqa: E402

PRJ = '{"ID": "PRJ-1", "Name": "Obra uno", "Type": "Installation", "Status": "In progress", "Group": "cliente1", "NS": "10"}'
LABEL = "Obra uno (PRJ-1)"
CABEZA = r'''
import streamlit as st
st.session_state.setdefault("auth", st.session_state.get("_AUTH") or
                            {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import projects as P, plan_data, plan_ui, incrustar, toolruns
PRJ = dict(''' + PRJ + r''', **(st.session_state.get("_PRJ_EXTRA") or {}))
P.is_configured = lambda: True
P.list_projects = lambda *a, **k: [PRJ]
P.list_projects_for_field = lambda *a, **k: [PRJ]
P.head_installers_label = lambda *a, **k: "Head"
plan_data.del_proyecto = lambda pid: st.session_state.get("_PLANO", {})
plan_ui._proyecto_fichado = lambda auth: PRJ if st.session_state.get("_FICHADO") else None
incrustar.dibujo = lambda html, *a, **k: None
incrustar.script = lambda html, *a, **k: None
toolruns.is_configured = lambda: False
'''
GS = CABEZA + r'''
from core import survey_ui as SU
SU.init_state()
SU.render_survey_tab(st.session_state["auth"]["rol"], "cliente1")
'''
COMPLETO = {"params": {"BKS": 1600.0, "TKSW": 900.0, "SF1": 150.0, "SF2": 150.0, "BS": 2024.0, "SG": 300.0,
                       "TG": 100.0},
            "ns": 8, "rail": "T75-3/B", "rail_altura": 62.0, "hq": 14045, "hgp": 85, "hkp": 210,
            "lfkk": 1200, "lfgk": 1000, "hsg": 900, "hss2": 300, "hp": 150, "faltan": [], "n_params": 7,
            "n_total": 17}
SIN_NS = dict(COMPLETO, ns=None, faltan=["NS"])
NADA = {"params": {}, "ns": None, "rail": None, "modelo": None, "hq": None, "hgp": None, "hkp": None, "lfkk": None,
        "lfgk": None, "faltan": ["BKS", "NS"], "n_params": 0, "n_total": 17}


def textos(at):
    return " | ".join(str(x.value) for x in list(at.caption) + list(at.info) + list(at.warning) + list(at.markdown))


def en_bloque(bloque, tipo):
    """Los elementos de `tipo` DENTRO de un bloque (recursivo)."""
    out = []
    for c in getattr(bloque, "children", {}).values():
        if type(c).__name__ == tipo:
            out.append(c)
        out += en_bloque(c, tipo)
    return out


def expander(at, etiqueta):
    return next((e for e in at.expander if e.label == etiqueta), None)


def subidores(at):
    return [x.key for x in at.get("file_uploader")]


try:
    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("#31. Right/Left y No/Yes (el valor guardado sigue siendo R/L/N/Y)")
    from core import ui_common as UI
    chk("`lado`: R → Right, L → Left; lo demás, tal cual", (UI.lado("R"), UI.lado("L"), UI.lado("x")) ==
        ("Right", "Left", "x"))
    chk("`si_no`: N → No, Y → Yes", (UI.si_no("N"), UI.si_no("Y")) == ("No", "Yes"))
    # la RED: toda radio/selectbox de la app con opciones solo de R/L o N/Y lleva `format_func`
    SIGLAS = {"R", "L", "N", "Y"}

    def sin_formato(src, nombre):
        malas = []
        for n in ast.walk(ast.parse(src)):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ("radio", "selectbox", "segmented_control", "pills")):
                continue
            ops = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "options"), None)
            if not isinstance(ops, (ast.List, ast.Tuple)) or not ops.elts:
                continue
            vals = [e.value for e in ops.elts if isinstance(e, ast.Constant)]
            if len(vals) == len(ops.elts) and set(vals) <= SIGLAS and not any(k.arg == "format_func"
                                                                            for k in n.keywords):
                malas.append(f"{nombre}:{n.lineno}")
        return malas

    # la sonda, validada antes con un caso MALO (trampa 12)
    chk("la red ve un caso malo (`st.radio('x', ['R', 'L'])` sin format_func)",
        sin_formato("import streamlit as st\nst.radio('x', ['R', 'L'], key='a')\n", "prueba") == ["prueba:2"])
    _malas = []
    _carpeta = os.path.join(RAIZ, "core")
    for f in sorted(os.listdir(_carpeta)):
        if f.endswith(".py"):
            _malas += sin_formato(fuente(os.path.join("core", f)), f)
    chk("⚠️ en TODA la app, ninguna pregunta con R/L o N/Y en letras sueltas", not _malas, _malas)
    _su = sin_comentarios(fuente("core/survey_ui.py"))
    chk("las 6 del Survey (Omega, offset, muro sí/no, lado del muro, controlador sí/no y su lado) con su formato",
        _su.count("format_func = _ui . lado") == 4 and _su.count("format_func = _ui . si_no") == 2,
        (_su.count("format_func = _ui . lado"), _su.count("format_func = _ui . si_no")))
    chk("…y la de Plumb («Omega side»)", "format_func = _ui . lado" in sin_comentarios(fuente("core/plumb_ui.py")))

    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("\n#32. Las paradas: plano, si no la obra, si no 2")
    chk("`ns_y_fuente`: el plano manda (8 del plano con la obra en 10)",
        plan_data.ns_y_fuente({"NS": "10"}, {"ns": 8}) == (8, "drawing"))
    chk("…sin NS en el plano, la obra (10)", plan_data.ns_y_fuente({"NS": "10"}, {"ns": None}) == (10, "project"))
    chk("…sin plano, la obra", plan_data.ns_y_fuente({"NS": "6"}, {}) == (6, "project"))
    chk("…ni plano ni obra (o fuera de 2–50): nada (el Survey se queda en su 2)",
        plan_data.ns_y_fuente({"NS": ""}, {}) == (0, "") and plan_data.ns_y_fuente({"NS": "1"}, {"ns": 99}) == (0, "")
        and plan_data.ns_y_fuente(None, {}) == (0, ""))

    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = SIN_NS
    at.run()
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("sin excepción", not at.exception, [e.value for e in at.exception][:1])
    chk("⚠️ PRJ-0034/0037: el plano sin NUMBER OF STOPS y la obra en 10 → NS = 10 (antes, 2)",
        at.session_state["ns"] == 10 and len(at.session_state["survey_df"]) == 10,
        (at.session_state["ns"], len(at.session_state["survey_df"])))
    chk("…y bajo «Stops (NS)»: «From the project»", ":material/folder: From the project" in textos(at), textos(at)[:300])
    at.number_input(key="ns").set_value(5).run()
    chk("…tecleado otro (5): se queda y ya no dice de dónde salió", at.session_state["ns"] == 5
        and ":material/folder: From the project" not in textos(at) and "From the drawing" not in textos(at))

    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = COMPLETO
    at.run()
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("con NS en el plano (8) y la obra en 10 → 8, «From the drawing»", at.session_state["ns"] == 8
        and ":material/description: From the drawing" in textos(at), (at.session_state["ns"], textos(at)[:200]))

    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = {}
    at.session_state["_PRJ_EXTRA"] = {"NS": "6"}
    at.run()
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("una obra SIN plano (NS 6) → 6, «From the project»", at.session_state["ns"] == 6
        and "From the project" in textos(at), (at.session_state["ns"], textos(at)[:200]))

    at = AppTest.from_string(GS, default_timeout=180)
    at.run()
    chk("sin obra: 2 y sin decir nada", at.session_state["ns"] == 2 and "From the project" not in textos(at)
        and "From the drawing" not in textos(at))

    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("\n#28. Con el plano de la obra leído, el PDF va plegado")
    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = COMPLETO
    at.run()
    chk("sin obra: «Drawings PDF» a la vista (no hay plano que usar)",
        expander(at, "Use another drawing (PDF)") is None and "sv_pdf_0" in subidores(at), subidores(at))
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    _ex = expander(at, "Use another drawing (PDF)")
    chk("⚠️ con la obra y su plano: «Use another drawing (PDF)» plegado, con el subidor DENTRO",
        _ex is not None and [x.key for x in en_bloque(_ex, "FileUploader")] == ["sv_pdf_0"],
        None if _ex is None else [x.key for x in en_bloque(_ex, "FileUploader")])
    chk("…cerrado al llegar", _ex is not None and not _ex.proto.expanded)

    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = NADA
    at.run()
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("con un plano del que NO se leyó nada: a la vista (hay que subir uno legible)",
        expander(at, "Use another drawing (PDF)") is None and "sv_pdf_0" in subidores(at), subidores(at))

    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("\n#33. «Start a new survey» empieza de verdad de cero")
    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = COMPLETO
    at.run()
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("antes: la obra elegida y BKS 1600 del plano", at.session_state["pl_prj_sv"] == LABEL
        and at.session_state["inp_BKS"] == 1600.0)
    next(b for b in at.button if b.key == "btn_reset_survey").click()
    at.run()
    chk("sin excepción", not at.exception, [e.value for e in at.exception][:1])
    chk("⚠️ la obra se SUELTA («no project») — si no, su plano lo rellena otra vez",
        at.session_state["pl_prj_sv"] == plan_ui.SIN_PROYECTO and at.selectbox(key="pl_prj_sv").value ==
        plan_ui.SIN_PROYECTO, at.session_state["pl_prj_sv"])
    chk("…y los campos del plano, a cero (BKS 0) y NS 2", at.session_state["inp_BKS"] == 0.0
        and at.session_state["ns"] == 2, (at.session_state["inp_BKS"], at.session_state["ns"]))
    chk("⚠️ el «Drawings PDF» con CLAVE NUEVA (sv_pdf_1): nace vacío y no se vuelve a leer",
        subidores(at)[:1] == ["sv_pdf_1"], subidores(at))
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("⚠️ volver a elegir LA MISMA obra pone otra vez sus paradas (8) y su plano (`_sv_ns_obra` se olvida al limpiar)",
        at.session_state["ns"] == 8 and at.session_state["inp_BKS"] == 1600.0,
        (at.session_state["ns"], at.session_state["inp_BKS"]))

    # el campo con su fichaje: la obra no se puede soltar → se dice
    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_AUTH"] = {"usuario": "campo1", "nombre": "Campo", "rol": "field", "grupo": "cliente1"}
    at.session_state["_FICHADO"] = True
    at.session_state["_PLANO"] = COMPLETO
    at.run()
    chk("el campo fichado: sin excepción y el plano de su obra (BKS 1600)", not at.exception
        and at.session_state["inp_BKS"] == 1600.0, [e.value for e in at.exception][:1])
    next(b for b in at.button if b.key == "btn_reset_survey").click()
    at.run()
    chk("⚠️ …al empezar de cero lo DICE: «Started over. **Obra uno** is still your project…»",
        "Started over. **Obra uno** is still your project, so its drawing fills in the drawing fields again."
        in textos(at), textos(at)[:400])
    at.run()
    chk("…una vez (la pasada siguiente ya no)", "Started over." not in textos(at))
    _lim = fuente("core/survey_ui.py")
    chk("`_limpiar_survey` sube la generación del subidor (la usan el botón, el cambio de obra y el guardado)",
        '_sv_pdf_gen"] = int(st.session_state.get("_sv_pdf_gen", 0)) + 1' in _lim)

    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("\n#35. Un plano del que no se leyó nada, en la cabecera de las herramientas")
    GC = CABEZA + r'''
plan_ui._cabecera(PRJ, st.session_state.get("_PLANO", {}), fichado=bool(st.session_state.get("_FICHADO")))
'''
    at = AppTest.from_string(GC, default_timeout=60)
    at.session_state["_PLANO"] = NADA
    at.run()
    _w = " | ".join(str(x.value) for x in at.warning)
    chk("⚠️ «Nothing could be read from **Obra uno**'s drawing (it may be a scan): upload a readable PDF in …Files»",
        "Nothing could be read from **Obra uno**'s drawing (it may be a scan): upload a readable PDF in the project's"
        in _w, _w)
    chk("…ni «0/17 parameters» ni la lista de lo que falta", "0/17" not in textos(at)
        and "did not give" not in textos(at), textos(at)[:300])
    chk("…con el botón a Files (oficina)", any(b.key == "pl_ir_archivos_PRJ-1" for b in at.button))
    at = AppTest.from_string(GC, default_timeout=60)
    at.session_state["_AUTH"] = {"usuario": "campo1", "nombre": "Campo", "rol": "field", "grupo": "cliente1"}
    at.session_state["_PLANO"] = NADA
    at.session_state["_FICHADO"] = True
    at.run()
    _w = " | ".join(str(x.value) for x in at.warning)
    chk("el campo: «Ask the office to upload a readable PDF…», sin botón, y dónde está fichado",
        "Ask the office to upload a readable PDF in the project's Files" in _w
        and not any(b.key == "pl_ir_archivos_PRJ-1" for b in at.button)
        and "Clocked in at **Obra uno**" in textos(at), (_w, textos(at)[:200]))
    at = AppTest.from_string(GC, default_timeout=60)
    at.session_state["_PLANO"] = SIN_NS
    at.run()
    chk("un plano a medias sigue como antes (lo leído y lo que falta)", "7/17" in textos(at)
        and "The drawing did not give: NS" in textos(at) and not at.warning, textos(at)[:300])

    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("\n#38. «Does the project have no drawing?» solo si hace falta")
    _VIEJO = "Does the project have no drawing? Upload it here"
    chk("sin obra o sin plano: el de siempre", plan_ui.etiqueta_otro_plano(None, {}, ["hkp"]) == _VIEJO
        and plan_ui.etiqueta_otro_plano({"ID": "x"}, {}, ["hkp"]) == _VIEJO)
    chk("un plano del que no se leyó nada: «Upload a readable drawing here»",
        plan_ui.etiqueta_otro_plano({"ID": "x"}, NADA, ["hkp"]) == "Upload a readable drawing here")
    chk("un plano que trae todo lo de ESA herramienta: no hace falta (None)",
        plan_ui.etiqueta_otro_plano({"ID": "x"}, COMPLETO, ["hkp"]) is None)
    chk("…y uno que no trae lo suyo lo dice: «…does not give LFGK: upload another drawing here»",
        plan_ui.etiqueta_otro_plano({"ID": "x"}, dict(COMPLETO, lfgk=None), ["lfkk", "lfgk"])
        == "The project's drawing does not give LFGK: upload another drawing here")
    chk("`falta_del_plano` mira las cotas («params.SG») y los sueltos",
        plan_ui.falta_del_plano({"params": {"BKS": 1}, "hkp": 2}, ["params.BKS", "params.SG", "hkp", "hq"])
        == ["SG", "HQ"])

    HERR = [("plumb_ui", "render_plumb_tab", "plb"), ("rail_cut_ui", "render_rail_cut_tab", "rail"),
            ("buffer_cut_ui", "render_buffer_cut_tab", "buf"), ("belting_ui", "render_belting_tab", "blt")]
    SEL = {"plb": "pl_prj_plb", "rail": "pl_prj_rc", "buf": "pl_prj_bc", "blt": "pl_prj_belt"}
    for mod, fn, k in HERR:
        G = CABEZA + f"\nfrom core import {mod}\n{mod}.{fn}()\n"
        a = AppTest.from_string(G, default_timeout=120)
        a.session_state["_PLANO"] = COMPLETO
        a.run()
        _sin = expander(a, _VIEJO) is not None
        a.selectbox(key=SEL[k]).set_value(LABEL).run()
        _con = [e.label for e in a.expander if "drawing" in e.label.lower() and "upload" in e.label.lower()]
        chk(f"⚠️ {mod}: sin obra, «Does the project have no drawing?»; con la obra y su plano, NINGUNO",
            not a.exception and _sin and not _con, ([e.value for e in a.exception][:1], _sin, _con))
    a = AppTest.from_string(CABEZA + "\nfrom core import rail_cut_ui\nrail_cut_ui.render_rail_cut_tab()\n",
                            default_timeout=120)
    a.session_state["_PLANO"] = dict(COMPLETO, lfgk=None)
    a.run()
    a.selectbox(key="pl_prj_rc").set_value(LABEL).run()
    chk("Rails con un plano sin LFGK: «The project's drawing does not give LFGK: upload another drawing here»",
        expander(a, "The project's drawing does not give LFGK: upload another drawing here") is not None,
        [e.label for e in a.expander])
    a = AppTest.from_string(CABEZA + "\nfrom core import belting_ui\nbelting_ui.render_belting_tab()\n",
                            default_timeout=120)
    a.session_state["_PLANO"] = dict(COMPLETO, hsg=None)
    a.run()
    a.selectbox(key="pl_prj_belt").set_value(LABEL).run()
    chk("Belting caso I no pide HSG (es del caso II): ninguno", not [e for e in a.expander if "HSG" in e.label],
        [e.label for e in a.expander])

    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("\nD1. El lado del contrapeso del plano = el lado Omega")
    from extractors import schindler as S
    _pt = S.page_texts
    try:
        def _con(paginas):
            S.page_texts = lambda f: paginas
            return S.extract_counterweight_side(None)
        chk("«COUNTERWEIGHT LOCATION (LIFT HANDING) SIDE (LEFT)» → L",
            _con([("ZEZ R 0\nCOUNTERWEIGHT LOCATION (LIFT HANDING) SIDE (LEFT)\nTHE LIFT SHAFT", "")])
            == {"lado": "L", "lados": ["L"]})
        chk("el plano de TABLA (la etiqueta en una línea, «… 400 V SIDE (RIGHT) 0 9 9 …» en otra) → R",
            _con([("SUPPLY VOLTAGE COUNTERWEIGHT LOCATION (LIFT HANDING)NUMBER OF STOPS\n999 9.9 kW 400 V SIDE (RIGHT) "
                   "0 9 9 99.999 m", "")]) == {"lado": "R", "lados": ["R"]})
        chk("⚠️ un DUPLEX (una página por ascensor: LEFT y RIGHT) → None, con los dos",
            _con([("COUNTERWEIGHT LOCATION (LIFT HANDING) SIDE (LEFT)", ""),
                  ("COUNTERWEIGHT LOCATION (LIFT HANDING) SIDE (RIGHT)", "")]) == {"lado": None, "lados": ["L", "R"]})
        chk("un «SIDE (LEFT)» en una página SIN la etiqueta no cuenta",
            _con([("DOOR PANEL SIDE (LEFT)", ""), ("NOTHING", "")]) == {"lado": None, "lados": []})
        chk("en el texto plano también (la etiqueta en una página y el valor en el texto plano de esa página)",
            _con([("COUNTERWEIGHT LOCATION (LIFT HANDING)", "SIDE (LEFT)")]) == {"lado": "L", "lados": ["L"]})
    finally:
        S.page_texts = _pt
    _ex = sin_comentarios(fuente("core/plan_data.py"))
    chk("`extraer_todo` lo lee («cw»: `cw_lado` y `cw_lados`) y NO lo pone en `faltan`",
        'extract_counterweight_side ( f )' in _ex and 'out [ "cw_lado" ] = ( r or { } ) . get ( "lado" )' in _ex
        and '"cw_lado"' not in _ex.split("faltan = [")[1].split("return out")[0], _ex.count("cw_lado"))
    _ph = {h["tool"]: h for h in plan_data.por_herramienta(dict(COMPLETO, cw_lado="L", cw_lados=["L"]))}
    chk("lo que da el plano a cada herramienta: Survey y Plumb con «Omega side (counterweight): Left»",
        ("Omega side (counterweight)", "Left") in _ph["Lift survey"]["items"]
        and ("Omega side (counterweight)", "Left") in _ph["Plumb lines"]["items"], _ph["Lift survey"]["items"])
    _ph = {h["tool"]: h for h in plan_data.por_herramienta(COMPLETO)}
    chk("…sin él, opcional (gris, «not on this drawing · set it by hand»), no una falta",
        "Omega side (counterweight)" in _ph["Lift survey"]["opcionales"]
        and _ph["Lift survey"]["nota_opcional"] == "not on this drawing · set it by hand")
    _ph = {h["tool"]: h for h in plan_data.por_herramienta(dict(COMPLETO, cw_lados=["L", "R"]))}
    chk("…y un DUPLEX: «both (one per lift)»",
        ("Omega side (counterweight)", "both (one per lift)") in _ph["Lift survey"]["items"])

    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = dict(COMPLETO, cw_lado="L", cw_lados=["L"])
    at.run()
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("⚠️ Survey: el plano dice LEFT → «Omega side» en Left, «From the drawing (counterweight side)»",
        at.radio(key="cfg_omega_side").value == "L"
        and ":material/description: From the drawing (counterweight side)" in textos(at),
        (at.radio(key="cfg_omega_side").value, textos(at)[:200]))
    at.radio(key="cfg_omega_side").set_value("R").run()
    at.run()
    chk("…cambiado a mano a Right: se queda (una vez por obra) y ya no dice «From the drawing»",
        at.radio(key="cfg_omega_side").value == "R" and "From the drawing (counterweight side)" not in textos(at))

    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = dict(COMPLETO, cw_lado=None, cw_lados=["L", "R"])
    at.run()
    at.selectbox(key="pl_prj_sv").set_value(LABEL).run()
    chk("un DUPLEX: no elige (sigue Right) y dice que hay que elegirlo para este ascensor",
        at.radio(key="cfg_omega_side").value == "R" and "The drawing has the counterweight on the left for one lift "
        "and on the right for another: set it for this lift." in textos(at), textos(at)[:300])

    at = AppTest.from_string(GS, default_timeout=180)
    at.session_state["_PLANO"] = dict(COMPLETO, cw_lado="L", cw_lados=["L"])
    at.session_state["_sv_omega_obra"] = "PRJ-1"      # lo marca `_cargar_en_survey`
    at.session_state["cfg_omega_side"] = "R"
    at.session_state["pl_prj_sv"] = LABEL
    at.run()
    chk("⚠️ un survey CARGADO de la obra trae su lado: el del plano no lo pisa", at.radio(key="cfg_omega_side").value
        == "R", at.radio(key="cfg_omega_side").value)
    chk("…y `_cargar_en_survey` marca la obra", '_sv_omega_obra"] = str(pid)' in fuente("core/projects_ui.py"))

    a = AppTest.from_string(CABEZA + "\nfrom core import plumb_ui\nplumb_ui.render_plumb_tab()\n", default_timeout=120)
    a.session_state["_PLANO"] = dict(COMPLETO, cw_lado="L", cw_lados=["L"])
    a.run()
    a.selectbox(key="pl_prj_plb").set_value(LABEL).run()
    chk("Plumb: «Omega side» en Left, del plano", not a.exception and a.radio(key="plb_omega").value == "L"
        and "From the drawing (counterweight side)" in textos(a),
        ([e.value for e in a.exception][:1], a.radio(key="plb_omega").value))

    # ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    print("\nD5. Una sola lectura por página, con el MISMO texto")
    from io import BytesIO
    from reportlab.pdfgen import canvas as _cv
    from pypdf import PdfReader
    _b = BytesIO()
    _c = _cv.Canvas(_b)
    for i, (x, y, tx) in enumerate([(50, 800, "SF1=51"), (300, 800, "1175"), (50, 700, "TKS=30"), (50, 690, "70"),
                                     (80, 600, "COUNTERWEIGHT LOCATION (LIFT HANDING) SIDE (LEFT)")]):
        _c.drawString(x, y, tx)
    _c.showPage()
    _c.drawString(60, 500, "HKP/HGP [mm] 70 85")
    _c.showPage()
    _c.showPage()                                   # una página vacía: sin elementos
    _c.save()
    _pdf = _b.getvalue()
    _antes = []
    for pg in PdfReader(BytesIO(_pdf)).pages:
        _antes.append((S._page_text_positional(pg), pg.extract_text() or ""))
    _ahora = [S._page_texts_una_pasada(pg) for pg in PdfReader(BytesIO(_pdf)).pages]
    chk("⚠️ un PDF de prueba (3 páginas, una vacía): las dos pasadas de antes y la una de ahora dan EL MISMO texto",
        _antes == _ahora and len(_ahora) == 3, (_antes, _ahora))
    chk("…y no en vacío (trampa 1): «SF1=51 1175» separado y «HKP/HGP» en la 2ª",
        "SF1=51 1175" in _ahora[0][0] and "HKP/HGP" in _ahora[1][0], _ahora[:2])
    chk("D1 con un PDF subido A MANO (`plan_ui.lado_de_pdf`, sobre ese PDF de verdad): Left",
        plan_ui.lado_de_pdf(BytesIO(_pdf)) == {"cw_lado": "L", "cw_lados": ["L"]}, plan_ui.lado_de_pdf(BytesIO(_pdf)))
    _sv = sin_comentarios(fuente("core/survey_ui.py"))
    _sub = _sv.split("extract_number_of_stops", 1)[1].split("st . rerun ( )")[0]
    chk("⚠️ el «Drawings PDF» del Survey subido a mano pone el lado («cfg_omega_side» desde `_sv_cw_pdf`)",
        'st . session_state [ "_sv_cw_pdf" ] = plan_ui . lado_de_pdf ( pdf_file )' in _sub
        and 'st . session_state [ "cfg_omega_side" ] = st . session_state [ "_sv_cw_pdf" ] [ "cw_lado" ]' in _sub,
        _sub[-500:])
    _pb = sin_comentarios(fuente("core/plumb_ui.py"))
    chk("…y el de Plumb («plb_omega» desde `_plb_cw_pdf`, y lo dice en «From the drawing: …»)",
        'st . session_state [ "plb_omega" ] = st . session_state [ "_plb_cw_pdf" ] [ "cw_lado" ]' in _pb
        and 'found . append ( t ( "Omega side" ) )' in _pb)
    at = AppTest.from_string(GS, default_timeout=180)
    at.run()                                         # la sesión ya en marcha; después, lo que deja la subida
    at.session_state["_sv_cw_pdf"] = {"cw_lado": "L", "cw_lados": ["L"]}
    at.session_state["cfg_omega_side"] = "L"
    at.run()
    chk("…y bajo «Omega side», sin obra, «From the drawing (counterweight side)»",
        "From the drawing (counterweight side)" in textos(at), textos(at)[:200])
    next(b for b in at.button if b.key == "btn_reset_survey").click()
    at.run()
    chk("…que empezar de cero olvida", "_sv_cw_pdf" not in at.session_state
        and "From the drawing (counterweight side)" not in textos(at))
    _pts = sin_comentarios(fuente("extractors/schindler.py"))
    _seg = _pts.split("def page_texts")[1].split("def ")[0]
    _i1 = _seg.find("out . append ( _page_texts_una_pasada ( page ) )")
    _ic, _ie = _seg.find("continue", _i1), _seg.find("except", _i1)
    chk("`page_texts` usa la pasada única y sigue con la página siguiente (`continue`); las dos de antes, SOLO si "
        "fallara entera (tras su `except`)", 0 <= _i1 < _ic < _ie < _seg.find("_page_text_positional")
        and "_page_text_positional" not in _seg[:_i1], _seg[:600])

finally:
    pass

print("\n%s: %d ok, %d FALLO" % ("verif_v751", N_OK[0], len(FALLOS)))
if FALLOS:
    print("FALLOS:")
    for f in FALLOS:
        print("  - " + f)
    sys.exit(1)
print("TODO OK")
