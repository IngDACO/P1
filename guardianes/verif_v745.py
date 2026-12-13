# -*- coding: utf-8 -*-
"""v745 · D3 de la validación de Codex del 13/12 (y B4): Contacts en el móvil.

Q08 de Codex: a 390 px la lista de clientes era una tabla con scroll propio — Client · Active · Projects a la vista y el
contacto, el teléfono y el correo fuera, a la derecha —, y para llamar había que abrir la ficha, donde el teléfono, el
correo y «See the address on the map» estaban DEBAJO del formulario (~820 px del nombre).
Lo decidido (maqueta en C:\\CopeX\\diseno\\contactos, aprobada el 13/12):
- en una caja estrecha (≤ 640 px, el ancho de la CAJA, no de la pantalla), la lista en TARJETAS: el nombre (abre la
  ficha), la persona de contacto, cómo van sus obras y Call · Email · Map, cada una solo si hay dato; 15 y «Show all»;
- por encima, la tabla de siempre (v602);
- en la ficha, Call · Email · Map bajo el nombre, a cualquier ancho (y ya no debajo del formulario).
"""
import ast
import os
import re
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402,F401
from streamlit.testing.v1 import AppTest                          # noqa: E402

FALLOS, N_OK = [], 0


def chk(q, cond, det=""):
    global N_OK
    if cond:
        N_OK += 1
        print("  ok   %s" % q)
    else:
        FALLOS.append(q)
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:500]) if det != "" else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


