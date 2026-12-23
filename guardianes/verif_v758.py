# -*- coding: utf-8 -*-
"""v758 · el Pending Items Tracker del 07/12 validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 8ª tanda:
el dinero de la obra a la vista. «Correcto / Ya puedes continuar con todo y no dejes nada pendiente».

#58   La BARRA de dinero en la cabecera de la obra (maqueta D11 aprobada, C:\\CopeX\\diseno\\tracker_d11): azul =
      facturado, ámbar = hecho y sin facturar, gris = el resto del contrato, la marca negra = cuánto va hecho; el caso
      en un chip («Invoiced ahead of the work», «Ready to invoice», «Fully invoiced», «Nothing to invoice yet») y las
      cuatro cifras que se pulsan (Invoiced → sus facturas; Not invoiced → «Invoice»; Work done → Status; Budget (cost)
      → Costs, o Data sin presupuesto). En la lista de la cartera, la columna «Invoiced» junto a «Progress».
M2    Todo SIN GST, y dicho: en la barra, en el caso y en la columna («Not invoiced · ex GST»).
M3    Una obra a costo (sin precio fijo) no tiene total: «Cost plus · no fixed price», lo hecho y lo facturado.
Lo visto al medir v757: (1) `_por_oficio` leía la columna «Grupo» (la hoja dice «Group») y en producción no ofrecía
nada; (2) el ADELANTE del navegador seguía sin llegar: el MARCO de la app apunta sus propias entradas en el historial
compartido (Streamlit, `pushState` de «/~/+/?s=…») y la trampa de v205 volvía a apuntar `{c:1}`: las dos borran lo de
adelante. En el Cloud, el `pushState` del marco es un `replaceState`.

Sin red ni escrituras: lo sustituido se guarda y se restaura (trampa 48); la trampa del navegador, en node contra un
historial COMPARTIDO de dos ventanas (el de v757 solo tenía la de arriba, y por eso no lo vio).
"""
import ast
import io
import json
import os
import re
import subprocess
import sys
import tempfile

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
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


import streamlit as st                                                         # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import invoices as INV, finance as F, projects as P                  # noqa: E402
from core import home_ui as HU, projects_ui as PU                              # noqa: E402


def obra(**kw):
    """Una obra con las cabeceras REALES de la hoja (trampa 42)."""
    d = {h: "" for h in P.PROJECTS_HEADERS}
    d.update(ID="PRJ-0001", Group="cliente1")
    d.update(kw)
    return d


def factura(fid, num, lineas, estado="Pending"):
    d = {h: "" for h in INV.FACTURAS_HEADERS}
    d.update(ID=fid, Group="cliente1", Number=num, Status=estado, ClientName="Meridian",
             LinesJSON=json.dumps(lineas), Total=str(sum(x["importe"] for x in lineas)), Created="2026-12-01")
    return d


# ─────────────────────────────────────────────────────────────────────────────
print("1. Lo ganado, en UN sitio (`ganado_de`), con la regla de siempre")


def ganado_viejo(rev, p, avance):
    """La regla de `por_certificar` tal como era en v757 (copiada del commit f212540)."""
    ingreso = float(rev["ingreso"])
    m = rev.get("modelo", "")
    if m == "cotizado":
        return round(ingreso * avance / 100.0, 2)
    if m == "trabajo":
        from core import jobs as _J
        return ingreso if _J.estado(p) in (_J.HECHO, _J.CERRADO, _J.ARCHIVADO) else 0.0
    return round(ingreso - float(rev.get("ganancia_fija") or 0) * (1 - avance / 100.0), 2)


_casos = [({"ingreso": 73692, "modelo": "cotizado"}, obra(), 10.6),
          ({"ingreso": 5000, "modelo": "fija", "ganancia_fija": 1000}, obra(), 50),
          ({"ingreso": 3661, "modelo": "a_costo", "ganancia_fija": 0}, obra(), 20),
          ({"ingreso": 900, "modelo": "rubro+fija", "ganancia_fija": 300}, obra(), 0),
          ({"ingreso": 1200, "modelo": "trabajo"}, obra(), 0)]
