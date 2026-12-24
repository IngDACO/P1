# -*- coding: utf-8 -*-
"""v757 · el Pending Items Tracker del 07/12 validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 7ª tanda:
el oficio y la credencial leída. «Correcto / Ya puedes continuar con todo y no dejes nada pendiente».

D7    El OFICIO de cada persona = un servicio de mano de obra del Catálogo con su precio de VENTA por hora
      (`Catalogue.SellRate`; la «Rate/hour (cost)» y la «Hourly rate» de la persona siguen siendo lo que CUESTA).
      Se pone en Planning → Workers → la ficha → Access («Trade», `Login.Trade`). Lo usan: la línea de un servicio en
      una cotización (horas × precio de venta, salvo una ganancia tecleada), el precio de un trabajo aislado que se
      crea con ese servicio, el que se propone al cerrar uno SIN precio (Σ horas × el precio del oficio de cada uno +
      recibos a costo, nombrando a quien no tiene oficio) y la ganancia por hora de una obra a costo («Use their trade
      prices», con botón).
D9    La IA (Sonnet 5.5, ~1 céntimo por foto) lee la foto o el PDF de la credencial: en el alta rellena tipo, número,
      clase, emisión y caducidad (la persona comprueba y pulsa «Add»), dice el nombre impreso (y si no se parece al
      de la persona) y las otras clases de la misma tarjeta; en «Renew» del Home, la caducidad nueva.
Lo visto al medir v756: (1) el ADELANTE del navegador en el Cloud: tras un atrás/adelante, los `pushState` del
envoltorio van 4 s como `replaceState` (no borran lo de adelante) y la dirección sale de una posición propia; (2)
«Clear» del buscador ya no se parte con el menú abierto (fila flexible, el botón a su ancho).

Sin red ni escrituras: lo sustituido se guarda y se restaura (trampa 48); la API, con un cliente falso; la trampa del
navegador, en node contra ventanas falsas.
"""
import ast
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
from datetime import date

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


import streamlit as st                                                         # noqa: E402
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import auth, catalogo as CAT, quotes as Q, finance as F              # noqa: E402
from core import expenses as E, credencial_lectura as CLX, home_ui as HU       # noqa: E402
from core import projects as P                                                 # noqa: E402

SERV = {"ID": "CAT-00007", "Group": "cliente1", "Type": CAT.SERVICIO, "Name": "Installer", "EstHours": "8",
        "HourlyRate": "60", "SellRate": "95", "Active": "SI"}
SERV_SIN = dict(SERV, ID="CAT-00008", Name="Helper", SellRate="")
PROD = {"ID": "CAT-00009", "Group": "cliente1", "Type": CAT.PRODUCTO, "Name": "Rail", "UnitCost": "40", "SellRate": "9"}
AJENO = dict(SERV, ID="CAT-00010", Group="otra")

# ─────────────────────────────────────────────────────────────────────────────
print("1. D7 · el precio de venta en el catálogo")
chk("`SellRate` va al FINAL de Catalogue (detrás de QtyRule) y `Trade` al final de Login",
    CAT.HEADERS[-2:] == ["QtyRule", "SellRate"] and auth.LOGIN_HEADERS[-7:-4] == ["SuperFund", "Trade", "RateHistory"])     # v785 · detrás, las condiciones de cada persona     # v774 · y la tarifa con su fecha
chk("un servicio con precio de venta: horas × precio × cantidad; sin él, 0; un producto nunca",
    CAT.tarifa_venta(SERV) == 95 and CAT.precio_venta_de(SERV, 2) == 1520 and CAT.tarifa_venta(SERV_SIN) == 0
    and CAT.precio_venta_de(SERV_SIN, 2) == 0 and CAT.tarifa_venta(PROD) == 0)
chk("…un precio de venta negativo no se acepta (0 = por margen, como siempre)",
    CAT._valida(CAT.SERVICIO, "X", 0, 8, 60, -1) != "" and CAT._valida(CAT.SERVICIO, "X", 0, 8, 60, 0) == ""
    and CAT._valida(CAT.SERVICIO, "X", 0, 8, 60, None) == "")
_tr = ast.parse(fuente("core/catalogo.py"))
_cr = next(n for n in ast.walk(_tr) if isinstance(n, ast.FunctionDef) and n.name == "crear")
_ap = next(n for n in ast.walk(_cr) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "append_row")
chk("la fila del alta cuadra con la cabecera y acaba en el precio de venta",
    len(_ap.args[0].elts) == len(CAT.HEADERS) and ast.unparse(_ap.args[0].elts[-1]) == "_venta")
_sav = (CAT.list_items, CAT.get_item)
try:
    CAT.list_items = lambda g, tipo=None, **k: [i for i in (SERV, SERV_SIN) if tipo in (None, i["Type"])]
    CAT.get_item = lambda cid: {"CAT-00010": AJENO}.get(cid)
    _of = CAT.oficios("cliente1")
    _of2 = CAT.oficios("cliente1", incluir=["CAT-00010"])
finally:
    CAT.list_items, CAT.get_item = _sav
chk("los oficios posibles = los servicios activos CON precio de venta; el guardado de alguien se queda en la lista",
    [i["ID"] for i in _of] == ["CAT-00007"] and [i["ID"] for i in _of2] == ["CAT-00007", "CAT-00010"], (_of, _of2))

# ─────────────────────────────────────────────────────────────────────────────
print("\n2. D7 · la cotización")
l = Q.linea_de(SERV, 2, 20)
chk("⚠️ un servicio con precio de venta sale a horas × precio (no al margen por defecto) y lo apunta",
    l["costo_total"] == 960 and l["precio_total"] == 1520 and l["tarifa_venta"] == 95 and l["margen_pct"] == 58.33, l)
chk("…sin precio de venta, el margen de siempre", Q.linea_de(SERV_SIN, 2, 20)["precio_total"] == 1152
    and Q.linea_de(SERV_SIN, 2, 20)["tarifa_venta"] == 0)
chk("…una ganancia ESCRITA manda sobre el precio de venta", Q.linea_de(SERV, 2, ganancia=100)["precio_total"] == 1060
    and Q.linea_de(SERV, 2, ganancia=100)["tarifa_venta"] == 0)
