# -*- coding: utf-8 -*-
"""v739 · lo visto al MEDIR v738 (Belting case II) en producción, arreglado («Si dale con todo», 08/12/2026):

1. El dibujo MONTABA etiquetas con los buffers de los planos reales: el pedestal (HSS2), el buffer (HP) y el tramo
   HGP + E quedaban de 1 a 14 px a escala y sus 5 etiquetas (A, las 2 del striker, HP, HSS2) caían en la misma franja,
   con HP y HSS2 encima de la línea roja de A. verif_v738 solo dibujaba el ejemplo inventado de la spec (el único de
   los probados que salía limpio). Ahora: mínimos dibujados para las piezas finas (y el subtítulo lo dice), un reparto
   que no deja subir el striker por encima del FFL del foso, y las etiquetas en una pila a la izquierda de A con guías.
   Este guardián BARRE más de mil combinaciones (valores INVENTADOS en los rangos de los planos: el repositorio es
   público) y mide las cajas de texto con la fuente del PDF (`texto_svg.ancho`); validado contra el código de v738:
   1412 de 2256 combinaciones con solapes (y los mismos que `getBBox` en el navegador).
2. A 375 px la tabla pedía 362 px en 351: anchos fijos (40 · 84 · 108 · 108) y, en pantalla, «HGP −30 (mm)».
3. En el PDF el título de la tabla se quedaba SOLO al pie de la página 1 (`tool_pdf`, las 4 herramientas).
4. Files → Drawing data marcaba HSG/HSS2/HP «⚠ missing» junto a «The drawing gave everything the tools need».
"""
import io
import itertools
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
from pypdf import PdfReader                                      # noqa: E402

from core import belting as BL, texto_svg, plan_data as PD, projects_ui as PU   # noqa: E402
from core.tool_pdf import tool_pdf                               # noqa: E402

fallos, n_ok = [], 0
NS = "{http://www.w3.org/2000/svg}"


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


def dibujo(hsg, hss2, hp, hgp, tol, hq, lifts=(("Above", 12), ("Level", 0), ("Below", 8))):
    e, tope = BL.elongacion(hq)
    r = BL.compute_caso2(hsg, hss2, hp, hgp, tol, e, list(lifts))
    return r, BL.caso2_svg(r, hsg, hss2, hp, hgp, hq, proyecto="Obra de prueba", e_tope=tope)


def cajas(svg):
    """Las cajas de los textos (con la fuente del PDF; Arial: 0,905·tam encima de la base, 0,212·tam debajo, como
    `getBBox`) y las líneas VERTICALES gruesas (cotas y paredes)."""
    ts, ls = [], []
    for el in ET.fromstring(svg).iter():
        if el.tag == NS + "text":
            txt = "".join(el.itertext())
            tam = float(el.get("font-size", 10))
            neg = el.get("font-weight") == "bold" or any(c.get("font-weight") == "bold" for c in el)
            w = texto_svg.ancho(txt, tam, neg)
            x, y = float(el.get("x")), float(el.get("y"))
            a = el.get("text-anchor", "start")
            x0 = x - w if a == "end" else x - w / 2 if a == "middle" else x
            ts.append((txt, x0, y - 0.905 * tam, w, 1.117 * tam))
        elif el.tag == NS + "line":
            x1, x2 = float(el.get("x1")), float(el.get("x2"))
            if abs(x1 - x2) < 0.01 and float(el.get("stroke-width", 1)) >= 1.1:
                y1, y2 = sorted((float(el.get("y1")), float(el.get("y2"))))
                ls.append((x1, y1, y2))
    return ts, ls