chk("`ganado_de` da lo mismo que la regla de v757 en los cinco modelos",
    all(INV.ganado_de(r, p, a) == ganado_viejo(r, p, a) for r, p, a in _casos),
    [(INV.ganado_de(r, p, a), ganado_viejo(r, p, a)) for r, p, a in _casos])
_inv = fuente("core/invoices.py")
_pc = funcion(_inv, "por_certificar")
chk("…y `por_certificar` la usa (no una copia: dos definiciones divergen, v323)",
    _pc is not None and any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "ganado_de" for n in ast.walk(_pc))
    and "ingreso * avance / 100.0" not in ast.unparse(_pc))

# ─────────────────────────────────────────────────────────────────────────────
print("\n2. M3 · qué obra tiene un total")
chk("precio cerrado: con cotización, o un trabajo con precio; a costo (horas, rubro, fija) y un trabajo SIN precio, no",
    INV.precio_cerrado({"modelo": "cotizado"}) and INV.precio_cerrado({"modelo": "trabajo", "sin_precio": False})
    and not INV.precio_cerrado({"modelo": "trabajo", "sin_precio": True})
    and not any(INV.precio_cerrado({"modelo": m}) for m in ("a_costo", "fija", "rubro", "rubro+fija", "")))

# ─────────────────────────────────────────────────────────────────────────────
print("\n3. #58 · la barra: sus cifras, sus anchos y su caso (sin GST: los importes de LÍNEA)")
_sav = (F.project_revenue, INV.facturado_por_proyecto, INV.list_facturas)


def barra(rev, facturado, **kw):
    F.project_revenue = lambda pid, g, p=None: dict(rev)
    INV.facturado_por_proyecto = lambda g: {"PRJ-0001": facturado}
    return INV.barra_dinero("PRJ-0001", "cliente1", obra(**kw))


