# -*- coding: utf-8 -*-
"""v730 · la 2ª tanda de los reportes de uso de Codex (ciclos A–K de v725), «Ok dale con todo».

A1  Plumb line: con un BS incoherente el diagrama rotulaba en VERDE «= 1964.0 = BSR» con un BSR de 1840 (A19 de
    Codex). Ahora «≠ BSR 1840.0» en rojo y cuánto sobra, en el diagrama y en la ficha; y la fila de la tabla en rojo.
    + lo visto al mirar su PDF: el «⚠» salía como un CUADRO (no está en Helvetica, Symbol ni ZapfDingbats) y el rótulo
    «theoretical wall» entraba en la columna derecha.
A2  Rails, caso 2: la matriz nacía en 0 y con RO y RB tecleados calculaba RZ y RF con su 0 de partida (B17). Ahora
    nace VACÍA; una celda vacía no calcula y lo dice por ascensor; un 0 TECLEADO vale.
A3  Timeclock: «Nothing clocked today yet. Last entry: <una entrada de HOY>» (C09) → «No time on a site today yet».
A4  Quotes: con la GANANCIA tecleada, la fila seguía con el % y el precio de antes (E05) → la tabla se renueva.
A5  Quotes: totales con céntimos ($15 + $1.50 = $16.50; decía «$16», Python redondea al par) (K08, E11).
B1  El plano dice otras paradas que la obra (PRJ-0052: 4 y 2, A08): aviso al subirlo y en la ficha, botón a Data, y
    el NS se puede corregir en Data (antes solo al crear).
B2  El avance nunca redondea a 0 ni a 100 (PRJ-0049, 0,5 → «0 %»; H10) → «<1» y «99».

Sin red ni escrituras: lo sustituido se guarda al principio y se devuelve al acabar (trampa 48).
"""
import ast
import io
import json
import os
import re
import sys
import tokenize
import xml.etree.ElementTree as ET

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
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def sin_comentarios(src):
    """El código sin comentarios ni docstrings (trampa 2: un comentario mío no es uso)."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            continue
        out.append(tok.string if tok.type != tokenize.STRING or not tok.string.startswith(('"""', "'''")) else '""')
    return " ".join(out)


def funcion(src, nombre):
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


def seg(src, nombre):
    n = funcion(src, nombre)
    return ast.get_source_segment(src, n) if n else ""


import streamlit                                                               # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402
import pandas as pd                                                            # noqa: E402
from core import plumb, texto_svg as TS, plan_data, num, timeclock, clock, quotes as Q   # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


# todo lo que los guiones de AppTest sustituyen (corren en ESTE proceso: trampa 48)
guarda(streamlit, "data_editor", "html")
guarda(timeclock, "mis_fichajes")
guarda(clock, "today")
from core import plan_ui, incrustar, toolruns, projects as P, catalogo as CAT   # noqa: E402
guarda(plan_ui, "selector_proyecto")
guarda(incrustar, "dibujo", "script")
guarda(toolruns, "is_configured", "registrar")
guarda(P, "list_projects")
guarda(CAT, "list_items", "etiqueta_items")

SVG = "{http://www.w3.org/2000/svg}"
A19 = {"BKS": 1500, "RAIL": 62, "TKSW": 900, "LengthTemplate": 2100, "SF1": 150, "SF2": 150, "BSR": 1840, "BS": 1800}


def textos(svg):
    return [(x.text or "") for x in ET.fromstring(svg).iter(SVG + "text")]


def columna(svg):
    """Las cajas de la columna derecha del diagrama (x = 492): (arriba, abajo)."""
    return [(float(r.get("y")), float(r.get("y")) + float(r.get("height")))
            for r in ET.fromstring(svg).iter(SVG + "rect") if r.get("x") == "492"]


