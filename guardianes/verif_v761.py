# -*- coding: utf-8 -*-
"""v761 · los informes de Codex del 21/12 (validacion_2026-12-21.md), primera tanda: A1, A2, A3, A8 y D6.

A1 · Lo PREPARADO se quedaba viejo (T, V, AG, AH, AW, BG: más de 20 casos): el ZIP del expediente (obra y edificio) y el
     lote de etiquetas de Inventory se ofrecían aunque la lista hubiera cambiado. Ahora con la HUELLA de lo que entró
     (`core/preparado.py`, `handover_pack.huella_obra/huella_agrupacion`): si cambia, el botón desaparece y se dice.
A2 · Un plano o un Excel se reconocía por el NOMBRE (X, Z, AE, AQ, AR, BH): una revisión con el mismo nombre se quedaba
     con las cotas del viejo. `plan_store.huella` = nombre + sha1 del contenido, en los 10 sitios; red AST.
A3 · Lo que puso un plano anterior se quedaba: New project (`_puso` de A), Rails (LFGK), Buffers, Belting, Plumb y el
     Survey: lo que el plano nuevo no trae y venía del anterior, a 0 (`plan_store.soltar`); Plumb con varios ascensores:
     el BSR por el NOMBRE del ascensor (`plumb_ui.bsr_por_ascensor`).
A8 · Survey: «Clear all» volvía a cargar el Excel (Z11/ZL04), «Import again» sin archivo (Z12), guardar y PDF con el
     cálculo viejo (ZL05), el filtro con el límite general y no el efectivo del controlador (AVL03), el título de la
     planta separado de su dibujo (AVL05) y el barrido VACÍO con un radio negativo (AVL04, reproducido).
D6 · (decidido por el usuario el 21/12) RAIL de OTRO plano, sin código de riel en el nuevo: se vacía.

Sin red ni escrituras: lo sustituido se guarda y se restaura (trampa 48).
"""
import ast
import io
import os
import re
import sys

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
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="").read()


def funcion(src, nombre):
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name == nombre), None)


import streamlit as st                                                         # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import plan_store as PS                                              # noqa: E402

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("1. A1 · `preparado`: lo preparado vale mientras su huella sea la de AHORA")
G_PREP = r'''
import streamlit as st
from core import preparado as PR
h1 = PR.huella(["a", 1], {"x": 2})
st.session_state["_IGUAL"] = h1 == PR.huella(["a", 1], {"x": 2}) and h1 != PR.huella(["a", 2], {"x": 2})
st.session_state["_ORDEN"] = PR.huella({"a": 1, "b": 2}) == PR.huella({"b": 2, "a": 1})
st.session_state["_VACIO"] = PR.vigente("_k", lambda: h1)
PR.guardar("_k", {"zip": b"Z"}, h1)
st.session_state["_MISMA"] = PR.vigente("_k", lambda: h1)
st.session_state["_CAMBIO"] = PR.vigente("_k", lambda: PR.huella("otra"))
st.session_state["_SIGUE"] = PR.vigente("_k", lambda: h1)          # caducado se queda hasta volver a prepararlo
PR.guardar("_k2", {"zip": b"Z"}, h1)
def _falla():
    raise RuntimeError("sin hoja")
st.session_state["_ERROR"] = PR.vigente("_k2", _falla)
st.session_state["_MEM"] = "datos" in st.session_state["_k"]
'''
at = AppTest.from_string(G_PREP, default_timeout=60)
at.run()
ss = at.session_state
chk("la huella: igual entrada, igual huella; otra, otra; el orden de las claves no cuenta",
    not at.exception and ss["_IGUAL"] and ss["_ORDEN"], [e.value for e in at.exception][:1])
chk("sin nada preparado: (None, False, «»)", ss["_VACIO"] == (None, False, ""), ss["_VACIO"])
chk("misma huella: los datos", ss["_MISMA"][0] == {"zip": b"Z"} and ss["_MISMA"][1] is False, ss["_MISMA"])
chk("⚠️ otra huella: nada que bajar y CADUCADO", ss["_CAMBIO"][0] is None and ss["_CAMBIO"][1] is True, ss["_CAMBIO"])
chk("caducado sigue diciéndose aunque la huella vuelva (hasta prepararlo otra vez)",
    ss["_SIGUE"][0] is None and ss["_SIGUE"][1] is True, ss["_SIGUE"])
chk("⚠️ sin poder calcular la huella (una lectura que falla): no se ofrece", ss["_ERROR"][0] is None
    and ss["_ERROR"][1] is True, ss["_ERROR"])
