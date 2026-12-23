# -*- coding: utf-8 -*-
"""v738 · BELTING CASE II: el contrapeso ARRIBA y la cabina ABAJO (spec del usuario del 08/12/2026, «Belting Case II —
CW striker distance»; la maqueta en `C:\\CopeX\\diseno\\belting_caso2`; «Dale con los 3»).

    DTFFLCWS = [HSG − (HSS2 + HP)] − [E + HGP] ± DCSFFLP        (por ascensor)

Decidido: (1) un selector «Case I / Case II» DENTRO de Belting, con el mismo PDF y «guardar en la obra»; (2) los datos del
plano, comunes, y lo medido (posición del sill + DCSFFLP) por ascensor, lo PRIMERO; (3) la tabla de E solo en el caso II;
(4) HQ > 150 m → aviso y E a mano; (5) el asistente también lo calcula. Y de la maqueta: el dibujo con ancho mínimo de
540 px en una caja que se desplaza (en el móvil la letra quedaba en ~5 px) y la tabla en 4 columnas.

Los lectores del plano (HSG, HSS2, HP, la tolerancia del HGP, el HQ en metros) se escribieron sobre 7 planos Schindler
del PC; aquí se prueban con textos INVENTADOS en esas formas (el repositorio es público: nada de un plano real).

Y lo visto al hacerlo: el caso va ENCIMA del selector de obra, y elegir obra OLVIDA las entradas → asignar el caso ya
pintado tumbaba la pantalla (`estado_vivo.NO_OLVIDAR`; lo prueba verif_v540 con la sonda validada).
"""
import ast
import io
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"}
from streamlit.testing.v1 import AppTest                         # noqa: E402

from core import belting as BL, estado_vivo as EV, plan_data as PD, chat_tools as CT, chat_agent as CA   # noqa: E402
from extractors import schindler as S                            # noqa: E402

fallos, n_ok = [], 0


def chk(q, cond, det=""):
    global n_ok
    if cond:
        n_ok += 1
        print("   ok   " + q)
    else:
        fallos.append(q)
        print("   FALLO " + q + (("  -> " + str(det)) if det != "" else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel.replace("/", os.sep)), encoding="utf-8").read()


# ═════════════════════════════════════════════════════════════════
sec("1. La cuenta (el ejemplo del spec: HSG 2300, HSS2 400, HP 1125, HGP 250 −30/0, HQ 101.325 m)")
_e, _tope = BL.elongacion(101325)
chk("E = 115 mm (HQ 101.325 m cae en ≤ 120 m)", (_e, _tope) == (115.0, 120), (_e, _tope))
R = BL.compute_caso2(2300, 400, 1125, 250, 30, _e, [("Above", 12), ("Level", 5), ("Below", 8)])
chk("buffer 1525 · B 775 · A 410 · con el HGP en su mínimo (220) 440",
    (R["buf"], R["b"], R["a"], R["a_tol"]) == (1525.0, 775.0, 410.0, 440.0), R)
_f = {x["elevador"]: (x["dtf"], x["dtf_tol"], x["dcs"]) for x in R["filas"]}
chk("Lift 1, el sill 12 ENCIMA: 422.0 (452.0)", _f.get(1) == (422.0, 452.0, 12.0), _f.get(1))
chk("⚠️ Lift 2 A NIVEL: 410.0 aunque la casilla traiga 5 (a nivel es 0)", _f.get(2) == (410.0, 440.0, 0.0), _f.get(2))
chk("Lift 3, 8 DEBAJO: 402.0 (se resta)", _f.get(3) == (402.0, 432.0, 8.0), _f.get(3))
chk("sin tolerancia, A y «con tolerancia» son el mismo", BL.compute_caso2(2300, 400, 1125, 250, 0, 115, [("Level", 0)])
    ["a_tol"] == 410.0)
chk("un DCSFFLP negativo cuenta como su medida (el signo lo pone la posición)",
    BL.compute_caso2(2300, 400, 1125, 250, 0, 115, [("Below", -8)])["filas"][0]["dtf"] == 402.0)

sec("2. La tabla de E (Schindler, STM installation, preparation), con HQ en METROS")
_bordes = {30000: 45.0, 30001: 70.0, 60000: 70.0, 60001: 95.0, 90000: 95.0, 120000: 115.0, 120001: 140.0,
           150000: 140.0, 1: 45.0}
