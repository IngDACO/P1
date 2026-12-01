# -*- coding: utf-8 -*-
"""v717 · Timeclock (diseño visual, parte 4) y la REGLA NUEVA de salida (01/12/2026).

Decisiones del usuario:
  · la regla: «para poder hacer clock out es obligatorio el pre start y el false car en los proyectos que tengan
    false car»; R1 = FIRMADO por cada uno; R2 = obligatorio, estricta, sin salida de emergencia; R3 = lo olvidado de
    otro día se cierra con la hora real y la corrección dice qué faltaba;
  · D1: las horas de Timeclock como el reloj («7 h 40»); D2: en Timeclock el menú lateral solo dice el estado.
  (1) el motor: `requisitos_salida` con las lecturas REALES de prestart/falsecar sobre filas falsas;
  (2) ⚠️ `clock_out` niega salir de la obra (también con `out_ts`, `cerrar_jornada` y `switch_project`), y lo de otro
      día no; (3) `hm` y los avisos; (4) la pantalla y el menú lateral (AppTest); (5) R3; (6) el cronómetro.
Sin red ni hoja real: los proyectos, el fichaje y los documentos van en memoria.
"""
import ast
import json
import os
import sys
from datetime import date

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "installer", "nombre": "installer CI 1", "rol": "field",
                            "grupo": "cliente1"}
from core import clock                                            # noqa: E402
from core import falsecar as FC                                   # noqa: E402
from core import prestart as PS                                   # noqa: E402
from core import projects as P                                    # noqa: E402
from core import timeclock as T                                   # noqa: E402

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


HOY, AYER = date(2026, 12, 1), date(2026, 11, 30)
clock.today = lambda *a, **k: HOY
T._now = lambda: "2026-12-01 16:00:00"
T._invalidate_records = lambda: None

# ── Los datos, en memoria: proyectos, Pre-Starts y checklists ──
PRJS = {"PRJ-1": {"ID": "PRJ-1", "Name": "Bondi", "Group": "cliente1", "Type": "Installation", "_fc": False},
        "PRJ-FC": {"ID": "PRJ-FC", "Name": "Darling", "Group": "cliente1", "Type": "Installation", "_fc": True},
        "PRJ-OF": {"ID": "PRJ-OF", "Name": "Office", "Group": "cliente1", "Type": P.TIPO_OFICINA, "_fc": False},
        "PRJ-WH": {"ID": "PRJ-WH", "Name": "Warehouse", "Group": "cliente1", "Type": "Warehouse", "_fc": False}}
PSR, FCR = [], []
P.get_project = lambda pid: PRJS.get(str(pid))
PS._records = lambda: PSR
FC._records = lambda: FCR
PS.is_configured = lambda: True
FC.is_configured = lambda: True
FC.tiene = lambda prj: bool((prj or {}).get("_fc"))
FC.periodo = lambda prj: (date(2026, 11, 20), None)          # montado desde el 20/11, sin retirar


def ps(pid, dia, asist, fac="Ana"):
    return {"ID": "PS-%d" % (len(PSR) + 1), "ProjectID": pid, "Group": "cliente1", "Date": dia.isoformat(),
            "FacilitatedBy": fac, "Attendees": json.dumps(asist)}


def fc(pid, dia, firmas):
    return {"ID": "FC-%d" % (len(FCR) + 1), "ProjectID": pid, "Group": "cliente1", "Date": dia.isoformat(),
            "ResultsJSON": "{}", "Signers": json.dumps(firmas)}


def pon(ps_filas=(), fc_filas=()):
    PSR[:] = list(ps_filas)
    FCR[:] = list(fc_filas)


YO = [{"name": "installer CI 1", "usuario": "installer"}]
ANA = [{"name": "Ana", "usuario": "ana"}]
A3 = ("cliente1", "installer CI 1", "installer")


def req(pid, dia=None):
    return [(r["doc"], r["estado"]) for r in T.requisitos_salida(pid, *A3, dia=dia)]


sec("1. El motor: lo que pide una obra para salir de ella (lecturas reales de prestart y falsecar)")
pon()
chk("sin Pre-Start hoy → hay que HACERLO", req("PRJ-1") == [("prestart", "do")], req("PRJ-1"))
pon([ps("PRJ-1", AYER, YO)])
chk("el de AYER no cuenta para hoy", req("PRJ-1") == [("prestart", "do")], req("PRJ-1"))
pon([ps("PRJ-1", HOY, ANA)])
_r = T.requisitos_salida("PRJ-1", *A3)
chk("⚠️ R1: hecho por otra persona y yo sin firmar → FIRMAR (que esté hecho no basta)",
    [(r["doc"], r["estado"]) for r in _r] == [("prestart", "sign")], _r)