try:
    _a = barra({"ingreso": 73692, "modelo": "cotizado"}, 20812, Progress="10.6", Budget="61410")
    chk("adelantado (la maqueta, PRJ-0048): total = el contrato; facturado 28.2 %; la marca en 10.6 %; nada por certificar",
        _a["cerrado"] and _a["total"] == 73692 and _a["pendiente"] == 52880 and _a["ganado"] == 7811.35
        and _a["certificable"] == 0 and _a["adelantado"] == 13000.65 and _a["caso"] == "adelantado"
        and _a["pct_facturado"] == 28.2 and _a["pct_listo"] == 0 and _a["pct_hecho"] == 10.6
        and _a["presupuesto"] == 61410, _a)
    _b = barra({"ingreso": 10000, "modelo": "cotizado"}, 2000, Progress="50")
    chk("listo: hecho 5000, facturado 2000 → 3000 esperando (30 % en ámbar)",
        _b["caso"] == "listo" and _b["certificable"] == 3000 and _b["pct_listo"] == 30.0 and _b["pct_facturado"] == 20.0, _b)
    _c = barra({"ingreso": 12780, "modelo": "cotizado"}, 12780, Progress="100")
    _c2 = barra({"ingreso": 10000, "modelo": "cotizado"}, 12000, Progress="100")
    chk("entera: todo facturado; facturado POR ENCIMA del precio no pasa del 100 % de la barra",
        _c["caso"] == "entera" and _c["pct_facturado"] == 100 and _c["pendiente"] == 0
        and _c2["caso"] == "entera" and _c2["pct_facturado"] == 100, (_c, _c2))
    _d = barra({"ingreso": 70150, "modelo": "cotizado"}, 0, Progress="0")
    chk("nada: sin hacer ni facturar", _d["caso"] == "nada" and _d["pct_facturado"] == 0 and _d["pendiente"] == 70150, _d)
    _e = barra({"ingreso": 3661, "modelo": "a_costo", "ganancia_fija": 0}, 0, Progress="20", Budget="95000")
    chk("⚠️ M3 · a costo (PRJ-0034 de la maqueta): SIN total, todo lo trabajado está ganado → listo, la barra entera en ámbar",
        not _e["cerrado"] and _e["total"] is None and _e["certificable"] == 3661 and _e["caso"] == "listo"
        and _e["pct_listo"] == 100.0, _e)
    _f = barra({"ingreso": 5000, "modelo": "fija", "ganancia_fija": 1000}, 1000, Progress="50")
    chk("…con ganancia fija, la fija va por avance: hecho 4500, facturado 1000 → 3500 esperando",
        _f["total"] is None and _f["ganado"] == 4500 and _f["certificable"] == 3500 and _f["pct_listo"] == 70.0, _f)
    _g = barra({"ingreso": 0, "modelo": "trabajo", "sin_precio": True}, 0)
    chk("un trabajo sin precio: sin total ni anchos (ni divide por cero)",
        _g["total"] is None and _g["pct_facturado"] == 0 and _g["caso"] == "nada", _g)
    chk("sin dinero propio → {}: una cancelada (lo dice la cabecera) y un trabajo DE una obra",
        barra({"ingreso": 500, "modelo": "cancelada"}, 0) == {} and barra({"ingreso": 0, "modelo": "trabajo_obra"}, 0) == {})
    _h = barra({"ingreso": 1000, "modelo": "cotizado"}, 0, Progress="abc")
    chk("un avance ilegible cuenta como 0 (no revienta)", _h.get("avance") == 0 and _h["caso"] == "nada", _h)
    # las facturas de la obra (Invoiced → ellas)
    _fs = [factura("F1", "0016", [{"proyecto_id": "PRJ-0001", "importe": 1000}]),
           factura("F2", "0017", [{"proyecto_id": "PRJ-0002", "importe": 50}]),
           factura("F3", "0018", [{"proyecto_id": "PRJ-0002", "importe": 9}, {"proyecto_id": "PRJ-0001", "importe": 5}]),
           factura("F4", "0019", [{"proyecto_id": "PRJ-0001", "importe": 70}], estado="anulada")]
    INV.list_facturas = lambda g=None, c=None: _fs
    chk("las facturas de la obra: las que tienen ALGUNA línea suya, anuladas incluidas (la tabla dice su estado)",
        [f["ID"] for f in INV.facturas_de_proyecto("cliente1", "PRJ-0001")] == ["F1", "F3", "F4"])
finally:
    F.project_revenue, INV.facturado_por_proyecto, INV.list_facturas = _sav
chk("lo facturado es la suma de los importes de LÍNEA (sin impuesto), no el Total con GST",
    "out[pid] = out.get(pid, 0.0) + _num(ln.get(\"importe\"))" in _inv)