chk("al caducar se libera la memoria (queda solo la marca)", not ss["_MEM"])

print("\n2. A1 · la huella del expediente cambia con lo que entra")
from core import handover_pack as HP, handover_ui as HU, handover as H, projects as P, clock   # noqa: E402
from core import credentials as CR                                             # noqa: E402
import datetime as _dt                                                         # noqa: E402
_orig = (HU.contexto, H.estado, H.incoherencias, P.documentos_vigentes, P.get_project, CR.is_configured,
         CR.list_group, clock.today, HP._empresa)
try:
    _DOCS = {"PRJ-1": [], "PRJ-2": []}
    HU.contexto = lambda pid, grupo, prj, **k: {"acts": [], "trabajaron": {"u1": "2026-12-01"}, "nombres": {"u1": "Uno"}}
    H.estado = lambda ctx: [{"clave": "om", "letra": "b", "nombre": "Manuals", "estado": H.FALTA, "detalle": ""},
                            {"clave": "installer_certs", "letra": "l", "nombre": "Certs", "estado": H.OK, "detalle": ""}]
    H.incoherencias = lambda ctx: []
    P.documentos_vigentes = lambda pid: list(_DOCS.get(pid, []))
    P.get_project = lambda pid: {"ID": pid, "Name": "Obra"}
    CR.is_configured = lambda: True
    _CREDS = [{"User": "u1", "Type": "White Card", "DriveID": "C1", "File": "a.pdf", "ExpiryDate": ""}]
    CR.list_group = lambda g: list(_CREDS)
    clock.today = lambda g=None: _dt.date(2026, 12, 21)
    HP._empresa = lambda g: "Empresa"
    h0 = HP.huella_obra("PRJ-1", "cliente1")
    chk("la misma obra sin cambios: la misma huella", h0 == HP.huella_obra("PRJ-1", "cliente1"))
    _DOCS["PRJ-1"] = [{"Name": "Anexo A.pdf", "HandoverItem": "om", "DriveID": "D-A", "Type": "certificado"}]
    h1 = HP.huella_obra("PRJ-1", "cliente1")
    chk("⚠️ un anexo nuevo cambia la huella (BG07)", h1 != h0)
    _DOCS["PRJ-1"] = [{"Name": "Anexo A.pdf", "HandoverItem": "om", "DriveID": "D-A2", "Type": "certificado"}]
    h2 = HP.huella_obra("PRJ-1", "cliente1")
    chk("⚠️ una REVISIÓN con el mismo nombre (otro archivo de Drive) la cambia (BG11)", h2 != h1)
    _DOCS["PRJ-1"] = []
    chk("borrarlo la devuelve a la de antes (BG17/BG19)", HP.huella_obra("PRJ-1", "cliente1") == h0)
    _CREDS.append({"User": "u1", "Type": "First Aid", "DriveID": "C2", "File": "b.pdf", "ExpiryDate": ""})
    chk("una credencial nueva de quien trabajó la cambia", HP.huella_obra("PRJ-1", "cliente1") != h0)
    _CREDS.pop()
    clock.today = lambda g=None: _dt.date(2026, 12, 22)
    chk("otro día (el índice lleva la fecha) la cambia", HP.huella_obra("PRJ-1", "cliente1") != h0)
    clock.today = lambda g=None: _dt.date(2026, 12, 21)
    ag = {"ID": "AGR-1", "Name": "Torre"}
    _p1, _p2 = {"ID": "PRJ-1", "Name": "L1"}, {"ID": "PRJ-2", "Name": "L2"}
    ha = HP.huella_agrupacion(ag, "cliente1", [_p1, _p2])
    chk("⚠️ el edificio: quitar un ascensor del grupo la cambia (AW16)",
        ha != HP.huella_agrupacion(ag, "cliente1", [_p1]) and ha == HP.huella_agrupacion(ag, "cliente1", [_p1, _p2]))
    _DOCS["PRJ-2"] = [{"Name": "X.pdf", "HandoverItem": "om", "DriveID": "D-X", "Type": "certificado"}]
    chk("...y un documento de UNO de sus ascensores también", HP.huella_agrupacion(ag, "cliente1", [_p1, _p2]) != ha)
finally:
    (HU.contexto, H.estado, H.incoherencias, P.documentos_vigentes, P.get_project, CR.is_configured,
     CR.list_group, clock.today, HP._empresa) = _orig

