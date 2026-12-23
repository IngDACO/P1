# -*- coding: utf-8 -*-
"""v775 · 7ª de la auditoría del 22/12/2026: el Survey y el lector de planos (SUR-01 … SUR-18).

El lector se midió contra los 451 PDF de la oficina (43 planos completos): BS = SF1 + BKS + 2 × RAIL + SF2 en los 43 (uno leía SF2 = 601
por 60), y 5 son de hueco doble con las cabinas en espejo. Aquí van los mismos casos, construidos. Sin red ni escrituras."""
import io
import json
import os
import random
import re
import sys

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import openpyxl                                                               # noqa: E402
import pandas as pd                                                           # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, limpia_caches, monta, soy                         # noqa: E402

fallos, n = [], 0


def chk(q, bien, det=""):
    global n
    n += 1
    print(("  ok   " if bien else "  FALLO ") + q + ("" if bien else "  -> %s" % (str(det)[:700],)))
    if not bien:
        fallos.append(q)


def fuente(rel):
    with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
        return f.read()


def textos(at):
    return " ".join([str(e.value) for e in at.exception]
                    + [str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)])


def pdf(b):
    from pypdf import PdfReader
    return re.sub(r"\s+", " ", " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages))


L = monta()
soy("ofia")
from core import (calculations as C, chat_agent as CA, chat_tools as CT, diagrams as DG, email_notify as EN, excel_io as XL,       # noqa: E402
                  interpretation as I, limites as LM, optimizer as OP, plan_data as PD, projects as P, report as RP, survey_calc as SC, user_report as UR)
from extractors import schindler as S                                         # noqa: E402
COLS = ["WR", "FR", "OR", "WL", "FL", "OL"]
_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}

# ═══════════════════ A · el lector ═══════════════════
print("\n== A · SUR-02/13/14 · lo que se lee del plano ==")


def plano(lineas):
    """Un PDF con esos textos: [(x, y, texto)]."""
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(1600, 1200))
    c.setFont("Helvetica", 10)
    for pag in (lineas if isinstance(lineas[0], list) else [lineas]):
        for x, y, tx in pag:
            c.drawString(x, y, tx)
        c.showPage()
        c.setFont("Helvetica", 10)
    c.save()
    b.seek(0)
    b.name = "plano.pdf"
    return b


def lee(lineas):
    return S.extract_detalle(plano(lineas))


_v = lambda r, k: r["valores"][k]                                             # noqa: E731
r1 = lee([(100, 900, "SF1=51"), (100, 840, "1175"), (100, 700, "SF2=75"), (100, 640, "8 x M12"), (100, 500, "TG=90"), (100, 440, "12")])
chk("⚠️ SUR-02 · un número en la línea de abajo no se pega: SF1 = 51 (salía 511) y SF2 = 75 (758)", (_v(r1, "SF1"), _v(r1, "SF2"), _v(r1, "TG")) == (51, 75, 90), r1["valores"])
r2 = lee([(100, 900, "SF1=51"), (172, 900, "1175"), (100, 700, "SF2=75"), (160, 700, "3")])
chk("⚠️ …ni otra cota al lado, a menos de 50 pt (salía 511 y 753)", (_v(r2, "SF1"), _v(r2, "SF2")) == (51, 75), r2["valores"])
chk("la agrupación: dos números enteros nunca se juntan; un PDF que escribe letra a letra, sí",
    S._agrupar_posicional([(100, 10, "SF1=51"), (100, 60, "1175")]) == "SF1=51 1175" and S._agrupar_posicional([(100, 10, "B"), (100, 16, "S"), (100, 22, "="), (100, 27, "1"), (100, 32, "9"), (100, 37, "9"), (100, 42, "8")]) == "BS=1998")
_d = S.leer_detalle([("SF1=194 62 BKS= 1662 62 SF2=601007 1033", "SF2=60\n402\nBS=2040")])
chk("⚠️ el caso real: «SF2=601007» y, en el otro texto, «SF2=60» → 60 y sin duda", _d["valores"]["SF2"] == 60 and not _d["dudosas"], _d)
_d = S.leer_detalle([("SF1=511175", "")])
chk("⚠️ si solo está pegada, se propone y se DICE que hay que mirarla (iba con su ✓)", _d["valores"]["SF1"] == 511 and _d["dudosas"] == {"SF1": "511175"}, _d)
chk("un número bien leído no levanta dudas", S.leer_detalle([("BS=1998 1272\nBT=900 120", "BS=1998")])["dudosas"] == {})
_d = S.leer_detalle([("BT=2100 BT=2100", "")])
chk("una puerta de 2100 (un montacargas) no se recorta a 210", _d["valores"]["BT"] == 2100 and not _d["dudosas"], _d)
_dup = "SF1=266 62 BKS= 1490  62 SF2=345 SF1=345 62  BKS= 1490 62 SF2=266\nBS=2225 150 BS=2225\nTOTAL BS=4600"
_d = S.leer_detalle([(_dup, "TOTAL BS=4600\nBS=2225")])
chk("⚠️ SUR-13 · un hueco doble con las cabinas en espejo: se ven los dos ascensores", _d["cabinas"] == [{"SF1": 266, "SF2": 345, "BKS": 1490}, {"SF1": 345, "SF2": 266, "BKS": 1490}]
    and _d["valores"]["BS"] == 2225, _d)