def problemas(svg):
    ts, ls = cajas(svg)
    mal = []
    for (s1, x1, y1, w1, h1), (s2, x2, y2, w2, h2) in itertools.combinations(ts, 2):
        if min(x1 + w1, x2 + w2) - max(x1, x2) > 0.3 and min(y1 + h1, y2 + h2) - max(y1, y2) > 0.3:
            mal.append("«%s» ⟂ «%s»" % (s1[:26], s2[:26]))
    for (s, x, y, w, h), (lx, ly1, ly2) in itertools.product(ts, ls):
        if x + 0.5 < lx < x + w - 0.5 and min(y + h, ly2) - max(y, ly1) > 0.5:
            mal.append("«%s» cruza la línea x=%g" % (s[:26], lx))
    for (s, x, y, w, h) in ts:
        if x < 0 or x + w > 540 or y < 0 or y + h > 500:
            mal.append("«%s» se sale del dibujo" % s[:26])
    return mal


def rects(svg):
    return [el for el in ET.fromstring(svg).iter() if el.tag == NS + "rect"]


def lineas(svg):
    return [el for el in ET.fromstring(svg).iter() if el.tag == NS + "line"]


# ═════════════════════════════════════════════════════════════════
sec("1. El dibujo con las piezas finas de los planos reales (valores INVENTADOS en sus rangos)")
PARECIDOS = {   # como los planos medidos: HSS2 de 15 a 390, HP de 80 a 575, HGP 85, fosos de 1100 a 2610
    "pedestal alto, buffer bajo": (1620, 380, 80, 85, 0, 6500),
    "pedestal y buffer finísimos": (1800, 30, 80, 85, 20, 6100),
    "foso corto": (1120, 160, 80, 85, 20, 19000),
    "pedestal casi nulo, buffer alto": (2600, 20, 570, 85, 20, 19000),
    "el ejemplo de la spec": (2300, 400, 1125, 250, 30, 101325),
}
for nom, v in PARECIDOS.items():
    _r, _s = dibujo(*v)
    _m = problemas(_s)
    chk("%s: ningún texto monta otro ni cruza una cota" % nom, not _m, _m[:4])

_n = _malos = 0
_ej = {}
for hsg, hss2, hp, hgp, hq, tol in itertools.product((900, 1100, 1600, 1800, 2300, 2600, 3200),
                                                     (0, 15, 35, 170, 390, 900), (60, 80, 575, 1125),
                                                     (85, 250), (6000, 19000, 101000, 140000), (0, 20)):
    _r, _s = dibujo(hsg, hss2, hp, hgp, tol, hq)
    if not _r or _r["a"] <= 0:
        continue
    _n += 1
    _m = problemas(_s)
    if _m:
        _malos += 1
        _ej.setdefault(re.sub(r"\d+", "#", _m[0]), (hsg, hss2, hp, hgp, hq, tol))
chk("⚠️ BARRIDO: %d combinaciones válidas (A > 0) y ninguna con textos montados" % _n, _n > 2000 and _malos == 0,
    (_malos, list(_ej.items())[:4]))

_r, _s = dibujo(1800, 30, 80, 85, 20, 6100)
_rc = [(float(x.get("height")), x.get("fill")) for x in rects(_s)]
_ped = [h for h, f in _rc if f == "#d9dde3"]
_buf = [h for h, f in _rc if f == "#f6e7cc"]
chk("el pedestal de 30 y el buffer de 80 (2 y 5 px a escala) se DIBUJAN de 12 px como mínimo",
    _ped and _buf and _ped[0] >= 12 and _buf[0] >= 12, (_ped, _buf))
_tx = [x.text or "" for x in ET.fromstring(_s).iter(NS + "text")]
chk("…y el subtítulo lo dice: «pit to scale (thin parts enlarged), travel not to scale»",
    any("pit to scale (thin parts enlarged), travel not to scale" in x for x in _tx), _tx[:3])
_r2, _s2 = dibujo(1000, 200, 200, 200, 0, 6000)          # todo de más de su mínimo: nada se amplía
chk("con todo a escala, el subtítulo de siempre", any(x.endswith("pit to scale, travel not to scale") for x in
    [y.text or "" for y in ET.fromstring(_s2).iter(NS + "text")]) and "thin parts" not in _s2)