chk("…teclear otra ganancia la suelta del precio de venta («Update prices» no pisará lo tecleado)",
    Q.recalcular(l, ganancia=500)["tarifa_venta"] == 0 and Q.recalcular(l, ganancia=560)["tarifa_venta"] == 95)
_e = Q.escalar(l, 3, ganancia=round(560 * 3 / 2, 2))
chk("…y cambiar SOLO la cantidad la conserva (la pantalla escala la ganancia, v703): 24 h × 95",
    _e["precio_total"] == 2280 and _e["tarifa_venta"] == 95, _e)
_sav = CAT.get_item
try:
    CAT.get_item = lambda cid: dict(SERV, SellRate="110")
    _d = Q.desactualizadas({"LinesJSON": json.dumps([dict(l, catalogo_id="CAT-00007")])})
finally:
    CAT.get_item = _sav
chk("el precio de venta cambiado en el catálogo deja la línea vieja (como el costo)", len(_d) == 1, _d)
_qa = fuente("core/quotes.py")
chk("«Update prices» rehace desde el precio de venta de HOY la que salió de él; las demás conservan su ganancia",
    'if _num(l.get("tarifa_venta")) > 0 and _CAT.tarifa_venta(d["item"]) > 0:' in _qa
    # v764 · al día: A6e — la línea nueva se arma en `nueva` (para devolverle su concepto, descripción, tipo y unidad);
    # la regla de D7 es la misma
    and 'nueva = linea_de(d["item"], _num(l.get("cantidad")))' in _qa)
G_QL = r'''
import streamlit as st
from core import quotes_ui as QU, catalogo as CAT
CAT.list_items = lambda g, **k: [{"ID": "CAT-00007", "Name": "Installer", "Type": "Service"}]
QU._editor_lineas("cliente1", "k", st.session_state["_L"])
'''
_sav = CAT.list_items
try:
    at = AppTest.from_string(G_QL, default_timeout=60)
    at.session_state["_L"] = [dict(l, concepto="Installer", catalogo_id="CAT-00007"),
                              dict(Q.linea_de(SERV_SIN, 1, 20), concepto="Helper", catalogo_id="CAT-00008")]
    at.run()
    _cap = " ".join(c.value for c in at.caption)
    chk("la tabla de líneas dice cuáles salen del precio de venta (y que otra ganancia lo cambia)",
        not at.exception and "Priced at the sell price per hour of the catalogue" in _cap and "Installer" in _cap
        and "Helper" not in _cap.split("Priced at")[1], ([e.value for e in at.exception][:1], _cap[:400]))
finally:
    CAT.list_items = _sav

# ─────────────────────────────────────────────────────────────────────────────
print("\n3. D7 · el Catálogo: el alta, la ficha y la tabla")
G_CAT = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import catalogo_ui as CU, catalogo as CAT, tenant
CAT.categorias = lambda g: ["Labour", "Materials"]
CAT.categoria_defecto = lambda tp: "Labour"
CAT.homonimos = lambda g, n: []
CAT.crear = lambda *a, **k: (st.session_state.__setitem__("_CREAR", k), (True, "CAT-1"))[1]
CAT.actualizar = lambda cid, f: (st.session_state.__setitem__("_ACT", f), (True, "ok"))[1]
CAT.get_item = lambda cid: st.session_state["_IT"]
tenant.exigir = lambda *a, **k: True
CU._usos = lambda *a, **k: None
CAT.resumen = lambda g: {"n": 2, "productos": 1, "servicios": 1, "inactivos": 0}
CAT.list_items = lambda g, **k: st.session_state["_ITEMS"]
CAT.is_configured = lambda: True
_m = st.session_state["_MODO"]
if _m == "alta":
    CU._alta("cliente1")
elif _m == "ficha":
    CU._detalle("cliente1", "CAT-00007")
else:
    CU.render_catalogo("cliente1")