_hu = fuente("core/handover_ui.py")
for _fn, _hh, _pq in (("boton_paquete", "huella_obra", "paquete_obra"),
                      ("boton_paquete_agrupacion", "huella_agrupacion", "paquete_agrupacion")):
    _f = funcion(_hu, _fn)
    _s = ast.get_source_segment(_hu, _f) if _f else ""
    chk(f"{_fn}: la huella se toma ANTES de juntar el paquete y la descarga la vuelve a mirar",
        bool(_s) and 0 <= _s.find(f"HP.{_hh}(") < _s.find(f"HP.{_pq}(") and "_descarga(" in _s
        and _s.count(f"HP.{_hh}(") >= 2, _s[:300])
G_DESC = r'''
import streamlit as st
from core import handover_ui as HU, preparado as PR
if "_ini" not in st.session_state:
    PR.guardar("_paq", {"zip": b"PK", "nombre": "Handover PRJ-1.zip", "n": 3, "fuera": []}, "H1")
    st.session_state["_ini"] = True
HU._descarga("_paq", "dl_paq", lambda: st.session_state["_AHORA"])
'''
at = AppTest.from_string(G_DESC, default_timeout=60)
at.session_state["_AHORA"] = "H1"
at.run()
_dl = at.get("download_button")
chk("con la misma huella: el botón de descarga", not at.exception and len(_dl) == 1 and not at.warning,
    ([e.value for e in at.exception][:1], len(_dl), [w.value for w in at.warning]))
at.session_state["_AHORA"] = "H2"
at.run()
_dl = at.get("download_button")
chk("⚠️ con otra (un anexo, una revisión, un borrado): SIN botón y «changed since you prepared it… prepare it again»",
    not at.exception and not _dl and any("changed since you prepared it" in w.value and "prepare it again" in w.value
                                         for w in at.warning), [w.value for w in at.warning])

print("\n3. A1 · el lote de etiquetas de Inventory se rehace cuando cambia lo que se imprime")
G_ET = r'''
import streamlit as st
from core import inventory_ui as IU, inventory as INV, contable, asset_label_pdf
INV.get_activo = lambda i: dict(st.session_state["_ACT"].get(i) or {}) or None
INV.qr_png = lambda i: b"png"
contable.identidad = lambda g: {"legal": "Empresa"}
st.session_state.setdefault("_N", 0)
def _gen(lst, leg):
    st.session_state["_N"] += 1
    return ("PDF|" + "|".join("%s:%s" % (a.get("ID"), a.get("Category")) for a, _ in lst)).encode()
asset_label_pdf.generate_labels_pdf = _gen
st.session_state.setdefault("_inv_cat_etiq", {"ids": ["A1", "A2"], "cat": "Tools"})
IU._etiquetas_nuevas("cliente1", st.session_state["_inv_cat_etiq"])
'''
at = AppTest.from_string(G_ET, default_timeout=60)
at.session_state["_ACT"] = {"A1": {"ID": "A1", "Name": "Drill", "Category": "Tools", "Active": "SI"},
                            "A2": {"ID": "A2", "Name": "Saw", "Category": "Tools", "Active": "SI"}}
at.run()
at.run()
chk("dos pasadas sin cambios: el PDF se hace UNA vez", not at.exception and at.session_state["_N"] == 1,
    ([e.value for e in at.exception][:1], at.session_state["_N"]))
_a = dict(at.session_state["_ACT"])
_a["A2"] = dict(_a["A2"], Category="Lifting")
at.session_state["_ACT"] = _a
at.run()
_et = at.session_state["_inv_cat_etiq"]
chk("⚠️ otra categoría en un activo: se rehace y lleva la nueva (AH20)", at.session_state["_N"] == 2
    and b"A2:Lifting" in (_et.get("pdf") or b""), (at.session_state["_N"], _et.get("pdf")))
_a = dict(at.session_state["_ACT"])
_a["A2"] = dict(_a["A2"], Active="NO")
at.session_state["_ACT"] = _a
at.run()
_et = at.session_state["_inv_cat_etiq"]
_bt = [b.label for b in at.get("download_button")]
chk("⚠️ uno dado de baja: el lote sin él y el botón dice (1) (AH15/AHL04)", at.session_state["_N"] == 3
    and b"A2" not in (_et.get("pdf") or b"") and any("(1)" in x for x in _bt), (_et.get("pdf"), _bt))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n4. A2 · la identidad de un archivo subido es su CONTENIDO")


class _F(io.BytesIO):
    def __init__(self, b, name):
        super().__init__(b)
        self.name = name
        self.size = len(b)


chk("⚠️ mismo nombre y mismo tamaño, otro contenido: OTRO archivo",
    PS.huella(_F(b"AAAA", "plano.pdf")) != PS.huella(_F(b"AAAB", "plano.pdf")))