chk("…y dice quién lo registró", _r and _r[0]["quien"] == "Ana", _r)
pon([ps("PRJ-1", HOY, ANA + YO)])
chk("firmado por mí (por el login) → ok", req("PRJ-1") == [("prestart", "ok")], req("PRJ-1"))
pon([ps("PRJ-1", HOY, ANA + [{"name": "installer CI 1", "usuario": "otro"}])])
chk("⚠️ un HOMÓNIMO con otro login firmó: a mí me sigue faltando (el login manda, v418)",
    req("PRJ-1") == [("prestart", "sign")], req("PRJ-1"))
pon([ps("PRJ-1", HOY, ANA + [{"name": "Installer  ci 1"}])])
chk("tecleado a mano sin login y con mi nombre → cuenta (el respaldo por nombre)",
    req("PRJ-1") == [("prestart", "ok")], req("PRJ-1"))
pon()
chk("una OFICINA no es una obra: no pide nada", req("PRJ-OF") == [], req("PRJ-OF"))
chk("un almacén, tampoco", req("PRJ-WH") == [], req("PRJ-WH"))
chk("sin obra (fila vieja sin ID), nada", T.requisitos_salida("", *A3) == [])
chk("una obra que ya no existe, nada", req("PRJ-NO") == [])
pon([ps("PRJ-FC", HOY, YO)])
chk("⚠️ con el false car montado: el checklist sin hacer → HACERLO",
    req("PRJ-FC") == [("prestart", "ok"), ("falsecar", "do")], req("PRJ-FC"))
pon([ps("PRJ-FC", HOY, YO)], [fc("PRJ-FC", HOY, ANA)])
chk("hecho por otra persona → FIRMARLO", req("PRJ-FC") == [("prestart", "ok"), ("falsecar", "sign")], req("PRJ-FC"))
pon([ps("PRJ-FC", HOY, YO)], [fc("PRJ-FC", HOY, ANA + YO)])
chk("firmado por mí → ok", req("PRJ-FC") == [("prestart", "ok"), ("falsecar", "ok")], req("PRJ-FC"))
FC.periodo = lambda prj: (date(2026, 11, 20), HOY)            # retirado HOY: ya no se usa
chk("el día de la retirada ya no se pide (se desmonta, no se usa)", req("PRJ-FC") == [("prestart", "ok")],
    req("PRJ-FC"))
FC.periodo = lambda prj: (date(2026, 11, 20), None)
chk("una obra SIN false car no pide el checklist", ("falsecar", "do") not in req("PRJ-1"), req("PRJ-1"))
PS.is_configured = lambda: False
chk("sin Pre-Starts configurados no se pide", req("PRJ-1") == [], req("PRJ-1"))
PS.is_configured = lambda: True
_gp = P.get_project
P.get_project = lambda pid: (_ for _ in ()).throw(RuntimeError("429"))
chk("⚠️ si no se puede leer, NO se bloquea (nadie se queda fichado sin poder salir)", req("PRJ-1") == [])
P.get_project = _gp
pon([ps("PRJ-1", AYER, ANA)])
chk("`dia=`: lo de AYER se mira con AYER (R3)", req("PRJ-1", dia=AYER) == [("prestart", "sign")],
    req("PRJ-1", dia=AYER))
pon([ps("PRJ-FC", AYER, YO)], [fc("PRJ-FC", AYER, ANA)])
chk("…y el checklist del false car también (firmado por otra persona AYER)",
    req("PRJ-FC", dia=AYER) == [("prestart", "ok"), ("falsecar", "sign")], req("PRJ-FC", dia=AYER))
pon([ps("PRJ-1", AYER, ANA)])
chk("`falta_para_salir` = solo lo que falta", T.falta_para_salir("PRJ-1", *A3, dia=AYER)
    and all(r["estado"] != T.SAL_OK for r in T.falta_para_salir("PRJ-1", *A3, dia=AYER)))


