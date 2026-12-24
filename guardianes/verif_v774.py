# -*- coding: utf-8 -*-
"""v774 · 6ª de la auditoría del 22/12/2026: horas, nóminas y costes.

GAS-05 (D3) la tarifa con su fecha. GAS-06 (D4) las compras sin GST también en la obra. HOR-01/02 una jornada abierta ni va en el
parte ni borra las vacaciones. HOR-05 el saldo del año en que caen los días. HOR-06/07 (GAS-07) la ausencia tardía se dice y la
oficina cierra lo que otro dejó abierto. HOR-08 (D5) se puede firmar la obra donde se está fichado. HOR-10/12/13/14 (D10), GAS-08/09/
11–19, COB-17, IAS-07, PRB-15. Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import io
import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MAESTRO, limpia_caches, monta, soy                # noqa: E402

fallos, n = [], 0


def chk(q, bien, det=""):
    global n
    n += 1
    print(("  ok   " if bien else "  FALLO ") + q + ("" if bien else "  -> %s" % (str(det)[:700],)))
    if not bien:
        fallos.append(q)


def fuente(rel):
    with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
        return f.read()


def textos(at):
    return " ".join([str(e.value) for e in at.exception]
                    + [str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)])


def pdf(b):
    from pypdf import PdfReader
    return re.sub(r"\s+", " ", " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages))


from core import (auth, ausencias as AU, ausencias_ui as AUU, auth_ui, chat_tools as CT, clock, contable, correcciones as CO,      # noqa: E402
                  expenses as E, finance as F, invoices as I, notify, orders as O, pasada, payroll as PR, payroll_ui as PRU, payslip_pdf,
                  prestart_ui, projects as P, quotes as Q, tarifas as TF, timeclock as TC)
_AVISOS = []
notify.notify_user = lambda u, s, ls=None, *a, **k: _AVISOS.append((u, s, " ".join(ls or []))) or []
notify.enviar_a = lambda rec, u, s, ls=None, *a, **k: _AVISOS.append((u, s, " ".join(ls or []))) or {}      # v785 · los días libres avisan por aquí
monta()                                                                       # antes de nada: `clock` lee la zona de «Groups»
HOY = clock.today("empA")
L1 = HOY - timedelta(days=HOY.weekday() + 14)                                 # el lunes de hace dos semanas
_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
_col = P.PROJECTS_HEADERS.index
L = {}


def D(k):
    return L1 + timedelta(days=k)


def mundo():
    L.clear()
    L.update(monta())
    soy("ofia")
    m = L[MAESTRO].h["Login"]
    if "RateHistory" not in m.cab:
        m.cab.append("RateHistory")
    TC._ZONAS.clear()


def obra(pid, **k):
    d = {"ID": pid, "Group": "empA", "Name": pid, "Status": "In progress", **k}
    L[LA].h["Projects"].append_row([str(d.get(h, "")) for h in P.PROJECTS_HEADERS])
    limpia_caches()


def ficha(u, dia, a="07:00", b="15:00", pid="", tipo=None, jornada=True):
    """Un fichaje cerrado (b=None: abierto): la jornada y, con obra, su entrada."""
    nom = {"ana": "Ana", "bob": "Bob", "ofia": "Ofi A"}[u]

    def _t(h):
        return f"{dia.isoformat()} {h}:00" if len(h) == 5 else h
    for tp in ([TC.TIPO_GENERAL] if jornada else []) + ([tipo or TC.TIPO_PROYECTO] if pid else []):
        _gen = tp == TC.TIPO_GENERAL
        hs = "" if b is None else round((datetime.fromisoformat(_t(b)) - datetime.fromisoformat(_t(a))).total_seconds() / 3600, 2)
        L[LA].h["Sheet1"].filas.append([str(x) for x in [
            nom, "", "" if _gen else "Torre de A", "", _t(a), "" if b is None else _t(b), hs,
            "ABIERTO" if b is None else "CERRADO", "empA", tp, u, "" if _gen else pid]])
    limpia_caches()


_NA = [0]


def ausencia(u, tipo, a, b, estado="approved", quien="ofia"):
    _NA[0] += 1
    if "Absences" not in L[LA].h:
        L[LA].pon("Absences", AU.HEADERS)
    i = "AUS-%04d" % _NA[0]
    d = {"ID": i, "Group": "empA", "User": u, "Name": u.title(), "Type": tipo, "From": a.isoformat(), "To": b.isoformat(), "Status": estado,
         "Days": len(AU.dias_del_rango(a, b)), "ResolvedBy": quien, "CreatedBy": u, "Created": "2026-01-01 00:00"}
    L[LA].h["Absences"].filas.append([str(d.get(h, "")) for h in AU.HEADERS])
    limpia_caches()
    return i


def hoja(nombre):
    return L[LA].h[nombre].dicts() if nombre in L[LA].h else []


def pant(guion, **k):
    limpia_caches()
    at = AppTest.from_string(guion, default_timeout=120)
    at.session_state["auth"] = dict(_AUTH)
    for a, v in k.items():
        at.session_state[a] = v
    return at.run()


def boton(at, pref):
    return next((b for b in at.button if str(b.key).startswith(pref)), None)


def cont(at, tipo, pref):
    return next(x for x in getattr(at, tipo) if str(x.key).startswith(pref))


# ═══════════════════ A · la tarifa con su fecha ═══════════════════
print("\n== A · GAS-05 (D3) · la tarifa vale desde un día ==")
mundo()
ficha("ana", D(0), pid="PRJ-0001")
_c0 = E.labor_cost("PRJ-0001", "empA")
_ing0 = F.project_revenue("PRJ-0001", "empA")["ingreso"]
ok, m = auth.set_rate("ana", 60, desde=D(7))
limpia_caches()
chk("⚠️ subirle la tarifa a alguien no toca lo ya trabajado: la obra cuesta lo mismo", ok and _c0 == 400 and E.labor_cost("PRJ-0001", "empA") == 400
    and F.project_revenue("PRJ-0001", "empA")["ingreso"] == _ing0, (m, _c0, E.labor_cost("PRJ-0001", "empA")))
ficha("ana", D(8), pid="PRJ-0001")
_lb = E.labor_breakdown("PRJ-0001", "empA")["items"][0]
chk("⚠️ …y lo de después va a la nueva (8 h a $50 y 8 a $60 = $880)", _lb["costo"] == 880 and _lb["horas"] == 16 and _lb["tarifas"] == [50, 60] and _lb["tarifa"] == 55, _lb)
_sc = E.spend_curve("PRJ-0001", "empA")
_gh = next(x for x in TC.group_hours("empA") if x["usuario"] == "ana")
chk("la curva de gasto, la conciliación y Horas, igual", _sc["mano_obra"] == [400, 880] and F.conciliacion_mo("empA")["cargado"] == 880 and _gh["costo"] == 880,
    (_sc.get("mano_obra"), F.conciliacion_mo("empA")["cargado"], _gh))
chk("la de hoy es la nueva, y queda en su casilla", auth.rate_map("empA")["ana"] == 60 and float(next(u for u in auth.list_users("empA") if u["User"] == "ana")["HourlyRate"]) == 60)
r = PR.generar("empA", D(0), D(13), 12, 10)
_nom = PR.list_nominas("empA")[0]
chk("⚠️ una nómina a caballo del cambio paga cada día a la suya", r["creadas"] == 1 and float(_nom["Base"]) == 880 and [x["tarifa"] for x in PR.tramos_de(_nom)] == [50, 60], (r, _nom))
_t = pdf(payslip_pdf.generate_payslip_pdf(_nom, "empA"))
chk("…y su PDF lo cuenta, un renglón por tarifa", "8.00 h × $50.00" in _t and "8.00 h × $60.00" in _t and "$400.00" in _t and "$480.00" in _t, _t[:900])
ausencia("ana", AU.VACACIONES, D(2), D(2))
_cal = PR.calculo("empA", D(0), D(6))["ana"]
chk("la ausencia pagada, a la tarifa de SU día ($400, no los $480 de la de hoy)", _cal["aus_monto"] == 400 and _cal["base"] == 400, _cal)
auth.set_rate("ana", 70, desde=HOY + timedelta(days=5))
limpia_caches()
chk("⚠️ una que empieza la semana que viene aún no cuenta", auth.rate_map("empA")["ana"] == 60 and E.labor_cost("PRJ-0001", "empA") == 880, auth.rate_map("empA"))
auth.set_rate("ana", 55, desde=D(0))
limpia_caches()
_tl = TF.leer(next(u for u in auth.list_users("empA") if u["User"] == "ana")["RateHistory"])
chk("corregirla desde el principio cambia todo lo de después (y borra las que venían detrás)", E.labor_cost("PRJ-0001", "empA") == 880 and auth.rate_map("empA")["ana"] == 55
    and _tl == [(None, 50.0), (D(0), 55.0)], (auth.rate_map("empA"), _tl))
_fb = next(f for f in L[MAESTRO].h["Login"].filas if f[0] == "bob")
_fb[auth.LOGIN_HEADERS.index("HourlyRate")] = ""
ficha("bob", D(1), pid="PRJ-0001")
_sin = E.labor_breakdown("PRJ-0001", "empA")["sin_tarifa"]
_GT = """
import streamlit as st
from core import auth_ui as U, auth, flash
flash.mostrar()
_u = next(u for u in auth.list_users("empA") if u["User"] == st.session_state["quien"])
U._tarifa_persona(_u, _u["User"], "empA", "tt")
"""
at = pant(_GT, quien="bob")
_pre = [x.key for x in at.date_input]
at.number_input(key="tt_tar").set_value(40.0).run()
at.button(key="tt_savetar").click().run()
limpia_caches()
chk("…y la ficha no le pregunta desde cuándo", _pre == [] and TF.leer(next(u for u in auth.list_users("empA") if u["User"] == "bob")["RateHistory"]) == [(None, 40.0)], (_pre, textos(at)))
_lb = E.labor_breakdown("PRJ-0001", "empA")
chk("quien no tenía ninguna: la primera vale para todas sus horas", len(_sin) == 1 and not _lb["sin_tarifa"] and next(x for x in _lb["items"] if x["usuario"] == "bob")["costo"] == 320, (_sin, _lb))
chk("la pieza: antes del primer tramo, 0; un historial ilegible es la tarifa de hoy para todo", TF.en([(D(3), 9.0)], D(1)) == 0 and TF.leer("{roto", "30") == [(None, 30.0)]
    and TF.leer("", "30") == [(None, 30.0)] and json.loads(TF.poner("", "30", 30, D(3))) == [{"from": "", "rate": 30.0}],
    (TF.en([(D(3), 9.0)], D(1)), TF.leer("{roto", "30"), TF.poner("", "30", 30, D(3))))
at = pant(_GT, quien="bob")
_v0 = at.date_input(key="tt_tardesde").value
at.number_input(key="tt_tar").set_value(45.0)
at.date_input(key="tt_tardesde").set_value(D(5)).run()
chk("⚠️ la ficha pregunta desde cuándo (hoy, por defecto) y dice qué cambia", _v0 == HOY and "their hours stay at" in textos(at) and D(5).strftime("%d/%m/%Y") in textos(at), textos(at))
at.button(key="tt_savetar").click().run()
limpia_caches()
_tl = TF.leer(next(u for u in auth.list_users("empA") if u["User"] == "bob")["RateHistory"])
chk("…y lo guarda así", _tl == [(None, 40.0), (D(5), 45.0)], (_tl, textos(at)))

# ═══════════════════ B · las compras, sin GST ═══════════════════
print("\n== B · GAS-06 (D4) GAS-13 GAS-18 PRB-15 · el coste de la obra ==")
mundo()
_g = L[MAESTRO].h["Groups"]
for _fg in _g.filas:
    while len(_fg) < len(_g.cab):
        _fg.append("")
    _fg[_g.cab.index("DefaultTax")] = "10"
limpia_caches()
_fp = L[LA].h["Projects"].filas[0]
_fp[_col("Budget")] = "1050"
E.add("PRJ-0001", "empA", 1100, "Materials", "Steel Co", "rails", creado_por="ofia", fecha=D(2).isoformat())
limpia_caches()
_pe, _pc = E.project_expenses("PRJ-0001"), E.project_cost("PRJ-0001", "empA")
_rv = F.project_revenue("PRJ-0001", "empA")
chk("⚠️ un recibo de $1,100 cuesta $1,000 a la obra (el GST se recupera); el recibo sigue diciendo $1,100", _pe["total"] == 1000 and _pe["bruto"] == 1100 and float(_pe["items"][0]["Amount"]) == 1100
    and _pc["total"] == 1000 and not _pc["over"], (_pe["total"], _pe["bruto"], _pc))
chk("⚠️ a costo, al cliente se le cobran $1,000 + GST, no $1,100 + GST", _rv["ingreso"] == 1000 and I.pendiente_de_facturar("PRJ-0001", "empA") == 1000, _rv["ingreso"])
_ge = E.group_expenses("empA")
chk("la obra, la lista del grupo y el P&L dicen lo mismo", _ge["compras_grupo"] == 1000 == F.pnl("empA")["compras"] and _ge["proyectos"][0]["compras"] == 1000
    and E.spend_curve("PRJ-0001", "empA")["compras"] == [1000], (_ge["compras_grupo"], F.pnl("empA")["compras"]))
O.crear("PRJ-0001", "empA", "S", 220, descripcion="belts")
limpia_caches()
chk("…y lo pedido, también sin él", O.comprometido("PRJ-0001") == 200 == O.comprometido_por_proyecto("empA")["PRJ-0001"], O.comprometido("PRJ-0001"))
contable.guardar_claves("empA", {"gastos_incluyen_impuesto": False})
limpia_caches()
chk("si la empresa apunta los recibos sin impuesto, se quedan como están", E.project_expenses("PRJ-0001")["total"] == 1100, E.project_expenses("PRJ-0001")["total"])
contable.guardar_claves("empA", {"gastos_incluyen_impuesto": True})
_GR = """
import streamlit as st
from core import projects_ui as U, flash
flash.mostrar()
U.render_expenses("PRJ-0001", "empA", ver_costos=True, can_delete=True, key_prefix="ex")
"""
at = pant(_GR)
_lbs = [str(x.label) for x in at.number_input]
chk("los recibos y las órdenes se rotulan «incl. GST», y el coste, «ex GST»", "Total value of the receipt (incl. GST)" in _lbs and "Value (incl. GST)" in _lbs and "ex GST" in textos(at),
    (_lbs, textos(at)[:500]))
next(x for x in at.date_input if "_fecha_" in str(x.key)).set_value(D(1))
next(x for x in at.number_input if "receipt" in str(x.label)).set_value(55.0)
next(x for x in at.checkbox if "_sinrec" in str(x.key)).set_value(True)
next(b for b in at.button if str(b.label) == "Save receipt").click().run()
_ug = hoja("Expenses")[-1]
chk("⚠️ GAS-13 · el recibo lleva la fecha del RECIBO, no la de hoy (otro trimestre de GST)", _ug["Date"] == D(1).isoformat() and float(_ug["Amount"]) == 55, (_ug, textos(at)[:200]))
obra("JOB-0001", Name="Scaffold", ParentID="PRJ-0001", Status="Done")
ficha("ana", D(3), pid="JOB-0001")
_cv, _ct = E.spend_curve("PRJ-0001", "empA"), E.project_cost("PRJ-0001", "empA")["total"]
chk("⚠️ PRB-15 · la curva de gasto acaba en el coste total, con sus trabajos", _cv["total"][-1] == _ct == 1450, (_cv["total"], _ct))
_fp = L[LA].h["Projects"].filas[0]
_fp[_col("Progress")], _fp[_col("Budget")] = "5", "1000"
L[LA].pon("Quotes", Q.HEADERS, {"ID": "COT-0001", "Group": "empA", "Number": "0001", "Status": "aceptada", "Subtotal": "2000", "ProjectID": "PRJ-0001",
          "LinesJSON": json.dumps([{"concepto": "x", "tipo": "product", "costo_total": 1000, "precio_total": 2000, "cantidad": 1}])})
limpia_caches()
_cp, _rv = E.cost_projection("PRJ-0001", "empA")["proyectado"], F.project_revenue("PRJ-0001", "empA")
chk("⚠️ GAS-18 · el coste al terminar es el mismo en Costs y en Profitability (al 5 %, con el presupuesto ya pasado)", _cp and _rv["costo_estimado"] == _cp and _rv["ganancia_base"] == "proyectada",
    (_cp, _rv.get("costo_estimado"), _rv.get("ganancia_base")))
chk("…y el aviso de presupuesto habla de las ACTIVAS", "No active project is over budget" in fuente("core/projects_ui.py"))

# ═══════════════════ C · lo abierto y lo tarde ═══════════════════
print("\n== C · HOR-01/02/06/07 GAS-07/08/09/11/16/17 · la nómina y el parte ==")
mundo()
ficha("ana", D(0))
ficha("ana", D(4), b=None)
ficha("bob", D(0))
_pt = contable.partes("empA", D(0), D(6))
chk("⚠️ HOR-01 · el parte no cuenta una jornada olvidada abierta (eran 73 h): esa persona queda fuera, y se dice", [x["usuario"] for x in _pt["filas"]] == ["bob"]
    and any("still open: Ana" in a for a in _pt["avisos"]), (_pt["filas"], _pt["avisos"]))
r = PR.generar("empA", D(0), D(6))
chk("⚠️ GAS-16 · la nómina hace lo mismo: Ana queda fuera de verdad (el aviso ya lo decía)", r["creadas"] == 1 and r["abiertas"] == ["Ana"] and [x["User"] for x in PR.list_nominas("empA")] == ["bob"], r)
mundo()
ficha("ana", D(0), a="07:00", b=f"{D(2).isoformat()} 09:00:00")
_pt = contable.partes("empA", D(0), D(6))
chk("⚠️ …ni una cerrada de más de 16 h", _pt["filas"] == [] and any("more than 16 h" in a and "Ana" in a for a in _pt["avisos"]), _pt["avisos"])

mundo()
ficha("ana", D(0), b=None)
ausencia("ana", AU.VACACIONES, D(1), D(4))
_hp = AU.horas_pagadas_grupo("empA", D(0), D(6))
chk("⚠️ HOR-02 · un olvido abierto el lunes no borra las vacaciones pagadas del martes al viernes", _hp["ana"]["horas"] == 32, _hp)
r = PR.generar("empA", D(0), D(6))
chk("…y no se le hace una colilla de $0", r["creadas"] == 0 and PR.list_nominas("empA") == [], r)

# HOR-07
_ol = TC.olvidadas_grupo("empA")
_GH = "import streamlit as st\nfrom core import projects_ui as U, flash\nflash.mostrar()\nU.olvidadas_section('empA')"
at = pant(_GH)
chk("⚠️ HOR-07 · la oficina ve la entrada que Ana dejó abierta otro día", [x["cuenta"] for x in _ol] == ["ana"] and "**1 person(s) with an entry still open" in textos(at), (_ol, textos(at)))
boton(at, "gh_olv_").click().run()
cont(at, "date_input", "gh_olvd_").set_value(D(0))
cont(at, "time_input", "gh_olvt_").set_value(datetime(2026, 1, 1, 15, 30).time())
boton(at, "gh_olvok_").click().run()
limpia_caches()
chk("sin motivo no se cierra", len(TC.olvidadas_grupo("empA")) == 1 and hoja("Sheet1")[0]["Status"] == "ABIERTO" and len(at.error) >= 1, textos(at)[:300])
cont(at, "text_input", "gh_olvm_").set_value("Left early")
boton(at, "gh_olvok_").click().run()
limpia_caches()
_fi, _co = hoja("Sheet1")[0], CO.list_group("empA")
chk("⚠️ …y la cierra a su hora real, con el rastro aprobado por quien lo hizo", _fi["Status"] == "CERRADO" and _fi["Clock Out"] == f"{D(0)} 15:30:00" and _co and _co[0]["Status"] == "approved"
    and _co[0]["ReviewedBy"] == "ofia" and _co[0]["Reason"] == "Left early", (_fi, _co, textos(at)[:300]))
r = PR.generar("empA", D(0), D(6))
_no = (PR.list_nominas("empA") or [{}])[0]
chk("cerrada, el mismo periodo la recoge entera: 8,5 h y los 4 días de vacaciones", r["creadas"] == 1 and float(_no["Hours"]) == 8.5 and PR.horas_ausencia(_no) == 32, (r, _no))
ficha("bob", D(1), b=None, pid="PRJ-0001")
_s = datetime.combine(D(1), datetime.min.time())
_c1, _c2, _c3 = (TC.cerrar_olvidada("empA", "bob", "Bob", x)[0] for x in (_s.replace(hour=6), _s + timedelta(days=1, hours=9), datetime.now() + timedelta(days=2)))
limpia_caches()
chk("reglas al cerrar por otro: después de entrar, no más de 16 h, nada que no haya pasado", not (_c1 or _c2 or _c3) and len(TC.olvidadas_grupo("empA")) == 2, (_c1, _c2, _c3))
ok, m = TC.cerrar_olvidada("empA", "bob", "Bob", _s.replace(hour=15))
limpia_caches()
chk("…y cierra la obra y la jornada, las dos", ok and TC.olvidadas_grupo("empA") == [] and [x["Clock Out"] for x in hoja("Sheet1")[-2:]] == [f"{D(1)} 15:00:00"] * 2, (m, hoja("Sheet1")[-2:]))
ficha("bob", D(2), b=None)
_o_av = auth_ui.flash.aviso
_dichos = []
auth_ui.flash.aviso = _dichos.append
auth_ui._aviso_fichado({"User": "bob", "Name": "Bob"}, "empA")
auth_ui._aviso_fichado({"User": "ana", "Name": "Ana"}, "empA")
auth_ui.flash.aviso = _o_av
chk("al dar de baja a alguien con una abierta, se dice", len(_dichos) == 1 and "still have a time entry open" in _dichos[0], _dichos)

# GAS-11
mundo()
ficha("ana", D(0), b=None)
ficha("bob", D(0))
PR.generar("empA", D(0), D(6))
TC.cerrar_olvidada("empA", "ana", "Ana", datetime.combine(D(0), datetime.min.time()).replace(hour=15))
limpia_caches()
_sc = PR.sin_colilla("empA")
chk("⚠️ GAS-11 · quien se quedó fuera y ya está arreglado se vuelve a nombrar", [(x["usuario"], x["horas"]) for x in _sc] == [("ana", 8.0)], _sc)
_GP = "import streamlit as st\nfrom core import payroll_ui as U, flash\nflash.mostrar()\nU.render_nominas('empA')"
at = pant(_GP)
_b = boton(at, "nom_falta_")
chk("…en la entrada de Payroll, con el botón", _b is not None and "No payslip yet in a period" in textos(at), textos(at)[:600])
_b.click().run()
_ds = [x.value for x in at.date_input if str(x.key).startswith(("nom_desde", "nom_hasta"))]
chk("⚠️ …que abre «Generate» en ESE periodo", _ds == [D(0), D(6)], _ds)
boton(at, "nom_do").click().run()
limpia_caches()
chk("…y la hace", {x["User"] for x in PR.list_nominas("empA")} == {"ana", "bob"} and PR.sin_colilla("empA") == [], textos(at)[:300])

# GAS-07 / HOR-06
# v785 · la oficina registra con `registrar_varias` (una persona o muchas)
ok, m = AUU.registrar_varias("empA", [{"usuario": "ana", "nombre": "Ana", "tipo": AU.ENFERMEDAD, "desde": D(4), "hasta": D(4), "motivo": ""}], "ofia")
_ida = hoja("Absences")[-1]["ID"]
_nid = next(x["ID"] for x in PR.list_nominas("empA") if x["User"] == "ana")
limpia_caches()
chk("⚠️ GAS-07 · registrar una baja de un periodo ya pagado dice qué colilla se queda corta", ok and _nid in m and "issued without it" in m, m)
_ad = PR.ausencias_distintas("empA")
at = pant(_GP)
chk("⚠️ …y Payroll lo enseña hasta que se arregle", [(x["usuario"], x["dif"]) for x in _ad] == [("ana", 8.0)] and "Paid absences that changed after the payslip" in textos(at), (_ad, textos(at)[:500]))
PR.anular(_nid)
PR.generar("empA", D(0), D(6))
limpia_caches()
chk("anulada y generada otra vez, ya va dentro", PR.ausencias_distintas("empA") == [], PR.ausencias_distintas("empA"))
at = pant("import streamlit as st\nfrom core import ausencias_ui as U, flash\nif 'hecho' not in st.session_state:\n    st.session_state['hecho'] = 1\n"
          "    U._ejecutar({'aid': %r, 'cancelar': True}, 'ofia', 'empA')\nflash.mostrar()" % _ida)
limpia_caches()
chk("⚠️ cancelar una ya pagada dice que está en su colilla", "already paid for those days" in textos(at) and [x["dif"] for x in PR.ausencias_distintas("empA")] == [-8.0],
    (textos(at), PR.ausencias_distintas("empA")))
_AVISOS.clear()
soy("ana", "field")
AUU.registrar("empA", "ana", "Ana", AU.ENFERMEDAD, D(3), D(3))
soy("ofia")
chk("…y si la registra el campo, se lo dice a la oficina", any("was already issued for those days" in x[2] for x in _AVISOS), _AVISOS)

# GAS-08
mundo()
ausencia("ana", AU.VACACIONES, D(1), D(1))
ficha("ana", D(0))
PR.generar("empA", D(0), D(6), 12, 10)
PR.marcar_pagada("NOM-0001")
_ms = []
for _h in (("07:00", "09:00"), ("10:00", "11:00")):
    ficha("ana", D(1), a=_h[0], b=_h[1])
    _hs = PR.horas_sin_pagar("empA")
    if _hs:
        x = _hs[0]
        _ms.append(PR.saldar_horas(x["nid"], x["dif_exactas"], "ofia", x["aus_dif"], x["en_exactas"]))
        limpia_caches()
_ns = PR.list_nominas("empA")
_br = round(sum(PR._bruto(x) for x in _ns), 2)
chk("⚠️ GAS-08 · el segundo pago tardío del mismo día no lo paga dos veces: 16 h en dos días, $800", _br == 800 and len(_ns) == 2 and len(_ms) == 2,
    (_br, _ms, [(x["ID"], x["Hours"], x["ConceptsJSON"]) for x in _ns]))
_aj = next(x for x in _ns if x["ID"] == "NOM-0002")
chk("⚠️ …y el ajuste conserva su super y su retención", PR._pcts(_aj) == (12.0, 10.0), (PR._pcts(_aj), _ms))
# GAS-09
PR.deshacer_pago("NOM-0001")
limpia_caches()
ok, m = PR.anular("NOM-0001")
chk("⚠️ GAS-09 · no se anula una colilla con un ajuste vivo: dice cuál va primero", not ok and "NOM-0002" in m, m)
_hpay = L[LA].h["Payroll"]
next(f for f in _hpay.filas if f[0] == "NOM-0001")[PR.NOMINAS_HEADERS.index("Status")] = "anulada"      # una anulada antes de v774
limpia_caches()
r = PR.generar("empA", D(0), D(6), 12, 10)
chk("…y si ya estaba así, «Generate» dice qué ajuste lo tapa", r["creadas"] == 0 and [(x["id"], x["de"]) for x in r["ajustes_sueltos"]] == [("NOM-0002", "NOM-0001")], r)

# GAS-17
mundo()
auth.set_rate("ana", 48)
ficha("ana", D(0), a="07:00", b="14:31")
_pv = PR.calculo("empA", D(0), D(6))["ana"]
PR.generar("empA", D(0), D(6))
_nn = PR.list_nominas("empA")[0]
_t = pdf(payslip_pdf.generate_payslip_pdf(_nn, "empA"))
chk("⚠️ GAS-17 · la vista previa y la colilla, la misma cuenta ($360.80), y lo impreso cuadra (7.5167 h × $48)", _pv["base"] == 360.80 == float(_nn["Base"]) and "7.5167 h × $48.00" in _t
    and round(7.5167 * 48, 2) == 360.80, (_pv, _nn["Base"], _t[:500]))
chk("una de horas justas se lee como siempre", PR.horas_txt(8) == "8.00" and PR.horas_txt("7.5") == "7.50" and PR.horas_txt(7.5167) == "7.5167")

# GAS-12 / 14 / 15
_f3 = fuente("core/payroll_ui.py") + fuente("core/auth_ui.py") + fuente("core/payroll.py")
chk("⚠️ GAS-12 · el super por defecto es el 12 %", PR.SUPER_DEFECTO == 12 and not re.search(r"(or|,)\s*11\.5\b", _f3), re.findall(r".{30}11\.5.{10}", _f3))
_fm = [PRU.fin_de_mes_desde(d) for d in (date(2026, 12, 1), date(2027, 1, 15), date(2027, 2, 1), date(2027, 1, 31))]
chk("⚠️ GAS-14 · «Monthly» es un mes: del 01/12 al 31/12, del 15/01 al 14/02 y febrero entero", _fm == [date(2026, 12, 31), date(2027, 2, 14), date(2027, 2, 28), date(2027, 2, 27)], _fm)
mundo()
at = pant(_GP, _nom_gen=True, cpxseg_nom_per="Mensual")
_ds = [x.value for x in at.date_input if str(x.key).startswith(("nom_desde", "nom_hasta"))]
_pm = HOY.replace(day=1) - timedelta(days=1)
chk("…y sin ninguna antes, propone el mes anterior entero", _ds == [_pm.replace(day=1), _pm], (_ds, textos(at)[:200]))
chk("⚠️ GAS-15 · acabado el mes, se compara con el mes anterior ENTERO (y a medias, con el mismo tramo)", F.periodo_comparable(date(2026, 11, 1), date(2026, 11, 30), "mes") == (date(2026, 10, 1), date(2026, 10, 31))
    and F.periodo_comparable(date(2026, 4, 1), date(2026, 6, 30), "trimestre") == (date(2026, 1, 1), date(2026, 3, 31)) and F.periodo_comparable(date(2026, 11, 1), date(2026, 11, 29), "mes")[1] == date(2026, 10, 29))

# ═══════════════════ D · el saldo, las correcciones, la salida ═══════════════════
print("\n== D · HOR-05/08/10/12/13/14 · saldo, correcciones y salida ==")
mundo()
_an = HOY.year + 1


def _veinte(mes):
    """20 días laborables seguidos del año que viene, desde el primer lunes de ese mes."""
    a = date(_an, mes, 1)
    a += timedelta(days=(7 - a.weekday()) % 7)
    return a, a + timedelta(days=25)


_r1 = AU.solicitar("empA", "ana", "Ana", AU.VACACIONES, *_veinte(2))
limpia_caches()
_r2 = AU.solicitar("empA", "ana", "Ana", AU.VACACIONES, *_veinte(5))
chk("⚠️ HOR-05 · 20 días del año que viene gastan los del año que viene: la segunda petición de 20 no pasa", _r1[0] and len(AU.dias_del_rango(*_veinte(2))) == 20 and not _r2[0]
    and "you have 0 available" in _r2[1] and f"01/01/{_an}" in _r2[1], (_r1, _r2))
_GA = "import streamlit as st\nfrom core import ausencias_ui as U, ausencias as AU, ausencias_equipo_ui as AE\nU._tarjeta_pendiente('empA', AU.list_group('empA')[0], AE)"      # v785
at = pant(_GA)
chk("la tarjeta de la oficina mira el saldo de ese año, y dice cuál", f"(leave year 01/01/{_an}" in textos(at) and "go over the balance" not in textos(at), textos(at))
mundo()
ausencia("ana", AU.VACACIONES, date(HOY.year, 3, 2), date(HOY.year, 3, 27))
ok, m = AU.solicitar("empA", "ana", "Ana", AU.VACACIONES, _veinte(2)[0], _veinte(2)[0] + timedelta(days=4))
chk("⚠️ …y con los de este gastados, los del que viene están enteros", ok, m)
_pp = AU.por_periodo("empA", "ana", AU.VACACIONES, [date(HOY.year, 12, 31), date(_an, 1, 4), date(_an, 1, 5)])
chk("a caballo de dos años, cada día en el suyo", [(x["dias"], x["exceso"]) for x in _pp] == [(1, 1), (2, 0)], _pp)

mundo()
L[LA].h["Projects"].filas[0][_col("Status")] = "Completed"
ficha("ana", HOY, a="00:00", b=None, pid="PRJ-0001")
soy("ana", "field", nombre="Ana")
_pl = [str(p["ID"]) for p in prestart_ui._projects_for("field", "ana", "empA")]
chk("⚠️ HOR-08 (D5) · fichada en una obra que se completó, puede firmar su Pre-Start (y salir)", _pl == ["PRJ-0001"], _pl)
_ff = L[LA].h["Projects"].filas[0]
_ff[_col("Status")], _ff[_col("FieldAssigned")] = "In progress", "bob"
obra("PRJ-0002", Name="Otra", FieldAssigned="ana")
_pl = [str(p["ID"]) for p in prestart_ui._projects_for("field", "ana", "empA")]
chk("⚠️ …o si la sacaron de la cuadrilla a media jornada", set(_pl) == {"PRJ-0001", "PRJ-0002"}, _pl)
chk("la regla no cambia: sin firmar, no se sale", not TC.clock_out("Ana", "empA", usuario="ana")[0])
L[LA].h["Sheet1"].filas.clear()
limpia_caches()
_pl = [str(p["ID"]) for p in prestart_ui._projects_for("field", "ana", "empA")]
chk("sin estar fichada en ella, no sale", _pl == ["PRJ-0002"], _pl)
soy("ofia")

_cor = [{"ID": "COR-0001", "Group": "empA", "User": "ana", "Type": "general", "Field": "Clock In", "OldValue": f"{HOY} 09:00:00", "NewValue": f"{HOY} 06:00:00", "Status": "pending", "Created": f"{HOY} 10:00:00"},
        {"ID": "COR-0002", "Group": "empA", "User": "ana", "Type": "general", "Field": "Clock In", "OldValue": f"{HOY} 06:00:00", "NewValue": f"{HOY} 07:00:00", "Status": "reverted", "Created": f"{HOY} 11:00:00"}]
_v2 = CO.sustituida_por(_cor[0], _cor)
_cor[1]["Status"] = "pending"
chk("⚠️ HOR-10 · revertida la segunda corrección, la primera vuelve a poder revisarse (se pagaba sin que nadie la aprobara)", not _v2 and bool(CO.sustituida_por(_cor[0], _cor)), (_v2, CO.sustituida_por(_cor[0], _cor)))
chk("⚠️ HOR-14 (D10) · la que uno se aprueba a sí mismo queda señalada", CO.propia({"User": "ofia", "ReviewedBy": "OFIA"}) and not CO.propia({"User": "ana", "ReviewedBy": "ofia"}) and not CO.propia({})
    and AU.propia({"User": "ofia", "ResolvedBy": "ofia", "Status": "approved"}) and not AU.propia({"User": "ana", "ResolvedBy": "(automatic)", "Status": "approved"}))
_li = {"User": "ofia", "ResolvedBy": "ofia", "Status": "approved", "Type": AU.VACACIONES, "From": D(0), "To": D(0), "Days": 1}
chk("…en la lista de ausencias", "approved by themselves" in AUU._linea(_li) and "approved by themselves" not in AUU._linea({**_li, "User": "ana"}), AUU._linea(_li))
L[LA].pon(CO.SHEET, CO.HEADERS, {
    "ID": "COR-0009", "Group": "empA", "User": "ofia", "Name": "Ofi A", "Type": "general", "Field": "Clock In", "OldValue": f"{D(0)} 09:00:00",
    "NewValue": f"{D(0)} 07:00:00", "Status": "approved", "ReviewedBy": "ofia", "Created": f"{D(0)} 10:00:00"})
ficha("ofia", D(0))
at = pant(_GP, _nom_gen=True)
cont(at, "date_input", "nom_desde_").set_value(D(0))
cont(at, "date_input", "nom_hasta_").set_value(D(6)).run()
chk("…y antes de pagarlas, en la nómina", "approved by themselves: Ofi A" in textos(at), textos(at)[:900])

_SY = ZoneInfo("Australia/Sydney")


def _noche(a, b):
    return round(sum(x for _d, x in TC._segmentos_dia(a, datetime.fromisoformat(b), _SY)), 4)


_no3 = (_noche("2026-04-04 22:00:00", "2026-04-05 06:00:00"), _noche("2026-10-03 22:00:00", "2026-10-04 06:00:00"), _noche("2026-07-03 22:00:00", "2026-07-04 06:00:00"))
chk("⚠️ HOR-12 · la noche del cambio de hora: de 22:00 a 06:00 son 9 h en abril y 7 en octubre; una normal, 8", _no3 == (9, 7, 8), _no3)

mundo()
ficha("ana", D(0), a="07:00", b=f"{D(3).isoformat()} 07:00:00", pid="PRJ-0001", tipo="proyecto")
ok, m = TC.recortar_jornada("empA", "ana", "Ana", f"{D(0)} 07:00:00", f"{D(3)} 07:00:00", f"{D(0)} 15:00:00")
chk("⚠️ HOR-13 · «Fix it» recorta también una entrada de obra VIEJA (Type = proyecto)", ok and [x["Clock Out"] for x in hoja("Sheet1")] == [f"{D(0)} 15:00:00"] * 2, (m, [x["Clock Out"] for x in hoja("Sheet1")]))

# ═══════════════════ E · una vez por pasada, y el asistente ═══════════════════
print("\n== E · GAS-19 COB-17 IAS-07 ==")
mundo()
L[LA].pon("Invoices", I.FACTURAS_HEADERS, *[
    {"ID": f"FAC-{i:04d}", "Group": "empA", "Number": f"{i:04d}", "Date": (HOY - timedelta(days=60)).isoformat(), "ExpiryDate": (HOY - timedelta(days=40)).isoformat(),
     "Total": "110", "Collected": "0", "Subtotal": "100", "Status": "issued", "LinesJSON": json.dumps([{"concepto": "x", "importe": 100, "proyecto_id": f"PRJ-{i:04d}"}])}
    for i in range(1, 9)])
for i in range(2, 9):
    obra(f"PRJ-{i:04d}", Progress="50", FixedProfit="500")
    ficha("ana", D(i), pid=f"PRJ-{i:04d}")
_cuenta = {"facturas": 0, "fichaje": 0}
_o1, _o2 = I.lineas_de, P._fichaje_records


def _cta(que, f):
    def g(*a, **k):
        _cuenta[que] += 1
        return f(*a, **k)
    return g


_solo = {str(p["ID"]): I.por_certificar(str(p["ID"]), "empA", p) for p in P.list_projects("empA")}
I.lineas_de, P._fichaje_records = _cta("facturas", _o1), _cta("fichaje", _o2)
_todas = I.dinero_por_proyecto("empA")
I.lineas_de, P._fichaje_records = _o1, _o2
chk("⚠️ COB-17/GAS-19 · con 8 obras, las facturas y el fichaje se recorren UNA vez, no una por obra", _cuenta["facturas"] == 8 and _cuenta["fichaje"] <= 1 and len(_todas) >= 7, (_cuenta, len(_todas)))
chk("…y las cifras son las mismas que de una en una", all(_todas[k] == _solo[k] for k in _todas), (_todas, _solo))
with pasada.una():
    pasada.memo("x", lambda: 1)
    with pasada.una():
        _dentro = pasada.memo("x", lambda: 2)
chk("la pasada no sobrevive a su bloque", _dentro == 1 and pasada.memo("x", lambda: 3) == 3)
_fin = CT._dinero({}, {"usuario": "ofia", "grupo": "empA", "nombre": "Ofi A", "rol": "administrator", "acciones": []})
_bt = _fin.get("balances_today_all_invoices") or {}
chk("⚠️ IAS-07 · «¿cuánto nos deben?»: el asistente recibe el saldo a HOY, no el de este mes", _bt.get("overdue") == 880 and _bt.get("to_collect") == 880 and "overdue" not in _fin.get("profit_and_loss", {}),
    (list(_fin)[:5], _bt))

mundo()
for _k in range(3):
    ficha("ana", D(-7 * _k))
    PR.generar("empA", D(-7 * _k), D(-7 * _k + 6))
_veces = [0]
_ocr = TC._cached_records


def _cr():
    _veces[0] += 1
    return _ocr()


TC._cached_records = _cr
_hs = PR.horas_sin_pagar("empA")
TC._cached_records = _ocr
chk("⚠️ GAS-19 · abrir Payroll con 3 periodos lee el fichaje UNA vez, no dos por periodo (con un año, 21 s por toque)", len(PR.list_nominas("empA")) == 3 and _hs == [] and _veces[0] == 1, (_veces, _hs))

# HOR-07 · de noche: entró a las 20:00 y son las 03:00; las 06:00 aún no han llegado (y son solo 10 h)
mundo()
ficha("ana", D(1), a="20:00", b=None)
_now0, TC._now = TC._now, lambda: f"{D(2)} 03:00:00"
_c3 = TC.cerrar_olvidada("empA", "ana", "Ana", datetime.combine(D(2), datetime.min.time()).replace(hour=6))
TC._now = _now0
chk("HOR-07 · ni se cierra a una hora que aún no ha llegado", not _c3[0] and "hasn't come yet" in str(_c3[1]), _c3)

print()
if fallos:
    print("FALLOS: " + " · ".join(fallos) + "  (%d comprobaciones)" % n)
    sys.exit(1)
print("TODO OK  (%d comprobaciones)" % n)