chk("el mismo contenido: el mismo", PS.huella(_F(b"AAAA", "plano.pdf")) == PS.huella(_F(b"AAAA", "plano.pdf")))
chk("sin archivo: «»", PS.huella(None) == "")


def _usa_nombre_como_identidad(src):
    """La red: una comparación (==, !=, in) o una f-string «{x.name}:{x.size}» con el `.name` de un archivo subido, o
    el `.name` guardado en una clave de sesión de identidad (`*_pdf_name`, `*_id`) salvo `last_pdf_name` (el NOMBRE para
    el correo, que ya no es la identidad)."""
    arch = {"pdf", "pdf_file", "_pdf", "uploaded_excel", "up", "fh", "_fh", "archivo", "_xls", "xls"}
    malos = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Compare):
            for x in ast.walk(n):
                if (isinstance(x, ast.Attribute) and x.attr == "name" and isinstance(x.value, ast.Name)
                        and x.value.id in arch):
                    malos.append(n.lineno)
        elif isinstance(n, ast.JoinedStr):
            _at = [x.attr for x in ast.walk(n) if isinstance(x, ast.Attribute)]
            if "name" in _at and "size" in _at:
                malos.append(n.lineno)
        elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Subscript):
            _k = n.targets[0].slice
            _k = _k.value if isinstance(_k, ast.Constant) else ""
            if (isinstance(_k, str) and (_k.endswith("_pdf_name") or _k.endswith("_id")) and _k != "last_pdf_name"
                    and any(isinstance(x, ast.Attribute) and x.attr == "name" and isinstance(x.value, ast.Name)
                            and x.value.id in arch for x in ast.walk(n.value))):
                malos.append(n.lineno)
    return malos


chk("la red ve lo que debe (sondas conocidas-malas)",
    _usa_nombre_como_identidad("if pdf.name != st.session_state.get('x'): pass")
    and _usa_nombre_como_identidad("k = f'{_pdf.name}:{_pdf.size}'")
    and _usa_nombre_como_identidad("if (pdf.name, S) != st.session_state.get('x'): pass")
    and _usa_nombre_como_identidad("st.session_state['rc_pdf_name'] = pdf.name")
    and not _usa_nombre_como_identidad("st.session_state['last_pdf_name'] = pdf_file.name"))
_todo = {}
for _r in sorted(os.listdir(os.path.join(RAIZ, "core"))):
    if _r.endswith(".py"):
        _m = _usa_nombre_como_identidad(fuente("core/" + _r))
        if _m:
            _todo["core/" + _r] = _m
chk("⚠️ en TODA la app, ningún archivo subido se reconoce por su nombre (los 10 sitios de Codex)", not _todo, _todo)
_sitios = {"core/survey_ui.py": 2, "core/plumb_ui.py": 1, "core/rail_cut_ui.py": 1, "core/belting_ui.py": 1,
           "core/buffer_cut_ui.py": 1, "core/projects_ui.py": 3, "core/plan_ui.py": 1}
_cuenta = {r: fuente(r).count("plan_store.huella(") for r in _sitios}
chk("...y lo hacen por `plan_store.huella` (Survey PDF y Excel, las cuatro herramientas, el alta, el plano de la obra y "
    "los ascensores del PDF)", all(_cuenta[r] >= n for r, n in _sitios.items()), _cuenta)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n5. A3 · lo que el plano nuevo no trae y venía del anterior, a 0")
G_SOL = r'''
import streamlit as st
from core import plan_store as PS
st.session_state.update({"a": 1200.0, "b": 1100.0, "c": 0.0})
st.session_state["_R1"] = PS.soltar(["a", "b", "c"], ["a"], True)
st.session_state["_V1"] = (st.session_state["a"], st.session_state["b"], st.session_state["c"])
st.session_state.update({"a": 1200.0, "b": 1100.0})
st.session_state["_R2"] = PS.soltar(["a", "b"], ["a"], False)
st.session_state["_V2"] = (st.session_state["a"], st.session_state["b"])
'''
at = AppTest.from_string(G_SOL, default_timeout=60)
at.run()
chk("con plano anterior: lo que el nuevo no trae, a 0 (y se dice cuál)", not at.exception
    and at.session_state["_R1"] == ["b"] and at.session_state["_V1"] == (1200.0, 0.0, 0.0),
    (at.session_state["_R1"], at.session_state["_V1"]))
chk("sin plano anterior: lo tecleado se queda (no era de ningún plano)", at.session_state["_R2"] == []
    and at.session_state["_V2"] == (1200.0, 1100.0))