class Hoja:
    def __init__(self, filas):
        self.filas, self.escrito = filas, []

    def get_all_records(self, **k):
        return self.filas

    def append_row(self, fila, **k):
        self.escrito.append(("alta", fila))
        self.filas.append({"Name": fila[0], "Project": fila[2], "Clock In": fila[4], "Status": "ABIERTO",
                           "Group": fila[8], "Type": fila[9], "User": fila[10], "ProjectID": fila[11]})

    def batch_update(self, cambios, **k):
        n = int(cambios[0]["range"].split(":")[0][1:]) - 2
        self.escrito.append(("cierre", cambios))
        self.filas[n]["Status"] = "CERRADO"


def fila(tipo, ci, pid=""):
    return {"Name": "installer CI 1", "PIN": "", "Project": PRJS.get(pid, {}).get("Name", ""), "Location": "",
            "Clock In": ci, "Clock Out": "", "Hours": "", "Status": "ABIERTO", "Group": "cliente1", "Type": tipo,
            "User": "installer", "ProjectID": pid}


def usa(filas):
    h = Hoja(filas)
    T._get_worksheet = lambda: (h, None)
    T._cached_records = lambda: h.filas
    return h


_G, _P = T.TIPO_GENERAL, T.TIPO_PROYECTO
_A = ("installer CI 1", "cliente1")
_HJ, _HP = "2026-12-01 07:00:00", "2026-12-01 15:00:00"

sec("2. ⚠️ El motor: no se sale de la obra sin las firmas (regla estricta, R2)")
pon()
h = usa([fila(_G, _HJ), fila(_P, _HP, "PRJ-1")])
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer")
chk("«Leave the site» sin el Pre-Start: NEGADO y sin escribir", not ok and not h.escrito, (ok, m))
chk("…y dice qué falta", "Pre-Start" in m and "can't leave this site" in m, m)
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer", out_ts="2026-12-01 15:30:00")
chk("⚠️ con una hora de HOY tampoco (`out_ts` no es una salida de emergencia)", not ok and not h.escrito, (ok, m))
ok, m = T.cerrar_jornada(*_A, usuario="installer")
chk("⚠️ «Close the workday» tampoco, y la jornada sigue abierta",
    not ok and not h.escrito and h.filas[0]["Status"] == "ABIERTO", (ok, m))
ok, m = T.switch_project(*_A, "Darling", usuario="installer", new_pid="PRJ-FC")
chk("⚠️ cambiar de obra tampoco: ni cierra ni abre la otra (ignoraba el resultado)",
    not ok and not h.escrito and "Pre-Start" in m, (ok, m, h.escrito))
h = usa([fila(_G, _HJ)])
ok, m = T.cerrar_jornada(*_A, usuario="installer")
chk("la JORNADA sin obra («Workday only, no site») se cierra sin pedir nada", ok and len(h.escrito) == 1, (ok, m))
pon([ps("PRJ-FC", HOY, YO)])
h = usa([fila(_G, _HJ), fila(_P, _HP, "PRJ-FC")])
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer")
chk("con el Pre-Start pero sin el checklist del false car: NEGADO, y lo nombra",
    not ok and "false car" in m and "Pre-Start" not in m, m)
pon()
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer")
chk("sin los dos, nombra los dos", not ok and "Pre-Start and false car check" in m, m)
pon([ps("PRJ-FC", HOY, YO)], [fc("PRJ-FC", HOY, YO)])
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer")
chk("con los dos firmados, se sale", ok and len(h.escrito) == 1, (ok, m))
chk("…y el aviso lleva las horas como el reloj (D1)", "Left Darling at" in m and "· 1 h." in m, m)
pon()
h = usa([fila(_G, _HJ), fila(_P, _HP, "PRJ-OF")])
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer")
chk("de la OFICINA se sale sin Pre-Start", ok, (ok, m))
h = usa([fila(_G, _HJ)])
ok, m = T.switch_project(*_A, "Bondi", usuario="installer", new_pid="PRJ-1")
chk("cambiar de obra SIN obra abierta sigue fichando en la nueva", ok and h.escrito and h.escrito[0][0] == "alta",
    (ok, m, h.escrito))
pon([ps("PRJ-1", HOY, YO)])
h = usa([fila(_G, _HJ), fila(_P, _HP, "PRJ-1")])
ok, m = T.switch_project(*_A, "Darling", usuario="installer", new_pid="PRJ-FC")
chk("con todo firmado, cambiar de obra cierra una y abre la otra",
    ok and [e[0] for e in h.escrito] == ["cierre", "alta"], (ok, m, h.escrito))