'''
_sav = {k: getattr(CAT, k) for k in ("categorias", "categoria_defecto", "homonimos", "crear", "actualizar",
                                     "get_item", "resumen", "list_items", "is_configured")}
from core import tenant as _ten, catalogo_ui as _CU                            # noqa: E402
_sav2 = (_ten.exigir, _CU._usos)
try:
    at = AppTest.from_string(G_CAT, default_timeout=60)
    at.session_state["_MODO"] = "alta"
    at.run()
    at.radio(key="cat_new_tipo").set_value(CAT.SERVICIO).run()
    _nv = [n for n in at.number_input if n.label == "Sell price/hour (optional)"]
    chk("el alta de un servicio pide «Sell price/hour (optional)», con su ayuda", len(_nv) == 1
        and "charged per hour" in str(_nv[0].help), [n.label for n in at.number_input])
    at.text_input(key="cat_new_nom_0").set_value("Installer")
    at.number_input(key="cat_new_h_0").set_value(8.0)
    at.number_input(key="cat_new_r_0").set_value(60.0)
    at.number_input(key="cat_new_v_0").set_value(95.0)
    next(b for b in at.button if "Save item" in b.label).click().run()
    _k = at.session_state["_CREAR"] if "_CREAR" in at.session_state else {}
    chk("…y lo guarda (`tarifa_venta_` 95)", not at.exception and _k.get("tarifa_venta_") == 95.0
        and _k.get("tarifa_hora") == 60.0, ([e.value for e in at.exception][:1], _k))
    at.radio(key="cat_new_tipo").set_value(CAT.PRODUCTO).run()
    chk("…un producto no lo pide", not [n for n in at.number_input if n.label == "Sell price/hour (optional)"])

    at = AppTest.from_string(G_CAT, default_timeout=60)
    at.session_state["_MODO"] = "ficha"
    at.session_state["_IT"] = SERV
    at.run()
    _nv = [n for n in at.number_input if n.label == "Sell price/hour (optional)"]
    chk("la ficha de un servicio enseña su precio de venta (95)", len(_nv) == 1 and _nv[0].value == 95.0,
        ([e.value for e in at.exception][:1], [(n.label, n.value) for n in at.number_input]))
    _nv[0].set_value(110.0)
    next(b for b in at.button if "Save changes" in b.label).click().run()
    _a = at.session_state["_ACT"] if "_ACT" in at.session_state else {}
    chk("…y lo cambia (`SellRate` 110.0)", _a.get("SellRate") == "110.0", _a)
    _nv = [n for n in at.number_input if n.label == "Sell price/hour (optional)"]
    _nv[0].set_value(0.0)
    next(b for b in at.button if "Save changes" in b.label).click().run()
    chk("…a 0 lo quita (se cotiza por margen)", at.session_state["_ACT"].get("SellRate") == "")
    at.radio(key="cat_ed_tipo_CAT-00007").set_value(CAT.PRODUCTO).run()
    next(b for b in at.button if "Save changes" in b.label).click().run()
    chk("…y pasado a producto, se quita", at.session_state["_ACT"].get("SellRate") == ""
        and at.session_state["_ACT"].get("Type") == CAT.PRODUCTO)

    at = AppTest.from_string(G_CAT, default_timeout=60)
    at.session_state["_MODO"] = "tabla"
    at.session_state["_ITEMS"] = [SERV, PROD, SERV_SIN]
    at.run()
    _df = at.dataframe[0].value if at.dataframe else None
    chk("la tabla con «Sell/h»: «$95/h» sin escapar (una celda no es markdown) y vacío sin precio o en un producto",
        _df is not None and list(_df["Venta"]) == ["$95/h", "", ""],
        ([e.value for e in at.exception][:1], None if _df is None else list(_df.get("Venta", []))))
finally:
    for k, v in _sav.items():
        setattr(CAT, k, v)
    _ten.exigir, _CU._usos = _sav2

# ─────────────────────────────────────────────────────────────────────────────
print("\n4. D7 · el oficio de la persona (Login.Trade)")


class _Hoja:
    def __init__(self):
        self.celdas = []

    def update_cell(self, r, c, v):
        self.celdas.append((r, c, v))


_h = _Hoja()
from core import auditoria as _AU                                              # noqa: E402
_sav = (auth._get_login_ws, auth._find_row, auth._invalidate_login, CAT.get_item, _AU.registrar)
try:
    auth._get_login_ws = lambda: (_h, None)
    auth._find_row = lambda ws, u: (7, {"User": u, "Group": "cliente1", "Trade": ""})
    auth._invalidate_login = lambda: None
    _AU.registrar = lambda *a, **k: _h.celdas.append(("audit", a[2] if len(a) > 2 else None))
    CAT.get_item = lambda cid: {"CAT-00007": SERV, "CAT-00008": SERV_SIN, "CAT-00010": AJENO}.get(cid)
    _r1 = auth.set_trade("ana", "CAT-00007")
    _r2 = auth.set_trade("ana", "CAT-00010")
    _r3 = auth.set_trade("ana", "CAT-00008")
    _r4 = auth.set_trade("ana", "")
finally:
    auth._get_login_ws, auth._find_row, auth._invalidate_login, CAT.get_item, _AU.registrar = _sav
_tc = auth._COL["Trade"]
chk("`set_trade` guarda el ID del servicio en la columna Trade, y deja rastro", _r1[0]
    and (7, _tc, "CAT-00007") in _h.celdas and any(c[0] == "audit" for c in _h.celdas), (_r1, _h.celdas))
chk("…uno de OTRA empresa no se guarda", not _r2[0] and "catalogue" in _r2[1], _r2)
chk("…uno sin precio de venta tampoco (lo dice: Finance → Catalogue)", not _r3[0] and "sell price" in _r3[1], _r3)
chk("…y vacío lo quita", _r4[0] and (7, _tc, "") in _h.celdas, _r4)
_sav = auth.list_users
try:
    auth.list_users = lambda g=None: [{"User": "ana", "Trade": "CAT-00007"}, {"User": "bob", "Trade": " "},
                                      {"User": "", "Trade": "CAT-1"}]
    _tm = auth.trade_map("cliente1")
finally:
    auth.list_users = _sav
chk("`trade_map`: por usuario, solo la gente con oficio", _tm == {"ana": "CAT-00007"}, _tm)

G_OF = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import auth_ui as A, auth, catalogo as CAT
CAT.oficios = lambda g, incluir=(): list(st.session_state["_OFS"]) + [
    x for x in st.session_state.get("_EXTRA", []) if x["ID"] in incluir]
auth.set_trade = lambda u, of: (st.session_state.__setitem__("_SET", (u, of)), (True, "Trade saved."))[1]
A._oficio({"User": "ana", "Trade": st.session_state.get("_T0", "")}, "ana", "cliente1", "k")
'''
_sav = (CAT.oficios, auth.set_trade)
try:
    at = AppTest.from_string(G_OF, default_timeout=60)
    at.session_state["_OFS"] = [SERV]
    at.run()
    _sb = at.selectbox(key="k_oficio_")
    chk("Access → «Trade»: «— no trade —» o el servicio con su precio («Installer · $95/h sell», sin escapar)",
        not at.exception and _sb.options == ["— no trade —", "Installer · $95/h sell"]
        and "what they cost you" in str(_sb.help), ([e.value for e in at.exception][:1], getattr(_sb, "options", None)))
    _bt = at.button(key="k_saveoficio")
    chk("…«Save trade» apagado sin cambio", _bt.disabled)
    _sb.set_value("CAT-00007").run()
    at.button(key="k_saveoficio").click().run()
    chk("…elegido y guardado con `set_trade`", at.session_state["_SET"] == ("ana", "CAT-00007"),
        at.session_state["_SET"] if "_SET" in at.session_state else None)
    at = AppTest.from_string(G_OF, default_timeout=60)
    at.session_state["_OFS"] = []
    at.run()
    chk("sin ningún servicio con precio de venta, lo dice (Finance → Catalogue) en vez de un selector vacío",
        not at.selectbox and any("no labour service has a sell price" in c.value for c in at.caption))
    at = AppTest.from_string(G_OF, default_timeout=60)
    at.session_state["_OFS"] = []
    at.session_state["_EXTRA"] = [SERV_SIN]
    at.session_state["_T0"] = "CAT-00008"
    at.run()
    _sb = at.selectbox(key="k_oficio_CAT-00008")
    chk("el oficio guardado sigue en la lista aunque ya no tenga precio («no sell price»)",
        _sb.value == "CAT-00008" and "Helper · no sell price" in _sb.options, getattr(_sb, "options", None))