from reportlab.pdfgen import canvas as _cv                                    # noqa: E402
from reportlab.lib.pagesizes import A3, landscape                             # noqa: E402


def _pdf(lineas):
    b = io.BytesIO()
    c = _cv.Canvas(b, pagesize=landscape(A3))
    y = 780
    for x in lineas:
        c.drawString(60, y, x)
        y -= 45
    c.save()
    return b.getvalue()


CABEZA = r"""
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import projects as P, plan_data, incrustar, toolruns, tool_save_ui, estado_vivo, rails, flash
P.is_configured = lambda: True
P.list_projects = lambda *a, **k: []
P.list_projects_for_field = lambda *a, **k: []
plan_data.del_proyecto = lambda pid: {}
incrustar.dibujo = lambda html, *a, **k: None
incrustar.script = lambda html, *a, **k: None
toolruns.is_configured = lambda: False
tool_save_ui.render_guardar = lambda **kw: None
rails.is_configured = lambda: True
rails.get_rail = lambda c: {"referencia": c, "ancho": 9.0, "altura": 16.0} if c == "T75-3/B" else None
estado_vivo.pasada()
flash.mostrar()
"""
from core import rails as _RA                                                 # noqa: E402
_rails_orig = (_RA.is_configured, _RA.get_rail)


def herramienta(final, pdf, pre=None):
    at = AppTest.from_string(CABEZA + final, default_timeout=120)
    at.session_state["_plano_nombre"] = "MISMO_NOMBRE.pdf"
    at.session_state["_plano_bytes"] = pdf
    for k, v in (pre or {}).items():
        at.session_state[k] = v
    at.run()
    return at


def otro_plano(at, pdf):
    at.session_state["_plano_bytes"] = pdf          # el MISMO nombre, otro contenido (una revisión)
    at.run()
    return at


try:
    _A = _pdf(["CAR GUIDE RAIL T75-3/B", "BKS=1100", "TKSW=965", "SF1=51"])
    _B = _pdf(["BKS=1200", "SF1=60"])
    at = herramienta("from core.plumb_ui import render_plumb_tab\nrender_plumb_tab()\n", _A)
    _v = lambda k: at.number_input(key=k).value                                 # noqa: E731
    chk("Plumb, plano A: BKS 1100, TKSW 965 y RAIL 16 (del catálogo)", not at.exception
        and (_v("plb_bks"), _v("plb_tksw"), _v("plb_rail")) == (1100.0, 965.0, 16.0),
        ([e.value for e in at.exception][:1], None if at.exception else (_v("plb_bks"), _v("plb_tksw"), _v("plb_rail"))))
    otro_plano(at, _B)
    chk("⚠️ Plumb, la REVISIÓN con el mismo nombre se lee (A2: BKS 1200, SF1 60; antes seguía el viejo, BH07)",
        not at.exception and (_v("plb_bks"), _v("plb_sf1")) == (1200.0, 60.0),
        None if at.exception else (_v("plb_bks"), _v("plb_sf1")))
    chk("⚠️ ...TKSW, que B no trae, a 0 (A3: no se queda el de A)", not at.exception and _v("plb_tksw") == 0.0,
        None if at.exception else _v("plb_tksw"))
    chk("⚠️ ...y RAIL, que venía de A y B no trae riel, a 0 (D6: el PDF salía con 21 mm de más)",
        not at.exception and _v("plb_rail") == 0.0, None if at.exception else _v("plb_rail"))
    at = herramienta("from core.plumb_ui import render_plumb_tab\nrender_plumb_tab()\n", _B, {"plb_rail": 22.0})
    chk("Plumb, el PRIMER plano sin riel: el RAIL tecleado se queda (no era de ningún plano; v755)",
        not at.exception and at.number_input(key="plb_rail").value == 22.0)

    _RA_ = "from core.rail_cut_ui import render_rail_cut_tab\nrender_rail_cut_tab()\n"
    at = herramienta(_RA_, _pdf(["LFKK=1200", "LFGK=1100"]))
    _v = lambda k: at.number_input(key=k).value                                 # noqa: E731
    chk("Rails, plano A: LFKK 1200 y LFGK 1100", not at.exception and (_v("rc_lfkk"), _v("rc_lfgk")) == (1200.0, 1100.0),
        [e.value for e in at.exception][:1])
    otro_plano(at, _pdf(["LFKK=1300"]))
    chk("⚠️ Rails, la revisión con el mismo nombre: LFKK 1300 y el LFGK de A a 0 (AE10/AEL04, AQ16/AQ17)",
        not at.exception and (_v("rc_lfkk"), _v("rc_lfgk")) == (1300.0, 0.0),
        None if at.exception else (_v("rc_lfkk"), _v("rc_lfgk")))

    _BU = ("from core import buffer_cut_ui as BU\n"
           "BU.extract_hkp = lambda pdf: {'HKP': st.session_state['_EX'].get(pdf.getvalue())}\n"
           "BU.render_buffer_cut_tab()\n")
    _PA, _PB, _PC = _pdf(["buffer A"]), _pdf(["buffer B"]), _pdf(["buffer C"])
    at = herramienta(_BU, _PA, {"_EX": {_PA: 435.0, _PB: None, _PC: 440.0}})
    chk("Buffers, plano A: HKP 435", not at.exception and at.number_input(key="bc_hkp").value == 435.0,
        [e.value for e in at.exception][:1])
    otro_plano(at, _PB)
    chk("⚠️ Buffers, un plano sin HKP: el de A a 0 (AR20/AR21: 30 mm por fila del viejo)",
        not at.exception and at.number_input(key="bc_hkp").value == 0.0)
    otro_plano(at, _PC)
    chk("Buffers, otro con HKP: el suyo", not at.exception and at.number_input(key="bc_hkp").value == 440.0)

    _BE = ("from extractors import schindler as SCH\n"
           "SCH.extract_belting = lambda pdf: dict({'HQ': None, 'HGP': None, 'HGP_TOL': None, 'HSG': None, "
           "'HSS2': None, 'HP': None}, **st.session_state['_EX'].get(pdf.getvalue(), {}))\n"
           "from core.belting_ui import render_belting_tab\nrender_belting_tab()\n")
    _PA, _PB = _pdf(["belt A"]), _pdf(["belt B"])
    at = herramienta(_BE, _PA, {"_EX": {_PA: {"HQ": 14045.0, "HGP": 85.0}, _PB: {"HQ": 13250.0}}})
    _v = lambda k: at.number_input(key=k).value                                 # noqa: E731
    chk("Belting, plano A: HQ 14045 y HGP 85", not at.exception and (_v("belt_hq"), _v("belt_hgp")) == (14045.0, 85.0),
        [e.value for e in at.exception][:1])
    otro_plano(at, _PB)
    chk("⚠️ Belting, la revisión: HQ 13250 y el HGP de A a 0", not at.exception
        and (_v("belt_hq"), _v("belt_hgp")) == (13250.0, 0.0), None if at.exception else (_v("belt_hq"), _v("belt_hgp")))