chk("…y si son iguales, no se pregunta nada", S.leer_detalle([("SF1=268 SF2=268 SF1=268 SF2=268", "")])["cabinas"] == [])
_d = S.leer_detalle([("TOTAL BS=4800 BS=2325", "")])
chk("el total del hueco doble no es el BS (salía 4800 en 3 planos)", _d["valores"]["BS"] == 2325 and "BS" not in _d["distintas"], _d)
_d = S.leer_detalle([("TKA=110", ""), ("TKA=140", "")])
chk("una cota con dos valores en el plano se dice", _d["valores"]["TKA"] == 110 and _d["distintas"] == {"TKA": [110, 140]}, _d)
_d = S.leer_detalle([("REBAR TO BS 4449\nAS PER BS 1192\nSTAGE TS 1200\nBKF1 200", "")])
chk("⚠️ SUR-14 · una norma no es una cota («BS 4449» daba BS = 4449); una sigla sin confusión posible, sin «=», sí", _d["valores"]["BS"] is None and _d["valores"]["TS"] is None and _d["valores"]["BKF1"] == 200, _d["valores"])
chk("lo de siempre: pegados delante, dos seguidos y la sigla detrás", S.leer_textos([("110TKSW=965TS=1750\n170BKF2  30BKF1", "")]) | {} and
    [S.leer_textos([("110TKSW=965TS=1750\n170BKF2  30BKF1", "")])[k] for k in ("TKSW", "TS", "BKF2", "BKF1")] == [965, 1750, 170, 30])

print("\n== B · lo que se dice de lo leído ==")
_BUENO = {"BS": 1574.0, "BKS": 1300.0, "SF1": 75.0, "SF2": 75.0}
chk("el ancho que cuadra, con el riel y sin él, no dice nada", C.suma_ancho(_BUENO, 62) == "" and C.suma_ancho(_BUENO) == "")
chk("⚠️ el que no, sí: con el riel, la cuenta entera; sin él, lo que queda para los dos", "BS 1574 is not SF1 75 + BKS 1300 + 2 × RAIL 62 + SF2 758 = 2257" in C.suma_ancho(dict(_BUENO, SF2=758.0), 62)
    and "leaves -559 mm for the two rails" in C.suma_ancho(dict(_BUENO, SF2=758.0)), (C.suma_ancho(dict(_BUENO, SF2=758.0), 62), C.suma_ancho(dict(_BUENO, SF2=758.0))))
_PL = {"params": {k: 100.0 for k in S.PARAMS} | {"BS": 2225.0, "BKS": 1490.0, "SF1": 266.0, "SF2": 345.0}, "n_params": 17, "n_total": 17, "faltan": [], "ns": 5, "rail": "T75-3/B", "rail_altura": 62.0,
       "cabinas": [{"SF1": 266.0, "SF2": 345.0, "BKS": 1490.0}, {"SF1": 345.0, "SF2": 266.0, "BKS": 1490.0}], "cabina": None, "dudosas": {"SG": "1001175"}, "distintas": {"TKA": [110.0, 140.0], "SF1": [266.0, 345.0]}}
_niv, _tx = PD.aviso_lectura(_PL)
chk("⚠️ «All 17 dimensions read» con dudas dentro ya no es un éxito: dice cuáles", _niv == "aviso" and "2 lifts side by side that are not the same" in _tx and "«1001175»" in _tx and "**TKA** has more than one value on the drawing (110 / 140)" in _tx
    and "**SF1** has more than one" not in _tx, (_niv, _tx))
chk("cada herramienta, solo de lo suyo", PD.dudas(_PL, {"SG"}) != [] and all("SG" in x for x in PD.dudas(_PL, {"SG"})) and PD.dudas(_PL, {"lfkk"}) == [], PD.dudas(_PL, {"SG"}))
_e = PD.elegir_cabina(_PL, 1)
chk("⚠️ elegido el de la derecha, sus cotas, y ya no se pregunta", _e["params"]["SF1"] == 345 and _e["params"]["SF2"] == 266 and _e["cabina"] == 1 and not any("side by side" in x for x in PD.dudas(_e))
    and _PL["params"]["SF1"] == 266, _e["params"])
_r = S.leer_detalle([("SF2= 601 BKS=1490", "SF2= 60 BKS=1490")])
chk("⚠️ SUR-02 · «601» en una lectura y «60» en la otra: vale 60, y no se pregunta entre las dos (pegar solo añade cifras)", _r["valores"]["SF2"] == 60 and _r["distintas"] == {} and _r["dudosas"] == {}, _r)
_todo = {k: 100.0 for k in S.PARAMS}
_ancho = lambda bs: PD.aviso_lectura({"params": dict(_todo, SF1=60.0, SF2=60.0, BKS=1490.0, BS=bs), "n_params": len(_todo), "n_total": len(_todo), "faltan": [], "rail": "T89/B", "rail_altura": 62.0})      # noqa: E731
chk("⚠️ SUR-02 · al leer, un BS que no es la suma de sus partes se avisa", "does not add up" in _ancho(1700.0)[1] and _ancho(1700.0)[0] == "aviso" and "does not add up" not in _ancho(1734.0)[1], (_ancho(1700.0), _ancho(1734.0)))
_niv, _tx = PD.aviso_lectura({"params": {"BS": 1.0}, "n_params": 4, "n_total": 17, "faltan": ["BT"]})
chk("con 4 de 17, «it may not be a lift drawing»", _niv == "aviso" and "may not be a lift drawing" in _tx, _tx)
_x = PD.extraer_todo(plano([(100, 900, "SF1=266 62 BKS=1490 62 SF2=345 SF1=345 62 BKS=1490 62 SF2=266"), (100, 700, "BS=2225")]))
chk("y todo eso se guarda con el plano de la obra", _x["cabinas"][1]["SF1"] == 345 and _x["params"]["SF1"] == 266 and _x["cabina"] is None and _x["dudosas"] == {}, {k: _x.get(k) for k in ("cabinas", "params", "dudosas")})


