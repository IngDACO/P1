# -*- coding: utf-8 -*-
"""v727 · El DINERO de los trabajos (JOB-####), Finance, el Home, cotización → trabajo y el buscador, con las decisiones
del usuario del 06/12/2026 (E1 «me parece bien», E2 «correcto», E3 «me parece bien») sobre la maqueta
`C:\\CopeX\\diseno\\trabajos_v727`.

  (1) el coste: horas del fichaje × la tarifa de cada uno + sus recibos (`expenses.costo_trabajo`); el de un trabajo
      de una obra SUMA al coste de ella (`costo_trabajos` → `project_cost.trabajos`, D3), TAL CUAL al proyectar (T5:
      ni avance, ni «behind», ni curva S);
  (2) el ingreso: el aislado vale su PRECIO (`finance.precio_trabajo`); la ganancia, contra el mayor entre lo gastado y
      el coste con que se valoró mientras no esté hecho; sin precio, `sin_precio` (no suma); cancelado, lo facturado;
      el de una obra, nada propio (`trabajo_obra`);
  (3) Finance: Expenses (el de una obra en su fila, el aislado con la suya, sus compras no son huérfanas),
      Profitability (bloque aparte y el total del grupo), lo que falta por facturar (el aislado se gana entero al
      marcarse hecho; antes, adelanto), el P&L por obra, la contabilidad (su seguimiento) y el asistente;
  (4) las pantallas (AppTest): Profitability, Expenses, la ficha del trabajo (Money, «Close and invoice», E1: sin
      precio lo pide), cotización → trabajo (E2: siempre aislado), el Home (E3) y el buscador por el ID viejo;
  (5) los nombres de Finance: «job» que era una OBRA pasa a «project» (la regla del 06/12; el resto, en v728).
Sin red ni hoja real: todo sustituido, y la red CORTADA (una lectura que se escape revienta aquí, no en la hoja).
"""
import ast
import html
import io
import json
import os
import sys
from datetime import date, datetime, timedelta

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

n_ok, fallos = 0, []