# ─────────────────────────────────────────────────────────────────────────────
print("\n4. #58 · la barra en la cabecera (AppTest)")
G_BD = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import projects_ui as PU, invoices as INV
INV.barra_dinero = lambda pid, g, prj=None: st.session_state["_B"]
INV.facturas_de_proyecto = lambda g, pid: st.session_state.get("_FACS", [])
PU._ir_a_facturar = lambda pid, g: st.session_state.__setitem__("_IR", pid)
PU._barra_dinero("PRJ-0001", "cliente1", {}, st.session_state.get("_PEND", 0.0))
'''
_savA = (INV.barra_dinero, INV.facturas_de_proyecto, PU._ir_a_facturar)
_A = {"modelo": "cotizado", "cerrado": True, "total": 73692.0, "ingreso": 73692.0, "facturado": 20812.0,
      "pendiente": 52880.0, "ganado": 7811.35, "certificable": 0.0, "adelantado": 13000.65, "avance": 10.6,
      "caso": "adelantado", "pct_facturado": 28.2, "pct_listo": 0.0, "pct_hecho": 10.6, "presupuesto": 61410.0}
_E = {"modelo": "a_costo", "cerrado": False, "total": None, "ingreso": 3661.0, "facturado": 0.0, "pendiente": 3661.0,
      "ganado": 3661.0, "certificable": 3661.0, "adelantado": 0.0, "avance": 20.0, "caso": "listo",
      "pct_facturado": 0.0, "pct_listo": 100.0, "pct_hecho": 100.0, "presupuesto": 0.0}
_FACS = [factura("F1", "0016", [{"proyecto_id": "PRJ-0001", "importe": 20812}])]


def corre(b, pend, facs=None, antes=None):
    at = AppTest.from_string(G_BD, default_timeout=60)
    at.session_state["_B"] = b
    at.session_state["_PEND"] = pend
    at.session_state["_FACS"] = facs or []
    for k, v in (antes or {}).items():
        at.session_state[k] = v
    at.run()
    return at


def html(at):
    return " ".join(m.value for m in at.markdown)


try:
    at = corre(_A, 52880.0, _FACS)
    _h = html(at)
    chk("sin errores", not at.exception, [e.value for e in at.exception][:1])
    chk("M2 · «Contract $73,692 ex GST» y la nota «All amounts ex GST»",
        "Invoicing" in _h and "Contract <b" in _h and "$73,692</b> ex GST" in _h
        and "All amounts <b>ex GST</b>, the same as on the invoices." in _h, _h[:600])
    chk("la barra: azul al 28.2 %, ámbar a 0, y la marca negra donde va el avance (10.6 %)",
        "width:28.2%;background:#2e6da4" in _h and "width:0.0%;background:#e67e22" in _h
        and "left:10.6%;width:0;border-left:2px solid #1f2937" in _h, _h[:900])
    chk("la leyenda: Invoiced $20,812 · 28 %, Not invoiced $52,880, Work done 11 % · $7,811.35",
        "Invoiced <b>$20,812</b> · 28%" in _h and "Not invoiced <b>$52,880</b>" in _h
        and "Work done <b>11%</b> · $7,811.35" in _h, _h[:1200])
    chk("el caso, en su chip: «Invoiced ahead of the work · $13,000.65»",
        "Invoiced ahead of the work · $13,000.65" in _h, _h[-600:])
    _k = {b.key: b for b in at.button}
    chk("las cuatro cifras, como en la maqueta, y se pulsan",
        all(f"cpxkpi_money_{x}_PRJ-0001" in _k for x in ("fac", "pend", "done", "bud")), list(_k))
    _l1 = _k["cpxkpi_money_fac_PRJ-0001"].label
    chk("…«Invoiced $20,812 · 28 % · Its invoices (1)» (tres líneas: la cifra en grande, trampa 49)",
        _l1.split("\n\n")[0] == "Invoiced" and "20,812" in _l1.split("\n\n")[1]
        and _l1.split("\n\n")[2] == "28% · Its invoices (1)" and len(_l1.split("\n\n")) == 3, _l1)
    chk("…«Budget (cost) $61,410 · Costs» (lo que CUESTA, no el precio)",
        "61,410" in _k["cpxkpi_money_bud_PRJ-0001"].label and _k["cpxkpi_money_bud_PRJ-0001"].label.endswith("Costs"))
    at.button(key="cpxkpi_money_fac_PRJ-0001").click().run()
    chk("«Invoiced» abre la tabla de SUS facturas (con generación en la clave, trampa 31)",
        not at.exception and any(str(getattr(d, "key", "")).startswith("prj_facs_tbl_PRJ-0001_0_") for d in at.dataframe)      # v771: + las filas
        and "_prj_facs_tbl_PRJ-0001_gen" not in at.session_state
        and at.button(key="cpxkpi_money_fac_PRJ-0001").label.endswith("Hide its invoices"),
        ([e.value for e in at.exception][:1], [getattr(d, "key", "") for d in at.dataframe]))
    at.button(key="cpxkpi_money_fac_PRJ-0001").click().run()
    chk("…y la cierra", not any(getattr(d, "key", "").startswith("prj_facs_tbl_") for d in at.dataframe))
    at.button(key="cpxkpi_money_pend_PRJ-0001").click().run()
    chk("«Not invoiced» = «Invoice»: el alta con la obra y su cliente", at.session_state["_IR"] == "PRJ-0001")
    at = corre(_A, 52880.0, _FACS)
    at.button(key="cpxkpi_money_done_PRJ-0001").click().run()
    chk("«Work done» lleva a Status", at.session_state["_prj_sec_pending"] == "📊 Estado")
    at = corre(_A, 52880.0, _FACS)
    at.button(key="cpxkpi_money_bud_PRJ-0001").click().run()
    chk("«Budget (cost)» lleva a Costs", at.session_state["_prj_sec_pending"] == "💰 Costos")

    at = corre(_E, 3661.0)
    _h = html(at)
    _k = {b.key: b for b in at.button}
    chk("⚠️ M3 · a costo: «Cost plus · no fixed price · ex GST», SIN marca de avance, lo esperando primero",
        not at.exception and "Cost plus · <b" in _h and "no fixed price</b> · ex GST" in _h
        and "border-left:2px solid #1f2937" not in _h and "Contract" not in _h
        and _h.index("Work done, not invoiced <b>$3,661</b>") < _h.index("Invoiced <b>$0</b>")
        and "width:100.0%;background:#e67e22" in _h, _h[:1200])
    chk("…«Ready to invoice · $3,661», y lo hecho es lo trabajado («So far, at its price»)",
        "Ready to invoice · $3,661" in _h and _k["cpxkpi_money_done_PRJ-0001"].label.endswith("So far, at its price")
        and "3,661" in _k["cpxkpi_money_done_PRJ-0001"].label, _k["cpxkpi_money_done_PRJ-0001"].label)
    chk("…sin facturas, «Invoiced» va apagada y lo dice; sin presupuesto, «Budget (cost) — · Set it in Data»",
        _k["cpxkpi_money_fac_PRJ-0001"].disabled and _k["cpxkpi_money_fac_PRJ-0001"].label.endswith("No invoices yet")
        and "—" in _k["cpxkpi_money_bud_PRJ-0001"].label and _k["cpxkpi_money_bud_PRJ-0001"].label.endswith("Set it in Data"))
    at.button(key="cpxkpi_money_bud_PRJ-0001").click().run()
    chk("…y esa cifra lleva a Data, donde se pone", at.session_state["_prj_sec_pending"] == "✏️ Datos")
    _L = dict(_A, caso="listo", facturado=2000.0, certificable=3000.0, pendiente=8000.0, ingreso=10000.0, total=10000.0,
              ganado=5000.0, pct_facturado=20.0, pct_listo=30.0, avance=50.0, adelantado=0.0)
    _h = html(corre(_L, 8000.0))
    chk("precio cerrado con trabajo esperando: ámbar «Work done, not invoiced $3,000» y el gris es «Rest of the contract $5,000»",
        "Work done, not invoiced <b>$3,000</b>" in _h and "Rest of the contract <b>$5,000</b>" in _h
        and "Ready to invoice · $3,000" in _h and "Not invoiced <b>" not in _h, _h[:1400])
    _N = dict(_A, caso="entera", facturado=12780.0, pendiente=0.0, certificable=0.0, adelantado=0.0)
    at = corre(_N, 0.0, _FACS)
    chk("todo facturado: «Fully invoiced» y «Not invoiced» apagada («Nothing left»)",
        "Fully invoiced" in html(at) and at.button(key="cpxkpi_money_pend_PRJ-0001").disabled
        and at.button(key="cpxkpi_money_pend_PRJ-0001").label.endswith("Nothing left"))
    at = corre({}, 120.0)
    chk("sin barra (una cancelada), «Invoice» sigue si quedara algo por pedir",
        not at.exception and [b.key for b in at.button] == ["faccab_PRJ-0001"])
finally:
    INV.barra_dinero, INV.facturas_de_proyecto, PU._ir_a_facturar = _savA
_pu = fuente("core/projects_ui.py")
_bd = funcion(_pu, "_barra_dinero")
_bds = ast.unparse(_bd) if _bd else ""
_tf = ast.unparse(funcion(fuente("core/invoices_ui.py"), "tabla_facturas"))
chk("al abrir una factura de la tabla: Finance → Invoices con ella, y la tabla cambia de clave (la de Invoices: trampa 31)",
    "_IU.tabla_facturas(_facs, f'prj_facs_tbl_{pid}', con_cliente=False)" in _bds
    and "_IU.abrir(_fsel.get('ID', ''))" in _bds          # v773 · XER-11: una sola forma de abrirla (quita el alta a medias)
    and "('finanzas', '🧾 Facturas')" in _bds
    and "st.session_state[_gk] = _gen + 1" in _tf and "key=edicion.de_filas(f'{clave}_{_gen}'," in _tf)
_dp = funcion(_pu, "_detalle_proyecto")
chk("la cabecera de la obra la pinta (con lo que falta por facturar, como el botón de antes)",
    _dp is not None and "_barra_dinero(pid, grupo, prj, _pend_cab)" in ast.unparse(_dp)
    and "Not invoiced: **" not in _pu)
chk("las claves en inglés (trampa 61: «dinero» en una clave lo leen las redes de idioma)",
    "dinero_" not in "".join(k.value.value if isinstance(k.value, ast.Constant) else ast.unparse(k.value)
                            for n in ast.walk(_bd) if isinstance(n, ast.Call) for k in n.keywords if k.arg == "key"))

# ─────────────────────────────────────────────────────────────────────────────
print("\n5. #58 · la columna «Invoiced» de la cartera")
chk("vacía sin nada que facturar ni facturado; nunca «0» con algo facturado ni «100» sin todo",
    PU._pct_facturado(0, 0) is None and PU._pct_facturado(0.5, 999.5) == 1 and PU._pct_facturado(999, 1) == 99
    and PU._pct_facturado(500, 500) == 50 and PU._pct_facturado(100, 0) == 100 and PU._pct_facturado(0, 80) == 0)
G_CL = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import projects_ui as PU
PU._cartera_lista(st.session_state["_PROYS"], {}, {}, {}, {}, pendientes={"PRJ-0001": 750.0, "PRJ-0002": 0.0},
                  grupo="cliente1", puede_facturar=True, facturados={"PRJ-0001": 250.0})
'''
at = AppTest.from_string(G_CL, default_timeout=60)
at.session_state["_PROYS"] = [obra(Name="Torres", Progress="30"), obra(ID="PRJ-0002", Name="Ryde", Progress="0")]
at.run()
_df = at.dataframe[0].value if at.dataframe else None
_cols = json.loads(at.dataframe[0].proto.columns) if at.dataframe else {}
chk("la lista: «Invoiced» 25 % junto a «Progress», vacía en la obra sin nada",
    not at.exception and _df is not None and list(_df.columns).index("Invoiced") == list(_df.columns).index("Progress") + 1
    and _df["Invoiced"].tolist()[0] == 25 and (_df["Invoiced"].tolist()[1] is None or str(_df["Invoiced"].tolist()[1]) == "nan"),
    ([e.value for e in at.exception][:1], None if _df is None else _df.to_dict("list")))