def pant(guion, **k):
    limpia_caches()
    at = AppTest.from_string(guion, default_timeout=120)
    at.session_state["auth"] = dict(_AUTH)
    for a, v in k.items():
        at.session_state[a] = v
    return at.run()


_GO = """
import streamlit as st
from core import projects_ui as U, plan_data as PD, flash
flash.mostrar()
PD.del_proyecto = lambda pid: st.session_state["_PL"]
PD.guardar = lambda pid, d: (st.session_state.__setitem__("_PL", d) or (True, "ok"))
U._cargar_plano = lambda pid: None
U._plano_section("PRJ-1", {"ID": "PRJ-1"})
"""
at = pant(_GO, _PL=_PL)
_r = next((x for x in at.radio if str(x.key).startswith("cabina_")), None)
chk("⚠️ la obra pregunta cuál de los dos ascensores es", _r is not None and len(_r.options) == 2 and _r.value is None and "SF1 345" in str(_r.options[1]), textos(at)[:500])
_r.set_value(1).run()
at.button(key="cabina_ok_PRJ-1").click().run()
chk("…y lo guarda con sus cotas", at.session_state["_PL"]["cabina"] == 1 and at.session_state["_PL"]["params"]["SF1"] == 345, at.session_state["_PL"].get("cabina"))

_GS = """
import streamlit as st, pandas as pd
from core import survey_ui as S, plan_ui, flash, notify, email_notify, optimizer
from core import estado_vivo, plan_data
import extractors.schindler as X
plan_ui.selector_proyecto = lambda key, ayuda="", usa=None: (st.session_state["_OBRA"], st.session_state["_PLANO"])
flash.mostrar()
S.init_state()
_s = st.session_state.pop("_sembrar", None)
if _s:
    _m = _s.pop("_matriz", None)
    for k, v in _s.items():
        st.session_state[k] = v
    if _m is not None:
        st.session_state["survey_df"] = pd.DataFrame(_m, columns=S.SURVEY_COLS)
S.render_survey_tab("administrator", "empA")
"""
_OB = {"ID": "PRJ-0001", "Group": "empA", "Name": "Torre de A", "NS": "3"}
_REV_A = dict(_PL, cabinas=[], distintas={}, dudosas={}, ns=3, params=dict(_PL["params"], BT=900.0, BS=1574.0, BKS=1300.0, SF1=75.0, SF2=75.0))
at = pant(_GS, _OBRA=_OB, _PLANO=_REV_A)
_ni = lambda k: next((x.value for x in at.number_input if x.key == k), None)  # noqa: E731
chk("el plano de la obra rellena el Survey", (_ni("inp_BT"), _ni("inp_RAIL"), _ni("ns")) == (900, 62, 3), textos(at)[:400])
for _k in ("inp_BT", "inp_RAIL"):
    at.session_state[_k] = 0.0
at.session_state["_sv_pdf_huella"], at.session_state["_sv_pdf_huella_obra"] = "B", "PRJ-0001"
at.session_state["pdf_extracted"] = {k: (None if k == "BT" else 100.0) for k in S.PARAMS}
at.session_state["_sv_pdf_det"] = {"params": {"SF1": 266.0}, "cabina": None, "dudosas": {"SF1": "2661"}, "distintas": {}, "cabinas": _PL["cabinas"]}
at.run()
chk("⚠️ SUR-04 · con la rev. B subida a mano, lo que B no trae NO vuelve del plano viejo", (_ni("inp_BT"), _ni("inp_RAIL")) == (0, 0) and "Fill in by hand: **BT**" in textos(at), (_ni("inp_BT"), _ni("inp_RAIL")))
chk("…y se dice lo que hay que mirar de B, y se pregunta cuál de los dos es", "«2661»" in textos(at) and any("Which lift of the drawing" in str(x.label) for x in at.radio), textos(at)[:600])
next(x for x in at.radio if "Which lift of the drawing" in str(x.label)).set_value(1).run()
chk("…al elegirlo, sus cotas en los campos", (_ni("inp_SF1"), _ni("inp_SF2"), _ni("inp_BKS")) == (345, 266, 1490), (_ni("inp_SF1"), _ni("inp_SF2")))
next(x for x in at.number_input if x.key == "inp_BT").set_value(850.0).run()
chk("⚠️ SUR-01 · tecleada BT, deja de salir en «Fill in by hand» y en el chip", "Fill in by hand: **BT**" not in textos(at) and "1 parameter not read" not in textos(at), textos(at)[:300])
at.session_state["_sv_pdf_huella_obra"] = "PRJ-0002"
at.session_state["inp_RAIL"] = 0.0
at.run()
chk("si ese PDF era de OTRA obra, manda el plano de esta", _ni("inp_RAIL") == 62, _ni("inp_RAIL"))
for _f, _cl in (("rail_cut_ui", "rc_pdf_name"), ("buffer_cut_ui", "bc_pdf_name"), ("belting_ui", "belt_pdf_name"), ("plumb_ui", "plb_pdf_name")):
    _s = fuente("core/%s.py" % _f)
    chk("SUR-04 · %s: la misma guarda" % _f, 'a_mano=("%s", _prj)' % _cl in _s and 'plan_ui.marcar_a_mano("%s", _prj)' % _cl in _s)