_mal = {h: BL.elongacion(h)[0] for h, e in _bordes.items() if BL.elongacion(h)[0] != e}
chk("los bordes de cada tramo (≤ 30 → 45 · ≤ 60 → 70 · ≤ 90 → 95 · ≤ 120 → 115 · ≤ 150 → 140)", not _mal, _mal)
chk("⚠️ pasados 150 m, sin E (va a mano: decidido)", BL.elongacion(150001) == (None, None))
chk("sin HQ, o HQ 0 o negativo o texto, sin E", all(BL.elongacion(x) == (None, None) for x in (None, 0, -5, "x")))
chk("el tope de la tabla es 150 m", BL.HQ_MAX_TABLA_M == 150)
chk("las medidas: «410» entera, «410.5» con su medio milímetro", (BL.mm_txt(410.0), BL.mm_txt(410.5)) == ("410", "410.5"))

sec("3. El dibujo")
_svg = BL.caso2_svg(R, 2300, 400, 1125, 250, 101325, proyecto="C2 — Example <tower> & co", e_tope=120)
try:
    _x = ET.fromstring(_svg)
    _txt = " ".join("".join(t.itertext()) for t in _x.iter() if t.tag.endswith("text"))
    chk("es XML válido con un nombre con «<», «>» y «&» (escapado)", True)
except ET.ParseError as e:
    _txt = ""
    chk("es XML válido con un nombre con «<», «>» y «&» (escapado)", False, e)
chk("sin <marker> ni <defs> (svglib, como el caso I)", "<marker" not in _svg and "<defs" not in _svg)
chk("viewBox de 540 de ancho (el ancho mínimo de la caja en el móvil sale de aquí)",
    re.search(r'viewBox="0 0 540 ', _svg) is not None and "_DIBUJO_MIN_PX = 540" in fuente("core/belting_ui.py"))
for _q in ("Set the CW striker at:", "Lift 1: 422.0 mm", "car sill 12 above", "Lift 2: 410.0 mm", "car sill level",
           "Lift 3: 402.0 mm", "car sill 8 below", "A 410", "B 775", "HSS2 400", "HP 1125", "DTFFLCWS", "410 ± DCSFFLP",
           # ⚠️ v763 · Al día con su razón: HQ en metros con sus 3 decimales, como la pantalla («101.325 m»; con
           # «101.3» un HQ de 120.04 m se leía «120.0 m ≤ 120 m»)
           "(HGP −30: 440)", "E = 115 mm (HQ 101.325 m ≤ 120 m)", "with HGP −30: 440 ± DCSFFLP"):
    chk("el dibujo dice «%s»" % _q, _q in _txt, _txt[:160])
_r6 = BL.compute_caso2(2300, 400, 1125, 250, 0, 140, [("Level", 0)] * 6)
_t6 = " ".join("".join(t.itertext()) for t in ET.fromstring(BL.caso2_svg(_r6, 2300, 400, 1125, 250, 160000)).iter())
# v776 · CADUCADO (HER-14): con 4 líneas el cuadro tapaba «CW striker»: caben 3 (2 ascensores y el «+N»)
chk("con 6 ascensores: 2 en el cuadro y «+4 more — see the table» (no pisa el corte del recorrido ni «CW striker»)",
    "Lift 2:" in _t6 and "Lift 3:" not in _t6 and "+4 more — see the table" in _t6, _t6[:200])
# ⚠️ v763 · Al día con su razón: HQ en metros con 3 decimales, como ya lo dice la pantalla (`belting_ui`, «.3f»)
chk("sin tolerancia no hay línea «HGP −…»; E a mano (sin tramo) lo dice", "HGP −" not in _t6
    and "by hand: HQ 160.000 m, over the 150 m of the table" in _t6, _t6[-200:])
_raro = BL.compute_caso2(50, 400, 1125, 250, 0, 45, [("Level", 0)])           # datos que no cuadran
_ys = [float(v) for v in re.findall(r'\by[12]?="(-?\d+(?:\.\d+)?)"', BL.caso2_svg(_raro, 50, 400, 1125, 250, 5000))]
chk("con datos que no cuadran (foso de 50) el dibujo no se sale de su caja", _ys and min(_ys) >= 0 and max(_ys) <= 500,
    (min(_ys), max(_ys)) if _ys else None)

# ═════════════════════════════════════════════════════════════════
sec("4. Los lectores del plano (textos INVENTADOS en las formas medidas en 7 planos)")
chk("HQ: «HQ= 18940»", S.hq_de_texto("X HQ= 18940 Y") == 18940.0)
chk("HQ en metros de la hoja de datos: «18.940  m 1.00 m/s» → 18940", S.hq_de_texto("Travel 18.940  m 1.00 m/s") == 18940.0)
chk("…y con coma de miles: «101,325 m 1.75 m/s» → 101325", S.hq_de_texto("101,325 m 1.75 m/s") == 101325.0)
chk("…y sin ninguno, nada", S.hq_de_texto("nothing here 12 m") is None)
chk("HGP con su tolerancia, el 2º de la fila «HKP/HGP [mm] 70 -5/0 85 -20/0» → (85, 20)",
    S.hgp_de_fila("G G HKP/HGP [mm] 70 -5/0 85 -20/0") == (85.0, 20.0))
