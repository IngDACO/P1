# -*- coding: utf-8 -*-
"""v772 · 4ª de la auditoría del 22/12/2026: el avance, en SU actividad.

PRA-01/DAT-04 el crédito de una etapa va por su NOMBRE (al renumerar la tabla caía en otra, con otro peso: lo que se certifica).
PRA-02 dos actividades no pueden tener el mismo Orden. PRA-12 los pedidos siguen a su actividad. DAT-13 quien iba detrás de la borrada
hereda. CAM-02 el chat acredita por plantas, como la pantalla. CAM-03 la fecha del parte es de ese parte. CAM-07/13 un parte confirmado
no se borra ni pierde lo suyo. INI-02/15 lo que debía empezar. DAT-10 las pausas viejas. DAT-12/PRB-07 la entrega de un edificio.
DAT-14 la línea base, leída bajo el cerrojo.
Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import json
import os
import sys
from datetime import date, datetime, timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import streamlit as st                                                        # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MUNDO, limpia_caches, monta, soy                  # noqa: E402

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


_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
from core import auditoria, clock, orders, projects as P, stage_progress as SP, stages as S      # noqa: E402

PLAN = S.plan_de("Installation")
NOM = [e["nombre"] for e in PLAN]


def obra(nombre="Tower", plan=True, acts=None, **k):
    """Una obra como la crea el alta: sus actividades son las etapas del plan, y el plan queda sellado."""
    ok, pid = P.create_project("empA", nombre, tipo="Installation", ns=8, fecha_inicio=k.pop("inicio", "2026-10-05"), campo_asignados=["ana"],
                               activities=acts or [{"nombre": e["nombre"], "duracion": 3, "peso": round(e["peso"], 1)} for e in PLAN],
                               stage_plan=P.plan_nuevo("Installation") if plan else "", **k)
    assert ok, pid
    return pid


def acts(pid):
    limpia_caches()
    return P.list_activities(pid)


def pon(pid, nombre, **k):
    """Lo que otra persona escribe en la hoja, a pelo."""
    h = L[LA].h["Activities"]
    for f in h.filas:
        if f[0] == pid and f[P.ACTIVITIES_HEADERS.index("Name")] == nombre:
            for c, v in k.items():
                f[P.ACTIVITIES_HEADERS.index(c)] = str(v)
    limpia_caches()


def av(pid):
    return {a["Name"]: float(a["Progress"] or 0) for a in acts(pid)}


def entera(pid, etapa, **k):
    """Acreditar una etapa ENTERA, como hace el campo."""
    e = PLAN[etapa - 1]
    return SP.acreditar(pid, "empA", P.get_project(pid), [{"etapa": etapa, "actividad": a["nombre"], "pct": 100} for a in e["actividades"]], quien="ana", **k)


L = monta()
soy("ofia")
MUNDO.sano()

# ═══════════════════ A · la etapa y su actividad ═══════════════════
print("\n== A · PRA-01/DAT-04 · el avance de una etapa, en SU actividad ==")
pid = obra()
_ok, _m = P.save_activities(pid, [{"orden0": "3", "Name0": NOM[2], "Order": 4}, {"orden0": "4", "Name0": NOM[3], "Order": 3}])
_ord = {a["Name"]: a["Order"] for a in acts(pid)}
_ok2, _m2 = entera(pid, 3)
_v = av(pid)
chk("⚠️ con «Car Assembly» puesta delante, acreditar «Plumbing & Survey» sube «Plumbing & Survey»", _ok and _ok2 and _ord[NOM[2]] == "4"
    and _v[NOM[2]] == 100 and _v[NOM[3]] == 0, (_m, _m2, _ord, _v))
_pj = float(P.get_project(pid)["Progress"])
chk("⚠️ …y la obra sube lo que pesa ESA etapa (5,1 %, no el 10,8 de la otra)", abs(_pj - 5.1) < 0.15, _pj)
chk("la obra y sus actividades coinciden (nada que recalcular)", SP.desfasadas(pid, P.get_project(pid)) == [], SP.desfasadas(pid, P.get_project(pid)))
_ok, _m = SP.borrar(pid, 3, PLAN[2]["actividades"][0]["nombre"], "empA", P.get_project(pid), "ana")
chk("deshacer una también va a la suya", _ok and 0 < av(pid)[NOM[2]] < 100 and av(pid)[NOM[3]] == 0, (_m, av(pid)))

pid = obra("Two")
P.delete_activity(pid, "14", NOM[13])
P.add_activity(pid, "Extra scaffold", 2, 5)
_a = {a["Name"]: a["Order"] for a in acts(pid)}
chk("borrada la 14 y añadida otra, la nueva NO hereda el número de la etapa", _a.get("Extra scaffold") == "15", _a)
_n0 = [r[:] for r in L[LA].h["StageProgress"].filas] if "StageProgress" in L[LA].h else []
_ok, _m = entera(pid, 14)
chk("⚠️ acreditar la etapa borrada no pone «Extra scaffold» al 100 %: se dice y no se escribe nada", not _ok and "Commissioning & Tuning" in _m
    and av(pid)["Extra scaffold"] == 0 and L[LA].h["StageProgress"].filas == _n0, (_ok, _m, av(pid)["Extra scaffold"]))
pon(pid, "Extra scaffold", Order=14)
_ok, _m = entera(pid, 14)
chk("⚠️ …ni aunque esa otra tenga el número 14 (su peso no es el de la etapa)", not _ok and av(pid)["Extra scaffold"] == 0, (_ok, _m))
pon(pid, NOM[4], Name="CW assembly (lift 2)")
_ok, _m = entera(pid, 5)
chk("una etapa RENOMBRADA por la oficina se sigue reconociendo", _ok and av(pid)["CW assembly (lift 2)"] == 100, (_ok, _m, av(pid)))
chk("la regla, a pelo: por el nombre; si no, por su número y su peso", SP.actividad_de(PLAN[:3], [
    {"Name": NOM[2], "Order": "1", "Weight": "5.1"}, {"Name": "x", "Order": "2", "Weight": "3.1"}, {"Name": "set  up", "Order": "3", "Weight": "2.4"}]) == {1: 2, 2: 1, 3: 0}
    and SP.actividad_de(PLAN[:1], [{"Name": "x", "Order": "1", "Weight": "9"}]) == {})

# la obra de un catálogo anterior, renumerada
_vieja = next(iter(S.MIGRABLES))
_ren = S.MIGRABLES[_vieja]["renombres"][("install", 6)]
pid = obra("Old")
pon(pid, NOM[5], Name=_ren[0])
_h = L[LA].h["Projects"]
_f = next(f for f in _h.filas if f[0] == pid)
_f[P.PROJECTS_HEADERS.index("StagePlanJSON")] = json.dumps(dict(json.loads(P.plan_nuevo("Installation")), version=_vieja))
limpia_caches()
P.save_activities(pid, [{"orden0": "6", "Name0": _ren[0], "Order": 7}, {"orden0": "7", "Name0": NOM[6], "Order": 6}])
_ok, _m = SP.migrar_catalogo(pid, "empA", P.get_project(pid), "ofia")
_a = {a["Name"]: a["Order"] for a in acts(pid)}
chk("pasar una obra renumerada al catálogo de hoy renombra SU etapa", _ok and _a.get(_ren[1]) == "7" and _a.get(NOM[6]) == "6" and _ren[0] not in _a, (_ok, _m, _a))

# ═══════════════════ B · el Orden ═══════════════════
print("\n== B · PRA-02/12 DAT-13 · el número de orden es una llave ==")
A5 = [{"nombre": x, "duracion": 5, "peso": 1} for x in ("A", "B", "C", "D")]
pid = obra("Plain", plan=False, acts=A5)
P.save_activities(pid, [{"orden0": "4", "Name0": "D", "Predecessors": "3"}])
L[LA].pon("PurchaseOrders", orders.HEADERS, *[{"ID": f"ORD-{i}", "Group": "empA", "ProjectID": p, "Description": "Rails", "Amount": "10", "Status": orders.PENDIENTE,
                                              "ActivityOrder": o} for i, (p, o) in enumerate(((pid, "3"), (pid, ""), ("PRJ-0001", "3")), 1)])
limpia_caches()
_ok, _m = P.save_activities(pid, [{"orden0": "1", "Name0": "A", "Order": 2}])
_a = {a["Name"]: (a["Order"], a["Predecessors"]) for a in acts(pid)}
chk("⚠️ PRA-02 · escribir «2» en la primera la pone en ese sitio y corre las demás: ningún número repetido", _ok and [x[0] for x in sorted(_a.values())] == ["1", "2", "3", "4"]
    and _a["A"][0] == "2" and _a["B"][0] == "1" and "same number" in _m, (_m, _a))
_ok, _m = P.save_activities(pid, [{"orden0": "4", "Name0": "D", "Order": 1}])
_a = {a["Name"]: (a["Order"], a["Predecessors"]) for a in acts(pid)}
chk("«1» en la última la pone la primera, y su dependencia sigue a C en su número nuevo", _a == {"D": ("1", "4"), "B": ("2", ""), "A": ("3", ""), "C": ("4", "")}, _a)
_po = {o["ID"]: o["ActivityOrder"] for o in L[LA].h["PurchaseOrders"].dicts()}
chk("⚠️ PRA-12 · el pedido que esperaba a C sigue esperando a C; el de otra obra no se toca", _po == {"ORD-1": "4", "ORD-2": "", "ORD-3": "3"}, _po)
_ok, _m = P.save_activities(pid, [{"orden0": "1", "Name0": "D", "Order": 3}, {"orden0": "3", "Name0": "A", "Order": 1}])
chk("un intercambio sin repetidos se guarda tal cual, sin avisos", _ok and _m == "Activities updated." and {a["Name"]: a["Order"] for a in acts(pid)} ==
    {"A": "1", "B": "2", "D": "3", "C": "4"}, (_m, {a["Name"]: a["Order"] for a in acts(pid)}))
pon(pid, "B", Order=1)                                                        # una obra que ya quedó rota antes de v772
_ok, _m = P.save_activities(pid, [{"orden0": "1", "Name0": "B", "Weight": 7.0}])
_a = {a["Name"]: (a["Order"], a["Weight"]) for a in acts(pid)}
chk("⚠️ con dos «1» de antes, el cambio va a la SUYA (Orden y nombre) y la lista queda sana", [_a[x][0] for x in "ABDC"] == ["1", "2", "3", "4"]
    and float(_a["B"][1]) == 7 and float(_a["A"][1]) == 1, _a)
_ok, _m = P.save_activities(pid, [{"orden0": "2", "Name0": "B", "Order": 0}])
P.save_activities(pid, [{"orden0": "4", "Name0": "C", "Predecessors": "2"}])                       # C, detrás de A
P.save_activities(pid, [{"orden0": "2", "Name0": "A", "Order": 3}])
_a = {a["Name"]: (a["Order"], a["Predecessors"]) for a in acts(pid)}
chk("⚠️ al mover A, C (que nadie tocó) sigue detrás de A en su número nuevo", _a["A"][0] == "3" and _a["C"][1] == "3", _a)
P.save_activities(pid, [{"orden0": "3", "Name0": "A", "Order": 2}, {"orden0": "4", "Name0": "C", "Predecessors": ""}])
chk("un 0 (o negativo) es «la primera», no una actividad sin sitio", {a["Name"]: a["Order"] for a in acts(pid)}["B"] == "1", acts(pid))
MUNDO.no_escribe = {"PurchaseOrders"}
_ok, _m = P.save_activities(pid, [{"orden0": "4", "Name0": "C", "Order": 1}])
MUNDO.sano()
chk("si los pedidos no se pueden cambiar, el cronograma queda guardado y se dice", _ok and "purchase orders" in _m, _m)
_llam = []
_gs0 = orders._ws
orders._ws = lambda: _llam.append(1) or _gs0()
_sin = obra("NoPO", plan=False, acts=A5)
P.save_activities(_sin, [{"orden0": "1", "Name0": "A", "Order": 2}])
orders._ws = _gs0
chk("sin pedidos atados no se lee ni una hoja más", not _llam, _llam)

pid = obra("Heir", plan=False, acts=A5)
P.save_activities(pid, [{"orden0": "4", "Name0": "D", "Predecessors": "3"}])
_t0 = P.project_schedule(pid)["sched"]["total_dias"]
L[LA].h["PurchaseOrders"].append_row([str({"ID": "ORD-9", "Group": "empA", "ProjectID": pid, "Status": orders.PENDIENTE, "ActivityOrder": "3"}.get(h, "")) for h in orders.HEADERS])
limpia_caches()
_ok, _m = P.delete_activity(pid, "3", "C")
_a = {a["Name"]: a["Predecessors"] for a in acts(pid)}
_t1 = P.project_schedule(pid)["sched"]["total_dias"]
chk("⚠️ DAT-13 · borrada la 3, la 4 va detrás de la 2: 15 días, no 10", _t0 == 20 and _t1 == 15 and _a["D"] == "2", (_t0, _t1, _a))
chk("PRA-12 · …y el pedido que la esperaba ya no espera a nadie (se pegaba a la siguiente con ese número)",
    [o["ActivityOrder"] for o in L[LA].h["PurchaseOrders"].dicts() if o["ID"] == "ORD-9"] == [""], L[LA].h["PurchaseOrders"].dicts()[-1])
_H = lambda *f: P._heredar([{"Order": str(i), "Predecessors": p} for i, p in enumerate(f, 1)], 1)                 # borrar la 2   # noqa: E731
chk("la herencia: la que iba detrás sin decirlo hereda lo suyo; con desfases, se suman; sin nada delante, sin nada",
    _H("", "-", "") == {2: "-"} and _H("", "", "", "2+3") == {3: "1+3"} and _H("", "1+2", "", "2+3") == {2: "1+2", 3: "1+5"} and _H("", "-", "", "2") == {2: "-", 3: "-"}
    and _H("", "", "", "1;2") == {3: "1"} and _H("", "", "") == {}, [_H("", "-", ""), _H("", "", "", "2+3"), _H("", "1+2", "", "2+3"), _H("", "-", "", "2"), _H("", "", "", "1;2")])
_ok, _m = P.delete_activity(pid, "1", "Z")
chk("borrar pide el Orden Y el nombre: no se lleva por delante a otra", not _ok and len(acts(pid)) == 3, _m)

# ═══════════════════ C · el parte ═══════════════════
print("\n== C · CAM-02/03/07/13 · el parte diario ==")
from core import chat_tools as CT, daily_log as DL, daily_log_ui as DLU, parte_agente as AG, parte_propuestas as PP     # noqa: E402
_PUE = "Install door panels"


def credito_de(pid, etapa=7, act=_PUE):
    return next((r for r in SP.creditos(pid, etapa) if r["Activity"] == act), {})


pid = obra("Doors")
soy("ana", "field")
_ok, _lid = DL.crear(pid, "empA", "Installed the landing door panels on levels 5 and 6", "ana")
_seg = [{"orden": 7, "actividad": _PUE, "termino": "landing door panels", "pruebas": ["Installed the landing door panels on levels 5 and 6"]}]
CT._seguras, CT._queda_algo = (lambda *a: list(_seg)), (lambda *a: False)
DLU._lectura, DLU._apuntar, DLU._memoria, DLU._aprender = (lambda r, plan: {"modelo": "m", "prompt": 1}), (lambda *a: None), (lambda g: ""), (lambda *a: None)
AG.clave_api, AG.disponible, AG.leer = (lambda: "k"), (lambda k: True), (lambda *a, **k: ({"modelo": "m"}, ""))
_ctx = {"usuario": "ana", "grupo": "empA", "nombre": "Ana", "rol": "field", "acciones": []}
_dice = CT._ofrecer_credito(_lid, P.get_project(pid), "Installed the landing door panels on levels 5 and 6", None, _ctx)
_t = json.dumps(_ctx["acciones"], ensure_ascii=False, default=str)
chk("la tarjeta del chat dice las plantas (2 of 8 levels, 25%)", "2 of 8 levels (25%)" in _t, (_dice, _t[:400]))
_ok, _m = CT._confirmar_credito({"project_id": pid, "log_id": _lid, "creditos": [[7, _PUE]]}, _ctx)
_c = credito_de(pid)
chk("⚠️ CAM-02 · el chat acredita las plantas que nombra el parte, no la actividad entera", _ok and float(_c["Pct"]) == 25 and _c["Levels"] == "5,6", (_ok, _m, _c))
_ok, _l2 = DL.crear(pid, "empA", "Door panels on levels 7 and 8", "ana")
_seg[0]["pruebas"] = ["Door panels on levels 7 and 8"]
_ok, _m = CT._confirmar_credito({"project_id": pid, "log_id": _l2, "creditos": [[7, _PUE]]}, _ctx)
_c = credito_de(pid)
_p = {r["ID"]: r for r in DL.partes(pid)}
chk("…y el siguiente suma las suyas", _ok and float(_c["Pct"]) == 50 and _c["Levels"] == "5,6,7,8" and _c["Note"] == _l2, (_ok, _m, _c))
chk("⚠️ CAM-13 · el primer parte sigue diciendo que acreditó 1 (la nota es ya la del segundo)", len(SP.de_parte(pid, _lid, _p[_lid]["Proposals"])) == 1
    and len(SP.de_parte(pid, _l2, _p[_l2]["Proposals"])) == 1, (_p[_lid]["Proposals"], SP.creditos(pid)))
SP.acreditar(pid, "empA", P.get_project(pid), [{"etapa": 7, "actividad": _PUE, "pct": 0}], quien="ofia")
chk("…y si se desmarca, ya no lo cuenta", SP.de_parte(pid, _lid, _p[_lid]["Proposals"]) == [])
SP.acreditar(pid, "empA", P.get_project(pid), [{"etapa": 7, "actividad": _PUE, "pct": 100, "nota": _lid}], quien="ana", origen=SP.PARTE)
_ok, _m = DL.borrar(_lid, "ana")
chk("⚠️ CAM-07 · un parte confirmado que acreditó avance no se borra: se dice qué hay que desmarcar", not _ok and _PUE in _m
    and any(r["ID"] == _lid for r in L[LA].h["DailyLogs"].dicts()), (_ok, _m))
SP.borrar(pid, 7, _PUE, "empA", P.get_project(pid), "ana")
_ok, _m = DL.borrar(_lid, "ana")
chk("…desmarcado, sí", _ok, _m)
_d0 = SP.de_parte
SP.de_parte = lambda *a, **k: 1 / 0
_ok, _m = DL.borrar(_l2, "ana")
SP.de_parte = _d0
chk("sin poder mirar qué acreditó, no se borra", not _ok and any(r["ID"] == _l2 for r in L[LA].h["DailyLogs"].dicts()), _m)

_AUTH_C = {"usuario": "ana", "rol": "field", "grupo": "empA", "nombre": "Ana", "token": "t"}
pid = obra("Log", plan=False, acts=A5)
_GD = """
import streamlit as st
from core import daily_log_ui as D, flash
flash.mostrar()
D.render_campo(st.session_state["pid"], "empA", "ana")
"""
soy("ana", "field")
at = AppTest.from_string(_GD, default_timeout=120)
at.session_state["auth"], at.session_state["pid"] = _AUTH_C, pid
at.run()
_ayer = clock.today("empA") - timedelta(days=1)
_kd = lambda: next(d for d in at.date_input if "_dl_dia_" in str(d.key))      # noqa: E731
_b = lambda x: next(b for b in at.button if str(b.key).startswith(x))         # noqa: E731
_kd().set_value(_ayer).run()
at.text_area[0].set_value("Lo de ayer").run()
_b("fld_dl_save_").click().run()
_dic = textos(at)
at.text_area[0].set_value("Lo de hoy").run()
_b("fld_dl_save_").click().run()
_g = {r["Text"]: r["Date"] for r in L[LA].h["DailyLogs"].dicts() if r["ProjectID"] == pid}
chk("⚠️ CAM-03 · la fecha de «It is not for today» es de ESE parte: el siguiente sale con la de hoy", not at.exception
    and _g == {"Lo de ayer": _ayer.isoformat(), "Lo de hoy": clock.today("empA").isoformat()}, ([e.value for e in at.exception], _g))
chk("…y al guardarlo se dice para qué día quedó", "Daily log saved for " + _ayer.strftime("%d/%m/%Y") in _dic, _dic[-300:])
_t0 = clock.today
clock.today = lambda *a, **k: _t0(*a, **k) + timedelta(days=1)
at.run()
chk("⚠️ CAM-03 · con la pantalla abierta de un día para otro, la fecha es la de hoy", _kd().value == _t0("empA") + timedelta(days=1), _kd().value)
clock.today = _t0
at.run()
_ids = [r["ID"] for r in L[LA].h["DailyLogs"].dicts() if r["ProjectID"] == pid and r["Text"] == "Lo de hoy"]
_b("fld_del_" + _ids[0]).click().run()
chk("⚠️ CAM-07 · «Delete» pregunta antes: el parte sigue en la hoja", any(r["ID"] == _ids[0] for r in L[LA].h["DailyLogs"].dicts())
    and "It cannot be undone" in textos(at), textos(at)[-300:])
_b("fld_delno_").click().run()
_b("fld_del_" + _ids[0]).click().run()
_b("fld_delsi_").click().run()
chk("…«Yes, delete it» lo borra; «Keep it» no", not any(r["ID"] == _ids[0] for r in L[LA].h["DailyLogs"].dicts()) and "Daily log deleted" in textos(at), textos(at)[:200])

# ═══════════════════ D · lo que debía empezar ═══════════════════
print("\n== D · INI-02/15 · lo que debía haber empezado ==")
from core import necesita_ui as NU, operaciones_ui as OU, projects_ui as PU   # noqa: E402
soy("ofia")
_hoy = clock.today("empA")


def _lab(n_):
    """El día laborable que queda `n_` días de plan antes de hoy."""
    d = _hoy
    while n_:
        d -= timedelta(days=1)
        n_ -= d.weekday() < 5
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


_4 = [{"nombre": x, "duracion": d, "peso": 1} for x, d in (("Prepping", 5), ("Plumbing", 3), ("Rails", 7), ("Car assembly", 5))]


def en_dia(dia, *avs):
    pid_ = obra(f"D{dia}{avs}", plan=False, acts=_4, inicio=_lab(dia).isoformat())
    for a_, v in zip(_4, avs):
        if v:
            pon(pid_, a_["nombre"], Progress=v, ActualStartDate=_lab(dia).isoformat(), **({"ActualEndDate": _lab(1).isoformat()} if v >= 100 else {}))
    ps = P.project_schedule(pid_)
    return ps, [x["nombre"] for x in PU._diagnostico(ps)["paradas"]], OU.siguiente(ps)


_ps, _pa, _sg = en_dia(10, 0, 0, 0, 0)
chk("⚠️ INI-02 · el día 10 sin empezar nada: faltan las tres, y la primera es la causa", _ps["today_day"] == 10 and _pa == ["Prepping", "Plumbing", "Rails"]
    and _sg["actividad"] == "Prepping" and _sg["n"] == 3, (_ps["today_day"], _pa, _sg))
_, _pa, _sg = en_dia(18, 100, 0, 100, 0)
chk("⚠️ una SALTADA sale aunque su ventana ya pasara", _pa == ["Plumbing", "Car assembly"], _pa)
_, _pa, _sg = en_dia(25, 0, 0, 0, 0)
chk("⚠️ una obra sin empezar y fuera de fecha NO dice «Last steps» en verde", len(_pa) == 4 and _sg["tono"] == "rojo", (_pa, _sg))
_, _pa, _sg = en_dia(18, 100, 100, 50, 0)
chk("una EMPEZADA que se retrasa no es «no ha empezado»", _pa == ["Car assembly"], _pa)
_, _pa, _sg = en_dia(12, 100, 100, 10, 0)
chk("…ni una empezada que va lenta y aún está en su ventana", _pa == [], _pa)
_, _pa, _sg = en_dia(8, 100, 100, 0, 0)
chk("la que empieza HOY no es un retraso ni «Last steps»", _pa == [] and "Rails" in _sg["texto"] and _sg["tono"] != "verde", (_pa, _sg))
_, _pa, _sg = en_dia(8, 100, 100, 100, 100)
chk("con todo hecho, «Last steps»", _sg == {"texto": "Last steps", "tono": "verde"}, _sg)
_ps, _pa, _sg = en_dia(10, 0, 0, 0, 0)
_f = [{"pid": "PRJ-0001", "nombre": "Darling Park", "sig": _sg, "ps": _ps}, {"pid": "PRJ-0002", "nombre": "Otra", "sig": {"tono": ""}, "ps": None}]
_it = {x["slug"]: x for x in OU.revisar("empA", _f, {})[0]}
chk("INI-15 · el Home cuenta ACTIVIDADES: «3 activities should have started»", "3 activities should have started" in _it["paradas"]["frase"], _it["paradas"]["frase"])
_GPA = """
import streamlit as st
from core import necesita_ui as NU
NU._p_paradas(st.session_state["c"], "empA", "opsn_paradas_x", eq={})
"""
at = AppTest.from_string(_GPA, default_timeout=120)
at.session_state["auth"], at.session_state["c"] = _AUTH, _f[0]
at.run()
chk("…y al desplegarla las nombra todas", not at.exception and "Prepping" in textos(at) and "Also not started: Plumbing, Rails" in textos(at),
    ([e.value for e in at.exception], textos(at)))

# ═══════════════════ E · pausas, edificios y línea base ═══════════════════
print("\n== E · DAT-10/12/14 PRB-07 · el plan ==")
pid = obra("Paused", plan=False, acts=_4, inicio=_lab(80).isoformat())
if "AuditTrail" not in L[LA].h:
    L[LA].pon("AuditTrail", auditoria.HEADERS)
_au = L[LA].h["AuditTrail"]


def cambio(dia, **c):
    _au.append_row([str({"ID": f"AUD-{len(_au.filas)}", "Group": "empA", "Date": f"{dia.isoformat()} 09:00:00", "User": "ofia", "Entity": "proyecto", "EntityID": pid,
                         "ChangesJSON": json.dumps(c)}.get(h, "")) for h in auditoria.HEADERS])


cambio(_lab(70), Status=["In progress", "On hold"])
cambio(_lab(25), Status=["On hold", "In progress"])
limpia_caches()
_d1 = P.project_schedule(pid)["today_day"]
for i in range(205):
    cambio(_lab(20), Progress=[str(i), str(i + 1)])
limpia_caches()
_d2 = P.project_schedule(pid)["today_day"]
chk("⚠️ DAT-10 · con 200 cambios más, la pausa del principio sigue contando", _d1 == _d2 and _d1 < 45, (_d1, _d2))
chk("la lista de cambios que se ENSEÑA sigue con su tope", len(auditoria.historial(entidad="proyecto", entidad_id=pid)) == 200)

L = monta()
soy("ofia")
L[LA].pon("Groupings", P.GROUPINGS_HEADERS, {"ID": "AGR-0001", "Group": "empA", "Name": "Building"})
_vie = _lab(5)
while _vie.weekday() != 4:
    _vie -= timedelta(days=1)
_ids = []
_sab = _vie + timedelta(days=1)                                                # acabado en SÁBADO: ese día, no el laborable de al lado
for i, dfin in enumerate((_vie - timedelta(days=1), _sab, None), 1):
    p_ = obra(f"Lift {i}", plan=False, acts=_4, inicio=_lab(40).isoformat(), agrupacion_id="AGR-0001", peso_agrupacion=1)
    _ids.append(p_)
    if dfin:
        for a_ in _4:
            pon(p_, a_["nombre"], Progress=100, ActualStartDate=_lab(40).isoformat(), ActualEndDate=dfin.isoformat())
        P._recompute_project_avance(p_)
P.update_project(_ids[2], {"Status": "Cancelled", "ManualStatus": "Cancelled"})
limpia_caches()
_pj = P.grouping_projection("AGR-0001", "empA")
chk("⚠️ PRB-07 · un ascensor cancelado no marca la entrega del edificio", _pj["critico"] == "Lift 2" and _pj["canceladas"] == ["Lift 3"], _pj)
chk("⚠️ DAT-12 · la entrega es el día en que se acabó el último (el sábado, no el jueves ni el viernes)", _pj["fecha"] == _sab, (_pj["fecha"], _sab))
_pg = P.grouping_progress("AGR-0001")
chk("⚠️ PRB-07 · …ni impide que el edificio llegue al 100 %", _pg["avance"] == 100 and _pg["n_proyectos"] == 2 and _pg["canceladas"] == 1, _pg)
_cv = P.grouping_curve("AGR-0001", "empA")
chk("…ni cuenta en la curva del conjunto (contándola, no pasaría del 67 %)", _cv and max(x for x in _cv["real"] if x is not None) > 90, _cv.get("real", [])[-5:] if _cv else _cv)
at = AppTest.from_string("""
import streamlit as st
from core import projects as P, projects_ui as PU
PU._cartera_agrupaciones(P.list_groupings(grupo="empA"), "empA")
PU._dashboard_agrupacion(P.list_groupings(grupo="empA")[0], "empA")
""", default_timeout=120)
at.session_state["auth"] = _AUTH
at.run()
_lb = next((str(b.label) for b in at.button if "Building" in str(b.label)), "")
_f2 = _sab.strftime("%d/%m/%Y")
chk("la tarjeta y el panel dicen lo mismo (2 lifts, 100 %, esa fecha), y el panel nombra la que no cuenta", not at.exception and "2 lifts" in _lb and "100%" in _lb and _f2 in _lb
    and _f2 in textos(at) and "Cancelled, not counted" in textos(at) and "Lift 3" in textos(at), ([e.value for e in at.exception], _lb, textos(at)[:500]))
pid = obra("Exact", plan=False, acts=[{"nombre": "A", "duracion": 5, "peso": 1}], inicio=(_vie - timedelta(days=4)).isoformat())
pon(pid, "A", Progress=100, ActualStartDate=(_vie - timedelta(days=4)).isoformat(), ActualEndDate=_vie.isoformat())
_px = P.project_schedule(pid)["proj"]
chk("⚠️ DAT-12 · una obra que acaba en su último día va clavada, no un día adelantada", _px["fecha_cadena"] == _vie and _px["dias_cadena"] == 0, (_px["fecha_cadena"], _px["dias_cadena"]))

pid = obra("Base", plan=False, acts=_4)
_ok, _m = P.fijar_baseline(pid, "ofia")
_b1 = json.loads(next(r for r in L[LA].h["Projects"].dicts() if r["ID"] == pid)["BaselineJSON"])
_ok2, _ = P.fijar_baseline(pid, "ofia")
_b2 = json.loads(next(r for r in L[LA].h["Projects"].dicts() if r["ID"] == pid)["BaselineJSON"])
chk("la línea base se fija y, al volver a fijarla, conserva la original", _ok and _ok2 and _b1.get("original") and _b2.get("original") == _b1.get("original") and _b2.get("historial"),
    (_ok, _m, list(_b2)))
_fila = next(f for f in L[LA].h["Projects"].filas if f[0] == pid)
_i = P.PROJECTS_HEADERS.index("BaselineJSON")
_fila[_i] = "{rota"
limpia_caches()
_ok, _m = P.fijar_baseline(pid, "ofia")
chk("⚠️ DAT-14 · con la guardada ilegible no se escribe a ciegas (se perdería la original)", not _ok and _fila[_i] == "{rota" and "nothing was changed" in _m, (_ok, _m))
chk("…y se lee en la misma pasada que se escribe, bajo el cerrojo", "sobre={\"BaselineJSON\": _con}" in fuente("core/projects.py")
    and "pws.cell(" not in fuente("core/projects.py"))

print()
if fallos:
    print("FALLOS: " + " · ".join(fallos) + "  (%d comprobaciones)" % n)
    sys.exit(1)
print("TODO OK  (%d comprobaciones)" % n)