sec("3. ⚠️ R3: lo olvidado de OTRO día no se bloquea")
pon()
h = usa([fila(_G, "2026-11-30 07:00:00"), fila(_P, "2026-11-30 07:05:00", "PRJ-1")])
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer", out_ts="2026-11-30 15:00:00")
chk("con la hora real se cierra aunque ese día faltara el Pre-Start", ok and len(h.escrito) == 1, (ok, m))
ok, m = T.clock_out(*_A, tipo=_G, usuario="installer")
chk("y «ahora» sigue negado por ser de otro día (v621)", not ok and "previous day" in m, (ok, m))

sec("4. `hm`: las horas como el reloj")
for v, esp in ((0, "0 h"), (None, "0 h"), (0.4167, "25 min"), (7.6667, "7 h 40"), (7, "7 h"), (0.999, "1 h"),
               (10.05, "10 h 03"), ("x", "—"), (-1, "0 h")):
    chk("hm(%r) = %r" % (v, esp), T.hm(v) == esp, T.hm(v))
_m = T.msg_salida([{"doc": T.DOC_FALSECAR}])
chk("el aviso del false car solo", "false car check" in _m and "Pre-Start" not in _m, _m)

# ═════════════════════════════════════════════════════════════════
from streamlit.testing.v1 import AppTest                           # noqa: E402

GUION = r'''
import sys
from datetime import date, datetime
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import timeclock as T, timeclock_ui as U, flash, prestart, clock, correcciones as C, roster
st.session_state["auth"] = {"usuario": "installer", "nombre": "installer CI 1", "rol": "field",
                            "grupo": "cliente1"}
E = st.session_state["_esc"]
st.session_state["_admin_sec"] = E["sec"]
T.is_configured = lambda: True
T._now = lambda: "2026-12-01 16:00:00"
clock.now = lambda *a: datetime(2026, 12, 1, 16, 0)
clock.today = lambda *a: date(2026, 12, 1)
T.open_sessions = lambda *a, **k: E["sess"]
T.resumen_hoy = lambda *a, **k: E["hoy"]
T.resumen_semana = lambda *a, **k: {"general": 8.0, "proyecto": 7.0, "dias": 1}
T.mis_fichajes = lambda *a, **k: E["mios"]
def _req(pid, grupo="", nombre="", usuario="", dia=None):
    st.session_state.setdefault("_dias", []).append(dia)
    return E["req"]
T.requisitos_salida = _req
def _out(*a, **k):
    st.session_state.setdefault("_cierres", []).append(k.get("out_ts"))
    return (True, "ok")
T.clock_out = _out
C.registrar = lambda *a, **k: st.session_state.setdefault("_motivos", []).append(k.get("motivo"))
prestart.hecho_hoy = lambda *a, **k: True
prestart.pendiente_de_firma = lambda *a, **k: {}
U._proyectos_para = lambda rol, u, g: (E["proys"], True)
roster.is_configured = lambda: False
flash.mostrar()
with st.sidebar:
    U.render_sidebar_chrono()
if E.get("dialogo"):
    U._nota_salida({"pid": "PRJ-1", "grupo": "cliente1"})
else:
    U.render_timeclock_tab()
'''

_OBRAS = [{"ID": "PRJ-1", "Name": "Bondi", "Group": "cliente1"}, {"ID": "PRJ-2", "Name": "Otra", "Group": "cliente1"}]
_HOY8 = {"general": 7.6667, "proyecto": 7.25, "sin_asignar": 0.4167, "por_proyecto": {"Bondi": 7.25}}
_HOY0 = {"general": 0.0, "proyecto": 0.0, "sin_asignar": 0.0, "por_proyecto": {}}
_FICHA = {_G: {"clock_in": "2026-12-01 07:00:00", "proyecto": "", "proyecto_id": ""},
          _P: {"clock_in": "2026-12-01 08:40:00", "proyecto": "Bondi", "proyecto_id": "PRJ-1"}}
_NADA = {_G: None, _P: None}
_OLV = {_G: {"clock_in": "2026-11-30 07:00:00", "proyecto": "", "proyecto_id": ""},
        _P: {"clock_in": "2026-11-30 07:05:00", "proyecto": "Bondi", "proyecto_id": "PRJ-1"}}