def chk(q, cond, det=""):
    global n_ok
    if cond:
        n_ok += 1
        print("   ok   %s" % q)
    else:
        fallos.append(q)
        print("   FALLO %s%s" % (q, ("  -> " + str(det)) if det else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


import streamlit as st                                              # noqa: E402
st.session_state["auth"] = {"usuario": "ofi", "nombre": "Ofi", "rol": "administrator", "grupo": "G"}
from core import clock, timeclock, hojas                            # noqa: E402
from core import auth                                               # noqa: E402
from core import expenses as E                                      # noqa: E402
from core import finance as F                                       # noqa: E402
from core import invoices as INV                                    # noqa: E402
from core import jobs as J                                          # noqa: E402
from core import projects as P                                      # noqa: E402
from core import quotes as Q                                        # noqa: E402
from core import orders as O                                        # noqa: E402
from core import contable                                           # noqa: E402
from core import chat_tools as CT                                   # noqa: E402

# ── la red, CORTADA ─────────────────────────────────────────────────────────────────────────────────────────────
RED = []


def _sin_red(*a, **k):
    RED.append(a[:1])
    raise RuntimeError("verif_v727: sin red")


timeclock._abrir = _sin_red
timeclock._libro = _sin_red
hojas._lote = _sin_red
hojas._libro = _sin_red

HOY = date(2026, 12, 7)                                            # lunes
clock.today = lambda *a, **k: HOY
clock.now = lambda *a, **k: datetime(2026, 12, 7, 10, 30)


def _j(i, nom, est, tipo="Delivery", parent="", precio=None, extra=None, grupo="G", d1="", d2=""):
    d = {"tipo_id": "JT-0001", "historia": [{"e": "Created", "f": "2026-12-01 09:00", "u": "ofi", "n": ""}]}
    if precio:
        d["precio"] = precio
    d.update(extra or {})
    return {"ID": i, "Group": grupo, "Name": nom, "Type": tipo, "Status": est,
            "ManualStatus": est if est in J.MANUALES else "", "StartDate": d1, "EndDateEst": d2 or d1,
            "FieldAssigned": "ana", "ParentID": parent, "Client": "" if parent else "Coastal",
            "ClientID": "" if parent else "CLI-2", "Location": "1 George St", "JobJSON": json.dumps(d)}


FILAS = {
    "PRJ-0001": {"ID": "PRJ-0001", "Group": "G", "Name": "Bondi L2", "Type": "Installation", "Status": "In progress",
                 "Progress": "50", "Budget": "10000", "Client": "Meridian", "ClientID": "CLI-1", "Location": "x"},
    "JOB-0001": _j("JOB-0001", "Scaffold the pit", "In progress", tipo="Scaffolding", parent="PRJ-0001",
                   d1=(HOY - timedelta(days=2)).isoformat(), d2=(HOY + timedelta(days=3)).isoformat()),
    "JOB-0002": _j("JOB-0002", "Lift delivery", "Done",
                   precio={"origen": "quote", "cotizacion": "COT-0001", "numero": "0001", "precio": 800,
                           "costo": 600, "horas": 6}),
    "JOB-0003": _j("JOB-0003", "Motor delivery", "To schedule",
                   precio={"origen": "catalogue", "concepto": "Delivery & transport", "precio": 1000, "costo": 700}),
    "JOB-0004": _j("JOB-0004", "Old repair", "Closed", tipo="Repair"),
    "JOB-0005": _j("JOB-0005", "Cages", "Cancelled", tipo="Cages", precio={"origen": "typed", "precio": 900},
                   extra={"desde": "PRJ-0033"}),
    "JOB-0006": _j("JOB-0006", "Orphan scaffold", "Closed", tipo="Scaffolding", parent="PRJ-0098"),
    "JOB-0007": _j("JOB-0007", "Rails delivery", "Scheduled", precio={"origen": "typed", "precio": 500},
                   d1=(HOY + timedelta(days=2)).isoformat()),
    "JOB-0008": _j("JOB-0008", "Door repair", "Done", tipo="Repair"),
    "JOB-0099": _j("JOB-0099", "Ajeno", "Done", grupo="OTRA", precio={"origen": "typed", "precio": 99}),
}
MO = {"PRJ-0001": (1000.0, 10.0), "JOB-0001": (300.0, 5.0), "JOB-0002": (250.0, 4.0), "JOB-0003": (100.0, 2.0),
      "JOB-0004": (80.0, 1.0), "JOB-0005": (40.0, 1.0), "JOB-0006": (60.0, 1.0)}
COMPRAS = [{"ID": "GAS-1", "Group": "G", "ProjectID": "PRJ-0001", "Amount": "2000", "Category": "Materials",
            "Date": "2026-12-01", "Description": "Brackets"},
           {"ID": "GAS-2", "Group": "G", "ProjectID": "JOB-0001", "Amount": "200", "Category": "Hire",
            "Date": "2026-12-02", "Description": "Scaffold hire"},
           {"ID": "GAS-3", "Group": "G", "ProjectID": "JOB-0002", "Amount": "50", "Category": "Fuel",
            "Date": "2026-12-03", "Description": "Fuel"},
           {"ID": "GAS-4", "Group": "G", "ProjectID": "JOB-0006", "Amount": "10", "Category": "Hire",
            "Date": "2026-12-03", "Description": ""},
           {"ID": "GAS-5", "Group": "G", "ProjectID": "", "Amount": "30", "Category": "Tools",
            "Date": "2026-12-04", "Description": "Drill bits"}]
FACT = {"JOB-0005": 150.0}
ESCR = []


def _lb(pid, grupo):
    mo, h = MO.get(str(pid), (0.0, 0.0))
    return {"items": [{"usuario": "ana", "horas": h, "tarifa": (mo / h if h else 0), "costo": mo}] if h else [],
            "total": mo, "horas": h, "sin_tarifa": [], "de_baja": []}


def _up(pid, campos):
    ESCR.append((pid, dict(campos)))
    FILAS[pid].update({k: str(v) for k, v in campos.items()})
    return True, "ok"


P._registros_visibles = lambda hoja, grupo: [dict(r) for r in FILAS.values()
                                             if grupo is None or r.get("Group") == grupo]
P.update_project = _up
E.labor_breakdown = _lb
E._records = lambda: [dict(r) for r in COMPRAS]
E.desglose_cotizado = lambda pid: None
O.comprometido_por_proyecto = lambda g: {}
O.comprometido = lambda *a, **k: 0.0
INV.facturado_por_proyecto = lambda g: dict(FACT)
INV.list_facturas = lambda g=None, *a, **k: []
Q.cotizacion_de_proyecto = lambda pid: None
auth.group_margin_default = lambda g: 0.0
from core import contable as _CT727                                         # noqa: E402
_CT727.criterio_compras = lambda g: (0.0, True)          # v774 · GAS-06: el GST de los recibos, sin leer la hoja

# ── (1) el coste ───────────────────────────────────────────────────────────────────────────────────────────────
sec("1. El coste de un trabajo, y el de una obra con los suyos (D3, T5)")
c1 = E.costo_trabajo("JOB-0001", "G")
chk("un trabajo cuesta sus horas × tarifa + sus recibos (300 + 200)", c1["total"] == 500.0 and c1["mo"] == 300.0
    and c1["compras"] == 200.0 and c1["horas"] == 5.0, c1)
ct = E.costo_trabajos("PRJ-0001", "G")
chk("los trabajos de la obra: solo los SUYOS (JOB-0001), con su coste", [x["id"] for x in ct["items"]] == ["JOB-0001"]
    and ct["total"] == 500.0, ct)
chk("…y un trabajo no tiene trabajos (ni una obra vacía)", E.costo_trabajos("JOB-0002", "G")["total"] == 0.0
    and E.costo_trabajos("", "G")["total"] == 0.0)
pc = E.project_cost("PRJ-0001", "G")
chk("la obra: sus compras y su mano de obra PROPIAS, y lo de sus trabajos aparte (`trabajos`)",
    pc["compras"] == 2000.0 and pc["mano_obra"] == 1000.0 and pc["trabajos"] == 500.0
    and pc["trabajos_mo"] == 300.0 and pc["trabajos_compras"] == 200.0, pc)
chk("…y SÍ en su total y su % del presupuesto (3500 de 10000)", pc["total"] == 3500.0 and pc["pct"] == 35, pc)
_ca = E.costo_al_terminar(pc, 50)
chk("T5 · al proyectar, lo de los trabajos va TAL CUAL (no crece con el avance): 1000×2 + 2000 + 500",
    _ca["proyectado"] == 4500.0, _ca)
chk("…también con una cotización (el material, el mayor)",
    E.costo_al_terminar(pc, 50, {"material": 2500})["proyectado"] == 2000 + 2500 + 500)

# ── (2) el ingreso ─────────────────────────────────────────────────────────────────────────────────────────────
sec("2. El dinero de un trabajo: precio, ganancia, sin precio, cancelado, de una obra")
chk("el precio del aislado sale de su JobJSON (quote 800, typed 500) y sin él, 0",
    F.precio_trabajo(FILAS["JOB-0002"]) == 800.0 and F.precio_trabajo(FILAS["JOB-0007"]) == 500.0
    and F.precio_trabajo(FILAS["JOB-0004"]) == 0.0)
r2 = F.project_revenue("JOB-0002", "G")
chk("hecho: ingreso = su precio y ganancia = precio − lo gastado (800 − 300)", r2["modelo"] == "trabajo"
    and r2["ingreso"] == 800.0 and r2["costo"] == 300.0 and r2["ganancia"] == 500.0 and not r2["sin_precio"], r2)
r3 = F.project_revenue("JOB-0003", "G")
chk("sin hacer: contra el MAYOR entre lo gastado (100) y el coste con que se valoró (700) → 300",
    r3["ganancia"] == 300.0 and r3["costo_estimado"] == 700.0, r3)
r4 = F.project_revenue("JOB-0004", "G")
chk("sin precio: `sin_precio`, ingreso 0 y ganancia 0 aunque haya costado 80 (no una pérdida de −80 que no es tal)",
    r4["sin_precio"] and r4["ingreso"] == 0.0 and r4["costo"] == 80.0 and r4["ganancia"] == 0.0, r4)
r5 = F.project_revenue("JOB-0005", "G")
chk("cancelado: vale lo FACTURADO (150 − 40), como una obra cancelada (v669)", r5["modelo"] == "cancelada"
    and r5["ingreso"] == 150.0 and r5["ganancia"] == 110.0, r5)
r1 = F.project_revenue("JOB-0001", "G")
chk("de una obra: nada propio (`trabajo_obra`), su coste es de ELLA", r1["modelo"] == "trabajo_obra"
    and r1["ingreso"] == 0.0, r1)
rp = F.project_revenue("PRJ-0001", "G")
chk("la obra lleva lo de sus trabajos A COSTO, como los materiales (2000 + 500)", rp["materiales"] == 2500.0
    and rp["costo"] == 3500.0, rp)

# ── (3) Finance ────────────────────────────────────────────────────────────────────────────────────────────────
sec("3. Finance: Expenses, Profitability, lo que falta por facturar, P&L por obra, contabilidad, asistente")
ge = E.group_expenses("G")
_fil = {str(f["id"]): f for f in ge["proyectos"]}
chk("Expenses: la obra y cada AISLADO con su fila; el de una obra NO (va en la de ella)",
    sorted(_fil) == ["JOB-0002", "JOB-0003", "JOB-0004", "JOB-0005", "JOB-0006", "JOB-0007", "JOB-0008", "PRJ-0001"],
    sorted(_fil))
chk("…el de una obra que ya no está (JOB-0006), con su fila: su dinero no se pierde", _fil.get("JOB-0006", {}).get(
    "total") == 70.0)
chk("…la fila de la obra con lo de sus trabajos (`trabajos` 500) y marcadas las de trabajo",
    _fil["PRJ-0001"]["trabajos"] == 500.0 and _fil["PRJ-0001"]["total"] == 3500.0
    and all(_fil[k]["trabajo"] for k in _fil if k.startswith("JOB-")) and not _fil["PRJ-0001"]["trabajo"])
chk("…las compras de un trabajo NO son huérfanas: solo la que no tiene obra (30)",
    ge["huerfanos"] == {"n": 1, "total": 30.0}, ge["huerfanos"])
chk("…y la empresa ajena no entra", "JOB-0099" not in _fil)
chk("las compras sin obra: el conjunto que se ofrece incluye los trabajos (`huerfanos`)",
    [g["ID"] for g in E.huerfanos("G")] == ["GAS-5"], [g["ID"] for g in E.huerfanos("G")])

gp = F.group_profitability("G")
_tr = {x["id"]: x for x in gp["trabajos"]}
chk("Profitability: los aislados APARTE (el de una obra perdida, fuera: su coste sale en Expenses)",
    sorted(_tr) == ["JOB-0002", "JOB-0003", "JOB-0004", "JOB-0005", "JOB-0007", "JOB-0008"]
    and all(not str(r["id"]).startswith("JOB-") for r in gp["rows"]), sorted(_tr))
tt = gp["totales_trabajos"]
chk("…su total: sin precio NO suma (ingreso 800+1000+150+500, ganancia 500+300+110+500)",
    tt["ingreso"] == 2450.0 and tt["ganancia"] == 1410.0 and tt["costo"] == 520.0, tt)
chk("…«con precio» = los que lo tienen de verdad (3; el cancelado vale lo facturado), y 2 sin precio",
    tt["n_precio"] == 3 and tt["n_sin_precio"] == 2, tt)
chk("…y el total del grupo = obras + trabajos", all(abs(gp["total_grupo"][k] - gp["totales"][k] - tt[k]) < 0.01
                                                    for k in ("costo", "ingreso", "ganancia")), gp["total_grupo"])

pq2, pq3, pq7 = (INV.por_certificar(j, "G") for j in ("JOB-0002", "JOB-0003", "JOB-0007"))
chk("por facturar: el aislado HECHO está ganado entero (800 certificable)", pq2["certificable"] == 800.0
    and pq2["adelanto"] == 0.0, pq2)
chk("…sin hacer, facturarlo es un ADELANTO (1000 y 500)", pq3["certificable"] == 0.0 and pq3["adelanto"] == 1000.0
    and pq7["adelanto"] == 500.0, (pq3, pq7))
_din = INV.dinero_por_proyecto("G")
chk("el dinero por obra lleva los aislados y NO los de una obra", "JOB-0002" in _din and "JOB-0001" not in _din
    and "JOB-0006" not in _din, sorted(_din))
# ⚠️ trampa 55: el de una obra ya no se factura porque su ingreso es 0; el filtro de `dinero_por_proyecto` y el de
# `pendiente_por_proyecto` son la SEGUNDA protección. Se prueban donde son la única: con un ingreso que no debiera tener.
_rev0 = F.project_revenue
F.project_revenue = lambda pid, grupo, prj=None: {"ingreso": 999.0, "modelo": "trabajo", "ganancia_fija": 0.0,
                                                  "costo": 0.0, "ganancia": 0.0}
try:
    _din9 = INV.dinero_por_proyecto("G")
    _pp9 = INV.pendiente_por_proyecto("G", incluir_trabajos=True)
finally:
    F.project_revenue = _rev0
chk("⚠️ el de una obra NO se factura solo aunque le saliera ingreso (el filtro de `dinero_por_proyecto`)",
    "JOB-0002" in _din9 and "JOB-0001" not in _din9 and "JOB-0006" not in _din9, sorted(_din9))
chk("…ni en lo pendiente por obra (el de `pendiente_por_proyecto`)", "JOB-0002" in _pp9 and "JOB-0001" not in _pp9
    and "JOB-0006" not in _pp9, sorted(_pp9))
_sf = {k: v for k, _n, v in F.sin_facturar_ids("G")}
chk("«Work done and not invoiced»: el aislado hecho (800), no el que espera", _sf.get("JOB-0002") == 800.0
    and "JOB-0003" not in _sf, _sf)
_ca2 = {k: v for k, _n, v in F.contrato_sin_ganar_ids("G")}
chk("«Contract still ahead»: los aislados con precio sin hacer", _ca2.get("JOB-0003") == 1000.0
    and _ca2.get("JOB-0007") == 500.0, _ca2)
_pp = INV.pendiente_por_proyecto("G", incluir_trabajos=True)
chk("pendiente por obra CON trabajos: los aislados (no el de una obra)", _pp.get("JOB-0002") == 800.0
    and "JOB-0001" not in _pp and "JOB-0006" not in _pp, _pp)
chk("…y por defecto, como antes (la cartera, el Home viejo): sin trabajos",
    not [k for k in INV.pendiente_por_proyecto("G") if k.startswith("JOB-")])

_rp = {r["id"]: r for r in F.resultado_por_proyecto("G")}
chk("P&L por obra: la obra con lo de sus trabajos (mo 1300, compras 2200)", _rp.get("PRJ-0001", {}).get("mo") == 1300.0
    and _rp["PRJ-0001"]["compras"] == 2200.0, _rp.get("PRJ-0001"))
chk("…el de una obra no tiene fila; el aislado sí, marcado", "JOB-0001" not in _rp and _rp.get("JOB-0002", {}).get(
    "trabajo") is True, sorted(_rp))

_etq = contable._etiquetas("G")
chk("contabilidad: el aislado con su código («JOB-0002 Lift delivery»)", _etq.get("JOB-0002") == "JOB-0002 Lift delivery",
    _etq.get("JOB-0002"))
chk("…el de una obra, la opción de SU obra (su coste es de ella)",
    _etq.get("JOB-0001") == contable._opcion_seguimiento("PRJ-0001", _etq.get("PRJ-0001", "")) and _etq.get("JOB-0001"),
    (_etq.get("JOB-0001"), _etq.get("PRJ-0001")))
chk("…y su código viaja en la descripción (`_padres_trabajo`)", contable._padres_trabajo("G") == {
    "JOB-0001": "PRJ-0001", "JOB-0006": "PRJ-0098"}, contable._padres_trabajo("G"))
_src_c = fuente("core/contable.py")
chk("…la descripción del recibo lleva el ID del trabajo si es de una obra (`csv_compras`)",
    '(f"{pid} · " if pid in _padres else "")' in _src_c)

_dj2 = CT._dinero_trabajo(FILAS["JOB-0002"], "G")
chk("el asistente: el aislado con precio, ganancia, facturado y pendiente", _dj2.get("price_ex_tax") == 800.0
    and _dj2.get("estimated_profit") == 500.0 and _dj2.get("pending_to_invoice") == 800.0
    and _dj2.get("no_price_yet") is False, _dj2)
_dj4 = CT._dinero_trabajo(FILAS["JOB-0004"], "G")
chk("…sin precio lo DICE (no un 0)", _dj4.get("price_ex_tax") is None and _dj4.get("no_price_yet") is True, _dj4)
_dj1 = CT._dinero_trabajo(FILAS["JOB-0001"], "G")
chk("…el de una obra: su coste y a qué obra va, sin precio", _dj1.get("part_of_project") == "PRJ-0001"
    and _dj1.get("cost_so_far") == 500.0 and "price_ex_tax" not in _dj1, _dj1)
chk("…y la oficina puede preguntar por un JOB (`_obra(..., con_trabajos=True)` en `_dinero`)",
    "con_trabajos=True" in fuente("core/chat_tools.py"))

chk("el MOTOR del dinero no leyó nada de la hoja (todo lo que pide, sustituido: la red estaba cortada)", not RED, RED[:3])
# lo que sigue (el buscador, el Home, las pantallas) lee además personas, biblioteca, fichaje…: eso choca con el corte y
# se salta (cada lector lo atrapa); lo que se mira aquí, sustituido
# ── (4) cotización → trabajo, el buscador, el Home ─────────────────────────────────────────────────────────────
sec("4. Cotización → trabajo (E2), el buscador por el ID viejo, el Home (E3)")
COT = {"ID": "COT-0009", "Group": "G", "Number": "0009", "ClientName": "Coastal", "ClientID": "CLI-2", "TaxPct": "10",
       "Status": "Sent", "ProjectID": ""}
_LIN = [{"concepto": "Lift delivery", "cantidad": 1, "precio_total": 1200, "costo_total": 900, "horas": 6}]
_QSET, _JCREA = [], []
Q.get_cotizacion = lambda cid: dict(COT) if cid == "COT-0009" else {}
Q.lineas_de = lambda c: [dict(x) for x in _LIN]
Q.obra_del_trato = lambda c: ("", "")
Q._ws = lambda: "W"
Q._fila = lambda w, cid: (7, {})
Q._set = lambda w, row, campos: _QSET.append((row, dict(campos))) or (True, "")  # v742 · CADUCADO: la real devuelve (ok, …) y ahora la app lo LEE (antes lo tiraba)
Q._invalidate = lambda: None
_J_crear0 = J.crear
J.crear = lambda grupo, tipo_id, titulo, **kw: _JCREA.append((grupo, tipo_id, titulo, kw)) or (True, "JOB-0010")
from core import auditoria                                          # noqa: E402
auditoria.registrar = lambda *a, **k: None
ok, res = Q.aceptar_y_crear_trabajo("COT-0009", "JT-0001", "Lift delivery · Coastal", "1 George St", "ofi")
_tot = Q.totales(_LIN, 10)
chk("(la cotización del ensayo tiene precio e impuesto: no pasar en vacío, trampa 1)",
    _tot["subtotal"] == 1200.0 and _tot["total"] == 1320.0, _tot)
chk("acepta y crea UN trabajo con el precio SIN impuesto de la cotización (1200, no 1320), su coste y sus horas",
    ok and res == "JOB-0010" and len(_JCREA) == 1 and _JCREA[0][3]["precio"] == {
        "origen": "quote", "cotizacion": "COT-0009", "numero": "0009", "precio": 1200.0,
        "costo": 900.0, "horas": 6.0}, _JCREA)
chk("…E2: AISLADO (sin obra) y con el cliente de la cotización",
    "parent_id" not in _JCREA[0][3] and _JCREA[0][3]["cliente_id"] == "CLI-2", _JCREA[0][3])
chk("…y la cotización queda ACEPTADA y apunta al trabajo", _QSET == [(7, {"Status": Q.ACEPTADA,
                                                                          "ProjectID": "JOB-0010"})], _QSET)
COT["ProjectID"] = "PRJ-0001"
_n0 = len(_JCREA)
ok2, _m2 = Q.aceptar_y_crear_trabajo("COT-0009", "JT-0001", "x")
chk("idempotente: una cotización que ya creó algo no crea otro", not ok2 and len(_JCREA) == _n0, _m2)
COT["ProjectID"] = ""
Q.obra_del_trato = lambda c: ("PRJ-0001", "")
ok3, _m3 = Q.aceptar_y_crear_trabajo("COT-0009", "JT-0001", "x")
chk("…ni si otra versión del mismo trato ya tiene obra (v689)", not ok3 and len(_JCREA) == _n0, _m3)
Q.obra_del_trato = lambda c: ("", "")
J.crear = _J_crear0
_cmp_src = fuente("core/quotes.py")
chk("cotizado contra real: un trabajo está al 100 % al hacerse (no tiene actividades)",
    "if P.es_trabajo(pid)" in _cmp_src or "es_trabajo(" in _cmp_src.split("def comparacion")[1][:3000])

from core import home_ui as HU                                      # noqa: E402
_bus = [r for r in HU.buscar("PRJ-0033", "G") if r["tipo"] == "trabajo"]
chk("el buscador: «PRJ-0033» encuentra el trabajo que salió de ella (T1; con v726, 0 resultados)",
    [r["id"] for r in _bus] == ["JOB-0005"] and "was PRJ-0033" in _bus[0]["pie"], _bus)

from core import operaciones_ui as OU                               # noqa: E402
from core import projects_ui as PU                                  # noqa: E402
_kpis0 = PU._kpis
PU._kpis = lambda g=None: {"activos": 1, "avg": 50}
_cif = {x["slug"]: x for x in OU.cifras("G", {"asig": 0, "libres": 0, "finde": False})}
PU._kpis = _kpis0
chk("Home: la cifra «Open jobs» = los que esperan algo (por programar, programados, en curso y hechos: 5)",
    _cif.get("jobs", {}).get("valor") == "5" and _cif["jobs"]["etq"] == "Open jobs", _cif.get("jobs"))
chk("…y las obras se llaman «Active projects» (T5: no cuentan los trabajos)",
    _cif.get("activas", {}).get("etq") == "Active projects")
_ev = [e for e in OU.proximos("G", []) if e["tipo"] == "job"]
chk("Next 7 days: «Delivery starts» (programado) y «Scaffolding should finish» con SU obra",
    sorted((e["pid"], e["texto"], e["obra"]) for e in _ev) == [("JOB-0001", "Scaffolding should finish", "Bondi L2"),
                                                              ("JOB-0007", "Delivery starts", "Rails delivery")], _ev)
_nec, _ = OU.necesita("G", [], {})
_fr = [x["frase"] for x in _nec if "job" in x["frase"]]
chk("Needs you today: «2 jobs done — to close and invoice» y «1 job to schedule»",
    "2 jobs done — to close and invoice" in _fr and "1 job to schedule" in _fr, _fr)
_dn = {x["slug"]: x for x in OU.dinero("G", [])}
_wb = [x for x in _dn.values() if x.get("etq") == "Work to bill"]
# v773 · al día (INI-03): ya no depende de las obras ACTIVAS que recibe, es la misma lista de Summary: la obra ($3,500) y el aislado
chk("Cash & billing: «Work to bill» suma el aislado hecho ($3,500 + $800 · 2)", _wb and _wb[0]["valor"].replace("\\", "") == "$4,300"
    and _wb[0]["pie"].endswith("· 2"), _wb)

# ── (5) las pantallas ──────────────────────────────────────────────────────────────────────────────────────────
sec("5. Las pantallas (AppTest, en este proceso: lo sustituido sigue puesto)")
from streamlit.testing.v1 import AppTest                            # noqa: E402
from core import clientes as CL                                     # noqa: E402
from core import quotes_ui as QU                                    # noqa: E402
from core import catalogo as CAT                                    # noqa: E402
CL.list_clientes = lambda g=None, incluir_inactivos=False: [{"ID": "CLI-1", "Name": "Meridian"},
                                                            {"ID": "CLI-2", "Name": "Coastal"}]
CL.get_cliente = lambda cid: {"ID": cid, "Name": "Coastal", "Address": "9 Pitt St"}
CAT.list_items = lambda *a, **k: []
J._tipos = lambda: [{"ID": "JT-0001", "Group": "G", "Name": "Delivery", "Color": "#e67e22", "Mode": "standalone",
                     "Certs": "", "Checklist": "", "ServiceID": "", "PreStart": "NO", "Active": "SI"}]
QU._ubicar_obra = lambda *a, **k: None
P.project_hours_bulk = lambda g=None: {}
PU._archivos_section = lambda pid: st.caption("FILES:" + pid)
PU.render_expenses = lambda *a, **k: st.caption("RECEIPTS")

GUION = r'''
import streamlit as st
from core import botones as _b
_b.instalar()
st.session_state.setdefault("auth", {"usuario": "ofi", "nombre": "Ofi", "rol": "administrator", "grupo": "G"})
from core import flash
flash.mostrar()
V = st.session_state.get("_V")
from core import projects_ui as PU
if V == "rent":
    PU.render_group_profitability("G")
elif V == "gastos":
    PU.render_group_expenses("G")
elif V == "job":
    from core import jobs_ui as JU
    JU.render("G")
elif V == "cot":
    from core import quotes_ui as QU, quotes as Q
    c = Q.get_cotizacion("COT-0009")
    QU._crear_trabajo("G", c, Q.totales(Q.lineas_de(c), 10))
_b.fin_de_pasada()
'''


def app(pre):
    a = AppTest.from_string(GUION, default_timeout=120)
    for k, v in pre.items():
        a.session_state[k] = v
    a.run()
    return a


def boton(a, k):
    b = [x for x in a.button if x.key == k]
    return b[0] if b else None


def textos(a):
    return html.unescape(" | ".join([m.value for m in a.markdown] + [m.value for m in a.warning]
                                    + [m.value for m in a.info] + [m.value for m in a.caption]
                                    + [m.value for m in a.success] + [m.value for m in a.error]))


a = app({"_V": "rent"})
chk("Profitability pinta sin errores", not a.exception, [e.message for e in a.exception][:2])
_t = textos(a)
chk("…el bloque «Standalone jobs», cada aislado con «Open» (no el de una obra)",
    "Standalone jobs" in _t and all(boton(a, "rent_job_" + j) for j in ("JOB-0002", "JOB-0003", "JOB-0004", "JOB-0005",
                                                                        "JOB-0007", "JOB-0008"))
    and boton(a, "rent_job_JOB-0001") is None and boton(a, "rent_job_JOB-0006") is None)
_kr = {b.key: b.label for b in a.button if str(b.key).startswith("cpxkpi_rentj_")}
chk("…tres cifras que se PULSAN: obras, trabajos ($1,410 · 3 con precio) y el total",
    sorted(_kr) == ["cpxkpi_rentj_jobs", "cpxkpi_rentj_obras", "cpxkpi_rentj_tot"]
    and "$1,410" in _kr["cpxkpi_rentj_jobs"] and "3 job(s) with a price" in _kr["cpxkpi_rentj_jobs"], _kr)
chk("…y lo dice: «2 job(s) with no price add nothing…»", "2 job(s) with no price add nothing" in _t)
boton(a, "rent_job_JOB-0002").click().run()
chk("«Open» abre la ficha del trabajo (Projects → Jobs)", a.session_state["_job_open"] == "JOB-0002"
    and a.session_state["_admin_nav_pending"] == ("proyectos", "🧰 Trabajos"))

a = app({"_V": "gastos"})
chk("Expenses pinta sin errores", not a.exception, [e.message for e in a.exception][:2])
_t = textos(a)
chk("…«Standalone jobs» con cada aislado (y el de una obra perdida), con «Open»",
    "**Standalone jobs**" in _t and all(boton(a, "ge_job_" + j) for j in ("JOB-0002", "JOB-0006", "JOB-0008"))
    and boton(a, "ge_job_JOB-0001") is None)
_ke = {b.key: b.label for b in a.button if str(b.key).startswith("cpxkpi_ge_")}
chk("…la cifra dice «Cost charged to projects and jobs» y obras con presupuesto «1 project(s)»",
    "Cost charged to projects and jobs" in _ke.get("cpxkpi_ge_cost", "")
    and "1 project(s) with a budget" in _ke.get("cpxkpi_ge_pres", ""), _ke)
_cost = [r.get("Costo") for d in a.dataframe for r in d.value.to_dict("records") if r.get("Proyecto") == "Bondi L2"]
chk("…la fila de la obra cuesta lo suyo Y lo de sus trabajos ($3,500)", _cost == [3500.0], _cost)
chk("…y la tabla de las obras SIN presupuesto desglosa «Jobs» (compras + mano de obra + trabajos = total)",
    '**({"Jobs": f.get("trabajos", 0.0)} if _hay_trab else {})' in fuente("core/projects_ui.py"))

a = app({"_V": "job", "_job_open": "JOB-0002"})
chk("la ficha de un aislado hecho pinta sin errores", not a.exception, [e.message for e in a.exception][:2])
_km = {b.key.rsplit("_", 1)[-1]: b.label for b in a.button if str(b.key).startswith("cpxkpi_jobm_JOB-0002_")}
chk("Money: precio $800 (de la cotización 0001), coste $300, ganancia $500 (62 %), «$800 to invoice»",
    "$800" in _km.get("precio", "") and "accepted quote 0001" in _km.get("precio", "") and "$300" in _km.get("coste", "")
    and "$500" in _km.get("gan", "") and "62% of the price" in _km.get("gan", "")
    and "$800 to invoice" in _km.get("fac", ""), _km)
_e0 = len(ESCR)
boton(a, "jobd_cyf_JOB-0002").click().run()
chk("«Close and invoice» CIERRA el trabajo…", FILAS["JOB-0002"]["Status"] == "Closed"
    and any(p == "JOB-0002" and c.get("Status") == "Closed" for p, c in ESCR[_e0:]), ESCR[_e0:])
chk("…y abre la factura nueva con él y su cliente (Finance → Invoices)",
    a.session_state["_fac_prj_pending"] == "JOB-0002" and a.session_state["_fac_nueva"] is True
    and a.session_state["fac_cli"] == "Coastal"
    and a.session_state["_admin_nav_pending"] == ("finanzas", "🧾 Facturas"))
a = app({"_V": "job", "_job_open": "JOB-0002"})
chk("cerrado y sin facturar: «Invoice $800»", boton(a, "jobd_fac_JOB-0002") is not None
    and "$800" in boton(a, "jobd_fac_JOB-0002").label and boton(a, "jobd_cyf_JOB-0002") is None)

a = app({"_V": "job", "_job_open": "JOB-0008"})
_km = {b.key.rsplit("_", 1)[-1]: b.label for b in a.button if str(b.key).startswith("cpxkpi_jobm_JOB-0008_")}
chk("E1 · uno hecho SIN precio: «no price yet» y la ganancia pide «set its price»",
    "no price yet" in _km.get("precio", "") and "set its price" in _km.get("gan", ""), _km)
_e0 = len(ESCR)
boton(a, "jobd_cyf_JOB-0008").click().run()
chk("…«Close and invoice» NO cierra a $0: pide el precio con lo que costó a la vista",
    FILAS["JOB-0008"]["Status"] == "Done" and len(ESCR) == _e0 and "has no price yet" in textos(a)
    and boton(a, "jobd_precio_ok_JOB-0008") is not None and boton(a, "jobd_precio_ok_JOB-0008").disabled)
a.number_input(key="jobd_precio_JOB-0008").set_value(650.0)
a.run()
boton(a, "jobd_precio_ok_JOB-0008").click().run()
_pr8 = J.datos(FILAS["JOB-0008"]).get("precio") or {}
chk("…con el precio: lo GUARDA (tecleado, 650), cierra y abre su factura",
    _pr8.get("precio") == 650.0 and _pr8.get("origen") == "typed" and FILAS["JOB-0008"]["Status"] == "Closed"
    and a.session_state["_fac_prj_pending"] == "JOB-0008", (_pr8, FILAS["JOB-0008"]["Status"]))

a = app({"_V": "job", "_job_open": "JOB-0001"})
_km = {b.key.rsplit("_", 1)[-1]: b.label for b in a.button if str(b.key).startswith("cpxkpi_jobm_JOB-0001_")}
chk("el de una obra: horas, su coste ($500) y «Goes to PRJ-0001», SIN precio",
    sorted(_km) == ["coste", "h", "obra"] and "$500" in _km["coste"] and "PRJ-0001" in _km["obra"], _km)

a = app({"_V": "cot"})
chk("cotización → trabajo pinta sin errores", not a.exception, [e.message for e in a.exception][:2])
_t = textos(a)
chk("…dice que se factura SOLO (E2) y lo de más en una obra es una variación", "It is invoiced by itself" in _t
    and "Variation" in _t)
chk("…con el tipo, «what it is» desde la 1ª línea y el cliente, y la dirección de su ficha",
    a.selectbox(key="cot_job_tipo_COT-0009").value == "JT-0001"
    and any(x.value == "Lift delivery · Coastal" for x in a.text_input)
    and any(x.value == "9 Pitt St" for x in a.text_input), [x.value for x in a.text_input])
_QA = []
Q.aceptar_y_crear_trabajo = lambda cid, tipo_id, titulo, ubicacion="", creado_por="": (
    _QA.append((cid, tipo_id, titulo, ubicacion)) or (True, "JOB-0011"))
[b for b in a.button if "Create the job" in str(b.label)][0].click().run()
chk("…«Create the job» acepta la cotización como trabajo, con lo elegido",
    _QA == [("COT-0009", "JT-0001", "Lift delivery · Coastal", "9 Pitt St")], _QA)
_src_q = fuente("core/quotes_ui.py")
chk("…y «Turn it into» ofrece las dos (obra o trabajo)", "cot_que_" in _src_q and '"trabajo"' in _src_q
    and "A job — a delivery, cages, scaffolding, a repair…" in _src_q)

# ── (6) los nombres de Finance ─────────────────────────────────────────────────────────────────────────────────
sec("6. Los nombres: en Finance, «job» que era una OBRA → «project» (regla del 06/12)")
_pu = fuente("core/projects_ui.py")
_arb = ast.parse(_pu)
_FIN = {"render_pnl", "_pnl_kpis", "_pnl_conciliacion", "_pnl_por_proyecto", "render_group_profitability",
        "render_group_expenses", "jornadas_largas_section", "dia_olvidado_section", "render_group_hours"}
_cads = []
for n in _arb.body:
    if isinstance(n, ast.FunctionDef) and n.name in _FIN:
        for m in ast.walk(n):
            if isinstance(m, ast.Constant) and isinstance(m.value, str):
                _cads.append(m.value)
chk("se miraron las nueve funciones de Finance (trampa 1: no pasar en vacío)", len(_cads) > 300, len(_cads))
for viejo in ("Cost charged to jobs", "{n} job(s) with a budget", "Tap a job to open it in its Costs",
              "Every job has its profit set.", "No job is over budget.", "Labour charged to jobs", "On jobs (h)",
              "{n} job(s) with no profit set", "What each job cost", "Purchases with no job ({n})",
              "— choose the job —", "— pick the job —", "Cumulative result across jobs"):
    chk("ya no dice «%s»" % viejo, not any(viejo in c for c in _cads))
for nuevo in ("Cost charged to projects and jobs", "{n} project(s) with a budget", "Labour charged to projects and jobs",
              "Tap a project to open it in its Costs, or a job to open its record.", "No project is over budget.",
              "Purchases with no project or job ({n})", "Project or job"):
    chk("dice «%s»" % nuevo, any(nuevo in c for c in _cads))
chk("«Standalone jobs» sigue diciendo «jobs» (SON trabajos)", 't("Standalone jobs")' in _pu
    and any(c == "**Standalone jobs**" for c in _cads))
chk("un día olvidado también se añade a un TRABAJO (la lista los pide)",
    "incluir_internos=True, incluir_trabajos=True" in ast.get_source_segment(_pu, next(
        n for n in _arb.body if isinstance(n, ast.FunctionDef) and n.name == "dia_olvidado_section")))
chk("el buscador: «Search projects, jobs…» (cabe a 375 px, v707)",
    'placeholder=t("Search projects, jobs…")' in fuente("core/home_ui.py"))
_oth = {"core/invoices_ui.py": "This client has no projects or jobs", "core/payroll_ui.py": "h on projects and jobs",
        "core/quotes.py": "This project already exists: {p}", "core/invoices.py": "the latest claim of a project",
        "core/contable_ui.py": "per project and job in the accounting"}
for rel, txt in _oth.items():
    chk("%s: «%s»" % (rel.split("/")[-1], txt), txt in fuente(rel))
chk("MYOB llama «jobs» a los suyos: se quedan («In MYOB, the job must already exist»)",
    "In MYOB, the job must already exist in the file." in _src_c)


print("\n" + "=" * 70)
print("RESULTADO: %d/%d OK" % (n_ok, n_ok + len(fallos)))
if fallos:
    print("FALLOS:")
    for f in fallos:
        print("  -", f)
    sys.exit(1)
print("TODO OK")
