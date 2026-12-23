# -*- coding: utf-8 -*-
"""v743 · A7–A9 de la validación de Codex del 13/12 (C:\\CopeX\\reportes_codex\\validacion_2026-12-13.md).

A7 · Buscar «alamo» no encontraba «Álamo» (Q07): cinco buscadores de pantalla solo pasaban a minúsculas y Library
     solo conocía siete letras. Ahora UNA regla, `core/busqueda.py` (NFD, sin marcas, `casefold`), en los siete.
A8 · To-do cortaba las hechas en 30 con «…and 1 older ones.» y la 31ª no se podía abrir (RL02): «Show all (n)».
     La misma forma (una lista cortada con un pie y sin manera de abrir el resto) en los partes diarios del campo
     (10) y de la oficina (25), Profitability → «to invoice» (12), Hours → jornadas largas (10), los botones de obra
     de los avisos de Expenses y Profitability (8), Expenses → gastos sin obra (30) y Locations → Pre-Start (10).
A9 · «Invoice $138» emitía una factura de $137.50: lo que PROMETE una cifra va con `theme.dinero_justo` (céntimos
     solo cuando los hay). Red: ningún botón de la app lleva `dinero(x, 0)` en su etiqueta (0, sin exentos).
"""
import ast
import glob
import os
import sys
import textwrap

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "campo000", "nombre": "Field Test", "rol": "field", "grupo": "cliente1"}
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


def func(rel, nombre):
    """El texto de la función `nombre` (la primera con ese nombre, a cualquier profundidad)."""
    src = fuente(rel)
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nombre:
            return ast.get_source_segment(src, n) or ""
    return ""


def func_con(rel, aguja):
    """El texto de la función MÁS INTERNA que contiene `aguja` (para las que no se sabe el nombre)."""
    src = fuente(rel)
    mejor = ""
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            s = ast.get_source_segment(src, n) or ""
            if aguja in s and (not mejor or len(s) < len(mejor)):
                mejor = s
    return mejor


# ═════════════════════════════════════════════════════════════════
sec("1. A7 · core/busqueda.py: una regla")
from core import busqueda as B                                    # noqa: E402
for _a, _b in (("Álamo", "alamo"), ("GRÚA", "grua"), ("Peñalolén", "penalolen"), ("Straße", "strasse"),
               ("Ça Va", "ca va"), ("Öst", "ost"), ("İstanbul", "istanbul"), (None, ""), (0, "0"), ("  x  ", "  x  ")):
    chk("normalizar(%r) = %r" % (_a, _b), B.normalizar(_a) == _b, B.normalizar(_a))
chk("contiene: «alamo» encuentra «Calle Álamo 12»", B.contiene("alamo", "Calle Álamo 12"))
chk("…y «ÁLAMO» encuentra «calle alamo» (los dos lados)", B.contiene("ÁLAMO", "calle alamo"))
chk("…mira TODOS los textos que se le pasan", B.contiene("bob", "PRJ-0001", None, "Bob's crane"))
chk("…una búsqueda vacía (o de espacios) lo encuentra todo", B.contiene("", "x") and B.contiene("   ", "x"))
chk("…y lo que no está, no", not B.contiene("grua", "Elevador", "Cliente"))
chk("…los espacios de lo buscado no cuentan", B.contiene("  alamo ", "Álamo"))

# ═════════════════════════════════════════════════════════════════
sec("2. A7 · los siete buscadores la usan")
_cli = func_con("core/clientes_ui.py", 'key="cli_q"')
chk("Contacts: `busqueda.contiene(_q, …)` sobre nombre, contacto, teléfono y email",
    'busqueda.contiene(_q, r["disp"], r["ContactName"], r["Phone"], r["Email"])' in _cli)
chk("…y el teléfono sin espacios sigue («0290001003» encuentra «02 9000 1003»)", "C.solo_digitos(r[\"Phone\"])" in _cli)
_inv = func_con("core/inventory_ui.py", 'key="inv_q"')
chk("Inventory: `busqueda.contiene(q, …)` sobre nombre, serie, marca, modelo, ID y ubicación",
    "busqueda.contiene(\n            q, *(a.get(k, \"\") for k in (\"Name\", \"Serial\", \"Brand\", \"Model\", \"ID\")), _ubic_txt(a))"
    in _inv, _inv[-1200:])