chk("…una barra de progreso, y «Not invoiced · ex GST» (M2)",
    _cols.get("Invoiced", {}).get("type_config", {}).get("type") == "progress"
    and _cols.get("Not invoiced", {}).get("label") == "Not invoiced · ex GST", _cols)
chk("…el total de abajo dice «(ex GST)»", any("not invoiced (ex GST) in 1 of the projects shown" in c.value for c in at.caption),
    [c.value for c in at.caption])
chk("quien la llama le pasa lo facturado (una lectura de las facturas, ya en caché)",
    "facturados=_facd" in _pu and "_facd = _INV.facturado_por_proyecto(grupo)" in _pu)

# ─────────────────────────────────────────────────────────────────────────────
print("\n6. Lo visto al medir v757 · (1) `_por_oficio` lee «Group»")
_po = funcion(_pu, "_por_oficio")
_pos = ast.unparse(_po) if _po else ""
chk("la obra se lee por su columna de verdad, «Group» (la hoja va en inglés)",
    "get('Group', '')" in _pos and "Grupo" not in _pos and "Group" in P.PROJECTS_HEADERS)
_v57 = io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "verif_v757.py"), encoding="utf-8").read()
chk("…y verif_v757 le pasa una obra con las cabeceras REALES (`PROJECTS_HEADERS`), no escritas a mano (trampa 42)",
    "P.get_project = lambda pid: dict({h: \"\" for h in P.PROJECTS_HEADERS}" in _v57)

