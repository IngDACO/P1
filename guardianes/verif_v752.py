# -*- coding: utf-8 -*-
"""v752 · el Pending Items Tracker validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 2ª tanda: Buffers y
los dibujos. «Correcto / Ya puedes continuar con todo y no dejes nada pendiente».

D2   Buffers: también el del CONTRAPESO (HGP del plano, el HGPR medido), con su número de buffers y su tabla aparte.
D4   Un buffer HIDRÁULICO no se corta nunca: la diferencia son mm de suplementos que quitar o poner por debajo.
#46  Un corte negativo ya no habla de cortar: «No cut — 3.0 mm below HKP: check it on site».
D3   «CAR STRIKER» se queda (así lo llama el plano), con su (?) en la cota.
#47  «standard stack» cruzaba su barra en Rails y la cifra del corte iba sobre el rayado en Buffers; la sonda encontró lo
     mismo en Plumb (C1, las cuerdas, P y su plantilla, DBPW con RW) y en el Survey (el eje sobre «CAR», «DESIGN POS.»,
     «AXIS OFFSET», las P de la isométrica bajo las losas). `core/svg_geom.py` MIDE texto contra formas y coloca cada
     rótulo en el primer sitio libre; aquí se barre con valores REALES (la foto del 14/12, fuera del repo) y sintéticos.
Lo visto al medir v751: la cabecera de Rails y Buffers decía «The drawing did not give: TKSW, BKF1…», cotas que no usan
     → `selector_proyecto(usa=)`: solo lo de esa herramienta.

Sin red ni escrituras: la foto se lee de un JSON y lo sustituido vive dentro de los guiones de AppTest.
"""
import ast
import io
import json
import logging
import os
import random
import sys
import tokenize

RAIZ = r"C:\Users\diego\P1\survey_app"
GUARD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)
sys.path.insert(0, GUARD)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
logging.disable(logging.WARNING)
FALLOS = []
N_OK = [0]
FOTO = r"C:\CopeX\respaldos\cliente1_foto_v752_2026-12-14.json"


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


import svg_choques as C                                                       # noqa: E402
from core import svg_geom as G                                               # noqa: E402
from core import buffer_cut as BC                                             # noqa: E402
from core import belting as BL, plumb as PB, survey_calc as SC, diagrams as DG   # noqa: E402
from core.rail_cut import rail_cut_svg, compute_case1, compute_case2          # noqa: E402

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n1. La medida sabe ver un choque (y no ve uno que no lo es): trampa 12, la sonda negativa se valida")
_mal = C.validar()
chk("svg_choques.validar(): los casos conocidos (buenos y malos) salen como deben", _mal == [], _mal)
chk("la medida vive en la app (`core/svg_geom.py`), el guardián solo la envuelve",
    "from core.svg_geom import" in open(os.path.join(GUARD, "svg_choques.py"), encoding="utf-8").read())
_s = ('<svg viewBox="0 0 100 50"><line x1="0" y1="20" x2="100" y2="20" stroke="#000"/></svg>')
_sitio = G.colocar(_s, [(50, 24), (50, 40)], "ABC", 10)
chk("`colocar` salta el sitio que cruza una línea y toma el siguiente libre", _sitio == (50, 40), _sitio)
chk("un texto que se sale del dibujo es un choque",
    any("is outside the drawing" in c
        for c in G.choques('<svg viewBox="0 0 50 50"><text x="45" y="20" font-size="10">LARGO</text></svg>')))


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n2. Cero choques en TODOS los dibujos de las herramientas, con valores reales y con barridos")
_n, _mal, _nm = {}, {}, {}


def mide(nom, svg, info=""):
    _n[nom] = _n.get(nom, 0) + 1
    try:
        ch = G.choques(svg)
    except G.NoMedible as e:
        _nm.setdefault(nom, (str(e), info))
        return
    if ch:
        _mal.setdefault(nom, (ch[:3], info))


def f(x):
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