_arch = func_con("core/projects_ui.py", 'key=f"arch_q_{pid}"')
chk("Files de la obra: `busqueda.contiene(q, …)`",
    # v748 · CADUCADO: la oficina también encuentra un documento por el nombre de una revisión anterior
    "busqueda.contiene(q, e['nombre'], e['label'], e['resumen'], e['por'], e['por_n'],\n"
    "                                    *e.get(\"antes_nombres\", []))" in _arch)
_cart = func_con("core/projects_ui.py", "def _pasa_sin_ritmo(p)")
chk("la cartera de Projects: `busqueda.contiene(_ql, nombre, cliente, ID)`",
    "busqueda.contiene(_ql, p.get('Name', ''), p.get('Client', ''), _pid)" in _cart)
_cat = func_con("core/catalogo_ui.py", 'key="cat_q"')
chk("Catalogue: `busqueda.contiene(_q, …)`",
    "busqueda.contiene(_q, i.get('Name', ''), i.get('Category', ''), i.get('Description', ''))" in _cat)
from core import library as LB, home_ui as HU                     # noqa: E402
chk("Library (`_norm`) = la regla: «Ça», «à», «ö» ya se quitan (solo conocía 7 letras)",
    LB._norm("Ça À Öl Grúa") == "ca a ol grua" and "busqueda.normalizar" in func("core/library.py", "_norm"),
    LB._norm("Ça À Öl Grúa"))
chk("el buscador de arriba (`_norm_busq`) = la regla, y recorta espacios",
    HU._norm_busq("  GRÚA Straße ") == "grua strasse" and "busqueda.normalizar" in func("core/home_ui.py", "_norm_busq"))
for _m in ("clientes_ui", "inventory_ui", "projects_ui", "catalogo_ui"):
    _t = ast.parse(fuente("core/%s.py" % _m))
    chk("`from core import busqueda` en el ámbito de MÓDULO de %s (trampa 10)" % _m,
        any(isinstance(n, ast.ImportFrom) and n.module == "core" and any(a.name == "busqueda" for a in n.names)
            for n in _t.body))