# ═══════════════════ C · antes de calcular ═══════════════════
print("\n== C · SUR-01/03/07/16/17 · parámetros y matriz ==")
_P = {"BKS": 1300., "RAIL": 62., "BT": 900., "FRAME": 30., "SF1": 75., "SF2": 75., "TKSW": 965., "TS": 1750., "TK": 1200., "TKA": 110., "TKS": 30., "TSW": 110., "FS": 120., "SG": 200., "TG": 90.,
      "BS": 1574., "BSR": 1574., "OFFSET_CABIN": 0., "OFFSET_SIDE": "R", "OMEGA_SIDE": "R", "WALL_LIMITING": False, "WALL_STOP": None, "WALL_SIDE": "R", "CTRL_IN_FRAME": False, "CTRL_SIDE": "R", "NS": 3}
_mal = {k: C.validate_inputs(dict(_P, **{k: 0.0})) for k in ("BT", "BS", "TSW", "FS", "SG")}
chk("⚠️ SUR-01 · con BT, BS, TSW, FS o SG a 0 no se calcula (con BT a 0 decía «no opening needs to be cut»)", C.validate_inputs(_P) == [] and all(any(k in x for x in v) for k, v in _mal.items()), _mal)
chk("SG y TG que no caben: también", any("SG − TG/2 must be greater than 0" in x for x in C.validate_inputs(dict(_P, SG=40.0, TG=90.0))))
_av = C.avisos_parametros(dict(_P, FRAME=0.0, SF2=758.0))
chk("FRAME a 0 y un ancho que no cuadra se avisan SIN impedirlo", C.validate_inputs(dict(_P, FRAME=0.0, SF2=758.0)) == [] and len(_av) == 2 and C.avisos_parametros(_P) == [], _av)
nan = float("nan")
_M = [[106., 815., 201., 106., 815., 201.] for _ in range(3)]
_f = lambda m: [dict(zip(COLS, x)) for x in m]                                # noqa: E731
_mv = [list(x) for x in _M]
_mv[1][2] = nan
chk("⚠️ SUR-03 · una OR vacía se dice (NaN > límite es falso: su corte desaparecía)", C.celdas_a_cero(_f(_mv), COLS) == [(2, ["OR"])] and "OR empty or at 0" in C.aviso_matriz(pd.DataFrame(_f(_mv)), COLS)[0], C.aviso_matriz(pd.DataFrame(_f(_mv)), COLS))
_mv[1][2] = 0.0
chk("…y a 0, no: la apertura puede estar enrasada (v685)", C.celdas_a_cero(_f(_mv), COLS) == [])
_mr = [list(x) for x in _M]
_mr[2][1] = 81.5
chk("⚠️ SUR-16 · una errata («81.5» por «815») se avisa, sin impedir calcular", C.medidas_raras(_f(_mr), COLS) == [(3, "FR", 81.5, 815.0)] and C.aviso_raras(pd.DataFrame(_f(_M)), COLS) == [] and C.aviso_matriz(pd.DataFrame(_f(_mr)), COLS) == []
    and "FR 3 = 81.5" in C.aviso_raras(pd.DataFrame(_f(_mr)), COLS)[0], C.aviso_raras(pd.DataFrame(_f(_mr)), COLS))


def libro(filas, hoja="SURVEY"):
    wb = openpyxl.Workbook()
    wb.active.title = hoja
    for f in filas:
        wb.active.append(f)
    b = io.BytesIO()
    wb.save(b)
    b.seek(0)
    return b


_im = lambda filas: XL.import_survey_excel(libro(filas))["df"]                # noqa: E731
_df = _im([["título"], ["Stop", "WR", "WL", "FR", "FL", "OR", "OL"], [1, 100, 101, 812, 813, 200, 201], [2, 98, 99, 805, 806, 198, 199]])
chk("⚠️ SUR-07 · las columnas del Excel, por su NOMBRE: en otro orden no se cruzan", list(_df["WL"]) == [101, 99] and list(_df["FR"]) == [812, 805] and list(_df["OR"]) == [200, 198], _df.to_dict("records"))
_df = _im([["Parada", *COLS], [3, 3, 803, 203, 3, 803, 203], [2, 2, 802, 202, 2, 802, 202], [1, 1, 801, 201, 1, 801, 201]])
chk("…sin la fila del título no se pierde el primer piso, y de arriba abajo entran en su orden", list(_df["WR"]) == [1, 2, 3], _df.to_dict("records"))
try:
    _im([["Stop", "WR", "WL", "FR", "FL", "OR", "Other"], [1, 1, 1, 1, 1, 1, 1]])
    _er = ""
except ValueError as e:
    _er = str(e)
chk("…y si falta una, dice cuál", "missing the column(s) OL" in _er, _er)
_df = _im([["Stop", *COLS], [1, 106, 815, "210,5", 106, 815, 201], [2, 106, 815, None, 106, 815, "n/a"], [3, 106, 815, 201, 106, 815, 201], [None] * 7])
chk("⚠️ SUR-03 · «210,5» es 210.5; una celda vacía o «n/a» queda VACÍA, no a 0; las filas en blanco de abajo no cuentan", _df["OR"][0] == 210.5 and _df["OR"].isna().tolist() == [False, True, False] and _df["OL"].isna().tolist() == [False, True, False] and len(_df) == 3, _df.to_dict("records"))
_id = XL.import_survey_excel(io.BytesIO(XL.export_survey_excel(pd.DataFrame(_f(_M)), {}, {})))["df"]
chk("…y «1,250» es 1250, no 1.25 (HER-05)", list(_im([["Stop", *COLS], [1, "1,250", "1,250.5", "12,5", 106, 815, 201]]).iloc[0])[-6:][:3] == [1250.0, 1250.5, 12.5], _im([["Stop", *COLS], [1, "1,250", "1,250.5", "12,5", 106, 815, 201]]).iloc[0].to_dict())
chk("⚠️ SUR-17 · ida y vuelta: las columnas siguen con decimales (salían enteras y la tabla los recortaba)", all(str(t) == "float64" for t in _id.dtypes) and _id.values.tolist() == _M, _id.dtypes.to_dict())
_vac = pd.DataFrame(_f(_mv))
_vac.loc[1, "OR"] = nan
chk("y una celda vacía se exporta vacía", XL.import_survey_excel(io.BytesIO(XL.export_survey_excel(_vac, {}, {})))["df"]["OR"].isna().tolist() == [False, True, False])

