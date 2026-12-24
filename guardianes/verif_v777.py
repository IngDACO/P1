# -*- coding: utf-8 -*-
"""v777 · 9ª de la auditoría del 22/12/2026: el tablero, los trabajos y las rutas.

PLA-03/04 la celda, por el ID de su obra y sin perder lo que ya tiene. PLA-05/06 unas vacaciones aprobadas no se pisan ni se copian.
PLA-07 «Edit details» no toca el precio pactado. PLA-08 PRA-09 si el tablero no se escribió, se dice. PRA-08 PLA-10 lo pasado y las
notas se quedan. PLA-11 quien ya no entra no se ofrece. PLA-12/19 la ruta, por la hora y con todas sus paradas. PLA-13 un corte de
red no es «esa dirección no existe». PLA-14 (D9) a la cuadrilla se le avisa una vez. PLA-15 (D8) los demás ven «Leave», no la baja.
PLA-16/20/21/23, PRA-15/16. Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import json
import os
import re
import sys
from datetime import date, timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MAESTRO, MUNDO, limpia_caches, monta, soy         # noqa: E402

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


from core import (auth, ausencias as AU, catalogo as CAT, chat_tools as CT, clock, edicion as ED, finance as F, jobs as J, location_ui as LU,       # noqa: E402
                  notify, projects as P, projects_ui as PU, roster as R, roster_ui as RU, route_ui as RT)
_AV = []


def _notifica(u, s, ls=None, *a, **k):
    _AV.append((str(u), str(s), " ".join(str(x) for x in ls or [])))
    return {"email": True, "telegram": False}


notify.notify_user = _notifica
monta()                                                                       # antes de nada: `clock` lee la zona de «Groups»
HOY = clock.today("empA")
LUN = HOY - timedelta(days=HOY.weekday()) + timedelta(days=7)                 # el lunes que viene
ANT = LUN - timedelta(days=7)
_WK = LUN.strftime("%Y%m%d")
_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
_AL, _SL = ({"items": [{"a": "LEAVE", "i": "", "f": ""}], "nota": x} for x in ("Annual leave · AUS-0010", "Sick leave · AUS-0009"))
_5 = ["lun", "mar", "mie", "jue", "vie"]
L = {}


def ob(pid, i="07:00", f="15:30", nota=""):
    return {"items": [{"a": pid, "i": i, "f": f}], "nota": nota}


def mundo(proys=(), trabajos=(), gente=(), **semanas):
    """El mundo falso con más obras, trabajos y gente. `semanas` = {usuario: {lunes ISO: celdas} o celdas de LUN}."""
    global L
    L = monta()
    soy("ofia")
    _AV.clear()
    for p in proys:
        L[LA].h["Projects"].filas.append([str(dict({"Group": "empA", "Status": "In progress", "Type": "Installation", "FieldAssigned": "", "Client": "C"}, **p).get(h, ""))
                                          for h in P.PROJECTS_HEADERS])
    L[LA].pon(J.TIPOS_SHEET, J.TIPOS_HEADERS)
    for g in gente:
        L[MAESTRO].h["Login"].filas.append([str(dict({"Role": "field", "Active": "SI", "Group": "empA"}, **g).get(h, "")) for h in auth.LOGIN_HEADERS])
    fs, i = [], 0
    for u, d in semanas.items():
        d = d if all(re.match(r"\d{4}-", k) for k in d) and d else {LUN.isoformat(): d}
        for w, c in d.items():
            i += 1
            fs.append({"ID": f"ROS-{i}", "Group": "empA", "Week": w, "User": u, "DataJSON": json.dumps(c)})
    L[LA].pon("Roster", R.ROSTER_HEADERS, *fs)
    limpia_caches()


def sem(u, lunes=None):
    limpia_caches()
    return R.get_semana("empA", lunes or LUN).get(u, {})


def asigs(u, d, lunes=None):
    return R._norm_cell(sem(u, lunes).get(d))["asigs"]


_GT = '''
import streamlit as st
from datetime import date
from core import roster as R, roster_ui as RU, flash
flash.mostrar()
L_ = date.fromisoformat(st.session_state["lun"])
_d = R.get_semana("empA", L_)
RU._tablero_editable("empA", L_, RU._staff("empA", _d), _d, R.trabajos_idx("empA"), dias=["lun", "mar", "mie", "jue", "vie"])
'''


def tablero():
    at_ = AppTest.from_string(_GT, default_timeout=120)
    at_.session_state["auth"], at_.session_state["lun"] = _AUTH, LUN.isoformat()
    return at_.run()


def abre(at_, u, d):
    at_.session_state[RU._clave_celda(_WK, at_.session_state["_ros_pop_gen"] if "_ros_pop_gen" in at_.session_state else 0, u, d)] = True
    return at_.run()


def ctl(at_, tipo, pre, u, d):
    return next(w for w in getattr(at_, tipo) if str(w.key or "").startswith(f"{pre}_{ED.clave(_WK, u, d)}"))


# ═══════════════════ A · la celda ═══════════════════
print("\n== A · PLA-03/04/05/16 · la celda del tablero ==")
_H = [{"ID": "PRJ-0002", "Name": "Harbour Tower"}, {"ID": "PRJ-0003", "Name": "Harbour Tower"}]
mundo(_H, ana={"mie": ob("PRJ-0002")})
at = abre(tablero(), "ana", "mie")
_op = ctl(at, "multiselect", "pva", "ana", "mie")
chk("⚠️ PLA-03 · dos obras con el mismo nombre son dos opciones, con su ID", {"Harbour Tower (PRJ-0002)", "Harbour Tower (PRJ-0003)"} <= set(_op.options) and len(set(_op.options)) == len(_op.options), _op.options)
chk("…y la celda enseña la SUYA", _op.value == ["Harbour Tower (PRJ-0002)"], _op.value)
ctl(at, "text_input", "pvn", "ana", "mie").input("ute 2").run()
ctl(at, "button", "pvs", "ana", "mie").click().run()
_acc = {p["ID"]: p["FieldAssigned"] for p in L[LA].h["Projects"].dicts()}
chk("⚠️ …guardar una nota no la cambia por la otra (pasaba a PRJ-0003, y se le daba acceso a ella)", asigs("ana", "mie") == ["PRJ-0002"] and _acc["PRJ-0003"] == "" and "ana" in _acc["PRJ-0002"], (sem("ana"), _acc))
chk("PLA-14 · al entrar en una obra desde el tablero se le avisa, una vez", [(u, "assigned" in s) for u, s, _x in _AV] == [("ana", True)], _AV)
at = abre(tablero(), "ana", "mie")
_AV.clear()
ctl(at, "text_input", "pvn", "ana", "mie").input("ute 3").run()
ctl(at, "button", "pvs", "ana", "mie").click().run()
chk("…y no otra vez con cada cambio", _AV == [], _AV)

_job = {"ID": "JOB-0001", "Name": "Rails", "Type": "Delivery", "Status": "Done", "StartDate": LUN.isoformat(), "FieldAssigned": "bob", "JobJSON": json.dumps({"franja": ["07:00", "09:00"]})}
mundo([{"ID": "PRJ-0004", "Name": "Old Tower", "Status": "Completed", "Progress": "100"}, _job],
      bob={"mar": {"items": [{"a": "JOB-0001", "i": "07:00", "f": "09:00"}, {"a": "PRJ-0001", "i": "09:30", "f": "15:30"}], "nota": ""}, "lun": ob("PRJ-0004")})
at = abre(tablero(), "bob", "mar")
ctl(at, "text_input", "pvn", "bob", "mar").input("ute 3").run()
ctl(at, "button", "pvs", "bob", "mar").click().run()
_c = R._norm_cell(sem("bob").get("mar"))
chk("⚠️ PLA-04 · guardar una nota no se lleva el trabajo ya hecho de ese día", _c["asigs"] == ["JOB-0001", "PRJ-0001"] and _c["nota"] == "ute 3" and (_c["items"][0]["ini"], _c["items"][0]["fin"]) == ("07:00", "09:00"), _c)
at = abre(tablero(), "bob", "lun")
_op = ctl(at, "multiselect", "pva", "bob", "lun")
ctl(at, "text_input", "pvn", "bob", "lun").input("x").run()
ctl(at, "button", "pvs", "bob", "lun").click().run()
chk("⚠️ …ni una obra terminada", asigs("bob", "lun") == ["PRJ-0004"], sem("bob"))
at = abre(tablero(), "ana", "lun")
chk("…pero para asignar a otra persona, no se ofrece", not [o for o in ctl(at, "multiselect", "pva", "ana", "lun").options if "Old Tower" in o or "JOB-0001" in o], ctl(at, "multiselect", "pva", "ana", "lun").options)

mundo(bob={"jue": _AL, "vie": _AL, "mar": {"items": [{"a": "OFF"}], "nota": ""}})
# v787 · quién está de vacaciones lo dice Absences, no la marca del tablero: la ausencia, también en su hoja
L[LA].pon("Absences", AU.HEADERS, {"ID": "AUS-0010", "Group": "empA", "User": "bob", "Name": "Bob", "Type": AU.VACACIONES, "Days": "2", "Status": AU.APROBADA,
                                   "From": (LUN + timedelta(days=3)).isoformat(), "To": (LUN + timedelta(days=4)).isoformat()})
limpia_caches()
at = abre(tablero(), "bob", "mie")
_op = ctl(at, "multiselect", "pva", "bob", "mie")
_op.set_value([o for o in _op.options if "Torre de A" in o]).run()
next(c for c in at.checkbox if str(c.key).startswith("pvwa_")).check().run()
ctl(at, "button", "pvs", "bob", "mie").click().run()
_s = sem("bob")
chk("⚠️ PLA-05 · «The whole week» no pisa unas vacaciones aprobadas ni un OFF", _s["jue"] == _AL and _s["vie"] == _AL and R._norm_cell(_s["mar"])["asigs"] == ["OFF"]
    and asigs("bob", "lun") == asigs("bob", "mie") == ["PRJ-0001"], _s)
_t = textos(at)
chk("⚠️ …y dice cuáles se quedaron como estaban, y por qué", "these days were left as they were" in _t and "Annual leave · AUS-0010" in _t and "OFF" in _t, _t[:500])
# v788 · la pantalla ya se las salta; si se aprueban mientras tanto (la pantalla no lo sabe), las para el motor y las apunta
_viejo, _salt = {"bob": {**sem("bob")}}, []
_viejo["bob"].pop("jue")
_ok, _ = RU._guardar_celda("empA", LUN, "bob", _viejo, ["mie", "jue"], [{"asig": "PRJ-0001"}], "", visto="mie", saltados=_salt)
chk("⚠️ PLA-05 · unas vacaciones aprobadas mientras se planificaba no se pisan al guardar", _ok and _salt == ["jue"] and sem("bob")["jue"] == _AL, (_salt, sem("bob")))
at = abre(tablero(), "bob", "mie")
_dd = ctl(at, "multiselect", "pvw", "bob", "mie")
_dd.set_value([o for o in _dd.options if o[:3] in ("Wed", "Thu")]).run()
ctl(at, "text_input", "pvn", "bob", "mie").input("ute 7").run()
ctl(at, "button", "pvs", "bob", "mie").click().run()
_s, _t = sem("bob"), textos(at)
chk("⚠️ …ni eligiéndolas a mano entre los días, y también se dice", _s["jue"] == _AL and R.celda({"bob": _s}, "bob", "mie")["nota"] == "ute 7"
    and "these days were left as they were" in _t and "Annual leave · AUS-0010" in _t, (_s, _t[:400]))
at = abre(tablero(), "bob", "jue")
chk("⚠️ en un día de vacaciones aprobadas lo dice y no deja guardar sin confirmarlo", "Approved leave" in textos(at) and ctl(at, "button", "pvs", "bob", "jue").disabled, textos(at)[:500])
next(c for c in at.checkbox if str(c.key).startswith("pvau_")).check().run()
_op = ctl(at, "multiselect", "pva", "bob", "jue")
_op.set_value([o for o in _op.options if "Torre de A" in o]).run()
ctl(at, "button", "pvs", "bob", "jue").click().run()
chk("…confirmado, sí", asigs("bob", "jue") == ["PRJ-0001"], sem("bob"))

chk("⚠️ PLA-16 · un turno de noche choca con otro igual, y con lo que haya de noche", RU._solapa("22:00", "06:00", "22:00", "06:00") and RU._solapa("22:00", "06:00", "21:00", "23:00") and not RU._solapa("22:00", "06:00", "07:00", "15:30")
    and not RU._solapa("07:00", "11:00", "11:00", "15:00") and RU._solapa("", "", "07:00", "11:00"))
mundo(ana={"mie": ob("PRJ-0001")})
at = abre(tablero(), "ana", "mie")
_ti = [w for w in at.time_input if str(w.key).startswith("pvf_")][0]
from datetime import time as _hora                                            # noqa: E402
_ti.set_value(_hora(6, 0)).run()
chk("⚠️ …una franja nueva al revés no se guarda, y se dice", ctl(at, "button", "pvs", "ana", "mie").disabled and "ends before it starts" in textos(at), textos(at)[-300:])
_GA = '''
import streamlit as st
from datetime import date
from core import roster as R, roster_ui as RU, flash
flash.mostrar()
RU._asignacion_inteligente("empA", date.fromisoformat(st.session_state["lun"]), RU._staff("empA", R.get_semana("empA", date.fromisoformat(st.session_state["lun"]))), R.trabajos_idx("empA"))
'''


def asignar(**ss_):
    a = AppTest.from_string(_GA, default_timeout=120)
    a.session_state["auth"], a.session_state["lun"] = _AUTH, LUN.isoformat()
    for k, v in dict({"ai_prj": "PRJ-0001", "ai_dias": ["mie"]}, **ss_).items():
        a.session_state[k] = v
    return a.run()


at = asignar(ai_ini=_hora(15, 30), ai_fin=_hora(7, 0))
chk("⚠️ …ni «Assign» ofrece a nadie como libre con ella", not [m for m in at.multiselect if m.key == "ai_pick"] and "ends before it starts" in textos(at), textos(at)[-300:])

# ═══════════════════ B · copiar la semana ═══════════════════
print("\n== B · PLA-06 · «Copy previous week» ==")
_jb = {"ID": "JOB-0002", "Name": "Cages", "Type": "Delivery", "Status": "Scheduled", "StartDate": LUN.isoformat(), "FieldAssigned": "bob"}
_a, _b = ANT.isoformat(), LUN.isoformat()
_CRIS = {"User": "cris", "Name": "Cris"}
mundo([_jb], gente=[_CRIS], ana={_a: {"lun": ob("PRJ-0001"), "jue": _SL, "vie": _SL}}, bob={_a: {d: ob("PRJ-0001") for d in _5}, _b: {"lun": _AL, "mar": _AL, "mie": ob("JOB-0002", "13:00", "16:00")}},
      cris={_a: {"lun": ob("PRJ-0001")}, _b: {"lun": ob("PRJ-0001"), "mar": ob("PRJ-0001", nota="ute")}})
_GC = '''
import streamlit as st
from datetime import date
from core import roster as R, roster_ui as RU, flash
flash.mostrar()
L_ = date.fromisoformat(st.session_state["lun"])
_d = R.get_semana("empA", L_)
RU._confirmar_copia("empA", L_, RU._staff("empA", _d), _d)
'''
at = AppTest.from_string(_GC, default_timeout=120)
at.session_state["auth"], at.session_state["lun"] = _AUTH, LUN.isoformat()
at.run()
_t = textos(at)
chk("⚠️ la confirmación dice a quién se le respetan sus días y qué baja no se copia; «replace» solo a quien pierde algo", re.search(r"stay as they are: Bob", _t) and re.search(r"previous week is not copied: Ana", _t)
    and re.search(r"will \*\*replace\*\*[^:]*: Cris\.", _t), _t)
at.button(key="ros_copy_si").click().run()
_an, _bo = sem("ana"), sem("bob")
chk("⚠️ PLA-06 · la baja de la semana pasada no pasa a esta", R._norm_cell(_an.get("lun"))["asigs"] == ["PRJ-0001"] and "jue" not in _an and "vie" not in _an, _an)
chk("⚠️ …unas vacaciones aprobadas se quedan, y los demás días se copian", _bo["lun"] == _AL and _bo["mar"] == _AL and R._norm_cell(_bo["jue"])["asigs"] == ["PRJ-0001"], _bo)
chk("⚠️ …y el trabajo que ya tenía puesto sigue ahí, con su hora, junto a la obra", [(i["asig"], i["ini"]) for i in R._norm_cell(_bo["mie"])["items"]] == [("PRJ-0001", "07:00"), ("JOB-0002", "13:00")], _bo.get("mie"))
MUNDO.no_escribe = {"Roster"}
_ok, _m = R.copiar_semana("empA", ANT, LUN)
MUNDO.sano()
chk("si no se pudo escribir, no dice «copied»: dice a quién le falta", not _ok and "could not be saved" in _m and "ana" in _m, _m)

# ═══════════════════ C · poner y quitar una obra ═══════════════════
print("\n== C · PLA-10 PRA-08/09/16 · poner y quitar del tablero ==")
mundo(ana={"jue": {"items": [], "nota": "doctor 10:00"}})
_r = R.autopoblar_proyecto("empA", "PRJ-0001", ["ana"], LUN, LUN + timedelta(days=4))
_c = R._norm_cell(sem("ana").get("jue"))
chk("⚠️ PLA-10 · un día que solo tenía una nota se llena SIN perderla", _r["llenadas"] == 5 and _c["asigs"] == ["PRJ-0001"] and _c["nota"] == "doctor 10:00", (_r, _c))
for _q, _pone in (("leer", lambda: MUNDO.sueltas_caidas.add("Roster")), ("escribir", lambda: MUNDO.no_escribe.add("Roster"))):
    mundo(ana={"lun": ob("PRJ-0001")})
    _pone()
    _r = (R.limpiar_proyecto("empA", "PRJ-0001"), R.autopoblar_proyecto("empA", "PRJ-0001", ["bob"], LUN, LUN).get("error"),
          R.anadir_trabajo("empA", "JOB-0001", ["bob"], LUN, LUN).get("error"))
    MUNDO.sano()
    chk("⚠️ PRA-09 · sin poder %s el tablero, lo dicen (devolvían 0, como «no había nada»)" % _q, _r == (None, True, True), _r)
mundo(ana={})
chk("…y sin nada que hacer, no es un error", R.limpiar_proyecto("empA", "PRJ-0009") == 0 and "error" not in R.autopoblar_proyecto("empA", "PRJ-0001", [], LUN, LUN))

_GP = '''
import streamlit as st
from datetime import date, timedelta
from core import projects_ui as PU, roster_ui as RU, flash, projects as P
ss = st.session_state
flash.mostrar()
if ss.get("que"):
    q = ss.pop("que")
    if q[0] == "agenda":
        PU._autoagenda("empA", "PRJ-0001", q[1], q[2], q[3], q[4], al_flash=True)
    elif q[0] == "libera":
        (PU._liberar_tablero_obra if q[1] else RU._liberar_cerrada)("empA", "PRJ-0001")
    elif q[0] == "datos":
        prj = P.get_project("PRJ-0001")
        PU._guardar_datos_obra("PRJ-0001", "empA", prj, q[1], q[2], cierre=q[3], liberar=q[4])
    st.rerun()
'''


def corre(*que):
    a = AppTest.from_string(_GP, default_timeout=120)
    a.session_state["auth"], a.session_state["que"] = _AUTH, que
    return a.run()


_hace, _d = HOY - timedelta(days=7), R.DIAS_TODOS[HOY.weekday()]
_lu0, _luh = R.lunes_de(_hace), R.lunes_de(HOY)
mundo(ana={_lu0.isoformat(): {_d: ob("PRJ-0001")}, _luh.isoformat(): {_d: ob("PRJ-0001")}, LUN.isoformat(): {"lun": ob("PRJ-0001")}})
at = corre("agenda", [], ["ana"], None, None)
chk("⚠️ PRA-08 · quitar a alguien de una obra lo saca desde HOY: los días que ya trabajó se quedan", asigs("ana", _d, _lu0) == ["PRJ-0001"] and asigs("ana", _d, _luh) == [] and asigs("ana", "lun") == []
    and "2 day(s) cleared from today" in textos(at), (sem("ana", _lu0), sem("ana", _luh), textos(at)))
mundo(ana={LUN.isoformat(): {"lun": ob("PRJ-0001")}})
MUNDO.no_escribe = {"Roster"}
at = corre("agenda", ["bob"], ["ana"], LUN, LUN)
_t = " ".join(str(e.value) for e in at.error)
chk("⚠️ PRA-09 · si no se pudo, dice que nadie quedó planificado y quién sigue en ella", "nobody was planned" in _t and "Ana is still planned on this project" in _t, _t or textos(at))
for _x in (True, False):
    at = corre("libera", _x)
    chk("⚠️ PRA-09 · «Free it on the board» que falla no lleva un tic con «0 day(s)» (%s)" % ("la obra" if _x else "el Radar"), any("still on it" in str(e.value) for e in at.error) and not at.success, textos(at))
MUNDO.sano()
_ctx = {"nombre": "Torre de A", "asignados": ["ana", "bob", "cris"], "actuales": ["ana", "bob"], "cliente": "C", "ubic": "", "f_ini": HOY.isoformat(), "f_fin": (LUN + timedelta(days=4)).isoformat(), "ind": ""}
import inspect                                                                # noqa: E402
_sig = list(inspect.signature(PU._guardar_datos_obra).parameters)
chk("(la firma que uso es la de la app)", _sig[:5] == ["pid", "grupo", "prj", "campos", "ctx"] and {"cierre", "liberar"} <= set(_sig), _sig)
for _est, _dias in (("On hold", 0), ("", 5)):
    mundo(gente=[_CRIS])
    _i = P.PROJECTS_HEADERS.index
    L[LA].h["Projects"].filas[0][_i("ManualStatus")] = _est
    limpia_caches()
    at = corre("datos", {}, _ctx, "", False)
    _t = textos(at)
    if _est:
        chk("⚠️ PRA-16 · añadir gente a una obra ya en pausa no la planifica, y se dice", sem("cris") == {} and "The project is stopped, so nobody was put on the board" in _t and "cris" in L[LA].h["Projects"].dicts()[0]["FieldAssigned"], (sem("cris"), _t))
    else:
        chk("…en marcha, sí", len(sem("cris")) == 5, (sem("cris"), _t))
MUNDO.no_escribe = {"Roster"}
at = corre("datos", {"ManualStatus": "On hold", "Status": "On hold"}, dict(_ctx, asignados=["ana", "bob"]), "On hold", True)
MUNDO.sano()
chk("⚠️ PRA-09 · pausar con «Take it off the board» que falla: sale el aviso que estaba escrito y no saltaba", "The board could not be cleared" in textos(at), textos(at))

# ═══════════════════ D · la gente ═══════════════════
print("\n== D · PLA-11/15/20 PRA-15 · quién sale y qué se ve de él ==")
_MEI = [{"User": "mchen", "Name": "Mei Chen"}, {"User": "mchen2", "Name": "Mei Chen"}]
_EXE = [{"User": "exe", "Name": "Exe", "Active": "NO"}, {"User": "exo", "Name": "Exo", "Active": "NO"}]
mundo(gente=_MEI + _EXE, exo={"mar": ob("PRJ-0001")}, mchen={"mie": ob("PRJ-0001")})
_d = R.get_semana("empA", LUN)
chk("⚠️ PLA-11 · quien ya no entra no está en el tablero, salvo si tiene algo puesto esa semana", [u["User"] for u in RU._staff("empA", _d)] == ["ana", "bob", "mchen", "mchen2", "exo"] and [u["User"] for u in RU._staff("empA")] == ["ana", "bob", "mchen", "mchen2"],
    [u["User"] for u in RU._staff("empA", _d)])
chk("…y entonces se dice que ya no está activo", RU._etq(grupo="empA")["exo"] == "Exo (inactive)" and RU._etq(grupo="empA")["ana"] == "Ana", RU._etq(grupo="empA"))
at = asignar()
_ops = next(m for m in at.multiselect if m.key == "ai_pick").options
chk("⚠️ …«Assign» no lo sugiere", not [o for o in _ops if "Exo" in o or "Exe" in o] and [o for o in _ops if "Bob" in o], _ops)
chk("…ni para la cuadrilla de una obra o de un trabajo", PU._field_users("empA") == ["ana", "bob", "mchen", "mchen2"], PU._field_users("empA"))
_dd = RT.dia_de_ruta("empA", LUN + timedelta(days=2))
_en = [p["nombre"] for s in _dd["sitios"].values() for p in s["personas"]]
chk("⚠️ PLA-20 · dos «Mei Chen»: la ruta dice cuál va y cuál está libre", _en == ["Mei Chen (mchen)"] and "Mei Chen (mchen2)" in [x["nombre"] for x in _dd["free"]], (_en, _dd["free"]))
_rs = fuente("core/roster_ui.py")
chk("…y el Radar, la confirmación de copiar, «View the day» y las cifras", 'u.get("Name") or u.get("User", "")) for u in' not in _rs and '_nom = {u["User"]: (u.get("Name")' not in _rs and '", ".join((u.get("Name") or u["User"]) for u in libres' not in _rs
    and '_u["User"], _u.get("Name") or _u["User"],' not in _rs)

mundo(ana={"jue": _SL, "vie": {"items": [{"a": "PRJ-0001"}], "nota": "bring the ute"}}, bob={"lun": _AL})
_d, _ti = R.get_semana("empA", LUN), R.trabajos_idx("empA")
_h = {u: RU._grid_html(RU._staff("empA", _d), LUN, _d, _ti, u) for u in ("ana", "bob", "")}
chk("⚠️ PLA-15 · un compañero ve «Leave», no «Sick leave · AUS-0009»", "Sick leave" not in _h["bob"] and "AUS-0009" not in _h["bob"] and ">Leave" in _h["bob"], re.findall(r">([^<>]*[Ll]eave[^<>]*)<", _h["bob"]))
chk("…ella ve la suya entera, y él la de él", "Sick leave · AUS-0009" in _h["ana"] and "Annual leave · AUS-0010" in _h["bob"] and "Annual leave" not in _h["ana"])
chk("…las demás notas del tablero siguen a la vista", all("bring the ute" in x for x in _h.values()))
_pj = fuente("core/projects_ui.py")
chk("PRA-15 · el encargado guardado que ya no es de campo se queda en la lista, y se dice", _pj.count("_cmp_ed = _hi_fuera + _cmp_ed") == 1 and _pj.count("_ing0 = P.head_installers(prj)") == 1 and "not a field worker now" in _pj
    and "_us_loc = [u for u in P.head_installers(prj) if u not in _us_loc] + list(_us_loc)" in _pj)

# ═══════════════════ E · los trabajos ═══════════════════
print("\n== E · PLA-07/08/14/21 · los trabajos ==")


def tipo():
    return J.crear_tipo("empA", "Delivery", modo=J.MODO_AISLADO, prestart=False, creado_por="ofia")[1]


def job(jid):
    limpia_caches()
    return J.get(jid)


mundo()
_tid = tipo()
_AV.clear()
_av = []
_ok, _jid = J.crear("empA", _tid, "Rails to site", desde=LUN, hasta=LUN, h_ini="07:00", h_fin="09:00", direccion="1 George St", crew=["ana", "bob"], creado_por="ofia", avisos=_av)
chk("crear un trabajo lo pone en el tablero y lo dice sin avisos", _ok and asigs("ana", "lun") == [_jid] and _av == [], (_ok, _jid, _av))
chk("⚠️ PLA-14 · a cada uno de la cuadrilla, UN aviso con el día, la hora y el sitio", sorted(u for u, _s, _x in _AV) == ["ana", "bob"] and all("New job" in s and "07:00–09:00" in x and "George St" in x and LUN.strftime("%d/%m/%Y") in x for _u, s, x in _AV), _AV)
_AV.clear()
_mar = LUN + timedelta(days=1)
_ok, _m = J.programar(_jid, "ofia", LUN.isoformat(), LUN.isoformat(), "07:00", "09:00", ["ana", "bob"], avisos=_av)
chk("…guardar el mismo plan no avisa a nadie", _ok and _AV == [], _AV)
_ok, _m = J.programar(_jid, "ofia", _mar.isoformat(), _mar.isoformat(), "10:00", "12:00", ["bob", "cris"], avisos=_av)
chk("⚠️ …cambiado de día y de gente: a quien entra, a quien sigue y a quien sale, lo suyo a cada uno", {u: s.split(":")[0][2:] for u, s, _x in _AV} == {"cris": "New job", "bob": "Job changed", "ana": "Job no longer yours"} and len(_AV) == 3, _AV)
chk("⚠️ …y en el tablero, quitado de un día y puesto en el otro en UNA escritura", asigs("bob", "lun") == [] and asigs("bob", "mar") == asigs("cris", "mar") == [_jid] and asigs("ana", "lun") == [], (sem("ana"), sem("bob"), sem("cris")))
_AV.clear()
_ok, _m = J.cancelar(_jid, "ofia", "client closed", avisos=_av)
chk("⚠️ …cancelado, a todos los que iban, con el motivo", _ok and sorted(u for u, _s, _x in _AV) == ["bob", "cris"] and all("Job cancelled" in s and "client closed" in x for _u, s, x in _AV) and asigs("bob", "mar") == [], _AV)
mundo()
_tid = tipo()
_ay = HOY - timedelta(days=3)
_AV.clear()
J.crear("empA", _tid, "Ya pasó", desde=_ay, hasta=_ay, crew=["ana"], creado_por="ofia")
chk("de un trabajo cuyos días ya pasaron, a nadie", _AV == [], _AV)
_ok, _jid = J.crear("empA", _tid, "Cages", creado_por="ofia")
_AV.clear()
J.desde_tablero(_jid, "ana", [LUN], "ofia")
chk("⚠️ …puesto desde el tablero, a quien se puso", [(u, "New job" in s) for u, s, _x in _AV] == [("ana", True)] and "ana" in J.cuadrilla(job(_jid)), _AV)

# PLA-08
for _q, _pone in (("leer", lambda: MUNDO.sueltas_caidas.add("Roster")), ("escribir", lambda: MUNDO.no_escribe.add("Roster"))):
    mundo()
    _tid = tipo()
    R.get_semana("empA", LUN)
    L[LA].pon("Roster", R.ROSTER_HEADERS)
    limpia_caches()
    _av = []
    _pone()
    _ok, _jid = J.crear("empA", _tid, "Rails", desde=LUN, hasta=LUN, crew=["ana"], creado_por="ofia", avisos=_av)
    MUNDO.sano()
    chk("⚠️ PLA-08 · creado sin poder %s el tablero: el trabajo está, y se dice que NO en el tablero" % _q, _ok and sem("ana") == {} and len(_av) == 1 and "NOT on the board" in _av[0], (_ok, _jid, _av))
mundo()
_tid = tipo()
_ok, _jid = J.crear("empA", _tid, "Rails", desde=LUN, hasta=LUN, crew=["ana"], creado_por="ofia")
_n0 = len([1 for t_, _q in MUNDO.escrito if t_ == "Roster"])
_av = []
MUNDO.no_escribe = {"Roster"}
_ok, _m = J.programar(_jid, "ofia", _mar.isoformat(), "", "", "", ["ana"], avisos=_av)
MUNDO.sano()
chk("⚠️ PLA-08 · reprogramar con el tablero sin contestar: no se quita lo que había (desaparecía, con «Job scheduled.»), y se dice", _ok and asigs("ana", "lun") == [_jid] and len(_av) == 1 and "NOT on the board" in _av[0], (sem("ana"), _av))
_n0 = len([1 for t_, _q in MUNDO.escrito if t_ == "Roster"])
J.programar(_jid, "ofia", _mar.isoformat(), "", "", "", ["ana"])
chk("…y cuando contesta, quitar y poner es UNA escritura", asigs("ana", "lun") == [] and asigs("ana", "mar") == [_jid] and len([1 for t_, _q in MUNDO.escrito if t_ == "Roster"]) == _n0 + 1, (sem("ana"), MUNDO.escrito[-3:]))

_GJ = '''
import streamlit as st
from core import jobs_ui as JU, flash
flash.mostrar()
JU._hacer_pendiente("empA")
'''


def accion(**p):
    a = AppTest.from_string(_GJ, default_timeout=120)
    a.session_state["auth"], a.session_state["_job_accion"] = _AUTH, p
    return a.run()


MUNDO.no_escribe = {"Roster"}
at = accion(a="programar", jid=_jid, desde=LUN.isoformat(), hasta="", h1="", h2="", crew=["ana"], tablero=True)
MUNDO.sano()
chk("⚠️ …y la pantalla lo pone en ámbar, no solo con su tic", any("NOT on the board" in str(w.value) for w in at.warning), textos(at))

# PLA-21
J.marcar_hecho(_jid, "ofia", "ok")
J.cerrar(_jid, "ofia")
at = accion(a="reabrir", jid=_jid)
chk("⚠️ PLA-21 · un trabajo cerrado por error se puede reabrir", J.estado(job(_jid)) == J.EN_CURSO and "reopened" in textos(at), (J.estado(job(_jid)), textos(at)))
_js = fuente("core/jobs_ui.py")
chk("…con su botón en la ficha de uno cerrado", re.search(r'if est == J\.CERRADO:[^\n]*\n\s+if st\.button\(t\(":material/undo: Reopen"\)', _js))
_inv = F.precio_trabajo
_G21 = _GJ.replace("flash.mostrar()", "flash.mostrar()\nJU._facturado = lambda *a: 561.0")
J.marcar_hecho(_jid, "ofia", "ok")
J.cerrar(_jid, "ofia")
at = AppTest.from_string(_G21, default_timeout=120)
at.session_state["auth"], at.session_state["_job_accion"] = _AUTH, {"a": "reabrir", "jid": _jid}
at.run()
chk("…y si ya tiene factura, avisa de que se queda como está", any("561 invoiced" in str(w.value) and "stays as it is" in str(w.value) for w in at.warning), textos(at))

# PLA-07
_GPR = '''
import streamlit as st
from core import jobs_ui as JU, auth
from core import catalogo as CAT
CAT.list_items = lambda *a, **k: [dict(st.session_state["item"])]
CAT.get_item = lambda i: dict(st.session_state["item"])
auth.group_margin_default = lambda g: 10.0
st.session_state["out"] = JU._precio("empA", {}, "p", dict(st.session_state["actual"]))
'''


def precio(actual, tarifa, **ss_):
    a = AppTest.from_string(_GPR, default_timeout=120)
    a.session_state["auth"], a.session_state["actual"] = _AUTH, actual
    a.session_state["item"] = {"ID": "CAT-1", "Group": "empA", "Name": "Install", "Type": CAT.SERVICIO, "HourlyRate": str(tarifa), "EstHours": "6", "SellRate": "", "Active": "SI"}
    return a.run()


_COT = {"origen": "quote", "cotizacion": "COT-0011", "numero": "0011", "precio": 561.0, "costo": 510.0, "horas": 6.0}
at = precio(_COT, 85)
chk("⚠️ PLA-07 · un precio de cotización sin tocar no se toca (guardar una nota borraba la cotización y su coste)", at.session_state["out"] is None and "From quote 0011" in textos(at) and "$510" in textos(at), (at.session_state["out"], textos(at)))
next(x for x in at.number_input if x.key == "p_precm").set_value(600.0).run()
chk("⚠️ …otro importe: la misma cotización, su número y su coste", at.session_state["out"] == dict(_COT, precio=600.0), at.session_state["out"])
from core.catalogo import costo_de, horas_de                                  # noqa: E402
_it = {"ID": "CAT-1", "HourlyRate": "85", "EstHours": "6", "Type": CAT.SERVICIO}
_c85, _h85 = costo_de(_it, 1.0), horas_de(_it, 1.0)
_cat = {"origen": "catalogue", "catalogo_id": "CAT-1", "concepto": "Install", "cantidad": 1.0, "horas": _h85, "costo": _c85, "ganancia": 51.0, "precio": round(_c85 + 51, 2)}
at = precio(_cat, 95)
chk("(el catálogo de prueba da un coste con su tarifa)", _c85 > 0 and costo_de(dict(_it, HourlyRate="95"), 1.0) > _c85, (_c85, _h85))
chk("⚠️ PLA-07 · uno del catálogo, con la tarifa de hoy más cara: el precio pactado se queda, y se dice", at.session_state["out"] is None and "this job keeps its own" in textos(at), (at.session_state["out"], textos(at)))
next(x for x in at.number_input if x.key == "p_cant_CAT-1").set_value(2.0).run()
_o = at.session_state["out"]
chk("…al cambiar la cantidad, con la tarifa de hoy", _o and _o["cantidad"] == 2.0 and _o["costo"] == costo_de(dict(_it, HourlyRate="95"), 2.0), _o)
at = precio({}, 85)
chk("uno nuevo sigue saliendo como siempre", at.session_state["out"] == {} or at.session_state["out"].get("origen") in ("typed", "catalogue"), at.session_state["out"])
chk("la ficha solo manda el precio si se tocó", re.search(r"if _px is not None:\n\s+cambios\[\"precio\"\] = _px", _js) and 'cambios["precio"] = _precio(' not in _js)

# ═══════════════════ F · las rutas y las direcciones ═══════════════════
print("\n== F · PLA-12/13/19 · rutas y direcciones ==")
_p = lambda nom, la, lo, ini="": {"nombre": nom, "lat": la, "lon": lo, "ini": ini}          # noqa: E731
_o = [x["nombre"] for x in RT.ordenar_ruta([_p("tarde", -33.81, 151.0, "11:30"), _p("media", -33.89, 151.27, "9:30"), _p("entrega", -33.75, 150.69, "07:00"), _p("sin", -33.80, 151.01), _p("sin lejos", -34.4, 150.9)])]
chk("⚠️ PLA-12 · la entrega de las 07:00, la primera; las que no tienen hora, detrás y por cercanía", _o == ["entrega", "media", "tarde", "sin", "sin lejos"], _o)
_o = [x["nombre"] for x in RT.ordenar_ruta([_p("a", 0, 0), _p("c", 0, 3), _p("b", 0, 1)])]
chk("sin horas, como siempre", _o == ["a", "b", "c"], _o)
_xy = {"Lat": "-33.8", "Lng": "151.1"}
mundo([dict(_xy, ID="PRJ-0002", Name="Bondi", Lat="-33.89", Lng="151.27")], ana={"lun": {"items": [{"a": "PRJ-0001", "i": "11:30", "f": "15:30"}, {"a": "PRJ-0002", "i": "07:00", "f": "11:00"}], "nota": ""}})
chk("la ruta del campo lleva la hora del tablero", [(p["ID"], p["_ini"]) for p in RT.obras_de_mi_dia("ana", "empA", LUN)] == [("PRJ-0001", "11:30"), ("PRJ-0002", "07:00")])
chk("…y la de la oficina, la de quien llega antes", {s["pid"]: s.get("ini") for s in RT.dia_de_ruta("empA", LUN)["sitios"].values()} == {"PRJ-0001": "11:30", "PRJ-0002": "07:00"})
_rt = fuente("core/route_ui.py")
chk("el texto dice por qué va así", "(by start time):" in _rt and "nearest to farthest" not in re.sub(r"#[^\n]*", "", _rt))
_ll = [_p(str(i), -33 - i / 100, 151) for i in range(14)]
_us = RT.tramos_gmaps(_ll)


def pasa(u):
    from urllib.parse import parse_qs, urlparse
    q = parse_qs(urlparse(u).query)
    return ([q["origin"][0]] if "origin" in q else []) + (q["waypoints"][0].split("|") if "waypoints" in q else []) + [q["destination"][0]]


chk("⚠️ PLA-19 · 14 paradas: dos enlaces de 10 como mucho, y entre los dos pasan por TODAS en orden", len(_us) == 2 and sum((pasa(u) for u in _us), []) == ["%s,%s" % (p["lat"], p["lon"]) for p in _ll] and max(len(pasa(u)) for u in _us) == 10, [len(pasa(u)) for u in _us])
_us = RT.tramos_gmaps(_ll, desde_actual=False)
chk("…y sin el punto del teléfono, el segundo arranca donde acabó el primero", len(_us) == 2 and pasa(_us[0])[-1] == pasa(_us[1])[0] and pasa(_us[1])[-1] == "%s,%s" % (_ll[-1]["lat"], _ll[-1]["lon"]) and len(pasa(_us[0])) == 11, [pasa(u) for u in _us])
chk("dos ascensores de la misma torre son una parada, y con pocas hay un solo enlace", [len(pasa(u)) for u in RT.tramos_gmaps([_ll[0], dict(_ll[0]), _ll[1]])] == [2] and RT.tramos_gmaps([]) == [])

import requests                                                               # noqa: E402


class Resp:
    def __init__(self, j):
        self.j = j

    def json(self):
        return self.j


_net = {"g": None, "o": None, "n": []}


def _get(url, **k):
    q = "g" if "google" in url else "o"
    _net["n"].append(q)
    if _net[q] is None:
        raise requests.ConnectionError("sin red")
    return Resp(_net[q])


_rg, _sc, _mono = requests.get, LU._secret, LU.time.monotonic
_t = [1000.0]
try:
    requests.get = _get
    LU._secret = lambda *a: "k" if "GOOGLE" in a[0] else "au"
    LU.time.monotonic = lambda: _t[0]
    LU._candidatos.clear()
    _gok = {"status": "OK", "results": [{"geometry": {"location": {"lat": -33.86, "lng": 151.2}, "location_type": "ROOFTOP"}, "formatted_address": "1 George St"}]}
    _osm = [{"lat": "-33.9", "lon": "151.3", "display_name": "George Street", "addresstype": "road"}]
    chk("sin red: no hay resultados, y se sabe que es el servicio", LU.geocode_candidates("1 George St") == [] and LU.sin_servicio("1 George St") and _net["n"] == ["g", "o"], _net["n"])
    chk("…y en la misma pantalla no se vuelve a pedir en cada pasada", LU.geocode_candidates("1 George St") == [] and _net["n"] == ["g", "o"], _net["n"])
    _net["g"], _t[0] = _gok, 1061.0
    chk("⚠️ PLA-13 · vuelve la red: al minuto se encuentra (se quedaba «no existe» 24 horas)", [c["label"] for c in LU.geocode_candidates("1 George St")] == ["1 George St"] and not LU.sin_servicio("1 George St"), _net["n"])
    _nn = len(_net["n"])
    LU.geocode_candidates("1 George St")
    chk("…y un acierto se guarda un día", len(_net["n"]) == _nn)
    _net["g"], _net["o"] = {"status": "OVER_QUERY_LIMIT"}, _osm
    chk("⚠️ con la cuota de Google agotada sale lo de OpenStreetMap, dicho", [c["label"] for c in LU.geocode_candidates("2 George St")] == ["George Street"] and LU.sin_servicio("2 George St"))
    _net["g"], _t[0] = _gok, 1130.0
    chk("⚠️ …y no se guarda: cuando Google contesta, el bueno", [c["label"] for c in LU.geocode_candidates("2 George St")] == ["1 George St"])
    _net["g"], _net["o"] = {"status": "ZERO_RESULTS"}, []
    chk("una dirección que no existe es otra cosa", LU.geocode_candidates("zzz") == [] and not LU.sin_servicio("zzz"))
finally:
    requests.get, LU._secret, LU.time.monotonic = _rg, _sc, _mono
_lu = fuente("core/location_ui.py")
chk("…y la pantalla lo dice distinto, y «Search» lo vuelve a intentar ya", "The address service did not answer" in _lu and re.search(r"olvidar_fallo\(q\)\n\s+_cands = geocode_candidates\(q\)", _lu))

# ═══════════════════ G · restos ═══════════════════
print("\n== G · PLA-23 ==")
_ro = fuente("core/roster.py")
chk("sin restos en español en la pantalla inglesa", "franja incompleta\"}" not in _rs and 'f"marcado ' not in _rs and 't("marked {e} but clocked in at {d}"' in _rs)
chk("sin el catálogo TRB que nadie usa", not re.search(r"def (add_trabajo|update_trabajo|set_activo_trabajo|delete_trabajo|usos_de_trabajo)\(", _ro) and "solo_vacias" not in _ro)

print("\n=== %d comprobaciones, %d fallos ===" % (n, len(fallos)))
for f in fallos:
    print("  · " + f)
sys.exit(1 if fallos else 0)