finally:
    CAT.oficios, auth.set_trade = _sav
_au = fuente("core/auth_ui.py")
# ⚠️ por AST, no por texto (lo destapó romper_v757: con la llamada comentada, «_oficio(u, sel, grupo, k)» seguía en el
# fichero): una LLAMADA de verdad dentro de la ficha, en el mismo bloque que «Save rate»
_fu = next(n for n in ast.walk(ast.parse(_au)) if isinstance(n, ast.FunctionDef) and n.name == "_ficha_usuario")
_llam = [n for n in ast.walk(_fu) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_oficio"
         and [ast.unparse(a) for a in n.args] == ["u", "sel", "grupo", "k"]]
_bloq = [b for b in ast.walk(_fu) if isinstance(b, ast.With) and any(
    isinstance(x, ast.Expr) and isinstance(x.value, ast.Call) and getattr(x.value.func, "id", "") == "_oficio"
    for x in b.body) and "_tarifa_persona(u, sel, grupo, k)" in ast.unparse(b)]           # v774 · la de «Save rate», en su función
chk("…va en la ficha junto a «Hourly rate» (una llamada de verdad, en el bloque de «Save rate»), con la etiqueta al día "
    "(trampa 62)", len(_llam) == 1 and len(_bloq) == 1
    and 'ui.etiquetas_al_dia(f"{k}_oficio_{_t0}", _ops, _etq_of)' in _au, (len(_llam), len(_bloq)))

# ─────────────────────────────────────────────────────────────────────────────
print("\n5. D7 · el precio de un trabajo y la ganancia por hora de una obra")
_sav = (E.costo_trabajo, auth.trade_map, CAT.get_item)
try:
    E.costo_trabajo = lambda jid, g: {"total": 700, "compras": 120, "personas": [
        {"usuario": "ana", "horas": 7.5}, {"usuario": "bob", "horas": 2}, {"usuario": "cid", "horas": 0}]}
    auth.trade_map = lambda g=None: {"ana": "CAT-00007", "bob": "CAT-00010"}
    CAT.get_item = lambda cid: {"CAT-00007": SERV, "CAT-00010": AJENO}.get(cid)
    _po = F.precio_por_oficios("JOB-0001", "cliente1")
finally:
    E.costo_trabajo, auth.trade_map, CAT.get_item = _sav
chk("⚠️ Σ horas × el precio del oficio + recibos a costo; quien no tiene oficio (o uno ajeno) no suma y se nombra",
    _po["total"] == 832.5 and _po["mano_obra"] == 712.5 and _po["sin_oficio"] == ["bob"]
    and [p["usuario"] for p in _po["personas"]] == ["ana"], _po)
G_JOB = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import jobs_ui as JU, expenses as E, finance as F
E.costo_trabajo = lambda jid, g: {"total": 700}
F.precio_por_oficios = lambda jid, g: st.session_state["_PO"]
JU._nombres = lambda us: {"ana": "Ana Torres", "bob": "Bob Lee"}
JU._pedir_precio({"ID": "JOB-0001"}, "cliente1")
'''
_sav = (E.costo_trabajo, F.precio_por_oficios)
from core import jobs_ui as _JU                                                # noqa: E402
_sav3 = _JU._nombres
try:
    at = AppTest.from_string(G_JOB, default_timeout=60)
    at.session_state["_PO"] = _po
    at.run()
    _cap = " ".join(c.value for c in at.caption)
    _ni = at.number_input(key="jobd_precio_JOB-0001")
    chk("«Close and invoice» sin precio: la caja trae lo de los oficios ($832.50) y lo explica",
        not at.exception and _ni.value == 832.5 and "From their trades: Ana Torres 7.5 h × \\$95 (Installer)" in _cap
        and "receipts at cost" in _cap, ([e.value for e in at.exception][:1], _ni.value, _cap[:400]))
    chk("…y nombra a quien no tiene oficio (Planning → Workers)", "No trade with a sell price" in _cap
        and "Bob Lee" in _cap)
    at = AppTest.from_string(G_JOB, default_timeout=60)
    at.session_state["_PO"] = {"total": 120, "mano_obra": 0, "compras": 120, "personas": [], "sin_oficio": []}
    at.run()
    chk("…sin nadie con oficio, la caja a 0 como antes (no se inventa un precio)",
        at.number_input(key="jobd_precio_JOB-0001").value == 0.0)
finally:
    E.costo_trabajo, F.precio_por_oficios = _sav
    _JU._nombres = _sav3
_ju = fuente("core/jobs_ui.py")
chk("el precio de un trabajo creado con un servicio con precio de venta empieza en horas × precio",
    "_pv = CAT.precio_venta_de(it, cant)" in _ju and "(round(_pv - costo, 2) if _pv > 0 else" in _ju)

G_GH = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import projects_ui as PU, projects as P, auth, catalogo as CAT, theme as T
# ⚠️ v758 · la obra falsa con las cabeceras REALES de la hoja (`PROJECTS_HEADERS`), no escritas a mano: con «Grupo» a
# mano el guardián aprobaba un `_por_oficio` que en producción no enseñaba nada (la columna es «Group»; trampa 42)
P.get_project = lambda pid: dict({h: "" for h in P.PROJECTS_HEADERS}, ID=pid, **{P.PROJECTS_HEADERS[1]: "cliente1"})
auth.trade_map = lambda g=None: {"ana": "CAT-00007", "bob": "CAT-00007"}
CAT.get_item = lambda cid: st.session_state["_SERV"]
P.cambiar_ganancia_hora = lambda pid, d: (st.session_state.__setitem__("_GH", d), (True, "Saved."))[1]
PU._por_oficio("PRJ-0001", [{"usuario": "ana", "tarifa": 60}, {"usuario": "bob", "tarifa": 120}, {"usuario": "cid", "tarifa": 50}],
               st.session_state.get("_GH0", {}), {"ana": "Ana Torres", "bob": "Bob Lee", "cid": "Cid"}, T)
'''
_sav = (P.get_project, auth.trade_map, CAT.get_item, P.set_ganancia_hora, P.cambiar_ganancia_hora)
try:
    at = AppTest.from_string(G_GH, default_timeout=60)
    at.session_state["_SERV"] = SERV
    at.session_state["_GH0"] = {"cid": 10}
    at.run()
    _cap = " ".join(c.value for c in at.caption)
    chk("la ganancia por hora de una obra: dice a cuánto vende el oficio de cada uno, y quién vende por debajo de su costo",
        not at.exception and "Their trades sell at: Ana Torres \\$95/h (Installer)" in _cap
        and "sell at or below what the person costs" in _cap and "Bob Lee" in _cap,
        ([e.value for e in at.exception][:1], _cap[:500]))
    at.button(key="gh_oficio_PRJ-0001").click().run()
    chk("⚠️ «Use their trade prices»: profit/h = precio − costo de quien tiene oficio; los demás, como estaban",
        # v771: se manda SOLO lo que cambia (a los demás no se les toca) y la tabla nace otra vez (`edicion.soltar`)
        at.session_state["_GH"] == {"ana": 35.0} and at.session_state["_edt_gh_ed_PRJ-0001"]["gen"] == 1,
        at.session_state["_GH"] if "_GH" in at.session_state else None)
    at = AppTest.from_string(G_GH, default_timeout=60)
    at.session_state["_SERV"] = SERV
    at.session_state["_GH0"] = {"ana": 35.0}
    at.run()
    chk("…apagado cuando ya está así", at.button(key="gh_oficio_PRJ-0001").disabled)
