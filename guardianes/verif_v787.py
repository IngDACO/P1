# -*- coding: utf-8 -*-
"""v787 · El tablero (Planning → Panel) y Absences dicen lo mismo (el usuario, 24/12/2026: «¿Hay concordancia entre el panel de
planificación y el de absence?»).

Eran ocho diferencias: «Leave» a mano que Absences no conocía; cancelar unas vacaciones se llevaba la obra planificada a pesar de ellas; las
solicitudes no se veían al planificar; «The whole week» ponía obra en un festivo; el festivo decía «11 free»; quien está de vacaciones contaba
«with an assignment»; un festivo se leía «free all week»; y el head installer de vacaciones salía como olvidado. Ahora una sola pieza
(`core/presencia.py`) dice quién viene cada día, y las dos pantallas se enlazan. Y la copia a Drive no falla mientras corre una tanda.
Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import importlib.util
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
from datetime import timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"
REPO = r"C:\Users\diego\P1"

from mundo_falso import LA, limpia_caches, monta, soy                               # noqa: E402

fallos, n = [], 0


def chk(q, bien, det=""):
    global n
    n += 1
    print(("  ok   " if bien else "  FALLO ") + q + ("" if bien else "  -> %s" % (str(det)[:700],)))
    if not bien:
        fallos.append(q)


from core import (auth, ausencias as AU, clock, dias_empresa as DE, notify, presencia as PZ, roster as R)      # noqa: E402
_AVISOS = []
notify.enviar_a = lambda rec, u, s, ls=None, *a, **k: _AVISOS.append((u, s)) or {}
monta()
HOY = clock.today("empA")
L1 = HOY + timedelta(days=35 - HOY.weekday())                                 # un lunes de dentro de cinco semanas
L, _NA = {}, [500]
P1 = "PRJ-0001"
V, E, O = AU.VACACIONES, AU.ENFERMEDAD, AU.LIBRE


def D(k):
    return L1 + timedelta(days=k)


def mundo(jefes=""):
    """Ana y Bob de campo, Ofi en la oficina, y la obra PRJ-0001 en marcha."""
    L.clear()
    L.update(monta())
    soy("ofia")
    h = L[LA].h["Projects"]
    for c, x in {"HeadInstallers": jefes, "StartDate": D(-30).isoformat(), "EndDateEst": D(60).isoformat()}.items():
        h.filas[0][h.cab.index(c)] = x
    L[LA].pon("Absences", AU.HEADERS)
    limpia_caches()


def ausencia(u, tipo, a, b, estado="approved", marcar=True, **k):
    _NA[0] += 1
    i = "AUS-%04d" % _NA[0]
    d = {"ID": i, "Group": "empA", "User": u, "Name": u.title(), "Type": tipo, "From": a.isoformat(), "To": b.isoformat(), "Status": estado,
         "Days": len(AU.dias_del_rango(a, b, False)), "IncludesWeekends": "NO", "CreatedBy": u, "Created": "2026-01-01 00:00", **k}
    L[LA].h["Absences"].filas.append([str(d.get(x, "")) for x in AU.HEADERS])
    limpia_caches()
    if marcar and estado == "approved":
        assert AU.aplicar_al_roster(AU.get(i))[0]
        limpia_caches()
    return i


def pon(u, d, *asigs, nota=""):
    """Esa persona, ese día, con eso puesto en el tablero."""
    dk = R.DIAS_TODOS[d.weekday()]
    ok, m = R.guardar_persona("empA", R.lunes_de(d), u, {dk: {"items": [{"a": a, "i": "", "f": ""} for a in asigs], "nota": nota}}, solo=[dk])
    assert ok, m
    limpia_caches()


def cel(u, d):
    limpia_caches()
    return R._norm_cell((R.get_semana("empA", R.lunes_de(d)).get(u) or {}).get(R.DIAS_TODOS[d.weekday()]))


def festivo(d, nombre="Fiesta", clase=DE.FESTIVO, excepto="", hasta=None):
    ok, ids = DE.anadir("empA", [{"clase": clase, "nombre": nombre, "desde": d, "hasta": hasta or d, "paga": DE.PAGA_EMPRESA}], "ofia")
    assert ok, ids
    if excepto:
        h = L[LA].h["CompanyDays"]
        h.filas[-1][h.cab.index("Except")] = excepto
    limpia_caches()


def que(u, d):
    limpia_caches()
    return PZ.Foto("empA").de(u, d, (R.get_semana("empA", R.lunes_de(d)).get(u) or {}).get(R.DIAS_TODOS[d.weekday()]))


# ═══════════════════ 1 · una sola regla ═══════════════════
print("\n1. Una sola regla: quién viene ese día")
mundo()
festivo(D(2))
festivo(D(9), "Parada", DE.CIERRE, excepto="bob")
_v = ausencia("ana", V, D(1), D(3))
_p = ausencia("bob", V, D(4), D(4), estado="pending")
pon("bob", D(0), P1)
pon("bob", D(1), "FORMACION")
pon("ana", D(4), "LEAVE")
chk("con obra viene; la formación también cuenta (es tener el día puesto, no estar libre)", (que("bob", D(0))["que"], que("bob", D(1))["que"]) == (PZ.OBRA,) * 2)
chk("de vacaciones no viene, y se sabe cuáles son", (que("ana", D(1))["que"], que("ana", D(1))["aus"].get("ID"), que("ana", D(1))["estado"]) == (PZ.FUERA, _v, "LEAVE"),
    que("ana", D(1)))
chk("⚠️ el festivo de en medio de unas vacaciones es festivo, como en Absences (que no lo descuenta)", cel("ana", D(2))["asigs"] == ["LEAVE"]
    and que("ana", D(2))["que"] == PZ.CERRADO and not que("ana", D(2))["aus"], que("ana", D(2)))
chk("un cierre: quien libra, fuera; quien trabaja en él, libre", (que("ana", D(9))["que"], que("bob", D(9))["que"]) == (PZ.CERRADO, PZ.LIBRE))
chk("una solicitud sin decidir no quita el día, pero se dice", que("bob", D(4))["que"] == PZ.LIBRE and que("bob", D(4))["pedida"].get("ID") == _p, que("bob", D(4)))
chk("⚠️ una marca puesta a mano (de antes): falta, y se sabe que Absences no la tiene", (que("ana", D(4))["que"], que("ana", D(4))["suelta"]) == (PZ.FUERA, True), que("ana", D(4)))
_sm = ausencia("bob", V, D(14), D(15), marcar=False)
chk("⚠️ aprobada pero sin marca en el tablero (falló la escritura): sigue estando fuera", cel("bob", D(14))["items"] == [] and que("bob", D(14))["que"] == PZ.FUERA)
pon("bob", D(15), P1)
chk("con obra puesta un día de vacaciones: «choque»", (que("bob", D(15))["que"], que("bob", D(15))["choque"]) == (PZ.OBRA, True))
from core import ausencias_equipo_ui as AE                                       # noqa: E402
_fuera = AE._dias_fuera("empA")
chk("Absences cuenta con lo mismo", _fuera == {"ana": {D(1), D(3)}, "bob": {D(14), D(15)}}, _fuera)
L[LA].h["Absences"].filas[0][AU.HEADERS.index("Group")] = "empB"
limpia_caches()
chk("⚠️ y solo con lo de su empresa", PZ.por_dia("empA", AU.APROBADA).get("ana") is None)

# ═══════════════════ 2 · lo que se guarda ═══════════════════
print("\n2. Cancelar, mover y copiar")
mundo()
chk("la marca se separa de la nota", R.separa_marca("Annual leave · AUS-0010 · llevar las llaves") == ("Annual leave · AUS-0010", "llevar las llaves")
    and R.separa_marca("llevar las llaves · Company day off · AUS-0011") == ("Company day off · AUS-0011", "llevar las llaves")
    and R.separa_marca("llevar las llaves") == ("", "llevar las llaves") and R.separa_marca("") == ("", ""),
    [R.separa_marca(x) for x in ("Annual leave · AUS-0010 · llevar las llaves", "llevar las llaves · Company day off · AUS-0011")])
_v = ausencia("ana", V, D(0), D(3))
pon("ana", D(1), P1, "LEAVE", nota=f"Annual leave · {_v} · llevar las llaves")
pon("ana", D(2), P1, nota=f"Annual leave · {_v}")
ok, m = AU.aplicar_al_roster(AU.get(_v), quitar=True)
chk("⚠️ cancelar quita la marca y DEJA la obra que se planificó a pesar de las vacaciones, con su nota",
    ok and [cel("ana", D(k))["asigs"] for k in range(4)] == [[], [P1], [P1], []] and [cel("ana", D(k))["nota"] for k in (1, 2)] == ["llevar las llaves", ""],
    [cel("ana", D(k)) for k in range(4)])
mundo()
_v = ausencia("ana", V, D(0), D(2))
_antes = dict(AU.get(_v))
pon("ana", D(1), P1, nota=f"Annual leave · {_v}")
pon("ana", D(3), P1)
_ahora = {**_antes, "From": D(1).isoformat(), "To": D(3).isoformat()}
ok, m = AU.mover_en_roster(_antes, _ahora)
chk("⚠️ cambiar las fechas toca los días que salen y los que entran, y no los de las dos", ok and m == 2
    and [cel("ana", D(k))["asigs"] for k in range(4)] == [[], [P1], ["LEAVE"], ["LEAVE"]], (ok, m, [cel("ana", D(k))["asigs"] for k in range(4)]))
_m2 = {**_ahora, "From": D(10).isoformat(), "To": D(11).isoformat()}
ok, m = AU.mover_en_roster(_ahora, _m2)
chk("…también a otra semana", ok and [cel("ana", D(k))["asigs"] for k in (1, 2, 3, 10, 11)] == [[P1], [], [], ["LEAVE"], ["LEAVE"]], m)
mundo()
_v = ausencia("ana", V, D(0), D(0))
pon("ana", D(0), P1, nota=f"Annual leave · {_v} · con casco")
_c = R._sin_cerradas(R.get_semana("empA", L1)["ana"], set(), {})
chk("⚠️ copiar la semana lleva la obra, no la marca de las vacaciones", _c["lun"]["nota"] == "con casco" and [i["a"] for i in _c["lun"]["items"]] == [P1], _c)
_c = R.mezcla_copia({"lun": {"asig": "PRJ-0002"}}, R.get_semana("empA", L1)["ana"], set(), {})
chk("…y no pisa el día que alguien planificó a pesar de ellas", R._norm_cell(_c["lun"])["asigs"] == [P1], _c)
from core import roster_ui as RU                                                 # noqa: E402
_dat = R.get_semana("empA", L1)
ok, m = RU._guardar_celda("empA", L1, "ana", _dat, ["lun", "mar"], [{"asig": P1, "ini": "", "fin": ""}], "con casco", visto="lun", saltados=[],
                          marca=f"Annual leave · {_v}")
chk("⚠️ la marca se queda en SU día: planificar varios a la vez la copiaba a los que no eran de vacaciones",
    ok and cel("ana", D(0))["nota"] == f"Annual leave · {_v} · con casco" and cel("ana", D(1))["nota"] == "con casco", (m, cel("ana", D(0)), cel("ana", D(1))))
mundo()
festivo(D(0))
chk("en un festivo no se propone sustituto", AU.sustitutos("empA", D(0)) == [] and AU.sustitutos("empA", D(1)) != [], AU.sustitutos("empA", D(0)))

# ═══════════════════ 3 · el head installer que está de vacaciones ═══════════════════
print("\n3. El head installer de vacaciones no es un olvido")
mundo(jefes="ana")
pon("bob", D(0), P1)
_s = R.sin_planificar("empA", L1)
chk("sin días y sin vacaciones: olvidado", _s["jefes"] == [("ana", P1)] and _s["fuera"] == set(), _s)
festivo(D(4))
ausencia("ana", V, D(0), D(3))
_s = R.sin_planificar("empA", L1)
chk("⚠️ toda la semana fuera (cuatro días de vacaciones y un festivo): se sabe", _s["jefes"] == [("ana", P1)] and _s["fuera"] == {"ana"}, _s)
mundo(jefes="ana")
pon("bob", D(0), P1)
ausencia("ana", V, D(0), D(3))
chk("…con un día libre, sigue siendo un olvido", R.sin_planificar("empA", L1)["fuera"] == set())

# ═══════════════════ 4 · la pantalla del tablero ═══════════════════
print("\n4. El tablero")
from streamlit.testing.v1 import AppTest                                         # noqa: E402
OFI = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
PANEL = "import streamlit as st\nfrom core import roster_ui as U, flash\nflash.mostrar()\nU.render_planificacion('empA')"
BANDA = "import streamlit as st\nfrom core import ausencias_ui as U, flash\nflash.mostrar()\nU.render_bandeja('empA')"
WK = L1.strftime("%Y%m%d")


def pant(guion=PANEL, **k):
    limpia_caches()
    at = AppTest.from_string(guion, default_timeout=120)
    at.session_state["auth"] = dict(OFI)
    at.session_state["ros_lunes"] = L1.isoformat()
    for a, v in k.items():
        at.session_state[a] = v
    return at.run()


def ss(at, k, x=None):
    return at.session_state[k] if k in at.session_state else x


def textos(at):
    return re.sub(r"(?s)<style>.*?</style>", "", " | ".join([str(e.value) for e in at.exception] + [
        str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)]))


def ctl(at, tipo, pref):
    return next((x for x in getattr(at, tipo) if str(x.key).startswith(pref)), None)


def pulsa(at, pref):
    limpia_caches()
    return ctl(at, "button", pref).click().run()


def clave(at, u, d):
    return RU._clave_celda(WK, ss(at, "_ros_pop_gen", 0), u, R.DIAS_TODOS[d.weekday()])


def pop(at, u, d):
    return next((p for p in at.get("popover") if getattr(p, "key", None) == clave(at, u, d) or clave(at, u, d) in str(p.proto.id)), None)


def abre(at, u, d):
    limpia_caches()
    at.session_state[clave(at, u, d)] = True
    return at.run()


def letrero(at, u, d):
    p = pop(at, u, d)
    return p.proto.popover.label if p is not None else None                      # vacío (cerrado), un bloque de AppTest es «falso»


mundo(jefes="ana")
festivo(D(4), "Boxing Day")
_v = ausencia("ana", V, D(0), D(4))
_p = ausencia("bob", V, D(1), D(2), estado="pending")
pon("bob", D(2), P1)
at = pant()
_t = textos(at)
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
chk("⚠️ el festivo se lee «off» en la semana, también dentro de unas vacaciones (salía «＋» y «Leave»)", (letrero(at, "bob", D(4)), letrero(at, "ana", D(4))) == ("off", "off"),
    (letrero(at, "bob", D(4)), letrero(at, "ana", D(4))))
chk("⚠️ lo pedido y sin decidir se ve en la celda", letrero(at, "bob", D(1)) == "Requested" and "Annual leave" in pop(at, "bob", D(1)).proto.popover.help,
    (letrero(at, "bob", D(1)), pop(at, "bob", D(1)).proto.popover.help))
chk("…y si ya tiene obra ese día, debajo de ella", letrero(at, "bob", D(2)).startswith("Torre") and ">Requested</div>" in _t, letrero(at, "bob", D(2)))
chk("un día sin nada sigue siendo «＋»", letrero(at, "bob", D(0)) == "＋")
_cap = " | ".join(str(c.value) for c in at.caption)
chk("⚠️ bajo el nombre: los días de obra, los que falta y los que la empresa cierra («free all week» en una semana de vacaciones)",
    "away all week" in _cap and "1 day(s) · Torre de · 1 off" in _cap and "free all week" not in _cap, _cap[:500])
_mov = [p.proto.popover.label for p in at.get("popover") if "rosmov_" in str(p.proto.id)]
chk("⚠️ «Needs attention»: el head installer de vacaciones se dice aparte, no como un olvido", "1 head installer away all week" in _t
    and "with no day on their project**" not in _t, _t[:900])
at = pant(cpxseg_vista="🕐 Día", cpxseg_diavista="vie")
_t = textos(at)
chk("⚠️ la vista Día de un festivo: nadie libre, y por qué (decía «11 free»)", "0 with an assignment · 0 free · 2 off" in _t and "The company does not work: Boxing Day" in _t
    and "off · Boxing Day" in _t, _t[:900])
at = pant(cpxseg_vista="🕐 Día", cpxseg_diavista="mar")
_t = textos(at)
chk("⚠️ y la de un día normal: el de vacaciones, fuera (contaba «with an assignment»); y quien lo ha pedido, dicho",
    "0 with an assignment · 1 free · 1 away" in _t and "away · Annual leave" in _t and "free · has asked for Annual leave" in _t, _t[:900])

mundo()
at = pant()
_cap = " | ".join(str(c.value) for c in at.caption)
chk("una semana normal sin nada: «free all week», como antes", _cap.count("free all week") == 2, _cap[:300])
festivo(D(4))
_cap = " | ".join(str(c.value) for c in pant().caption)
chk("⚠️ y con un festivo: «free 4 day(s) · 1 off»", _cap.count(":green[free 4 day(s)] · 1 off") == 2, _cap[:300])
# hoy: las tarjetas de arriba
mundo()
_hoy = HOY if HOY.weekday() < 5 else HOY + timedelta(days=7 - HOY.weekday())
ausencia("ana", E, _hoy, _hoy)
if HOY.weekday() < 5:
    _bt = " | ".join(str(b.label) for b in pant(ros_lunes=R.lunes_de(HOY).isoformat()).button)
    chk("«On site today» dice cuántos faltan", "of 2 people · 1 away" in _bt, _bt[:500])
_src = open(os.path.join(RAIZ, "core", "roster_ui.py"), encoding="utf-8").read()
chk("…con la misma regla (cualquier día de la semana que corra esto)", '_van = sum(1 for q in _hoy.values() if q == presencia.FUERA)' in _src
    and 'libres = [u for u in staff if _hoy.get(u["User"]) == presencia.LIBRE]' in _src)

# ═══════════════════ 5 · el editor de una celda ═══════════════════
print("\n5. El editor de una celda")


def elige(at, pref, *cuales):
    m = ctl(at, "multiselect", pref)
    limpia_caches()
    return m.set_value([o for o in m.options if any(c in o for c in cuales)]).run()


mundo()
at = abre(pant(), "bob", D(1))
at = elige(at, "pva_", "Leave")
_a = ss(at, "_aus_alta") or {}
chk("⚠️ elegir «Leave» abre «Add time off» con esa persona y ese día (escribía una marca que Absences no conocía)",
    (_a.get("usuario"), _a.get("tipo"), _a.get("dia")) == ("bob", V, D(1).isoformat()) and not at.exception, (_a, [e.value for e in at.exception][:1]))
chk("…ya rellena", getattr(ctl(at, "selectbox", "aus_alta_u_"), "value", None) == "Bob" and ctl(at, "selectbox", "aus_alta_type_").value == V
    and ctl(at, "date_input", "aus_alta_d_").value == D(1) == ctl(at, "date_input", "aus_alta_h_").value, ctl(at, "selectbox", "aus_alta_type_"))
chk("…y sin escribir nada en el tablero ni en Absences", cel("bob", D(1))["items"] == [] and not L[LA].h["Absences"].filas)
at = pulsa(at, "aus_alta_ok_")
_f = L[LA].h["Absences"].dicts()
chk("⚠️ al confirmar es una ausencia de verdad, desde el propio tablero", len(_f) == 1 and (_f[0]["User"], _f[0]["Status"], _f[0]["From"]) == ("bob", AU.APROBADA, D(1).isoformat())
    and cel("bob", D(1))["asigs"] == ["LEAVE"] and letrero(at, "bob", D(1)) == "Leave", (_f, cel("bob", D(1)), textos(at)[:400]))
mundo()
at = elige(abre(pant(), "bob", D(1)), "pva_", "OFF")
chk("«OFF» es un «Day off»", (ss(at, "_aus_alta") or {}).get("tipo") == O, ss(at, "_aus_alta"))
at = elige(abre(pant(), "bob", D(1)), "pva_", "Training")
at = pulsa(at, "pvs_")
chk("«Training» se guarda en el tablero, como siempre", cel("bob", D(1))["asigs"] == ["FORMACION"] and not ss(at, "_aus_alta"), cel("bob", D(1)))

mundo()
festivo(D(4), "Boxing Day")
_v = ausencia("bob", V, D(2), D(2))
at = elige(abre(pant(), "bob", D(0)), "pva_", "Torre")
at = ctl(at, "checkbox", "pvwa_").check().run()
_cap = " | ".join(str(c.value) for c in at.caption)
chk("«The whole week» dice qué días no", "Not on" in _cap and "Boxing Day" in _cap and "Annual leave" in _cap, _cap[:600])
at = pulsa(at, "pvs_")
chk("⚠️ y pone la obra solo en los días que trabaja (la ponía también en el festivo)", [cel("bob", D(k))["asigs"] for k in range(5)] == [[P1], [P1], ["LEAVE"], [P1], []],
    [cel("bob", D(k))["asigs"] for k in range(5)])
at = elige(abre(pant(), "bob", D(4)), "pva_", "Torre")
at = pulsa(at, "pvs_")
chk("elegido a propósito, en un festivo se puede", cel("bob", D(4))["asigs"] == [P1], cel("bob", D(4)))

mundo()
_p = ausencia("bob", V, D(1), D(2), estado="pending")
at = abre(pant(), "bob", D(1))
chk("⚠️ al abrir un día pedido, se avisa antes de asignar", "Has asked for time off: Annual leave" in textos(at) and "waiting for a decision" in textos(at), textos(at)[:900])
at = pulsa(at, "pvab_")
chk("⚠️ y un botón lleva a esa solicitud en Absences", ss(at, "_admin_nav_pending") == ("planificacion", "🌴 Ausencias")
    and (ss(at, "_aus_detalle"), ss(at, "_bajar_auspend"), ss(at, "_aus_cal_ini")) == (_p, _p, D(1).isoformat()) and not ss(at, "_aus_ver"),
    {k: ss(at, k) for k in ("_admin_nav_pending", "_aus_detalle", "_aus_cal_ini")})
_b = pant(BANDA, _aus_detalle=_p, _bajar_auspend=_p)
chk("…donde están «Approve» y «Reject», abierta, y la vista baja hasta ella una vez", ctl(_b, "button", f"ausok_{_p}") is not None
    and ctl(_b, "button", "ausver_pend_") is not None and not ss(_b, "_bajar_auspend") and not _b.exception, [e.value for e in _b.exception][:1])
_v = ausencia("ana", V, D(1), D(2))
at = pulsa(abre(pant(), "ana", D(1)), "pvab_")
chk("…y el de una aprobada, en el calendario", ss(at, "_aus_ver") == _v and not ss(at, "_bajar_auspend"), ss(at, "_aus_ver"))
at = abre(pant(), "ana", D(1))
chk("en un día de vacaciones, la nota no trae la marca y se avisa", ctl(at, "text_input", "pvn_").value == "" and f"Approved leave: Annual leave · {_v}" in textos(at),
    (ctl(at, "text_input", "pvn_").value, textos(at)[:600]))
at = ctl(at, "checkbox", "pvau_").check().run()
at = elige(at, "pva_", "Torre")
at = pulsa(at, "pvs_")
chk("«Plan this day anyway» pone la obra y conserva la marca", cel("ana", D(1)) ["asigs"] == [P1] and cel("ana", D(1))["nota"] == f"Annual leave · {_v}", cel("ana", D(1)))
_t = textos(at)
chk("⚠️ y queda dicho en «Needs attention» que no concuerdan", "1 day that does not match Absences" in _t, _t[:900])

mundo()
pon("ana", D(1), "LEAVE")
_g = ausencia("bob", V, D(2), D(2))
L[LA].h["Absences"].filas[-1][AU.HEADERS.index("Status")] = AU.CANCELADA
at = pant(_pnl_atencion=True)
_t = " | ".join(str(b.label) for b in at.button)
chk("las marcas que Absences no conoce salen en «Needs attention»", "2 days that do not match Absences" in textos(at)
    and "Ana · Tue" in _t and "Bob · Wed" in _t and f"still marked off for {_g}" in _t, _t[:900])
at = pulsa(at, "radar_ds_0")
chk("la puesta a mano: tocarla abre la ventana para anotarla", (ss(at, "_aus_alta") or {}).get("usuario") == "ana", ss(at, "_aus_alta"))
at = pulsa(pant(_pnl_atencion=True), "radar_dq_1")
chk("la de una ausencia cancelada: tocarla libera el día", cel("bob", D(2))["items"] == [] and cel("ana", D(1))["asigs"] == ["LEAVE"], cel("bob", D(2)))
at = pulsa(abre(pant(), "ana", D(1)), "pvrec_")
chk("…y también desde su celda", (ss(at, "_aus_alta") or {}).get("dia") == D(1).isoformat(), ss(at, "_aus_alta"))

# ═══════════════════ 6 · «Assign» ═══════════════════
print("\n6. «Assign»")
mundo()
_p = ausencia("ana", V, D(1), D(2), estado="pending")
at = pant(_panel_tool="asignar")
_pr = ctl(at, "selectbox", "ai_prj")
at = _pr.set_value(next(o for o in _pr.options if "Torre" in o)).run()
at = ctl(at, "multiselect", "ai_dias").set_value([o for o in ctl(at, "multiselect", "ai_dias").options if "Tue" in o]).run()
_pk = ctl(at, "multiselect", "ai_pick")
chk("quien ha pedido esos días sale marcado y el último", _pk is not None and [("Ana" in o, "has asked for time off" in o) for o in _pk.options] == [(False, False), (True, True)],
    _pk and _pk.options)
at = _pk.set_value([o for o in _pk.options if "Ana" in o]).run()
chk("⚠️ y al elegirlo se avisa antes de asignar", "Waiting for a decision in Planning → Absences: Ana (Annual leave" in textos(at), textos(at)[:900])
_v = ausencia("bob", V, D(1), D(1), marcar=False)
at = pant(_panel_tool="asignar")
_pr = ctl(at, "selectbox", "ai_prj")
at = _pr.set_value(next(o for o in _pr.options if "Torre" in o)).run()
at = ctl(at, "multiselect", "ai_dias").set_value([o for o in ctl(at, "multiselect", "ai_dias").options if "Tue" in o]).run()
_pk = ctl(at, "multiselect", "ai_pick")
chk("⚠️ quien está de vacaciones ese día no se ofrece como libre, aunque su marca no llegara al tablero", _pk is not None and not [o for o in _pk.options if "Bob" in o],
    _pk and _pk.options)
chk("…y se dice que está fuera, no que tiene otra cosa a esa hora", ":material/beach_access: Away: Bob" in textos(at) and "Busy in that slot" not in textos(at),
    textos(at)[-500:])

# ═══════════════════ 7 · Absences, el Home y el campo ═══════════════════
print("\n7. De Absences al tablero, el Home y el tablero del campo")
mundo()
_p = ausencia("ana", V, D(8), D(9), estado="pending")
at = pulsa(pant(BANDA, _aus_detalle=_p), "ausver_pend_")
chk("⚠️ de una solicitud a su semana del tablero", ss(at, "_admin_nav_pending") == ("planificacion", "🎛 Panel") and ss(at, "ros_lunes") == D(7).isoformat()
    and ss(at, "cpxseg_vista") == "📋 Tablero", {k: ss(at, k) for k in ("_admin_nav_pending", "ros_lunes", "cpxseg_vista")})
_v = ausencia("bob", V, D(8), D(9))
at = pant(BANDA, _aus_ver=_v, _aus_cal_ini=D(8).isoformat())
chk("⚠️ y desde el tablero, Absences llega con esa ausencia abierta", ctl(at, "button", "ausver_cal_") is not None and not at.exception
    and any(str(b.key).startswith("aus") and _v in str(b.key) for b in at.button), [b.key for b in at.button])
_ofi = ausencia("ofia", V, D(8), D(9), marcar=False)
at = pant(BANDA, _aus_ver=_ofi, _aus_cal_ini=D(8).isoformat())
chk("la de alguien de la oficina no lleva al tablero: no tiene fila en él", ctl(at, "button", "ausver_cal_") is None)
_dw = pant(PANEL, _aus_ver=_v)
chk("al volver al tablero se olvida la que estaba abierta", ss(_dw, "_aus_ver") is None)
from core import operaciones_ui as OP                                             # noqa: E402
mundo()
if HOY.weekday() < 5:
    pon("ana", HOY, "FORMACION")
    ausencia("bob", E, HOY, HOY, marcar=False)
    soy("ofia")
    _e = OP.equipo_hoy("empA")
    chk("⚠️ el Home: quien está en formación no está «free», y quien está de baja sí falta aunque su marca no llegara", (_e["asig"], _e["leave"], _e["libres"]) == (1, 1, 0),
        {k: _e[k] for k in ("asig", "leave", "off", "libres")})
_op_src = open(os.path.join(RAIZ, "core", "operaciones_ui.py"), encoding="utf-8").read()
_ru_src = open(os.path.join(RAIZ, "core", "route_ui.py"), encoding="utf-8").read()
chk("el Home y la ruta del día usan la regla común", 'foto.de(u["User"], hoy' in _op_src and "foto.de(usr, fecha" in _ru_src)
mundo()
festivo(D(4), "Boxing Day")
_v = ausencia("ana", V, D(0), D(4))
_p = ausencia("bob", V, D(1), D(1), estado="pending")
limpia_caches()
_st = [u for u in auth.list_users("empA") if u["Role"] == "field"]
_dat = R.get_semana("empA", L1)


def grid(yo):
    return re.sub(r"\s+", " ", RU._grid_html(_st, L1, _dat, R.trabajos_idx("empA"), yo, grupo="empA"))


_ga, _gb = grid("ana"), grid("bob")
chk("el tablero del campo: el festivo es «off» para los dos", _ga.count(">off</div>") == 2, _ga[-900:])
chk("⚠️ y una solicitud solo la ve quien la hizo", "Requested" in _gb and "Requested" not in _ga)
_s2 = ausencia("bob", E, D(2), D(2))
pon("bob", D(2), P1, nota=f"Sick leave · {_s2} · lleva la escalera")
limpia_caches()
_dat = R.get_semana("empA", L1)
chk("⚠️ PRIVACIDAD · la baja de un compañero no se lee tampoco el día que se le planificó a pesar de ella; el resto de la nota, sí",
    "Sick leave" not in grid("ana") and "lleva la escalera" in grid("ana") and f"Sick leave · {_s2}" in grid("bob"), grid("ana")[-1500:])

# ═══════════════════ 9 · lo visto al medirla en producción (v788) ═══════════════════
print("\n9. Lo visto al medirla en producción (v788)")
mundo()
for _k in (1, 2, 3):
    pon("bob", D(_k), "FORMACION")
at = ctl(abre(pant(), "bob", D(1)), "checkbox", "pvwa_").check().run()
at = ctl(at, "multiselect", "pva_").set_value([]).run()
_cap = " | ".join(str(c.value) for c in at.caption)
chk("⚠️ «The whole week» no cuenta los días que no va a tocar: ya tienen un «Training»", "Not on Wed" in _cap and "(Training), Thu" in _cap and "**3 days**" in _cap, _cap[:700])
at = pulsa(at, "pvs_")
chk("…y hace lo que dijo", [cel("bob", D(k))["asigs"] for k in range(5)] == [[], [], ["FORMACION"], ["FORMACION"], []], [cel("bob", D(k))["asigs"] for k in range(5)])
at = abre(pant(), "bob", D(1))
at = elige(at, "pva_", "Torre")
_w = ctl(at, "multiselect", "pvw_")
at = _w.set_value([o for o in _w.options if o[:3] in ("Tue", "Wed", "Fri")]).run()
_cap = " | ".join(str(c.value) for c in at.caption)
chk("…ni los elegidos a mano", "Not on Wed" in _cap and "Thu" not in _cap.split("Not on ")[-1][:40] and "**2 days**" in _cap, _cap[:700])
mundo()
festivo(D(4), "Boxing Day")
at = elige(abre(pant(), "bob", D(3)), "pva_", "Torre")
_w = ctl(at, "multiselect", "pvw_")
at = pulsa(_w.set_value([o for o in _w.options if o[:3] in ("Thu", "Fri")]).run(), "pvs_")
chk("un festivo elegido a mano sí: es a propósito", cel("bob", D(4))["asigs"] == [P1], cel("bob", D(4)))

mundo()
_v = ausencia("ana", V, D(1), D(1))
pon("ana", D(1), "LEAVE", P1, nota=f"Annual leave · {_v}")
_t = textos(pant())
chk("⚠️ una obra puesta en un día de vacaciones se dice una vez, no también como choque de turnos", "1 day that does not match Absences" in _t and "shift clash" not in _t.split("Needs attention")[-1][:400], _t[:900])
pon("bob", D(1), "FORMACION", P1)
_t = textos(pant())
chk("…y un choque de verdad sigue saliendo, en singular", "**1 shift clash**" in _t, _t[:900])
at = pulsa(pulsa(pant(BANDA, _aus_ver=_v, _aus_cal_ini=D(1).isoformat()), "auscx_"), "auscxok_")
chk("⚠️ al cancelarla no se dice «freed» de un día que conserva su obra", cel("ana", D(1))["asigs"] == [P1] and "Its mark is off the board on 1 day(s)." in textos(at),
    (cel("ana", D(1)), textos(at)[:500]))
_h = pant("""import streamlit as st
from core import operaciones_ui as O
O._equipo("empA", {"finde": True, "cerrado": st.session_state["c"], "staff": 0, "hoy": __import__("datetime").date(2026, 12, 25)}, [])""", c="New Year's Day")
chk("el Home en un festivo dice cuál es, sin abrir nada", "the company does not work today: New Year" in _h.expander[0].label and not _h.exception, _h.expander[0].label)

# ═══════════════════ 8 · la copia a Drive ═══════════════════
print("\n8. La copia a Drive mientras corre una tanda")
_cp = open(os.path.join(REPO, "copia_copex.ps1"), encoding="utf-8-sig").read()
chk("la memoria de las tandas no se copia en vivo: va una foto entera aparte", '--filter "- /tandas/memoria_roturas.db*"' in _cp
    and '"foto_sqlite.py") "C:\\CopeX\\tandas\\memoria_roturas.db" $foto }' in _cp and 'copyto $foto "$nube/CopeX/tandas/memoria_roturas.db"' in _cp)
chk("⚠️ y un registro que crece mientras se sube no cuenta como fallo", 'copy "C:\\CopeX" "$nube/CopeX" --local-no-check-updated' in _cp)
_sp = importlib.util.spec_from_file_location("foto_sqlite", os.path.join(REPO, "foto_sqlite.py"))      # vive en la raíz, con el .ps1
FS = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(FS)
_d = tempfile.mkdtemp(prefix="foto787_")
_o, _c = os.path.join(_d, "viva.db"), os.path.join(_d, "foto.db")
_b = sqlite3.connect(_o)
_b.executescript("create table a(n); create table b(n);")
_b.executemany("insert into a values(?)", [("x" * 900,)] * 4000)
_b.executemany("insert into b values(?)", [("x" * 900,)] * 4000)
_b.commit()
_b.close()
_para = threading.Event()


def _escribe():
    c = sqlite3.connect(_o, timeout=60)
    while not _para.is_set():
        with c:                                # las dos o ninguna: una foto a medias tendría una de más
            c.execute("insert into a values(1)")
            c.execute("insert into b values(1)")
    c.close()


_h = threading.Thread(target=_escribe)
_h.start()
_r = []
for _ in range(6):
    _mal = FS.foto(_o, _c)
    if _mal:
        _r.append(_mal)
        continue
    _x = sqlite3.connect(_c)
    _r.append(_x.execute("select (select count(*) from a) - (select count(*) from b), (select count(*) from a) >= 4000").fetchone())
    _x.close()
_para.set()
_h.join()
chk("⚠️ con otro programa escribiendo en ella, la foto sale entera las seis veces", _r == [(0, 1)] * 6, _r)
chk("…y sin cambios lleva la fecha del original: no se vuelve a subir", FS.foto(_o, _c) == "" and os.stat(_c).st_mtime_ns == os.stat(_o).st_mtime_ns)
open(_o, "wb").write(b"esto no es una base" * 500)
_mal = FS.foto(_o, _c)
chk("⚠️ si no se puede, lo dice y no deja la de otra noche", _mal != "" and not os.path.exists(_c) and os.listdir(_d) == ["viva.db"], (_mal, os.listdir(_d)))
chk("…y si no existe, igual", "no existe" in FS.foto(_o + "x", _c) and not os.path.exists(_c))
if os.name == "nt":
    _ps = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                          "$e = $null; [void][System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$null, [ref]$e); $e.Count"
                          % os.path.join(REPO, "copia_copex.ps1")], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    chk("el script de la copia se lee sin errores", _ps.stdout.strip() == "0", _ps.stdout + _ps.stderr)

print("\n%s" % ("TODO OK · %d comprobaciones" % n if not fallos else "HAY FALLOS: %d de %d" % (len(fallos), n)))
sys.exit(1 if fallos else 0)