chk("la foto del 14/12 está (C:\\CopeX\\respaldos, fuera del repo: lleva nombres)", os.path.isfile(FOTO), FOTO)
_foto = json.load(open(FOTO, encoding="utf-8")) if os.path.isfile(FOTO) else {"hojas": {}}
_plumbs = []
for r in (_foto["hojas"].get("ToolRuns") or [])[1:]:
    try:
        dj = json.loads(r[7] or "{}")
    except Exception:
        continue
    e, res = dj.get("entradas") or {}, dj.get("resultados") or {}
    if r[3] == "rieles":
        _caso = 1 if "A" in res else 2
        mide(f"rails{_caso} (real)", rail_cut_svg(res, _caso, int(e.get("rc_n2500") or 0), int(e.get("rc_n5000") or 0),
                                                  "Obra de prueba"))
    elif r[3] == "buffers":
        for _cw in (False, True):
            for _hy in (False, True):
                mide("buffers (real)", BC.buffer_cut_svg(BC.compute_buffer_cut(
                    res.get("HKP"), [b["HKPR"] for b in res.get("buffers", [])], _cw, _hy), "Obra de prueba"))
    elif r[3] == "belting":
        ns = int(f(e.get("belt_ns")) or 1)
        if res.get("caso") == 2:
            rr = BL.compute_caso2(e.get("belt_hsg"), e.get("belt_hss2"), e.get("belt_hp"), e.get("belt_hgp"),
                                  e.get("belt_hgptol"), res.get("e"),
                                  [(e.get(f"belt_pos_{i}"), f(e.get(f"belt_dcs_{i}"))) for i in range(ns)])
            mide("belting II (real)", BL.caso2_svg(rr, f(e.get("belt_hsg")), f(e.get("belt_hss2")), f(e.get("belt_hp")),
                                                   f(e.get("belt_hgp")), f(e.get("belt_hq")), proyecto="Obra de prueba",
                                                   e_tope=res.get("e_tope")))
        else:
            mide("belting I (real)", BL.belting_svg(BL.compute_belting(
                f(e.get("belt_hgp")), f(e.get("belt_hq")), [f(e.get(f"belt_hgpr_{i}")) for i in range(ns)]),
                proyecto="Obra de prueba"))
    elif r[3] == "plomada":
        _plumbs.append({"BKS": f(e.get("plb_bks")), "RAIL": f(e.get("plb_rail")), "TKSW": f(e.get("plb_tksw")),
                        "LengthTemplate": f(e.get("plb_lt")), "SF1": f(e.get("plb_sf1")), "SF2": f(e.get("plb_sf2")),
                        "BSR": f(e.get("plb_bs")), "BS": f(e.get("plb_bs")), "SG": f(e.get("plb_sg")),
                        "TG": f(e.get("plb_tg")), "OMEGA_SIDE": e.get("plb_omega") or "R"})
chk("la foto trae cálculos reales de las cuatro herramientas",
    all(_n.get(k) for k in ("rails1 (real)", "buffers (real)", "belting I (real)")) and len(_plumbs) >= 3,
    (_n, len(_plumbs)))

# la plomada: un barrido COHERENTE alrededor de las reales (BS = SF1 + BKS + 2·RAIL + SF2; la plantilla cabe)
random.seed(11)
for base in list(_plumbs):
    for _ in range(12):
        q = dict(base)
        q["TKSW"] = random.choice([700, 850, 965, 1100, 1400])
        q["LengthTemplate"] = random.choice([x for x in (100, 200, 300, 450, 600, 800) if x <= q["TKSW"] - 150 - 80])
        q["BKS"] = random.choice([900, 1100, 1400, 1600, 2000])
        q["SF1"], q["SF2"] = random.choice([51, 120, 250]), random.choice([51, 120, 250])
        q["BS"] = q["SF1"] + q["BKS"] + 2 * q["RAIL"] + q["SF2"]
        q["BSR"] = q["BS"] + random.choice([-40, -10, 0, 12, 60])
        q["OMEGA_SIDE"] = random.choice("RL")
        _plumbs.append(q)
for q in _plumbs:
    try:
        rp = PB.compute_plumb(q)
    except Exception:
        continue
    _inf = str({k: q[k] for k in ("BKS", "TKSW", "LengthTemplate", "BSR", "BS")})
    for nom, fn in (("plumb", PB.plumb_svg), ("plumb iso", PB.plumb_iso_svg), ("plumb detail", PB.plumb_detail_svg),
                    ("plumb card", PB.plumb_card_svg)):
        mide(nom, fn(rp, proyecto="Obra de prueba"), _inf)

