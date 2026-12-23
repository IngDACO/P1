# -*- coding: utf-8 -*-
"""v765 · informes de Codex del 21/12 (5ª de v761–v769): cobros, facturas y exportes (A9), reclamaciones (A10), el P&L
sin el GST de las compras (D4) y lo visto al medir v764 (el aviso del emisor, solo con el PDF).

A9   un cobro ≤ 0 no se apunta (AB09); una anulada no se cobra (ABL05); una cobrada entera tampoco; el saldo de antes
     sale de la lectura FRESCA (ABL04). El alta de una factura no elige OTRO cliente cuando el preseleccionado no está
     (AK20/AK22) y la ficha de un archivado no ofrece «New invoice» (como «New quote»). La factura lleva a su cliente
     por el ID (BBL05). «Collected» lista lo que suma su tarjeta (BB02…). El parte: el nombre con el último día que
     entra (AM15/AML05), una lectura fallida no exporta ni manda a Xero (AML04), el código de nómina repetido se avisa
     (BFL05). El exporte dice qué factura deja fuera y por qué, y un vencimiento que no es una fecha (AML03); las líneas
     van en céntimos y cuadran con la factura o se dice (BFL02); la etiqueta de una obra es única aunque su nombre lleve
     un ID (BFL04).
A10  no se emite con el neto ≤ 0, y se dice por qué (AF12…); sin leer las facturas, tampoco (AFL04); el PDF de una
     reclamación vieja lista las variaciones aprobadas HASTA su fecha (AF07…) y la liberación, la retención de SU
     momento (AFL07).
D4   el P&L cuenta las compras como el exporte (`contable.compra_sin_impuesto`), y la pantalla lo dice.
v764 el aviso «This PDF shows … as the issuer» solo junto al PDF.

Sin red ni escrituras: sustitutos guardados al principio y devueltos al acabar (trampa 48).
"""
import ast
import io
import os
import sys
import tokenize
from datetime import date, timedelta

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


import streamlit                                                               # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import invoices as I, contable as CT, claims as CL, finance as F     # noqa: E402
from core import projects as P, expenses as E, payroll as PR, auth             # noqa: E402
from core import timeclock as TC, ausencias as AU                              # noqa: E402
from core import xero as XR                                                    # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(I, "_ws", "_invalidate", "get_factura", "list_facturas")
guarda(CT, "mapa", "identidad", "tiene_datos_pago", "_etiquetas", "fichas_clientes", "criterio_compras")
guarda(CL, "_ws", "calcular", "_siguiente", "_leer_fresco", "reclamaciones", "_invalidate")
guarda(E, "_records")
guarda(PR, "list_nominas")
guarda(auth, "list_users", "group_tax_default")
guarda(TC, "horas_por_usuario_dia", "jornada_y_proyecto")
guarda(AU, "horas_pagadas_dia", "excesos_por_decidir")
guarda(XR, "_ya_en_xero")

_CAB = list(I.FACTURAS_HEADERS)


def _fila(**kw):
    return [str(kw.get(h, "")) for h in _CAB]


class _W:
    """Hoja de facturas de mentira: lo que se lee y lo que se escribiría."""
    def __init__(self, filas):
        self.vals = [_CAB] + filas
        self.escrito = []
        self.lecturas = 0

    def get_all_values(self):
        self.lecturas += 1
        return [list(f) for f in self.vals]

    def batch_update(self, rangos, **k):
        self.escrito.append(rangos)