# la línea del striker (roja, a trazos) dentro del foso aunque A sea diminuta: al ampliar HGP + E subía por encima
_r3, _s3 = dibujo(1100, 390, 575, 85, 0, 6000)           # A = 5 mm
chk("A de 5 mm (foso de 1100 con 965 de buffer): A = 5", _r3["a"] == 5.0, _r3["a"])
_ffl = [float(x.get("y1")) for x in lineas(_s3) if x.get("stroke-dasharray") == "6 4" and float(x.get("y1")) > 200]
_str = [x for x in lineas(_s3) if x.get("stroke") == "#c0392b" and x.get("stroke-dasharray") == "4 3"]
chk("⚠️ …y el striker sigue DENTRO del foso, 20 px por debajo de su FFL (encima tapaba la cota DCSFFLP)",
    _ffl and _str and float(_str[0].get("y1")) >= _ffl[0] + 19.9, (_ffl, [x.get("y1") for x in _str]))
chk("…sin textos montados", not problemas(_s3), problemas(_s3)[:3])

# la línea de A aterriza en la del striker, y HP/HSS2 llevan su guía hasta el bloque
_vA = [x for x in lineas(_s) if x.get("stroke") == "#c0392b" and x.get("x1") == x.get("x2")
       and float(x.get("y1")) >= 290]
_st = [x for x in lineas(_s) if x.get("stroke") == "#c0392b" and x.get("stroke-dasharray") == "4 3"]
chk("la línea del striker empieza EN la de A (en v738, 8 px a su derecha)",
    _vA and _st and _st[0].get("x1") == _vA[0].get("x1"), ([x.attrib for x in _vA], [x.attrib for x in _st]))
_gu = [x for x in lineas(_s) if x.get("stroke") == "#8a8f99" and x.get("stroke-width") == "0.6"]
chk("las guías de HP y HSS2 a su bloque (2)", len(_gu) == 2, [x.attrib for x in _gu])
_et = {x.text.split()[0]: float(x.get("x")) for x in ET.fromstring(_s).iter(NS + "text")
       if (x.text or "").split()[:1] in (["HP"], ["HSS2"], ["A"])}
chk("HP, HSS2 y A, alineadas a la izquierda de la línea de A", _vA and set(_et) == {"HP", "HSS2", "A"}
    and all(x <= float(_vA[0].get("x1")) - 4 for x in _et.values()), _et)

# las dos piezas de la colocación, por separado
_ys = BL._pila_etiquetas([(100, 9), (102, 7.5), (104, 8.5)], 50, 200)
chk("la pila: tres etiquetas casi en la misma línea quedan separadas, la primera en su sitio",
    _ys[0] == 100 and all(b - a >= 9 for a, b in zip(_ys, _ys[1:])), _ys)
chk("…las que no se pisan NO se mueven", BL._pila_etiquetas([(100, 9), (130, 8.5)], 50, 200) == [100.0, 130.0])
chk("…y si se pasan del fondo, suben", BL._pila_etiquetas([(195, 8.5), (199, 8.5)], 50, 200)[-1] == 200
    and BL._pila_etiquetas([(195, 8.5), (199, 8.5)], 50, 200)[0] < 190)
_h = BL._alturas_foso([110, 9, 1, 0.5], [20, 26, 12, 12], 120)
chk("el reparto: el foso sigue midiendo 120 y cada tramo al menos su mínimo",
    abs(sum(_h) - 120) < 1e-6 and _h[1] >= 26 - 1e-9 and _h[2] >= 12 - 1e-9 and _h[3] >= 12 - 1e-9, _h)
chk("…un tramo que no existe (0) no se dibuja", BL._alturas_foso([100, 20, 0, 0], [20, 26, 12, 12], 120)[2:] == [0.0, 0.0])