def red_buscadores(src):
    """Cajas de búsqueda (`text_input` con «Search» en la etiqueta) cuyo texto se pasa a `.lower()`/`.casefold()`
    — directamente o tras `.strip()` — para compararlo: la forma de los cinco que no quitaban acentos."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Attribute) and n.attr in ("lower", "casefold"):
            v = n.value
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == "strip":
                v = v.func.value
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == "text_input":
                _lab = ast.dump(v.args[0]) if v.args else ""
                if "Search" in _lab:
                    out.append(n.lineno)
    return out


_malo = textwrap.dedent('''
    import streamlit as st
    q = st.text_input(t(":material/search: Search"), key="x_q").strip().lower()
    q2 = c1.text_input("Search", key="y_q").casefold()
    n = st.text_input(t("Name"), key="z").strip().lower()
''')
chk("la red SABE ver el caso malo (trampa 12): las 2 búsquedas, no el nombre", red_buscadores(_malo) == [3, 4],
    red_buscadores(_malo))
_red = {os.path.basename(p): red_buscadores(open(p, encoding="utf-8").read())
        for p in glob.glob(os.path.join(RAIZ, "core", "*.py")) + [os.path.join(RAIZ, "app.py")]}
_red = {k: v for k, v in _red.items() if v}
chk("⚠️ ninguna caja de búsqueda de la app pasa su texto a minúsculas para compararlo (0)", not _red, _red)

# ═════════════════════════════════════════════════════════════════
sec("3. A8 · To-do: «Show all (n)» bajo las hechas (AppTest, el módulo REAL y la hoja sustituida)")
FAKE = r'''
class HojaFalsa:
    def __init__(self, cab):
        self.cab, self.filas = list(cab), []
    def get_all_records(self, **k):
        return [dict(zip(self.cab, f + [""] * (len(self.cab) - len(f)))) for f in self.filas]
'''
APP = FAKE + r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
ss = st.session_state
st.session_state.setdefault("auth", {"usuario": "campo000", "nombre": "X", "rol": "field", "grupo": "cliente1"})
from core import auth, flash, tareas as T, tareas_ui as TU
if "_hoja" not in ss:
    ss["_hoja"], ss["_hojac"] = HojaFalsa(T.HEADERS), HojaFalsa(T.HEADERS_COM)
    ss["_hoja"].filas = list(ss["_ini"])
    ss["_hojac"].filas = list(ss.get("_inic", []))
T._ws = lambda: ss["_hoja"]
T._ws_com = lambda: ss["_hojac"]
T._records = lambda: ss["_hoja"].get_all_records()
T._registros_com = lambda: ss["_hojac"].get_all_records()
T._invalidate = T._invalidate_com = lambda: None
T.is_configured = lambda: True
auth.list_users = lambda grupo=None: [{"User": "campo000", "Name": "Carlos Campo"}]
flash.mostrar()
TU.render("PRJ-9", "cliente1", "campo000", gestor=False, key_prefix="fld")
'''


def hecha(i):
    """La i-ésima hecha: la 1 es la MÁS VIEJA (DoneAt 01/10), la 31 la más nueva."""
    return ["TSK-%02d" % i, "cliente1", "PRJ-9", "Hecha %d" % i, "campo000", "2026-09-01 09:00:00", "YES", "campo000",
            "2026-10-%02d 10:00:00" % i, "", "", ""]


def pantalla(n_hechas, comentario_en=None):
    at = AppTest.from_string(APP, default_timeout=90)
    at.session_state["_ini"] = [hecha(i) for i in range(1, n_hechas + 1)] + [
        ["TSK-99", "cliente1", "PRJ-9", "Pendiente", "campo000", "2026-09-01 09:00:00", "", "", "", "", "", ""]]
    if comentario_en:
        at.session_state["_inic"] = [["TKC-0001", "cliente1", "PRJ-9", comentario_en, "La tapa no cierra", "campo000",
                                      "2026-10-02 08:00:00", "", "", ""]]
    return at.run()


def hechas_pintadas(at):
    return sorted(c.key for c in at.checkbox if c.key and c.key.startswith("fld_tdd_PRJ-9_"))


def boton(at, key):
    return next((b for b in at.button if b.key == key), None)


def todo_txt(at):
    return [str(m.value) for m in at.markdown] + [str(c.value) for c in at.caption] + \
        [str(e.label) for e in list(at.expander) + list(at.status)]


_K = "fld_td_hechas_todas_PRJ-9"
at = pantalla(31, comentario_en="TSK-01")
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
chk("31 hechas: se pintan las 30 más nuevas", len(hechas_pintadas(at)) == 30
    and "fld_tdd_PRJ-9_TSK-01" not in hechas_pintadas(at), len(hechas_pintadas(at)))
_b = boton(at, _K)
chk("⚠️ y debajo, «Show all (31)» (el número = las que hay, como en Absences)", _b is not None
    and "Show all (31)" in str(_b.label), _b and _b.label)
chk("…sin el pie «…and 1 older ones.» que no llevaba a ningún sitio",
    not any("older ones" in x for x in todo_txt(at)), [x for x in todo_txt(at) if "older" in x])
_b.click()
at.run()
chk("⚠️ pulsado: las 31, también la más vieja (TSK-01)", len(hechas_pintadas(at)) == 31
    and "fld_tdd_PRJ-9_TSK-01" in hechas_pintadas(at), len(hechas_pintadas(at)))
chk("…con su comentario: se puede abrir y leer (RL02: «ni ella ni sus comentarios»)",
    "Comments (1)" in todo_txt(at) or any("La tapa no cierra" in x for x in todo_txt(at)),
    [x for x in todo_txt(at) if "Comment" in x][:5])
chk("…y el botón ya no está", boton(at, _K) is None)
chk("…sin excepción", not at.exception, [e.value for e in at.exception][:1])
at.run()
chk("sigue abierta en la pasada siguiente (la marca vive en la sesión)", len(hechas_pintadas(at)) == 31)
at = pantalla(30)
chk("con 30 justas, sin botón (no hay nada escondido)", boton(at, _K) is None and len(hechas_pintadas(at)) == 30)
_tu = fuente("core/tareas_ui.py")
chk("la marca de la sesión no se llama `_x_nuevo` ni `_x_open` (trampa 43)",
    '_tk = f"_td_hechas_todas_{kp}_{pid}"' in _tu)

# ═════════════════════════════════════════════════════════════════
sec("4. La misma forma en otros siete sitios: lo que se ENSEÑA se puede abrir")
_fld = func_con("core/daily_log_ui.py", "_mios = DL.partes(pid)")
chk("partes del campo: la lista visible (`_vis`, 10 o todos) es la que procesan «Read it again» y «Tell the office»",
    all(x in _fld for x in ("_relectura(pid, usuario, _vis)", "_avisar(pid, grupo, usuario, _vis)",
                            "_leer_pendientes(pid, usuario, _vis)", "for r in _vis:")), _fld[-1500:])
chk("…y «Show all (n)» si hay más", 'st.button(t("Show all ({n})", n=len(_mios)), key=f"{key_prefix}_dl_todos_{pid}")'
    in _fld)
chk("…sin ninguna llamada a la lista CORTA (`_mios[:10]`) fuera de `_vis`",
    _fld.count("_mios[:10]") == 1 and "_vis = _mios if st.session_state.get(_tk) else _mios[:10]" in _fld)
_ofi = func_con("core/daily_log_ui.py", "_leer_pendientes(pid, _u, _vis, oficina=True)")
chk("partes en la oficina: 25 o todos, con «Show all (n)»",
    "_vis = _p if st.session_state.get(_tk) else _p[:25]" in _ofi and "for r in _vis:" in _ofi
    and 'st.button(t("Show all ({n})", n=len(_p)), key=f"{key_prefix}_dl_todos_{pid}")' in _ofi
    and _ofi.count("_p[:25]") == 1)
_ren = fuente("core/projects_ui.py")
chk("Profitability → «to invoice»: 12 o todas, con «Show all (n)»",
    '_pv = _pend if st.session_state.get("_rent_pdt_todas") else _pend[:12]' in _ren and "for r in _pv:" in _ren
    and 'st.button(t("Show all ({n})", n=len(_pend)), key="rentfac_todas")' in _ren)
chk("Hours → jornadas largas: 10 o todas, con «Show all (n)» (cada una con su «Fix it»)",
    'for j in (_lg if st.session_state.get("_gh_largas_todas") else _lg[:10]):' in _ren
    and 'st.button(t("Show all ({n})", n=len(_lg)), key="gh_largas_todas")' in _ren)
_bo = func("core/projects_ui.py", "_botones_obras")
chk("Expenses/Profitability → los botones de obra de cada aviso: 8 o todos, con «Show all (n)»",
    'enumerate(items if st.session_state.get(_tk) else items[:8])' in _bo
    and 'st.button(\n            t("Show all ({n})", n=len(items)), key=f"{pref}_todas", type="tertiary")' in _bo, _bo[-700:])
chk("Expenses → gastos sin obra por asignar: 30 o todos, con «Show all (n)» (cada uno con su «Assign»)",
    '(_orf if st.session_state.get("_ge_huerf_todas") else _orf[:30])' in _ren
    and 't("Show all ({n})", n=len(_orf)), key="ge_huerf_todas")' in _ren)
chk("Locations → los Pre-Start del sitio: 10 o todos, con «Show all (n)»",
    '(regs if st.session_state.get(_tk) else regs[:10])' in _ren
    and 't("Show all ({n})", n=len(regs)), key=f"loc_ps_todas_{pid}")' in _ren)
_pies = {}
for p in glob.glob(os.path.join(RAIZ, "core", "*.py")):
    s = open(p, encoding="utf-8").read()
    for frase in ("…and {n} older ones.", "… and {n} more.", "…and {n} more.", "and {n} older ones"):
        if frase in s:
            _pies.setdefault(os.path.basename(p), []).append(frase)
chk("⚠️ en toda la app ningún pie «…and N older ones.» / «… and N more.» sin destino (0)", not _pies, _pies)

# ═════════════════════════════════════════════════════════════════
sec("5. A9 · theme.dinero_justo: céntimos solo cuando los hay")
from core import theme as T                                       # noqa: E402
for _v, _e in ((137.5, "\\$137.50"), (138, "\\$138"), (138.0, "\\$138"), ("137.50", "\\$137.50"), (137.999, "\\$138"),
               (1234.05, "\\$1,234.05"), (-12.5, "-\\$12.50"), (0.004, "\\$0"), (None, "\\$0"), ("abc", "\\$0"),
               (39000, "\\$39,000")):
    chk("dinero_justo(%r) = %s" % (_v, _e.replace("\\", "")), T.dinero_justo(_v) == _e, T.dinero_justo(_v))
chk("html=True, sin el escape (dentro de HTML la barra se vería)", T.dinero_justo(65.5, html=True) == "$65.50")
_man = open(os.path.join(RAIZ, "..", "IDENTIDAD_VISUAL.md"), encoding="utf-8").read()
chk("el manual de identidad la lleva (pieza nueva del kit, en el mismo commit)", "`theme.dinero_justo`" in _man)


def red_botones(src):
    """Botones cuya etiqueta lleva `dinero(x, 0)` / `dinero_html(x, 0)`: la cifra redondeada en lo que PROMETE."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in (
                "button", "download_button", "link_button", "popover"):
            lab = n.args[0] if n.args else next((k.value for k in n.keywords if k.arg == "label"), None)
            for m in (ast.walk(lab) if lab is not None else ()):
                if isinstance(m, ast.Call) and isinstance(m.func, (ast.Attribute, ast.Name)) \
                        and (m.func.attr if isinstance(m.func, ast.Attribute) else m.func.id) in ("dinero", "dinero_html") \
                        and len(m.args) >= 2 and isinstance(m.args[1], ast.Constant) and m.args[1].value == 0:
                    out.append(n.lineno)
    return out