finally:
    P.get_project, auth.trade_map, CAT.get_item, P.set_ganancia_hora, P.cambiar_ganancia_hora = _sav
_pu = fuente("core/projects_ui.py")
chk("…y la tabla de la ganancia por hora cambia de clave tras él (trampa 31: si no, enseña lo tecleado antes)",
    _pu.count('edicion.soltar(f"gh_ed_{pid}")') == 1 and 'f"gh_ed_{pid}", [str(x.get("usuario", "")) for x in _items]' in _pu)

# ─────────────────────────────────────────────────────────────────────────────
print("\n6. D9 · la IA lee la credencial: lo que devuelve, validado")
_v, _m = CLX.validar({"readable": True, "type": "Dogging (DG)", "type_other": "", "hrw_classes": ["DG", "RB", "LF"],
                      "number": " HRW  123 456 ", "licence_class": "C", "issued": "2024-03-11", "expiry": "2029-03-11",
                      "holder_name": "TORRES,  ANA"})
chk("una tarjeta de High Risk Work: el tipo, el número limpio, las fechas y las OTRAS clases de la misma tarjeta",
    _v and _v["tipo"] == "Dogging (DG)" and _v["numero"] == "HRW 123 456" and _v["clase"] == ""
    and _v["emision"] == date(2024, 3, 11) and _v["vencimiento"] == date(2029, 3, 11)
    and _v["otras"] == ["Rigging Basic (RB)", "Forklift (LF)"] and _v["titular"] == "TORRES, ANA", _v)
_v, _m = CLX.validar({"readable": True, "type": "", "type_other": "", "hrw_classes": ["RB"], "number": "1",
                      "licence_class": "", "issued": "", "expiry": "", "holder_name": ""})
chk("…sin tipo y con una clase, la clase es el tipo", _v and _v["tipo"] == "Rigging Basic (RB)" and _v["otras"] == [])
_v, _m = CLX.validar({"readable": True, "type": "White Card", "type_other": "", "hrw_classes": [], "number": "CGI1",
                      "licence_class": "", "issued": "2020-01-05", "expiry": "2030-01-01", "holder_name": ""})
chk("una White Card no vence (v633): una fecha leída ahí no se pone", _v and _v["vencimiento"] is None)
_v, _m = CLX.validar({"readable": True, "type": "Driver License", "type_other": "", "hrw_classes": [], "number": "",
                      "licence_class": "HR", "issued": "2026-01-01", "expiry": "2020-01-01", "holder_name": ""})
chk("un carné: su clase; caducar antes de emitirse = una mal leída → la caducidad vacía y dicho",
    _v and _v["clase"] == "HR" and _v["vencimiento"] is None and _v["descartado"] == ["expiry"], _v)
_v, _m = CLX.validar({"readable": True, "type": "Bogus", "type_other": "Confined Space", "hrw_classes": ["XX"],
                      "number": "9", "licence_class": "", "issued": "31/12/2020", "expiry": "2031-02-30",
                      "holder_name": ""})
chk("lo que no vale se descarta, nunca se adivina: un tipo fuera del catálogo → «Other» con su nombre; fechas imposibles",
    _v and _v["tipo"] == "Other" and _v["tipo_otro"] == "Confined Space" and _v["emision"] is None
    and _v["vencimiento"] is None and set(_v["descartado"]) == {"type", "issued", "expiry"}, _v)
_v, _m = CLX.validar({"readable": True, "type": "First Aid", "type_other": "", "hrw_classes": [], "number": "7",
                      "licence_class": "", "issued": "1889-05-01", "expiry": "2199-01-01", "holder_name": ""})
# ⚠️ añadido tras la batería (escapó «sin el tope de 1990-2100»): las fechas imposibles de arriba lo eran por FORMATO;
# estas son fechas válidas fuera de lo que una credencial puede decir (un año mal leído)
chk("⚠️ …y una fecha válida pero fuera de 1990-2100 (un año mal leído) tampoco se pone",
    _v and _v["emision"] is None and _v["vencimiento"] is None and {"issued", "expiry"} <= set(_v["descartado"]), _v)
chk("ilegible o sin nada útil → sin lectura (se rellena a mano)",
    CLX.validar({"readable": False})[1] == "unreadable"
    and CLX.validar({"readable": True, "type": "", "type_other": "", "hrw_classes": [], "number": "",
                     "licence_class": "", "issued": "", "expiry": "", "holder_name": "X"})[1] == "nothing")