# ═════════════════════════════════════════════════════════════════
sec("2. La tabla cabe en 375 px (AppTest, con el selector de obra y el guardado sustituidos)")
G = r'''
import streamlit as st
import importlib
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import plan_ui, plan_store, flash, incrustar, toolruns, projects as P
plan_ui = importlib.reload(plan_ui)
from core import belting_ui
incrustar.dibujo = lambda html, *a, **k: None
_PRJ = {"ID": "PRJ-1", "Name": "C2 — Example tower", "Type": "Installation", "Status": "In progress", "Group": "cliente1"}
# v752 · CADUCADO por `usa=`: el selector recibe lo que usa cada herramienta (la cabecera solo dice lo suyo)
plan_ui.selector_proyecto = lambda key, ayuda="", usa=None: (_PRJ, {"hq": 101325, "hgp": 250, "hgp_tol": 30, "hsg": 2300,
                                                         "hss2": 400, "hp": 1125})
P.list_projects = lambda *a, **k: [_PRJ]
toolruns.is_configured = lambda: True
plan_store.selector = lambda label, key, ayuda="": None
def _pdf(titulo, **k):
    st.session_state["_PDFT"] = (titulo, k)
    return b"%PDF-1.4 prueba"
belting_ui.tool_pdf = _pdf
flash.mostrar()
belting_ui.render_belting_tab()
'''
at = AppTest.from_string(G, default_timeout=300)
at.run()
at.button_group(key="belt_caso").set_value("Case II").run()
at.button_group(key="belt_pos_0").set_value("Above").run()
at.number_input(key="belt_dcs_0").set_value(12.0).run()
next(b for b in at.button if b.key == "belt_calc2").click()
at.run()
chk("sin excepción y calculado", not at.exception and bool(at.dataframe), [e.value for e in at.exception][:1])
_cfg = json.loads(at.dataframe[0].proto.columns or "{}") if at.dataframe else {}
_COLS = ("Lift", "Car sill", "DTFFLCWS (mm)", "With HGP −30 (mm)")   # `cfg()` manda el mapa entero; Streamlit ignora el resto
_w = {k: (_cfg.get(k) or {}).get("width") for k in _COLS}
chk("⚠️ las 4 columnas con ancho FIJO: Lift 40 · Car sill 84 · DTFFLCWS 108 · la tolerancia 108",
    _w == {"Lift": 40, "Car sill": 84, "DTFFLCWS (mm)": 108, "With HGP −30 (mm)": 108}, _w)
chk("…que suman 340 (a 375 px quedan 342–351 de ancho útil; antes pedía 362)", sum(x or 999 for x in _w.values()) <= 340, _w)
_c = _cfg.get("With HGP −30 (mm)") or {}
# ⚠️ v763 · Al día con su razón: `tabla.mm1` es TEXTO a la derecha y la celda la escribe `cota(v, 1)` (un formato
# «%.1f» por columna decía «19.8» de un 19.75); la cabecera corta, la misma
chk("en pantalla la cabecera corta «HGP −30 (mm)» (la de siempre pide ~129 px), texto a la derecha",
    _c.get("label") == "HGP −30 (mm)" and _c.get("alignment") == "right"
    and (_c.get("type_config") or {}).get("type") != "number", _c)
chk("…y la ayuda dice qué es", _c.get("help") == "DTFFLCWS with the HGP at its minimum (HGP −30)", _c.get("help"))
_df = at.dataframe[0].value if at.dataframe else None
chk("las claves NO cambian (el CSV y verif_v738)", _df is not None and list(_df.columns) ==
    ["Lift", "Car sill", "DTFFLCWS (mm)", "With HGP −30 (mm)"], None if _df is None else list(_df.columns))
_pt = (at.session_state["_PDFT"] if "_PDFT" in at.session_state else ("", {}))[1]
chk("…y el PDF sigue con «With HGP −30 (mm)» (tiene sitio)",
    "With HGP −30 (mm)" in ((_pt.get("tablas") or [[None, [{}]]])[0][1][0]), _pt.get("tablas"))
chk("`tabla.mm1` admite ancho y ayuda (y sin ellos, como antes)", "def mm1(label, width=None, help=None):"
    in fuente("core/tabla.py"))

# ═════════════════════════════════════════════════════════════════
sec("3. El PDF: el título de una tabla nunca queda solo al pie de la página (`tool_pdf`, las 4 herramientas)")
_r, _s = dibujo(2300, 400, 1125, 250, 30, 101325)
_filas = [{"Lift": f["elevador"], "Car sill": "x", "DTFFLCWS (mm)": f["dtf"], "With HGP −30 (mm)": f["dtf_tol"]}
          for f in _r["filas"]]