try:
    # ══ A9 · cobros ═════════════════════════════════════════════════════════════════════════════════
    print("A9 · registrar un cobro")
    _w = _W([_fila(ID="F1", Total="110", Collected="50", CollectionsJSON='[{"fecha": "2026-12-01", "monto": 50}]'),
             _fila(ID="F2", Total="110", Collected="0", Status="anulada"),
             _fila(ID="F3", Total="110", Collected="110")])
    I._ws = lambda: (_w, None)
    I._invalidate = lambda: None
    _llamadas = []
    I.get_factura = lambda fid: (_llamadas.append(fid), {"ID": fid, "Total": "110", "Collected": "0"})[1]  # CACHÉ vieja
    ok, msg = I.registrar_cobro("F1", 0, "2026-12-21")
    chk("AB09: un cobro de 0 NO se apunta y lo dice", not ok and "more than 0" in msg and not _w.escrito, (ok, msg))
    ok, msg = I.registrar_cobro("F1", -20, "2026-12-21")
    chk("…ni uno negativo", not ok and not _w.escrito, (ok, msg))
    ok, msg = I.registrar_cobro("F1", float("nan"), "2026-12-21")
    chk("…ni uno que no es un número", not ok and not _w.escrito, (ok, msg))
    ok, msg = I.registrar_cobro("F2", 20, "2026-12-21")
    chk("ABL05: una factura ANULADA no se cobra", not ok and "voided" in msg and not _w.escrito, (ok, msg))
    ok, msg = I.registrar_cobro("F3", 20, "2026-12-21")
    chk("…ni una ya cobrada entera (no dice «Payment recorded»)", not ok and "fully collected" in msg
        and not _w.escrito, (ok, msg))
    ok, msg = I.registrar_cobro("F1", 30, "2026-12-21")
    _r = {x["range"]: x["values"][0][0] for x in (_w.escrito[0] if _w.escrito else [])}
    _col = I._col_letter(I._FCOL["Collected"]) + "2"
    _js = I._col_letter(I._FCOL["CollectionsJSON"]) + "2"
    chk("ABL04: el saldo de antes sale de la lectura FRESCA (50 + 30 = 80, con la caché diciendo 0)",
        ok and _r.get(_col) == "80.0" and '"monto": 30' in _r.get(_js, "") and '"monto": 50' in _r.get(_js, ""), _r)
    chk("…y la caché (`get_factura`) ni se consulta", _llamadas == [], _llamadas)
    _w.escrito.clear()
    I.registrar_cobro("F1", 500, "2026-12-21")
    _r = {x["range"]: x["values"][0][0] for x in (_w.escrito[0] if _w.escrito else [])}
    chk("…con el tope del total (110), no más", _r.get(_col) == "110.0", _r)

    class _Roto(_W):
        def get_all_values(self):
            raise RuntimeError("429 quota")
    _w2 = _Roto([])
    I._ws = lambda: (_w2, None)
    ok, msg = I.registrar_cobro("F1", 30, "2026-12-21")
    chk("…si la lectura falla, NO escribe con datos viejos", not ok and "429" in msg and not _w2.escrito, (ok, msg))

    # ══ A9 · el alta de una factura y el cliente preseleccionado ════════════════════════════════════
    print("A9 · AK20/AK22: el cliente preseleccionado que no está")
    ALTA = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import invoices_ui as IU, clientes as C, projects as P