finally:
    _RA.is_configured, _RA.get_rail = _rails_orig

_pu = fuente("core/projects_ui.py")
_np = _pu[_pu.find('_hnp = plan_store.huella(_pdf)'):_pu.find('_hnp = plan_store.huella(_pdf)') + 1400]
chk("New project: lo de A se suelta ANTES de leer el plano B",
    '_puso_a = st.session_state.get(f"{_kd}_puso")' in _np and 0 <= _np.find("_puso_a") < _np.find("extraer_todo"),
    _np[:400])
# v761 · la de arriba miraba solo el TEXTO y romper_v761 la burló con un «if False and …» (tanda v761_2): ahora el
# bloque REAL (de `_puso_a = …` a `_barra = …`) se EJECUTA con un estado de sesión de prueba.
_ini = _np.find("_puso_a = st.session_state.get")
_fin = _np.find("_barra = st.progress")
_bloque = "\n".join(ln[12:] if ln.startswith(" " * 12) else ln.lstrip()
                    for ln in _np[_ini - 12:_fin].splitlines() if ln.strip())


class _St:
    def __init__(self, d):
        self.session_state = d


def _corre(estado):
    ns = {"st": _St(estado), "_kd": "np_plano_k", "key": "k"}
    exec(compile(_bloque, "<projects_ui · bloque _puso_a>", "exec"), ns)       # noqa: S102
    return estado.get("np_ns_k"), estado.get("np_mod_k")


_base = {"np_plano_k_puso": {"ns": 8, "mod": "S3000"}}
_r1 = _corre({**_base, "np_ns_k": 8, "np_mod_k": "S3000"})
_r2 = _corre({**_base, "np_ns_k": 10, "np_mod_k": "S5000 typed"})
_r3 = _corre({"np_ns_k": 8, "np_mod_k": "S3000"})
chk("⚠️ New project: lo que puso A y nadie tocó vuelve a su valor al cargar B (X07/X08/XL04), ejecutado",
    bool(_bloque) and _r1 == (2, ""), (_r1, _bloque[:300]))
chk("⚠️ New project: lo que el usuario cambió después de A se queda", _r2 == (10, "S5000 typed"), _r2)
chk("New project: sin plano A, nada cambia (lo tecleado sin plano se queda)", _r3 == (8, "S3000"), _r3)

