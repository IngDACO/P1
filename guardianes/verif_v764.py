# -*- coding: utf-8 -*-
"""v764 · informes de Codex del 21/12 (4ª de v761–v769): cotizaciones (A6), órdenes (A7), D2 y la trampa 63.

Trampa 63  una pantalla que PARA la app (`st.stop()`: la entrada, la expulsión, la puerta del contacto) no limpia el
           estado de los controles; al volver, el navegador los recrea con su valor por defecto y el servidor sigue con
           el de antes (Codex W12/W15: «Tax 0» con el 7,5 % guardado). `estado_vivo.al_parar` los suelta en la primera
           pasada de esa pantalla; el Survey ya no para (`return False`); una red: ningún `st.stop()` nuevo sin la cura.
A6a  con cambios sin guardar no se ofrece el PDF (es el de lo guardado).
A6b  ni se guarda ni se envía una cotización sin una línea con importe (`Q.sin_importe`).
A6c  el impuesto del ALTA entra en su borrador (sin `value=`), y el del borrador ya creado, con la nota, tiene su respaldo
     (`_cot_ed_<ID>`), como las líneas.
A6d  la cantidad escala desde lo de UNA unidad sin redondear (`costo_unit_x`, `horas_unit`, `ganancia_unit`).
A6e  «Refresh prices» cambia solo importes (y horas): concepto, descripción, tipo y unidad se quedan; un artículo que
     cambió de TIPO no se toca; y con cambios sin guardar pide guardarlos antes.
A6f  lo desactualizado mira también las HORAS de un servicio.
A7   el gasto de una orden: lo RECIBIDO (`ReceivedAmount`) y el SUYO (`gasto_de_la_orden`, no el mayor «G-»).
D2   una orden igual a una de hace minutos: se PREGUNTA antes de crearla.

Sin red ni escrituras: sustitutos guardados al principio y devueltos al acabar (trampa 48).
"""
import ast
import io
import json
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


def _ss(a, k, d=None):
    try:
        return a.session_state[k]
    except KeyError:
        return d


import streamlit                                                               # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import quotes as Q, catalogo as CAT, orders as O                     # noqa: E402
from core import expenses as E                                                 # noqa: E402
from core import auditoria, clock                                              # noqa: E402
from datetime import datetime                                                  # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(streamlit, "data_editor")
guarda(Q, "_ws", "_fila", "_set", "_invalidate", "get_cotizacion", "guardar_lineas", "_records", "desactualizadas")
guarda(CAT, "get_item", "list_items", "etiqueta_items")
guarda(O, "_ws", "_fila", "_set", "_invalidate", "_crear_gasto", "gasto_de_la_orden", "_next_id")
guarda(E, "add", "_records", "delete")
guarda(auditoria, "registrar")
guarda(clock, "now")
auditoria.registrar = lambda *a, **k: None            # `set_estado` audita: aquí no se escribe nada
clock.now = lambda *a, **k: datetime(2026, 12, 21, 10, 0)


def U(x):
    return "\n".join(ast.unparse(s) for s in x) if isinstance(x, list) else ast.unparse(x)

try:
    # ══ Trampa 63 ═══════════════════════════════════════════════════════════════════════════════════
    print("Trampa 63 · la pantalla que PARA la app suelta los controles")
    ENT = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import estado_vivo as EV
if "auth" not in st.session_state:
    if st.session_state.get("_CURA", True):
        st.session_state["_SOLTADAS"] = EV.al_parar(EV.ENTRADA)
    st.text_input("User", key="login_user")
    if st.button("Sign in", key="entrar"):
        st.session_state["auth"] = {"usuario": st.session_state.get("_QUIEN", "ana")}
        st.rerun()
    st.stop()
EV.de_la_cuenta(st.session_state.auth["usuario"])
EV.pasada()
if st.session_state.auth["usuario"] == "ana":
    st.session_state["_cot_open"] = "COT-1"
if "cot_imp_X" not in st.session_state:
    st.session_state["cot_imp_X"] = 7.5
st.number_input("Tax %%", key="cot_imp_X", min_value=0.0)
st.number_input("LFKK", key="rc_lfkk", min_value=0.0)
st.session_state["_CTL"] = sorted(EV._claves_de_controles() or ["<None>"])
if st.button("Sign out", key="salir"):
    del st.session_state["auth"]
    st.rerun()