_meta = {"Project": "C2", **{"Dato %d" % i: "%d mm" % i for i in range(9)}}
_pdf = tool_pdf("Belting case II — counterweight position", meta=_meta, svgs=[_s],
                tablas=[("DTFFLCWS per lift", _filas)], notas=["nota"])
_pg = [p.extract_text() or "" for p in PdfReader(io.BytesIO(_pdf)).pages]
_i = [i for i, t in enumerate(_pg) if "DTFFLCWS per lift" in t]
chk("⚠️ el caso II (10 datos + el dibujo): el título va en la MISMA página que su tabla (en v738, solo al pie de la 1)",
    len(_i) == 1 and "With HGP" in _pg[_i[0]] and "422.0" in _pg[_i[0]], [t[-120:] for t in _pg])
_larga = [{"Lift": i, "Cut (mm)": 10.0 + i} for i in range(100)]
_pg2 = [p.extract_text() or "" for p in PdfReader(io.BytesIO(
    tool_pdf("Prueba", meta={"Project": "X"}, svgs=[], tablas=[("Tabla A", _larga), ("Tabla B", _larga[:5])],
             notas=["nota"]))).pages]
chk("una tabla de más de una página EMPIEZA en la primera (con su título y filas), sin dejarla en blanco",
    "Tabla A" in _pg2[0] and "Cut (mm)" in _pg2[0] and "10.0" in _pg2[0], _pg2[0][:200])
_j = [i for i, t in enumerate(_pg2) if "Tabla B" in t]
chk("…y la que va detrás, con su título y su tabla juntos", len(_j) == 1 and "14.0" in _pg2[_j[0]],
    [t[-80:] for t in _pg2])

# ═════════════════════════════════════════════════════════════════
sec("4. Files → Drawing data: lo del caso II que un plano viejo no trae, en gris y sin ⚠")
_viejo = {"params": {"BS": 1}, "n_total": 17, "ns": 4, "hq": 18000, "hgp": 85, "hkp": 150}
_ph = {x["tool"]: x for x in PD.por_herramienta(_viejo)}
# ⚠️ v753 · CADUCADO: Belting también lista los ascensores que nombra el plano («Lifts», tracker #36/#40), opcional
# (casi ningún plano los nombra: 27 de 451). Lo afirmado no cambia: HSG, HSS2 y HP son opcionales.
chk("Belting dice cuáles son opcionales: HSG, HSS2 y HP (y los ascensores, v753)",
    (_ph.get("Belting") or {}).get("opcionales") == {"HSG", "HSS2", "HP", "Lifts"}, _ph.get("Belting"))
_html = PU._plano_herramientas_html(_viejo)
_bel = _html[_html.index(">Belting<"):]
_bel = _bel[:_bel.index("</tr>")]
chk("⚠️ HSG/HSS2/HP: «not read · case II only» en gris, NO «⚠ missing»",
    all(("%s: not read · case II only" % k) in _bel for k in ("HSG", "HSS2", "HP")) and "missing" not in _bel
    and "#fdecea" not in _bel and "#f1f3f5" in _bel, _bel[:400])
chk("…HQ y HGP leídos, en verde", "HQ: <b>18000</b>" in _bel and "HGP: <b>85</b>" in _bel)
_sin = {"params": {"BS": 1}, "n_total": 17, "ns": 4, "hgp": 85}
_h2 = PU._plano_herramientas_html(_sin)
_b2 = _h2[_h2.index(">Belting<"):]
_b2 = _b2[:_b2.index("</tr>")]
chk("…y lo que SÍ falta (HQ) sigue en rojo con «missing»", "HQ: " in _b2 and "missing" in _b2 and "#fdecea" in _b2, _b2[:300])

print("\n" + "=" * 70)
print("%d comprobaciones — %s" % (n_ok + len(fallos), "TODO OK" if not fallos else "FALLOS: %d" % len(fallos)))
sys.exit(1 if fallos else 0)