C.list_clientes = lambda grupo, incluir_inactivos=False: [{"ID": "CLI-1", "Name": "Alfa"}, {"ID": "CLI-2", "Name": "Beta"}]
P.list_projects = lambda *a, **k: []
P.get_project = lambda pid: {}
st.session_state.setdefault("auth", {"usuario": "adm", "rol": "administrator", "grupo": "G"})
IU._nueva_factura("G")
''' % RAIZ
    a = AppTest.from_string(ALTA, default_timeout=60)
    a.session_state["fac_cli"] = "Gamma (archived)"
    a.run()
    _sb = next((x for x in a.selectbox if x.key == "fac_cli"), None)
    _wt = " ".join(str(w.value) for w in a.warning)
    chk("con un cliente que NO está entre los activos, NO se elige otro (el selector vacío) y lo dice",
        not a.exception and _sb is not None and _sb.value is None and "Gamma (archived)" in _wt
        and "not one of this company's active clients" in _wt,
        ([e.value for e in a.exception][:1], _sb.value if _sb else "?", _wt))
    _txt = " ".join(str(x.value) for x in list(a.markdown) + list(a.caption))
    chk("…y no sigue con el formulario (ni obras ni líneas de otro cliente)", "Gamma" not in _txt
        and not any(x.key == "fac_ver_arch" for x in a.checkbox), _txt[:300])
    _sb.select("Beta").run()
    _sb = next((x for x in a.selectbox if x.key == "fac_cli"), None)
    chk("…elegido uno, el aviso se va y queda el elegido", not a.exception and _sb.value == "Beta"
        and "not one of this company's active clients" not in " ".join(str(w.value) for w in a.warning),
        ([e.value for e in a.exception][:1], _sb.value))
    b = AppTest.from_string(ALTA, default_timeout=60)
    b.session_state["fac_cli"] = "Beta"
    b.run()
    _sb = next((x for x in b.selectbox if x.key == "fac_cli"), None)
    chk("con uno que SÍ está, sale elegido (como antes)", not b.exception and _sb.value == "Beta"
        and not any("active clients" in str(w.value) for w in b.warning), ([e.value for e in b.exception][:1],))
    c = AppTest.from_string(ALTA, default_timeout=60)
    c.run()
    _sb = next((x for x in c.selectbox if x.key == "fac_cli"), None)
    chk("sin preselección, el primero (como antes)", not c.exception and _sb.value == "Alfa", _sb.value if _sb else "?")
    # la condición que decide entre «Archived…» y el botón, EVALUADA con una ficha archivada y una activa
    _dc = funcion(fuente("core/clientes_ui.py"), "_detalle_cliente")
    _ifc = next((n for n in ast.walk(_dc) if isinstance(n, ast.If)
                 and "Archived: restore this client to invoice them." in ast.unparse(n.body)
                 and "New invoice for this client" in ast.unparse(n.orelse)), None) if _dc else None
    _ev = (lambda f: eval(compile(ast.Expression(_ifc.test), "<if>", "eval"), {"str": str}, {"f": f})) if _ifc else None
    chk("la ficha de un ARCHIVADO no ofrece «New invoice for this client» (como «New quote»), la de un activo sí",
        _ifc is not None and _ev({"Active": "NO"}) and _ev({"Active": "FALSE"}) and not _ev({"Active": "SI"})
        and not _ev({}), ast.unparse(_ifc.test) if _ifc else "sin el if")
    _fd = sin_comentarios(seg(fuente("core/invoices_ui.py"), "_detalle_factura"))
    chk("BBL05: la factura lleva a su cliente por el ID (el nombre, de respaldo)",
        'st . session_state [ "_cli_open" ] = str ( f . get ( "ClientID" , "" ) or "" ) . strip ( ) or C . _norm ( _cn )'
        in _fd, "")

    # ══ A9 · «Collected» ════════════════════════════════════════════════════════════════════════════
    print("A9 · «Collected» = lo de su tarjeta")
    from core import invoices_ui as IU
    _fs = [{"ID": "a", "Total": "100", "Collected": "100"}, {"ID": "b", "Total": "100", "Collected": "40"},
           {"ID": "c", "Total": "100", "Collected": "0"}, {"ID": "d", "Total": "100", "Collected": "30", "Status": "anulada"},
           {"ID": "e", "Total": "100", "Collected": "60", "ExpiryDate": "2020-01-01"}]
    chk("`con_cobro`: la cobrada, la parcial y la vencida con abono; no la sin cobro ni la anulada",
        [f["ID"] for f in _fs if IU.con_cobro(f)] == ["a", "b", "e"], [f["ID"] for f in _fs if IU.con_cobro(f)])
    FIL = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import invoices_ui as IU
st.session_state["_R"] = [f["ID"] for f in IU.filtrar(st.session_state["_FS"], "fac", "cpxseg_fac_filt")]
''' % RAIZ
    fl = AppTest.from_string(FIL, default_timeout=60)
    fl.session_state["_FS"] = _fs
    fl.session_state["_fac_filt_pending"] = "Cobradas"
    fl.run()
    chk("la lista «Collected» enseña las mismas (las parciales también: antes solo las enteras)",
        not fl.exception and _ss(fl, "_R") == ["a", "b", "e"], ([e.value for e in fl.exception][:1], _ss(fl, "_R")))
    _cc = sin_comentarios(seg(fuente("core/invoices_ui.py"), "cifras_cobro"))
    chk("…y la tarjeta suma con la MISMA regla (`con_cobro`)", "for f in facturas if con_cobro ( f )" in _cc, "")

    # ══ A9 · el parte de horas ═════════════════════════════════════════════════════════════════════
    print("A9 · el parte de horas")
    CT.mapa = lambda g: {"conceptos": {}, "cuentas": {}, "seguimiento": True, "gastos_incluyen_impuesto": True}
    _d0 = date(2026, 12, 1)
    _us = [{"User": "ana", "Name": "Ana", "PayrollID": "N-7"}, {"User": "eva", "Name": "Ana", "PayrollID": "N-7"},
           {"User": "leo", "Name": "Leo", "PayrollID": "N-8"}]
    auth.list_users = lambda g: _us
    TC.horas_por_usuario_dia = lambda g, a, b, **k: {"ana": {_d0: 3.25}, "eva": {_d0: 4.75}, "leo": {_d0: 8}}
    TC.jornada_y_proyecto = lambda *a, **k: {}
    guarda(TC, "jornadas_abiertas", "jornadas_largas")
    TC.jornadas_abiertas, TC.jornadas_largas = (lambda *a, **k: {}), (lambda *a, **k: [])        # v774 · HOR-01
    AU.horas_pagadas_dia = lambda g, a, b: {}
    AU.excesos_por_decidir = lambda *a, **k: []
    r = CT.partes("G", _d0, _d0 + timedelta(days=13))
    _av = " | ".join(r["avisos"])
    chk("BFL05: dos personas con el MISMO código de nómina se avisan (el proveedor les suma las horas)",
        "same payroll ID" in _av and "N-7: Ana, Ana" in _av and "N-8" not in _av.split("same payroll ID")[1], _av)
    chk("…y el parte sigue completo (nada falló)", r["incompleto"] is False and r["total"] == 16.0, r)
    r = CT.partes("G", _d0, _d0 + timedelta(days=99))
    chk("AM15: más de 62 días → 62, y el aviso dice HASTA qué día", len(r["dias"]) == 62
        and "(up to 31/01/2027)" in " ".join(r["avisos"]), (len(r["dias"]), r["avisos"][:1]))
    _pc = sin_comentarios(seg(fuente("core/contable_ui.py"), "_parte_csv"))
    _pcx = seg(fuente("core/contable_ui.py"), "_parte_csv")       # las f-strings, tal cual (3.12 las parte en trozos)
    chk("…y el nombre del archivo lleva el ÚLTIMO día que entra, no el pedido",
        '_hasta_f = r [ "dias" ] [ - 1 ] if r [ "dias" ] else hasta' in _pc
        and 'file_name=f"timesheet_{desde}_{_hasta_f}.csv"' in _pcx, "")

    def _roto(*a, **k):
        raise RuntimeError("429")
    for _q, (mod, fn) in (("el fichaje", (TC, "horas_por_usuario_dia")), ("las ausencias", (AU, "horas_pagadas_dia")),
                          ("las personas", (auth, "list_users"))):
        _orig = getattr(mod, fn)
        setattr(mod, fn, _roto)
        r = CT.partes("G", _d0, _d0 + timedelta(days=13))
        setattr(mod, fn, _orig)
        chk(f"AML04: si no se pueden leer {_q}, el parte queda INCOMPLETO", r["incompleto"] is True, r.get("fallidas"))
    TC.horas_por_usuario_dia = _roto
    _cv = CT.csv_partes("G", _d0, _d0 + timedelta(days=13))
    TC.horas_por_usuario_dia = lambda g, a, b, **k: {"ana": {_d0: 3.25}}
    chk("…`csv_partes` lo pasa a la pantalla", _cv.get("incompleto") is True, _cv.get("incompleto"))
    chk("…y la pantalla NO deja descargarlo, y lo dice",
        'disabled = not r [ "filas" ] or bool ( r . get ( "incompleto" ) )' in _pc
        and "this timesheet is incomplete and is not" in _pc, "")
    _en = sin_comentarios(seg(fuente("core/xero_nomina.py"), "enviar"))
    _i1, _i2 = _en.find('if p . get ( "incompleto" )'), _en.find("for f in p . get ( \"filas\" )")
    chk("…ni se manda a Xero Payroll (se corta ANTES de recorrer las filas)",
        0 < _i1 < _i2 and "return res" in _en[_i1:_i2], (_i1, _i2))

    # ══ A9 · el exporte de ventas ══════════════════════════════════════════════════════════════════
    print("A9 · el exporte de ventas")
    CT.identidad = lambda g: {"abn": "51 824 753 556", "legal": "X", "plazo": 14}
    CT.tiene_datos_pago = lambda i: True
    CT._etiquetas = lambda g: {}
    CT.fichas_clientes = lambda g: {}
    _l3 = '[{"concepto": "A", "importe": 33.333}, {"concepto": "B", "importe": 33.333}, {"concepto": "C", "importe": 33.333}]'
    _facs = [
        {"ID": "F1", "Group": "G", "Number": "0001", "Date": "2026-12-01", "ExpiryDate": "2026-12-15", "LinesJSON": _l3,
         "Subtotal": "100.0", "TaxPct": "10", "Tax": "10.0", "Total": "110.0", "ClientName": "Alfa"},
        {"ID": "F2", "Group": "G", "Number": "0002", "Date": "2026-12-02", "ExpiryDate": "2026-12-16",
         "LinesJSON": "[{roto", "Subtotal": "50", "TaxPct": "10", "Tax": "5", "Total": "55", "ClientName": "Alfa"},
        {"ID": "F3", "Group": "G", "Number": "0003", "Date": "2026-12-03", "ExpiryDate": "31/02/2026",
         "LinesJSON": '[{"concepto": "X", "importe": 10}]', "Subtotal": "10", "TaxPct": "10", "Tax": "1",
         "Total": "11", "ClientName": "Alfa"},
        {"ID": "F4", "Group": "G", "Number": "0004", "Date": "2026-12-04", "ExpiryDate": "2026-12-18",
         "LinesJSON": '[{"concepto": "Y", "importe": 10}]', "Subtotal": "10", "TaxPct": "10", "Tax": "1",
         "Total": "15", "ClientName": "Alfa"},
        {"ID": "F5", "Group": "G", "Number": "0005", "Date": "2026-12-05", "LinesJSON": "[{roto", "Total": "9",
         "Status": "anulada", "ClientName": "Alfa"}]
    I.list_facturas = lambda grupo=None, cliente_id=None: [dict(f) for f in _facs]
    _d = CT.documento_venta(_facs[0], {}, {})
    _netos = [ln["neto"] for ln in _d["lineas"]]
    chk("BFL02: 3 × 33.333 → líneas en céntimos que suman el subtotal (100.00), no 99.99",
        round(sum(_netos), 2) == 100.0 and sorted(_netos) == [33.33, 33.33, 33.34]
        and round(sum(_netos) + sum(ln["impuesto"] for ln in _d["lineas"]), 2) == 110.0, _netos)
    chk("…y el ajuste de redondeo queda dicho (+0.01)", _d["ajuste"] == 0.01 and _d["descuadre"] == 0.0,
        (_d["ajuste"], _d["descuadre"]))
    _v = CT.csv_ventas("G", "xero", date(2026, 12, 1), date(2026, 12, 31))
    _av = " | ".join(_v["avisos"])
    chk("…el CSV suma 110.00 por la 0001", "33.34" in _v["csv"] and "33.333" not in _v["csv"], _v["csv"][:300])
    chk("…y lo avisa", "Invoice 0001: its lines have fractions of a cent" in _av, _av)
    chk("AML03: la factura con las líneas ilegibles NO sale en silencio: se dice cuál y por qué",
        "Invoice 0002 is NOT in the file: its lines could not be read" in _av, _av)
    chk("…la anulada sigue fuera sin aviso (no hay nada que decir)", "0005" not in _av, _av)
    chk("…un vencimiento que no es una fecha se dice («31/02/2026»), aunque se use la emisión",
        "Invoice 0003: its due date «31/02/2026» is not a real date" in _av, _av)
    chk("…una factura cuyo total no cuadra con sus líneas, se dice", "Invoice 0004 does NOT add up" in _av
        and "come to 11.00 and the invoice says 15.00" in _av, _av)
    # el envío a Xero, de verdad: sin cuenta de ventas (el `mapa` de prueba no la trae) todas se paran en la
    # revisión y no se llega a la red; `_ya_en_xero` lanza por si acaso
    from core import invoices as _INV
    _porid = {f["ID"]: f for f in _facs}
    _gf = _INV.get_factura
    _INV.get_factura = lambda fid: dict(_porid.get(fid) or {})
    XR._ya_en_xero = lambda *a, **k: _roto()
    try:
        _rx = XR.enviar_facturas("G", ["F2", "F3", "F4"])
    finally:
        _INV.get_factura = _gf
    _ex = {fid: " | ".join(ms) for fid, _n, ms in _rx["errores"]}
    chk("…y el envío a Xero tampoco: dice cuál no se puede mandar y por qué (líneas ilegibles, vencimiento, descuadre)",
        "It cannot be sent: its lines could not be read." in _ex.get("F2", "")
        and "Its due date «31/02/2026» is not a real date." in _ex.get("F3", "")
        and "Its lines and tax do not add up to its total (15.00)." in _ex.get("F4", "")
        and not _rx["enviadas"], _ex)

    print("A9 · BFL04: una etiqueta por obra")
    _e = P.etiqueta_proyectos([{"ID": "PRJ-8001", "Name": "Muelle"}, {"ID": "PRJ-8002", "Name": "Muelle (PRJ-8001)"},
                               {"ID": "PRJ-8003", "Name": "Muelle"}])
    chk("con una obra llamada como la etiqueta de otra («Muelle (PRJ-8001)»), cada una tiene la SUYA",
        len(set(_e.values())) == 3 and _e["PRJ-8001"] == "Muelle (PRJ-8001)", _e)
    _e = P.etiqueta_proyectos([{"ID": "P1", "Name": "Torre A"}, {"ID": "P2", "Name": "torre  a"}])
    chk("…también si solo cambian mayúsculas o espacios (la contabilidad las junta)",
        _e == {"P1": "Torre A (P1)", "P2": "torre  a (P2)"}, _e)
    _e = P.etiqueta_proyectos([{"ID": "P1", "Name": "A"}, {"ID": "P2", "Name": "B"}, {"ID": "P3", "Name": "A"}])
    chk("…y sin choques, como siempre (el ID solo en las repetidas)", _e == {"P1": "A (P1)", "P2": "B", "P3": "A (P3)"},
        _e)

    # ══ A10 · reclamaciones ════════════════════════════════════════════════════════════════════════
    print("A10 · no se emite con el neto ≤ 0 ni sin leer las facturas")
    _base = {"hay_contrato": True, "bruto": 10.0, "retencion": 0.5, "menos_deposito": 10.94, "neto": -1.44,
             "lectura_fallida": "", "pct": 5.0, "valor": 200.0}
    _m = CL.no_se_emite(_base)
    chk("AF12: con un neto de −1.44 NO se emite, y dice por qué (retención y depósito)",
        "would be $10.00" in _m and "retention $0.50" in _m and "deposit recovered $10.94" in _m
        and "net would be" in _m, _m)
    chk("…con neto 0, tampoco", bool(CL.no_se_emite(dict(_base, neto=0.0))), "")
    chk("…con neto positivo, sí", CL.no_se_emite(dict(_base, neto=5.0, menos_deposito=4.5)) == "", "")
    chk("AFL04: sin leer las facturas, no (el depósito no se sabe)",
        "could not be read" in CL.no_se_emite(dict(_base, neto=9.5, lectura_fallida="429")), "")

    class _WC:
        def __init__(self):
            self.filas = []

        def append_row(self, fila, **k):
            self.filas.append(fila)
            raise RuntimeError("parada del guardián")       # una rotura no sigue a crear su factura (trampa 53)
    _wc = _WC()
    CL._ws = lambda *a, **k: _wc
    CL._leer_fresco = lambda: None
    CL._siguiente = lambda *a, **k: 1
    CL.calcular = lambda *a, **k: dict(_base)
    ok, msg = CL.crear_reclamacion("PRJ-1", "G", 5.0)
    chk("…`crear_reclamacion` lo rechaza SIN escribir la fila (ni su factura)", not ok and "net would be" in msg
        and _wc.filas == [], (ok, msg, _wc.filas))
    CL.calcular = lambda *a, **k: dict(_base, neto=9.5, menos_deposito=0.0, lectura_fallida="429")
    ok, msg = CL.crear_reclamacion("PRJ-1", "G", 5.0)
    chk("…y con la lectura fallida, igual", not ok and "could not be read" in msg and _wc.filas == [], (ok, msg))
    devuelve()

    _orig_lf = I.list_facturas
    I.list_facturas = lambda *a, **k: _roto()
    try:
        CL.deposito_de("PRJ-1", "G")
        _lanza = False
    except Exception:
        _lanza = True
    I.list_facturas = _orig_lf
    chk("`deposito_de` ya no da 0 cuando la lectura falla: lanza (y `calcular` lo marca)", _lanza, "")
    _cs = sin_comentarios(seg(fuente("core/claims.py"), "calcular"))
    chk("…`calcular` devuelve `lectura_fallida`", '"lectura_fallida" : _fallo' in _cs and "_fallo = str ( e )" in _cs, "")
    _ui = sin_comentarios(fuente("core/claims_ui.py"))
    chk("…y la pantalla lo dice ANTES y apaga «Issue claim»", "_no = CL . no_se_emite ( dv )" in _ui
        and 'disabled = bool ( _no )' in _ui, "")

    print("A10 · el PDF cuenta lo de SU momento")
    from core import claim_pdf
    from pypdf import PdfReader
    _rec = {"ID": "CLM-PRJ-1-001", "ProjectID": "PRJ-1", "Number": "1", "Date": "2026-11-10", "PctComplete": "50",
            "ContractValue": "1000", "VariationsValue": "100", "WorkDone": "550", "PreviouslyClaimed": "0",
            "RetentionPct": "5", "Retention": "27.5", "ThisClaim": "550", "Status": "issued"}
    _vars = [{"Number": "1", "Description": "Extra landing door", "Amount": "100", "Status": "approved",
              "DecidedDate": "2026-11-01"},
             {"Number": "2", "Description": "Later cabin finish", "Amount": "300", "Status": "approved",
              "DecidedDate": "2026-12-05"}]

    def _txt_pdf(b):
        return " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages)
    _t = _txt_pdf(claim_pdf.generate_claim_pdf(_rec, _vars, {}, "G", {"Name": "Obra"}, None))
    chk("AF07: el PDF de una reclamación vieja NO lista una variación aprobada DESPUÉS",
        "Extra landing door" in _t and "Later cabin finish" not in _t, _t[:600])
    _t = _txt_pdf(claim_pdf.generate_claim_pdf(dict(_rec, VariationsValue="400", Date="2026-12-20"), _vars, {}, "G",
                                               {"Name": "Obra"}, None))
    chk("…y una de después de las dos, las dos", "Extra landing door" in _t and "Later cabin finish" in _t, _t[:600])
    _t = _txt_pdf(claim_pdf.generate_claim_pdf(dict(_rec, VariationsValue="250"), _vars, {}, "G", {"Name": "Obra"},
                                               None))
    chk("…si lo aprobado hasta su fecha no suma lo congelado, UNA línea con lo congelado (sin desglose falso)",
        "Approved variations" in _t and "$250.00" in _t and "Extra landing door" not in _t, _t[:600])
    _rs = [{"Number": "1", "Retention": "50", "ThisClaim": "1000"},
           {"Number": "2", "Retention": "0", "ThisClaim": "20", "Type": CL.LIBERACION},
           {"Number": "3", "Retention": "0", "ThisClaim": "30", "Type": CL.LIBERACION}]
    CL.reclamaciones = lambda pid, incluir_anuladas=False: [dict(x) for x in _rs]
    _h2 = CL.retenido("PRJ-1", hasta="2")
    _hoy = CL.retenido("PRJ-1")
    chk("AFL07: la retención de la liberación #2 es la de SU momento (liberado 20, queda 30), no la de hoy (50, 0)",
        _h2 == {"retenido": 50.0, "liberado": 20.0, "pendiente": 30.0}
        and _hoy == {"retenido": 50.0, "liberado": 50.0, "pendiente": 0.0}, (_h2, _hoy))
    _ds = sin_comentarios(seg(fuente("core/claims_ui.py"), "_descarga"))
    chk("…y el PDF la pide así", 'CL . retenido ( pid , hasta = r . get ( "Number" ) )' in _ds, "")
    devuelve()

    # ══ D4 · el P&L y el GST de las compras ═════════════════════════════════════════════════════════
    print("D4 · las compras del P&L, como el exporte")
    chk("`compra_sin_impuesto`: 110 con el 10 % dentro → 100 + 10", CT.compra_sin_impuesto(110, 10, True) == (100.0, 10.0),
        CT.compra_sin_impuesto(110, 10, True))
    chk("…sin el impuesto dentro, el importe ya es el neto", CT.compra_sin_impuesto(100, 10, False) == (100.0, 10.0), "")
    _cc = sin_comentarios(seg(fuente("core/contable.py"), "csv_compras"))
    chk("…y el exporte la usa (una sola definición)", "neto , imp = compra_sin_impuesto ( bruto , pct , dentro )" in _cc,
        "")
    I.list_facturas = lambda *a, **k: [{"ID": "F1", "Group": "G", "Date": "2026-12-05", "Subtotal": "1000",
                                        "Tax": "100", "Total": "1100", "Collected": "0"}]
    PR.list_nominas = lambda *a, **k: []
    E._records = lambda: [{"Group": "G", "Date": "2026-12-03", "Amount": "110"},
                          {"Group": "G", "Date": "2026-12-04", "Amount": "220"},
                          {"Group": "OTRO", "Date": "2026-12-04", "Amount": "999"}]
    CT.criterio_compras = lambda g: (10.0, True)
    d = F.pnl("G", date(2026, 12, 1), date(2026, 12, 31))
    chk("D4: con el GST dentro de los recibos, el P&L cuenta 300 de compras (no 330) y lo marca",
        d["compras"] == 300.0 and d["compras_bruto"] == 330.0 and d["compras_gst"] == 30.0
        and d["compras_sin_gst"] is True and d["costo_total"] == 300.0 and d["ganancia"] == 700.0, d)
    CT.criterio_compras = lambda g: (10.0, False)
    d = F.pnl("G", date(2026, 12, 1), date(2026, 12, 31))
    chk("…si la empresa dice que sus recibos van SIN impuesto, como están", d["compras"] == 330.0
        and d["compras_sin_gst"] is False, d)
    CT.criterio_compras = lambda g: _roto()
    d = F.pnl("G", date(2026, 12, 1), date(2026, 12, 31))
    chk("…y si el criterio no se puede leer, como están y sin decir «ex tax»", d["compras"] == 330.0
        and d["compras_sin_gst"] is False, d)
    devuelve()
    _rp = sin_comentarios(seg(fuente("core/projects_ui.py"), "render_pnl")
                          + seg(fuente("core/projects_ui.py"), "_pnl_kpis"))
    chk("la pantalla lo DICE: «payroll + purchases ex tax», el GST que queda fuera y «Purchases / materials, ex tax»",
        "payroll + purchases ex tax" in _rp and "of tax in the receipts is left out, as in the accounting export" in _rp
        and "Purchases / materials, ex tax" in _rp, "")
    chk("…y el GST que queda fuera se dice solo cuando lo hay",
        'if d . get ( "compras_sin_gst" ) and d . get ( "compras_gst" , 0 ) > 0.005 :' in _rp, "")
    _ct = sin_comentarios(fuente("core/chat_tools.py"))
    chk("…y el asistente también lo sabe (trampa 54: lo que una cifra NO incluye va con ella)",
        '"purchases_ex_tax" : bool ( p . get ( "compras_sin_gst" ) )' in _ct, "")

    # ══ lo visto al medir v764 ═════════════════════════════════════════════════════════════════════
    print("v764 · el aviso del emisor, solo con el PDF")
    _src = fuente("core/quotes_ui.py")
    _det = funcion(_src, "_detalle")
    _if = next((n for n in ast.walk(_det) if isinstance(n, ast.If) and isinstance(n.test, ast.Name)
                and n.test.id == "_cambia" and any("Save the changes to download the PDF" in ast.unparse(b)
                                                    for b in n.body)), None) if _det else None
    _orelse = "\n".join(ast.unparse(x) for x in (_if.orelse if _if else []))
    _body = "\n".join(ast.unparse(x) for x in (_if.body if _if else []))
    chk("«This PDF shows … as the issuer» va en la rama del PDF, no con «Save the changes…»",
        _if is not None and "tiene_razon_social" in _orelse and "as the issuer" in _orelse
        and "tiene_razon_social" not in _body, (_if is not None, _body[:200]))
    _fuera = [n for n in ast.walk(_det) if isinstance(n, ast.Call) and "tiene_razon_social" in ast.unparse(n.func)]
    chk("…y solo una vez en la ficha", len(_fuera) == 1, len(_fuera))
finally:
    devuelve()

print("\n%d OK · %d FALLO(S)" % (N_OK[0], len(FALLOS)))
if FALLOS:
    print("FALLOS: " + " | ".join(FALLOS))
    sys.exit(1)
print("TODO OK")