_malo = textwrap.dedent('''
    if st.button(t("Invoice {x}", x=T.dinero(_pend, 0)), key="a"):
        pass
    if c.button(f"{n} · {T.dinero_html(v, 0)}", key="b"):
        pass
    if st.button(t("Invoice {x}", x=T.dinero_justo(_pend)), key="c"):
        pass
    st.caption(T.dinero(v, 0))
''')
chk("la red SABE ver el caso malo (trampa 12): los 2 botones, no el justo ni el pie", red_botones(_malo) == [2, 4],
    red_botones(_malo))
_rb = {os.path.basename(p): red_botones(open(p, encoding="utf-8").read())
       for p in glob.glob(os.path.join(RAIZ, "core", "*.py")) + [os.path.join(RAIZ, "app.py")]}
_rb = {k: v for k, v in _rb.items() if v}
chk("⚠️ ningún botón de la app promete una cifra redondeada (0, sin exentos)", not _rb, _rb)
_jb = fuente("core/jobs_ui.py")
chk("Jobs: «Close and invoice {x}» e «Invoice {x}» con céntimos si los hay",
    'Close and invoice {x}", x=T.dinero_justo(F.precio_trabajo(job))' in _jb
    and 'Invoice {x}", x=T.dinero_justo(_pend)' in _jb)