# el Survey: la planta de CADA piso y la isométrica de cada obra con solución
_ROT_PLANTA = {}
_P = _foto["hojas"].get("Projects") or [[]]
_ix = {c: i for i, c in enumerate(_P[0])}
for r in _P[1:]:
    r = r + [""] * (len(_P[0]) - len(r))
    try:
        pj, mj = json.loads(r[_ix["ParamsJSON"]] or "{}"), json.loads(r[_ix["MatrixJSON"]] or "[]")
    except Exception:
        continue
    if not pj or not mj:
        continue
    rc = SC.recalcular(pj, mj)
    if not rc or not rc.get("best") or not rc["best"].get("matrix"):
        continue
    best, mat = rc["best"], rc["best"]["matrix"]
    for i, row in enumerate(mat):
        _pl = DG.floor_plan_svg(rc["all_params"], rc["limits"], row, i, rc["lim_map"], False, None,
                                is_last=(i == len(mat) - 1), rl=best.get("rl", 0),
                                fb=best.get("fb_applied", best.get("fb", 0)), n_floors=len(mat), proyecto="Obra de prueba")
        mide("survey floor plan", _pl, r[0])
        for _et in ("AXIS OFFSET", "DESIGN POS.", ">CAR<"):
            _ROT_PLANTA[_et] = _ROT_PLANTA.get(_et, 0) + (_et in _pl)
    mide("survey isometric", DG.shaft_iso_svg(rc["all_params"], rc["limits"], best, len(mat), rc["lim_map"],
                                              proyecto="Obra de prueba"), r[0])

# Buffers: los 4 (cabina/contrapeso × estándar/hidráulico), cortes de 0,1 a 1999 mm por arriba y por abajo, 1-12 buffers
random.seed(7)
_DIFS = [0, 0.1, 0.5, 2, 3, 7.5, 12, 20, 40, 150, 520, -0.1, -0.5, -3, -12, -40, -300, -1999]
for hkp in (70, 150, 520, 2000):
    for nb in (1, 2, 3, 4, 6, 9, 12):
        for _ in range(5):
            hk = [max(1, hkp - random.choice(_DIFS)) for _ in range(nb)]
            for _cw in (False, True):
                for _hy in (False, True):
                    mide("buffers (sweep)", BC.buffer_cut_svg(BC.compute_buffer_cut(hkp, hk, _cw, _hy),
                                                              "Una obra de prueba con un nombre bastante largo — Lift 12"),
                         (hkp, hk, _cw, _hy))
# Rails: caso 1 con pilas de 1 a 8 tramos y alturas muy distintas (la etiqueta «standard stack» dentro o encima)
random.seed(5)
for nl in (1, 2, 4, 8):
    for n25, n50 in ((0, 1), (1, 0), (2, 3), (0, 8), (6, 0)):
        A = 2500 * n25 + 5000 * n50
        for _ in range(3):
            Ls = [max(100, random.choice([A - 3000, A - 300, A, A + 40, A + 2500, A * 2])) for _ in range(nl)]
            mide("rails1 (sweep)", rail_cut_svg(compute_case1(1250, 1180, n25, n50, Ls), 1, n25, n50, "Obra de prueba"),
                 (nl, n25, n50, Ls))
    for sub in ("encima", "debajo"):
        rows = [{k: random.choice([0, 40, 400, 1250, 3000]) for k in ("RZ", "RO", "RF", "RB")} for _ in range(nl)]
        mide("rails2 (sweep)", rail_cut_svg({"elevadores": compute_case2(1250, 1180, rows, sub)}, 2,
                                            proyecto="Obra de prueba"), (nl, sub))

_esperados = ("plumb", "plumb iso", "plumb detail", "plumb card", "survey floor plan", "survey isometric",
              "buffers (sweep)", "rails1 (sweep)", "rails2 (sweep)")