# ═══════════════════ D · el cálculo ═══════════════════
print("\n== D · SUR-05/08/09/10 · la búsqueda ==")


def corre(p, m):
    p = dict(p, NS=len(m))
    for k, v in zip(COLS, m[-1]):
        p[k + "T"] = v
    lim = C.calculate_limits(p)
    adj = C.apply_offsets(_f(m), lim)
    ana = C.analyze_matrix(adj, lim, wall_limiting=bool(p["WALL_LIMITING"]), params=p)
    lim.update(ana)
    p.update(lim)
    o = OP.optimize(adj, lim, p)
    return p, lim, adj, ana, o


chk("los pasos: desde el 0, de medio en medio, con los extremos", OP._pasos(1.2) == [-1.2, -1.0, -0.5, 0.0, 0.5, 1.0, 1.2] and OP._pasos(2) == [x * 0.5 for x in range(-4, 5)] and OP._pasos(1, (0.3, 7)) == [-1.0, -0.5, 0.0, 0.3, 0.5, 1.0], OP._pasos(1.2))


def cuenta(adj, lim, rl, fb):
    s = {"WR": rl, "WL": -rl, "FR": fb, "FL": fb}
    return sum(1 for f in adj for c, x in s.items() if LM.fuera(f[c] + x, lim["LIMIT_" + c], c))


rng = random.Random(11)
_peor = []
for _k in range(60):
    _m = [[round(106 + rng.uniform(-8, 8), 1), round(815 + rng.uniform(-8, 8), 1), 195.0, round(106 + rng.uniform(-8, 8), 1), round(815 + rng.uniform(-8, 8), 1), 195.0] for _ in range(rng.randint(3, 9))]
    _p, _lim, _adj, _ana, _o = corre(dict(_P, BSR=round(1574 + rng.uniform(-3, 9), 1)), _m)
    _b = _o["best"]
    # la mejor de verdad: por fuerza bruta en décimas de décima, con los mismos topes
    _rl = [x / 20 for x in range(-600, 601) if -_lim["LIMIT_R"] <= x / 20 <= _lim["LIMIT_L"] and abs(x / 20) <= abs(_ana["MAX_OFF_RL"]) + 1e-9]
    _fb = [x / 20 for x in range(-600, 601) if x / 20 <= _lim["FB_MAX_BACK"] and abs(x / 20) <= abs(_ana["MAX_OFF_FB"]) + 1e-9]
    _mej = min(sum(1 for f in _adj for c, x in (("WR", a), ("WL", -a)) if LM.fuera(f[c] + x, _lim["LIMIT_" + c], c)) for a in _rl) \
        + min(sum(1 for f in _adj for c in ("FR", "FL") if LM.fuera(f[c] + a, _lim["LIMIT_" + c], c)) for a in _fb)
    if _b["total_off"] > _mej or _b["total_off"] != cuenta(_adj, _lim, _b["rl"], _b["fb_applied"]):
        _peor.append((_k, _b["total_off"], _mej))
chk("⚠️ SUR-05 · con décimas, ninguna solución mejor se queda sin ver (60 matrices, contra una búsqueda de 0,05 en 0,05)", _peor == [], _peor[:5])
_m0 = [[110.0, 820.1, 195., 110.0, 820.3, 195.], [109.7, 815.2, 195., 109.4, 815.6, 195.], [106.0, 815.0, 195., 106.0, 815.0, 195.]]
_p, _lim, _adj, _ana, _o = corre(dict(_P, TS=1590.0, FS=110.0), _m0)
chk("…sin sitio detrás y nada fuera, no se mueve («0.1 mm towards the FRONT»)", _lim["FB_MAX_BACK"] == 0 and _o["best"]["fb_applied"] == 0 and _o["best"]["total_off"] == 0, (_lim["FB_MAX_BACK"], _o["best"] and (_o["best"]["rl"], _o["best"]["fb_applied"], _o["best"]["total_off"])))
chk("⚠️ …y 814,9999999999999 contra 815 no está fuera", not LM.fuera(814.9999999999999, 815.0, "FR") and LM.fuera(814.9, 815.0, "FR") and not LM.fuera(201.0000000001, 201.0, "OR") and LM.fuera(201.1, 201.0, "OR"))

