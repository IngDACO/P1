# -*- coding: utf-8 -*-
"""v785 · Absences: los días en que la EMPRESA no trabaja, y las ausencias de muchos a la vez.

Lo que decidió el usuario (24/12/2026): D1 festivos, cierres y días libres de todos dejan de contar en el plan de una obra; D2 cómo se
paga un cierre se elige cada vez; D3 un festivo son 8 h pagadas a todos salvo a quien esté marcado «casual»; D4 los días de vacaciones y
de baja al año pueden ser distintos en cada persona. Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import json
import os
import re
import sys
import threading
from datetime import date, datetime, timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

from mundo_falso import LA, MAESTRO, MUNDO, limpia_caches, monta, soy                # noqa: E402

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


from core import (auth, ausencias as AU, cierres as C, clock, condiciones as CD, contable, dias_empresa as DE, notify,      # noqa: E402
                  payroll as PR, projects as P, roster as R, schedule, timeclock as TC)
_AVISOS = []
notify.enviar_a = lambda rec, u, s, ls=None, *a, **k: _AVISOS.append((u, s, " ".join(ls or []))) or {}
monta()                                                                       # antes de nada: `clock` lee la zona de «Groups»
HOY = clock.today("empA")
L1 = HOY + timedelta(days=35 - HOY.weekday())                                 # un lunes a más de 28 días: el que se usa para cerrar
L0 = HOY - timedelta(days=HOY.weekday() + 14)                                 # el lunes de hace dos semanas
L = {}


def _acabados():
    """Los avisos salen en un hilo aparte (`cierres.avisar_dias`): se espera a que acabe, o el de una prueba cae en la siguiente."""
    for h in threading.enumerate():
        if h.name == "dias-libres":
            h.join(10)


def olvida_avisos():
    _acabados()
    _AVISOS.clear()


def D(k):
    return L1 + timedelta(days=k)


def mundo(**fichas):
    """Dos de campo y uno de oficina en «empA». `fichas` = columnas de Login por persona."""
    L.clear()
    L.update(monta())
    soy("ofia")
    m = L[MAESTRO].h["Login"]
    for f in m.filas:
        d = dict(zip(m.cab, f))
        for c, v in (fichas.get(d["User"]) or {}).items():
            f[m.cab.index(c)] = str(v)
    TC._ZONAS.clear()
    olvida_avisos()
    limpia_caches()


def hoja(nombre):
    return L[LA].h[nombre].dicts() if nombre in L[LA].h else []


_NA = [500]                                                                    # lejos de los que da la app


def ausencia(u, tipo, a, b, estado="approved", findes="NO", **k):
    _NA[0] += 1
    if "Absences" not in L[LA].h:
        L[LA].pon("Absences", AU.HEADERS)
    i = "AUS-%04d" % _NA[0]
    d = {"ID": i, "Group": "empA", "User": u, "Name": u.title(), "Type": tipo, "From": a.isoformat(), "To": b.isoformat(), "Status": estado,
         "Days": len(AU.dias_del_rango(a, b, findes == "SI")), "IncludesWeekends": findes, "CreatedBy": u, "Created": "2026-01-01 00:00", **k}
    L[LA].h["Absences"].filas.append([str(d.get(h, "")) for h in AU.HEADERS])
    limpia_caches()
    return i


def tablero(u, d, asig):
    """Le pone esa asignación ese día."""
    ok, m = R.guardar_persona("empA", R.lunes_de(d), u, {R.DIAS_TODOS[d.weekday()]: {"asig": asig, "nota": ""}}, solo=[R.DIAS_TODOS[d.weekday()]])
    assert ok, m
    limpia_caches()


def en_tablero(u, d):
    limpia_caches()
    return [it["asig"] for it in R.celda_items(R.get_semana("empA", R.lunes_de(d)), u, R.DIAS_TODOS[d.weekday()])]


def avisos():
    _acabados()
    return list(_AVISOS)


# ═══════════════════ 1 · qué días son ═══════════════════
print("\n1. Los días de la empresa")
mundo()
ok, ids = DE.anadir("empA", [{"clase": DE.CIERRE, "nombre": "Parada", "desde": D(0), "hasta": D(8), "paga": DE.PAGA_SALDO},
                             {"clase": DE.FESTIVO, "nombre": "Fiesta", "desde": D(2), "hasta": D(2)}], "ofia")
limpia_caches()
chk("se guardan los dos, cada uno con su ID", ok and ids == ["CDY-0001", "CDY-0002"], (ok, ids))
chk("un festivo dentro de un cierre manda: ese día es el festivo", DE.de_dia("empA", D(2)).get("Name") == "Fiesta"
    and DE.de_dia("empA", D(1)).get("Name") == "Parada", (DE.de_dia("empA", D(2)), DE.de_dia("empA", D(1))))
chk("los festivos, aparte de los cierres", DE.festivos("empA") == {D(2): "Fiesta"}, DE.festivos("empA"))
chk("la otra empresa no los tiene", not DE.no_laborables("empB") and not DE.list_group("empB"))
chk("dos cierres no se pisan, y se dice con cuál", "Parada" in DE.problema("empA", DE.CIERRE, "Otra", D(7), D(12), DE.PAGA_EMPRESA),
    DE.problema("empA", DE.CIERRE, "Otra", D(7), D(12), DE.PAGA_EMPRESA))
chk("sin decir cómo se paga, no", bool(DE.problema("empA", DE.CIERRE, "Otra", D(20), D(21), "")))
chk("un festivo no lo pregunta", not DE.problema("empA", DE.FESTIVO, "Otra", D(20), D(20)))
chk("un cierre de medio año es una fecha mal tecleada", bool(DE.problema("empA", DE.CIERRE, "Otra", D(20), D(200), DE.PAGA_EMPRESA)))
chk("el lunes siguiente al cierre es el primer día que se trabaja", DE.siguiente_laborable("empA", D(0)) == D(9), DE.siguiente_laborable("empA", D(0)))
chk("y el viernes anterior, el último", DE.anterior_laborable("empA", D(4)) == D(-3), DE.anterior_laborable("empA", D(4)))
_nav = [x for x in DE.OFICIALES["NSW"] if x.year == 2026 and x.month == 12]
chk("los oficiales de NSW: Navidad, Boxing Day y su lunes", [x.isoformat() for x in sorted(_nav)] == ["2026-12-25", "2026-12-26", "2026-12-28"], _nav)
chk("y no el Bank Holiday, que es solo de los bancos", not any("bank" in x.lower() for x in DE.OFICIALES["NSW"].values()))
_pc = DE.por_cargar("empA", date(2026, 12, 24))
chk("los que faltan por cargar, de hoy en adelante", _pc[0][0] == date(2026, 12, 25) and all(d >= date(2026, 12, 24) for d, _ in _pc), _pc[:2])
chk("un año sin festivos publicados se dice", DE.falta_anio("empA", date(2027, 6, 1)) == 2028, DE.falta_anio("empA", date(2027, 6, 1)))
MUNDO.no_escribe.add("CompanyDays")
okm, mm = DE.anadir("empA", [{"clase": DE.RDO, "nombre": "RDO", "desde": D(30), "hasta": D(30), "paga": DE.PAGA_EMPRESA}], "ofia")
MUNDO.sano()
chk("si la hoja no deja escribir, no dice que sí", not okm and mm, (okm, mm))
okq, mq = DE.quitar("empA", "CDY-0001", "ofia")
limpia_caches()
chk("quitar uno no borra la fila: queda quién y cuándo", okq and hoja("CompanyDays")[0]["Status"] == DE.QUITADO
    and hoja("CompanyDays")[0]["EndedBy"] == "ofia" and not DE.de_dia("empA", D(1)), hoja("CompanyDays")[0])
chk("quitarlo dos veces se dice", not DE.quitar("empA", "CDY-0001", "ofia")[0])
chk("ni se quita el de otra empresa", not DE.quitar("empB", "CDY-0002", "ofib")[0])

# ═══════════════════ 2 · el plan de las obras (D1) ═══════════════════
print("\n2. El plan de una obra salta los días en que la empresa no trabaja (D1)")
mundo()
_s0 = schedule.build_schedule(5, L1, [], cal=DE.calendario("empA", L1))
_f0 = _s0["cal"].fin(_s0["total_dias"])
DE.anadir("empA", [{"clase": DE.CIERRE, "nombre": "Parada", "desde": D(2), "hasta": D(8), "paga": DE.SIN_PAGA}], "ofia")
limpia_caches()
_s1 = schedule.build_schedule(5, L1, [], cal=DE.calendario("empA", L1))
_f1 = _s1["cal"].fin(_s1["total_dias"])
chk("cinco días de diario cerrados: el fin se va una semana justa", _f1 == _f0 + timedelta(days=7), (_f0, _f1))
chk("el plan sigue teniendo los mismos días de trabajo", _s0["total_dias"] == _s1["total_dias"])
_src = {m: fuente(f"core/{m}.py") for m in ("projects", "projects_ui", "quotes", "survey_ui")}
chk("ningún plan se arma con un Calendario suelto", not [m for m, s in _src.items() if re.search(r"(?<![\w.])Calendario\(", s)],
    [m for m, s in _src.items() if re.search(r"(?<![\w.])Calendario\(", s)])
chk("los cuatro lo piden a dias_empresa", all("dias_empresa.calendario(" in s or "DE.calendario(" in s for s in _src.values()))

# ═══════════════════ 3 · vacaciones con un festivo dentro ═══════════════════
print("\n3. Un festivo dentro de unas vacaciones no gasta un día")
mundo()
DE.anadir("empA", [{"clase": DE.FESTIVO, "nombre": "Fiesta", "desde": D(1), "hasta": D(1)}], "ofia")
limpia_caches()
chk("de lunes a viernes son 4", len(AU.dias_del_rango(D(0), D(4), grupo="empA")) == 4 and len(AU.dias_del_rango(D(0), D(4))) == 5)
_antes = AU.saldo("empA", "ana", "vacaciones", ref=D(0))["disponibles"]
ok, aid = AU.solicitar("empA", "ana", "Ana", "vacaciones", D(0), D(4))
limpia_caches()
chk("al pedirlas se apuntan 4 y se gastan 4", ok and hoja("Absences")[-1]["Days"] == "4", hoja("Absences")[-1:])
AU.resolver(aid, True, "ofia")
limpia_caches()
chk("el saldo baja 4", AU.saldo("empA", "ana", "vacaciones", ref=D(0))["disponibles"] == _antes - 4,
    (_antes, AU.saldo("empA", "ana", "vacaciones", ref=D(0))))
chk("pedir SOLO el festivo se explica", "public holiday" in AU.problema_solicitud("empA", "bob", "vacaciones", D(1), D(1)),
    AU.problema_solicitud("empA", "bob", "vacaciones", D(1), D(1)))
i2 = ausencia("bob", "vacaciones", D(0), D(4))
chk("y a unas ya aprobadas ANTES de cargarlo también se les devuelve", len(AU.dias_de(AU.get(i2))) == 4 and AU.get(i2)["Days"] == "5")

# ═══════════════════ 4 · días al año de cada uno (D4) ═══════════════════
print("\n4. Los días al año, de cada persona (D4)")
mundo(ana={"AnnualLeaveDays": "25"}, bob={"SickLeaveDays": "0"})
chk("Ana tiene 25 y Bob los 20 de todos", AU.dias_anio("empA", "ana", "vacaciones") == 25 and AU.dias_anio("empA", "bob", "vacaciones") == 20)
chk("un 0 escrito es un 0, no «sin tope»", AU.saldo("empA", "bob", "enfermedad", ref=D(0))["disponibles"] == 0
    and not AU.saldo("empA", "bob", "enfermedad", ref=D(0))["ilimitado"], AU.saldo("empA", "bob", "enfermedad", ref=D(0)))
ok, m = auth.set_condiciones("bob", True, D(0), 22, 8)
limpia_caches()
_u = auth.get_user("bob")
chk("se guardan en su ficha", ok and _u["AnnualLeaveDays"] == "22" and _u["SickLeaveDays"] == "8", (ok, m, _u.get("AnnualLeaveDays")))
chk("casual desde ese día, no antes", CD.es_casual(_u, D(0)) and not CD.es_casual(_u, D(-1)), _u["CasualHistory"])
_c = json.loads(hoja("AuditTrail")[-1]["ChangesJSON"]) if hoja("AuditTrail") else {}
chk("y queda el rastro de los tres", {"CasualHistory", "AnnualLeaveDays", "SickLeaveDays"} <= set(_c), _c)

# ═══════════════════ 5 · la nómina de un festivo (D3) ═══════════════════
print("\n5. Un festivo son 8 h pagadas, salvo a un casual (D3)")
_fe = L0 + timedelta(days=2)
mundo(bob={"CasualHistory": CD.poner_casual("", True)}, ofia={"HourlyRate": ""})
DE.anadir("empA", [{"clase": DE.FESTIVO, "nombre": "Fiesta", "desde": _fe, "hasta": _fe}], "ofia")
limpia_caches()
_h = AU.horas_pagadas_dia("empA", L0, L0 + timedelta(days=6))
chk("Ana cobra 8 h de ese festivo", _h.get("ana", {}).get("dias", {}).get(_fe) == {AU.FESTIVO: 8.0}, _h.get("ana"))
chk("Bob, casual, no", "bob" not in _h, _h.get("bob"))
chk("y a quien no tiene tarifa no se le nombra", "ofia" not in _h, _h.get("ofia"))
ausencia("ana", "vacaciones", L0, L0 + timedelta(days=4))
_h = AU.horas_pagadas_dia("empA", L0, L0 + timedelta(days=6))["ana"]
chk("de vacaciones esa semana: 4 días de vacaciones y el festivo como festivo", _h["por_tipo"] == {"vacaciones": 4, AU.FESTIVO: 1}, _h["por_tipo"])
mundo(ana={"StartedOn": (_fe + timedelta(days=1)).isoformat()}, bob={"Active": "NO", "LeftOn": (_fe - timedelta(days=1)).isoformat()})
DE.anadir("empA", [{"clase": DE.FESTIVO, "nombre": "Fiesta", "desde": _fe, "hasta": _fe}], "ofia")
limpia_caches()
chk("ni quien entró después ni quien se fue antes", not ({"ana", "bob"} & set(AU.horas_pagadas_dia("empA", L0, L0 + timedelta(days=6)))),
    AU.horas_pagadas_dia("empA", L0, L0 + timedelta(days=6)))
ok, m = auth.set_active("ana", False)
limpia_caches()
chk("al desactivar a alguien se apunta su último día", ok and auth.get_user("ana")["LeftOn"] == HOY.isoformat(), auth.get_user("ana").get("LeftOn"))
chk("su concepto en la nómina existe", {AU.FESTIVO, AU.EMPRESA} <= set(contable.conceptos()), contable.conceptos())

# ═══════════════════ 6 · cerrar la empresa (D2) ═══════════════════
print("\n6. Cerrar la empresa unos días")


def obra(pid, inicio, dias, avance="0"):
    d = {"ID": pid, "Group": "empA", "Name": pid, "Status": "In progress", "StartDate": inicio.isoformat(), "FieldAssigned": "ana;bob"}
    L[LA].h["Projects"].append_row([str(d.get(h, "")) for h in P.PROJECTS_HEADERS])
    if "Activities" not in L[LA].h:
        L[LA].pon("Activities", P.ACTIVITIES_HEADERS)
    a = {"ProjectID": pid, "Order": "1", "Name": "Install rails", "DurationDays": str(dias), "Weight": "100", "Progress": avance}
    L[LA].h["Activities"].append_row([str(a.get(h, "")) for h in P.ACTIVITIES_HEADERS])
    limpia_caches()


def cierre_listo(**fichas):
    mundo(**fichas)
    obra("PRJ-0002", L1, 10)
    tablero("ana", D(1), "PRJ-0002")
    tablero("bob", D(1), "PRJ-0002")
    tablero("ana", D(20), "PRJ-0002")


cierre_listo(ana={"AnnualLeaveDays": "3"}, bob={"CasualHistory": CD.poner_casual("", True)})
R_ = [(D(0), D(8))]
v = C.vista("empA", DE.CIERRE, R_, DE.PAGA_SALDO)
_p = {p["usuario"]: p for p in v["personas"]}
chk("antes de cerrar se ve a cada persona con sus días", {u: p["dias"] for u, p in _p.items()} == {"ana": 7, "bob": 7, "ofia": 7}, _p)
chk("a Ana le quedan 3: los otros 4, sin paga", (_p["ana"]["saldo"], _p["ana"]["faltan"]) == (3, 4), _p["ana"])
chk("a un casual no se le pagan ni se le quitan", _p["bob"]["casual"] and _p["bob"]["saldo"] == 0 and _p["bob"]["faltan"] == 0, _p["bob"])
chk("las 2 asignaciones de esos días, no la de después", v["tablero"] == 2, v["tablero"])
chk("la obra que se mueve, y cuánto", [(o[0], (o[3] - o[2]).days) for o in v["obras"]] == [("PRJ-0002", 11)], v["obras"])
chk("con 28 días o más no hace falta recordar el plazo", v["aviso"] == 0 and C.vista("empA", DE.CIERRE, [(HOY + timedelta(days=3), HOY + timedelta(days=4))],
                                                                                        DE.PAGA_SALDO)["aviso"] == 28)
chk("mirar no escribe nada", not hoja("Absences") and not hoja("CompanyDays"))
ok, r = C.cerrar("empA", DE.CIERRE, "Christmas shutdown", R_, DE.PAGA_SALDO, ["ofia"], "ofia")
limpia_caches()
_a = hoja("Absences")
chk("cierra y deja a cada uno su ausencia, aprobada y con el cierre apuntado", ok and _a and all(
    x["Status"] == AU.APROBADA and x["CompanyDay"] == "CDY-0001" for x in _a), (ok, r, _a[:1]))
chk("Ana: 3 días de vacaciones y 4 sin paga", sorted((x["Type"], x["Days"]) for x in _a if x["User"] == "ana") == [("libre", "4"), ("vacaciones", "3")],
    [(x["Type"], x["From"], x["To"], x["Days"]) for x in _a if x["User"] == "ana"])
chk("quien se queda trabajando no la tiene", not [x for x in _a if x["User"] == "ofia"] and DE.exceptos(DE.get("empA", "CDY-0001")) == {"ofia"})
chk("el tablero de esos días queda libre de trabajo", en_tablero("ana", D(1)) == ["LEAVE"] and en_tablero("bob", D(1)) == ["OFF"],
    (en_tablero("ana", D(1)), en_tablero("bob", D(1))))
chk("y el de después, como estaba", en_tablero("ana", D(20)) == ["PRJ-0002"], en_tablero("ana", D(20)))
_av = avisos()
chk("UN aviso por persona, con todos sus días", sorted(x[0] for x in _av) == ["ana", "bob"] and "3 day(s)" in dict((x[0], x[2]) for x in _av)["ana"]
    and "unpaid" in dict((x[0], x[2]) for x in _av)["ana"], _av)
chk("el plan de la obra ya no cuenta esos días", P.project_schedule("PRJ-0002")["sched"]["cal"].fin(10) == v["obras"][0][3],
    P.project_schedule("PRJ-0002")["sched"]["cal"].fin(10))
chk("quien lo mire otra vez no vuelve a repartir los mismos días", all(p["dias"] == 0 for p in C.reparto("empA", R_, DE.PAGA_SALDO, ["ofia"])))
ok2, m2 = C.cerrar("empA", DE.CIERRE, "Otra vez", R_, DE.PAGA_SALDO, [], "ofia")
chk("cerrar dos veces los mismos días, no", not ok2 and len(hoja("Absences")) == len(_a), (ok2, m2))
# una persona que entra después
L[MAESTRO].h["Login"].append_row([{"User": "nuevo", "Role": "field", "Name": "Nuevo", "Active": "SI", "Group": "empA", "HourlyRate": "40"}.get(h, "")
                                  for h in L[MAESTRO].h["Login"].cab])
limpia_caches()
_sc = C.sin_cubrir("empA", DE.get("empA", "CDY-0001"))
chk("quien entra después sale como «sin cubrir»", [p["usuario"] for p in _sc] == ["nuevo"], _sc)
ok3, k3 = C.sumar_gente("empA", "CDY-0001", "ofia")
limpia_caches()
chk("y se le mete en el cierre", ok3 and k3 == {"personas": 1, "sin_tablero": ""} and not C.sin_cubrir("empA", DE.get("empA", "CDY-0001")), (ok3, k3))
_otra = ausencia("ana", "enfermedad", D(40), D(41))
olvida_avisos()
ok4, r4 = C.reabrir("empA", "CDY-0001", "ofia")
limpia_caches()
chk("reabrir cancela lo que dejó, y solo eso", ok4 and r4["personas"] == 3 and all(
    (x["Status"] == AU.CANCELADA) == (x["ID"] != _otra) for x in hoja("Absences")), (ok4, r4))
chk("quita sus marcas del tablero", en_tablero("ana", D(1)) == [] and en_tablero("ana", D(20)) == ["PRJ-0002"], en_tablero("ana", D(1)))
chk("y se lo dice a cada uno", len(avisos()) == 3 and "cancelled" in _AVISOS[0][1], _AVISOS)
# si las ausencias no se pueden guardar, no queda un cierre a medias
cierre_listo()
ausencia("ana", "vacaciones", D(60), D(60))
MUNDO.no_escribe.add("Absences")
ok5, m5 = C.cerrar("empA", DE.CIERRE, "Parada", R_, DE.PAGA_EMPRESA, [], "ofia")
MUNDO.sano()
limpia_caches()
chk("si no se guardan las ausencias, el cierre se deshace", not ok5 and not DE.list_group("empA") and en_tablero("ana", D(1)) == ["PRJ-0002"], (ok5, m5))
ok6, r6 = C.cerrar("empA", DE.CIERRE, "Parada", R_, DE.PAGA_EMPRESA, [], "ofia")
limpia_caches()
chk("pagado por la empresa: 8 h cada día, sin tocar el saldo", ok6 and {x["Type"] for x in hoja("Absences")[1:]} == {AU.EMPRESA}
    and AU.saldo("empA", "ana", "vacaciones", ref=D(0))["disponibles"] == 19, (ok6, r6))
_dc = next(x for x in AU.list_group("empA") if x["CompanyDay"])
chk("un cierre no lo cancela quien lo tiene", not AU.cancelable_por_el_campo(_dc))
ok, m, *_ = AU.cambiar_fechas(_dc["ID"], D(80), D(80), False, "ofia")
chk("⚠️ ni la oficina le cambia las fechas suelto: es de todos", not ok and "Company days" in m and AU.get(_dc["ID"])["From"] == _dc["From"], (ok, m))

# ═══════════════════ 7 · un RDO que se repite ═══════════════════
print("\n7. Un día libre de todos que se repite")
cierre_listo(ana={"AnnualLeaveDays": "2"})
_rr = C.repetidas(D(4), D(4), 2, D(60))
chk("cada dos semanas hasta esa fecha", [a for a, _b in _rr] == [D(4), D(18), D(32), D(46), D(60)], _rr)
chk("sin repetir, uno", C.repetidas(D(4), D(4), 0, D(60)) == [(D(4), D(4))])
_q = {p["usuario"]: p for p in C.reparto("empA", _rr, DE.PAGA_SALDO)}
_mismo = {AU.periodo_saldo("empA", "ana", a)["desde"] for a, _b in _rr}
chk("el saldo se gasta UNA vez entre todos", _q["ana"]["saldo"] == min(5, 2 * len(_mismo)) and _q["ana"]["faltan"] == 5 - _q["ana"]["saldo"], (_mismo, _q["ana"]))
ok, r = C.cerrar("empA", DE.RDO, "RDO", _rr, DE.PAGA_EMPRESA, [], "ofia")
chk("cinco días de empresa, un aviso por persona", ok and len(r["ids"]) == 5 and len(avisos()) == 3, (ok, len(_AVISOS)))

# ═══════════════════ 8 · un festivo cargado ═══════════════════
print("\n8. Cargar un festivo libera el tablero y no deja ausencias")
cierre_listo()
olvida_avisos()
ok, r = C.cerrar("empA", DE.FESTIVO, "Fiesta", [(D(1), D(1))], "", [], "ofia")
limpia_caches()
chk("las dos asignaciones de ese día se quitan", ok and r["tablero"] == 2 and en_tablero("ana", D(1)) == [] and en_tablero("ana", D(20)) == ["PRJ-0002"], (ok, r))
chk("sin ausencias ni avisos", not hoja("Absences") and not avisos())
tablero("ana", D(-6), "PRJ-0001")
tablero("ana", D(-5), "PRJ-0001")
ok, m = R.copiar_semana("empA", D(-7), D(0))
chk("⚠️ copiar la semana de antes no pone a nadie en obra el festivo, y lo demás sí", ok and en_tablero("ana", D(1)) == [] and en_tablero("ana", D(2)) == ["PRJ-0001"],
    (ok, m, en_tablero("ana", D(1)), en_tablero("ana", D(2))))
DE.poner_excepto("empA", r["ids"][0], ["bob"])
limpia_caches()
_ap = R.autopoblar_proyecto("empA", "PRJ-0001", ["ofia", "bob"], D(0), D(4))
chk("⚠️ planificar una obra se lo salta, menos a quien lo trabaja", en_tablero("ofia", D(1)) == [] and en_tablero("ofia", D(2)) == ["PRJ-0001"]
    and en_tablero("bob", D(1)) == ["PRJ-0001"], (_ap, en_tablero("ofia", D(1)), en_tablero("ofia", D(2)), en_tablero("bob", D(1))))

chk("lo que alguien puso después en un festivo se ve y se quita; a quien lo trabaja, no", C.quedan_en_tablero("empA", DE.get("empA", r["ids"][0])) == 0)
tablero("ana", D(1), "PRJ-0002")
_q = C.quedan_en_tablero("empA", DE.get("empA", r["ids"][0]))
ok, m = C.vaciar_tablero("empA", r["ids"][0])
chk("…y con uno puesto, uno: se quita ese y no el de Bob", _q == 1 and ok and en_tablero("ana", D(1)) == [] and en_tablero("bob", D(1)) == ["PRJ-0001"],
    (_q, ok, m, en_tablero("ana", D(1)), en_tablero("bob", D(1))))

# ═══════════════════ 9 · varias personas y cambiar fechas ═══════════════════
print("\n9. Varias personas a la vez, y cambiar las fechas")
mundo(ana={"AnnualLeaveDays": "3"})
_f = [{"usuario": u, "nombre": u.title(), "tipo": "vacaciones", "desde": a, "hasta": a, "motivo": ""}
      for u in ("ana", "bob") for a in (D(4), D(11), D(18), D(25))]
_mal = AU.problemas_varias("empA", _f)
chk("cuatro viernes con tres días de saldo: el cuarto no", [(x[0]["usuario"], x[0]["desde"]) for x in _mal] == [("ana", D(25))], _mal)
ok, r = AU.alta_varias("empA", [x for x in _f if x not in [m[0] for m in _mal]], "ofia")
limpia_caches()
chk("los otros siete, de una vez y aprobados", ok and len(r["creadas"]) == 7 and len({x["ID"] for x in hoja("Absences")}) == 7
    and {(x["Status"], x["ResolvedBy"], x["CreatedBy"]) for x in hoja("Absences")} == {(AU.APROBADA, "ofia", "ofia")}, (ok, r))
ok, r = AU.alta_varias("empA", _f[:1], "ofia")
chk("la misma otra vez se salta, y se dice por qué", ok and not r["creadas"] and len(r["saltadas"]) == 1 and "AUS-" in r["saltadas"][0][1], (ok, r))
_id = next(x["ID"] for x in hoja("Absences") if x["User"] == "ana")
ok, m, a0, a1 = AU.cambiar_fechas(_id, D(3), D(4), False, "ofia")
chk("sin saldo para un día más, no se cambia", not ok, (ok, m))
ok, m, a0, a1 = AU.cambiar_fechas(_id, D(2), D(2), False, "ofia")
limpia_caches()
chk("mover el mismo número de días sí, contando los que devuelve", ok and AU.get(_id)["From"] == D(2).isoformat() and a0["From"] == D(4).isoformat(), (ok, m, a1))
chk("y queda escrito quién lo cambió", any(x["EntityID"] == _id for x in hoja("AuditTrail")),
    list(L[LA].h))
ok, m, *_ = AU.cambiar_fechas(_id, D(11), D(11), False, "ofia")
chk("no se pone encima de otra suya", not ok and "AUS-" in m, (ok, m))
_ib = next(x["ID"] for x in hoja("Absences") if x["User"] == "bob")
ok, m, *_ = AU.cambiar_fechas(_ib, D(3), D(4), False, "ofia")
limpia_caches()
chk("⚠️ alargarla no choca con ella misma", ok and (AU.get(_ib)["From"], AU.get(_ib)["Days"]) == (D(3).isoformat(), "2"), (ok, m))
_ie = ausencia("bob", AU.EMPRESA, D(60), D(60))
ok, m, *_ = AU.cambiar_fechas(_ie, D(59), D(59), False, "ofia")
limpia_caches()
chk("un día pagado por la empresa, suelto, también se cambia", ok and AU.get(_ie)["From"] == D(59).isoformat(), (ok, m))

# ═══════════════════ 10 · la pantalla: cifras y lo que espera decisión ═══════════════════
print("\n10. La pantalla: las cifras y lo que espera decisión")
from streamlit.testing.v1 import AppTest                                       # noqa: E402

from core import ausencias_equipo_ui as AE, ausencias_ui as AUU, auth_ui, dias_empresa_ui as DU, necesita_ui, roster_ui      # noqa: E402
OFI = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
CAMPO = {"usuario": "ana", "rol": "field", "grupo": "empA", "nombre": "Ana", "token": "t"}
mundo(ana={"AnnualLeaveDays": "3"})
ok, m = AUU.registrar_varias("empA", _f, "ofia")
limpia_caches()
chk("⚠️ entre mirar y confirmar pudo cambiar el saldo: al registrar se comprueba otra vez, y se dice a quién se dejó fuera",
    ok and len(hoja("Absences")) == 7 and "Left out: Ana" in m, (ok, m))
BANDA = "import streamlit as st\nfrom core import ausencias_ui as U, flash\nflash.mostrar()\nU.render_bandeja('empA')"


def pant(guion=BANDA, quien=None, **k):
    limpia_caches()
    at = AppTest.from_string(guion, default_timeout=120)
    at.session_state["auth"] = dict(quien or OFI)
    for a, v in k.items():
        at.session_state[a] = v
    return at.run()


def textos(at):
    return " ".join([str(e.value) for e in at.exception]
                    + [str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)])


def ctl(at, tipo, pref):
    return next((x for x in getattr(at, tipo) if str(x.key).startswith(pref)), None)


def pulsa(at, pref):
    """El botón cuya clave empieza así, y las pasadas que hagan falta."""
    limpia_caches()
    return ctl(at, "button", pref).click().run()


def sin_css(t):
    return re.sub(r"(?s)<style>.*?</style>", "", t)


def cuadro(at):
    """Lo que dice «Before you confirm»."""
    v = [str(m.value) for m in at.markdown]
    return v[v.index("**Before you confirm**") + 1] if "**Before you confirm**" in v else ""


mundo()
_p = ausencia("ana", "vacaciones", D(0), D(2), estado="pending", Reason="Familia <b>")
ausencia("bob", "vacaciones", D(1), D(1))
tablero("ana", D(1), "PRJ-0001")
at = pant()
_t = sin_css(textos(at))
chk("la pantalla se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
chk("en la línea: quién, qué, cuándo, cómo queda su saldo y quién más falta", all(x in _t for x in (
    "<b>Ana</b>", f"{AE.dia(D(0))} → {AE.dia(D(2))} · 3 days", "20 days left → 17 after this", "also away: Bob")), _t[:1500])
chk("⚠️ el motivo que escribió el campo va escapado", "Familia &lt;b&gt;" in _t and "Familia <b>" not in _t)
chk("y las obras que se quedan sin esa persona, antes de decidir", "On the board those days: Torre de A" in _t.replace("PRJ-0001 · ", ""), _t[:1500])
chk("aprobar es un botón a la vista, sin abrir nada", ctl(at, "button", f"ausok_{_p}") is not None and ctl(at, "text_input", "ausnota_") is None)
at = pulsa(at, f"ausno_{_p}")
chk("«Reject» pregunta antes y deja escribir la nota", ctl(at, "button", f"ausnook_{_p}") is not None and ctl(at, "text_input", f"ausnota_{_p}") is not None
    and hoja("Absences")[0]["Status"] == "pending")
ctl(at, "text_input", f"ausnota_{_p}").set_value("Semana de entrega")
at = pulsa(at, f"ausnook_{_p}")
_f = next(x for x in hoja("Absences") if x["ID"] == _p)
chk("y rechaza con esa nota", (_f["Status"], _f["AdminNote"]) == ("rejected", "Semana de entrega"), _f)
_p = ausencia("ana", "vacaciones", D(0), D(2), estado="pending")
at = pulsa(pant(), f"ausok_{_p}")
chk("«Approve» aprueba y libera el tablero", next(x for x in hoja("Absences") if x["ID"] == _p)["Status"] == AU.APROBADA
    and "PRJ-0001" not in en_tablero("ana", D(1)), en_tablero("ana", D(1)))
chk("sin nada que decidir, se dice", "No pending requests." in textos(at), textos(at)[:600])

# ═══════════════════ 11 · la ventana «Add time off» ═══════════════════
print("\n11. La ventana «Add time off»")
mundo(ana={"AnnualLeaveDays": "3"})
for _u in ("ana", "bob"):
    tablero(_u, D(4), "PRJ-0001")
at = pant(_aus_of_pers_pending="ana")
chk("viniendo de la ficha, abre con esa persona elegida", getattr(ctl(at, "selectbox", "aus_alta_u_"), "value", None) == "Ana", ctl(at, "selectbox", "aus_alta_u_"))
ctl(at, "date_input", "aus_alta_d_").set_value(D(4))
at.run()
chk("«To» no se queda antes que «From»", ctl(at, "date_input", "aus_alta_h_").value == D(4), ctl(at, "date_input", "aus_alta_h_").value)
_c = cuadro(at)
chk("antes de confirmar: los días, el saldo, el equipo y el tablero", all(x in _c for x in (
    "**Ana** · 1 day:", "Ana 3 → 2", "**Crew left** that day: 1 of 2.", "1 assignment on those days is freed", "They are told once")), _c)
chk("⚠️ nada escrito todavía", not hoja("Absences") and not _AVISOS)
ctl(at, "text_input", "aus_alta_why_").set_value("Mudanza & <b>papeles")
at = pulsa(at, "aus_alta_ok_")
_a = hoja("Absences")
chk("confirmar la registra, aprobada, y libera el tablero", [(x["User"], x["Status"], x["From"]) for x in _a] == [("ana", AU.APROBADA, D(4).isoformat())]
    and "PRJ-0001" not in en_tablero("ana", D(4)), _a)
_av = avisos()
chk("y a Ana le llega uno, con su motivo tal cual y sin que pueda pasar por una etiqueta de la app",
    [x[0] for x in _av] == ["ana"] and "Mudanza & papeles" in re.sub(r"‹[^›]*›", "", _av[0][2]) and "<b>papeles" not in _av[0][2], _av)
chk("y la ventana se cierra, con su aviso", "Before you confirm" not in textos(at) and "recorded and approved for Ana" in textos(at), textos(at)[:500])

mundo(ana={"AnnualLeaveDays": "3"})
at = pant(_aus_alta={"modo": "varias", "usuario": ""}, _aus_alta_gen=1)
chk("sin nadie elegido no se puede confirmar", ctl(at, "button", "aus_alta_ok_").disabled)
ctl(at, "multiselect", "aus_alta_people_").set_value(["ana", "bob"])
ctl(at, "date_input", "aus_alta_d_").set_value(D(4))
ctl(at, "selectbox", "aus_alta_rep_").set_value(1)
at.run()
ctl(at, "date_input", "aus_alta_until_").set_value(D(25))
at.run()
_c, _t = cuadro(at), textos(at)
chk("varias personas, cada semana: los días de todos y el saldo de cada una", "**2 people** · up to 4 days each" in _c and all(re.search(p, _c) for p in (r"Ana 3 → 0\b", r"Bob 20 → 16\b")), _c)
chk("a quien no le alcanza se le dice qué fecha, y el resto sigue", f"{AE.dia(D(25))}" in _t and "Those are left out; the rest is added." in _t
    and "Add 7 days off" in str(ctl(at, "button", "aus_alta_ok_").label), (_t[-700:], ctl(at, "button", "aus_alta_ok_").label))
at = pulsa(at, "aus_alta_ok_")
chk("y se dan los siete, con un aviso por persona", len(hoja("Absences")) == 7 and len(avisos()) == 2, (len(hoja("Absences")), len(_AVISOS)))

mundo(ana={"AnnualLeaveDays": "2"})
for _u in ("ana", "bob"):
    tablero(_u, D(1), "PRJ-0001")
at = pant()
at = pulsa(at, "cpd_close")
chk("«Close the company some days» abre la ventana en toda la empresa", getattr(ctl(at, "segmented_control", "aus_alta_who_"), "value", None) == "empresa")
_kd = next(str(x.key) for x in at.date_input if str(x.key).startswith("aus_alta_d_"))
at.date_input(key=_kd).set_value(D(0))
at.run()
at.date_input(key=_kd.replace("_d_", "_h_")).set_value(D(4))
ctl(at, "text_input", "aus_alta_name_").set_value("Christmas shutdown")
ctl(at, "multiselect", "aus_alta_exc_").set_value(["bob"])
at.run()
_c = cuadro(at)
chk("un cierre dice cuánta gente, cuántos días y cuándo se vuelve", f"**2 people** off for **5 working days** ({AE.rango(D(0), D(4))})" in _c
    and f"Back on **{AE.dia(D(7))}**" in _c, _c)
chk("a quién no le alcanzan las vacaciones, y qué se libera del tablero (no lo de quien trabaja)", "**1 does not have enough**" in _c and "Ana (3 short)" in _c
    and "1 assignment on those days is freed" in _c, _c)
_r = ctl(at, "radio", "aus_alta_pay_")
chk("D2 · cómo se paga se elige cada vez: tres maneras, y de entrada las vacaciones", _r.value == DE.PAGA_SALDO and len(_r.options) == 3, (_r.value, _r.options))
_r.set_value(DE.PAGA_EMPRESA)
at.run()
chk("y el recuadro cambia con ello", "**Paid by the company:** 8 h a day" in cuadro(at) and "do not have enough" not in cuadro(at), cuadro(at))
at = pulsa(at, "aus_alta_ok_")
chk("confirmar cierra la empresa como se eligió", [(x["Name"], x["Pay"], x["Except"]) for x in hoja("CompanyDays")] == [("Christmas shutdown", DE.PAGA_EMPRESA, "bob")]
    and {x["User"] for x in hoja("Absences")} == {"ana", "ofia"} and en_tablero("bob", D(1)) == ["PRJ-0001"], (hoja("CompanyDays"), hoja("Absences")[:1]))
_cid = hoja("CompanyDays")[0]["ID"]

# Un cierre (o unas vacaciones) que cruza un festivo oficial SIN cargar se lo quitaba a cada uno de sus días sin decirlo
_of = next((d for d, _n in DE.por_cargar("empA") if D(4) < d and 0 < d.weekday() < 5), None)
chk("quedan festivos oficiales por delante (si no: el año nuevo, a `dias_empresa.OFICIALES`)", _of)
_ay = _of - timedelta(days=1)
at = pant(_aus_alta={"modo": "empresa", "usuario": ""}, _aus_alta_gen=1)
ctl(at, "date_input", "aus_alta_d_").set_value(_ay)
at.run()
ctl(at, "date_input", "aus_alta_h_").set_value(_of)
at.run()
_c = cuadro(at)
chk("⚠️ cerrar sobre un festivo oficial sin cargar lo avisa, y dice dónde cargarlo", "**Public holiday not loaded:**] " + AE.dia(_of) in _c and "«Company days»" in _c, _c)
ctl(at, "date_input", "aus_alta_h_").set_value(_ay)
at.run()
_c = cuadro(at)
_vu = _of
while _vu.weekday() > 4 or _vu in DE.OFICIALES["NSW"] or _vu in DE.no_laborables("empA"):
    _vu += timedelta(days=1)
chk("…y no dice que se vuelve ese día", "not loaded" not in _c and f"Back on **{AE.dia(_vu)}**" in _c, (_c, _vu))
at = pant(_aus_alta={"modo": "persona", "usuario": "ana"}, _aus_alta_gen=1)
ctl(at, "date_input", "aus_alta_d_").set_value(_of)
at.run()
chk("y al apuntárselo a una persona, igual", "**Public holiday not loaded:**] " + AE.dia(_of) in cuadro(at), cuadro(at))

at = pulsa(pant(), "cpd_load")
_c = cuadro(at)
chk("los festivos oficiales: la lista entera y lo que mueven, antes de cargarlos", "Christmas Day" in textos(at) and "They are paid 8 h to everyone" in _c, _c[:300])
_nf = len(DE.por_cargar("empA"))
at = pulsa(at, "aus_alta_ok_")
chk("y se cargan todos", len(DE.festivos("empA")) == _nf and not DE.por_cargar("empA") and "public holidays loaded" in textos(at), (_nf, len(DE.festivos("empA"))))

# ═══════════════════ 12 · «Company days» ═══════════════════
print("\n12. La tarjeta «Company days»")
at = pulsa(pant(), f"cpd_see_{_cid}")
_t = textos(at)
chk("abrir un cierre dice a quién le toca y quién trabaja", "Off: Ana, Ofi A." in _t and ctl(at, "multiselect", f"cpd_exc_{_cid}").value == ["bob"], _t[-900:])
chk("con el tablero ya libre, no se dice nada", ctl(at, "button", "cpd_free_") is None and "The board still has" not in _t)
tablero("bob", D(2), "PRJ-0001")                                                # Bob lo trabaja: lo suyo no cuenta
tablero("ana", D(2), "PRJ-0002")
at = pant(_cpd_sel=_cid)
chk("⚠️ si en el tablero queda trabajo de quien libra, se dice en ese día", "The board still has 1 assignment" in textos(at), textos(at)[-900:])
at = pulsa(at, f"cpd_free_{_cid}")
chk("y «Free the board» lo quita, sin tocar lo de quien trabaja", "PRJ-0002" not in en_tablero("ana", D(2)) and en_tablero("bob", D(2)) == ["PRJ-0001"]
    and "The board is free on those days." in textos(at), (en_tablero("ana", D(2)), en_tablero("bob", D(2))))
_v0 = R.poner_ausencias
R.poner_ausencias = lambda *a, **k: (False, "429 de mentira")
ok, r = C.cambiar_excepto("empA", _cid, ["bob", "ofia"], "ofia")
ok2, r2 = C.cambiar_excepto("empA", _cid, ["bob"], "ofia")
R.poner_ausencias = _v0
chk("⚠️ si el tablero falla al cambiar quién trabaja, no se calla", ok and ok2 and "429" in r["sin_tablero"] and "429" in r2["sin_tablero"] and r2["libran"] == 1, (r, r2))
at = pant(_cpd_sel=_cid)
ctl(at, "multiselect", f"cpd_exc_{_cid}").set_value(["bob", "ana"])
at.run()
olvida_avisos()
at = pulsa(at, f"cpd_exc_ok_{_cid}")
chk("⚠️ quien pasa a trabajar recupera sus días y se le avisa", {x["User"]: x["Status"] for x in hoja("Absences")} == {"ana": AU.CANCELADA, "ofia": AU.APROBADA}
    and hoja("CompanyDays")[0]["Except"] in ("ana;bob", "bob;ana") and [x[0] for x in avisos()] == ["ana"], (hoja("Absences"), _AVISOS))
at = pulsa(pant(_cpd_sel=_cid), f"cpd_rm_{_cid}")
chk("«Remove» pregunta antes", hoja("CompanyDays")[0]["Status"] == DE.ACTIVO and "Remove it?" in textos(at))
_anchas = re.findall(r'st-key-(cpd_\w+?)_"\] \[data-testid="stColumn"\]:last-child', AE.CSS)
chk("⚠️ el estilo de la línea (última columna de 34 px) no alcanza a la ficha de debajo: «Keep it» salía a una letra por renglón",
    _anchas == ["cpd_line"] and re.search(r'key=f"cpd_line_\{cid\}"\):\s*c1, c2 = st\.columns', fuente("core/dias_empresa_ui.py")), _anchas)
at = pulsa(at, f"cpd_rm_ok_{_cid}")
chk("y quitarlo cancela los días de cada uno", hoja("CompanyDays")[0]["Status"] == DE.QUITADO and {x["Status"] for x in hoja("Absences")} == {AU.CANCELADA})
ok, r = C.cerrar("empA", DE.RDO, "RDO", C.repetidas(D(4), D(4), 2, D(60)), DE.PAGA_EMPRESA, [], "ofia")
limpia_caches()
_s = [s for s in DU.series("empA", HOY) if s[0]["Kind"] == DE.RDO]
chk("cinco RDO que se repiten son UNA línea", len(_s) == 1 and len(_s[0]) == 5, _s)
_ids = [str(x["ID"]) for x in _s[0]]
at = pant(_cpd_sel=_ids[0])
_f = ctl(at, "selectbox", f"cpd_date_{_ids[0]}")
chk("⚠️ al abrirla se elige la fecha, y empieza en la próxima", _f is not None and _f.value == _ids[0] and len(_f.options) == 5
    and f"· {AE.dia(DE._rango(_s[0][0])[0])} ·" in textos(at), textos(at)[-700:])
_f.set_value(_ids[2])
at.run()
_d2 = AE.dia(DE._rango(_s[0][2])[0])
chk("…y lo de debajo es de la elegida", f"· {_d2} ·" in textos(at) and ctl(at, "multiselect", f"cpd_exc_{_ids[2]}") is not None
    and ctl(at, "multiselect", f"cpd_exc_{_ids[0]}") is None, textos(at)[-700:])
at = pulsa(at, f"cpd_rm_{_ids[2]}")
_b = ctl(at, "button", f"cpd_rm_ok_{_ids[2]}")
chk("quitarla dice qué fecha quita", _b is not None and _b.label.endswith(f"Only {_d2}") and "All 5 dates" in ctl(at, "button", f"cpd_rm_all_{_ids[2]}").label, _b and _b.label)
at = pulsa(at, f"cpd_rm_ok_{_ids[2]}")
_est = {str(x["ID"]): x["Status"] for x in hoja("CompanyDays")}
chk("⚠️ y quita esa, no la primera; las otras cuatro siguen", [i for i in _ids if _est[i] == DE.QUITADO] == [_ids[2]]
    and {x["Status"] for x in hoja("Absences") if str(x["CompanyDay"]) == _ids[2]} == {AU.CANCELADA}
    and {x["Status"] for x in hoja("Absences") if str(x["CompanyDay"]) == _ids[0]} == {AU.APROBADA}, _est)

# ═══════════════════ 13 · el calendario del equipo ═══════════════════
print("\n13. El calendario del equipo")
mundo()
_b = ausencia("ana", "enfermedad", D(1), D(1))
_q = ausencia("bob", "vacaciones", D(9), D(10), estado="pending")
C.cerrar("empA", DE.CIERRE, "Parada", [(D(0), D(3))], DE.PAGA_EMPRESA, ["bob"], "ofia")
DE.anadir("empA", [{"clase": DE.FESTIVO, "nombre": "Fiesta", "desde": D(8), "hasta": D(8)}], "ofia")
limpia_caches()
x = AE.datos_calendario("empA", D(0), 14)
_tr = {(b["quien"], b["dia"]) for b in x["trabajan"]}
chk("quien trabaja el cierre sale en blanco, y solo él", _tr == {("bob", D(k).isoformat()) for k in range(4)}, _tr)
_bar = {(b["quien"], b["dia"]): b["que"] for b in x["barras"]}
chk("⚠️ la baja que ya tenía se ve encima de la franja del cierre", _bar.get(("ana", D(1).isoformat())) == AU.ENFERMEDAD, _bar)
chk("lo que espera decisión, en su color", _bar.get(("bob", D(9).isoformat())) == AU.PENDIENTE, _bar)
chk("los días de empresa son franjas, no una barra por persona", ("ofia", D(0).isoformat()) not in _bar
    and {(f["dia"], f["que"]) for f in x["fondo"]} >= {(D(0).isoformat(), "closed"), (D(8).isoformat(), "holiday"), (D(5).isoformat(), "weekend")}, x["fondo"])
_dp = {d["dia"]: d["txt"] if "txt" in d else d for d in x["disponibles"]}
chk("«Crew available»: uno en el cierre, nadie en el festivo y todos el viernes", [AE.disponibles("empA", D(k)) for k in (0, 8, 4, 9)] == [(1, 2), (0, 2), (2, 2), (2, 2)],
    [AE.disponibles("empA", D(k)) for k in (0, 8, 4, 9)])
import json as _json                                                           # noqa: E402
_g = _json.dumps(AE.grafica(x).to_dict())
chk("y la gráfica se construye con todo", all(k in _g for k in ('"works"', '"closed"', '"celda"')) and "Parada" in _g, _g[:300])
_op = next(c for c in AE.grafica(x).to_dict()["layer"] if c["mark"].get("cursor") == "pointer")["encoding"]["opacity"]
chk("la barra tocada se queda entera y las demás se apagan", _op["condition"] == {"param": "celda", "value": 1} and _op["value"] < 0.5, _op)
chk("en el teléfono la columna de los nombres se estrecha (los días no salen pegados)", '"labelLimit": 88' in _json.dumps(AE.grafica(x, True).to_dict())
    and '"labelLimit": 88' not in _g)
_v0 = AE._elegida
AE._elegida = lambda ev: _q
at = pant()
chk("⚠️ lo que se abre queda debajo de la gráfica: la vista baja a ello", "_bajada_pedida" in at.session_state and "_bajar_cpx_aus_calsel" not in at.session_state)
del at.session_state["_bajada_pedida"]
at.run()
chk("…una vez por toque: el clic siguiente no la devuelve ahí", "_bajada_pedida" not in at.session_state)
chk("tocar una barra enseña esa ausencia, con «Change dates»", ctl(at, "button", f"auschg_cal_{_q}") is not None
    and "It is waiting for approval" in textos(at), textos(at)[-600:])
at = pulsa(at, f"auschg_cal_{_q}")
_dd = [x for x in at.date_input]
chk("y sus fechas de ahora", [x.value for x in _dd][:2] == [D(9), D(10)], [(x.key, x.value) for x in _dd])
AE._elegida = _v0

# ═══════════════════ 14 · las condiciones de cada persona y el campo ═══════════════════
print("\n14. La ficha de la persona (D3 y D4) y lo que ve el campo")
mundo()
FICHA = "import streamlit as st\nfrom core import auth, auth_ui as A, flash\nflash.mostrar()\nA._condiciones(auth.get_user('ana'), 'ana', 'empA', 'k')"
at = pant(FICHA)
chk("de entrada, lo normal de la empresa y sin nada que guardar", [x.value for x in at.number_input] == [20.0, 10.0] and ctl(at, "button", "k_savecond").disabled,
    [x.value for x in at.number_input])
at.number_input[0].set_value(25.0)
ctl(at, "checkbox", "k_cas_").check()
at.run()
ctl(at, "date_input", "k_casdesde").set_value(D(0))
at = pulsa(at, "k_savecond")
_u = next(x for x in L[MAESTRO].h["Login"].dicts() if x["User"] == "ana")
chk("se guardan sus días al año y desde cuándo es casual", str(_u["AnnualLeaveDays"]).startswith("25") and D(0).isoformat() in _u["CasualHistory"]
    and not str(_u["SickLeaveDays"]).strip(), {k: _u[k] for k in ("AnnualLeaveDays", "CasualHistory", "SickLeaveDays")})
limpia_caches()
chk("⚠️ antes de ese día no lo era", not CD.es_casual(auth.get_user("ana"), D(-1)) and CD.es_casual(auth.get_user("ana"), D(0)))
chk("y su saldo sale de los suyos", AU.saldo("empA", "ana", AU.VACACIONES)["asignados"] == 25 and AU.saldo("empA", "bob", AU.VACACIONES)["asignados"] == 20)
mundo(ana={"CasualHistory": CD.poner_casual("", True)})
_t = textos(pant())
chk("un casual no acumula: en «Balances» no se le ponen días, ni de vacaciones ni de baja", "<td>Ana</td><td>casual</td><td>0</td><td>–</td>" in _t
    and "<td>Bob</td><td class=''><b>20</b></td><td>0</td><td>10</td>" in _t, _t[_t.find("<td>Ana"):][:300])
mundo()
C.cerrar("empA", DE.CIERRE, "Parada", [(D(0), D(3))], DE.PAGA_SALDO, [], "ofia")
DE.anadir("empA", [{"clase": DE.FESTIVO, "nombre": "Fiesta", "desde": D(8), "hasta": D(8)}], "ofia")
MIAS = "import streamlit as st\nfrom core import ausencias_ui as U, flash\nflash.mostrar()\nU.render_mis_ausencias()"
at = pant(MIAS, CAMPO)
_t = textos(at)
chk("el campo ve los días de la empresa y cómo le tocan", all(x in _t for x in ("Company days", "Parada", "4 days from your annual leave", "Fiesta", "Public holiday")), _t[-1500:])
chk("⚠️ y no puede cancelar el suyo de un cierre: se lo pide a la oficina", ctl(at, "button", "auscan_") is None and "It is a company day" in _t)
at.date_input[0].set_value(D(7))
at.run()
at.date_input[1].set_value(D(9))
at.run()
chk("al pedir vacaciones con un festivo en medio, se le dice que no lo gasta", f"not taken off your balance: {AE.dia(D(8))}" in textos(at), textos(at)[:900])

# ═══════════════════ 15 · lo visto al medir v785 en producción (v786) ═══════════════════
print("\n15. Lo visto al medir en producción (v786)")
mundo()
tablero("ana", D(1), "PRJ-0001")
_todos = [str(u["User"]) for u in C.plantilla("empA")]
chk("hay plantilla que poner en la lista", len(_todos) == 3, _todos)
ok, r = C.cerrar("empA", DE.CIERRE, "Parada", [(D(0), D(4))], DE.PAGA_EMPRESA, _todos, "ofia")
limpia_caches()
chk("⚠️ cerrar la empresa con TODOS trabajando no se guarda (los planes dejaban de contar esos días, sin nadie que librara)",
    not ok and "nobody would be off" in str(r) and not hoja("CompanyDays") and en_tablero("ana", D(1)) == ["PRJ-0001"], (ok, r, hoja("CompanyDays")))
at = pant(_aus_alta={"modo": "empresa", "usuario": ""}, _aus_alta_gen=1)
ctl(at, "date_input", "aus_alta_d_").set_value(D(0))
ctl(at, "date_input", "aus_alta_h_").set_value(D(4))
_ex = ctl(at, "multiselect", "aus_alta_exc_")
chk("la lista de «Except» no ofrece elegirlos a todos de un toque", _ex.proto.select_all == 0, _ex.proto.select_all)
_ex.set_value(_todos)
at.run()
chk("⚠️ la ventana lo dice y no deja confirmar", "nobody would be off" in textos(at) and ctl(at, "button", "aus_alta_ok_").disabled and not cuadro(at), textos(at)[-500:])
ctl(at, "multiselect", "aus_alta_exc_").set_value(_todos[1:])
at.run()
chk("…y quitando a uno, sí", "**1 person** off" in cuadro(at) and not ctl(at, "button", "aus_alta_ok_").disabled, cuadro(at))
ausencia(_todos[0], "vacaciones", D(0), D(4))
at = pant(_aus_alta={"modo": "empresa", "usuario": ""}, _aus_alta_gen=2)
ctl(at, "date_input", "aus_alta_d_").set_value(D(0))
ctl(at, "date_input", "aus_alta_h_").set_value(D(4))
ctl(at, "multiselect", "aus_alta_exc_").set_value(_todos[1:])
at.run()
_c = cuadro(at)
chk("con nadie nuevo que librar no se promete avisar ni que «everyone has enough»", "already off on some of those days" in _c and "is told once" not in _c
    and "Everyone has enough" not in _c, _c)
mundo()
ok, r = C.cerrar("empA", DE.CIERRE, "Parada", [(D(0), D(1))], DE.PAGA_EMPRESA, [], "ofia")
limpia_caches()
_cid = r["ids"][0]
ok, r = C.cambiar_excepto("empA", _cid, _todos, "ofia")
chk("⚠️ y después de cerrar, poner a todos a trabajar no se guarda: para eso está «Remove»", not ok and "Remove" in str(r) and not hoja("CompanyDays")[0]["Except"]
    and {x["Status"] for x in hoja("Absences")} == {AU.APROBADA}, (ok, r, hoja("CompanyDays")))
chk("la de «They work it» tampoco ofrece a todos", ctl(pant(_cpd_sel=_cid), "multiselect", "cpd_exc_").proto.select_all == 0)

# La línea entera abre el día: medido, la flecha eran 16 px. Al pulsar, el tema encoge el botón (`transform`), su `::after` encoge con él y el clic
# se perdía: solo se vio con un clic de verdad.
_css = re.sub(r"\s+", " ", AE.CSS)
chk("⚠️ la línea ENTERA de un día de empresa abre su ficha", all(x in _css for x in (
    '[class*="st-key-cpd_line_"]{position:relative}', '[class*="st-key-cpd_see_"] button::after{content:"";position:absolute;inset:0}',
    '[class*="st-key-cpd_line_"] [data-testid="stElementContainer"]{position:static!important}')), _css[-1500:])
chk("⚠️ …también mientras se pulsa (el tema encoge los botones)", '[class*="st-key-cpd_see_"] button:active{transform:none!important}' in _css
    and re.search(r"button:active[^{]*\{\{[^}]*transform", fuente("core/theme.py")))

# El calendario, con menos sitio por día
_x = AE.datos_calendario("empA", D(0), 28)
_d = AE.grafica(_x).to_dict()
_ejes = [c["encoding"]["x"]["axis"]["labelExpr"] for c in _d["layer"] if c["encoding"].get("x", {}).get("axis")]
_m = re.fullmatch(r"\(width < (\d+) \? (\{.*?\}) : (\{.*\})\)\[datum\.value\]", _ejes[0])
chk("el eje se decide por el ancho YA pintado, a 17 px por día", _m and int(_m[1]) == 17 * 28, _ejes[0][:120])
_es, _an = _json.loads(_m[2]), _json.loads(_m[3])
chk("⚠️ con poco sitio, la fecha solo en los lunes; con sitio, en todos", [k for k in _x["eje"] if _es[k][2]] == [D(k).isoformat() for k in (0, 7, 14, 21)]
    and all(_an[k][2] for k in _x["eje"]), _es)
_mes = [_es[D(k).isoformat()][0] for k in (0, 7, 14, 21)]
chk("…con el mes cada vez que cambia de un lunes a otro", _mes[0] and [bool(z) for z in _mes[1:]] == [D(k).month != D(k - 7).month for k in (7, 14, 21)], _mes)
_tx = [c["mark"] for c in _d["layer"] if c["mark"]["type"] == "text"]
chk("⚠️ la gente disponible: un número por día o uno por semana, nunca los dos", [z["opacity"]["expr"] for z in _tx] == ["width < 476 ? 0 : 1", "width < 476 ? 1 : 0"], _tx)
chk("y la fila lo dice", "'Crew, at least'" in str([c["encoding"].get("y", {}).get("axis", {}).get("labelExpr", "") for c in _d["layer"]]).replace('"', "'"))
_ps = AE._por_semana([{"dia": D(0).isoformat(), "n": "5", "bajo": False}, {"dia": D(1).isoformat(), "n": "10", "bajo": False}, {"dia": D(2).isoformat(), "n": "–", "bajo": False},
                      {"dia": D(3).isoformat(), "n": "2", "bajo": True}, {"dia": D(8).isoformat(), "n": "–", "bajo": False}])
chk("⚠️ el de la semana es el día con MENOS gente (contada, no por orden de letras), en rojo si alguno lo está",
    _ps == [{"dia": D(2).isoformat(), "n": "2", "bajo": True}, {"dia": D(9).isoformat(), "n": "–", "bajo": False}], _ps)
_y = next(c["encoding"]["y"]["axis"] for c in _d["layer"] if c["encoding"].get("y", {}).get("axis"))
chk("la primera fila, a la altura de sus cifras", _y.get("labelFlush") is False, _y)

# El tablero: la segunda línea de un día caía debajo de la raya
chk("⚠️ en el tablero, «today» y el nombre del festivo caben dentro de la cabecera",
    re.search(r'\.st-key-roshead \[data-testid="stMarkdownContainer"\] \{ margin-bottom: 0 !important; \}', fuente("core/roster_ui.py")))

# Lo reservado que cae en el año siguiente
mundo()
_f = AU.periodo_saldo("empA", "ana")["hasta"]
_l = _f - timedelta(days=_f.weekday())                                           # el lunes de la semana en que acaba su año
ausencia("ana", "vacaciones", _l, _l + timedelta(days=11))
_e, _s = AU.saldo("empA", "ana", AU.VACACIONES)["usados"], AU.saldo("empA", "ana", AU.VACACIONES, ref=_f + timedelta(days=1))["usados"]
chk("esas vacaciones caen en los dos años", _s > 0 and _e + _s >= 8, (_e, _s))
ausencia("bob", "vacaciones", _f + timedelta(days=1), _f + timedelta(days=14), estado="pending")
_p = AU.saldo("empA", "bob", AU.VACACIONES, ref=_f + timedelta(days=1))["pendientes"]
_t = textos(pant())
chk("⚠️ y «Balances» dice lo que ya está reservado del año que viene", f"<td>{AE._n(_e)}<small>+ {AE._n(_s)} next year</small></td>" in _t
    and _p > 0 and f"<td>Bob</td><td class=''><b>20</b></td><td>0<small>+ {AE._n(_p)} next year</small></td>" in _t
    and "<td>Ofi A</td><td class=''><b>20</b></td><td>0</td>" in _t, _t[_t.find("<td>Ana"):][:400])

print("\n=== %d comprobaciones, %d fallos ===" % (n, len(fallos)))
sys.exit(1 if fallos else 0)