# ─────────────────────────────────────────────────────────────────────────────
print("\n7. Lo visto al medir v757 · (2) el historial del MARCO de la app (node, historial compartido)")
_scripts = []
_sav_s = HU.incrustar.script
try:
    HU.incrustar.script = lambda h, *a, **k: _scripts.append(h)
    HU._mobile_back_trap()
finally:
    HU.incrustar.script = _sav_s
_todo = "".join(_scripts)
_cuerpos = [c.split("</script>")[0] for c in _todo.split("<script>")[1:]]
chk("la trampa son dos scripts: la de v205 (el marco) y la de arriba (v756-v757)", len(_cuerpos) == 2, _todo[:300])
_harn = r'''
var reloj=0; var Date={now:function(){return reloj;}};
var clicks={back:0,fwd:0}, nPush={top:0,frame:0}, navs=0;
function entrada(s){return {state:s};}
var T0=entrada({idx:0}), F0=entrada(null);
var joint=[{t:T0,f:F0}], pos=0;
function cur(){return joint[pos];}
function apunta(e){joint=joint.slice(0,pos+1);joint.push(e);pos=joint.length-1;}
var oyP=[], oyT=[];
var btn=function(k){return {disabled:false,offsetParent:{},click:function(){clicks[k]++;navegar();}};};
var back=btn('back'), fwd=btn('fwd');
var Pdoc={querySelector:function(s){return s.indexOf('nav_back_btn')>=0?back:null;},
          querySelectorAll:function(s){return s.indexOf('nav_back_btn')>=0?[back]:(s.indexOf('nav_fwd_btn')>=0?[fwd]:[]);}};
var P={document:Pdoc, addEventListener:function(ev,f){if(ev==='popstate')oyP.push(f);},
       history:{pushState:function(s){nPush.frame++;apunta({t:cur().t,f:entrada(s)});},
                replaceState:function(s){cur().f.state=s;},
                get state(){return cur().f.state;}}};
var LOCAL=MODO_LOCAL;
var T=LOCAL?P:{addEventListener:function(ev,f){if(ev==='popstate')oyT.push(f);},
       history:{pushState:function(s){nPush.top++;apunta({t:entrada(s),f:cur().f});},
                replaceState:function(s){cur().t.state=s;},
                get state(){return cur().t.state;}}};
var k=0;
// una pantalla de la app: Streamlit apunta su URL en el MARCO y el envoltorio la refleja ARRIBA (dos entradas)
function navegar(){navs++;P.history.pushState({},'','/~/+/?s='+navs);if(!LOCAL){T.history.pushState({idx:++k},'','/?s='+navs+'&t=x');T.history.pushState({idx:++k},'','/?s='+navs);}}
function ir(d){var o=joint[pos];if(pos+d<0||pos+d>=joint.length)return false;pos+=d;var n=joint[pos];
  if(n.f!==o.f)oyP.forEach(function(f){f({state:n.f.state});});
  if(n.t!==o.t)oyT.forEach(function(f){f({state:n.t.state});});return true;}
var window={parent:P,top:T};
var out={};
CODIGOS
out.nativo=String(P.history.pushState).indexOf('nPush.frame')>=0;
if(LOCAL){navegar();out.localFrame=nPush.frame;console.log(JSON.stringify(out));}
else if(MODO_FONDO){
  reloj=100000; navegar(); out.f0=nPush.frame;
  reloj=200000; ir(-1); out.b1=clicks.back;
  reloj=300000; ir(-1); out.b2=clicks.back; out.f1=nPush.frame;
  reloj=400000; ir(-1); out.b3=clicks.back; out.f2=nPush.frame;
  console.log(JSON.stringify(out));
} else {
  reloj=100000; navegar(); reloj=110000; navegar(); reloj=120000; navegar();
  out.n0=joint.length; out.frame0=nPush.frame;
  reloj=200000; out.r1=ir(-1); out.c1=[clicks.back,clicks.fwd];
  reloj=210000; out.r2=ir(-1); out.c2=[clicks.back,clicks.fwd];
  reloj=220000; out.r3=ir(+1); out.c3=[clicks.back,clicks.fwd];
  reloj=230000; out.r4=ir(+1); out.c4=[clicks.back,clicks.fwd];
  out.n1=joint.length; out.frame1=nPush.frame;
  console.log(JSON.stringify(out));
}
'''