chk("…«250 −30/0» con el menos tipográfico → (250, 30)", S.hgp_de_fila("HKP/HGP 70 -5/0 250 −30/0") == (250.0, 30.0))
chk("⚠️ sin tolerancia «HKP/HGP 70 85» → (85, None) (un S5500: salía None)", S.hgp_de_fila("G G HKP/HGP 70 85") == (85.0, None))
chk("…la fila vacía → (None, None)", S.hgp_de_fila("HKP/HGP [mm]") == (None, None))
_tab = "Pit section\nCar buffer\n85 -20/0\n72 / 72\n8\n167\nCounterweight buffer\nAB 1\n80 80"
chk("la tabla de buffers: entre «Car buffer» y «Counterweight buffer» → (85, 20)", S.hgp_de_tabla(_tab) == (85.0, 20.0))
chk("⚠️ …y sin tolerancia («85» solo) → (85, None)",
    S.hgp_de_tabla("Car buffer\n85\n72 / 72\n8\n390\nCounterweight buffer") == (85.0, None))
chk("…sin la tabla → (None, None)", S.hgp_de_tabla("Car buffer only") == (None, None))
chk("HP: «HP= 80»", S.hp_de_tabla("HPE 8 HP= 80", "") == 80.0)
chk("⚠️ HP de «(HP) [mm] 80  80 … HSG=1817»: el 80, no el HSG de al lado",
    S.hp_de_tabla("(HP) [mm] 80  80 Fully extended Overall Height HSG=1817", "") == 80.0)
chk("HP de «(HP) 80  80» (sin [mm])", S.hp_de_tabla("Main (HP) 80  80", "") == 80.0)
chk("HP en el texto plano tras «Counterweight buffer»: «80 80» → 80", S.hp_de_tabla("", _tab) == 80.0)
chk("…pegados con mitades iguales «575575» → 575",
    S.hp_de_tabla("", "Counterweight buffer\nAB 1\n575575") == 575.0)
chk("⚠️ …pegados con mitades DISTINTAS no se adivina (va a mano)", S.hp_de_tabla("", "Counterweight buffer\n5758") is None)

_PAGS = [("SL9 Example tower\nHSG= 2300 HPE 8 8\nHSS1/2 1047 400\nG G HKP/HGP [mm] 70 -5/0 250 −30/0\n"
          "(HP) [mm] 1125  1125\nHSS2=400 3251",
          "Example tower\n101,325  m 1.75 m/s\nCar buffer\n250 −30/0\n72 / 72\nCounterweight buffer")]
_pt_real = S.page_texts
S.page_texts = lambda f: _PAGS
try:
    _ex = S.extract_belting(io.BytesIO(b""))
    S.page_texts = lambda f: [("Lift X\nHGP=85\nG G HKP/HGP 70 85\nHSG= 1600 HPE 8 8\nHP= 80\nHSS2=390 1",
                               "Car buffer\n85\n72 / 72\nCounterweight buffer")]
    _ex2 = S.extract_belting(io.BytesIO(b""))
    _hk2 = S.extract_hkp(io.BytesIO(b""))
finally:
    S.page_texts = _pt_real
chk("extract_belting entero (HQ en metros, HGP con tolerancia, HSG, HSS2, HP de la fila)",
    _ex == {"HQ": 101325.0, "HGP": 250.0, "HGP_TOL": 30.0, "HSG": 2300.0, "HSS2": 400.0, "HP": 1125.0}, _ex)
chk("⚠️ …un plano sin tolerancias (HQ que no está → None, HGP 85 sin tolerancia)",
    _ex2 == {"HQ": None, "HGP": 85.0, "HGP_TOL": None, "HSG": 1600.0, "HSS2": 390.0, "HP": 80.0}, _ex2)
chk("⚠️ …y el HKP de Buffers en esa fila sin tolerancia (salía None)", _hk2 == {"HKP": 70.0}, _hk2)

sec("5. El plano guardado en la obra lo trae (y no está «a medias» si falta)")
import extractors.schindler as XS                                # noqa: E402
from core import rail_cut as RCUT                                # noqa: E402
_orig = {k: getattr(XS, k) for k in ("extract_from_pdf", "extract_number_of_stops", "extract_car_guide_rail",
                                      "extract_belting", "extract_hkp", "extract_product_line")}