_mc = [[110., 815., 201., 110., 815., 195.], [110., 815., 201., 110., 815., 195.], [106., 815., 149., 106., 815., 195.]]
_p, _lim, _adj, _ana, _o = corre(dict(_P, CTRL_IN_FRAME=True, CTRL_SIDE="R", BSR=1594.0), _mc)
_b = _o["best"]
_or = _adj[-1]["OR"]
chk("⚠️ SUR-08 · con el controlador en el marco, basta desplazar: ni un corte (mandaba cortar en la última parada)", _or > _lim["LIMIT_OR"] - 70 and _b["total_off"] == 0 and I.cortes_por_piso(_lim, _b, _p) == [] and _b["rl"] > 0, (_or, _lim["LIMIT_OR"] - 70, _b["rl"], _b["total_off"], I.cortes_por_piso(_lim, _b, _p)))
chk("…y el estado inicial cuenta lo mismo que dice por niveles", _ana["OR_OFF_COUNT"] == 1 and _ana["DIF_CTRL_RL"] > 0, (_ana["OR_OFF_COUNT"], _ana["DIF_CTRL_RL"]))
_p, _lim, _adj, _ana, _o = corre(dict(_P, CTRL_IN_FRAME=True, CTRL_SIDE="R", BSR=1614.0), [[85., 850., 100., 100., 850., 100.], [100., 850., 100., 100., 850., 100.], [100., 850., 170., 100., 850., 100.]])
chk("⚠️ SUR-08 · …aunque lo que pide el controlador (13 mm) pase de la holgura de las demás medidas (5): decía «sin solución limpia»", (_o["best"]["rl"], _o["best"]["total_off"]) == (13.0, 0), (_o["best"]["rl"], _o["best"]["total_off"], _ana["MAX_OFF_RL"]))
_f5 = lambda wr=100., wl=100.: [wr, 850., 100., wl, 850., 100.]                 # noqa: E731
_p, _lim, _adj, _ana, _o = corre(dict(_P, BSR=1594.0), [_f5(86.9), _f5(86.9), _f5(86.9), _f5(82.), _f5(wl=93.3), _f5(wl=93.3), _f5(wl=91.2), _f5()])
chk("⚠️ SUR-05 · lo que solo cabe entre 3,1 y 3,3 se encuentra, aunque no sea el extremo de ninguna columna (2 fuera; de medio en medio, 3)", _o["best"]["total_off"] == 2 and 3.1 <= _o["best"]["rl"] <= 3.3, (_o["best"]["rl"], _o["best"]["total_off"]))
_mw = [[106., 815., 160., 106., 815., 160.], [106., 815., 160., 106., 815., 160.], [106., 815., 180., 106., 815., 160.]]
_pw = dict(_P, WALL_LIMITING=True, WALL_STOP=3, WALL_SIDE="R", CTRL_IN_FRAME=True, CTRL_SIDE="R")
_p, _lim, _adj, _ana, _o = corre(dict(_pw, FS=130.0), _mw)
chk("⚠️ SUR-09 · muro en la última parada con el controlador de su lado: se libra contra su límite REDUCIDO (decía «stays within its limit» con 49 mm de menos)", _o["best"] is not None and _o["best"]["wall_evaded"] and _o["best"]["fb_applied"] == 20
    and "shift towards the rear clears it" in I.texto_muro(I.muro_de(_p), _o["best"]), _o["best"] and {k: _o["best"][k] for k in ("rl", "fb_applied", "wall_evaded", "total_off")})
_p, _lim, _adj, _ana, _o = corre(dict(_pw, FS=110.0), _mw)
chk("…y si no se puede empujar ni alejar bastante, no hay solución (la regla del muro)", _o["best"] is None and any("LIMIT OR = 131" in str(s.get("reason")) for s in _o["step_log"]), [s.get("reason") for s in _o["step_log"]][:3])

# SUR-10
_me = [[102., 815., 195., 110., 815., 195.], [110., 815., 195., 102., 815., 195.], [106., 815., 195., 106., 815., 195.]]
_pe = dict(_P, BSR=1574.0)
for k, v in zip(COLS, _me[-1]):
    _pe[k + "T"] = v
_p, _lim, _adj, _ana, _o = corre(_pe, _me)
_otras = [s for s in _o["all_solutions"] if s is not _o["best"]]
_otra = max(_otras, key=lambda s: abs(s["rl"] - _o["best"]["rl"]))
_rc = SC.recalcular(dict(_pe, SOL_RL=_otra["rl"], SOL_FB=_otra["fb_applied"]), _f(_me))
chk("⚠️ SUR-10 · recalcular la obra da la solución que se GUARDÓ, no la recomendada", len(_o["all_solutions"]) > 1 and _rc["best"]["rl"] == _otra["rl"] and _rc["sol_perdida"] is False and SC.recalcular(_pe, _f(_me))["best"]["rl"] == _o["best"]["rl"], (_otra["rl"], _rc["best"]["rl"], _o["best"]["rl"]))
_rc = SC.recalcular(dict(_pe, SOL_RL=99.0, SOL_FB=0.0), _f(_me))
chk("…y si ya no está entre las óptimas, la recomendada, y se sabe", _rc["best"]["rl"] == _o["best"]["rl"] and _rc["sol_perdida"] is True)
_sv = fuente("core/survey_ui.py")
chk("al guardar en la obra va la ACTIVA, y al reabrirla se busca", '"SOL_RL": _b10.get("rl")' in _sv and "solucion_guardada(opt_result.get(\"all_solutions\"), *_sg)" in _sv and '"_sv_sol_guardada"' in fuente("core/projects_ui.py"))
_GR = _GS.replace("S.render_survey_tab", """
import core.survey_ui as SU
SU.generate_interpretation = lambda *a, **k: {"_ok": False, "_error": "x"}
SU.generate_user_interpretation = lambda *a, **k: {"_ok": True, "_avisos": []}
SU.send_usage_notification = lambda **k: False
S.render_survey_tab""")
_sem = {**{"inp_" + k: float(v) for k, v in _pe.items() if isinstance(v, float) and not k.endswith("T") or k in ("BT",)}, "inp_BT": 900.0, "ns": 3, "_matriz": _me, "_sv_sol_guardada": (_otra["rl"], _otra["fb_applied"])}
at = pant(_GR, _OBRA=None, _PLANO=None, _sembrar=_sem)
at.button(key="btn_calc_datos").click().run()
_cr = at.session_state["calc_results"]
chk("⚠️ reabierta la obra y pulsado Calculate, la activa es la guardada", bool(_cr) and _cr["optimizer_result"]["best"]["rl"] == _otra["rl"] and _cr["optimizer_result"]["recomendada"]["rl"] == _o["best"]["rl"], (textos(at)[:400], _cr and _cr["optimizer_result"]["best"]["rl"]))