''' % RAIZ
    from core import estado_vivo as EV

    def _ent(cura=True):
        a = AppTest.from_string(ENT, default_timeout=60)
        a.session_state["_CURA"] = cura
        a.run()
        a.button(key="entrar").click()
        a.run()
        a.run()
        a.number_input(key="cot_imp_X").set_value(3.0)
        a.number_input(key="rc_lfkk").set_value(1200.25)
        a.run()
        a.button(key="salir").click()
        a.run()
        return a

    chk("la regla de las entradas: «rc_lfkk» es de una herramienta y «cot_imp_X» no",
        EV.es_entrada("rc_lfkk") and not EV.es_entrada("cot_imp_X"))
    s0 = _ent(cura=False)
    chk("(sonda) SIN la cura, la pasada PARADA de la entrada deja el impuesto en el servidor (la trampa existe)",
        not s0.exception and _ss(s0, "cot_imp_X") == 3.0, ([e.value for e in s0.exception][:1], _ss(s0, "cot_imp_X")))
    s0.button(key="entrar").click()
    s0.run()
    chk("(sonda) …y al volver a entrar NO se le manda al navegador (`set_value` falso): el navegador pintaría su "
        "valor por defecto", s0.number_input(key="cot_imp_X").proto.set_value is False,
        s0.number_input(key="cot_imp_X").proto.set_value)
    a = _ent(cura=True)
    chk("con la cura, la primera pasada de la entrada SUELTA el impuesto (un control)", not a.exception
        and _ss(a, "cot_imp_X") is None and int(_ss(a, "_SOLTADAS", 0)) >= 1,
        ([e.value for e in a.exception][:1], _ss(a, "cot_imp_X"), _ss(a, "_SOLTADAS")))
    chk("…y deja los datos de trabajo (lo abierto) y lo tecleado en una herramienta",
        _ss(a, "_cot_open") == "COT-1" and _ss(a, "rc_lfkk") == 1200.25, (_ss(a, "_cot_open"), _ss(a, "rc_lfkk")))
    a.text_input(key="login_user").set_value("bob")
    a.run()
    chk("las pasadas SIGUIENTES de la entrada no sueltan nada (lo tecleado en el usuario se queda)",
        a.text_input(key="login_user").value == "bob" and int(_ss(a, "_SOLTADAS", -1)) == 0,
        (a.text_input(key="login_user").value, _ss(a, "_SOLTADAS")))
    a.button(key="entrar").click()
    a.run()
    _w = a.number_input(key="cot_imp_X")
    chk("⚠️ al volver a entrar, el impuesto se SIEMBRA otra vez y se le MANDA al navegador (7,5, `set_value`)",
        not a.exception and _w.value == 7.5 and _w.proto.set_value is True, (_w.value, _w.proto.set_value))
    chk("…y lo de la herramienta sigue (1200.25)", a.number_input(key="rc_lfkk").value == 1200.25,
        a.number_input(key="rc_lfkk").value)
    chk("`_claves_de_controles` sabe leer qué claves son de un control en esta versión de Streamlit",
        "cot_imp_X" in (_ss(a, "_CTL") or []) and "_cot_open" not in (_ss(a, "_CTL") or []), _ss(a, "_CTL"))
    a.button(key="salir").click()
    a.run()
    chk("salir OTRA vez vuelve a soltar (la marca se quitó al entrar)", _ss(a, "cot_imp_X") is None
        and int(_ss(a, "_SOLTADAS", 0)) >= 1, (_ss(a, "cot_imp_X"), _ss(a, "_SOLTADAS")))
    a.session_state["_QUIEN"] = "beto"
    a.button(key="entrar").click()
    a.run()
    chk("entra OTRA cuenta: v535 sigue borrando los datos de trabajo y lo de las herramientas",
        _ss(a, "_cot_open") is None and a.number_input(key="rc_lfkk").value == 0.0,
        (_ss(a, "_cot_open"), a.number_input(key="rc_lfkk").value))

    CON = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import estado_vivo as EV
st.session_state.setdefault("auth", {"usuario": "ana"})
EV.de_la_cuenta("ana")
if st.session_state.get("_FALTA"):
    st.session_state["_SOLTADAS"] = EV.al_parar(EV.CONTACTO)
    st.button("check again", key="contacto_listo")
    st.stop()
EV.seguir(EV.CONTACTO)
st.text_area("Nota", key="nota_x")
''' % RAIZ
    c = AppTest.from_string(CON, default_timeout=60)
    c.run()
    c.text_area(key="nota_x").set_value("hola")
    c.run()
    c.session_state["_FALTA"] = True
    c.run()
    _s1 = _ss(c, "_SOLTADAS")
    c.run()
    chk("la puerta del contacto: suelta en su primera pasada (aunque `de_la_cuenta` corra antes) y no en la siguiente",
        not c.exception and int(_s1 or 0) >= 1 and int(_ss(c, "_SOLTADAS", -1)) == 0 and _ss(c, "nota_x") is None,
        (_s1, _ss(c, "_SOLTADAS"), _ss(c, "nota_x")))
    c.session_state["_FALTA"] = False
    c.run()
    c.session_state["_FALTA"] = True
    c.run()
    chk("…y al volver a ella tras `seguir`, otra vez", int(_ss(c, "_SOLTADAS", 0)) >= 1, _ss(c, "_SOLTADAS"))

    # app.py: la cura, en su sitio
    _app = fuente("app.py")
    _app_sc = sin_comentarios(_app)
    _i_cura = _app.find("_ev_entrada.al_parar(_ev_entrada.ENTRADA)")
    _i_login = _app.find("if not render_login():")
    _blk = _app[max(0, _i_cura - 160):_i_cura]
    chk("app.py: `al_parar(ENTRADA)` bajo `if \"auth\" not in st.session_state`, ANTES de `render_login()`",
        0 < _i_cura < _i_login and 'if "auth" not in st.session_state:' in _blk, (_i_cura, _i_login, _blk))
    _t = ast.parse(_app)
    _ifc = [n for n in ast.walk(_t) if isinstance(n, ast.If) and "_contact_ok" in U(n.body)
            and n.orelse and "st.stop()" in U(n.orelse[-1])]
    chk("app.py: la puerta del contacto suelta (`al_parar(CONTACTO)`) antes de su `st.stop()` y `seguir` al pasarla",
        len(_ifc) == 1 and "al_parar(_estado_vivo.CONTACTO)" in U(_ifc[0].orelse[0])
        and "seguir(_estado_vivo.CONTACTO)" in U(_ifc[0].body),
        [ast.unparse(n)[:300] for n in _ifc])

    # la red: ningún `st.stop()` sin la cura
    def paradas(src):
        _arbol = src if isinstance(src, ast.AST) else ast.parse(src)
        return [n for n in ast.walk(_arbol) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute) and n.func.attr == "stop"
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "st"]

    def paradas_app(src):
        """Las de app.py, cada una con su razón: la entrada (la cura va antes de pintarla), la expulsión (quita `auth`:
        la pasada siguiente es la entrada) y la puerta del contacto (la cura justo antes). Lo demás, sin cura."""
        t = ast.parse(src)
        malas = []
        for n in paradas(t):                 # del MISMO árbol (con otro, `is` no casa nunca)
            # el `if` MÁS INTERNO que la contiene (el de fuera aceptaría cualquier parada nueva dentro de él)
            _cand = [p for p in ast.walk(t) if isinstance(p, ast.If)
                     and any(x is n for b in (p.body, p.orelse) for s in b for x in ast.walk(s))]
            dueno = max(_cand, key=lambda p: p.lineno) if _cand else None
            txt = ast.unparse(dueno) if dueno else ""
            if dueno is not None and ast.unparse(dueno.test) == "not render_login()":
                continue
            if 'st.session_state.pop("auth", None)' in txt.replace("'", '"') and "sesion_viva(entrada=True)" in ast.unparse(
                    dueno.test):                    # v778 · la regla de la expulsión vive en `auth.sesion_viva`
                continue
            if "al_parar(_estado_vivo.CONTACTO)" in txt:
                continue
            malas.append((n.lineno, txt[:120]))
        return malas

    chk("(sonda) la red ve un `st.stop()` suelto en app.py", paradas_app("import streamlit as st\nif x:\n    st.stop()\n")
        == [(3, "if x:\n    st.stop()")], paradas_app("import streamlit as st\nif x:\n    st.stop()\n"))
    chk("app.py: sus tres `st.stop()` son la entrada, la expulsión y el contacto, y ninguno más",
        len(paradas(_app)) == 3 and paradas_app(_app) == [], (len(paradas(_app)), paradas_app(_app)))
    _otras = []
    for _r, _ds, _fs in os.walk(RAIZ):
        if any(x in _r for x in (".streamlit", "__pycache__", os.sep + "static")):
            continue
        for _f in _fs:
            if _f.endswith(".py") and os.path.join(_r, _f) != os.path.join(RAIZ, "app.py"):
                try:
                    _src = open(os.path.join(_r, _f), encoding="utf-8").read()
                    _n = paradas(_src)
                except (SyntaxError, UnicodeDecodeError):
                    continue
                if _n:
                    _otras.append((os.path.relpath(os.path.join(_r, _f), RAIZ), [x.lineno for x in _n]))
    chk("(sonda) la red ve un `st.stop()` en una función", len(paradas("import streamlit as st\ndef f():\n    st.stop()\n"))
        == 1)
    chk("⚠️ fuera de app.py, NINGÚN `st.stop()` (una pantalla que para tiene que pasar por `estado_vivo.al_parar`)",
        _otras == [], _otras)

    _sv = fuente("core/survey_ui.py")
    _dc = funcion(_sv, "_do_calculo")
    _rets = [ast.unparse(n.value) if n.value is not None else "None" for n in ast.walk(_dc) if isinstance(n, ast.Return)] \
        if _dc else []
    chk("Survey: `_do_calculo` devuelve False al no poder (2) y True al acabar, sin `st.stop()`",
        _dc is not None and _rets.count("False") == 2 and _rets.count("True") == 1
        and ast.unparse(_dc.body[-1]) == "return True" and not paradas(ast.unparse(_dc)), _rets)
    _llam = [n for n in ast.walk(ast.parse(_sv)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "_do_calculo"]
    # `_calc_ok = _do_calculo()` y luego `if _calc_ok:` (no `if _do_calculo():`): así la red de v570 ve el `st.rerun()`
    # detrás de los avisos de `flash` del cálculo
    _t_sv = ast.parse(_sv)
    _asig = [n for n in ast.walk(_t_sv) if isinstance(n, ast.Assign) and ast.unparse(n.value) == "_do_calculo()"
             and ast.unparse(n.targets[0]) == "_calc_ok"]
    _enif = [n for n in ast.walk(_t_sv) if isinstance(n, ast.If) and ast.unparse(n.test) == "_calc_ok"]
    chk("…y sus dos llamadas son `_calc_ok = _do_calculo()` + `if _calc_ok:` con el `st.rerun()` dentro (sin él no se "
        "pasa a resultados ni se relanza)", len(_llam) == 2 and len(_asig) == 2 and len(_enif) == 2
        and all("st.rerun()" in ast.unparse(n.body[-1]) for n in _enif), (len(_llam), len(_asig), len(_enif)))

    # ══ A6d ═══════════════════════════════════════════════════════════════════════════════════════
    print("\nA6d · la cantidad escala desde lo de UNA unidad, sin redondear")
    SERV = {"ID": "CAT-1", "Type": CAT.SERVICIO, "Name": "Svc", "EstHours": 1.33, "HourlyRate": 89.37, "UnitCost": 0}
    PROD = {"ID": "CAT-2", "Type": CAT.PRODUCTO, "Name": "Kit", "UnitCost": 100, "Unit": "unit"}
    l1 = Q.linea_de(SERV, 1, 20)
    chk("`linea_de` guarda lo de una unidad sin redondear (118.8621 · 1.33 h)",
        abs(l1["costo_unit_x"] - 118.8621) < 1e-9 and l1["horas_unit"] == 1.33 and l1["costo_total"] == 118.86,
        {k: l1.get(k) for k in ("costo_unit_x", "horas_unit", "costo_total")})
    l120 = Q.escalar(l1, 120)
    chk("⚠️ AOL04: 120 servicios de 1,33 h a $89,37 cuestan 14 263,45 (no 14 263,20) y 159,6 h",
        l120["costo_total"] == 14263.45 and l120["horas"] == 159.6, (l120["costo_total"], l120["horas"]))
    p = Q.escalar(Q.linea_de(PROD, 1, 0), 1, ganancia=33.33)
    chk("la ganancia TECLEADA es la de esa cantidad (33.33 por unidad)", Q.ganancia_de(p) == 33.33
        and p["ganancia_unit"] == 33.33, (Q.ganancia_de(p), p.get("ganancia_unit")))
    _a, _b = Q.escalar(p, 0.25), None
    _b = Q.escalar(_a, 1)
    chk("⚠️ AO13: 33,33 → ×0,25 → 8,33 → ×1 → 33,33 (no 33,32)", Q.ganancia_de(_a) == 8.33 and Q.ganancia_de(_b) == 33.33,
        (Q.ganancia_de(_a), Q.ganancia_de(_b)))
    chk("⚠️ AOL03: con 100 unidades, 3333 (no 3332)", Q.ganancia_de(Q.escalar(_b, 100)) == 3333.0,
        Q.ganancia_de(Q.escalar(_b, 100)))
    chk("⚠️ AO16: 0,01 → 3 da 99,99 (33,33 × 3; no 33,00)", Q.ganancia_de(Q.escalar(Q.escalar(p, 0.01), 3)) == 99.99,
        Q.ganancia_de(Q.escalar(Q.escalar(p, 0.01), 3)))
    _h1 = Q.escalar(Q.escalar(l1, 0.01), 1)
    chk("las HORAS también desde las de una unidad: 1 → 0,01 → 1 sigue en 1,33 h (no 1,00)", _h1["horas"] == 1.33
        and _h1["costo_total"] == 118.86, (_h1["horas"], _h1["costo_total"]))
    _vieja = {k: v for k, v in Q.linea_de(SERV, 120, 20).items() if k not in ("costo_unit_x", "horas_unit",
                                                                                   "ganancia_unit")}
    _v2 = Q.escalar(Q.escalar(_vieja, 1), 120)
    chk("una línea de ANTES (sin lo de una unidad) va y vuelve sin perder: 120 → 1 → 120",
        _v2["costo_total"] == _vieja["costo_total"] and Q.ganancia_de(_v2) == Q.ganancia_de(_vieja)
        and _v2["horas"] == _vieja["horas"], (_v2["costo_total"], Q.ganancia_de(_v2), _vieja["costo_total"]))

    ED = r'''
import json
import pandas as pd
import streamlit as st
from core import quotes_ui as QU, catalogo as CAT
CAT.list_items = lambda g, **k: [{"ID": "CAT-2", "Name": "Kit"}]
CAT.etiqueta_items = lambda items: {"CAT-2": "Kit"}


def _fake(df, **kw):
    out = df.copy()
    for (i, col, v) in st.session_state.pop("_EDIT", []):
        out.loc[i, col] = v
    return out


st.data_editor = _fake
L = st.session_state.get("new_lineas", [dict(x) for x in st.session_state["_L0"]])
L = QU._editor_lineas("G", "new", L)
st.session_state["new_lineas"] = L
st.session_state["_RES"] = json.dumps(L)
'''

    def editor(lineas, edits):
        e = AppTest.from_string(ED, default_timeout=60)
        e.session_state["_L0"] = [dict(x) for x in lineas]
        e.run()
        e.session_state["_EDIT"] = edits
        e.run()
        return e, json.loads(e.session_state["_RES"])

    _e, _r = editor([_vieja, p], [])
    chk("el editor: una fila SIN tocar se queda tal cual (sin campos nuevos ni el costo recalculado: «Save» no sale)",
        not _e.exception and _r == json.loads(json.dumps([_vieja, p])), _r[:1])
    _e, _r = editor([p], [(0, "Cant.", 0.25)])
    _e2, _r2 = editor(_r, [(0, "Cant.", 1.0)])
    chk("⚠️ el editor: solo la cantidad 1 → 0,25 → 1 deja la ganancia en 8,33 y luego 33,33",
        Q.ganancia_de(_r[0]) == 8.33 and Q.ganancia_de(_r2[0]) == 33.33, (Q.ganancia_de(_r[0]), Q.ganancia_de(_r2[0])))
    _e, _r = editor([p], [(0, "Ganancia $", 50.0)])
    chk("el editor: la ganancia tecleada manda (50) y queda como la de esa cantidad", Q.ganancia_de(_r[0]) == 50.0
        and _r[0]["ganancia_unit"] == 50.0, (Q.ganancia_de(_r[0]), _r[0].get("ganancia_unit")))

    # ══ A6b ═══════════════════════════════════════════════════════════════════════════════════════
    print("\nA6b · sin una línea con importe, ni se guarda ni se envía")
    chk("`sin_importe`: ninguna línea, o todas a 0 → sí; una con importe → no", Q.sin_importe([])
        and Q.sin_importe([dict(p, precio_total=0)]) and Q.sin_importe([dict(p, cantidad=0)]) and not Q.sin_importe([p]))
    _abre = []
    Q._ws = lambda: (_abre.append(1), None)[1]
    _ok, _m = Q.guardar_lineas("COT-9", [])
    chk("`guardar_lineas` sin líneas se niega ANTES de abrir la hoja (trampa 59)", not _ok and "at least one line with an "
        "amount" in _m and not _abre, (_ok, _m, _abre))
    _ok, _m = Q.guardar_lineas("COT-9", [dict(p, precio_total=0.0)])
    chk("…y con líneas a $0 también", not _ok and not _abre, (_ok, _m))
    _ok, _m = Q.crear("G", "CLI-1", "Cli", [dict(p, precio_total=0.0)])
    chk("`crear` con líneas a $0 se niega antes de abrir la hoja", not _ok and "amount" in _m and not _abre, (_ok, _m))

    class _W:
        pass
    _sets = []
    Q._ws = lambda: _W()
    Q._set = lambda w, row, campos: (_sets.append(campos), (True, ""))[1]
    Q._invalidate = lambda: None
    Q._fila = lambda w, cid: (3, {"ID": cid, "Status": Q.BORRADOR, "LinesJSON": "[]", "Group": "G"})
    _ok, _m = Q.set_estado("COT-9", Q.ENVIADA)
    chk("⚠️ `set_estado(sent)` de un borrador sin líneas con importe se niega y no escribe (W10/WL05)",
        not _ok and "amount" in _m and not _sets, (_ok, _m, _sets))
    Q._fila = lambda w, cid: (3, {"ID": cid, "Status": Q.BORRADOR, "LinesJSON": json.dumps([p]), "Group": "G"})
    _ok, _m = Q.set_estado("COT-9", Q.ENVIADA)
    chk("…con una línea con importe, sí (la prueba no se niega por otra cosa)", _ok and _sets == [{"Status": Q.ENVIADA}],
        (_ok, _m, _sets))

    # ══ A6f / A6e ═════════════════════════════════════════════════════════════════════════════════
    print("\nA6f · las horas · A6e · «Refresh prices» solo importes")
    _ls = Q.escalar(Q.linea_de({"ID": "CAT-3", "Type": CAT.SERVICIO, "Name": "Montaje", "EstHours": 1.5,
                                "HourlyRate": 50}, 1, 20), 3)
    _items = {"CAT-3": {"ID": "CAT-3", "Type": CAT.SERVICIO, "Name": "Montaje", "EstHours": 1.8, "HourlyRate": 50}}
    CAT.get_item = lambda i: _items.get(str(i))
    _d = Q.desactualizadas({"LinesJSON": json.dumps([_ls])})
    chk("⚠️ el servicio pasa de 1,5 h a 1,8 h: lo desactualizado lo dice («now takes 5.4 h for these 3»)",
        len(_d) == 1 and _d[0]["horas_hoy"] == 5.4 and "5.4 h for these 3" in _d[0]["motivo"], _d)
    _items["CAT-3"] = {"ID": "CAT-3", "Type": CAT.SERVICIO, "Name": "Montaje", "EstHours": 1.8, "HourlyRate": 41.6667}
    _d = Q.desactualizadas({"LinesJSON": json.dumps([_ls])})
    chk("…también si el COSTO no cambia (1,8 h a una tarifa menor: las horas son la base del «cotizado vs real»)",
        len(_d) == 1 and _d[0]["horas_hoy"] == 5.4, _d)
    _lk = dict(Q.linea_de(PROD | {"ID": "CAT-4", "Name": "Kit A", "Description": "El kit", "UnitCost": 112}, 1,
                          ganancia=20))
    _items["CAT-4"] = {"ID": "CAT-4", "Type": CAT.PRODUCTO, "Name": "Kit B", "Description": "Otro", "UnitCost": 130,
                       "Unit": "box"}
    _items["CAT-3"] = {"ID": "CAT-3", "Type": CAT.PRODUCTO, "Name": "Montaje", "UnitCost": 300}
    _guardado = []
    Q.get_cotizacion = lambda cid: {"ID": cid, "Status": Q.BORRADOR, "LinesJSON": json.dumps([_lk, _ls])}
    Q.guardar_lineas = lambda cid, lineas, **k: (_guardado.append(lineas), (True, "Quote updated."))[1]
    _d = Q.desactualizadas(Q.get_cotizacion("COT-9"))
    chk("un artículo que cambió de TIPO sale como tal («it is a product in the catalogue now»)",
        any(x.get("otro_tipo") and "product in the catalogue now" in x["motivo"] for x in _d), _d)
    _ok, _m = Q.actualizar_precios("COT-9")
    _n = _guardado[-1] if _guardado else []
    chk("⚠️ BEL04: «Refresh» trae el costo de hoy (130) y conserva la ganancia (20)…", _ok and len(_n) == 2
        and _n[0]["costo_total"] == 130.0 and Q.ganancia_de(_n[0]) == 20.0, (_ok, _m, _n[:1]))
    chk("…pero el concepto, la descripción, el tipo y la unidad son los de la línea (no «Kit B»)",
        _n and all(_n[0][k] == _lk[k] for k in ("concepto", "descripcion", "tipo", "unidad")),
        _n and {k: _n[0][k] for k in ("concepto", "descripcion", "tipo", "unidad")})
    chk("…y lo dice: «Kit A» se llama «Kit B» en el catálogo", "«Kit A» is called «Kit B» in the catalogue" in _m, _m)
    chk("…la línea que cambió de tipo se queda TAL CUAL, y se dice", _n and _n[1] == _ls
        and "type changed in the catalogue" in _m and "Montaje" in _m, (_m, _n[1:] if _n else _n))
    _items["CAT-3"] = {"ID": "CAT-3", "Type": CAT.SERVICIO, "Name": "Montaje", "EstHours": 1.8, "HourlyRate": 50}
    Q.get_cotizacion = lambda cid: {"ID": cid, "Status": Q.BORRADOR, "LinesJSON": json.dumps([_ls])}
    _ok, _m = Q.actualizar_precios("COT-9")
    chk("las horas de un servicio SÍ se traen (4,5 → 5,4) y se dicen", _ok and _guardado[-1][0]["horas"] == 5.4
        and "4.5 h → 5.4 h" in _m, (_m, _guardado[-1][0].get("horas")))
    Q.get_cotizacion = _G[(Q, "get_cotizacion")]
    Q.guardar_lineas = _G[(Q, "guardar_lineas")]

    # ══ A6c / A6a / A6e (pantalla) ════════════════════════════════════════════════════════════════
    print("\nA6c · el impuesto y la nota no cambian solos · A6a · el PDF · A6e · Refresh con cambios")
    NUEVA = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import quotes_ui as QU, clientes as C, catalogo as CAT, auth
st.session_state["auth"] = {"rol": "administrator", "usuario": "adm", "grupo": "G"}
C.list_clientes = lambda g, **k: [{"ID": "CLI-1", "Name": "Cli"}]
CAT.list_items = lambda g, **k: [{"ID": "CAT-1", "Type": "product", "Name": "A", "UnitCost": "10", "Unit": "unit"}]
auth.group_tax_default = lambda g: 10.0
auth.group_margin_default = lambda g: 20.0
if "_INI" not in st.session_state:
    st.session_state["_INI"] = 1
    st.session_state["_cot_nueva"] = True
if st.session_state.get("_VER", "cot") == "cot" and st.session_state.get("_cot_nueva"):
    QU._nueva("G")
else:
    st.write("otra sección")
''' % RAIZ
    for _v, _nota in ((0.0, ""), (7.5, "Con nota")):
        n = AppTest.from_string(NUEVA, default_timeout=90)
        n.run()
        chk("el alta nace con el impuesto de la empresa (10) y sin aviso de Streamlit", not n.exception
            and n.number_input(key="cot_new_imp").value == 10.0
            and not [w for w in n.warning if "Session State" in str(w.value)], [e.value for e in n.exception][:1])
        n.number_input(key="cot_new_imp").set_value(_v)
        if _nota:
            n.text_area(key="cot_new_nota").set_value(_nota)
        n.run()
        n.session_state["_VER"] = "catalogo"
        n.run()
        chk("(sonda) ir al catálogo BORRA el control del impuesto, como en producción", _ss(n, "cot_new_imp") is None,
            _ss(n, "cot_new_imp"))
        n.session_state["_VER"] = "cot"
        n.run()
        _w = n.number_input(key="cot_new_imp")
        chk("⚠️ BE15: al volver, el impuesto es el elegido (%g), MANDADO al navegador" % _v, not n.exception
            and _w.value == _v and _w.proto.set_value is True, (_w.value, _w.proto.set_value))
        if _nota:
            chk("…y la nota sigue", n.text_area(key="cot_new_nota").value == _nota, n.text_area(key="cot_new_nota").value)
    n.button(key="cot_new_back").click()
    n.run()
    n.session_state["_cot_nueva"] = True
    n.run()
    chk("«Cancel» olvida el impuesto y la nota: la cotización siguiente nace con el de la empresa (10) y sin nota",
        not n.exception and n.number_input(key="cot_new_imp").value == 10.0
        and n.text_area(key="cot_new_nota").value == "",
        (n.number_input(key="cot_new_imp").value, n.text_area(key="cot_new_nota").value))

    _L = [Q.linea_de(PROD | {"Name": "Kit"}, 1, 20)]
    PANT = r'''
import sys, json
sys.path.insert(0, r"%s")
import datetime as dt
import streamlit as st
from core import quotes as Q, quotes_ui as QU, projects as P, clientes as C, clock, contable, catalogo as CAT, auth
from core import quote_pdf
_D = st.session_state["_DATOS"]
Q._records = lambda: [dict(x) for x in _D]
Q.desactualizadas = lambda c: [dict(x) for x in st.session_state.get("_DES", [])]
Q.comparacion = lambda cid: {}
Q.guardar_lineas = lambda *a, **k: (st.session_state.setdefault("_GUARDA", []).append(k), (True, "Quote updated."))[1]
P.get_project = lambda pid: {}
C.list_clientes = lambda *a, **k: [{"ID": "CLI-1", "Name": "Cli", "Group": "G"}]
contable.tiene_razon_social = lambda g: True
quote_pdf.generate_quote_pdf = lambda *a, **k: b"%%PDF-1.4"
CAT.list_items = lambda *a, **k: []
auth.group_tax_default = lambda g: 10.0
auth.group_margin_default = lambda g: 20.0
clock.today = lambda *a, **k: dt.date(2026, 12, 21)
st.session_state.setdefault("auth", {"usuario": "adm", "rol": "administrator", "grupo": "G", "nombre": "Bobo"})
st.session_state.setdefault("_cot_open", "COT-1")
if st.session_state.get("_VER", "cot") == "cot":
    QU.render_cotizaciones("G")
else:
    st.write("otra sección")
''' % RAIZ

    def _cot(lineas, tax=10, nota="Nota guardada"):
        return [{"ID": "COT-1", "Group": "G", "Number": "0001", "Version": "1", "ClientID": "CLI-1",
                 "ClientName": "Cli", "Status": Q.BORRADOR, "Date": "2026-12-20", "ValidUntil": "2027-01-20",
                 "LinesJSON": json.dumps(lineas), "TaxPct": str(tax), "Note": nota, "Total": "0"}]

    def _pant(**ss):
        x = AppTest.from_string(PANT, default_timeout=90)
        for k, v in ss.items():
            x.session_state[k] = v
        x.run()
        return x

    def _txt(x):
        return " ¦ ".join(str(e.value) for e in list(x.markdown) + list(x.caption) + list(x.warning) + list(x.error))

    d = _pant(_DATOS=_cot(_L))
    chk("el borrador se abre con lo guardado (10 y su nota), sin excepción", not d.exception
        and d.number_input(key="cot_imp_COT-1").value == 10.0
        and d.text_area(key="cot_nota_COT-1").value == "Nota guardada", [e.value for e in d.exception][:1])
    chk("A6a: sin cambios, el PDF se ofrece", [x.proto.label for x in d.get("download_button")]
        == [":material/download: Download quote (PDF)"], [x.proto.label for x in d.get("download_button")])
    d.number_input(key="cot_imp_COT-1").set_value(7.5)
    d.text_area(key="cot_nota_COT-1").set_value("Nota nueva")
    d.run()
    chk("⚠️ A6a: con cambios sin guardar, NO hay PDF y se dice por qué", not list(d.get("download_button"))
        and "Save the changes to download the PDF" in _txt(d), _txt(d)[:300])
    chk("…y lo sin guardar tiene su respaldo (`_cot_ed_COT-1`)", _ss(d, "_cot_ed_COT-1") == {"imp": 7.5,
                                                                                         "nota": "Nota nueva"},
        _ss(d, "_cot_ed_COT-1"))
    d.session_state["_VER"] = "otra"
    d.run()
    chk("(sonda) ir a otra sección BORRA los controles del impuesto y la nota", _ss(d, "cot_imp_COT-1") is None
        and _ss(d, "cot_nota_COT-1") is None, (_ss(d, "cot_imp_COT-1"), _ss(d, "cot_nota_COT-1")))
    d.session_state["_VER"] = "cot"
    d.run()
    _w = d.number_input(key="cot_imp_COT-1")
    chk("⚠️ al volver, el impuesto y la nota SIN guardar vuelven (7,5 y «Nota nueva»), mandados al navegador",
        not d.exception and _w.value == 7.5 and _w.proto.set_value is True
        and d.text_area(key="cot_nota_COT-1").value == "Nota nueva", (_w.value, _w.proto.set_value,
                                                                      d.text_area(key="cot_nota_COT-1").value))
    d.button(key="cot_desc_COT-1").click()
    d.run()
    chk("«Discard changes» los devuelve a lo guardado (10) y quita el respaldo",
        d.number_input(key="cot_imp_COT-1").value == 10.0 and _ss(d, "_cot_ed_COT-1") is None
        and d.text_area(key="cot_nota_COT-1").value == "Nota guardada",
        (d.number_input(key="cot_imp_COT-1").value, _ss(d, "_cot_ed_COT-1")))
    d.number_input(key="cot_imp_COT-1").set_value(0.0)
    d.run()
    d.button(key="cot_save_COT-1").click()
    d.run()
    chk("«Save changes» guarda el impuesto de la pantalla (0)",
        (_ss(d, "_GUARDA") or [{}])[-1].get("impuesto_pct") == 0.0, _ss(d, "_GUARDA"))

    _des = [{"i": 0, "linea": _L[0], "item": {"ID": "CAT-2"}, "costo_hoy": 130.0, "horas_hoy": None,
             "otro_tipo": False, "motivo": "changed in the catalogue"}]
    d = _pant(_DATOS=_cot(_L), _DES=_des)
    _bu = d.button(key="cot_upd_COT-1")
    chk("A6e: sin cambios, «Refresh prices» se puede pulsar", not d.exception and not _bu.disabled, _bu.disabled)
    d.number_input(key="cot_imp_COT-1").set_value(5.0)
    d.run()
    chk("⚠️ BEL05: con cambios sin guardar, «Refresh prices» se APAGA y pide guardarlos o descartarlos antes",
        d.button(key="cot_upd_COT-1").disabled and "Save or discard your changes first" in _txt(d),
        (d.button(key="cot_upd_COT-1").disabled, _txt(d)[:300]))

    d = _pant(_DATOS=_cot([dict(_L[0], precio_total=0.0, costo_total=0.0)]))
    chk("A6b en la pantalla: un borrador sin importe lo dice", "at least one line with an amount" in _txt(d), _txt(d)[:300])

    _qui = fuente("core/quotes_ui.py")
    chk("el alta: el impuesto, en su borrador y SIN `value=`", '"cot_new_imp"' in _qui.split("_BORRADOR = (")[1].split(
        ")")[0] and not [k for n in ast.walk(ast.parse(_qui)) if isinstance(n, ast.Call)
                         and getattr(n.func, "attr", "") == "number_input"
                         and any(k.arg == "key" and ast.unparse(k.value) == "'cot_new_imp'" for k in n.keywords)
                         for k in n.keywords if k.arg == "value"])

    # ══ A7 ════════════════════════════════════════════════════════════════════════════════════════
    print("\nA7 · el gasto de una orden: lo RECIBIDO y el SUYO")
    chk("`ReceivedAmount` al FINAL de PurchaseOrders (las 16 de antes, en su sitio)", O.HEADERS[-1] == "ReceivedAmount"
        and O.HEADERS[:16] == ["ID", "Group", "ProjectID", "Supplier", "Description", "Category", "Amount", "Date",
                               "ExpectedDate", "Status", "ExpenseID", "ReceivedDate", "Note", "CreatedBy", "Created",
                               "ActivityOrder"], O.HEADERS)
    _ab = []
    O._ws = lambda: (_ab.append(1), None)[1]
    _ok, _m = O.crear("PRJ-1", "G", "Prov", 0)
    _ok2, _m2 = O.crear("PRJ-1", "G", "  ", 10)
    chk("`crear` rechaza importe 0 o sin proveedor ANTES de abrir la hoja (trampa 59)", not _ok and not _ok2 and not _ab,
        (_m, _m2, _ab))
    _fil = []

    class _WA:
        def append_row(self, fila, **k):
            _fil.append(fila)
    O._ws = lambda: _WA()
    O._next_id = lambda: "ORD-00010"
    O._invalidate = lambda: None
    _ok, _m = O.crear("PRJ-1", "G", "Prov", 10, descripcion="Rails")
    chk("…y la fila nueva lleva una celda por columna (17, la última vacía)", _ok and len(_fil[-1]) == len(O.HEADERS)
        and _fil[-1][-1] == "", (_ok, _fil))

    _sets, _gast = [], []
    O._set = lambda w, row, campos: (_sets.append(dict(campos)), (True, ""))[1]
    _ORD = {"ID": "ORD-00007", "Group": "G", "ProjectID": "PRJ-1", "Supplier": "Prov", "Description": "Rails",
            "Category": "Materials", "Amount": "1850", "Status": O.PENDIENTE, "ExpenseID": ""}
    O._fila = lambda w, oid: (5, dict(_ORD))
    O._crear_gasto = lambda r, valor, creado_por="": (_gast.append(valor), (False, "429"))[1]
    _ok, _m = O.marcar_recibida("ORD-00007", 1910, "adm")
    chk("⚠️ recibir apunta lo RECIBIDO (1910) en la orden ANTES de crear su gasto", _sets
        and _sets[0].get("ReceivedAmount") == 1910 and _sets[0].get("Status") == O.RECIBIDA and _gast == [1910],
        (_sets, _gast))
    _sets.clear()
    O._crear_gasto = lambda r, valor, creado_por="": (True, "")
    _ok, _m = O.marcar_recibida("ORD-00007", 1910, "adm")
    chk("el gasto escrito pero aún sin encontrar: recibir dice que «Record the cost now» lo ENLAZA, y no apunta un "
        "gasto vacío", _ok and "not linked to the order yet" in _m and not any("ExpenseID" in x for x in _sets),
        (_ok, _m, _sets))
    _sets.clear()
    O._fila = lambda w, oid: (5, dict(_ORD, Status=O.RECIBIDA, ReceivedAmount="1910"))
    O.gasto_de_la_orden = lambda r: ""
    _ok, _m = O.completar_gasto("ORD-00007", "adm")
    chk("…y «Record the cost now» en el mismo caso pide volver a pulsarlo, sin apuntar nada", not _ok
        and "again in a minute" in _m and not _sets, (_ok, _m, _sets))
    O._crear_gasto = _G[(O, "_crear_gasto")]
    O.gasto_de_la_orden = _G[(O, "gasto_de_la_orden")]
    _escrito = []
    _GASTOS = [{"ID": "G-0099", "ProjectID": "PRJ-9", "Description": "Fuel"}]

    def _add(pid, grupo, valor, **k):
        _escrito.append(valor)
        _GASTOS.append({"ID": "G-0042", "ProjectID": pid, "Description": k.get("descripcion", "")})
        return True, "ok"
    E.add = _add
    E._records = lambda: [dict(x) for x in _GASTOS]
    _sets.clear()
    O._fila = lambda w, oid: (5, dict(_ORD, Status=O.RECIBIDA, ReceivedAmount="1910"))
    _ok, _m = O.completar_gasto("ORD-00007", "adm")
    chk("⚠️ YL04: «Record the cost now» carga lo RECIBIDO (1910), no lo pedido (1850)", _ok and _escrito == [1910.0],
        (_ok, _m, _escrito))
    chk("⚠️ YL05: y enlaza SU gasto (G-0042), no el mayor «G-» de todos (G-0099)", _sets == [{"ExpenseID": "G-0042"}],
        _sets)
    _escrito.clear()
    _GASTOS[:] = [{"ID": "G-0099", "ProjectID": "PRJ-9", "Description": "Fuel"}]
    O._fila = lambda w, oid: (5, dict(_ORD, Status=O.RECIBIDA))
    _ok, _m = O.completar_gasto("ORD-00007", "adm")
    chk("una orden de ANTES (sin `ReceivedAmount`): lo pedido, como hasta ahora", _ok and _escrito == [1850.0], _escrito)
    _sets.clear()
    O._fila = lambda w, oid: (5, dict(_ORD, Status=O.RECIBIDA, ExpenseID="G-0042", ReceivedAmount="1910"))
    E.delete = lambda gid, **k: (True, "")
    _ok, _m = O.deshacer_recepcion("ORD-00007")
    chk("deshacer la recepción vacía también `ReceivedAmount`", _ok and _sets and _sets[0].get("ReceivedAmount") == "",
        _sets)

    # ══ D2 ════════════════════════════════════════════════════════════════════════════════════════
    print("\nD2 · una orden igual a una de hace minutos: se PREGUNTA antes")
    ORDS = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import projects_ui as PU, orders as O, projects as P
O.is_configured = lambda: True
O.list_for = lambda pid, estado=None: []
O.igual_reciente = lambda *a, **k: st.session_state.get("_IGUAL")
_LL = st.session_state.setdefault("_CREA", [])
O.crear = lambda *a, **k: (_LL.append((a, k)), (True, "Order ORD-00009 recorded."))[1]
P.list_activities = lambda pid: []
st.session_state.setdefault("auth", {"usuario": "adm", "rol": "administrator", "grupo": "G"})
PU._ordenes_section("PRJ-1", "G")
''' % RAIZ

    def _orden(igual):
        o = AppTest.from_string(ORDS, default_timeout=90)
        o.session_state["_IGUAL"] = igual
        o.run()
        next(x for x in o.text_input if x.label == "Supplier").set_value("Schindler Parts")
        next(x for x in o.number_input if x.label in ("Value", "Value (incl. GST)")).set_value(83.47)          # v774 · GAS-06
        next(x for x in o.text_input if x.label == "Description").set_value("Guide rails")
        next(b for b in o.button if "Record order" in str(b.label)).click()
        o.run()
        return o

    _IG = {"id": "ORD-00008", "minutos": 3}
    o = _orden(_IG)
    _wt = " ¦ ".join(str(w.value) for w in o.warning)
    chk("⚠️ Y05: con una igual de hace 3 min, «Record order» NO crea nada y PREGUNTA", not o.exception
        and _ss(o, "_CREA") == [] and "An identical order was recorded **3 min ago** (ORD-00008). Create another?"
        in _wt, ([e.value for e in o.exception][:1], _ss(o, "_CREA"), _wt))
    o.button(key="ord_orddup_si_PRJ-1").click()
    o.run()
    _c = _ss(o, "_CREA") or []
    chk("…«Yes, create another» la crea UNA vez, con lo tecleado", len(_c) == 1 and _c[0][0][2:4] == ("Schindler Parts",
                                                                                                   83.47)
        and _ss(o, "_ord_ordpend_PRJ-1") is None, _c)
    o = _orden(_IG)
    o.button(key="ord_orddup_no_PRJ-1").click()
    o.run()
    chk("…«No, do not create it» no crea nada y quita la pregunta", _ss(o, "_CREA") == []
        and _ss(o, "_ord_ordpend_PRJ-1") is None and "Create another?" not in " ".join(str(w.value) for w in o.warning),
        (_ss(o, "_CREA"), _ss(o, "_ord_ordpend_PRJ-1")))
    o = _orden(None)
    chk("sin una igual, se crea directamente (una vez)", len(_ss(o, "_CREA") or []) == 1, _ss(o, "_CREA"))
    _os = seg(fuente("core/projects_ui.py"), "_ordenes_section")
    chk("el aviso de DESPUÉS ya no existe (la pregunta lo sustituye)", "check it is not the same one twice"
        not in _os, "")
finally:
    devuelve()

print("\n%d OK · %d FALLO(S)" % (N_OK[0], len(FALLOS)))
if FALLOS:
    print("FALLOS: " + " | ".join(FALLOS))
    sys.exit(1)
print("TODO OK")