_orig_lf = RCUT.extract_lf
try:
    XS.extract_from_pdf = lambda f: {k: 1.0 for k in XS.PARAMS}
    XS.extract_number_of_stops = lambda f: 4
    XS.extract_car_guide_rail = lambda f: None
    XS.extract_product_line = lambda f: None
    XS.extract_hkp = lambda f: {"HKP": 70.0}
    RCUT.extract_lf = lambda f: {"LFKK": 1.0, "LFGK": 2.0}
    XS.extract_belting = lambda f: {"HQ": 101325.0, "HGP": 250.0, "HGP_TOL": 30.0, "HSG": 2300.0, "HSS2": 400.0,
                                    "HP": 1125.0}
    _o = PD.extraer_todo(io.BytesIO(b""))
    XS.extract_belting = lambda f: {"HQ": 101325.0, "HGP": 250.0, "HGP_TOL": None, "HSG": None, "HSS2": None, "HP": None}
    _o2 = PD.extraer_todo(io.BytesIO(b""))
finally:
    for k, v in _orig.items():
        setattr(XS, k, v)
    RCUT.extract_lf = _orig_lf
chk("extraer_todo guarda hgp_tol, hsg, hss2 y hp",
    (_o["hgp_tol"], _o["hsg"], _o["hss2"], _o["hp"]) == (30.0, 2300.0, 400.0, 1125.0), _o)
chk("⚠️ sin ellos el plano NO queda más «a medias» que con ellos (solo los pide el caso II)",
    bool(_o) and _o2["faltan"] == _o["faltan"] and PD.calidad(_o2) == PD.calidad(_o)
    and not [x for x in _o2["faltan"] if x in ("HSG", "HSS2", "HP", "HGP_TOL")], (_o["faltan"], _o2["faltan"]))
_ph = {x["tool"]: dict(x["items"]) for x in PD.por_herramienta(_o)}
# ⚠️ v753 · CADUCADO: Belting también lista los ascensores del plano («Lifts», tracker #36/#40); este no los nombra.
chk("lo que el plano da al Belting: HQ, HGP, HSG, HSS2 y HP (y «Lifts» vacío: no los nombra)", _ph.get("Belting") ==
    {"HQ": 101325, "HGP": 250, "HSG": 2300, "HSS2": 400, "HP": 1125, "Lifts": None}, _ph.get("Belting"))
chk("…y el uso de cada dato lo dice (`USA`)", all(PD.USA.get(k) == "Belting (case II)" for k in ("hgp_tol", "hsg", "hss2", "hp")))

# ═════════════════════════════════════════════════════════════════
sec("6. Sus entradas sobreviven, se olvidan con la obra y se guardan con el cálculo (`estado_vivo`)")
_h = EV.HERRAMIENTAS["belt"]
chk("las claves del caso II, en la lista cerrada",
    {"belt_caso", "belt_hsg", "belt_hss2", "belt_hp", "belt_hgptol", "belt_e"} <= set(_h["claves"]), _h)
chk("…y por prefijo, la posición y el DCSFFLP de cada ascensor", {"belt_pos_", "belt_dcs_"} <= set(_h["prefijos"]))
chk("valores por defecto: el caso I, ceros, y la posición SIN elegir",
    EV._defecto("belt_caso") == "Case I" and EV._defecto("belt_hsg") == 0.0 and EV._defecto("belt_dcs_4") == 0.0
    and EV._defecto("belt_pos_4") is None)
# v752 · CADUCADO por D2: Buffers también elige (el buffer y su tipo) antes que la obra; el caso del Belting sigue
chk("⚠️ el caso no se olvida al cambiar de obra (va encima del selector)", "belt_caso" in EV.NO_OLVIDAR)
chk("…y el botón de calcular NO es una entrada (reabrir lo asignaría y tumbaría la pantalla, v534)",
    not EV.es_entrada("belt_calc2") and EV.es_entrada("belt_pos_0") and EV.es_entrada("belt_caso"))