chk("…y las cifras de la ficha (precio, coste, ganancia, facturado, «to invoice») igual, por coherencia",
    all(x in _jb for x in ('T.dinero_justo(precio) if precio or J.sin_cargo(job) else "—"', "T.dinero_justo(gan) if precio",
                           "T.dinero_justo(fact)", "T.dinero_justo(max(0.0, precio - fact))")))
chk("…la tarifa por persona también (65.50/h salía «$66/h»)", 'T.dinero_justo(x.get("tarifa"), html=True)' in _jb)
_jr = [ln.strip() for ln in _jb.splitlines() if ("dinero(" in ln or "dinero_html(" in ln) and ", 0)" in ln]
chk("…y en Jobs solo queda redondeado el total de la LISTA (un resumen, no promete nada)",
    _jr == ['e.markdown("**%s**" % T.dinero_html(_x.get("total", 0), 0), unsafe_allow_html=True)'], _jr)
_nu = fuente("core/necesita_ui.py")
chk("el Home (Needs you today): «Close and invoice {x}» y el precio de su línea, con céntimos si los hay",
    'Close and invoice {x}", x=T.dinero_justo(_pr)' in _nu and 'T.dinero_justo(_pr) if _pr > 0 else ""' in _nu)

print("\n" + ("TODO OK · %d ok · 0 FALLOS" % N_OK if not FALLOS else "%d FALLO(S): %s" % (len(FALLOS), FALLOS)))
sys.exit(1 if FALLOS else 0)