chk("el nombre: «TORRES, ANA» se parece a «Ana Torres»; «John Smith» no",
    CLX.parecido_nombre("TORRES, ANA", "Ana Torres") and not CLX.parecido_nombre("John Smith", "Ana Torres")
    and CLX.parecido_nombre("", "Ana"))

print("\n7. D9 · la llamada (con un cliente falso: sin gastar)")
from PIL import Image                                                          # noqa: E402
_b = io.BytesIO()
Image.new("RGB", (40, 20), (200, 10, 10)).save(_b, "PNG")
_PNG = _b.getvalue()
_bl = CLX._bloque(_PNG, "image/png")
chk("una foto va como JPEG (la del asistente: `chat_ui.foto_para_api`)", _bl["type"] == "image"
    and _bl["source"]["media_type"] == "image/jpeg" and base64.b64decode(_bl["source"]["data"])[:2] == b"\xff\xd8")
_bl = CLX._bloque(b"%PDF-1.4 hola", "")
chk("un PDF va tal cual, como documento", _bl["type"] == "document"
    and _bl["source"]["media_type"] == "application/pdf")
try:
    CLX._bloque(b"%PDF-" + b"0" * (CLX.MAX_PDF + 1), "application/pdf")
    _gr = None
except CLX._Fallo as e:
    _gr = str(e)
chk("…uno de más de 5 MB no se manda", _gr == "too_big")


class _Bloque:
    def __init__(self, tipo, texto=""):
        self.type, self.text = tipo, texto


class _Resp:
    def __init__(self, stop, crudo):
        self.stop_reason = stop
        self.content = [_Bloque("thinking"), _Bloque("text", json.dumps(crudo))]
        self.model = "claude-sonnet-5-5"
        self.usage = type("U", (), {"input_tokens": 1500, "output_tokens": 90})()


_LLAM = []


class _Cliente:
    def __init__(self, **k):
        _LLAM.append(("init", k))
        self.beta = self
        self.messages = self

    def create(self, **k):
        _LLAM.append(("create", k))
        return _RESP[0]


_CRUDO = {"readable": True, "type": "First Aid", "type_other": "", "hrw_classes": [], "number": "FA-77",
          "licence_class": "", "issued": "2025-06-01", "expiry": "2028-06-01", "holder_name": "Ana Torres"}
_RESP = [_Resp("end_turn", _CRUDO)]
_sav = CLX.anthropic.Anthropic if CLX.anthropic else None
try:
    CLX.anthropic.Anthropic = _Cliente
    _l1 = CLX.leer(_PNG, "image/png", hoy=date(2026, 12, 20), api_key="x")
    _RESP[0] = _Resp("refusal", {})
    _l2 = CLX.leer(_PNG, "image/png", hoy=date(2026, 12, 20), api_key="x")
    _RESP[0] = _Resp("max_tokens", {})
    _l3 = CLX.leer(_PNG, "image/png", hoy=date(2026, 12, 20), api_key="x")
finally:
    if _sav:
        CLX.anthropic.Anthropic = _sav
_c = next((k for n, k in _LLAM if n == "create"), {})
chk("lee la lectura por su `type` (el razonamiento va antes) y la valida", _l1[0] and _l1[0]["numero"] == "FA-77"
    and _l1[0]["vencimiento"] == date(2028, 6, 1), _l1)
chk("Sonnet 5.5, esfuerzo bajo, salida con esquema (tipos del catálogo, clases de carné) y el respaldo del servidor",
    _c.get("model") == "claude-sonnet-5-5" and _c.get("output_config", {}).get("effort") == "low"
    and _c["output_config"]["format"]["schema"]["properties"]["type"]["enum"][:2] == ["White Card", "Forklift (LF)"]
    and _c.get("fallbacks") == "default" and _c.get("betas") == ["server-side-fallback-2026-07-01"], _c.keys())
_txt = [b for b in _c["messages"][0]["content"] if b.get("type") == "text"]
chk("⚠️ el día de hoy, con el mes en letras (trampa 54), y el día DELANTE dicho en las instrucciones",
    _txt and "Today is 20 December 2026" in _txt[0]["text"] and "DAY first" in _c.get("system", ""), _txt)
chk("un rechazo o un corte por tokens, sin leer el JSON", _l2 == (None, "refusal") and _l3 == (None, "max_tokens"))
chk("sin clave (y bajo AppTest no la hay, trampa 44), no llama", CLX.leer(_PNG, "image/png", api_key="") == (None, "no_key")
    and "return parte_agente.clave_api()" in fuente("core/credencial_lectura.py"))

# ─────────────────────────────────────────────────────────────────────────────
print("\n8. D9 · el alta de la credencial: la foto rellena, la persona confirma")
G_ADD = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import auth_ui as A, credentials as C, credencial_lectura as CLX, auth
from datetime import date
class _F:
    name, type = "card.jpg", "image/jpeg"
    def getvalue(self):
        return st.session_state["_BYTES"]
_fu = st.file_uploader
def _subir(label, *a, **k):
    if str(k.get("key", "")).startswith("t_file_") and st.session_state.get("_BYTES"):
        return _F()
    return None
st.file_uploader = _subir
C.is_configured = lambda: True
C.list_for = lambda u: []
A.clock.today = lambda *a, **k: date(2026, 12, 20)
auth.get_user = lambda u: {"User": u, "Name": "Ana Torres"}
CLX.disponible = lambda *a, **k: True
def _leer(datos, mime="", hoy=None, api_key=None):
    st.session_state["_N"] = st.session_state.get("_N", 0) + 1
    return st.session_state["_LEC"]
CLX.leer = _leer
C.upload_file = lambda *a, **k: "DRV-1"
C.add = lambda *a, **k: (st.session_state.__setitem__("_ADD", a), (True, "Credential added."))[1]
try:
    A.render_credenciales("ana", "cliente1", editable=True, key_prefix="t")
finally:
    st.file_uploader = _fu