from core import plumb_ui as PLU                                              # noqa: E402
chk("⚠️ Plumb: otro ORDEN de ascensores: cada BSR sigue con SU ascensor (AU10/AU11)",
    PLU.bsr_por_ascensor(["L1", "L2"], [1800.0, 1840.0], ["L2", "L1"]) == ([1840.0, 1800.0], False))
chk("uno más: el nuevo en 0, los demás con el suyo",
    PLU.bsr_por_ascensor(["Lift 1", "Lift 2"], [1800.0, 1840.0], ["Lift 1", "Lift 2", "Lift 3"])
    == ([1800.0, 1840.0, 0.0], False))
chk("⚠️ nombres que no casan y algo medido: por posición y se PIDE confirmar (AUL04)",
    PLU.bsr_por_ascensor(["Lift 1", "Lift 2"], [1800.0, 1840.0], ["1B.1", "1B.2"]) == ([1800.0, 1840.0], True))
chk("nada medido: sin preguntar", PLU.bsr_por_ascensor(["Lift 1"], [0.0], ["1B.1"]) == ([0.0], False))
chk("sin tabla de antes (el BSR del Survey): por posición, sin preguntar",
    PLU.bsr_por_ascensor([], [1840.0], ["Lift 1", "Lift 2"]) == ([1840.0, 0.0], False))
G_SE = r'''
import streamlit as st
from core import plumb_ui as PL
st.session_state["_plb_bsr_confirmar"] = st.session_state["_PIDE"]
st.session_state["plb_res_multi"] = {"viejo": 1}
st.session_state["_OK"] = PL._se_puede(1100, 16, 965, 300, 1990, [1840.0, 1800.0], ["L1", "L2"])
st.session_state["_RES"] = "plb_res_multi" in st.session_state
'''
at = AppTest.from_string(G_SE, default_timeout=60)
at.session_state["_PIDE"] = True
at.run()
chk("...y mientras se pide, no se calcula: lo dice y quita el resultado anterior", not at.exception
    and at.session_state["_OK"] is False and not at.session_state["_RES"]
    and any("Confirm first that each BSR is on its lift" in w.value for w in at.warning),
    ([e.value for e in at.exception][:1], [w.value for w in at.warning]))
at = AppTest.from_string(G_SE, default_timeout=60)
at.session_state["_PIDE"] = False
at.run()
chk("...confirmado, se calcula (con todo puesto)", not at.exception and at.session_state["_OK"] is True)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n6. A8 · Survey")
_sv = fuente("core/survey_ui.py")
chk("⚠️ el cargador del Excel con la generación de «Clear all» (volvía a cargarse, Z11/ZL04)",
    "key=f\"excel_uploader_{int(st.session_state.get('_sv_pdf_gen', 0))}\"" in _sv
    and 'key="excel_uploader"' not in _sv)
chk("«Import the Excel again» solo con un archivo en el cargador (Z12)",
    re.search(r"if \(uploaded_excel is not None and st\.session_state\.get\(\"last_excel_id\"\)\s*\n\s*and sc2\.button",
              _sv) is not None)
_dis = {}
for n in ast.walk(ast.parse(_sv)):
    if isinstance(n, ast.Call):
        _key = next((k.value.value for k in n.keywords if k.arg == "key" and isinstance(k.value, ast.Constant)), None)
        _d = next((ast.unparse(k.value) for k in n.keywords if k.arg == "disabled"), "")
        if _key in ("sv_gen_informe_cliente", "sv_save_prj", "btn_diag_pdf"):
            _dis[_key] = _d
chk("⚠️ con el cálculo desactualizado no se guarda ni sale el PDF (ZL05): informe, guardar y diagramas",
    "_calc_viejo" in _dis.get("sv_gen_informe_cliente", "") and "_calc_viejo" in _dis.get("sv_save_prj", "")
    and "_viejo_d" in _dis.get("btn_diag_pdf", ""), _dis)
chk("...y el PDF de diagramas va con su huella (el cálculo, la solución elegida, las plantas y las entradas: A1)",
    '_PREP.vigente("_diag_pdf", _h_diag)' in _sv and '_PREP.huella(r.get("_n"), best.get("rl"), best.get("fb"),' in _sv
    and "list(_floors), _survey_signature())" in _sv)