_M2 = {"tipo": _G, "proyecto": "", "entrada": "2026-12-01 07:00:00", "salida": "2026-12-01 15:00:00",
       "horas": 8.0, "abierto": False}
R_DO = [{"doc": "prestart", "estado": "do", "quien": ""}]
R_SIGN = [{"doc": "prestart", "estado": "sign", "quien": "Ana <b>"}]
R_OK = [{"doc": "prestart", "estado": "ok", "quien": ""}, {"doc": "falsecar", "estado": "ok", "quien": ""}]
R_DOS = [{"doc": "prestart", "estado": "ok", "quien": ""}, {"doc": "falsecar", "estado": "do", "quien": ""}]


def pinta(sess, req=(), sec="fichaje", hoy=None, mios=None, dialogo=False):
    at = AppTest.from_string(GUION, default_timeout=60)
    at.session_state["_esc"] = {"sess": sess, "req": list(req), "sec": sec, "hoy": hoy or _HOY8,
                                "mios": mios if mios is not None else [_M2], "proys": _OBRAS, "dialogo": dialogo}
    at.run()
    chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
    return at


def boton(at, k):
    return next((b for b in at.button if b.key == k), None)


def textos(at):
    _h = [str(getattr(e.proto, "body", "")) for e in at.get("html")]
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [w.value for w in at.warning]
                    + _h)


sec("5. ⚠️ La pantalla, fichado en una obra sin el Pre-Start: salidas BLOQUEADAS")
at = pinta(_FICHA, R_DO)
for k in ("tc_prj_out", "tc_gen_out", "tc_switch_btn"):
    b = boton(at, k)
    chk("«%s» está y BLOQUEADO" % k, b is not None and b.disabled, b and b.disabled)
_s = at.selectbox(key="tc_switch")
_s.select(_s.options[1]).run()
chk("⚠️ con otra obra ELEGIDA, «Switch» sigue bloqueado (sin elegir lo estaría igual: no probaría nada)",
    _s.options[1] != "— pick the site —" and boton(at, "tc_switch_btn").disabled, _s.options)
chk("«Do it» lleva al Pre-Start", boton(at, "tc_req_prestart") is not None and "Do it" in boton(at, "tc_req_prestart").label)
_t = textos(at)
chk("«Before you leave this site» y el candado", "Before you leave this site" in _t
    and "Leaving the site unlocks once it is done and signed by you." in _t, _t[:300])
chk("«not done today»", "not done today" in _t)
at = pinta(_FICHA, R_SIGN)
_t = textos(at)
chk("hecho por otro: «Sign» y quién lo hizo, ESCAPADO", boton(at, "tc_req_prestart") is not None
    and "Sign" in boton(at, "tc_req_prestart").label and "done by Ana &lt;b&gt;, you have not signed it" in _t, _t[:400])
at = pinta(_FICHA, R_DOS)
chk("dos documentos: el candado dice «they»", "once they are done" in textos(at))
chk("…y solo el que falta lleva botón", boton(at, "tc_req_falsecar") is not None and boton(at, "tc_req_prestart") is None)
at = pinta(_FICHA, R_OK)
for k in ("tc_prj_out", "tc_gen_out"):
    chk("todo firmado: «%s» se puede pulsar" % k, boton(at, k) is not None and not boton(at, k).disabled)
_s = at.selectbox(key="tc_switch")
_s.select(_s.options[1]).run()
chk("…y con otra obra elegida, «Switch» también (el control del de arriba)", not boton(at, "tc_switch_btn").disabled)
_t = textos(at)
chk("…y una sola línea verde", "done and signed by you" in _t and "Before you leave" not in _t, _t[:300])
at = pinta(_FICHA, [])
chk("una obra que no pide nada (oficina): sin caja y se sale", "Before you leave" not in textos(at)
    and not boton(at, "tc_prj_out").disabled)
at.button(key="tc_prj_out").click().run()
chk("…y «Leave the site» llama al motor", at.session_state["_cierres"] == [None], at.session_state["_cierres"])