'''
from core import credentials as _C, clock as _CK                               # noqa: E402
_sav = (st.file_uploader, _C.is_configured, _C.list_for, _CK.today, auth.get_user, CLX.disponible, CLX.leer,
        _C.upload_file, _C.add)
_LEC = ({"tipo": "Dogging (DG)", "tipo_otro": "", "numero": "HRW 123", "clase": "", "emision": date(2024, 3, 11),
         "vencimiento": date(2029, 3, 11), "titular": "TORRES, ANA", "otras": ["Rigging Basic (RB)"],
         "descartado": []}, {"seg": 2})
try:
    at = AppTest.from_string(G_ADD, default_timeout=60)
    at.session_state["_LEC"] = _LEC
    at.run()
    chk("sin foto, el alta como siempre (no lee nada)", not at.exception and "_N" not in at.session_state
        and at.selectbox(key="t_tipo").value == "White Card", [e.value for e in at.exception][:1])
    at.session_state["_BYTES"] = b"foto-1"
    at.run()
    _inf = " ".join(i.value for i in at.info)
    _cap = " ".join(c.value for c in at.caption)
    chk("⚠️ con la foto: el tipo, el número y las fechas, PUESTOS en el formulario",
        not at.exception and at.selectbox(key="t_tipo").value == "Dogging (DG)"
        and at.text_input(key="t_num_0").value == "HRW 123" and at.date_input(key="t_emi_0").value == date(2024, 3, 11)
        and at.date_input(key="t_ven_0").value == date(2029, 3, 11),
        ([e.value for e in at.exception][:1], at.selectbox(key="t_tipo").value))
    chk("…dice qué leyó y que se comprueba y se pulsa «Add»", "Read from the card" in _inf and "press **Add**" in _inf
        and "11/03/2029" in _inf, _inf)
    chk("…el nombre impreso (se parece: sin aviso) y las otras clases de la misma tarjeta",
        "Name on the card" in _cap and "TORRES" in _cap and "also shows Rigging Basic (RB)" in _cap
        and not at.warning, _cap)
    at.run()
    chk("⚠️ lee UNA vez por archivo (cada pasada trae el archivo otra vez)", at.session_state["_N"] == 1,
        at.session_state["_N"])
    # ⚠️ lo corregido se pone justo antes del envío (trampa 58: AppTest ignora un campo de formulario sin enviar); si
    # la app volviera a poner lo leído en cada pasada, pisaría «HRW 123-B» en esa misma pasada y el «Add» lo delataría
    _add = next(b for b in at.button if b.label == "Add")
    at.text_input(key="t_num_0").set_value("HRW 123-B")
    _add.click().run()
    _a = at.session_state["_ADD"] if "_ADD" in at.session_state else ()
    chk("⚠️ «Add» guarda lo del formulario (lo CORREGIDO por la persona, no lo leído), con la foto subida",
        _a[2:5] == ("Dogging (DG)", "HRW 123-B", "") and _a[5:7] == ("2024-03-11", "2029-03-11")
        and _a[7:9] == ("DRV-1", "card.jpg"), _a)
    at = AppTest.from_string(G_ADD, default_timeout=60)
    at.session_state["_LEC"] = (dict(_LEC[0], titular="John Smith", otras=[]), {})
    at.session_state["_BYTES"] = b"foto-2"
    at.run()
    chk("un nombre que no se parece al de la persona → «is it this person's card?»",
        any("John Smith" in w.value and "this person's" in w.value for w in at.warning))
    at = AppTest.from_string(G_ADD, default_timeout=60)
    at.session_state["_LEC"] = (None, "unreadable")
    at.session_state["_BYTES"] = b"foto-3"
    at.run()
    chk("sin lectura: lo dice y se rellena a mano (nada puesto)", any("fill it in by hand" in c.value for c in at.caption)
        and at.selectbox(key="t_tipo").value == "White Card" and at.text_input(key="t_num_0").value == "")
finally:
    (st.file_uploader, _C.is_configured, _C.list_for, _CK.today, auth.get_user, CLX.disponible, CLX.leer,
     _C.upload_file, _C.add) = _sav
_af = fuente("core/auth_ui.py")
_i_up = _af.index('key=f"{key_prefix}_file_{_cg}"')
_i_form = _af.index('with st.form(f"{key_prefix}_add_{usuario}_{_cg}"')
_i_tipo = _af.index('tipo = st.selectbox(t("Type"), C.CATALOGO, key=f"{key_prefix}_tipo")')
chk("la foto va ANTES del tipo y FUERA del formulario (dentro no habría pasada hasta el envío)",
    _i_up < _i_tipo < _i_form)

print("\n9. D9 · «Renew» del Home: la caducidad de la tarjeta nueva")
G_REN = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import necesita_ui as NU, auth_ui as A, credencial_lectura as CLX
from datetime import date
class _F:
    name, type = "new.pdf", "application/pdf"
    def getvalue(self):
        return st.session_state["_BYTES"]
_fu = st.file_uploader
st.file_uploader = lambda label, *a, **k: _F() if st.session_state.get("_BYTES") else None
NU.clock.today = lambda *a, **k: date(2026, 12, 20)
A.clock.today = lambda *a, **k: date(2026, 12, 20)
CLX.disponible = lambda *a, **k: True
CLX.leer = lambda datos, mime="", hoy=None, api_key=None: st.session_state["_LEC"]
try:
    NU._p_credenciales({"id": "CR-1", "usuario": "ana", "nombre": "Ana Torres", "tipo": "First Aid", "dias": 12,
                        "vencimiento": "2027-01-01"}, "cliente1", "rk")
finally:
    st.file_uploader = _fu
'''
_sav = (st.file_uploader, _CK.today, CLX.disponible, CLX.leer)
try:
    at = AppTest.from_string(G_REN, default_timeout=60)
    at.session_state["_LEC"] = (dict(_LEC[0], tipo="First Aid", vencimiento=date(2029, 12, 1), titular="Ana Torres"), {})
    at.session_state["_BYTES"] = b"pdf-1"
    at.run()
    chk("⚠️ la tarjeta nueva subida → su caducidad en «New expiry», dicho", not at.exception
        and at.date_input(key="rk_f").value == date(2029, 12, 1)
        and any("expires 01/12/2029" in i.value for i in at.info), ([e.value for e in at.exception][:1],))
    at = AppTest.from_string(G_REN, default_timeout=60)
    at.session_state["_LEC"] = (dict(_LEC[0], tipo="Forklift (LF)", vencimiento=date(2026, 1, 1),
                                     titular="John Smith"), {})
    at.session_state["_BYTES"] = b"pdf-2"
    at.run()
    _w = " ".join(w.value for w in at.warning)
    chk("…una caducidad ya pasada no se pone («not a renewal»), y otro tipo u otra persona se dicen",
        at.date_input(key="rk_f").value is None and "not a renewal" in _w and "looks like a **Forklift (LF)**" in _w
        and "John Smith" in _w, _w)