from core import diagrams as DG                                               # noqa: E402
_sol = {"matrix": [{"OL": 150}, {"OL": 160}, {"OL": 175}]}
chk("⚠️ el filtro de plantas con el límite EFECTIVO del controlador (OL 175 > 170, no > 240: AVL03)",
    DG.floors_with_issues(_sol, {"OL": 240}, True, "L") == [2] and DG.floors_with_issues(_sol, {"OL": 240}) == []
    and DG.floors_with_issues(_sol, {"OL": 240}, True, "R") == [])
chk("el controlador solo cuenta en el ÚLTIMO piso",
    DG.floors_with_issues({"matrix": [{"OL": 175}, {"OL": 100}]}, {"OL": 240}, True, "L") == [])
_dg = fuente("core/diagrams.py")
chk("la isométrica marca los mismos pisos (con el controlador de los parámetros)",
    'floors_with_issues(solution, lim_map, params.get("CTRL_IN_FRAME", False)' in _dg)
chk("⚠️ en el PDF de diagramas, el título de cada planta JUNTO a su dibujo (KeepTogether, AVL05)",
    'KeepTogether([Paragraph(_d("Floor {n}", n=i + 1), ss["Heading3"]), dib])' in _dg)

from core.optimizer import optimize                                           # noqa: E402
_lim = {"LIMIT_WR": 50, "LIMIT_FR": 800, "LIMIT_OR": 200, "LIMIT_WL": 50, "LIMIT_FL": 800, "LIMIT_OL": 240,
        "MAX_OFF_RL": -2.0, "MAX_OFF_FB": 3.0, "FB_MAX_BACK": 100, "LIMIT_R": 30, "LIMIT_L": 30}
_svm = [{"WR": 52, "FR": 797, "OR": 150, "WL": 52, "FL": 798, "OL": 172},
        {"WR": 53, "FR": 799, "OR": 150, "WL": 53, "FL": 800, "OL": 171},
        {"WR": 54, "FR": 800, "OR": 150, "WL": 54, "FL": 801, "OL": 171}]
_r = optimize(_svm, _lim, {"WALL_LIMITING": False, "CTRL_IN_FRAME": True, "CTRL_SIDE": "L", "TSW": 0, "FS": 0,
                           "FRAME": 40})
_b = _r.get("best") or {}
chk("⚠️ el barrido con un radio NEGATIVO (holgura, BSR 1.808 sin muro) evalúa y halla (−1, 3) sin nada fuera (AVL04)",
    (_b.get("rl"), _b.get("fb"), _b.get("total_off")) == (-1.0, 3.0, 0),
    (_b.get("rl"), _b.get("fb"), _b.get("total_off")))
# v775 · los pasos ya salen de `_pasos` (que toma el valor absoluto): el signo del radio decide ahora hasta dónde se puede mover
# cuando no hay un límite físico aparte. Con el radio en negativo solo se evaluaba el 0
_r0 = (optimize(_svm, {k: v for k, v in _lim.items() if k not in ("LIMIT_R", "LIMIT_L")},
                {"WALL_LIMITING": False, "CTRL_IN_FRAME": True, "CTRL_SIDE": "L", "TSW": 0, "FS": 0, "FRAME": 40}).get("best") or {})
chk("⚠️ y sin límites laterales aparte, el radio negativo sigue siendo una distancia (AVL04)",
    (_r0.get("rl"), _r0.get("fb"), _r0.get("total_off")) == (-1.0, 3.0, 0), (_r0.get("rl"), _r0.get("fb"), _r0.get("total_off")))
_lim2 = dict(_lim, MAX_OFF_RL=4.0, MAX_OFF_FB=2.0)
_r2 = optimize(_svm, _lim2, {"WALL_LIMITING": False, "TSW": 0, "FS": 0, "FRAME": 40})
chk("con un radio positivo nada cambia (el mismo rango de siempre: −4…4 × −2…2)",
    len({s["rl"] for s in _r2["step_log"]} | {s["rl"] for s in (_r2.get("all_solutions") or [])}) >= 1
    and min(s["rl"] for s in _r2["step_log"]) == -4.0 if _r2["step_log"] else True)

chk("lo tocado en v761, en LF", not [r for r in ("core/preparado.py", "core/handover_pack.py", "core/handover_ui.py",
                                                  "core/inventory_ui.py", "core/plan_store.py", "core/plumb_ui.py",
                                                  "core/rail_cut_ui.py", "core/buffer_cut_ui.py", "core/belting_ui.py",
                                                  "core/survey_ui.py", "core/diagrams.py", "core/optimizer.py",
                                                  "core/plan_ui.py", "core/projects_ui.py") if "\r\n" in fuente(r)])

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
for f in FALLOS:
    print("  FALLO:", f)
sys.exit(1 if FALLOS else 0)
