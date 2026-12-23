# -*- coding: utf-8 -*-
"""v776 · 8ª de la auditoría del 22/12/2026: las cuatro herramientas, lo que se corta en obra.

HER-03 el rótulo «del plano» mira el campo, y un plano nuevo actualiza lo que puso el viejo. HER-04 (decidido por el usuario: «la
medida que debe quedar») el caso 2 de Rails dice el LARGO del riel de arriba. HER-05 «1,250» es 1250. HER-06 un hueco más estrecho
pide SG y TG. HER-07 la tabla de la plantilla, una por ascensor. HER-08 reabrir un cálculo no mezcla con lo que hubiera. HER-11 el
asistente para donde para la pantalla. HER-12 el PDF, con la obra donde se guarda. HER-13 los decimales. HER-14 los rótulos de los
dibujos. HER-15 sin PDF se dice y se puede guardar.

Sin red ni escrituras: `toolruns.registrar` sustituido."""
import io
import os
import re
import sys

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import pandas as pd                                                           # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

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
    return " ".join(str(getattr(e, "value", "")) for k in ("subheader", "markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k))


_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
_A, _B = ({"ID": "PRJ-1", "Name": "Torre A", "Type": "Installation", "Status": "In progress", "Group": "empA"},
          {"ID": "PRJ-2", "Name": "Torre B", "Type": "Installation", "Status": "In progress", "Group": "empA"})
_G = '''
import streamlit as st
from core import plan_ui, tool_save_ui, toolruns, projects as P, tenant, flash, %(m)s as M
_g = (plan_ui.selector_proyecto, M.tool_pdf, tool_save_ui._proyectos_de, toolruns.is_configured, toolruns.registrar, tenant.quedarse_en, P.get_project)
_pr = st.session_state["proys"]
plan_ui.selector_proyecto = lambda *a, **k: (dict(_pr[0]), dict(st.session_state["plano"]))
tool_save_ui._proyectos_de = lambda *a: [dict(p) for p in _pr]
toolruns.is_configured = lambda: True
tenant.quedarse_en = lambda *a: None
P.get_project = lambda i: next((dict(p) for p in _pr if p["ID"] == i), None)
_docs = st.session_state.setdefault("docs", [])
def _pdf(titulo, **k):
    _docs.append(dict(k, titulo=titulo))
    return None if st.session_state.get("sin_pdf") else ("PDF de " + str(k["meta"].get("Project"))).encode()
M.tool_pdf = _pdf
def _reg(**k):
    st.session_state.setdefault("reg", []).append(k)
    return {"ok": True, "id": "CAL-9", "drive_id": "d" if k.get("pdf") else ""}
toolruns.registrar = _reg
try:
    M.%(f)s()
finally:
    (plan_ui.selector_proyecto, M.tool_pdf, tool_save_ui._proyectos_de, toolruns.is_configured, toolruns.registrar, tenant.quedarse_en, P.get_project) = _g
'''


def herr(m, f, plano, **ss_):
    at_ = AppTest.from_string(_G % {"m": m, "f": f}, default_timeout=180)
    at_.session_state["auth"], at_.session_state["plano"], at_.session_state["proys"] = _AUTH, plano, [_A, _B]
    for k, v in ss_.items():
        at_.session_state[k] = v
    return at_.run()


def num(at_, k):
    return next(x for x in at_.number_input if x.key == k).value


def pon(at_, plano):
    at_.session_state["plano"] = plano
    return at_.run()


# ═══════════════════ A · HER-03 · de dónde salen los campos ═══════════════════
print("\n== A · HER-03 · el rótulo mira el campo ==")
_CASO2 = "Case 2 — last installed (the top one)"
_HERR = [("rail_cut_ui", "render_rail_cut_tab", {"lfkk": 1200.0, "lfgk": 980.0}, {"lfkk": 1150.0, "lfgk": 980.0}, "rc_lfkk", "rc", "LFKK", {}),
         ("buffer_cut_ui", "render_buffer_cut_tab", {"hkp": 420.0}, {"hkp": 400.0}, "bc_hkp", "bc", "HKP", {}),
         ("belting_ui", "render_belting_tab", {"hq": 14045.0, "hgp": 85.0}, {"hq": 14100.0, "hgp": 85.0}, "belt_hq", "belt", "HQ", {}),
         ("belting_ui", "render_belting_tab", {"hq": 14045.0, "hgp": 85.0, "hsg": 1500.0, "hss2": 400.0, "hp": 500.0, "hgp_tol": 30.0},
          {"hq": 14045.0, "hgp": 85.0, "hsg": 1550.0, "hss2": 400.0, "hp": 500.0, "hgp_tol": 30.0}, "belt_hsg", "belt", "HSG", {"belt_caso": "Case II"}),
         ("plumb_ui", "render_plumb_tab", {"params": {"BKS": 1500.0, "TKSW": 900.0, "BS": 1990.0}, "rail_altura": 62.0},
          {"params": {"BKS": 1480.0, "TKSW": 900.0, "BS": 1990.0}, "rail_altura": 62.0}, "plb_bks", "plb", "BKS", {})]
for _m, _f, _p1, _p2, _k, _cl, _sig, _ss in _HERR:
    _q = _m + (" (caso II)" if _ss else "")
    _v1, _v2 = [(x.get("params") or x).get(_sig) or (x.get("params") or x).get(_sig.lower()) for x in (_p1, _p2)]
    at = herr(_m, _f, _p1, **_ss)
    chk("%s · con el campo igual que el plano, en verde y con sus nombres" % _q, not at.exception and num(at, _k) == _v1 and re.search(r"From the project's drawing: [^.]*\b%s\b" % _sig, textos(at)), (at.exception, textos(at)[:400]))
    pon(at, _p2)
    chk("⚠️ HER-03 · %s: el plano de la obra cambió y el campo era el del viejo: se actualiza, y se dice" % _q, num(at, _k) == _v2 and "%s %s → %s" % (_sig, "%g" % _v1, "%g" % _v2) in textos(at).replace(",", ""),
        (num(at, _k), textos(at)[:500]))
    next(x for x in at.number_input if x.key == _k).set_value(_v2 + 77).run()
    chk("⚠️ …tecleado otro, deja de decir que es del plano: dice cuánto dice el plano", "From the project's drawing" not in textos(at)
        and re.search(r"Not the drawing's value: \*\*%s\*\* [\d,.]+ \(the drawing says" % _sig, textos(at)), textos(at)[:500])
    pon(at, _p1)
    chk("…y lo tecleado no lo pisa un plano nuevo", num(at, _k) == _v2 + 77, num(at, _k))
    at.button(key="usa_plano_" + _cl).click().run()
    chk("…«Use the drawing's» lo pone, y vuelve a verde", num(at, _k) == _v1 and "Not the drawing's" not in textos(at) and "From the project's drawing" in textos(at), (num(at, _k), textos(at)[:300]))
_sv = fuente("core/survey_ui.py")
chk("el Survey usa lo mismo (con su obra), y no queda ningún rótulo fijo", "prj=_prj_sv)" in _sv and 'plan_ui.procedencia(_plano_sv,' in _sv
    and not [f for f in ("survey_ui", "rail_cut_ui", "buffer_cut_ui", "belting_ui", "plumb_ui") if re.search(r"check_circle:\][^\n]*(drawing data|come from|comes from)", fuente("core/%s.py" % f))])
chk("reabrir un survey guardado: fuera lo que hubiera, y nada lo puso el plano", re.search(r'_ev\.olvidar\("sv"\)\n\s+_PUI\.olvidar_puesto\("sv"\)\n\s+_ev\.respetar\("sv", pid\)', fuente("core/projects_ui.py")))

# ═══════════════════ B · HER-04/05 · Rails ═══════════════════
print("\n== B · HER-04/05 · Rails, caso 2 ==")
from core import rail_cut as RC, rail_cut_ui as RU                             # noqa: E402
chk("⚠️ HER-05 · «1,250» es 1250, «12,5» es 12.5 y «1.250» es 1.25", [RU._lect(x) for x in ("1,250", "12,5", "1.250", " 1250 ", "1,250.5", "-45", "1,012,250")]
    == [1250.0, 12.5, 1.25, 1250.0, 1250.5, -45.0, 1012250.0], [RU._lect(x) for x in ("1,250", "12,5", "1.250", " 1250 ", "1,250.5", "-45", "1,012,250")])
chk("…lo que no es un número, vacío (no «lo que se pueda»)", [RU._lect(x) for x in ("", "abc", "12 50", "1,25,0", "12mm", "1e3", None)] == [None] * 7, [RU._lect(x) for x in ("", "abc", "12 50", "1,25,0", "12mm", "1e3", None)])
_filas = pd.DataFrame({"": ["RZ", "RO", "RF", "RB"], "Elevador 1": ["1,050", "150", "1540", "0"], "Elevador 2": ["151", "152", "153", "154"]})
at = herr("rail_cut_ui", "render_rail_cut_tab", {"lfkk": 1200.0, "lfgk": 1250.0}, rc_caso=_CASO2, rc_n=2)
_col0 = list(at.session_state["rc_in_df"].columns)
_df = at.session_state["rc_in_df"].copy()
for _c in ("Elevador 1", "Elevador 2"):
    _df[_c] = _filas[_c].tolist()
at.session_state["rc_in_df"] = _df
at.run()
at.button(key="rc_calc2").click().run()
_t = textos(at)
_r = at.session_state["rc_res"]["res"] if "rc_res" in at.session_state else []
chk("con «1,050» de lectura, el largo es 150 (salía 1198,95)", _r and _r[0]["CutRZ"] == 150.0 and _r[0]["CutRO"] == 1050.0 and _r[0]["CutRF"] == -290.0, (_r, _col0, textos(at)[-300:]))
chk("⚠️ HER-04 · la pantalla dice que es el LARGO que debe quedar, no lo que se quita", "length the top rail must have" in _t and "Cut the top rail of each line TO this length" in _t
    and "what must be LEFT" in _t and "The cut (mm) goes on" not in _t and "Result — cuts" not in _t, _t[-900:])
chk("⚠️ …y en negativo, que el penúltimo YA pasa del final (decía que el de arriba se quedaba corto)", "ALREADY passes the design end" in _t and "RF" in _t and "falls SHORT" not in _t, _t[-600:])
_doc = [d for d in at.session_state["docs"] if "Case 2" in d["titulo"]][-1]
_tab = _doc["tablas"][0]
chk("⚠️ el PDF: el título de la tabla, la columna y la nota dicen «length», y lleva la lectura de obra al lado", "Length of the top rail" in _tab[0] and _tab[1][0]["RZ"] == "1050"
    and _tab[1][0]["RZ → length"] == "150.0" and _tab[1][1]["RB"] == "154" and "what must be left, not what to take off" in _doc["notas"][0]
    and any("already passes the design end" in x for x in _doc["notas"]) and not any("Cut" in k for k in _tab[1][0]), (_tab, _doc["notas"]))
_svg = _doc["svgs"][0]
chk("⚠️ el dibujo también", "is cut TO this length" in _svg and "mm = the length the TOP rail must have" in _svg and "the cut (mm) goes on" not in _svg and _svg.count('height="44"') == 8, _svg.count('height="44"'))
chk("…y donde sale negativo no pinta un riel que no existe", _svg.count('fill-opacity="0.85"/>') == 9 and 'fill="#c0392b" font-weight="bold">-290.0' in _svg, _svg.count('fill-opacity="0.85"/>'))
chk("lo guardado dice qué es el número", (at.button(key="save_rc2").click().run() is not None) and at.session_state["reg"][-1]["datos"]["resultados"].get("es") == "largo"
    and "negative length on" in at.session_state["reg"][-1]["resumen"], at.session_state["reg"][-1]["resumen"])
from core import glosario                                                     # noqa: E402
_gl = {k: glosario.GLOSARIO[k] if hasattr(glosario, "GLOSARIO") else None for k in ("CutRZ", "CutRO", "CutRF", "CutRB")}
_gs = fuente("core/glosario.py")
chk("⚠️ el glosario (el (?) y las siglas del PDF)", _gs.count("Length the top R") == 4 and "Cut on the top R" not in _gs and "that top rail falls short" not in _gs)
_ct = fuente("core/chat_tools.py")
chk("⚠️ el asistente: nunca «what to take off»", "each number is the LENGTH the top rail" in _ct and "NEVER what to take off" in _ct and "means that top rail falls short" not in _ct)
from extractors import schindler as SCH                                       # noqa: E402
_pt = SCH.page_texts
try:
    SCH.page_texts = lambda f: [("LFKK = 1,150 LFGK=980,5", "")]
    chk("HER-05 · también en el plano: «LFKK = 1,150» es 1150", RC.extract_lf(None) == {"LFKK": 1150.0, "LFGK": 980.5}, RC.extract_lf(None))
finally:
    SCH.page_texts = _pt

# ═══════════════════ C · HER-06/07 · Plumb line ═══════════════════
print("\n== C · HER-06/07 · Plumb line ==")
_PL = {"params": {"BKS": 1300.0, "TKSW": 900.0, "SF1": 283.0, "SF2": 283.0, "BS": 1990.0}, "rail_altura": 62.0}
at = herr("plumb_ui", "render_plumb_tab", _PL, plb_lt=300.0, plb_n=2)


def bsr(at_, *vals):
    at_.session_state["plb_bsr_df"] = pd.DataFrame({"Elevador": list(at_.session_state["plb_bsr_df"]["Elevador"]), "BSR (mm)": [float(v) for v in vals]})
    at_.run()
    at_.button(key="plb_calc").click().run()
    return "plb_res_multi" in at_.session_state


chk("con el hueco como el plano o más ancho, SG y TG siguen siendo opcionales", bsr(at, 1990, 2010), textos(at)[-400:])
chk("⚠️ HER-06 · más estrecho que el plano, los pide (sin TG daba por bueno uno que no cabe)", not bsr(at, 1990, 1970) and "SG and TG (Fit data: a BSR is smaller than BS)" in textos(at), textos(at)[-400:])
at.session_state["plb_sg"] = 40.0
chk("…con uno solo, pide el otro", not bsr(at, 1990, 1970) and re.search(r"Fill in[^.]*: TG \(Fit data", textos(at)), textos(at)[-400:])
at.session_state["plb_tg"] = 90.0
chk("…y si SG no llega a la mitad de TG, que se mire", not bsr(at, 1990, 1970) and "SG has to be more than half of TG" in textos(at), textos(at)[-400:])
at.session_state["plb_sg"] = 200.0
chk("con los dos bien, calcula", bsr(at, 1990, 1970), textos(at)[-400:])
_doc = [d for d in at.session_state["docs"] if d["titulo"].startswith("Plumb")][-1]
_pl = [(q, f) for q, f in _doc["tablas"] if q.startswith("Template — line positions")]
chk("⚠️ HER-07 · la tabla de la plantilla, UNA POR ASCENSOR y con su nombre (iba solo la del primero, sin decirlo)", [q for q, _f_ in _pl] == ["Template — line positions · Lift 1", "Template — line positions · Lift 2"]
    and _pl[0][1] != _pl[1][1], _pl)
at.number_input(key="plb_n").set_value(1).run()
bsr(at, 1990)
_doc = [d for d in at.session_state["docs"] if d["titulo"].startswith("Plumb")][-1]
chk("…con un solo ascensor, sin nombre de más", [q for q, _f_ in _doc["tablas"] if q.startswith("Template")] == ["Template — line positions"], [q for q, _f_ in _doc["tablas"]])

# ═══════════════════ D · HER-08 · reabrir un cálculo ═══════════════════
print("\n== D · HER-08 · reabrir ==")
at = herr("belting_ui", "render_belting_tab", {"hq": 50000.0, "hgp": 70.0}, belt_caso="Case II", belt_ns=3, belt_hgpr_0=111.0, belt_hgpr_1=222.0, belt_hgpr_2=333.0, belt_hsg=1400.0)
at.session_state["_restaurar_tool"] = {"herramienta": "belting", "id": "CAL-1", "obra": "PRJ-1", "valores": {"belt_hq": 14045.0, "belt_hgp": 85.0, "belt_ns": 1, "belt_hgpr_0": 95.0}}
_PEND = re.search(r'^_PENDIENTE = "(\w+)"', fuente("core/tool_save_ui.py"), re.M).group(1)
at.session_state[_PEND] = at.session_state["_restaurar_tool"]
at.run()
_ss = at.session_state
chk("⚠️ un belting de antes de v738 se abre en el caso I (con el II en pantalla no se veía nada suyo)", _ss["belt_caso"] == "Case I" and num(at, "belt_hq") == 14045.0 and num(at, "belt_hgpr_0") == 95.0 and not at.exception,
    (_ss["belt_caso"], at.exception))
chk("…y dice que esas cotas no son las del plano de la obra", re.search(r"Not the drawing's value: \*\*HQ\*\* 14,?045 \(the drawing says 50,?000\)", textos(at)), textos(at)[:500])
chk("⚠️ HER-08 · lo que el cálculo no trae no se queda de la otra obra (el foso HSG del caso II)", _ss["belt_hsg"] == 0.0, _ss["belt_hsg"])
at.number_input(key="belt_ns").set_value(3).run()
chk("⚠️ …al subir a 3 ascensores, los otros nacen SIN medir (salían los de la otra obra)", (num(at, "belt_hgpr_1"), num(at, "belt_hgpr_2")) == (0.0, 0.0), (num(at, "belt_hgpr_1"), num(at, "belt_hgpr_2")))
pon(at, {"hq": 51000.0, "hgp": 70.0})
chk("…y un plano nuevo no pisa lo reabierto", num(at, "belt_hq") == 14045.0, num(at, "belt_hq"))
at = herr("belting_ui", "render_belting_tab", {"hq": 50000.0, "hgp": 70.0})
at.session_state[_PEND] = {"herramienta": "belting", "id": "CAL-2", "obra": "PRJ-1", "valores": {"belt_hq": 50000.0, "belt_hgp": 70.0, "belt_ns": 1, "belt_hgpr_0": 95.0}}
at.run()
pon(at, {"hq": 51000.0, "hgp": 70.0})
chk("⚠️ …ni siquiera si valía lo que decía el plano de entonces: es el cálculo que se guardó, y el rótulo lo dice", num(at, "belt_hq") == 50000.0 and "Not the drawing's value" in textos(at), (num(at, "belt_hq"), textos(at)[:300]))

# ═══════════════════ E · HER-12/15 · guardar ═══════════════════
print("\n== E · HER-12/15 · guardar en otra obra, y sin PDF ==")
at = herr("buffer_cut_ui", "render_buffer_cut_tab", {"hkp": 420.0})
at.session_state["bc_df"] = at.session_state["bc_df"].assign(**{c: 400.0 for c in at.session_state["bc_df"].columns if "HKPR" in c})
at.run()
next(b for b in at.button if str(b.key).startswith("bc_calc")).click().run()
_sel = next(x for x in at.selectbox if x.key == "prj_bc")
_sel.set_value("Torre B (PRJ-2)").run()
at.button(key="save_bc").click().run()
_reg = at.session_state["reg"][-1] if "reg" in at.session_state else {}
chk("⚠️ HER-12 · guardado en la Torre B, el PDF y su nombre son de la Torre B (decía «Project: Torre A»)", _reg.get("pid") == "PRJ-2" and _reg.get("pdf") == b"PDF de Torre B" and "Torre_B" in _reg.get("filename", "")
    and "Torre_A" not in _reg.get("filename", ""), {k: _reg.get(k) for k in ("pid", "pdf", "filename")})
_dw = [d for d in at.session_state["docs"]]
chk("…y el dibujo de dentro, también", any("Torre B" in x and "Torre A" not in x for d in _dw if d["meta"]["Project"] == "Torre B" for x in d["svgs"]), [d["meta"]["Project"] for d in _dw])
chk("las cinco lo rehacen", all(fuente("core/%s.py" % f).count("rehacer=_hacer") == q for f, q in (("rail_cut_ui", 2), ("buffer_cut_ui", 1), ("belting_ui", 2), ("plumb_ui", 1))))
at = herr("buffer_cut_ui", "render_buffer_cut_tab", {"hkp": 420.0}, sin_pdf=True)
at.session_state["bc_df"] = at.session_state["bc_df"].assign(**{c: 400.0 for c in at.session_state["bc_df"].columns if "HKPR" in c})
at.run()
next(b for b in at.button if str(b.key).startswith("bc_calc")).click().run()
chk("⚠️ HER-15 · sin PDF lo dice (desaparecían «Download» y «Save» sin una palabra)", "The PDF could not be made" in textos(at) and any(b.key == "save_bc" for b in at.button), textos(at)[-300:])
at.button(key="save_bc").click().run()
_reg = at.session_state["reg"][-1]
chk("…y se guarda igual, sin inventar un archivo ni culpar a Drive", _reg["pid"] == "PRJ-1" and not _reg["pdf"] and _reg["filename"] == "" and "Saved as" in textos(at) and "was not filed in Drive" not in textos(at), (_reg["filename"], textos(at)[-300:]))
import logging                                                                # noqa: E402
from core import tool_pdf as TP                                               # noqa: E402
_log = []


class _H(logging.Handler):
    def emit(self, r):
        _log.append(r.getMessage())


_h = _H()
logging.getLogger("core.tool_pdf").addHandler(_h)
_b = TP.SimpleDocTemplate.build
try:
    def _rota(*a, **k):
        raise ValueError("no cabe")
    TP.SimpleDocTemplate.build = _rota
    _x = TP.tool_pdf("Buffer cutting", meta={"Project": "A"}, svgs=[], tablas=[], notas=[])
finally:
    TP.SimpleDocTemplate.build = _b
    logging.getLogger("core.tool_pdf").removeHandler(_h)
chk("…y el motivo queda en el registro", _x is None and any("Buffer cutting" in x and "no cabe" in x for x in _log), _log)

# ═══════════════════ F · HER-11/13 · el asistente y los decimales ═══════════════════
print("\n== F · HER-11/13 · el asistente ==")
from core import belting as BL, chat_tools as CT, donde_se_mide as DM, plan_data as PD   # noqa: E402
_en = {"hsg_mm": 1500, "hss2_mm": 400, "hp_mm": 500, "hgp_mm": 85, "hgp_tolerance_mm": 90, "hq_mm": 45000, "lifts": [{"position": "level"}]}
_r = CT._belting_caso2(_en, {})
chk("⚠️ HER-11 · una tolerancia mayor que el HGP: no calcula, como la pantalla (daba 368)", _r["calculated"] is False and any("smaller than the HGP" in x for x in _r["missing"]), _r)
_r = CT._belting_caso2(dict(_en, hgp_tolerance_mm=30, hsg_mm=950), {})
chk("⚠️ …un DTFFLCWS de 0 o menos lleva su aviso (salía como una cota más)", _r["calculated"] and _r["per_lift"][0]["DTFFLCWS_mm"] <= 0 and "ABOVE the top FFL" in _r.get("warning", ""), _r)
_r = CT._belting_caso2(dict(_en, hgp_tolerance_mm=30), {})
chk("…y uno bueno, no", _r["calculated"] and _r["per_lift"][0]["DTFFLCWS_mm"] > 0 and "warning" not in _r, _r)
chk("la pantalla y el asistente, con la MISMA regla", "BL.tolerancia_mal(hgp2, tol)" in fuente("core/belting_ui.py") and "BL.por_encima(r)" in fuente("core/belting_ui.py")
    and [BL.tolerancia_mal(85, x) for x in (0, 30, 85, 90, None)] == [False, False, True, True, False])
chk("⚠️ HER-13 · 1985.25 no es «1985.2», ni 88.9 es 89", [DM._n(x) for x in (1840, 1840.5, 1985.25, 88.9)] == ["1840", "1840.5", "1985.25", "88.9"], [DM._n(x) for x in (1840, 1840.5, 1985.25, 88.9)])
_its = [str(v) for h in PD.por_herramienta({"rail": "T89/B", "rail_altura": 88.9, "params": {"BKS": 1500.0}}) for _e, v in h["items"]]
chk("…el riel del plano, tampoco", "T89/B · RAIL 88.9" in _its and "88.9" in _its, _its)
_s = _ct[_ct.index("between_plumbs_dbp_mm") - 700:_ct.index("between_plumbs_dbp_mm") + 400]
chk("…ni el replanteo del asistente (di, DBP, dd, a la centésima: 23,25 salía 23,2)", _s.count(", 2)") >= 4 and ", 1)" not in _s and "BSR %.1f" not in _ct, _s)

# ═══════════════════ G · HER-14 · los dibujos ═══════════════════
print("\n== G · HER-14 · nada se cruza ==")
import svg_choques                                                            # noqa: E402
chk("la sonda ve lo que hay que ver", svg_choques.validar() == [], svg_choques.validar())
_mal = []
for _n in (1, 2, 3, 4, 6, 8):
    for _sg in (1, -1):
        for _nom in (None, ["Lift 1B.%d (West)" % (i + 1) for i in range(_n)]):
            _s = BL.belting_svg([{"elevador": i + 1, "dsts": _sg * (20.5 + 7 * i), "hgpr": 270.5 + i} for i in range(_n)], proyecto="Bondi Junction Tower Stage 3 — Lift 1 North Core", nombres=_nom)
            _mal += [("caso I", _n, _sg, c) for c in svg_choques.choques(_s)]
    for _pos in BL.POSICIONES:
        _s = BL.caso2_svg(BL.compute_caso2(1500, 400, 500, 250, 30, 70, [(_pos, 12.5)] * _n), 1500, 400, 500, 250, 45000, proyecto="Bondi Junction Tower — Lift 1", e_tope=60, nombres=None)
        _mal += [("caso II", _n, _pos, c) for c in svg_choques.choques(_s)]
    _s = RC.rail_cut_svg({"elevadores": RC.compute_case2(1200, 1250, [{"RZ": 150, "RO": 148.25, "RF": 1540, "RB": 0}] * _n, "encima")}, caso=2, proyecto="Bondi Junction Tower — Lift 1", nombres=None)
    _mal += [("Rails 2", _n, c) for c in svg_choques.choques(_s)]
chk("⚠️ belting (los dos casos) y Rails caso 2, de 1 a 8 ascensores: ningún rótulo pisa nada («FFL top floor» lo cruzaba una cota; «CW striker» lo tapaba el cuadro)", _mal == [], _mal[:4])
_s = BL.caso2_svg(BL.compute_caso2(1500, 400, 500, 250, 30, 70, [("Above", 12.5)] * 4), 1500, 400, 500, 250, 45000, proyecto="X", e_tope=60, nombres=None)
chk("…con 4, caben 2 y dice dónde están los demás", "+2 more — see the table" in _s and _s.count("car sill 12.5 above") == 2, re.findall(r"\+\d more[^<]*", _s))

print("\n=== %d comprobaciones, %d fallos ===" % (n, len(fallos)))
for f in fallos:
    print("  · " + f)
sys.exit(1 if fallos else 0)