finally:
    st.file_uploader, _CK.today, CLX.disponible, CLX.leer = _sav
_nf = fuente("core/necesita_ui.py")
chk("…la tarjeta va FUERA del formulario de «Renew»",
    _nf.index('key=f"{k}_a"') < _nf.index('with st.form(f"{k}_form"'))

# ─────────────────────────────────────────────────────────────────────────────
print("\n10. Lo visto al medir v756")
_hu = fuente("core/home_ui.py")
_th = ast.parse(_hu)
_cl = next((n for n in ast.walk(_th) if isinstance(n, ast.Call) and any(
    k.arg == "key" and ast.unparse(k.value) == "'busq_limpiar'" for k in n.keywords)), None)
_kw = {k.arg: ast.unparse(k.value) for k in _cl.keywords} if _cl else {}
chk("(2) «Clear» a su ancho y sin partir, en una fila flexible con el título",
    _kw.get("width") == "'content'" and _kw.get("wrap") == "False"
    and 'st.container(horizontal=True, gap="small", vertical_alignment="center", key="cpx_busq_cab")' in _hu, _kw)
_js = HU._TRAMPA_ARRIBA.replace("<script>", "").replace("</script>", "")
_harn = r'''
var reloj=0; var Date={now:function(){return reloj;}};
function boton(){return {disabled:false,offsetParent:{},clicks:0,click:function(){this.clicks++;}};}
var back=boton(), fwd=boton();
var P={document:{querySelectorAll:function(s){return s.indexOf('nav_back_btn')>=0?[back]:(s.indexOf('nav_fwd_btn')>=0?[fwd]:[]);}}};
var oyentes=[], entradas=[{idx:5}], pos=0, llamadas={push:0,replace:0};
var T={history:{get state(){return entradas[pos];},
  pushState:function(s){llamadas.push++;entradas=entradas.slice(0,pos+1);entradas.push(s);pos=entradas.length-1;},
  replaceState:function(s){llamadas.replace++;entradas[pos]=s;}},
  addEventListener:function(ev,f){if(ev==='popstate')oyentes.push(f);}};
var window={parent:P,top:T};
function ir(d){pos+=d;var s=entradas[pos];oyentes.forEach(function(f){f({state:s});});}
var out={};
(function(){ CODIGO })();
T.history.pushState({idx:6},'',null); T.history.pushState({idx:7},'',null);
out.n0=entradas.length;
reloj=1000; ir(-1); out.atras=[back.clicks,fwd.clicks];
T.history.pushState({idx:8},'',null); T.history.pushState({idx:9},'',null);
out.n1=entradas.length; out.adelanteExiste=pos<entradas.length-1;
reloj=2000; ir(+1); out.adelante=[back.clicks,fwd.clicks];
T.history.pushState({idx:10},'',null);
reloj=20000; T.history.pushState({idx:11},'',null);
out.n2=entradas.length; out.pos=pos;
ir(-1); out.atras2=[back.clicks,fwd.clicks];
out.cpx=entradas.map(function(e){return e.__cpx;});
console.log(JSON.stringify(out));
'''.replace("CODIGO", _js)
try:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(_harn)
        _fj = f.name
    _res = subprocess.run(["node", _fj], capture_output=True, text=True, timeout=60)
    _o = json.loads(_res.stdout.strip().splitlines()[-1]) if _res.stdout.strip() else {"err": _res.stderr[-400:]}
except Exception as e:
    _o = {"error": repr(e)}
finally:
    try:
        os.unlink(_fj)
    except Exception:
        pass
chk("(1) node: el atrás del navegador pulsa «←»", _o.get("n0") == 3 and _o.get("atras") == [1, 0], _o)
chk("⚠️ …y lo que el envoltorio apunta al navegar la app (dos pushState) NO borra lo de adelante",
    _o.get("n1") == 3 and _o.get("adelanteExiste") is True, _o)
chk("⚠️ …así que el ADELANTE del navegador llega y pulsa «→»", _o.get("adelante") == [1, 1], _o)
chk("…pasados los 4 s, una navegación nueva vuelve a ser una entrada nueva (y vacía lo de adelante, como siempre)",
    _o.get("n2") == 4 and _o.get("pos") == 3, _o)
chk("…y la dirección sigue bien con las entradas reescritas (posición propia `__cpx`)",
    _o.get("atras2") == [2, 1] and _o.get("cpx") == [None, 6, 7, 8], _o)   # la de antes de instalarse, por su idx

# ─────────────────────────────────────────────────────────────────────────────
print("\n11. La migración y lo de siempre")
_mig = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sueltos", "migrar_v757_oficio.py")
chk("la migración de las dos columnas, adelantada con el `get_sheet` de la app (trampa 59)",
    os.path.exists(_mig) and "timeclock.get_sheet(hoja, tuple(heads), g)" in io.open(_mig, encoding="utf-8").read())
chk("el módulo de la lectura no tiene pantalla (sin `_ui`, trampa 61) y no importa streamlit arriba",
    "import streamlit" not in fuente("core/credencial_lectura.py").split('"""', 2)[2].split("def ")[0])
_ng = fuente("../NEGOCIO.md")
chk("NEGOCIO.md: el oficio y la credencial leída", "oficio" in _ng and "lee la foto de la credencial" in _ng)

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
sys.exit(1 if FALLOS else 0)