# ═════════════════════════════════════════════════════════════════
sec("7. La pantalla (AppTest, con el selector de obra y el guardado sustituidos)")
G = r'''
import streamlit as st
import importlib
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import plan_ui, plan_store, flash, incrustar, toolruns, projects as P
plan_ui = importlib.reload(plan_ui)
from core import belting_ui, tool_save_ui
import extractors.schindler as XS
_SVG = st.session_state.setdefault("_SVG", [])
incrustar.dibujo = lambda html, *a, **k: _SVG.append(html)
_PRJ = {"ID": "PRJ-1", "Name": "C2 — Example tower", "Type": "Installation", "Status": "In progress", "Group": "cliente1"}
# v752 · CADUCADO por `usa=`: el selector recibe lo que usa cada herramienta (la cabecera solo dice lo suyo)
plan_ui.selector_proyecto = lambda key, ayuda="", usa=None: (_PRJ, st.session_state.get("_PLANO", {}))
P.list_projects = lambda *a, **k: [_PRJ]
toolruns.is_configured = lambda: True
def _reg(**k):
    st.session_state.setdefault("_REG", []).append(k)
    return {"ok": True, "id": "CAL-9", "drive_id": "x"}
toolruns.registrar = _reg
class _Pdf:
    def __init__(self, n):
        self.name = n
plan_store.selector = lambda label, key, ayuda="": (_Pdf(st.session_state["_PDF"])
                                                    if st.session_state.get("_PDF") else None)
XS.extract_belting = lambda f: st.session_state.get("_EX", {})
def _pdf(titulo, **k):
    st.session_state["_PDFT"] = (titulo, k)
    return b"%PDF-1.4 prueba"
belting_ui.tool_pdf = _pdf
flash.mostrar()
belting_ui.render_belting_tab()
'''
_PLANO = {"hq": 101325, "hgp": 250, "hgp_tol": 30, "hsg": 2300, "hss2": 400, "hp": 1125}


def _btn(a, k):
    return next((b for b in a.button if b.key == k), None)


def _txt(lst):
    return " | ".join(str(x.value) for x in lst)


def _ss(a, k, defecto=None):
    return a.session_state[k] if k in a.session_state else defecto


at = AppTest.from_string(G, default_timeout=300)
at.session_state["_PLANO"] = dict(_PLANO)
at.run()
chk("sin excepción, y por defecto el caso I de siempre", not at.exception and at.button_group(key="belt_caso").value
    == "Case I" and _btn(at, "belt_calc") is not None and _btn(at, "belt_calc2") is None, [e.value for e in at.exception][:1])
_bg = at.button_group(key="belt_caso")
chk("el selector, arriba: «Case I · car on top» / «Case II · CW on top»",
    list(_bg.options) == ["Case I · car on top", "Case II · CW on top"], list(_bg.options))
_bg.set_value("Case II").run()
_md = [str(m.value) for m in at.markdown]
chk("caso II: su título", any("Belting — counterweight position for installing the STMs" in m for m in _md), _md[:2])
_i1 = next((i for i, m in enumerate(_md) if "1 · Measure first" in m), None)
_i2 = next((i for i, m in enumerate(_md) if "2 · Data" in m), None)
chk("⚠️ lo medido, LO PRIMERO (decisión 2): «1 · Measure first» antes de «2 · Data»",
    _i1 is not None and _i2 is not None and _i1 < _i2, (_i1, _i2))
# ⚠️ v776 · CADUCADO a propósito (HER-03 de la auditoría): el rótulo era un texto fijo que no miraba el campo; ahora nombra los que COINCIDEN
# con el plano. Lo afirmado no cambia: sale con el plano puesto y sigue en la pasada siguiente.
chk("el plano lo dice con lo del caso II («From the project's drawing: HQ, HGP, HSG, HSS2, HP…»)",
    "From the project's drawing: HQ, HGP, HSG, HSS2, HP, HGP −." in _txt(at.caption), _txt(at.caption)[:300])
chk("los datos del plano, puestos (HSG 2300, HSS2 400, HP 1125, HGP 250, −30, HQ 101325)",
    [at.number_input(key=k).value for k in ("belt_hsg", "belt_hss2", "belt_hp", "belt_hgp", "belt_hgptol", "belt_hq")]
    == [2300.0, 400.0, 1125.0, 250.0, 30.0, 101325.0])
chk("E a la vista: «E — STM elongation: 115 mm» con su tramo «≤ 120 m» marcado en AZUL (no en rojo)",
    any("E — STM elongation: 115 mm" in m and "≤ 120 m" in m and "#2e6da4" in m and "#c0392b" not in m for m in _md))
chk("la posición del sill nace SIN elegir", at.button_group(key="belt_pos_0").value is None)
at.number_input(key="belt_ns").set_value(2).run()
_btn(at, "belt_calc2").click()
at.run()
chk("⚠️ sin la posición del sill no calcula, y dice de qué ascensores",
    "where the car sill is on lift 1, 2" in _txt(at.warning) and "belt_res2" not in at.session_state, _txt(at.warning))
at.button_group(key="belt_pos_0").set_value("Above").run()
at.button_group(key="belt_pos_1").set_value("Level").run()
chk("a nivel, el DCSFFLP se apaga", at.number_input(key="belt_dcs_1").disabled
    and not at.number_input(key="belt_dcs_0").disabled)