print("     dibujos medidos:", ", ".join(f"{k} {v}" for k, v in sorted(_n.items())))
chk("se midieron de verdad (trampa 1: un barrido vacío no prueba nada)",
    all(_n.get(k, 0) >= 4 for k in _esperados) and _n.get("survey floor plan", 0) >= 10 and _n.get("plumb", 0) >= 40,
    _n)
chk("todos se pueden medir (ningún `NoMedible`: una transformación o un trazo que la medida no entiende)", not _nm, _nm)
for _k in sorted(_n):
    chk(f"{_k}: ningún texto cruzado por un trazo, pisado por otro, tapado ni fuera del dibujo", _k not in _mal,
        _mal.get(_k))


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n3. Los rótulos siguen ahí (colocar no es quitar) y donde deben")
_rp = PB.compute_plumb({"BKS": 1600, "RAIL": 62, "TKSW": 965, "LengthTemplate": 300, "SF1": 120, "SF2": 120,
                        "BSR": 2024, "BS": 1964, "SG": 300, "TG": 100, "OMEGA_SIDE": "R"})
for _nom, _fn, _hay in (("plumb", PB.plumb_svg, ("C1", "C2", ">P<", "template", "DBPW", "RW ", "LT ")),
                        ("plumb iso", PB.plumb_iso_svg, ("C1", "C2", ">P<")),
                        ("plumb detail", PB.plumb_detail_svg, ("C1", "C2", ">P<", "LT ", "DBP "))):
    _sv = _fn(_rp, proyecto="Obra de prueba")
    chk(f"{_nom}: lleva {', '.join(_hay)}", all(h in _sv for h in _hay), [h for h in _hay if h not in _sv])
# las cotas de la profundidad, anidadas: RW (la corta) por dentro y DBPW por fuera — antes se cruzaban
_sv = PB.plumb_svg(_rp, proyecto="")
_tx = {t[2]: t[1] for t in (pz for pz in G.piezas(_sv) if pz[0] == "text")}
_rw = next((v for k, v in _tx.items() if k.startswith("RW ")), None)
_db = next((v for k, v in _tx.items() if k.startswith("DBPW ")), None)
chk("plumb: RW por dentro de DBPW (sus cotas ya no se cruzan)", _rw and _db and _rw[0] > _db[2], (_rw, _db))
chk("la planta del Survey sigue diciendo «CAR», «DESIGN POS.» y «AXIS OFFSET» (se colocan al final, no se quitan)",
    all(_ROT_PLANTA.get(k, 0) >= 3 for k in ("AXIS OFFSET", "DESIGN POS.", ">CAR<")), _ROT_PLANTA)
_src_dg = sin_comentarios(fuente("core/diagrams.py"))
chk("isometría del hueco: las P van FUERA del hueco (el vértice más a la izquierda de su losa)",
    "key = lambda q : q [ 0 ]" in _src_dg and "P{i+1}" in fuente("core/diagrams.py"))
_rc = compute_case1(1250, 1180, 0, 4, [19500, 18200])
_svr = rail_cut_svg(_rc, 1, 0, 4, "")
chk("rails: «standard stack» dentro de su barra cuando cabe (en dos líneas)",
    ">standard<" in _svr and ">stack<" in _svr, _svr[:200])