sec("6. La pantalla de todos los días")
at = pinta(_FICHA, R_OK)
_t = textos(at)
chk("la cabecera dice «Timeclock» con el día", "Timeclock" in _t and "Tuesday 01/12/2026 · 16:00" in _t, _t[:200])
chk("⚠️ ya no dice «Time clock» ni el pie con el grupo", "Time clock" not in _t and "group **cliente1**" not in _t, _t[:300])
chk("⚠️ D1: la jornada como el reloj («7 h 40», era «7.67 h»)", "7 h 40" in _t and "7.67" not in _t, _t[:500])
_k = {b.key for b in at.button}
chk("las cuatro cifras son botones", {"tcfig_jorn", "tcfig_proy", "tcfig_sina", "tcfig_sem"} <= _k, sorted(_k))
chk("…con «25 min» y «7 h 15»", any("25 min" in b.label for b in at.button) and any("7 h 15" in b.label for b in at.button))
_exp = [e for e in list(at.expander) + list(at.status) if "latest time entries" in e.label]
chk("el historial empieza cerrado", _exp and not _exp[0].proto.expanded)
at.button(key="tcfig_sem").click().run()
_exp = [e for e in list(at.expander) + list(at.status) if "latest time entries" in e.label]
chk("⚠️ tocar una cifra abre el historial", _exp and _exp[0].proto.expanded)
from core import timeclock_ui as U                                 # noqa: E402
chk("⚠️ D1: el historial, como el reloj («8 h»)", U._fila_hist(_M2)["Hours"] == "8 h", U._fila_hist(_M2))
at = pinta(_NADA, hoy=_HOY0, mios=[])
_k = {b.key for b in at.button}
chk("sin fichar: «Workday only, no site», «I can't make it today» y «Clock in»",
    {"tc_gen_in", "tc_baja", "tc_prj_in"} <= _k, sorted(_k))
chk("…y sin salidas", not ({"tc_prj_out", "tc_gen_out"} & _k))

sec("7. ⚠️ D2: en Timeclock el menú lateral solo dice el estado")
at = pinta(_FICHA, R_DO)
_k = {b.key for b in at.button}
chk("ni sus cronómetros ni sus salidas (los tiene la pantalla al lado)",
    not any(k.startswith("sb_tc_") or k.startswith("sb_ps") for k in _k), sorted(_k))
chk("…y dice dónde y desde cuándo", any("Bondi · since 08:40" in c.value for c in at.sidebar.caption),
    [c.value for c in at.sidebar.caption])
at = pinta(_FICHA, R_DO, sec="herramientas")
for k in ("sb_tc_prj_out", "sb_tc_gen_out"):
    b = boton(at, k)
    chk("⚠️ en otra pantalla, «%s» del menú lateral BLOQUEADO" % k, b is not None and b.disabled, b and b.disabled)
chk("…con el porqué", any("can't leave this site" in c.value for c in at.sidebar.caption),
    [c.value for c in at.sidebar.caption])
at = pinta(_FICHA, R_OK, sec="herramientas")
chk("con todo firmado, el del menú lateral se puede pulsar", not boton(at, "sb_tc_prj_out").disabled)
at = pinta(_OLV, R_DO)
chk("un olvido en Timeclock: el menú lateral solo lo dice (el formulario está en la pantalla)",
    boton(at, "sb_tc_olvido") is None and boton(at, "olv_btn") is not None)

sec("8. ⚠️ R3: el olvido de otro día se cierra, y la corrección dice qué faltaba ese día")
at = pinta(_OLV, R_DO)
_t = " ".join(w.value for w in at.warning)
chk("el aviso dice que ese día faltaba el Pre-Start firmado", "without that day's Pre-Start signed" in _t, _t[:400])
chk("…que la oficina lo verá", "The office will see what was not signed that day" in _t)
chk("…mirado con el día de la ENTRADA (30/11), no con hoy", date(2026, 11, 30) in at.session_state["_dias"],
    at.session_state["_dias"])
at.button(key="olv_btn").click().run()
chk("«Close forgotten session» cierra con la hora real", at.session_state["_cierres"] and all(at.session_state["_cierres"]))
_mo = [m for m in at.session_state["_motivos"] if m]
chk("⚠️ la corrección de la OBRA lo lleva", any("without that day's Pre-Start signed" in m for m in _mo), _mo)
chk("…la de la jornada, no (no es de una obra)", sum("without that day" in m for m in _mo) == 1, _mo)
at = pinta(_OLV, [])
chk("si ese día estaba firmado, nada que decir", "without that day" not in " ".join(w.value for w in at.warning))