def node(local=False, fondo=False):
    js = (_harn.replace("CODIGOS", "\n".join(_cuerpos))
          .replace("MODO_LOCAL", "true" if local else "false").replace("MODO_FONDO", "true" if fondo else "false"))
    _fj = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(js)
            _fj = f.name
        r = subprocess.run(["node", _fj], capture_output=True, text=True, timeout=60)
        lin = r.stdout.strip().splitlines()
        return json.loads(lin[-1]) if lin else {"err": r.stderr[-500:]}
    except Exception as e:
        return {"error": repr(e)}
    finally:
        if _fj:
            try:
                os.unlink(_fj)
            except Exception:
                pass


_o = node()
chk("node: tres pantallas → atrás pulsa «←» dos veces", _o.get("r1") and _o.get("c1") == [1, 0] and _o.get("c2") == [2, 0], _o)
chk("⚠️ …y el ADELANTE del navegador llega y pulsa «→» dos veces (lo de adelante sigue ahí)",
    _o.get("r3") is True and _o.get("r4") is True and _o.get("c4") == [2, 2], _o)
chk("…sin que la historia crezca, y el marco solo apunta su entrada trampa (sus pushState son replaceState)",
    _o.get("n1") == _o.get("n0") and _o.get("frame0") == 1 and _o.get("frame1") == 1, _o)