_btn(at, "belt_calc2").click()
at.run()
chk("⚠️ ENCIMA sin el DCSFFLP medido no calcula", "the DCSFFLP measured on lift 1" in _txt(at.warning)
    and "belt_res2" not in at.session_state, _txt(at.warning))
at.number_input(key="belt_dcs_0").set_value(12.0).run()
_btn(at, "belt_calc2").click()
at.run()
_r = (_ss(at, "belt_res2") or {}).get("r") or {}
chk("calcula: A 410, Lift 1 → 422.0, Lift 2 → 410.0", _r.get("a") == 410.0
    and [x["dtf"] for x in _r.get("filas", [])] == [422.0, 410.0], _r)
_k = [b.label for b in at.button if str(b.key).startswith("cpxkpi_belt2_")]
chk("tres cifras ACTIVAS de tres líneas (la cifra grande, trampa 49)",
    _k == ["Buffer total\n\n1525 mm\n\nHSS2 + HP", "B · pit FFL → CW buffer\n\n775 mm\n\nHSG − (HSS2 + HP)",
           "A · before DCSFFLP\n\n410 mm\n\nHGP −30: 440 mm"], _k)
_df = at.dataframe[0].value if at.dataframe else None
chk("⚠️ la tabla en CUATRO columnas: Lift · Car sill · DTFFLCWS · With HGP −30",
    _df is not None and list(_df.columns) == ["Lift", "Car sill", "DTFFLCWS (mm)", "With HGP −30 (mm)"]
    # ⚠️ v763 · Al día con su razón: las cifras son el TEXTO de `cota(v, 1)` (A4: la centésima que tengan)
    and _df.to_dict("records")[0] == {"Lift": 1, "Car sill": "12 above", "DTFFLCWS (mm)": "422.0",
                                      "With HGP −30 (mm)": "452.0"}, None if _df is None else _df.to_dict("records"))
chk("la cuenta con los números y de dónde sale la E",
    "DTFFLCWS = [2300 − (400 + 1125)] − [115 + 250] ± DCSFFLP = 410 ± DCSFFLP mm" in _txt(at.caption)
    and "E = 115 mm: HQ 101.325 m ≤ 120 m in Schindler's table" in _txt(at.caption), _txt(at.caption)[-400:])
_h = (_ss(at, "_SVG") or [""])[-1]
chk("⚠️ el dibujo en una caja que se desplaza de lado, con ancho mínimo de 540 px (en el móvil la letra quedaba en ~5 px)",
    "overflow-x:auto" in _h and "min-width:540px" in _h and "<svg" in _h and "Lift 1: <tspan" in _h, _h[:300])
_pt = _ss(at, "_PDFT", ("", {}))
chk("el PDF: «Belting case II — counterweight position», con el dibujo, la tabla y las cifras",
    _pt[0] == "Belting case II — counterweight position" and "HSG (pit depth)" in (_pt[1].get("meta") or {})
    # ⚠️ v763 · Al día con su razón: la celda es el TEXTO de `cota(v, 1)`, la misma que la pantalla (A4)
    and len(_pt[1].get("svgs") or []) == 1 and (_pt[1].get("tablas") or [[None, []]])[0][1][0].get("DTFFLCWS (mm)") == "422.0",
    _pt)
chk("…y su descarga «Download belting case II (PDF)»",
    [x.proto.label for x in at.get("download_button")] == [":material/download: Download belting case II (PDF)"])
_btn(at, "save_belt2").click()
at.run()
_reg = _ss(at, "_REG", [])
_dat = (_reg[-1].get("datos") or {}) if _reg else {}
chk("guardar en la obra: «Lift 1: DTFFLCWS 422.0, Lift 2: DTFFLCWS 410.0» y «Belting_case2_<obra>_<fecha>_<hora>.pdf»",
    bool(_reg) and _reg[-1].get("resumen") == "Lift 1: DTFFLCWS 422.0, Lift 2: DTFFLCWS 410.0"
    and re.fullmatch(r"Belting_case2_C2_Example_tower_\d{4}-\d{2}-\d{2}_\d{4}\.pdf", str(_reg[-1].get("filename", ""))),
    (_reg[-1].get("resumen"), _reg[-1].get("filename")) if _reg else None)
chk("…lo guardado dice que es el caso II, con sus entradas (el caso, la posición y el DCSFFLP, para reabrirlo)",
    (_dat.get("resultados") or {}).get("caso") == 2 and (_dat.get("entradas") or {}).get("belt_caso") == "Case II"
    and (_dat.get("entradas") or {}).get("belt_pos_0") == "Above" and (_dat.get("entradas") or {}).get("belt_dcs_0") == 12.0
    and "belt_calc2" not in (_dat.get("entradas") or {}), _dat)