try:
    print("A1. Plumb line: «= BSR» solo si cuadra")
    r = plumb.compute_plumb(dict(A19))
    c = r.get("cierre") or {}
    chk("A19 de Codex: di + DBP + dd = 201 + 1562 + 201 = 1964 con un BSR de 1840 → NO cuadra (+124)",
        c.get("ok") is False and c.get("suma") == 1964.0 and c.get("bsr") == 1840.0 and c.get("dif") == 124.0, c)
    s = plumb.plumb_svg(r, proyecto="Lift A")
    tx = textos(s)
    chk("el diagrama: «= 1964.0 ≠ BSR 1840.0» y «+124.0 mm — does not add up»",
        "= 1964.0 ≠ BSR 1840.0" in tx and "+124.0 mm — does not add up" in tx, [x for x in tx if "BSR" in x])
    chk("⚠️ …y ya NO «= 1964.0 = BSR» (el verde de A19)", not [x for x in tx if x.endswith("= BSR")], tx)
    _rc = [x for x in ET.fromstring(s).iter(SVG + "rect") if x.get("x") == "492"]
    chk("…la caja del cierre en rojo (relleno #fcebeb, borde #c0392b)",
        bool(_rc) and _rc[0].get("fill") == "#fcebeb" and _rc[0].get("stroke") == "#c0392b",
        [(x.get("fill"), x.get("stroke")) for x in _rc[:1]])
    _yd = [float(x.get("y")) for x in ET.fromstring(s).iter(SVG + "text")
           if (x.text or "") == "+124.0 mm — does not add up"]
    chk("…y la línea de la diferencia va DENTRO de su caja (la caja crece: 80 de alto)",
        bool(_rc) and bool(_yd) and _yd[0] + 4 <= float(_rc[0].get("y")) + float(_rc[0].get("height")),
        (_yd, [(x.get("y"), x.get("height")) for x in _rc[:1]]))
    sc = plumb.plumb_card_svg(r, proyecto="Lift A")
    tc = textos(sc)
    chk("la ficha de replanteo: «CHECK — DOES NOT ADD UP» y «di + DBP + dd = 1964.0 ≠ BSR 1840.0 (+124.0)»",
        "CHECK — DOES NOT ADD UP" in tc and "di + DBP + dd = 1964.0 ≠ BSR 1840.0 (+124.0)" in tc
        and "Check BS, SF1, SF2, BKS and RAIL on the drawing before setting out." in tc,
        [x for x in tc if "BSR" in x or "CHECK" in x])
    _vh = float(re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', sc).group(1))
    _ys = [float(x.get("y")) for x in ET.fromstring(sc).iter(SVG + "text")]
    chk("…y cabe: el último texto dentro del alto de la ficha", max(_ys) + 4 <= _vh, (max(_ys), _vh))

    # la sonda, validada con el caso BUENO (trampa 12): SF2 = 26 → BS = 150 + 1500 + 124 + 26 = 1800 → cuadra
    r2 = plumb.compute_plumb(dict(A19, SF2=26))
    s2, c2 = plumb.plumb_svg(r2), plumb.plumb_card_svg(r2)
    chk("control (SF2 26, el BS del plano cuadra): «= 1840.0 = BSR» en verde y ningún «≠»",
        (r2.get("cierre") or {}).get("ok") is True and "= 1840.0 = BSR" in textos(s2)
        and "di + DBP + dd = 1840.0 = BSR" in textos(c2) and "≠" not in s2 + c2,
        [x for x in textos(s2) if "BSR" in x])
    chk("…con la caja azul de siempre (66 de alto)", columna(s2)[:1] == [(62.0, 128.0)], columna(s2))

    # la columna derecha no se pisa (cierre · BS incoherente · ajuste BSR<BS · cajetín en 348)
    _casos = {"A19 (BSR > BS, no cuadra)": dict(A19),
              "BSR < BS y no cuadra (con ajuste Z/Omega)": dict(A19, BSR=1780, SG=300, TG=100, OMEGA_SIDE="R"),
              "BSR < BS y cuadra": dict(A19, BS=1924, BSR=1880, SG=300, TG=100, OMEGA_SIDE="R"),
              "cuadra": dict(A19, BS=1924, BSR=1924)}
    for nom, inp in _casos.items():
        sv = plumb.plumb_svg(plumb.compute_plumb(inp))
        col = sorted(columna(sv))
        _solapa = [(a, b) for a, b in zip(col, col[1:]) if a[1] > b[0]]
        chk(f"columna derecha sin solapes y por encima del cajetín — {nom}",
            len(col) >= 2 and not _solapa and col[-1][0] == 348.0 and all(b <= 348 for _, b in col[:-1]), col)
        # ⚠️ v730 · visto en el PDF de A19: el rótulo de la pared teórica entraba en la columna (x ≥ 492)
        for t_ in ET.fromstring(sv).iter(SVG + "text"):
            if (t_.text or "") == "theoretical wall":
                w = TS.ancho("theoretical wall", float(t_.get("font-size")))
                x1 = float(t_.get("x")) + w / 2
                chk(f"   «theoretical wall» no entra en la columna (acaba en {x1:.1f} < 492) — {nom}", x1 < 492, x1)
    # el texto del cierre cabe en su caja de 152 px
    for frase, tam in (("= 1964.0 ≠ BSR 1840.0", 9), ("+124.0 mm — does not add up", 8)):
        chk(f"«{frase}» cabe en la caja (≤ 140 px)", TS.ancho(frase, tam, True) <= 140, TS.ancho(frase, tam, True))

    # ⚠️ el PDF: todo carácter de los rótulos tiene glifo en Helvetica, Symbol o ZapfDingbats (ReportLab busca ahí)
    from reportlab.pdfbase import rl_codecs
    rl_codecs.RL_Codecs.register()

    def _glifo(ch):
        for enc in ("cp1252", "symbol", "zapfdingbats"):
            try:
                ch.encode(enc)
                return True
            except Exception:
                pass
        return False
    chk("la sonda de glifos sabe ver el fallo: «⚠» no tiene, «≠» y «→» sí (trampa 12)",
        not _glifo("⚠") and _glifo("≠") and _glifo("→"))
    for nom, inp in _casos.items():
        rr = plumb.compute_plumb(inp)
        _todo = "".join(textos(plumb.plumb_svg(rr)) + textos(plumb.plumb_card_svg(rr)))
        _sin = sorted({ch for ch in _todo if not _glifo(ch)})
        chk(f"PDF: ningún carácter sin glifo (el «⚠» salía como un cuadro) — {nom}", not _sin, _sin)
    _sb = plumb.plumb_svg(plumb.compute_plumb(dict(A19)))
    chk("…y el aviso del BS lleva su triángulo DIBUJADO («BS INCONSISTENT»)",
        "BS INCONSISTENT" in textos(_sb) and "<polygon" in _sb, [x for x in textos(_sb) if "BS" in x])

    _mal = [ast.unparse(n.value) for n in ast.walk(ast.parse(fuente("core/plumb_ui.py"))) if isinstance(n, ast.Assign)
            and any(isinstance(t_, ast.Name) and t_.id == "_mal" for t_ in n.targets)]
    chk("la tabla de la plomada: la fila en rojo también si NO cuadra (`_mal` con `cierre_cuadra`)",
        len(_mal) == 1 and "not cierre_cuadra(r.get('cierre'))" in _mal[0] and "fuera_rango" in _mal[0], _mal)
    chk("`cierre_cuadra`: sin cierre, cuadra (no hay nada que contradecir); con ok=False, no",
        plumb.cierre_cuadra(None) is True and plumb.cierre_cuadra({}) is True
        and plumb.cierre_cuadra({"ok": False}) is False)

    print("\nA2. Rails, caso 2: la matriz nace VACÍA y un 0 tecleado vale")
    G = r'''
import streamlit as st
import importlib
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import plan_ui, flash, incrustar, toolruns, projects as P
plan_ui = importlib.reload(plan_ui)
from core import rail_cut_ui
incrustar.dibujo = lambda html, *a, **k: None
incrustar.script = lambda html, *a, **k: None
_PRJ = {"ID": "PRJ-1", "Name": "Lift A", "Type": "Installation", "Status": "In progress", "Group": "cliente1"}
# v752 · CADUCADO por `usa=`: el selector recibe lo que usa cada herramienta (la cabecera solo dice lo suyo)
plan_ui.selector_proyecto = lambda key, ayuda="", usa=None: (_PRJ, st.session_state.get("_PLANO", {}))
P.list_projects = lambda *a, **k: [_PRJ]
toolruns.is_configured = lambda: True
toolruns.registrar = lambda **k: {"ok": True, "id": "CAL-9", "drive_id": "x"}
flash.mostrar()
rail_cut_ui.render_rail_cut_tab()
'''

    def _btn(a, k):
        return next((b for b in a.button if b.key == k), None)

    def _avisos(a):
        return " ".join(str(x.value) for x in a.warning)

    NAN = float("nan")
    at = AppTest.from_string(G, default_timeout=300)
    at.session_state["_PLANO"] = {"lfkk": 1200, "lfgk": 1000}
    at.run()
    at.radio(key="rc_caso").set_value("Case 2 — last installed (the top one)").run()
    chk("sin excepción", not at.exception, [e.value for e in at.exception][:1])
    _df0 = at.session_state["rc_in_df"] if "rc_in_df" in at.session_state else None
    # ⚠️ en TEXTO: una celda numérica vacía la pinta Streamlit «None» (1.67, medido en una mini-app: la regla de v486).
    # La 1ª versión nacía en NaN y verif_v467 la paró.
    chk("⚠️ la matriz NACE VACÍA («», en texto: ni 0 ni un NaN que se pinte «None»)", _df0 is not None
        and list(_df0.columns) == ["Riel", "Elevador 1"] and list(_df0["Elevador 1"]) == ["", "", "", ""],
        None if _df0 is None else list(_df0["Elevador 1"]))
    _cap = " | ".join(str(x.value) for x in at.caption)
    at.number_input(key="rc_n").set_value(2).run()
    _df2 = at.session_state["rc_in_df"]
    chk("de 1 a 2 ascensores, lo VACÍO sigue vacío (conservar no lo vuelve 0)",
        list(_df2.columns) == ["Riel", "Elevador 1", "Elevador 2"]
        and all(x == "" for c_ in ("Elevador 1", "Elevador 2") for x in _df2[c_]),
        {c_: list(_df2[c_]) for c_ in _df2.columns})
    at.number_input(key="rc_n").set_value(1).run()
    chk("…y lo dice bajo la tabla («An empty cell has not been measured yet…»)",
        "An empty cell has not been measured yet; type 0 only if the reading really is 0." in _cap)
    _ed = sin_comentarios(fuente("core/rail_cut_ui.py"))
    # ⚠️ v753 · CADUCADO (forma): la etiqueta de cada columna es `_filas_n[i]` (el nombre del ascensor del plano, o
    # «Lift N» por `plan_ui.nombre_ascensor`, tracker #36/#40). Lo afirmado no cambia: SIN TIPAR, por `tabla.derecha`.
    chk("…con columnas SIN TIPAR a la derecha (`tabla.derecha`: una NumberColumn vacía pinta «None»)",
        'tabla . derecha ( _filas_n [ i ] )' in _ed
        and '_filas_n = [ plan_ui . nombre_ascensor ( _lifts , i ) for i in range ( n ) ]' in _ed
        and "NumberColumn" not in _ed.split("rc_in_editor")[1][:700], _ed.split("rc_in_editor")[1][:300])
    # B17 de Codex: Above · LFKK 1200 / LFGK 1000 · RO 200 y RB 400, RZ y RF sin teclear
    # (lo que devuelve el navegador: CADENAS — «200», «» al borrar; medido en la mini-app)
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": ["", "200", "", "400"]})
    at.run()
    _btn(at, "rc_calc2").click()
    at.run()
    _w = _avisos(at)
    chk("⚠️ B17: con RZ y RF vacías NO calcula y dice cuáles («RZ, RF for lift 1»)",
        "Fill in before calculating" in _w and "RZ, RF for lift 1" in _w
        and (at.session_state["rc_res"] if "rc_res" in at.session_state else None) is None, _w[:300])
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": ["abc", "200", "0", "400"]})
    at.run()
    _btn(at, "rc_calc2").click()
    at.run()
    _w = _avisos(at)
    # ⚠️ v762 · Al día con su razón (v385): lo ESCRITO que no es un número se dice como tal («Not a number: RZ of
    # lift 1», un error; A5 de Codex: «inf» y «1e309» pasaban), no como una celda por llenar. El principio —no cuenta y
    # no calcula— no cambia.
    _e = " ".join(str(x.value) for x in at.error)
    chk("un texto que no es un número no cuenta: «abc» en RZ → «Not a number: RZ of lift 1», sin calcular",
        "Not a number: RZ of lift 1" in _e and (at.session_state["rc_res"] if "rc_res" in at.session_state else None) is None,
        (_e[:300], _w[:200]))
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": ["0", "200", "0", "400"]})
    at.run()
    _btn(at, "rc_calc2").click()
    at.run()
    _r = (at.session_state["rc_res"] if "rc_res" in at.session_state else None) or {}
    _cut = [round(_r["res"][0][k]) for k in ("CutRZ", "CutRO", "CutRF", "CutRB")] if _r else []
    chk("con RZ y RF TECLEADAS en 0 calcula: 1200 · 1000 · 1000 · 600 (LF − R)", _cut == [1200, 1000, 1000, 600], _cut)
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": ["0", "12,5", "0", "400"]})
    at.run()
    _btn(at, "rc_calc2").click()
    at.run()
    _r = (at.session_state["rc_res"] if "rc_res" in at.session_state else None) or {}
    chk("la coma decimal vale: RO «12,5» → CutRO 1187.5", not at.exception and bool(_r)
        and abs(_r["res"][0]["CutRO"] - 1187.5) < 1e-9, [e.value for e in at.exception][:1] or _r)
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": [0.0, 0.0, 0.0, 0.0]})
    at.run()
    _btn(at, "rc_calc2").click()
    at.run()
    _w = _avisos(at)
    chk("las CUATRO en 0 siguen sin ser una medida (la regla de v593): «RZ, RO, RF and RB for lift 1»",
        "RZ, RO, RF and RB for lift 1" in _w
        and (at.session_state["rc_res"] if "rc_res" in at.session_state else None) is None, _w[:300])
    # dos ascensores: uno vacío entero y otro a medias → las dos frases, cada una con su ascensor
    at.number_input(key="rc_n").set_value(2).run()
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": [NAN, NAN, NAN, NAN],
                                                 "Elevador 2": [300.0, NAN, 280.0, 290.0]})
    at.run()
    _btn(at, "rc_calc2").click()
    at.run()
    _w = _avisos(at)
    chk("dos ascensores: «RZ, RO, RF and RB for lift 1» y «RO for lift 2»",
        "RZ, RO, RF and RB for lift 1" in _w and "RO for lift 2" in _w, _w[:300])
    # un cálculo hecho y luego VACIAR una celda: el resultado queda viejo (la firma no lee el vacío como 0)
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": [0.0, 200.0, 0.0, 400.0],
                                                 "Elevador 2": [300.0, 310.0, 280.0, 290.0]})
    at.run()
    _btn(at, "rc_calc2").click()
    at.run()
    chk("(con todo tecleado calcula los dos)", "rc_res" in at.session_state and len(at.session_state["rc_res"]["res"]) == 2)
    at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                                 "Elevador 1": [NAN, 200.0, 0.0, 400.0],
                                                 "Elevador 2": [300.0, 310.0, 280.0, 290.0]})
    at.run()
    chk("⚠️ vaciar el RZ de 0 ya calculado deja el resultado VIEJO y lo dice (antes la firma lo leía como 0)",
        "You changed data since the last calculation" in _avisos(at), _avisos(at)[:200])
    from core import rail_cut_ui as RCU
    chk("`_lect`: vacío (None, NaN, «», «  ») o texto → None; 0 → 0.0; «12» → 12.0; «12,5» → 12.5",
        RCU._lect(None) is None and RCU._lect(NAN) is None and RCU._lect("") is None and RCU._lect("  ") is None
        and RCU._lect("abc") is None and RCU._lect(0) == 0.0 and RCU._lect("12") == 12.0
        and RCU._lect("12,5") == 12.5)
    chk("`_celda`: «» si vacía; 200.0 → «200», 12.5 → «12.5», «0» → «0»",
        RCU._celda(None) == "" and RCU._celda(NAN) == "" and RCU._celda(200.0) == "200"
        and RCU._celda(12.5) == "12.5" and RCU._celda("0") == "0" and RCU._celda(1234567.0) == "1234567")

    print("\nA3. Timeclock: lo de HOY sin obra no se llama «nada fichado hoy»")
    TC = r'''
import streamlit as st
from datetime import date
from core import timeclock, timeclock_ui, clock
_H = st.session_state.setdefault("_HTML", [])
st.html = lambda s, *a, **k: _H.append(str(s))
clock.today = lambda: date(2026, 12, 7)
timeclock.mis_fichajes = lambda *a, **k: [dict(st.session_state["_ULT"])]
hoy = {"general": 0.5, "proyecto": 0.0, "sin_asignar": 0.5, "por_proyecto": {}}
timeclock_ui._hoy_caja("Bobo", "Admin2", "cliente1", hoy, {"general": 0.5, "dias": 1})
'''

    def _nota(entrada, salida):
        a = AppTest.from_string(TC, default_timeout=60)
        a.session_state["_ULT"] = {"entrada": entrada, "salida": salida, "horas": 0.5, "proyecto": ""}
        a.run()
        notas = [h for h in a.session_state["_HTML"] if "tc-note" in h]
        return a, " ".join(notas)

    a, n_hoy = _nota("2026-12-07 07:00:00", "2026-12-07 07:30:00")
    chk("sin excepción", not a.exception, [e.value for e in a.exception][:1])
    chk("C09: una jornada de HOY sin obra → «No time on a site today yet. Last entry: 07/12 …»",
        "No time on a site today yet. Last entry:" in n_hoy and "07/12" in n_hoy and "Nothing clocked" not in n_hoy,
        n_hoy[:300])
    a, n_ayer = _nota("2026-12-06 07:00:00", "2026-12-06 15:00:00")
    chk("control: lo último es de AYER → «Nothing clocked today yet. Last entry: 06/12 …»",
        "Nothing clocked today yet. Last entry:" in n_ayer and "06/12" in n_ayer, n_ayer[:300])

    print("\nA4. Quotes: tocar SOLO la ganancia renueva la fila")
    L0 = {"catalogo_id": "CAT-1", "tipo": "service", "concepto": "Delivery", "descripcion": "",
          "unidad": "each", "cantidad": 1.0, "horas": 0.0, "costo_unit": 510.0, "costo_total": 510.0,
          "margen_pct": 20.0, "precio_total": 612.0}
    ED = r'''
import json
import streamlit as st
from core import quotes_ui as QU, catalogo as CAT
CAT.list_items = lambda g: [{"ID": "CAT-1", "Name": "Delivery"}]
CAT.etiqueta_items = lambda items: {"CAT-1": "Delivery"}


def _fake(df, **kw):
    st.session_state.setdefault("_KEYS", []).append(kw.get("key"))
    st.session_state.setdefault("_DFS", []).append(df.to_dict("records"))
    out = df.copy()
    for (i, col, v) in st.session_state.pop("_EDIT", []):
        out.loc[i, col] = v
    return out


st.data_editor = _fake
L = st.session_state.get("new_lineas", [dict(st.session_state["_L0"])])
L = QU._editor_lineas("G", "new", L)
st.session_state["new_lineas"] = L
st.session_state["_RES"] = json.dumps(L)
'''
    chk("la línea de E05: coste $510, ganancia $102 (20 %), precio $612", Q.ganancia_de(L0) == 102.0)
    a = AppTest.from_string(ED, default_timeout=60)
    a.session_state["_L0"] = dict(L0)
    a.run()
    a.session_state["_KEYS"] = []
    a.session_state["_DFS"] = []
    a.session_state["_EDIT"] = [(0, "Ganancia $", 51.0)]
    a.run()
    chk("sin excepción", not a.exception, [e.value for e in a.exception][:1])
    keys, dfs = list(a.session_state["_KEYS"]), list(a.session_state["_DFS"])
    res = json.loads(a.session_state["_RES"])
    chk("E05: la tabla se RENUEVA (otra clave, «new_ed_0» → «new_ed_1»)", keys == ["new_ed_0", "new_ed_1"], keys)
    _f = dfs[-1][0] if dfs and dfs[-1] else {}
    chk("…y la fila nueva enseña lo de AHORA: ganancia 51, markup 10 %, precio 561 (decía 20 % y $612)",
        abs(float(_f.get("Ganancia $", 0)) - 51.0) < 0.01 and abs(float(_f.get("Margen %", 0)) - 10.0) < 0.01
        and abs(float(_f.get("Precio", 0)) - 561.0) < 0.01, _f)
    chk("…lo mismo que guarda (precio 561, coste 510)", bool(res) and res[0].get("precio_total") == 561.0
        and res[0].get("costo_total") == 510.0, res)
    a.session_state["_KEYS"] = []
    a.run()
    chk("sin tocar nada, NO relanza (la misma clave: no hay bucle)", list(a.session_state["_KEYS"]) == ["new_ed_1"],
        list(a.session_state["_KEYS"]))

    print("\nA5. Quotes: los totales con céntimos")
    TOT = r'''
import streamlit as st
from core import quotes_ui as QU
QU._totales_html({"subtotal": 15.0, "impuesto": 1.5, "total": 16.5, "ganancia": 2.5, "margen_pct": 20.0,
                  "horas": 0}, 10)
'''
    a = AppTest.from_string(TOT, default_timeout=60).run()
    _md = " ".join(str(m.value) for m in a.markdown)
    chk("K08: $15 + 10 % = «16.50» (salía «$16»: redondeo al par), «1.50» y «15.00»",
        "16.50" in _md and "1.50" in _md and "15.00" in _md and "2.50" in _md, _md[:400])
    _th = funcion(fuente("core/quotes_ui.py"), "_totales_html")
    _din = [c for c in ast.walk(_th) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "dinero"]
    chk("las cuatro cifras con `T.dinero(x, 2)`", len(_din) == 4 and all(
        len(c.args) == 2 and isinstance(c.args[1], ast.Constant) and c.args[1].value == 2 for c in _din),
        [ast.unparse(c) for c in _din])

    print("\nB1. Las paradas del plano y las de la obra")
    chk("PRJ-0052: NS «2» y el plano dice 4 → (4, 2)",
        plan_data.ns_distinto({"NS": "2", "DrawingJSON": '{"ns": 4}'}) == (4, 2))
    chk("iguales → None", plan_data.ns_distinto({"NS": "4", "DrawingJSON": '{"ns": 4.0}'}) is None)
    chk("sin plano, o un plano sin paradas → None", plan_data.ns_distinto({"NS": "2"}) is None
        and plan_data.ns_distinto({"NS": "2", "DrawingJSON": '{"ns": null}'}) is None
        and plan_data.ns_distinto({"NS": "2", "DrawingJSON": "no es json"}) is None)
    chk("sin NS en la obra (0) → None (no hay nada que comparar)",
        plan_data.ns_distinto({"NS": "", "DrawingJSON": '{"ns": 4}'}) is None)
    chk("con el plano RECIÉN leído (`datos`), manda ese y no el guardado",
        plan_data.ns_distinto({"NS": "2", "DrawingJSON": '{"ns": 2}'}, {"ns": 6}) == (6, 2)
        and plan_data.ns_distinto({"NS": "2", "DrawingJSON": '{"ns": 6}'}, {"ns": 2}) is None)
    _src = fuente("core/projects_ui.py")
    _det = seg(_src, "_detalle_proyecto")
    _detc = sin_comentarios(_det)
    chk("la ficha: aviso «The drawing says **{a} stops** and this project has **{b}**…» con `ns_distinto`",
        "plan_data.ns_distinto(prj)" in _det and "The drawing says **{a} stops** and this project has **{b}**: the "
        "daily log" in _det, "")
    chk("…solo para quien puede (`_rol_ok`) y no en una interna, cerrada, cancelada o archivada",
        "if _rol_ok and not (P.es_interno(prj) or P.es_completada(prj) or P.es_cancelada(prj) or est == \"Archived\"):"
        in _det, "")
    # el botón: a Data y baja al formulario (como el encargado de v718)
    _fn = funcion(_src, "_detalle_proyecto")
    _bt = [n for n in ast.walk(_fn) if isinstance(n, ast.If) and "prj_ns_" in ast.unparse(n.test)]
    _btx = ast.unparse(_bt[0]) if _bt else ""
    chk("el botón «Set the stops in Data» (prj_ns_<pid>) → Data, baja a «cpx_prj_ns» y relanza",
        len(_bt) == 1 and "_prj_sec_pending'] = '✏️ Datos'" in _btx and "_bajar_cpx_prj_ns'] = True" in _btx
        and _btx.rstrip().endswith("st.rerun()"), _btx[:400])
    _i_cont, _i_form = _det.find('st.container(key="cpx_prj_ns")'), _det.find('st.form(f"edit_{pid}"')
    chk("…el destino va JUSTO antes del formulario de Data, con `_bajar_a`",
        0 < _i_cont < _i_form and _i_form - _i_cont < 900
        and '_bajar_a("cpx_prj_ns", "_bajar_cpx_prj_ns", bloque="start")' in _det, (_i_cont, _i_form))
    chk("…y si ya coinciden, la marca de bajar se olvida (no baja a ciegas otra vez)",
        'st.session_state.pop("_bajar_cpx_prj_ns", None)' in _det)
    chk("Data: el campo «Number of stops (NS)» (2-50), solo en una obra (no en una interna)",
        "_con_ns = not P.es_interno(prj)" in _det and 't("Number of stops (NS)"), min_value=2, max_value=50' in _det)
    chk("…con «The drawing says {n}.» si el plano dice otra cosa",
        "if _ns_pl >= 2 and _ns_pl != _ns_cur:" in _det and 'The drawing says {n}.' in _det)
    # guardar: SOLO si se cambió (v672)
    _sv = [n for n in ast.walk(_fn) if isinstance(n, ast.If) and "ns_ed" in ast.unparse(n.test)
           and "_campos" in ast.unparse(n)]
    chk("guardar escribe «NS» SOLO si se cambió (v672: no se escribe lo que nadie tocó)",
        len(_sv) == 1 and ast.unparse(_sv[0].test) == "_con_ns and int(ns_ed) != _ns_ini"
        and "_campos['NS'] = str(int(ns_ed))" in ast.unparse(_sv[0]), [ast.unparse(n.test) for n in _sv])
    _campos_lit = [n for n in ast.walk(_fn) if isinstance(n, ast.Assign) and any(
        isinstance(t_, ast.Name) and t_.id == "_campos" for t_ in n.targets) and isinstance(n.value, ast.Dict)]
    chk("…y el dict de siempre NO lleva «NS» fijo", bool(_campos_lit) and not any(
        isinstance(k, ast.Constant) and k.value == "NS" for c_ in _campos_lit for k in c_.value.keys),
        [ast.unparse(c_)[:120] for c_ in _campos_lit])
    _cp = seg(_src, "_cargar_plano")
    chk("al SUBIR un plano: aviso si sus paradas no son las de la obra (con el plano recién leído)",
        "plan_data.ns_distinto(P.get_project(pid) or {}, res)" in _cp and "If the drawing is right, change it in Data."
        in _cp and _cp.index("ns_distinto") < _cp.index("st.rerun()", _cp.index("ns_distinto")), "")

    print("\nB2. El avance nunca redondea a 0 ni a 100")
    for v, esp in ((0, "0"), (0.5, "<1"), (0.99, "<1"), (1, "1"), (23.4, "23"), (99.2, "99"), (99.6, "99"),
                   (100, "100"), ("0.5", "<1"), ("", "0")):
        chk(f"pct({v!r}) → «{esp}»", num.pct(v) == esp, num.pct(v))
    _pu = sin_comentarios(_src)
    for frag in ("{_pct(av)}%", "{_pct(x['avance'])}% · due today", "{_pct(pr['avance'])}%", "{_pct(avance)}%",
                 '.replace("{a}", _pct(cp[\'avance\']))'):
        chk(f"projects_ui usa `_pct`: {frag}", frag in _src, frag)
    # (el ANCHO de una barra, `width:{av:.0f}%`, es CSS y no se lee: fuera — la 1ª pasada lo contó)
    _quedan = re.findall(r"(?<!width:)\{[^{}]*(?:avance|\bav\b)[^{}]*:\.0f\}%", _src + fuente("core/clientes_ui.py")
                         + fuente("core/invoices_ui.py") + fuente("core/schedule.py") + fuente("core/admin_digest.py"))
    chk("(la sonda ve la forma vieja: «{avance:.0f}%» sí, «width:{av:.0f}%» no — trampa 12)",
        re.findall(r"(?<!width:)\{[^{}]*(?:avance|\bav\b)[^{}]*:\.0f\}%", 'x{avance:.0f}% y width:{av:.0f}%')
        == ["{avance:.0f}%"])
    chk("ningún avance con «:.0f}%» en projects_ui, clientes_ui, invoices_ui, schedule y admin_digest", not _quedan,
        _quedan)
    chk("clientes_ui («Avg. progress») e invoices_ui (las certificaciones) también",
        '{_pct(av)}%' in fuente("core/clientes_ui.py") and fuente("core/invoices_ui.py").count("a=_pct(_c['avance'])") == 2)
    chk("el Gantt (schedule) y lo que lee el asistente (admin_digest) también",
        # (v731 · escapado: «<1» dentro de un SVG no es XML; al día con su razón, regla v385)
        "{_esc(_pct(av))}%</text>" in fuente("core/schedule.py")
        and "avance {_pct(p.get('Progress'))}%" in fuente("core/admin_digest.py"))
    # ⚠️ trampa 29: una VARIABLE local `_pct` en una función que también llama `_pct(...)` revienta
    _choques = []
    for rel in ("core/projects_ui.py", "core/clientes_ui.py", "core/invoices_ui.py", "core/schedule.py",
                "core/admin_digest.py"):
        for f in ast.walk(ast.parse(fuente(rel))):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _st = any(isinstance(n, ast.Name) and n.id == "_pct" and isinstance(n.ctx, ast.Store)
                          for n in ast.walk(f)) or any(a_.arg == "_pct" for a_ in f.args.args)
                if _st:
                    _choques.append(f"{rel}:{f.name}")
    chk("ninguna función de esos módulos tiene una variable `_pct` (sombrearía la función: trampa 29)",
        not _choques, _choques)
finally:
    devuelve()

print(f"\n=== {N_OK[0]} ok · {len(FALLOS)} fallo(s) ===")
if FALLOS:
    print("FALLOS:", FALLOS)
sys.exit(1 if FALLOS else 0)