_svb = BC.buffer_cut_svg(BC.compute_buffer_cut(520, [500, 512.5]), "")
_txt = [pz for pz in G.piezas(_svb) if pz[0] == "text" and pz[2] in ("20.0", "7.5")]
_rect = [pz for pz in G.piezas(_svb) if pz[0] == "rect"]
chk("buffers: la cifra del corte va AL LADO del bloque, no encima del rayado",
    len(_txt) == 2 and all(not any(r[1][0] <= (t[1][0] + t[1][2]) / 2 <= r[1][2] and r[1][1] <= (t[1][1] + t[1][3]) / 2
                                   <= r[1][3] and r[1][3] - r[1][1] < 200 and r[1][2] - r[1][0] < 120 for r in _rect)
                           for t in _txt), _txt)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n4. Buffers: cabina y contrapeso (D2), estándar e hidráulico (D4), y un corte negativo sin «corte» (#46)")
_r = BC.compute_buffer_cut(520, [500, 520, 523])
chk("cabina estándar: cortar / nada / por debajo", [BC.accion(b, _r) for b in _r["buffers"]] == ["cortar", "ok", "debajo"],
    _r)
chk("#46: «No cut — 3.0 mm below HKP: check it on site»",
    BC.que_hacer(_r["buffers"][2], _r) == "No cut — 3.0 mm below HKP: check it on site", BC.que_hacer(_r["buffers"][2], _r))
chk("solo el estándar por DEBAJO pide revisar en obra (warn)", [b["warn"] for b in _r["buffers"]] == [False, False, True])
_h = BC.compute_buffer_cut(150, [140, 156.5, 150], contrapeso=True, hidraulico=True)
chk("contrapeso hidráulico: quitar / poner suplementos / nada, y NUNCA cortar",
    [BC.accion(b, _h) for b in _h["buffers"]] == ["quitar", "poner", "ok"] and not any(b["warn"] for b in _h["buffers"]),
    _h)
chk("…en palabras: «Remove 10.0 mm of shims…», «Add 6.5 mm of shims…»",
    BC.que_hacer(_h["buffers"][0], _h).startswith("Remove 10.0 mm of shims")
    and BC.que_hacer(_h["buffers"][1], _h).startswith("Add 6.5 mm of shims"))
chk("las siglas del contrapeso son HGP/HGPR", BC.siglas(_h) == ("HGP", "HGPR") and BC.siglas(_r) == ("HKP", "HKPR"))
_viejo = {"HKP": 520.0, "buffers": [{"n": 1, "HKPR": 500.0, "CutBuffer": 20.0, "warn": False},
                                    {"n": 2, "HKPR": 523.0, "CutBuffer": -3.0, "warn": True}]}
chk("un cálculo guardado ANTES de v752 (sin tipo ni acción) se lee como cabina estándar",
    [BC.accion(b, _viejo) for b in _viejo["buffers"]] == ["cortar", "debajo"] and BC.siglas(_viejo) == ("HKP", "HKPR"))
_svh = BC.buffer_cut_svg(_h, "")
chk("el dibujo del hidráulico no habla de cortar y dice suplementos",
    "SHIMS" in _svh.upper() and ">cut " not in _svh and "never cut" in _svh, _svh[:300])
_guia = fuente("core/chat_agent.py")
chk("la guía del asistente: Buffers de cabina o de contrapeso, y un hidráulico NUNCA se corta",
    "Uno **hidráulico NUNCA se corta**" in _guia and "el del contrapeso (HGP del" in _guia
    and "Un corte negativo = el buffer real supera" not in _guia)
_ct = sin_comentarios(fuente("core/chat_tools.py"))
chk("el asistente dice qué hacer con cada buffer y sabe que un hidráulico no se corta",
    "_BC . que_hacer ( b , res )" in _ct and "hydraulic (never cut" in _ct and "is NEVER cut" in _ct)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n5. La pantalla de Buffers (AppTest)")
from streamlit.testing.v1 import AppTest                                      # noqa: E402
import pandas as pd                                                           # noqa: E402

GB = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import projects as P, plan_data, plan_ui, incrustar, toolruns, tool_save_ui, estado_vivo
PRJ = {"ID": "PRJ-1", "Name": "Obra uno", "Type": "Installation", "Status": "In progress", "Group": "cliente1"}
P.is_configured = lambda: True
P.list_projects = lambda *a, **k: [PRJ]
plan_data.del_proyecto = lambda pid: st.session_state.get("_PLANO", {})
incrustar.dibujo = lambda html, *a, **k: None
incrustar.script = lambda html, *a, **k: None
toolruns.is_configured = lambda: False
tool_save_ui.render_guardar = lambda **kw: st.session_state.__setitem__("_RESUMEN", kw.get("resumen"))
estado_vivo.pasada()
from core.buffer_cut_ui import render_buffer_cut_tab
render_buffer_cut_tab()
'''
_PLANO = {"params": {"BKS": 1600.0}, "hkp": 520.0, "hgp": 150.0,
          "faltan": ["TKSW", "BKF1", "LFKK", "LFGK"], "n_params": 1, "n_total": 17}
at = AppTest.from_string(GB, default_timeout=90)
at.session_state["_PLANO"] = _PLANO
at.session_state["pl_prj_bc"] = "Obra uno (PRJ-1)"
at.run()
chk("pinta sin errores", not at.exception, [e.value for e in at.exception])
_seg = {s.key: s for s in at.get("segmented_control")}
chk("D2/D4: «Which buffer?» (Car / Counterweight) y «Buffer type» (Standard / Hydraulic), arriba",
    set(_seg) == {"bc_tipo", "bc_clase"} and _seg["bc_tipo"].value == "car" and _seg["bc_clase"].value == "std"
    and list(_seg["bc_tipo"].options) == ["Car buffer", "Counterweight buffer"]
    and list(_seg["bc_clase"].options) == ["Standard", "Hydraulic"], {k: (s.value, s.options) for k, s in _seg.items()})
_cap = " ".join(c.value for c in at.caption)
chk("la cabecera ya no dice las cotas que Buffers no usa (TKSW, BKF1, LFKK…)",
    "did not give" not in _cap, _cap)
chk("el HKP sale del plano de la obra", at.number_input(key="bc_hkp").value == 520.0)
chk("D3: la cota del HKP explica el «car striker» en su (?)",
    "car striker" in (at.number_input(key="bc_hkp").help or "").lower(), at.number_input(key="bc_hkp").help)
at.number_input(key="bc_n").set_value(2).run()
at.session_state["bc_df"] = pd.DataFrame({"Buffer": ["Buffer 1", "Buffer 2"], "HKPR (mm)": [500.0, 523.0]})
at.run()
at.button(key="bc_calc").click().run()
chk("cabina estándar: el resumen guardado como siempre, y lo de debajo en palabras",
    at.session_state["_RESUMEN"] == "HKP 520 · Buffer 1: 20.0, Buffer 2: no cut (3.0 below)",
    at.session_state["_RESUMEN"] if "_RESUMEN" in at.session_state else None)
_tab = at.dataframe[-1].value if at.dataframe else None
chk("la tabla dice QUÉ hacer con cada buffer", _tab is not None and "What to do" in _tab.columns
    and list(_tab["What to do"]) == ["Cut 20.0 mm", "No cut — 3.0 mm below HKP: check it on site"],
    None if _tab is None else _tab.to_dict())
chk("…y el aviso no habla de un «corte negativo»",
    any("has nothing to cut" in w.value for w in at.warning) and not any("negative cut" in w.value for w in at.warning),
    [w.value for w in at.warning])
# solo el tipo (estándar → hidráulico), con los mismos valores: lo de abajo ya no vale
at.session_state["bc_clase"] = "hyd"
at.run()
chk("cambiar SOLO el tipo de buffer avisa de que lo de abajo es del cálculo anterior (la firma lleva el tipo)",
    any("You changed data since the last calculation" in w.value for w in at.warning), [w.value for w in at.warning])
# al contrapeso hidráulico
at.session_state["bc_tipo"] = "cw"
at.session_state["bc_clase"] = "hyd"
at.run()
chk("contrapeso: la cota es el HGP (del plano), con su (?)",
    any(n.key == "bc_hgp" for n in at.number_input) and at.number_input(key="bc_hgp").value == 150.0
    and "counterweight striker" in (at.number_input(key="bc_hgp").help or "").lower(),
    [(n.key, n.value) for n in at.number_input])
chk("cambiar de buffer avisa de que lo de abajo es del cálculo anterior (la firma lleva el buffer y el tipo)",
    any("You changed data since the last calculation" in w.value for w in at.warning))
chk("los buffers del contrapeso son otros: su tabla nace vacía (no hereda los HKPR de la cabina)",
    "bc_cw_df" in at.session_state and list(at.session_state["bc_cw_df"]["HKPR (mm)"]) == [0.0],
    at.session_state["bc_cw_df"].to_dict() if "bc_cw_df" in at.session_state else None)
at.number_input(key="bc_cw_n").set_value(2).run()
at.session_state["bc_cw_df"] = pd.DataFrame({"Buffer": ["Buffer 1", "Buffer 2"], "HKPR (mm)": [140.0, 156.5]})
at.run()
_bt = [b for b in at.button if b.key == "bc_calc"]
chk("el botón del hidráulico calcula suplementos", _bt and "Calculate the shims" in _bt[0].label, [b.label for b in _bt])
at.button(key="bc_calc").click().run()
chk("contrapeso hidráulico: «HGP 150 · hydraulic · Buffer 1: remove 10.0 shims, Buffer 2: add 6.5 shims»",
    at.session_state["_RESUMEN"] == "HGP 150 · hydraulic · Buffer 1: remove 10.0 shims, Buffer 2: add 6.5 shims",
    at.session_state["_RESUMEN"])
_tab = at.dataframe[-1].value if at.dataframe else None
chk("…con «HGPR (mm)», «Shims (mm)» y «Adjust»", _tab is not None and "HGPR (mm)" in _tab.columns
    and "Shims (mm)" in _tab.columns and list(_tab["Status"]) == ["Adjust", "Adjust"],
    None if _tab is None else _tab.to_dict())
chk("la cabina conserva lo suyo (HKP y su tabla)", at.session_state["bc_hkp"] == 520.0
    and list(at.session_state["bc_df"]["HKPR (mm)"]) == [500.0, 523.0])
# reabrir un cálculo de antes de v752 con la pantalla en contrapeso hidráulico
from core import tool_save_ui as TS                                           # noqa: E402
at.session_state[TS._PENDIENTE] = {"herramienta": "buffers", "id": "CAL-9999", "obra": "",
                                   "valores": {"bc_hkp": 600.0, "bc_n": 1}}
at.run()
chk("un cálculo guardado antes de v752 se reabre como cabina estándar (era lo único que había)",
    not at.exception and at.session_state["bc_tipo"] == "car" and at.session_state["bc_clase"] == "std"
    and at.session_state["bc_hkp"] == 600.0, (at.session_state["bc_tipo"], at.session_state["bc_clase"]))
# un PDF subido a mano: el HGP con la regla del belting (la misma que el plano de la obra)
_bu = ast.parse(fuente("core/buffer_cut_ui.py"))
_llamadas = {n.func.id for n in ast.walk(_bu) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
chk("el PDF a mano lee el HGP con `extract_belting` (la regla del plano de la obra) y el HKP con `extract_hkp`",
    {"extract_belting", "extract_hkp"} <= _llamadas, _llamadas)
from core import estado_vivo as EV                                            # noqa: E402
chk("el buffer y su tipo se eligen encima de la obra: no se olvidan al cambiar de obra (asignarlos tumbaría la pantalla)",
    {"bc_tipo", "bc_clase"} <= EV.NO_OLVIDAR)
chk("…y son entradas de Buffers con su valor de siempre (cabina, estándar), como la tabla del contrapeso",
    all(EV.de_herramienta("bc", k) for k in ("bc_tipo", "bc_clase", "bc_hgp", "bc_cw_n"))
    and EV.DEFECTOS.get("bc_tipo") == "car" and EV.DEFECTOS.get("bc_clase") == "std" and "bc_cw_df" in EV.TABLAS["bc"])


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n6. La cabecera de cada herramienta dice solo lo que ELLA usa (visto al medir v751)")
from core import plan_ui                                                      # noqa: E402
_d = {"faltan": ["TKSW", "BKF1", "RAIL (code T75-3/B is not in the rail catalogue)", "NS", "HKP", "LFKK", "HGP"]}
chk("Buffers (cabina): solo HKP", plan_ui.faltan_para(_d, ["hkp"]) == ["HKP"], plan_ui.faltan_para(_d, ["hkp"]))
chk("Rails: solo LFKK", plan_ui.faltan_para(_d, ["lfkk", "lfgk"]) == ["LFKK"])
chk("Survey: sus cotas, las paradas y el riel con su texto (y no HKP, LFKK, HGP)",
    plan_ui.faltan_para(_d, plan_ui.usa_survey()) == ["TKSW", "BKF1", "RAIL (code T75-3/B is not in the rail catalogue)",
                                                      "NS"], plan_ui.faltan_para(_d, plan_ui.usa_survey()))
chk("sin `usa`, todo (como antes)", plan_ui.faltan_para(_d) == _d["faltan"])
_usa = {}
for _rel in ("core/survey_ui.py", "core/plumb_ui.py", "core/rail_cut_ui.py", "core/buffer_cut_ui.py",
             "core/belting_ui.py"):
    for n in ast.walk(ast.parse(fuente(_rel))):
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "selector_proyecto":
            _usa[_rel] = any(k.arg == "usa" for k in n.keywords)
chk("las cinco herramientas le dicen al selector lo que usan", len(_usa) == 5 and all(_usa.values()), _usa)
GR = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import projects as P, plan_data, incrustar, toolruns, estado_vivo
PRJ = {"ID": "PRJ-1", "Name": "Obra uno", "Type": "Installation", "Status": "In progress", "Group": "cliente1"}
P.is_configured = lambda: True
P.list_projects = lambda *a, **k: [PRJ]
plan_data.del_proyecto = lambda pid: st.session_state.get("_PLANO", {})
incrustar.dibujo = lambda html, *a, **k: None
toolruns.is_configured = lambda: False
estado_vivo.pasada()
from core.rail_cut_ui import render_rail_cut_tab
render_rail_cut_tab()
'''
at = AppTest.from_string(GR, default_timeout=90)
at.session_state["_PLANO"] = {"params": {"BKS": 1600.0}, "lfgk": 1180.0, "faltan": ["TKSW", "BKF1", "LFKK"],
                              "n_params": 1, "n_total": 17}
at.session_state["pl_prj_rc"] = "Obra uno (PRJ-1)"
at.run()
_cap = [c.value for c in at.caption if "did not give" in c.value]
chk("Rails con un plano sin LFKK: «The drawing did not give: LFKK» y nada más",
    not at.exception and len(_cap) == 1 and "LFKK" in _cap[0] and "TKSW" not in _cap[0] and "BKF1" not in _cap[0],
    (_cap, [e.value for e in at.exception]))


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n7. Las anclas se leen como las lee la batería, y el código va en LF")
# En la tanda de v752, romper_v595 dio 17 «ancla x0» (belting_ui.py en CRLF) con check_anclas en «TODO OK»: leía con
# `read_text`, que pasa CRLF a LF. Las baterías leen TAL CUAL (`newline=""`).
import glob as _glob                                                         # noqa: E402
import tempfile as _tmp                                                      # noqa: E402
import anclas_lectura as _AL                                                 # noqa: E402
with _tmp.TemporaryDirectory() as _d:
    _p = os.path.join(_d, "crlf.py")
    io.open(_p, "wb").write(b"a = 1\r\nb = 2\r\n")
    _txt, _ = _AL._src(_p, {})
chk("anclas_lectura lee un fichero en CRLF tal cual (con su «\\r\\n»), como la batería",
    bool(_txt) and "a = 1\r\nb = 2" in _txt, repr(_txt))
_ga = io.open(os.path.join(RAIZ, "..", ".gitattributes"), encoding="utf-8").read() \
    if os.path.isfile(os.path.join(RAIZ, "..", ".gitattributes")) else ""
chk("`.gitattributes`: «*.py text eol=lf» (git, con autocrlf, sacaba ficheros en CRLF)",
    any(ln.split() == ["*.py", "text", "eol=lf"] for ln in _ga.splitlines()), _ga)
_pys = [p for p in _glob.glob(os.path.join(RAIZ, "**", "*.py"), recursive=True)
        + _glob.glob(os.path.join(RAIZ, "..", "guardianes", "*.py"))
        if not os.path.basename(p).startswith("_")]          # los `_*.py` son copias que escriben las baterías
_crlf = [os.path.relpath(p, os.path.join(RAIZ, "..")) for p in _pys if b"\r\n" in io.open(p, "rb").read()]
chk("ningún .py de la app ni de los guardianes en CRLF (de %d)" % len(_pys), len(_pys) > 300 and not _crlf, _crlf[:10])


print("\n" + ("=" * 70))
if FALLOS:
    print(f"FALLOS: {len(FALLOS)} (de {N_OK[0] + len(FALLOS)})")
    for x in FALLOS:
        print("  - " + x)
    sys.exit(1)
print(f"TODO OK ({N_OK[0]}/{N_OK[0]})")