at.number_input(key="belt_dcs_0").set_value(15.0).run()
chk("⚠️ cambiar una medida lo DICE, y ni descarga ni guardar",
    "You changed data since the last calculation" in _txt(at.warning) and not list(at.get("download_button"))
    and _btn(at, "save_belt2") is None, _txt(at.warning)[:200])
at.number_input(key="belt_hq").set_value(101.325).run()
_btn(at, "belt_calc2").click()
at.run()
chk("⚠️ el HQ tecleado en METROS no calcula (la E saldría la de ≤ 30 m)",
    "HQ in mm, not in metres" in _txt(at.warning), _txt(at.warning)[:300])
at.number_input(key="belt_hq").set_value(160000.0).run()
chk("HQ > 150 m: el aviso y la E a mano (decisión 4)", "over the 150 m of Schindler's table" in _txt(at.warning)
    and any(w.key == "belt_e" for w in at.number_input), _txt(at.warning)[:200])
_btn(at, "belt_calc2").click()
at.run()
chk("…sin la E no calcula", "Fill in before calculating: E." in _txt(at.warning), _txt(at.warning)[:300])
at.number_input(key="belt_e").set_value(150.0).run()
at.number_input(key="belt_dcs_0").set_value(12.0).run()
_btn(at, "belt_calc2").click()
at.run()
_r = (_ss(at, "belt_res2") or {}).get("r") or {}
chk("…con E 150 a mano: A = 775 − (150 + 250) = 375, y el pie lo dice «by hand»",
    _r.get("a") == 375.0 and "E = 150 mm, by hand: HQ 160.000 m is over the 150 m" in _txt(at.caption), (_r.get("a"), _txt(at.caption)[-300:]))
# (un plano SIN tolerancia: con ella, el plano vuelve a rellenar el 0 —un campo «vacío»—, la regla de toda la app)
at.session_state["_PLANO"] = {k: v for k, v in _PLANO.items() if k != "hgp_tol"}
at.number_input(key="belt_hgptol").set_value(0.0).run()
_btn(at, "belt_calc2").click()
at.run()
chk("sin tolerancia, la tabla en tres columnas", at.dataframe and list(at.dataframe[0].value.columns) ==
    ["Lift", "Car sill", "DTFFLCWS (mm)"], list(at.dataframe[0].value.columns) if at.dataframe else None)

ap = AppTest.from_string(G, default_timeout=300)
ap.session_state["_PLANO"] = {"hq": 18940, "hgp": 85}          # un plano leído antes de v738
ap.run()
ap.button_group(key="belt_caso").set_value("Case II").run()
chk("un plano leído antes de v738: lo dice y cómo arreglarlo", "read before Case II existed" in _txt(ap.caption)
    and "From the project's drawing: HQ, HGP." in _txt(ap.caption), _txt(ap.caption)[:300])
ap.session_state["_PDF"] = "plano_c2.pdf"
ap.session_state["_EX"] = {"HQ": 101325.0, "HGP": 250.0, "HGP_TOL": 30.0, "HSG": 2300.0, "HSS2": 400.0, "HP": 1125.0}
ap.run()
_s = _txt(ap.success)
chk("subir el plano en el caso II rellena lo suyo y lo dice", "HSG=2300" in _s and "HP=1125" in _s
    and "HGP −tol=30" in _s and ap.number_input(key="belt_hsg").value == 2300.0
    and ap.number_input(key="belt_hgptol").value == 30.0, _s[:300])

# ═════════════════════════════════════════════════════════════════
sec("8. El asistente también lo calcula (decisión 5), de solo lectura")
for rol, u in (("field", "campo000"), ("administrator", "Admin2")):
    chk("%s: tiene calc_belting_case2" % rol, "calc_belting_case2" in [h["name"] for h in CT.definiciones(rol, u)])
_def = next(h for h in CT.LECTURA if h["name"] == "calc_belting_case2")
chk("es una CONSULTA (en las de leer del campo y de la oficina), y dice cuándo usarla y que no guarda",
    _def in CT.LECTURA_OFICINA and "Call it" in _def["description"] and "saves nothing" in _def["description"])
chk("⚠️ no recibe quién la pide ni de qué empresa", not ({"usuario", "user", "grupo", "group", "rol", "role"}
                                                       & set(_def["input_schema"]["properties"])))