# ═══════════════════ E · dibujos, informes y asistente ═══════════════════
print("\n== E · SUR-06/11/12/15/16/18 · lo que se enseña ==")
_mx = [[106., 815., 180., 106., 815., 195.], [106., 815., 180., 106., 815., 195.], [106., 815., 180., 106., 815., 195.]]
_p, _lim, _adj, _ana, _o = corre(_P, _mx)
_lm = {c: _lim["LIMIT_" + c] for c in COLS}


def rect(svg, trazo):
    m = re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="[\d.]+" height="[\d.]+" [^>]*%s' % trazo, svg)
    return (float(m[1]), float(m[2])) if m else None


_fila = {k: v + d for (k, v), d in zip(dict(zip(COLS, _mx[0])).items(), (30, 40, -30, -30, 40, 30))}
_svg = DG.floor_plan_svg(_p, _lim, _fila, 0, _lm, rl=30.0, fb=40.0)
_cab, _dis = rect(_svg, 'stroke="#1a3a5c" stroke-width="1.6"'), rect(_svg, 'stroke-dasharray="6,4"')
chk("⚠️ SUR-06 · movida 30 mm a la IZQUIERDA y 40 atrás, la posición de diseño se dibuja a su derecha y más al frente (iba al revés)", _cab and _dis and _dis[0] > _cab[0] and _dis[1] > _cab[1], (_cab, _dis))
_mm = [[106., 815., 160., 106., 815., 160.], [106., 815., 230., 106., 815., 160.], [106., 815., 160., 106., 815., 160.]]
_p, _lim, _adj, _ana, _o = corre(dict(_P, WALL_LIMITING=True, WALL_STOP=2, WALL_SIDE="R", FS=130.0), _mm)
_b, _lm = _o["best"], {c: _lim["LIMIT_" + c] for c in COLS}
_svg = DG.floor_plan_svg(_p, _lim, _b["matrix"][1], 1, _lm, librado=I.muro_librado(_p, _b))
chk("⚠️ SUR-12 · el muro ya librado no sale en rojo ni como piso con problemas («0 out of limit»)", _b["total_off"] == 0 and _b["matrix"][1]["OR"] > _lm["OR"] and DG.floors_with_issues(_b, _lm, params=_p) == [] and re.search(r'fill="#2e6da4">OR 230', _svg) and re.search(r'fill="#c0392b">OR 230', DG.floor_plan_svg(_p, _lim, _b["matrix"][1], 1, _lm))
    and DG.floors_with_issues(_b, _lm) == [1], (_b["total_off"], DG.floors_with_issues(_b, _lm, params=_p), DG.floors_with_issues(_b, _lm), I.muro_librado(_p, _b), _lm, _b["matrix"][1], re.findall(r".{60}#c0392b.{60}", _svg)[:3]))
chk("…en los dos informes y en la pantalla", fuente("core/report.py").count("librado=muro_librado(p, best)") == 1 and fuente("core/user_report.py").count("librado=muro_librado(p, best)") == 1 and fuente("core/diagrams.py").count("librado=muro_librado(params, solution)") == 2
    and "ctrl_in_frame_, ctrl_side_, all_params)" in _sv)
_IU = {"resumen": "x", "implementacion": "x", "verificacion": "x", "_ok": True}


def informes(p, m):
    p, lim, adj, ana, o = corre(p, m)
    lm = {c: lim["LIMIT_" + c] for c in COLS}
    f = I.hechos({"limits": lim, "analysis": ana, "optimizer_result": o, "survey_adj": adj}, p)
    iu = dict(_IU, desplazamientos=I.texto_desplazamientos(f), cortes=I.texto_cortes(f))
    p = dict(p, PROYECTO="X", CLIENTE="", UBICACION="", INGENIERO="", MODELO="")
    cli = UR.generate_user_report(p, lim, o, lm, COLS, iu)
    adm = RP.generate_report(project_params=p, calculated=lim, survey_original=pd.DataFrame(_f(m)), survey_adjusted=pd.DataFrame(adj), lim_map=lm, analysis=ana, optimizer_result=o,
                             bs_result={"needed": False}, survey_cols=COLS, interpretation={}, schedule=None, plumb=None)
    return cli, adm, o, lim, p


