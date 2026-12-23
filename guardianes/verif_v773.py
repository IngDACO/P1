# -*- coding: utf-8 -*-
"""v773 · 5ª de la auditoría del 22/12/2026: el dinero que entra (certificaciones, facturas, cotizaciones, clientes) y Xero.

COB-01/04/06–16, INI-03, XER-01–08 y XER-11–13. Las altas son las de la app (`crear`, `aceptar…`, `crear_reclamacion`), en libros en
memoria (mundo_falso.py); Xero, simulado en `xero._http`: contesta lo que contestaría, y lo que se le manda queda apuntado."""
import csv
import io
import json
import os
import re
import sys
from datetime import date, timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import streamlit as st                                                        # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MAESTRO, MUNDO, limpia_caches, monta, soy         # noqa: E402
from tablas_prueba import Tablas                                              # noqa: E402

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
    return " ".join(str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k))


def pdf(b):
    from pypdf import PdfReader
    return re.sub(r"\s+", " ", " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages))


_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
from core import (catalogo as CAT, claim_pdf, claims as CL, clientes as C, contable, finance as F, invoice_pdf, invoices as I,   # noqa: E402
                  jobs as J, operaciones_ui as OU, projects as P, quote_from_plan as QP, quote_pdf, quotes as Q, xero as X)

L = monta()
soy("ofia")
MUNDO.sano()
_g = L[MAESTRO].h["Groups"]


def empresa(**k):
    f = next(x for x in _g.filas if x[_g.cab.index("Group")] == "empA")
    for c, v in k.items():
        if c not in _g.cab:
            _g.cab.append(c)
        while len(f) < len(_g.cab):
            f.append("")
        f[_g.cab.index(c)] = str(v)
    limpia_caches()


empresa(LegalName="Copex Lifts Pty Ltd", ABN="11222333444", BankBSB="062-000", BankAccountNumber="12345678", DefaultTax="10", PaymentTermsDays="14")


def linea(concepto, costo, precio, cant=1.0):
    return {"catalogo_id": "", "tipo": "product", "concepto": concepto, "descripcion": "", "unidad": "unit", "cantidad": cant, "horas": 0.0,
            "costo_unit": costo, "costo_total": costo, "margen_pct": 0.0, "precio_total": precio, "costo_unit_x": costo, "horas_unit": 0.0,
            "ganancia_unit": precio - costo, "tarifa_venta": 0.0}


def cliente(nombre):
    ok, cid = C.create_cliente("empA", nombre, creado_por="ofia")
    assert ok, cid
    limpia_caches()
    return cid


def obra(precio=100000.0, avance=0, tax=10.0, cli=None, nombre="Tower", costo=None):
    """La cotización enviada, aceptada y convertida en obra por los caminos de la app. → (pid, cid)"""
    cid = cli or cliente(f"{nombre} Client")
    nom = C.get_cliente(cid)["Name"]
    ok, cot = Q.crear("empA", cid, nom, [linea("Lift", costo or precio * 0.6, precio)], impuesto_pct=tax, creado_por="ofia")
    assert ok, cot
    assert Q.set_estado(cot, Q.ENVIADA)[0] and Q.set_estado(cot, Q.ACEPTADA)[0]
    ok, pid = Q.aceptar_y_crear_proyecto(cot, nombre=nombre, ns=4)
    assert ok, pid
    al(pid, avance)
    return pid, cid


def al(pid, avance, **k):
    """Pone la obra a ese avance (en la hoja, como lo dejaría el campo)."""
    h = L[LA].h["Projects"]
    f = next(x for x in h.filas if x[0] == pid)
    for c, v in dict({"Progress": avance, "Status": "Completed" if avance >= 100 else "In progress"}, **k).items():
        f[P.PROJECTS_HEADERS.index(c)] = str(v)
    limpia_caches()


def hoja(nombre):
    return L[LA].h[nombre].dicts() if nombre in L[LA].h else []


def facturas(pid=None):
    limpia_caches()
    return [f for f in I.list_facturas("empA") if pid is None or f in I.facturas_de_proyecto("empA", pid)]


def total_facturado(pid):
    limpia_caches()
    return round(I.facturado_por_proyecto("empA").get(pid, 0.0), 2)


# ═══════════════════ A · la certificación ═══════════════════
print("\n== A · COB-01/06/09/10/15 · la certificación ==")
pid, cid = obra(avance=50)
ok, m = CL.crear_reclamacion(pid, "empA", creado_por="ofia")
r1 = CL.reclamaciones(pid)[-1]
f1 = facturas(pid)[0]
_doc = lambda r, f, **k: pdf(claim_pdf.generate_claim_pdf(dict(r, _menos_deposito=k.get("dep", 0), _factura=dict(f)), CL.variaciones(pid),      # noqa: E731
                                                          C.get_cliente(cid), "empA", P.get_project(pid), CL.retenido(pid)))
_t = _doc(r1, f1)
_tf = pdf(invoice_pdf.generate_invoice_pdf(f1, C.get_cliente(cid), "empA"))
chk("⚠️ COB-01 · la certificación pide lo MISMO que su factura: $52,250.00, con el impuesto", ok and "TOTAL PAYABLE (tax included) $52,250.00" in _t
    and "Tax (10%) $4,750.00" in _t and "$47,500.00" in _t and "Balance due $52,250.00" in _tf, _t[-700:])
chk("⚠️ …y con la referencia de su factura", "Reference " + f1["Number"] in _t and "CLM-" not in _t and "Tax invoice no. " + f1["Number"] in _t, _t[-300:])
I.registrar_cobro(f1["ID"], 2250)
_f1 = facturas(pid)[0]
_t = _doc(r1, _f1)
chk("cobrada una parte, pide lo que falta", "Paid -$2,250.00" in _t and "TOTAL PAYABLE (tax included) $50,000.00" in _t and "How to pay" in _t, _t[-500:])
I.registrar_cobro(f1["ID"], 50000)
chk("⚠️ cobrada entera, ya no dice «How to pay»", "How to pay" not in _doc(r1, facturas(pid)[0]))
chk("una de antes, sin factura, dice que es sin impuesto", "NET AMOUNT PAYABLE (before tax) $47,500.00" in _doc(r1, {}))
_t = _doc(dict(r1, Type=CL.LIBERACION, ThisClaim="2500"), f1)
chk("la liberación, igual: el total de su factura", "TOTAL PAYABLE (tax included)" in _t and "Reference " + f1["Number"] in _t, _t[-400:])

chk("⚠️ COB-06 (D6) · la retención se propone al 5 %", CL.retencion_pct("empA", "PRJ-9999") == 5.0 and float(r1["RetentionPct"]) == 5)
_visto = []
_og = claim_pdf.generate_claim_pdf
claim_pdf.generate_claim_pdf = lambda rec, *a, **k: (_visto.append(rec), _og(rec, *a, **k))[1]
_atp = AppTest.from_string("import streamlit as st\nfrom core import claims_ui as U, projects as P\nU.render(st.session_state['pid'], 'empA', P.get_project(st.session_state['pid']))",
                           default_timeout=120)
_atp.session_state["auth"], _atp.session_state["pid"] = dict(_AUTH), pid
_atp.run()
claim_pdf.generate_claim_pdf = _og
chk("⚠️ …y la pantalla le pasa SU factura al papel", _visto and _visto[-1]["_factura"].get("Number") == f1["Number"], ([e.value for e in _atp.exception], _visto[-1:]))
p2, _c2 = obra(nombre="NoRet", avance=50)
ok, m = CL.crear_reclamacion(p2, "empA", ret_pct=0)
r2 = CL.reclamaciones(p2)[-1]
chk("⚠️ …y se cambia en cada una: al 0 % se facturan los $50,000", ok and float(r2["Retention"]) == 0 and total_facturado(p2) == 50000
    and not any("retention" in str(ln["concepto"]).lower() for ln in I.lineas_de(facturas(p2)[0])), (m, r2, total_facturado(p2)))
al(p2, 80)
chk("⚠️ la siguiente empieza con la de la anterior (es del contrato), no vuelve al 5 %", CL.calcular(p2, "empA")["retencion_pct"] == 0
    and CL.calcular(p2, "empA", ret_pct=10)["retencion"] == 3000, CL.calcular(p2, "empA"))
_GC = """
import streamlit as st
from core import claims_ui as U, projects as P, flash
flash.mostrar()
U.render(st.session_state["pid"], "empA", P.get_project(st.session_state["pid"]), editable=True)
"""


def pant(guion, **k):
    limpia_caches()
    at = AppTest.from_string(guion, default_timeout=120)
    at.session_state["auth"] = dict(_AUTH)
    for a, v in k.items():
        at.session_state[a] = v
    return at.run()


def ctl(at, tipo, pref):
    return next((c for c in getattr(at, tipo) if str(c.key).startswith(pref)), None)


at = pant(_GC, pid=p2)
_c = ctl(at, "number_input", "clm_retpct_")
chk("⚠️ hay una caja «Retention (%)», con la propuesta puesta", _c is not None and _c.value == 0 and not at.exception, [e.value for e in at.exception])
_c.set_value(10.0).run()
chk("…y el neto se ve con ella", "retention \\$3,000.00 (10.0%) = **net \\$27,000.00**" in textos(at), textos(at)[:1500])
next(b for b in at.button if "Issue claim" in str(b.label)).click().run()
chk("…y se emite con ella", float(CL.reclamaciones(p2)[-1]["Retention"]) == 3000 and len(CL.reclamaciones(p2)) == 2, CL.reclamaciones(p2)[-1])

# COB-09
p3, c3 = obra(nombre="Dep")
ok, fdep = I.create_factura("empA", c3, "Dep Client", [{"concepto": "Deposit 30% — Dep", "importe": 30000, "proyecto_id": p3}], 10)
al(p3, 50)
CL.crear_reclamacion(p3, "empA", ret_pct=0)
chk("con el depósito facturado, la certificación al 50 % recupera la mitad", total_facturado(p3) == 65000, total_facturado(p3))
at = pant("import streamlit as st\nfrom core import invoices_ui as U, flash\nflash.mostrar()\nU.render_facturas('empA')", _fac_open=fdep)
chk("⚠️ COB-09 · antes de anular ese depósito, se dice cuánto le descontaron ya", "already took \\$15,000.00 of the deposit off" in textos(at), textos(at)[-600:])
ok, m = I.anular(fdep)
al(p3, 100)
d3 = CL.calcular(p3, "empA")
ok, m = CL.crear_reclamacion(p3, "empA", ret_pct=0)
chk("⚠️ COB-09 · anulado, la certificación siguiente lo devuelve: se facturan los $100,000 enteros", d3["menos_deposito"] == -15000 and ok
    and total_facturado(p3) == 100000 and any("added back" in ln["concepto"] for ln in I.lineas_de(facturas(p3)[-1])), (d3["menos_deposito"], m, total_facturado(p3)))
chk("…una sola vez", CL.calcular(p3, "empA")["menos_deposito"] == 0 and CL.calcular(p3, "empA")["neto"] == 0, CL.calcular(p3, "empA"))
p3b, c3b = obra(nombre="DepTarde")
ok, fd2 = I.create_factura("empA", c3b, "DepTarde Client", [{"concepto": "Deposit 30% — DepTarde", "importe": 30000, "proyecto_id": p3b}], 10)
al(p3b, 100)
CL.crear_reclamacion(p3b, "empA", ret_pct=0)
I.anular(fd2)
limpia_caches()
ok, m = CL.crear_reclamacion(p3b, "empA", ret_pct=0)
chk("⚠️ también si ya no queda trabajo por certificar", ok and total_facturado(p3b) == 100000, (m, total_facturado(p3b)))
_t = pdf(claim_pdf.generate_claim_pdf(dict(CL.reclamaciones(p3b)[-1], _menos_deposito=-30000, _factura=dict(facturas(p3b)[-1])), [], {}, "empA", {}, {}))
chk("…y su papel lo dice", "added back $30,000.00" in _t, _t[-400:])
chk("con todo certificado y sin depósito perdido, no hay nada que emitir", CL.crear_reclamacion(p3b, "empA")[0] is False)

# COB-10
p4, c4 = obra(nombre="Extra")
CL.crear_variacion(p4, "empA", "Extra door <Level 3> & frame", 10000, creado_por="ofia")
CL.decidir_variacion(CL.variaciones(p4)[0]["ID"], True, "ofia", "empA")
v1 = next(c for c in hoja("Quotes") if c["ProjectID"] == p4)
ok, v2 = Q.nueva_version(v1["ID"])
Q.guardar_lineas(v2, [linea("Lift + door", 66000, 110000)])
Q.set_estado(v2, Q.ENVIADA)
ok, m = Q.set_estado(v2, Q.ACEPTADA)
chk("⚠️ COB-10 · con un extra aprobado, aceptar la v2 pregunta antes de escribir nada", not ok and "already includes the 1 approved" in m
    and Q.get_cotizacion(v2)["Status"] == Q.ENVIADA, m)
_GQ = "import streamlit as st\nfrom core import quotes_ui as U, flash\nflash.mostrar()\nU.render_cotizaciones('empA')"
at = pant(_GQ, _cot_open=v2)
ctl(at, "button", "cot_ok_").click().run()
_tx = textos(at)
chk("⚠️ la pantalla pregunta, con los dos precios", "Does this version already include the approved variations" in _tx and "Extra door" in _tx
    and "110,000.00" in str(ctl(at, "button", "cot_ext_si_").label) and "120,000.00" in str(ctl(at, "button", "cot_ext_no_").label),
    ([b.label for b in at.button], _tx[-500:]))
ctl(at, "button", "cot_ext_si_").click().run()
limpia_caches()
chk("⚠️ «Yes» · el contrato es $110,000, no $120,000", F.project_revenue(p4, "empA")["ingreso"] == 110000 and CL.calcular(p4, "empA")["valor"] == 110000
    and CL.variaciones(p4)[0]["Status"] == CL.INCLUIDA, (F.project_revenue(p4, "empA")["ingreso"], CL.variaciones(p4)))
at = pant(_GC, pid=p4)
chk("⚠️ COB-15 · la descripción de la variación se ve entera, como texto", "\\<Level 3" in textos(at) and "& frame" in textos(at), textos(at)[-600:])
ctl(at, "button", "clm_enq_").click().run()
limpia_caches()
chk("…y se puede deshacer desde la obra", F.project_revenue(p4, "empA")["ingreso"] == 120000 and "adds to the price again" in textos(at), textos(at)[:300])
p5, c5 = obra(nombre="Extra2")
CL.crear_variacion(p5, "empA", "Extra", 10000)
CL.decidir_variacion(CL.variaciones(p5)[0]["ID"], True, "ofia", "empA")
_v1 = next(c for c in hoja("Quotes") if c["ProjectID"] == p5)
_, v2b = Q.nueva_version(_v1["ID"])
Q.guardar_lineas(v2b, [linea("Lift", 60000, 105000)])
Q.set_estado(v2b, Q.ENVIADA)
at = pant(_GQ, _cot_open=v2b)
ctl(at, "button", "cot_ok_").click().run()
ctl(at, "button", "cot_ext_no_").click().run()              # por la pantalla: la rotura que guarda «Yes» con «No» pasaba por el motor
m = textos(at)
limpia_caches()
chk("«No» · se suman, y el mensaje dice el contrato que queda", F.project_revenue(p5, "empA")["ingreso"] == 115000 and "$115,000.00" in m, m)
al(p5, 10)
CL.crear_reclamacion(p5, "empA")
_r5 = CL.reclamaciones(p5)[-1]
CL.en_la_cotizacion(p5, True)
limpia_caches()
chk("…y solo toca las de ESA obra", CL.variaciones(p4)[0]["Status"] == CL.APROBADA and CL.variaciones(p5)[0]["Status"] == CL.INCLUIDA, CL.variaciones(p4))
chk("el PDF de una certificación de ANTES sigue detallando la variación que entonces contaba", "Variation 1 — Extra" in
    pdf(claim_pdf.generate_claim_pdf(dict(_r5, _factura={}), CL.variaciones(p5), {}, "empA", {}, {})))

# ═══════════════════ B · lo que se puede facturar ═══════════════════
print("\n== B · COB-04 INI-03 · la retención no está «lista para facturar» ==")
p6, c6 = obra(nombre="Ret", avance=50)
CL.crear_reclamacion(p6, "empA")
limpia_caches()
_pc, _bd = I.por_certificar(p6, "empA"), I.barra_dinero(p6, "empA")
chk("⚠️ certificada al 50 %, nada listo: los $2,500 son retención", _pc["certificable"] == 0 and _pc["retenido"] == 2500 and _bd["certificable"] == 0
    and _bd["retenido"] == 2500 and _pc["adelanto"] == 50000, (_pc, _bd))
al(p6, 100)
CL.crear_reclamacion(p6, "empA")
limpia_caches()
_pc, _bd = I.por_certificar(p6, "empA"), I.barra_dinero(p6, "empA")
chk("⚠️ certificada entera: tampoco (era «Ready to invoice $5,000»), y la barra lo dice", _pc["certificable"] == 0 and _bd["caso"] == "retenido" and _bd["retenido"] == 5000, (_pc, _bd))
chk("en el Resumen va aparte, ni como hecho ni como por ganar", p6 not in [x[0] for x in F.sin_facturar_ids("empA")] and p6 not in [x[0] for x in F.contrato_sin_ganar_ids("empA")]
    and (p6, 5000.0) in [(x[0], x[2]) for x in F.retenido_ids("empA")], F.retenido_ids("empA"))
_GF = """
import streamlit as st
from core import invoices_ui as U, flash
flash.mostrar()
U.render_facturas("empA")
"""


def nueva_factura(cli_nombre, pid_=None, **k):
    return pant(_GF, _fac_nueva=True, fac_cli=cli_nombre, **({"_fac_prj_pending": pid_} if pid_ else {}), **k)


def tabla_fac(at):
    d = next(x for x in at.dataframe if str(x.key).startswith("fac_lineas"))
    return d.value


at = nueva_factura("Ret Client", p6)
chk("⚠️ «New invoice» no la ofrece: dice que se libera en la obra", "is retention the client holds" in textos(at) and float(tabla_fac(at)["Importe"].sum()) == 0, (textos(at)[:900], tabla_fac(at)))
ok, m = CL.crear_liberacion(p6, "empA")
chk("liberada, se factura una vez: $100,000 del contrato de $100,000", ok and total_facturado(p6) == 100000, (m, total_facturado(p6)))
p7, c7 = obra(nombre="RetMal", avance=100)
CL.crear_reclamacion(p7, "empA")
I.create_factura("empA", c7, "RetMal Client", [{"concepto": "Works", "importe": 5000, "proyecto_id": p7}], 10)
limpia_caches()
at = pant(_GC, pid=p7)
chk("⚠️ si alguien ya la facturó aparte, liberarla avisa de que se cobra dos veces", "releasing it charges it twice" in textos(at) and "105,000.00" in textos(at).replace("\\", ""), textos(at)[-900:])
chk("sin nada de más, no avisa", CL.aviso_liberacion(p6, "empA", 0) == "")

for i, (av, est) in enumerate(((40, "In progress"), (100, "Completed"), (60, "On hold")), 1):
    p_, _ = obra(nombre=f"IN{i}", avance=av)
    al(p_, av, Status=est, ManualStatus="On hold" if est == "On hold" else "")
limpia_caches()
_sf = F.sin_facturar_ids("empA")
_it = {x["slug"]: x for x in OU.dinero("empA", [{"pid": p_["ID"]} for p_ in P.list_projects("empA") if p_["Status"] == "In progress"])}["facturar"]
chk("⚠️ INI-03 · «Work to bill» del Home suma lo mismo que la lista a la que lleva (terminadas y en pausa incluidas)", len(_sf) >= 3
    and _it["valor"].replace("\\", "") == "${:,.0f}".format(sum(x[2] for x in _sf)) and str(len(_sf)) in _it["pie"], (_it["valor"], _it["pie"], _sf))

# ═══════════════════ C · la factura ═══════════════════
print("\n== C · COB-07/08/11/12/13/14/16 · facturas, plazo y exporte ==")
p8, c8 = obra(nombre="Export", precio=1000, tax=0, avance=100)
at = nueva_factura("Export Client", p8)
_imp = next(x for x in at.number_input if str(x.key).startswith("fac_imp"))
chk("⚠️ COB-07 · la factura de una obra cotizada al 0 % nace al 0 %, no al 10 de la empresa", _imp.value == 0 and "Total **\\$1,000.00**" in textos(at), (_imp.value, textos(at)[-600:]))
_imp.set_value(10.0).run()
chk("…y cambiarlo avisa", "accepted this quote with 0% tax and this invoice uses 10%" in textos(at), textos(at)[-500:])
at = nueva_factura("Tower Client")
at.run()
T = Tablas(at)
_kl = next(str(x.key) for x in at.dataframe if str(x.key).startswith("fac_lineas"))
T.teclea(_kl, 0, "Importe", 250.0)
T.teclea(_kl, 0, "Concepto", None)
_n0 = len(facturas())
next(b for b in at.button if b.key == "fac_emit").click().run()
chk("⚠️ COB-08 · una línea sin concepto no se emite (salía «None»)", len(facturas()) == _n0 and "Say what each line is for" in textos(at), (len(facturas()), _n0, textos(at)[-300:]))
T.teclea(_kl, 0, "Concepto", "Works")
next(b for b in at.button if b.key == "fac_emit").click().run()
chk("…con él, sí", len(facturas()) == _n0 + 1 and I.lineas_de(facturas()[-1])[0]["concepto"] == "Works", textos(at)[-300:])

ok, fx = I.create_factura("empA", c8, "Export Client", [{"concepto": "a", "importe": 33.333}] * 3, 7.5)
f_ = I.get_factura(fx)
_t = pdf(invoice_pdf.generate_invoice_pdf(f_, {}, "empA"))
chk("⚠️ COB-14 · las líneas suman el subtotal que se lee (33.33 × 3 = 99.99)", float(f_["Subtotal"]) == 99.99 and [ln["importe"] for ln in I.lineas_de(f_)] == [33.33] * 3
    and "Subtotal $99.99" in _t, (f_["Subtotal"], _t[-300:]))
chk("⚠️ …el 7,5 % se escribe 7.5 %, no «8%»", "Tax (7.5%)" in _t and "Tax (8%)" not in _t, _t[-200:])
_t = pdf(invoice_pdf.generate_invoice_pdf(f1, {}, "empA"))
chk("⚠️ …y lo que resta lleva el signo delante: «-$2,500.00»", "-$2,500.00" in _t and "$-" not in _t, _t[-500:])
at = pant(_GF, _fac_open=fx)
chk("la ficha dice 7.5 %", "Tax (7.5%)" in textos(at), textos(at)[:600])

ok, fo = I.create_factura("empA", c8, "Export Client", [{"concepto": "x", "importe": 1000}], 0)
I.registrar_cobro(fo, 600)
ok, m = I.registrar_cobro(fo, 1000)
chk("⚠️ COB-13 · un cobro mayor que el saldo dice cuánto apuntó y cuánto no", ok and "400.00" in m and "600.00" in m and "not recorded" in m
    and float(I.get_factura(fo)["Collected"]) == 1000, m)
ok, fo2 = I.create_factura("empA", c8, "Export Client", [{"concepto": "x", "importe": 1000}], 0)
chk("uno normal, como siempre", I.registrar_cobro(fo2, 400)[1] == "Payment recorded.")

empresa(PaymentTermsDays="0")
p9, c9 = obra(nombre="Terms", avance=20)
CL.crear_reclamacion(p9, "empA")
_f9 = facturas(p9)[0]
chk("⚠️ COB-12 · «0 days» es al recibir: vence el día que se emite, no a los 14", contable.identidad("empA")["plazo"] == 0 and _f9["ExpiryDate"] == _f9["Date"], (_f9["Date"], _f9["ExpiryDate"]))
at = nueva_factura("Tower Client")
_ven = next(x for x in at.date_input if x.key == "fac_venc").value
chk("…también en «New invoice»", _ven == next(x for x in at.date_input if x.key == "fac_fecha").value, _ven)
empresa(PaymentTermsDays="")
chk("sin poner ninguno, 14", contable.plazo_pago("empA") == 14 and contable.dias_plazo(None) == 14 and contable.dias_plazo("30") == 30)
empresa(PaymentTermsDays="14")

_hi = L[LA].h["Invoices"]
_fila = next(x for x in _hi.filas if x[0] == fo2)
_fila[I.FACTURAS_HEADERS.index("Date")] = "31/02/2026"
from core import expenses                                                     # noqa: E402
L[LA].pon("Expenses", expenses.HEADERS, *[{"ID": "GST-1", "Group": "empA", "ProjectID": p8, "Date": "32/13/2026", "Category": "Materials", "Amount": "110",
                                           "Supplier": "S", "Description": "bolts"}])
limpia_caches()
_cv = contable.csv_ventas("empA", "xero", None, None)
chk("⚠️ COB-11 · la factura con una fecha imposible no entra, y se dice (en cualquier periodo)", any("31/02/2026" in a and "NOT in the file" in a for a in _cv["avisos"])
    and any("31/02/2026" in a for a in contable.csv_ventas("empA", "xero", date(2020, 1, 1), date(2020, 1, 2))["avisos"]) and "31/02/2026" not in _cv["csv"], _cv["avisos"][:6])
chk("⚠️ …y un impuesto que no es el 10 %, también", any("its tax is 7.5%" in a for a in _cv["avisos"]) and not any("7.5%" in a for a in contable.csv_ventas("empA", "myob")["avisos"]), _cv["avisos"])
_cc = contable.csv_compras("empA", "xero", None, None)
chk("⚠️ …y un gasto con la fecha ilegible", any("GST-1" in a and "32/13/2026" in a for a in _cc["avisos"]), _cc["avisos"])
_fila[I.FACTURAS_HEADERS.index("Date")] = date.today().isoformat()

L[LA].h["Quotes"].append_row([str({"ID": "COT-0900", "Group": "empB", "Number": "0900", "Status": "borrador"}.get(h, "")) for h in Q.HEADERS])
limpia_caches()
_mx = max(int(c["Number"]) for c in hoja("Quotes") if c["Group"] == "empA")
ok, cx = Q.crear("empA", c8, "Export Client", [linea("x", 1, 2)])
chk("⚠️ COB-16 · el número de cotización sigue la serie de SU empresa; el ID es único en el libro", int(Q.get_cotizacion(cx)["Number"]) == _mx + 1
    and cx == "COT-0901", (cx, Q.get_cotizacion(cx)["Number"], _mx))

# ═══════════════════ D · cotizaciones y clientes ═══════════════════
print("\n== D · XER-02/06/07/11/12/13 · cotizaciones y clientes ==")
from core import catalogo_ui, clientes_ui, home_ui, invoices_ui, jobs_ui, quotes_ui       # noqa: E402,F401
_pu = CAT.crear("empA", "Landing door set", CAT.PRODUCTO, costo_unit=100, qty_rule=QP.POR_PARADA)
_mo = CAT.crear("empA", "Mobilisation", CAT.PRODUCTO, costo_unit=50, qty_rule=QP.FIJA)
limpia_caches()
_r = QP.proponer({"ns": 0, "modelo": "3300"}, CAT.list_items("empA"), 20)
_lp = QP.limpiar(_r["lineas"])
_GN = """
import streamlit as st
from core import quotes_ui as U, flash
flash.mostrar()
U.render_cotizaciones("empA")
"""


def alta(lineas, **k):
    return pant(_GN, _cot_nueva=True, new_lineas=[dict(x) for x in lineas], cot_new_cli="Tower Client", **k)


at = alta(_lp)
T = Tablas(at)
at.run()
_tab = lambda: next(x for x in at.dataframe if str(x.key).startswith("new_ed_"))                                                       # noqa: E731
chk("⚠️ XER-02 · la línea que el plano no puede contar se QUEDA en la tabla, con 0, y se dice qué falta", len(_lp) == 2
    and list(_tab().value["Cant."]) == [0.0, 1.0] and "Set the quantity of: Landing door set" in textos(at), (_tab().value, textos(at)[-300:]))
_nq = len(hoja("Quotes"))
ctl(at, "button", "cot_new_save").click().run()
chk("⚠️ …y así no se crea la cotización", len(hoja("Quotes")) == _nq and "Set the quantity of" in textos(at), textos(at)[-300:])
T.teclea(str(_tab().key), 0, "Cant.", 10.0)
at.run()
chk("⚠️ al teclear las 10, gana el margen de la empresa por unidad (no sale a precio de costo)", list(_tab().value["Cant."]) == [10.0, 1.0]
    and float(_tab().value["Ganancia $"].iloc[0]) == 200.0, _tab().value)
T.teclea(str(_tab().key), 1, "Cant.", None)
at.run()
chk("⚠️ vaciar una celda de cantidad no quita la línea en silencio", len(_tab().value) == 2 and "Set the quantity of: Mobilisation" in textos(at), (_tab().value, textos(at)[-200:]))
T.teclea(str(_tab().key), 1, "Quitar", True)
at.run()
ctl(at, "button", "cot_new_save").click().run()
_qn = hoja("Quotes")[-1]
chk("con «Remove» se va, y se crea", len(hoja("Quotes")) == _nq + 1 and [l_["concepto"] for l_ in json.loads(_qn["LinesJSON"])] == ["Landing door set"]
    and float(_qn["Subtotal"]) == 1200, (_qn, textos(at)[-300:]))
_l0 = dict(_lp[0])
chk("el motor tampoco: ni guardar ni enviar con una línea sin cantidad", Q.guardar_lineas(_qn["ID"], [_l0, _lp[1]])[0] is False
    and Q.crear("empA", cid, "Tower Client", [_l0, _lp[1]])[0] is False)
_fq = next(x for x in L[LA].h["Quotes"].filas if x[0] == _qn["ID"])
_fq[Q.HEADERS.index("LinesJSON")] = json.dumps([_l0, _lp[1]])
limpia_caches()
ok, m = Q.set_estado(_qn["ID"], Q.ENVIADA)
chk("⚠️ …ni enviarla si ya venía así", not ok and "Set the quantity of: Landing door set" in m, m)

# XER-13
_nota = "1. Payment 30 days\n2. Excludes <scaffolding>\n\n3. Access 7am"


def renglones(b):
    from pypdf import PdfReader
    return [x.strip() for x in "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages).splitlines()]


for _que, _b in (("cotización", quote_pdf.generate_quote_pdf(dict(_qn, Note=_nota), {}, "empA")), ("factura", invoice_pdf.generate_invoice_pdf(dict(f1, Note=_nota), {}, "empA")),
                 ("certificación", claim_pdf.generate_claim_pdf(dict(r1, Note=_nota, _factura={}), [], {}, "empA", {}, {}))):
    _rg = renglones(_b)
    chk("⚠️ XER-13 · la nota de la %s conserva sus renglones" % _que, any(x.endswith("1. Payment 30 days") for x in _rg) and "2. Excludes <scaffolding>" in _rg
        and "3. Access 7am" in _rg, [x for x in _rg if "Pay" in x or "Exc" in x or "Acc" in x])

# XER-06
cb = cliente("Beta")
_GCL = """
import streamlit as st
from core import clientes_ui as U
U._cotizaciones_del_cliente("empA", U.C.get_cliente(st.session_state["cid"]), st.session_state["cid"])
st.session_state["_foto"] = {k: st.session_state[k] for k in ("new_lineas", "new_plano", "_cot_borrador", "_cot_nueva", "cot_new_cli") if k in st.session_state}
"""
at = pant(_GCL, cid=cb, new_lineas=[linea("Door", 1, 2)], new_plano={"ns": 10, "modelo": "de Acme"}, _cot_borrador={"cot_new_imp": 5}, _cot_nueva=True)
ctl(at, "button", "cli_newcot_").click().run()
chk("⚠️ XER-06 · «New quote for this client» no arrastra las líneas ni el PLANO del alta a medias de otro", at.session_state["_foto"] == {"_cot_nueva": True, "cot_new_cli": "Beta"},
    at.session_state["_foto"])

# XER-11
_ab = {}
for _que, _mod, _id, _alta in (("factura", "invoices_ui", fx, "_fac_nueva"), ("cotización", "quotes_ui", _qn["ID"], "_cot_nueva")):
    at = pant("import streamlit as st\nfrom core import %s as U\nif st.session_state.pop('_ya', None) is None:\n    st.session_state['_ya'] = 1\n    U.abrir(%r)\nU.%s('empA')"
              % (_mod, _id, "render_facturas" if _mod == "invoices_ui" else "render_cotizaciones"), **{_alta: True})
    _ab[_que] = " ".join(str(x.value) for x in at.markdown)
chk("⚠️ XER-11 · con un alta a medias, abrir una factura enseña ESA factura", "Invoice No. " + I.get_factura(fx)["Number"] in _ab["factura"] and "New invoice" not in _ab["factura"], _ab["factura"][:300])
chk("⚠️ …y una cotización, esa cotización", "Quote No. " + _qn["Number"] in _ab["cotización"] and "New quote" not in _ab["cotización"], _ab["cotización"][:300])
import ast                                                                    # noqa: E402
_sueltos = []
for _f in sorted(os.listdir(os.path.join(RAIZ, "core"))):
    if _f.endswith(".py") and _f not in ("invoices_ui.py", "quotes_ui.py"):
        for _n in ast.walk(ast.parse(fuente("core/" + _f))):
            if isinstance(_n, ast.Assign) and isinstance(_n.targets[0], ast.Subscript) and ast.unparse(_n.targets[0]) in (
                    "st.session_state['_fac_open']", "st.session_state['_cot_open']"):
                _sueltos.append((_f, _n.lineno))
chk("⚠️ nadie más abre una a mano (el alta a medias se pintaría delante)", _sueltos == [] and "def abrir(" in fuente("core/invoices_ui.py"), _sueltos)

# XER-07
ch = cliente("Harbour Lifts")
pa, _ = obra(nombre="Harbour one", cli=ch, avance=100)
_hp = L[LA].h["Projects"]
_col = P.PROJECTS_HEADERS.index
pb = "PRJ-0900"
_hp.append_row([str({"ID": pb, "Group": "empA", "Name": "Por nombre", "Client": "harbour lifts", "Status": "In progress"}.get(h, "")) for h in P.PROJECTS_HEADERS])
_hp.append_row([str({"ID": "JOB-0901", "Group": "empA", "Name": "Cages", "Client": "Harbour Lifts", "ClientID": ch, "Status": "To schedule", "Type": "cages"}.get(h, "")) for h in P.PROJECTS_HEADERS])
limpia_caches()
_ab7 = C.abierto("empA", ch)
chk("⚠️ XER-07 · antes de archivarlo, también cuenta su trabajo a medias", any("1 job(s) not finished" in x for x in _ab7), _ab7)
ok, cq = Q.crear("empA", ch, "Harbour Lifts", [linea("x", 1, 2)])
_de = lambda i: next(x for x in hoja("Projects") if x["ID"] == i)                                                                      # noqa: E731
MUNDO.no_escribe = {"Projects"}
ok, m = C.renombrar(ch, "Harbour Lifts Pty Ltd", "empA")
MUNDO.sano()
limpia_caches()
chk("⚠️ si sus obras no se pueden escribir, no se renombra nada (y se puede repetir)", not ok and C.get_cliente(ch)["Name"] == "Harbour Lifts" and _de(pa)["Client"] == "Harbour Lifts", m)
MUNDO.no_escribe = {"Quotes"}
ok, m = C.renombrar(ch, "Harbour Lifts Pty Ltd", "empA")
MUNDO.sano()
limpia_caches()
chk("⚠️ ni si fallan sus borradores", not ok and C.get_cliente(ch)["Name"] == "Harbour Lifts", m)
_e0 = len([x for x in MUNDO.escrito if x[0] == "Projects"])
ok, m = C.renombrar(ch, "Harbour Lifts Pty Ltd", "empA")
limpia_caches()
chk("⚠️ renombrado: sus obras, sus TRABAJOS y el borrador llevan el nombre nuevo, y la que casaba por el nombre queda enlazada", ok
    and {_de(i)["Client"] for i in (pa, pb, "JOB-0901")} == {"Harbour Lifts Pty Ltd"} and _de(pb)["ClientID"] == ch and Q.get_cotizacion(cq)["ClientName"] == "Harbour Lifts Pty Ltd"
    and "job(s)" in m, (m, _de(pa)["Client"], _de(pb)))
_e1 = len([x for x in MUNDO.escrito if x[0] == "Projects"]) - _e0
chk("…en una escritura (el fallo de antes ya las había dejado hechas) y sin tocar las de otros", _e1 <= 1 and _de(p8)["Client"] == "Export Client", _e1)

# XER-12
_co = next(c for c in hoja("Quotes") if c["ProjectID"] == pa)
_fc = next(x for x in L[LA].h["Quotes"].filas if x[0] == _co["ID"])
_fc[Q.HEADERS.index("ProjectID")] = ""
limpia_caches()
ok, pn = Q.aceptar_y_crear_proyecto(_co["ID"], nombre="Nacida", ns=4)
limpia_caches()
chk("⚠️ XER-12 · la obra nace con el nombre de HOY del cliente, no con el de la cotización", ok and _de(pn)["Client"] == "Harbour Lifts Pty Ltd" and _co["ClientName"] == "Harbour Lifts", (pn, _co["ClientName"]))
_fp = next(x for x in _hp.filas if x[0] == pa)
_fp[_col("Client")] = "Viejo SA"                                              # una obra de antes, con el texto viejo
C.set_activo(ch, False)
limpia_caches()
_GLI = """
import streamlit as st
from core import clientes_ui as U
_o = U._tabla_clientes
def _t(rows):
    st.session_state["_rows"] = [(r["disp"], r["ficha"], r["cid"], r["total"]) for r in rows]
    return _o(rows)
U._tabla_clientes = _t
U.%s("empA")
U._tabla_clientes = _o
""" % next(x for x in ("render_clientes", "render_contactos", "render") if hasattr(clientes_ui, x))
at = pant(_GLI)
_rw = at.session_state["_rows"] if "_rows" in at.session_state else []
chk("⚠️ XER-12 · la obra de un cliente archivado sale bajo SU ficha (era «Viejo SA · No record», y guardar ahí creaba otro cliente)",
    ("Viejo SA" not in [r[0] for r in _rw]) and any(r[0] == "Harbour Lifts Pty Ltd" and r[1] and r[2] == ch and r[3] >= 3 for r in _rw), ([e.value for e in at.exception], _rw))
C.set_activo(ch, True)
limpia_caches()

# ═══════════════════ E · Xero ═══════════════════
print("\n== E · XER-01/03/04/05/08 · Xero ==")
_cx = L[MAESTRO].pon("XeroConnections", X.HEADERS, {"Group": "empA", "TenantID": "TEN-DEMO", "TenantName": "Demo", "ShortCode": "!d", "ConnectionID": "c", "TokenEnc": "x",
                                                     "Status": X.CONECTADA, "ConnectedBy": "ofia"}, {"Group": "empB", "TenantID": "TEN-DEMO", "Status": X.CONECTADA, "TokenEnc": "x"})
XERO = {}                                    # {tenant: {InvoiceID: factura}}
MANDADO, _seq = [], [0]


class R:
    def __init__(self, js, status=200):
        self.status_code, self._js, self.headers = status, js, {}

    def json(self):
        return self._js


def xero_http(metodo, url, params=None, json=None, headers=None, **k):
    ten = (headers or {}).get("xero-tenant-id", "")
    fs = XERO.setdefault(ten, {})
    ruta = url.split("/api.xro/2.0")[-1]
    if metodo == "GET" and ruta == "/Invoices":
        p = params or {}
        ids = [x for x in p.get("IDs", "").split(",") if x]
        nums = [x for x in p.get("InvoiceNumbers", "").split(",") if x]
        return R({"Invoices": [dict(v) for i_, v in fs.items() if i_ in ids or v["InvoiceNumber"] in nums]})
    if metodo == "PUT" and ruta == "/Invoices":
        out = []
        for inv in json["Invoices"]:
            _seq[0] += 1
            xid = "XID-%d" % _seq[0]
            tot = round(sum(x["UnitAmount"] + x["TaxAmount"] for x in inv["LineItems"]), 2)
            cn = inv["Contact"]
            nom = cn.get("Name") or next((v["Contact"]["Name"] for v in fs.values() if v["Contact"]["ContactID"] == cn.get("ContactID")), "?")
            cid_ = cn.get("ContactID") or next((v["Contact"]["ContactID"] for v in fs.values() if v["Contact"]["Name"] == nom), "CON-" + nom)
            fs[xid] = {"InvoiceID": xid, "Type": "ACCREC", "Status": inv["Status"], "InvoiceNumber": inv["InvoiceNumber"], "Total": tot, "AmountPaid": 0, "AmountCredited": 0,
                       "AmountDue": tot, "Contact": {"ContactID": cid_, "Name": nom}}
            MANDADO.append(("factura", ten, inv["InvoiceNumber"], dict(cn)))
            out.append(dict(fs[xid]))
        return R({"Invoices": out})
    if metodo == "PUT" and ruta == "/Payments":
        out = []
        for pg in json["Payments"]:
            f_ = fs[pg["Invoice"]["InvoiceID"]]
            f_["AmountPaid"] = round(f_["AmountPaid"] + pg["Amount"], 2)
            f_["AmountDue"] = round(f_["AmountDue"] - pg["Amount"], 2)
            MANDADO.append(("pago", ten, f_["InvoiceNumber"], pg["Amount"]))
            out.append({"PaymentID": "P%d" % len(MANDADO)})
        return R({"Payments": out})
    return R({"TrackingCategories": []})


X._http = xero_http
X._token = lambda g, forzar=False: (True, {"access": "a", "tenant_id": X.estado(g)["tenant_id"], "short_code": ""})
X._espera_cupo = lambda *a, **k: 0
X.configuracion = lambda: {"ok": True, "faltan": [], "problemas": [], "redirect": "https://x/"}


def conecta(ten):
    _cx.filas[0][X.HEADERS.index("TenantID")] = ten
    X._estados_cached.clear()
    limpia_caches()


conecta("TEN-DEMO")
contable.guardar_claves("empA", {"xero_estado": X.APROBADA, "xero_cuenta_banco": {"id": "BANK-1", "codigo": "090", "nombre": "Bank", "tenant": "TEN-DEMO"}})
limpia_caches()
_vivo = lambda fid: XERO[X.estado("empA")["tenant_id"]].get(X.xid_de(I.get_factura(fid), "empA"), {})                                  # noqa: E731

cx1 = cliente("Bay Lifts")
fac = lambda imp, cli=None, nom="Bay Lifts": I.create_factura("empA", cli or cx1, nom, [{"concepto": "Works", "importe": imp}], 10)[1]   # noqa: E731
fa = fac(1000)
_na = I.get_factura(fa)["Number"]
XERO["TEN-DEMO"] = {"XID-AJENO": {"InvoiceID": "XID-AJENO", "Type": "ACCREC", "Status": "AUTHORISED", "InvoiceNumber": _na, "Total": 7700.0, "AmountPaid": 0, "AmountCredited": 0,
                                  "AmountDue": 7700.0, "Contact": {"ContactID": "CON-OTRO", "Name": "Otro Cliente"}}}
I.registrar_cobro(fa, 500)
limpia_caches()
res = X.enviar_facturas("empA", [fa])
chk("⚠️ XER-01 · con el mismo número y OTRO cliente en Xero, no se enlaza ni se manda nada: se dice cuál es", res["vinculadas"] == [] and res["cobros"] == [] and MANDADO == []
    and "Otro Cliente" in str(res["errores"]) and "7,700.00" in str(res["errores"]) and not I.get_factura(fa)["XeroInvoiceID"], (res, MANDADO))
XERO["TEN-DEMO"]["XID-AJENO"].update(Total=1100.0, AmountDue=1100.0)
limpia_caches()
chk("⚠️ …ni con el mismo total, si es de otro cliente", X.enviar_facturas("empA", [fa])["vinculadas"] == [])
XERO["TEN-DEMO"]["XID-AJENO"].update(Total=1101.0, Contact={"ContactID": "CON-B", "Name": "bay lifts"})
limpia_caches()
chk("⚠️ …ni con el mismo cliente y otro total", X.enviar_facturas("empA", [fa])["vinculadas"] == [])
XERO["TEN-DEMO"]["XID-AJENO"].update(Total=1100.0)
limpia_caches()
res = X.enviar_facturas("empA", [fa])
chk("la nuestra de verdad (mismo cliente y total) sí se enlaza, con sus cobros", [x[2] for x in res["vinculadas"]] == ["XID-AJENO"] and ("pago", "TEN-DEMO", _na, 500.0) in MANDADO
    and I.get_factura(fa)["XeroTenantID"] == "TEN-DEMO", (res, MANDADO))
_GX = """
import streamlit as st
from core import xero_ui as U, flash
flash.mostrar()
U.render_conexion("empA")
"""
from core import xero_ui as XU                                                # noqa: E402
st.session_state["auth"] = dict(_AUTH)

# XER-08
C.renombrar(cx1, "Bay Lifts Pty Ltd", "empA")
limpia_caches()
MANDADO.clear()
fb = fac(200, nom="Bay Lifts Pty Ltd")
limpia_caches()
X.enviar_facturas("empA", [fb])
chk("⚠️ XER-08 · renombrado el cliente, su factura va al MISMO contacto de Xero", [x[3] for x in MANDADO if x[0] == "factura"] == [{"ContactID": "CON-B"}], MANDADO)
cz = cliente("Zed")
fz = fac(100, cz, "Zed viejo")
limpia_caches()
MANDADO.clear()
X.enviar_facturas("empA", [fz])
chk("…y sin ninguna allí, con el nombre de hoy de su ficha", [x[3] for x in MANDADO if x[0] == "factura"] == [{"Name": "Zed"}], MANDADO)
XERO["TEN-DEMO"][I.get_factura(fz)["XeroInvoiceID"]]["Contact"] = {"ContactID": "CON-MAL", "Name": "Otro Cliente"}
fz2 = fac(100, cz, "Zed")
limpia_caches()
MANDADO.clear()
X.enviar_facturas("empA", [fz2])
chk("un enlace equivocado de antes no se propaga", [x[3] for x in MANDADO if x[0] == "factura"] == [{"Name": "Zed"}], MANDADO)

# XER-04
fcr = fac(1000)
X.enviar_facturas("empA", [fcr])
I.registrar_cobro(fcr, 500)
_v = _vivo(fcr)
_v.update(AmountCredited=500.0, AmountDue=600.0)
limpia_caches()
MANDADO.clear()
res = X.traer_cobros("empA")
chk("⚠️ XER-04 · un depósito que el contable aplicó como anticipo no se ofrece mandar otra vez", fcr not in [x[0] for x in res["por_mandar"]] and fcr in [x[0] for x in res["con_credito"]], res)
X.mandar_cobros("empA", [fcr])
chk("⚠️ …ni se manda aunque se pida", [x for x in MANDADO if x[0] == "pago"] == [], MANDADO)
_f = I.get_factura(fcr)
chk("la cuenta, a pelo: solo lo que falta, y nunca más de lo que allí se debe", [p_["monto"] for p_ in X.cobros_para_xero(dict(_f, Collected="900"), 100, 500, 600)] == [300.0]
    and [p_["monto"] for p_ in X.cobros_para_xero(dict(_f, Collected="900"), 0, 0, 250)] == [250.0] and [p_["monto"] for p_ in X.cobros_para_xero(_f, 0)] == [500.0],
    (X.cobros_para_xero(dict(_f, Collected="900"), 100, 500, 600), X.cobros_para_xero(_f, 0)))

# XER-05
fv, fd = fac(3000), fac(5000)
I.registrar_cobro(fv, 3000)
limpia_caches()
X.enviar_facturas("empA", [fv, fd])
limpia_caches()
_ant = _vivo(fv)["AmountPaid"]
at = pant(_GF, _fac_open=fv)
chk("⚠️ XER-05 · antes de anular una factura que está en Xero, se dice", _ant == 3000 and "It is also in Xero: void it there too" in textos(at), (_ant, textos(at)[-800:]))
ok, m = I.anular(fv, fd)
limpia_caches()
MANDADO.clear()
chk("⚠️ …y después también", ok and "also in Xero" in m and "move its payments there by hand" in m.lower(), m)
res = X.traer_cobros("empA")
chk("⚠️ «Bring payments» nombra la anulada aquí que allí sigue viva", fv in [x[0] for x in res["anuladas_vivas"]], res)
chk("⚠️ …y el cobro que se movió no se ofrece mandar otra vez: hay que moverlo allí a mano", fd not in [x[0] for x in res["por_mandar"]] and (fd, 3000.0) in [(x[0], x[2]) for x in res["a_mover"]], res)
X.mandar_cobros("empA", [fd])
chk("⚠️ …ni se manda: en el banco de Xero no aparecen otros $3,000", [x for x in MANDADO if x[0] == "pago"] == [], MANDADO)
I.registrar_cobro(fd, 1000)
limpia_caches()
X.mandar_cobros("empA", [fd])
chk("un cobro NUEVO de esa factura sí va, solo él", [x[3] for x in MANDADO if x[0] == "pago"] == [1000.0], MANDADO)
fn = fac(10)
chk("una que no está en Xero se anula sin mencionarlo", "Xero" not in I.anular(fn)[1])

# XER-03
fm = fac(400)
X.enviar_facturas("empA", [fm])
limpia_caches()
chk("en la misma organización, ya está", XU._pendientes("empA", None, None)["pendientes"].count(fm) == 0 and "already in Xero" in str(X.enviar_facturas("empA", [fm])["errores"]))
XERO["TEN-DEMO"][I.get_factura(fm)["XeroInvoiceID"]]["Status"] = "VOIDED"
limpia_caches()
at = pant(_GX)
ctl(at, "button", "xero_traer_cobros").click().run()
_b = next((b for b in at.button if b.key == f"xero_su_{fm}"), None)
chk("⚠️ XER-03 · una anulada en Xero ya no es un callejón: «Send invoice … again», preguntando", _b is not None and "No longer in Xero" in textos(at), ([e.value for e in at.exception], [b.key for b in at.button], textos(at)[-500:]))
MANDADO.clear()
_b.click().run()
ctl(at, "button", f"xero_su_si_{fm}").click().run()
limpia_caches()
chk("⚠️ …y se manda como una nueva", [x[2] for x in MANDADO if x[0] == "factura"] == [I.get_factura(fm)["Number"]] and _vivo(fm).get("Status") == "AUTHORISED", (MANDADO, textos(at)[:400]))
MANDADO.clear()
res = X.reenviar("empA", fm)
chk("una que sigue viva allí no se manda dos veces", MANDADO == [] and "was not sent again" in str(res["errores"]), res)
at = pant(_GF, _fac_open=fm)
chk("la ficha de la factura enlaza a Xero", "In Xero since" in textos(at), textos(at)[-400:])
conecta("TEN-REAL")
chk("⚠️ conectada OTRA organización, ninguna de estas está en ella: se pueden mandar", fm in XU._pendientes("empA", None, None)["pendientes"] and X.xid_de(I.get_factura(fm), "empA") == "")
chk("⚠️ …y la cuenta del banco de la anterior no vale", X.cuenta_banco("empA") == {})
at = pant(_GF, _fac_open=fm)
chk("⚠️ …y su ficha lo dice, con el botón de mandarla", "sent to another Xero organisation" in textos(at) and any(b.key == f"xero_enviar_{fm}" for b in at.button), textos(at)[-500:])
MANDADO.clear()
res = X.enviar_facturas("empA", [fm])
limpia_caches()
chk("⚠️ …y va a la nueva, con su organización apuntada", [(x[1], x[2]) for x in MANDADO] == [("TEN-REAL", I.get_factura(fm)["Number"])] and I.get_factura(fm)["XeroTenantID"] == "TEN-REAL"
    and X.xid_de(I.get_factura(fm), "empA"), (res, MANDADO))
chk("una de antes de v773 (sin organización apuntada) se da por buena", X.xid_de({"XeroInvoiceID": "X", "XeroTenantID": ""}, "empA") == "X")
X.verifica_state, X._pide_token, X._cifra = (lambda s: ({"g": "empA", "u": "ofia"}, "")), (lambda d: (True, {"access_token": "a.b.c", "refresh_token": "r"})), (lambda p_: "enc")
_av = {}
for _ten in ("TEN-DEMO", "TEN-SOLA"):
    X._http = lambda m_, u, _t=_ten, **k: (R([{"id": "c9", "tenantId": _t, "tenantName": "Org", "tenantType": "ORGANISATION"}]) if u == X.CONNECTIONS_URL
                                           else R({"Organisations": [{"ShortCode": "!z"}]}))
    ok, m, _av[_ten] = X.completar_conexion("empA", "ofia", "code", "state")
chk("⚠️ XER-01 · al conectar, avisa si otra empresa de COPEX usa la misma organización (y solo entonces)", ok and any("Another company in COPEX" in a for a in _av["TEN-DEMO"])
    and not any("Another company" in a for a in _av["TEN-SOLA"]), (m, _av))
chk("las columnas de Xero siguen al final, y `create_factura` escribe la fila entera", I.FACTURAS_HEADERS[-3:] == ["XeroInvoiceID", "XeroSentAt", "XeroTenantID"]
    and all(len(x) == len(I.FACTURAS_HEADERS) for x in [r for r in L[LA].h["Invoices"].filas][-3:]))

print()
if fallos:
    print("FALLOS: " + " · ".join(fallos) + "  (%d comprobaciones)" % n)
    sys.exit(1)
print("TODO OK  (%d comprobaciones)" % n)