_ctx = {"usuario": "campo000", "grupo": "cliente1", "rol": "field", "nombre": "Campo"}
_mis = CT._mis_obras
CT._mis_obras = lambda ctx: [{"ID": "PRJ-1", "Name": "C2 — Example tower", "DrawingJSON": json.dumps(_PLANO)}]
try:
    _t, _m = CT.ejecutar("calc_belting_case2", {"project_id": "PRJ-1", "lifts": [
        {"position": "above", "dcsfflp_mm": 12}, {"position": "level"}]}, _ctx)
    _j = json.loads(_t) if not _m else {}
    _t2, _m2 = CT.ejecutar("calc_belting_case2", {"project_id": "PRJ-9", "lifts": [{"position": "level"}]}, _ctx)
    _t3, _m3 = CT.ejecutar("calc_belting_case2", {"project_id": "PRJ-1", "hgp_mm": 220}, _ctx)
    _j3 = json.loads(_t3) if not _m3 else {}
finally:
    CT._mis_obras = _mis
chk("con la obra: los datos del plano y el cálculo del ejemplo (422.0 / 410.0, E 115 de la tabla)",
    _j.get("calculated") is True and [x["DTFFLCWS_mm"] for x in _j.get("per_lift", [])] == [422.0, 410.0]
    and _j["inputs"]["HSG"] == {"mm": 2300.0, "from": "drawing"} and _j["E"]["mm"] == 115.0, _t[:300])
chk("⚠️ una obra que no es suya: no", _m2 and "not one of this person's projects" in _t2, _t2[:200])
chk("⚠️ sin lo medido no calcula y lo pide (nunca de un plano); lo que dice la persona MANDA",
    _j3.get("calculated") is False and any("car sill" in x for x in _j3.get("missing", []))
    and _j3["inputs"]["HGP"] == {"mm": 220.0, "from": "given"}, _t3[:300])
_j4 = CT._belting_caso2({"hsg_mm": 2300, "hss2_mm": 400, "hp_mm": 1125, "hgp_mm": 250, "hq_mm": 160000,
                         "lifts": [{"position": "below", "dcsfflp_mm": -8}]}, _ctx)
chk("HQ > 150 m sin E: la pide a mano", _j4.get("calculated") is False and any("e_mm" in x for x in _j4["missing"]), _j4)
_j5 = CT._belting_caso2({"hsg_mm": 2300, "hss2_mm": 400, "hp_mm": 1125, "hgp_mm": 250, "hq_mm": 101.325,
                         "lifts": [{"position": "level"}]}, _ctx)
chk("⚠️ HQ en metros: no calcula", _j5.get("calculated") is False and any("millimetres" in x for x in _j5["missing"]), _j5)
_src_ct = fuente("core/chat_tools.py")
chk("lo guardado del caso II se lee distinto (`get_calculations`)", 'if res.get("caso") == 2:' in _src_ct
    and "Belting case II (case = II)" in _src_ct)
_P = CA.SYSTEM_PROMPT
_B = _P[_P.index("## SIGLAS DE LAS HERRAMIENTAS"):_P.index("## CONFIDENCIALIDAD")]
# ⚠️ v753 · CADUCADO (forma): el bloque lo escribe el glosario («- **HSG**: Pit depth…», tracker #34), no «**HSG:**».
_falta = [s for s in ("DTFFLCWS", "HSG", "HSS2", "HP", "E", "DCSFFLP") if "- **%s**: " % s not in _B]
chk("las siglas del caso II, en el bloque del asistente (lo que dice la app)", not _falta, _falta)

# ═════════════════════════════════════════════════════════════════
sec("9. El caso I no se mueve")
_a = ast.parse(fuente("core/belting_ui.py"))
_fns = {n.name for n in _a.body if isinstance(n, ast.FunctionDef)}
chk("el caso II en su función (`_render_caso2`), el caso I donde estaba", {"_render_caso2", "render_belting_tab"} <= _fns)
_rb = next(n for n in _a.body if isinstance(n, ast.FunctionDef) and n.name == "render_belting_tab")
_ret = [n for n in ast.walk(_rb) if isinstance(n, ast.If) and ast.unparse(n.test) == "_c2"
        and any(isinstance(x, ast.Return) for x in n.body)]
chk("…y vuelve ANTES de los datos del caso I", len(_ret) == 1)
chk("la cuenta del caso I, igual: DSTS = HGPR − HGP − HQ/1000",
    # ⚠️ v763 · Al día con su razón: a la centésima (A4: 20.955 salía 21.0)
    [x["dsts"] for x in BL.compute_belting(85, 14045, [120.0])] == [round(120 - 85 - 14.045, 2)])

print("\n" + "=" * 70)
print("%d comprobaciones — %s" % (n_ok + len(fallos), "TODO OK" if not fallos else "FALLOS: %d" % len(fallos)))
sys.exit(1 if fallos else 0)