# (la OR de arriba, DENTRO del límite normal —201— y fuera del suyo —131—: con 260 salía roja igual y la rotura se escapaba)
_mq = [[106., 815., 160., 106., 815., 160.], [106., 815., 160., 106., 815., 160.], [106., 815., 195., 106., 815., 160.]]
_cli, _adm, _o, _lim, _p = informes(dict(_P, CTRL_IN_FRAME=True, CTRL_SIDE="R"), _mq)
from pypdf import PdfReader                                                   # noqa: E402
_rojas = sum(pg.get_contents().get_data().count(b".976471 .839216 .819608 rg") for pg in PdfReader(io.BytesIO(_cli)).pages)
chk("⚠️ SUR-15 · la última parada, con el −70 del controlador, va marcada en la matriz del cliente", _o["best"]["total_off"] == 1 and _rojas >= 1 and max(r["OR"] for r in _o["best"]["matrix"]) < _lim["LIMIT_OR"], (_o["best"]["total_off"], _rojas))
_rcol = LM.resumen_columna([r["OR"] for r in _o["best"]["matrix"]], "OR", _lim["LIMIT_OR"], _p)
chk("…y cuenta en el resumen por columna", _rcol["pisos"] == [3] and "LM.resumen_columna(" in fuente("core/report.py") and _sv.count("LM.resumen_columna(") == 2, _rcol)
_ta, _tc = pdf(_adm), pdf(_cli)
chk("⚠️ SUR-18 · sin nada que mover: «no shift» (decía «0.0 mm to the right and 0.0 mm to the rear»)", "no shift: the car block stays in the design position" in pdf(informes(_P, _mx)[0]) and "0.0 mm to the" not in pdf(informes(_P, _mx)[0]), _tc[:900])
_mz = [[106., 815., 160., 106., 815., 160.], [92., 815., 160., 106., 815., 160.], [106., 815., 160., 106., 815., 160.]]
_t1 = pdf(informes(dict(_P, BSR=1594.0), _mz)[0])
chk("…con solo el lateral, solo ese", "relative to the design position; no front-back shift" in _t1, re.findall(r"Main action.{0,160}", _t1))
_crudo = b"".join(pg.get_contents().get_data() for pg in PdfReader(io.BytesIO(informes(_P, _mx)[1])).pages[:6])
chk("la matriz de campo del informe interno, sin colores (salían todas en rojo)", RP._survey_table(pd.DataFrame(_f(_mx)), {}, {}, RP._styles() if hasattr(RP, "_styles") else {"Normal2": __import__("reportlab.lib.styles", fromlist=["x"]).getSampleStyleSheet()["Normal"]})._bkgrndcmds == [
    ("BACKGROUND", (0, 0), (-1, 0), RP.C_SUBHEAD), ("BACKGROUND", (0, 1), (0, -1), RP.C_GREY)] and "_survey_table(survey_original, {}, {}, styles)" in fuente("core/report.py"))
chk("…con sus pasos de verdad y nada en español", not re.search(r"steps evaluated: -|\[1\.00, -1\.00\]|proporcional|VALIDO|Seccion|cuentan|hacia|OPTIMO", _ta) and re.search(r"Total RL steps evaluated: [1-9]", _ta), (re.findall(r"steps evaluated.{0,20}", _ta), re.findall(r".{30}(?:evaluated: -|\[1\.00, -1\.00\]|proporcional|VALIDO|Seccion|cuentan|hacia|OPTIMO).{20}", _ta)))
_mx9 = [list(x) for x in [[106., 815., 160., 106., 815., 160.]] * 5]
_mx9[1][1] = 81.5
_tt = __import__("time").time()
_cli9, _adm9, _o9, _l9, _p9 = informes(_P, _mx9)
_nd = len(re.findall(r"Solution \d+ of \d+", pdf(_adm9)))
chk("⚠️ SUR-16 · con decenas de soluciones empatadas, el informe detalla 15 y dice cuántas hay", len(_o9["all_solutions"]) > 15 and _nd == 15 and "%d solutions tie: the 15 with the smallest shift" % len(_o9["all_solutions"]) in pdf(_adm9), (len(_o9["all_solutions"]), _nd))
_cx = CA._build_context_block({"limits": _lim, "analysis": {}, "optimizer_result": {"best": {"rl": 26.0, "fb": 5.0, "fb_applied": 25.0, "total_off": 0, "matrix": []}}, "bs_result": {}, "all_params": _p}, _p)
chk("⚠️ SUR-11 · el asistente recibe el sentido ESCRITO («26.0 mm to the LEFT»), no «RL = 26»", "26.0 mm to the LEFT" in _cx and "25.0 mm towards the REAR" in _cx and "RL = 26" not in _cx, _cx[-700:])
_guia = fuente("core/chat_agent.py")
chk("…y su guía define bien el signo y FB_MAX_BACK", "RL positivo = a la IZQUIERDA" in _guia and "FB_MAX_BACK = FS − TSW" not in _guia)
chk("el correo, con la misma cifra que el PDF (−3.25, no −3.2)", "cota(best['rl'], 1, signo=True)" in fuente("core/email_notify.py"))
_tp = L[LA].h["Projects"]
_ip = P.PROJECTS_HEADERS.index
_tp.filas[0][_ip("ParamsJSON")], _tp.filas[0][_ip("MatrixJSON")] = json.dumps(dict(_pe, SOL_RL=99.0, SOL_FB=0.0)), json.dumps(_f(_me))
limpia_caches()
_ct = next(f for f in vars(CT).values() if hasattr(f, "__code__") and f.__module__ == "core.chat_tools" and "sol_perdida" in f.__code__.co_consts)
_sal = _ct({"project_id": "PRJ-0001"}, {"usuario": "ofia", "grupo": "empA", "nombre": "Ofi A", "rol": "administrator", "acciones": []})
chk("⚠️ y el de la oficina dice si la solución guardada ya no sale", "no longer among the best ones" in json.dumps(_sal, default=str), json.dumps(_sal, default=str)[:500])

print()
if fallos:
    print("FALLOS: " + " · ".join(fallos) + "  (%d comprobaciones)" % n)
    sys.exit(1)
print("TODO OK  (%d comprobaciones)" % n)