def fuente(rel):
    with open(os.path.join(RAIZ, rel.replace("/", os.sep)), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def func(src, nombre):
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nombre:
            return n
    return None


from core import clientes_ui as CU                                  # noqa: E402
from core import theme as T                                         # noqa: E402

_CU = fuente("core/clientes_ui.py")

# ═════════════════════════════════════════════════════════════════
sec("1. Call · Email · Map (`acciones_html`)")
_a = CU.acciones_html("02 9000 1001", "sarah@meridian.example", "12 Smith St, Sydney NSW")
chk("⚠️ la sonda sabe ver un NO: sin datos, nada (ni la caja)", CU.acciones_html("", "", "") == "")
chk("las tres, en este orden: Call · Email · Map",
    _a.index('href="tel:') < _a.index('href="mailto:') < _a.index("google.com/maps"), _a)
chk("Call: los DÍGITOS del teléfono («02 9000 1001» → tel:0290001001), en azul lleno",
    '<a class="cpx-act prim" href="tel:0290001001">' in _a, _a)
chk("…con el «+» si lo llevaba", 'href="tel:+61400000001"' in CU.acciones_html("+61 400 000 001"))
chk("Email: el texto del enlace es una PALABRA, nunca la dirección (un <a> con el email de texto: enlace vacío, v603)",
    re.search(r'href="mailto:sarah@meridian\.example">.*?Email</a>', _a) is not None
    and ">sarah@meridian.example<" not in _a, _a)
chk("…y un email no válido («driver 1») no da acción", "mailto:" not in CU.acciones_html("", "driver 1", ""))
chk("Map: la dirección en Google Maps, en otra pestaña",
    'href="https://www.google.com/maps/search/?api=1&amp;query=12%20Smith%20St%2C%20Sydney%20NSW" target="_blank"' in _a,
    _a)
_raro = CU.acciones_html("", "", 'Shop 3 "Ground" <b>')
chk("una dirección con comillas o «<» no rompe el atributo (va codificada)", '"Ground"' not in _raro
    and "<b>" not in _raro and "%22Ground%22" in _raro, _raro)
chk("solo lo que hay: un teléfono sin email ni dirección → solo Call",
    CU.acciones_html("02 9000 1001").count("<a ") == 1)
chk("iconos en HTML (`theme.icono`), no `:material/…:` (dentro de HTML sale como texto)",
    ":material/" not in _a and "Material Symbols Rounded" in _a)
# ⚠️ Una sola palabra se le escapa a la red de textos de verif_v571 (pide frase): aquí, por la FORMA
_ah = func(_CU, "acciones_html")
_sin_t = [ast.unparse(n) for n in ast.walk(_ah) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "escape"
          and n.args and isinstance(n.args[0], ast.Constant)] if _ah else ["(no está)"]
chk("las tres etiquetas, traducibles: `t('Call')`, `t('Email')`, `t('Map')`, ninguna fija",
    not _sin_t and all("t('%s')" % x in ast.unparse(_ah) for x in ("Call", "Email", "Map")), _sin_t)

# ═════════════════════════════════════════════════════════════════
sec("2. El CSS: tarjetas o tabla por el ancho de la CAJA (`@container`), con la escala de la app")
_css = CU._css_contactos()
chk("la caja de la lista es el contenedor (no la pantalla: con el menú abierto mide 650 a 1024 y 394 a 768)",
    ".st-key-cpx_clis_tabla{container-type:inline-size;container-name:clis}" in _css and "@media" not in _css)
chk("⚠️ ≤ 640: se oculta la tabla; ≥ 641: se ocultan las tarjetas (nunca las dos, nunca ninguna)",
    "@container clis (max-width:640px){.st-key-cpx_clis_wide{display:none!important}}" in _css
    and "@container clis (min-width:641px){.st-key-cpx_clis_cards{display:none!important}}" in _css, _css[:400])
_fs = {int(x) for x in re.findall(r"font-size:(\d+)px", _css)}
chk("tamaños de letra de la escala (`theme.ESCALA_FS`)", _fs and _fs <= set(T.ESCALA_FS), _fs)
chk("lo que se toca: el nombre ≥ 36 px, Call · Email · Map 40",
    "min-height:36px!important" in _css and "min-height:40px" in _css)
chk("sin comentarios dentro del CSS (trampa 61)", "/*" not in _css)

# ═════════════════════════════════════════════════════════════════
sec("3. Las tarjetas (AppTest, la función REAL)")
APP = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import clientes_ui as CU
def fila(i, **k):
    r = {"key": "c%d" % i, "disp": "Client %02d" % i, "ficha": True, "cid": "CLI-%d" % i, "archivado": False,
         "ContactName": "", "Phone": "", "Email": "", "Address": "", "total": 0, "activos": 0, "av": 0.0,
         "hrs": 0.0, "cost": 0.0, "al": 0}
    r.update(k)
    return r
rows = [fila(0, disp="Meridian *Property* Group", ContactName="Sarah <Mitchell>", Phone="02 9000 1001",
             Email="sarah@meridian.example", Address="12 Smith St, Sydney NSW", total=5, activos=5, av=35.0, al=2),
        fila(1, ficha=False, cid="", disp="From projects only", total=1, av=0.5),
        fila(2, disp="No contact yet", Email="driver 1"),
        fila(3, disp="Old client", archivado=True)] + [fila(i) for i in range(4, 17)]
st.session_state["_sel"] = CU._tarjetas_clientes(rows)
'''
at = AppTest.from_string(APP, default_timeout=60).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_ab = [b for b in at.button if str(b.key or "").startswith("cli_card_open_")]
chk("⚠️ 15 tarjetas de 17, y «Show all (17)»", len(_ab) == 15 and any(
    b.key == "cli_cards_all" and "Show all (17)" in str(b.label) for b in at.button), (len(_ab), [b.key for b in at.button][:3]))
chk("el nombre, tal cual (un «*» no se pinta como cursiva) y con «›»",
    str(_ab[0].label) == r"Meridian \*Property\* Group  ›", _ab[0].label)
# ⚠️ la sonda: el <style> también lleva «cpx-card-l» (su regla), así que se busca el ELEMENTO, no la palabra
_es_linea = (lambda v: '<div class="cpx-card-l">' in v and not v.lstrip().startswith("<style>"))
_md = [str(m.value) for m in at.markdown if _es_linea(str(m.value))]
chk("una línea de datos por tarjeta, en HTML", len(_md) == 15 and all(m.proto.allow_html for m in at.markdown
                                                                         if _es_linea(str(m.value))), len(_md))
_m0 = _md[0] if _md else ""
chk("la persona de contacto, escapada («<Mitchell>» no se la traga el navegador)", "Sarah &lt;Mitchell&gt;" in _m0, _m0)
chk("cómo van sus obras: «5 active» en verde, «5 projects · 35% done» y «2 open alerts» en rojo",
    "5 active" in _m0 and T.VERDE in _m0 and "5 projects · 35% done" in _m0 and "2 open alerts" in _m0
    and T.ROJO in _m0, _m0)
chk("y Call · Email · Map con sus datos", 'href="tel:0290001001"' in _m0 and "mailto:sarah@meridian.example" in _m0
    and "12%20Smith%20St" in _m0, _m0)
_m1 = _md[1] if len(_md) > 1 else ""
chk("sin ficha: «No record yet: it comes from its projects», y sin acciones", "No record yet: it comes from its projects"
    in _m1 and "cpx-acts" not in _m1, _m1)
chk("⚠️ el avance de 0,5 % dice «<1% done» (escapado en HTML), nunca «0%»", "&lt;1% done" in _m1, _m1)
_m2 = _md[2] if len(_md) > 2 else ""
chk("con ficha y sin persona: «No contact person saved»; un email no válido no da «Email»",
    "No contact person saved" in _m2 and "mailto:" not in _m2 and "No active projects" in _m2, _m2)
chk("la archivada lo dice", "Archived" in (_md[3] if len(_md) > 3 else ""))
_ab[0].click()
at.run()
chk("⚠️ tocar el nombre devuelve SU fila (la ficha se abre con ella)", at.session_state["_sel"] == 0, at.session_state["_sel"])
[b for b in at.button if b.key == "cli_cards_all"][0].click()
at.run()
chk("«Show all» las enseña todas", len([b for b in at.button if str(b.key or "").startswith("cli_card_open_")]) == 17
    and not [b for b in at.button if b.key == "cli_cards_all"])
chk("la marca no se llama `_x_nuevo` ni `_x_open` (trampa 43)", at.session_state["_cli_cards_all"] is True)

# ═════════════════════════════════════════════════════════════════
sec("4. La lista entera: tabla Y tarjetas, y tocar una tarjeta abre su ficha (AppTest, `render_contactos`)")
APP2 = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "X", "rol": "administrator", "grupo": "cliente1"})
from core import clientes_ui as CU, clientes as C, projects as P, alerts, expenses
_F = [{"ID": "CLI-1", "Name": "Meridian Property Group", "ContactName": "Sarah Mitchell", "Phone": "02 9000 1001",
       "Email": "sarah@meridian.example", "Address": "12 Smith St, Sydney NSW", "Active": "SI"},
      {"ID": "CLI-2", "Name": "Ryde Retail Holdings", "ContactName": "Priya Shah", "Phone": "02 9000 1003",
       "Email": "", "Address": "", "Active": "SI"}]
C.is_configured = lambda: True
C.list_clientes = lambda g, incluir_inactivos=False: list(_F)
P.list_projects = lambda grupo=None, **k: [{"ID": "PRJ-1", "Name": "Tower L1", "Client": "Meridian Property Group",
                                             "ClientID": "CLI-1", "Status": "In progress", "Progress": 40}]
P.project_hours_bulk = lambda g: {}
alerts.is_configured = lambda: False
expenses.is_configured = lambda: False
CU.render_contactos("cliente1")
'''
at = AppTest.from_string(APP2, default_timeout=60).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
chk("la tabla sigue (para la tableta y el escritorio)", len(at.dataframe) == 1)
_ab = [b for b in at.button if str(b.key or "").startswith("cli_card_open_")]
chk("…y las tarjetas, una por cliente, en el MISMO orden que la tabla (activas primero, v602)",
    [str(b.label) for b in _ab] == ["Meridian Property Group  ›", "Ryde Retail Holdings  ›"], [str(b.label) for b in _ab])
_ab[1].click()
at.run()
chk("⚠️ tocar «Ryde Retail Holdings» abre SU ficha (por su ID)", at.session_state["_cli_open"] == "CLI-2",
    at.session_state["_cli_open"] if "_cli_open" in at.session_state else None)
_mf = [m for m in at.markdown if "cpx-acts-ficha" in str(m.value)]
chk("⚠️ la ficha: Call bajo el nombre (Ryde no tiene email ni dirección: solo Call)",
    len(_mf) == 1 and 'href="tel:0290001003"' in str(_mf[0].value) and "mailto:" not in str(_mf[0].value)
    and "google.com/maps" not in str(_mf[0].value), [str(m.value)[:200] for m in _mf])
_tit = [i for i, m in enumerate(at.markdown) if "## :material/apartment: Ryde Retail Holdings" in str(m.value)]
_acc = [i for i, m in enumerate(at.markdown) if "cpx-acts-ficha" in str(m.value)]
chk("…justo DEBAJO del nombre (lo siguiente que se pinta)", _tit and _acc and _acc[0] == _tit[0] + 1, (_tit, _acc))
chk("…con su estilo (la ficha no pasa por la lista: sin él, tres enlaces sueltos)",
    _mf and "<style>" in str(_mf[0].value) and ".cpx-act{" in str(_mf[0].value))
chk("y ya no debajo del formulario: ni «See the address on the map» ni el teléfono en texto",
    not any("See the address on the map" in str(m.value) or ":material/call:" in str(m.value) for m in at.markdown))

# ═════════════════════════════════════════════════════════════════
sec("5. El código: dónde va cada pieza")
_rc = func(_CU, "render_contactos")
_con = [n for n in ast.walk(_rc) if isinstance(n, ast.With) and any(
    isinstance(i.context_expr, ast.Call) and any(k.arg == "key" and getattr(k.value, "value", "") == "cpx_clis_tabla"
                                                 for k in i.context_expr.keywords) for i in n.items)]
_dentro = ast.unparse(_con[0]) if _con else ""
chk("en la caja de la lista: la tabla y DESPUÉS las tarjetas; lo tocado en una u otra abre la ficha",
    len(_con) == 1 and _dentro.find("_sel = _tabla_clientes(rows)") < _dentro.find("_selt = _tarjetas_clientes(rows)")
    and re.search(r"_selt = _tarjetas_clientes\(rows\)\n\s+if _sel is None:\n\s+_sel = _selt\b", _dentro) is not None
    and _dentro.find("_sel = _tabla_clientes(rows)") > 0, _dentro[-400:])
_tc = ast.unparse(func(_CU, "_tabla_clientes"))
chk("la tabla, dentro de `cpx_clis_wide` (lo que el CSS oculta)",
    "with st.container(key='cpx_clis_wide'):\n        _ev = st.dataframe(" in _tc)
_dc = ast.unparse(func(_CU, "_detalle_cliente"))
chk("la ficha: `_acciones_ficha(f)` justo tras el nombre", "st.markdown(f'## :material/apartment: {disp}')\n    "
    "_acciones_ficha(f)" in _dc)
_nom = {n.id for n in ast.walk(ast.parse(_CU)) if isinstance(n, ast.Name)} | \
    {n.name for n in ast.walk(ast.parse(_CU)) if isinstance(n, ast.FunctionDef)}
_cad = [n.value for n in ast.walk(ast.parse(_CU)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
chk("sin restos: ni `_contactar` ni «See the address on the map» (AST, no comentarios)",
    "_contactar" not in _nom and not any("See the address on the map" in c for c in _cad))
chk("las filas de la lista llevan la dirección (para «Map»)", '"Address": f.get("Address", "")' in _CU)

print("\n" + ("TODO OK · %d ok · 0 FALLOS" % N_OK if not FALLOS else "%d FALLO(S): %s" % (len(FALLOS), FALLOS)))
sys.exit(1 if FALLOS else 0)