sec("9. La ventana al fichar avisa de que sin firmarlo no se sale")
at = pinta(_NADA, R_DO, dialogo=True)
chk("con la obra que lo pide, el candado", any("won't be able to clock out" in c.value for c in at.caption))
at = pinta(_NADA, [], dialogo=True)
chk("en la oficina, nada", not any("won't be able to clock out" in c.value for c in at.caption))

sec("10. El cronómetro: la letra de la app, sin recuadro, y empieza con la hora")
_cap = []
_oh, _oe = st.html, T.elapsed_seconds
st.html = lambda body, **k: _cap.append((body, k))
T.elapsed_seconds = lambda s: 3723
try:
    U._crono("2026-12-01 07:00:00", "#1e8449", "tc_x")
    U._chrono_mini("2026-12-01 07:00:00", "Bondi <b>", "#1a3a5c", "sb_x")
finally:
    st.html, T.elapsed_seconds = _oh, _oe
chk("se pintan los dos", len(_cap) == 2, len(_cap))
if len(_cap) == 2:
    (b1, k1), (b2, k2) = _cap
    chk("con su script (`unsafe_allow_javascript`)", k1.get("unsafe_allow_javascript") and k2.get("unsafe_allow_javascript"))
    chk("empieza con la hora de la pasada (01:02:03), no con «--:--:--»", ">01:02:03</span>" in b1, b1[:200])
    chk("⚠️ sin 'Courier New' (§ 3.1 del manual) y con cifras de ancho fijo",
        "Courier" not in b1 + b2 and "tabular-nums" in b1, b1[:200])
    chk("el del menú lateral, a 21 px con su rótulo ESCAPADO", "font-size:21px" in b2 and "Bondi &lt;b&gt;" in b2, b2[:300])
    chk("el script para su reloj anterior antes de empezar otro", "clearInterval" in b1 and "tc_x" in b1)

sec("11. Los avisos de siempre miran la firma con el LOGIN, como el motor")
_args = []
_opf = PS.pendiente_de_firma
PS.pendiente_de_firma = lambda *a, **k: _args.append(a) or {}
try:
    U._pend_firma_de("PRJ-1", "cliente1")
finally:
    PS.pendiente_de_firma = _opf
chk("`_pend_firma_de` pasa el login (sin él, un homónimo que firmó apagaba el aviso)",
    _args and _args[0][-1] == "installer", _args)

sec("12. Estático")
_src = open("core/timeclock_ui.py", encoding="utf-8").read()
import io as _io                                                   # noqa: E402
import tokenize as _tk                                             # noqa: E402
_sin_com = " ".join(x.string for x in _tk.generate_tokens(_io.StringIO(_src).readline)
                    if x.type not in (_tk.COMMENT, _tk.NL, _tk.NEWLINE))
chk("ya no queda 'Courier New' en Timeclock (en el CÓDIGO: el comentario que lo cuenta no cuenta, trampa 2)",
    "Courier" in _src and "Courier" not in _sin_com)
chk("ni el recuadro de `incrustar`", "incrustar" not in [n.names[0].name for n in ast.walk(ast.parse(_src))
                                                         if isinstance(n, ast.ImportFrom)])
_hu = open("core/home_ui.py", encoding="utf-8").read()
_f = next(n for n in ast.walk(ast.parse(_hu)) if isinstance(n, ast.FunctionDef) and n.name == "render_topbar")
_if = [n for n in ast.walk(_f) if isinstance(n, ast.If) and "_banda_prestart" in ast.unparse(n.test)]
chk("⚠️ la banda de arriba NO sale en Timeclock (la caja del reloj ya lo dice)",
    _if and '!= "fichaje"' in ast.unparse(_if[0].test).replace("'", '"'), [ast.unparse(n.test) for n in _if])
_tc = open("core/timeclock.py", encoding="utf-8").read()
_co = next(n for n in ast.walk(ast.parse(_tc)) if isinstance(n, ast.FunctionDef) and n.name == "clock_out")
chk("⚠️ la regla está en el MOTOR (`clock_out`), por donde pasan las cuatro salidas",
    "falta_para_salir" in ast.unparse(_co))

print("\n%s v717: %d ok, %d fallos" % ("✅" if not fallos else "‼️", n_ok, len(fallos)))
for f in fallos:
    print("   FALLO:", f)
sys.exit(1 if fallos else 0)