_o = node(fondo=True)
chk("al llegar al PRINCIPIO, la trampa de v205 sigue sujetando la app: vuelve a apuntar `{c:1}` con el pushState de verdad",
    _o.get("f0") == 1 and _o.get("b1") == 1 and _o.get("b2") == 2 and _o.get("f1") == 1
    and _o.get("b3") == 3 and _o.get("f2") == 2, _o)
_o = node(local=True)
chk("en local (sin envoltorio) el marco sigue apuntando como siempre: no se toca",
    _o.get("nativo") is True and _o.get("localFrame") == 2, _o)
_hu = fuente("core/home_ui.py")
chk("la de arriba sigue detrás de la de v205 (`_TRAMPA_ARRIBA`)", '"if(b&&!b.disabled){b.click();}});}catch(e){}})();</script>" + _TRAMPA_ARRIBA)' in _hu)

# ─────────────────────────────────────────────────────────────────────────────
print("\n8. Lo de siempre")
_ng = fuente("../NEGOCIO.md")
# v759 · CADUCADA por la forma (trampa 16): pedía el literal «(v532-v758)» y esa línea sube con cada versión a
# propósito (check_negocio_al_dia la vigila); ahora, que llegue AL MENOS a v758.
_hasta = re.search(r"\(v532-v(\d+)\)", _ng)
chk("NEGOCIO.md: la barra de dinero de la obra y la columna «Invoiced»",
    "barra en la cabecera de cada obra" in _ng and "«Invoiced»" in _ng and bool(_hasta) and int(_hasta.group(1)) >= 758)

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
sys.exit(1 if FALLOS else 0)
