# -*- coding: utf-8 -*-
"""v718 · El false car es del ENCARGADO, y las cifras de «Today» de dos en dos en el móvil (01/12/2026).

Decisiones del usuario:
  · «esta obligación es solo para el encargado de campo: si va un ayudante no tiene que hacer false car. El false car
    solo requiere una forma y es la del encargado de campo». El encargado = el «Head installer» de la obra.
  · Una obra con false car y SIN encargado: se pide a todos hasta que tenga uno; crearla así NO se bloquea, y la alerta
    se queda siempre mientras falte.
  · «Today» de dos en dos en el teléfono, como la maqueta (el «dale» a la propuesta de v717).
  (1) `le_toca`; (2) ⚠️ `requisitos_salida` y `clock_out`: el ayudante sale con su Pre-Start; (3) `pendiente_hoy`, la
  única definición de los avisos; (4) los días sin registro; (5) `sin_encargado` y el asistente; (6) la pantalla del
  checklist (AppTest); (7) la campana (AppTest); (8) la ficha y el alta de la obra; (9) el umbral de «Today».
Sin red ni hoja real: los proyectos, el fichaje y los documentos van en memoria.
"""
import ast
import io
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


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def func(rel, nombre):
    for n in ast.walk(ast.parse(fuente(rel))):
        if isinstance(n, ast.FunctionDef) and n.name == nombre:
            return n
    return None


HOY, AYER, ANTES = date(2026, 12, 1), date(2026, 11, 30), date(2026, 11, 27)
clock.today = lambda *a, **k: HOY
T._now = lambda: "2026-12-01 16:00:00"
T._invalidate_records = lambda: None


def obra(pid, nombre, fc, hi="", estado="In progress"):
    return {"ID": pid, "Name": nombre, "Group": "cliente1", "Type": "Installation", "Status": estado,
            "Progress": 40, "_fc": fc, "HeadInstallers": hi}


PRJS = {"PRJ-FC": obra("PRJ-FC", "Darling", True, "installer"),          # YO soy el encargado
        "PRJ-AY": obra("PRJ-AY", "Ryde", True, "ana"),                   # YO soy ayudante
        "PRJ-SIN": obra("PRJ-SIN", "Bondi *x*", True, ""),               # sin encargado
        "PRJ-DOS": obra("PRJ-DOS", "Parramatta", True, "ana; Installer "),
        "PRJ-1": obra("PRJ-1", "Chatswood", False, "ana"),
        "PRJ-SINC": obra("PRJ-SINC", "Terminada", True, "", "Completed"),
        "PRJ-SINX": obra("PRJ-SINX", "Cancelada", True, "", "Cancelled")}
PSR, FCR = [], []
P.get_project = lambda pid: PRJS.get(str(pid))
P.list_projects = lambda grupo=None, **k: list(PRJS.values())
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


sec("1. `le_toca`: el checklist es del encargado (el Head installer de la obra)")
chk("encargado → se le exige", FC.le_toca(PRJS["PRJ-FC"], "installer"))
chk("⚠️ ayudante → NO se le exige (la regla del usuario)", not FC.le_toca(PRJS["PRJ-AY"], "installer"))
chk("⚠️ obra SIN encargado → a todos (la regla no se pierde por un dato sin rellenar)",
    FC.le_toca(PRJS["PRJ-SIN"], "installer"))
chk("sin login no se sabe quién es → se exige (estricta, R2)", FC.le_toca(PRJS["PRJ-AY"], ""))
chk("dos encargados, con espacios y mayúsculas → los dos", FC.le_toca(PRJS["PRJ-DOS"], "installer")
    and FC.le_toca(PRJS["PRJ-DOS"], "ANA"), FC.encargados(PRJS["PRJ-DOS"]))
chk("el login del encargado, sin importar mayúsculas", FC.le_toca(PRJS["PRJ-AY"], " Ana "))
chk("`encargados` son los LOGIN (`projects.head_installers`)", FC.encargados(PRJS["PRJ-AY"]) == ["ana"])

sec("2. ⚠️ Para SALIR: al ayudante, solo su Pre-Start; al encargado, también el checklist")
pon([ps("PRJ-AY", HOY, YO)])
chk("⚠️ ayudante con su Pre-Start firmado y el checklist SIN hacer → puede salir",
    req("PRJ-AY") == [("prestart", "ok")], req("PRJ-AY"))
pon()
chk("ayudante sin Pre-Start → solo el Pre-Start", req("PRJ-AY") == [("prestart", "do")], req("PRJ-AY"))
pon([ps("PRJ-AY", HOY, YO)], [fc("PRJ-AY", HOY, ANA)])
chk("ayudante con el checklist hecho por el encargado y sin su firma → no se le pide firmarlo",
    req("PRJ-AY") == [("prestart", "ok")], req("PRJ-AY"))
pon([ps("PRJ-FC", HOY, YO)])
chk("encargado sin el checklist → HACERLO", req("PRJ-FC") == [("prestart", "ok"), ("falsecar", "do")],
    req("PRJ-FC"))
pon([ps("PRJ-FC", HOY, YO)], [fc("PRJ-FC", HOY, ANA)])
chk("encargado, hecho por otro antes → FIRMARLO", req("PRJ-FC") == [("prestart", "ok"), ("falsecar", "sign")],
    req("PRJ-FC"))
pon([ps("PRJ-FC", HOY, YO)], [fc("PRJ-FC", HOY, YO)])
chk("encargado con todo firmado → ok", req("PRJ-FC") == [("prestart", "ok"), ("falsecar", "ok")], req("PRJ-FC"))
pon([ps("PRJ-SIN", HOY, YO)])
chk("⚠️ obra SIN encargado → a mí también", req("PRJ-SIN") == [("prestart", "ok"), ("falsecar", "do")],
    req("PRJ-SIN"))
pon([ps("PRJ-DOS", HOY, YO)], [fc("PRJ-DOS", HOY, ANA)])
chk("dos encargados: la hizo el otro → yo la firmo (una sola forma)",
    req("PRJ-DOS") == [("prestart", "ok"), ("falsecar", "sign")], req("PRJ-DOS"))
pon([ps("PRJ-AY", AYER, YO)])
chk("R3 (otro día): el ayudante, también solo el Pre-Start", req("PRJ-AY", dia=AYER) == [("prestart", "ok")],
    req("PRJ-AY", dia=AYER))


class Hoja:
    def __init__(self, filas):
        self.filas, self.escrito = filas, []

    def get_all_records(self, **k):
        return self.filas

    def append_row(self, fila, **k):
        self.escrito.append(("alta", fila))

    def batch_update(self, cambios, **k):
        self.escrito.append(("cierre", cambios))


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
pon([ps("PRJ-AY", HOY, YO)])
h = usa([fila(_G, _HJ), fila(_P, _HP, "PRJ-AY")])
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer")
chk("⚠️ el motor: el ayudante SALE de la obra con el checklist sin hacer", ok and len(h.escrito) == 1, (ok, m))
pon([ps("PRJ-FC", HOY, YO)])
h = usa([fila(_G, _HJ), fila(_P, _HP, "PRJ-FC")])
ok, m = T.clock_out(*_A, tipo=_P, usuario="installer")
chk("⚠️ el motor: el ENCARGADO no sale sin él, y lo nombra", not ok and not h.escrito and "false car" in m, (ok, m))
ok, m = T.cerrar_jornada(*_A, usuario="installer")
chk("…ni cerrando la jornada", not ok and not h.escrito, (ok, m))

sec("3. `pendiente_hoy`: la ÚNICA definición de los avisos (banda, ventana, menú lateral, asistente)")
pon()
chk("ayudante, sin hacer → nada", FC.pendiente_hoy(PRJS["PRJ-AY"], "cliente1", "installer CI 1", "installer") == "")
pon(fc_filas=[fc("PRJ-AY", HOY, ANA)])
chk("ayudante, hecho y sin su firma → nada",
    FC.pendiente_hoy(PRJS["PRJ-AY"], "cliente1", "installer CI 1", "installer") == "")
pon()
chk("encargado, sin hacer → HACER",
    FC.pendiente_hoy(PRJS["PRJ-FC"], "cliente1", "installer CI 1", "installer") == FC.HACER)
pon(fc_filas=[fc("PRJ-FC", HOY, ANA)])
chk("encargado, hecho por otro → FIRMAR",
    FC.pendiente_hoy(PRJS["PRJ-FC"], "cliente1", "installer CI 1", "installer") == FC.FIRMAR)
pon()
chk("sin encargado → HACER (a todos)",
    FC.pendiente_hoy(PRJS["PRJ-SIN"], "cliente1", "installer CI 1", "installer") == FC.HACER)
FC.periodo = lambda prj: (None, None)
chk("sin montar → nada, ni al encargado",
    FC.pendiente_hoy(PRJS["PRJ-FC"], "cliente1", "installer CI 1", "installer") == "")
FC.periodo = lambda prj: (date(2026, 11, 20), None)
for rel, fn in (("core/home_ui.py", "_banda_falsecar"), ("core/timeclock_ui.py", "_falsecar_toca")):
    _f = func(rel, fn)
    chk("`%s` pasa por `pendiente_hoy` con el login" % fn,
        _f is not None and "pendiente_hoy" in ast.unparse(_f) and "usuario" in ast.unparse(_f))

sec("4. Los días sin registro: un día de SOLO ayudantes no falta el checklist")
_OBRAS = {(AYER, "PRJ-AY"): {"nombre": "Ryde", "usuarios": {"installer"}},
          (ANTES, "PRJ-AY"): {"nombre": "Ryde", "usuarios": {"installer", "ana"}},
          (AYER, "PRJ-FC"): {"nombre": "Darling", "usuarios": {"installer"}},
          (AYER, "PRJ-SIN"): {"nombre": "Bondi", "usuarios": {"installer"}},
          (AYER, "PRJ-1"): {"nombre": "Chatswood", "usuarios": {"installer"}}}
T.obras_por_dia = lambda grupo, desde=None, hasta=None: dict(_OBRAS)
pon([ps(p, d, YO) for (d, p) in _OBRAS])
_d = {(x["fecha"], x["pid"]): x["falta"] for x in FC.dias_sin_registro("cliente1", hoy=HOY)}
chk("⚠️ un día con solo el ayudante → NO es un día sin registro", (AYER, "PRJ-AY") not in _d, _d)
chk("el día que fue el encargado → falta el checklist", _d.get((ANTES, "PRJ-AY")) == ["falsecar"], _d)
chk("la obra del encargado → falta", _d.get((AYER, "PRJ-FC")) == ["falsecar"], _d)
chk("la obra sin encargado → falta (a todos)", _d.get((AYER, "PRJ-SIN")) == ["falsecar"], _d)
chk("una obra sin false car → nada", (AYER, "PRJ-1") not in _d, _d)
pon()
_d = {(x["fecha"], x["pid"]): x["falta"] for x in FC.dias_sin_registro("cliente1", hoy=HOY)}
chk("el Pre-Start sigue faltando para TODOS (también el día del ayudante)",
    _d.get((AYER, "PRJ-AY")) == ["prestart"], _d)

sec("5. `sin_encargado` (la alerta de la oficina) y el asistente")
_s = [o["id"] for o in FC.sin_encargado("cliente1")]
chk("la obra con false car y sin encargado sale", "PRJ-SIN" in _s, _s)
chk("con encargado, sin false car, terminada o cancelada: no", not {"PRJ-FC", "PRJ-AY", "PRJ-DOS", "PRJ-1",
                                                                    "PRJ-SINC", "PRJ-SINX"} & set(_s), _s)
chk("…con su nombre", FC.sin_encargado("cliente1")[0]["nombre"] == "Bondi *x*")
from core import chat_tools as CT                                 # noqa: E402
_ctx = {"grupo": "cliente1", "usuario": "installer", "nombre": "installer CI 1", "rol": "field"}
pon([ps("PRJ-AY", HOY, YO)])
_e = CT._estado_del_dia(PRJS["PRJ-AY"], "PRJ-AY", _ctx)
chk("⚠️ el asistente al ayudante: no se le pide, y NO dice «done» (sería falso)",
    _e["false_car_check"].startswith("not_required_for_you") and "head installer" in _e["false_car_check"], _e)
pon([ps("PRJ-FC", HOY, YO)])
_e = CT._estado_del_dia(PRJS["PRJ-FC"], "PRJ-FC", _ctx)
chk("…y al encargado, «missing»", _e["false_car_check"] == "missing", _e)
_g = fuente("core/chat_agent.py")
chk("la guía del asistente cuenta la regla", "es la del ENCARGADO, el **Head installer** de la obra" in _g
    and "Un ayudante solo necesita el Pre-Start." in _g and "un día de solo ayudantes no falta" in _g)

# ═════════════════════════════════════════════════════════════════
from streamlit.testing.v1 import AppTest                           # noqa: E402

GUION_FC = r'''
import sys, json
from datetime import date
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import falsecar as FC, falsecar_ui as U, clock, auth
E = st.session_state["_esc"]
st.session_state["auth"] = {"usuario": E["u"], "nombre": E["n"], "rol": "field", "grupo": "cliente1"}
clock.today = lambda *a, **k: date(2026, 12, 1)
FC._records = lambda: E["fc"]
FC.is_configured = lambda: True
FC.tiene = lambda prj: True
FC.periodo = lambda prj: (date(2026, 11, 20), None)
FC.de_obra = lambda pid: []
auth.list_users = lambda g=None, **k: [{"User": "ana", "Name": "Ana <b>López</b>"},
                                       {"User": "installer", "Name": "installer CI 1"}]
U.render(E["prj"], "cliente1", "field", E["u"], E["n"])
'''


def pinta_fc(prj, u, n, filas):
    at = AppTest.from_string(GUION_FC, default_timeout=60)
    at.session_state["_esc"] = {"prj": prj, "u": u, "n": n, "fc": filas}
    at.run()
    chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
    return at


def textos(at):
    _h = [str(getattr(e.proto, "body", "")) for e in at.get("html")]
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [w.value for w in at.warning]
                    + [i.value for i in at.info] + _h)


def boton(at, k):
    return next((b for b in at.button if b.key == k), None)


sec("6. La pantalla del checklist (AppTest)")
_FIR = fc("PRJ-AY", HOY, ANA)
at = pinta_fc(PRJS["PRJ-AY"], "installer", "installer CI 1", [_FIR])
_t = textos(at)
chk("⚠️ al ayudante NO se le pide firmar (ni el botón ni el lienzo)", boton(at, "fc_tarde_ok_PRJ-AY") is None
    and "sign it**" not in _t, _t[:300])
chk("…ve el registro, sin decirle que ya está en él (no lo está)",
    "This project already has the checklist for that day." in _t and "you are already on it" not in _t, _t[:300])
chk("dice de quién es la forma, con el nombre ESCAPADO",
    "This is the head installer's form:" in _t and "Ana <b>López</b>" not in _t and "López" in _t, _t[:400])
at = pinta_fc(PRJS["PRJ-FC"], "installer", "installer CI 1", [fc("PRJ-FC", HOY, ANA)])
chk("al encargado, hecho por otro: SÍ se le pide firmar", boton(at, "fc_tarde_ok_PRJ-FC") is not None)
at = pinta_fc(PRJS["PRJ-FC"], "installer", "installer CI 1", [fc("PRJ-FC", HOY, ANA + YO)])
chk("…y firmado, «you are already on it»", "you are already on it" in textos(at))
at = pinta_fc(PRJS["PRJ-SIN"], "installer", "installer CI 1", [fc("PRJ-SIN", HOY, ANA)])
_t = textos(at)
chk("sin encargado: lo dice, y se le pide firmar a cualquiera", "This project has no **head installer**" in _t
    and boton(at, "fc_tarde_ok_PRJ-SIN") is not None, _t[:300])
at = pinta_fc(PRJS["PRJ-AY"], "installer", "installer CI 1", [])
chk("sin hacer, el ayudante PUEDE hacerlo (no se le exige, pero no se le prohíbe)",
    any("fc_res_" in str(r.key) for r in at.radio), [r.key for r in at.radio][:3])

GUION_BELL = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import falsecar as FC, home_ui as H, admin_digest, toolruns, quotes, credentials, inventory
E = st.session_state["_esc"]
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": E["rol"], "grupo": "cliente1"}
admin_digest.group_digest = lambda g: {}
toolruns.survey_por_decidir = lambda g: []
quotes.seguimiento = lambda g: []
credentials.is_configured = lambda: False
inventory.is_configured = lambda: False
FC.sin_encargado = lambda g: [{"id": "PRJ-SIN", "nombre": "Bondi *x*"}]
st.session_state["_items"] = H._alertas_items("cliente1")
if E.get("ir"):
    H.navegar = lambda *a, **k: st.session_state.__setitem__("_nav", list(a))
    H._ir_alerta(("obra_datos", "PRJ-SIN"), "cliente1")
'''

sec("7. La campana de la oficina (AppTest)")
at = AppTest.from_string(GUION_BELL, default_timeout=60)
at.session_state["_esc"] = {"rol": "administrator"}
at.run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_it = [i for i in at.session_state["_items"] if i.get("destino") == ("obra_datos", "PRJ-SIN")]
chk("⚠️ la oficina tiene la alerta de la obra sin encargado", len(_it) == 1, at.session_state["_items"])
chk("…con el nombre de la obra como DATO (escapado)", _it and "Bondi \\*x\\*" in _it[0]["texto"]
    and "no head installer" in _it[0]["texto"], _it)
at = AppTest.from_string(GUION_BELL, default_timeout=60)
at.session_state["_esc"] = {"rol": "field"}
at.run()
chk("al campo no le sale", not [i for i in at.session_state["_items"] if i.get("destino", ("",))[0] == "obra_datos"])
at = AppTest.from_string(GUION_BELL, default_timeout=60)
at.session_state["_esc"] = {"rol": "administrator", "ir": True}
at.run()
chk("tocarla lleva a la obra, a «Data» y baja a elegir el encargado (nada pasivo)",
    at.session_state["_prjsel_pending"] == "PRJ-SIN" and at.session_state["_prj_sec_pending"] == "✏️ Datos"
    and at.session_state["_bajar_cpx_prj_sin_enc"] is True and at.session_state["_nav"][0] == "proyectos",
    [at.session_state[k] for k in ("_prjsel_pending", "_prj_sec_pending")])

sec("8. La ficha y el alta de la obra (la alerta se queda; crearla sin encargado NO se bloquea)")
_dp = ast.unparse(func("core/projects_ui.py", "_detalle_proyecto"))
chk("la ficha avisa arriba, solo a gestión y no en una obra cerrada",
    "This project uses a false car and has no **head installer**" in _dp and "_rol_ok and (not (P.es_completada(prj) "
    "or P.es_cancelada(prj) or est == 'Archived'))" in _dp, "")
# ⚠️ v756 · al día: desde v730 «Set the stops in Data» pone también «✏️ Datos» en esta función, y buscarlo en toda
# ella aprobaba con este botón mandando a otra sección (lo destapó romper_v718). Se mira lo que hace ESTE botón.
_i_enc = _dp.find("key=f'prj_enc_{pid}'")
_tras_enc = _dp[_i_enc:_dp.find("st.rerun()", _i_enc)] if _i_enc > 0 else ""
chk("…con «Choose the head installer», que lleva a Data y baja", "Choose the head installer" in _dp
    and "st.session_state['_prj_sec_pending'] = '✏️ Datos'" in _tras_enc
    and "st.session_state['_bajar_cpx_prj_sin_enc'] = True" in _tras_enc, _tras_enc[:160])
_i_av, _i_radio = _dp.find("Choose the head installer"), _dp.find("Project section")
chk("…ANTES del selector de secciones (se ve en todas)", 0 < _i_av < _i_radio, (_i_av, _i_radio))
_i_cont, _i_form = _dp.find("st.container(key='cpx_prj_sin_enc')"), _dp.find("st.form(f'edit_{pid}'")
chk("en Data, el bloque al que se baja va JUSTO encima del formulario y lo envuelve con «start»",
    0 < _i_cont < _i_form and "_bajar_a('cpx_prj_sin_enc', '_bajar_cpx_prj_sin_enc', bloque='start')" in _dp)
chk("bajo «Head installer/s» de la edición, qué hace el encargado con false car",
    "With a false car, the head installer does its daily check. Without one, everyone on site has to sign it." in _dp)
_src = fuente("core/projects_ui.py")
chk("al crear con false car: el aviso bajo «Head installer/s»",
    "if st.session_state.get(_clave_fc(key)):\n                c1.caption(" in _src)
_alta = [n for n in ast.walk(ast.parse(_src)) if isinstance(n, ast.If)
         and "_clave_fc(key)" in ast.unparse(n.test) and "not ing" in ast.unparse(n.test)]
chk("⚠️ creada sin encargado: se AVISA y NO se bloquea (sin `return`, decisión del usuario)",
    len(_alta) == 1 and "flash.aviso" in ast.unparse(_alta[0])
    and not any(isinstance(x, ast.Return) for x in ast.walk(_alta[0])), len(_alta))
_ia = _src.find("if _es_inst and st.session_state.get(_clave_fc(key)) and not ing")
chk("…y el aviso va DESPUÉS de crearla (`create_project`)", _src.find("ok, res = P.create_project(") < _ia, _ia)

sec("9. «Today» de dos en dos en el teléfono (como la maqueta)")
from core import timeclock_ui as TU                               # noqa: E402
chk("la caja estrecha es la de menos de 280 px (con 340 se apilaban en el teléfono)",
    '@container (max-width:280px){.st-key-tc_figs' in TU._CSS_TC and "max-width:340px" not in TU._CSS_TC)
chk("…y de base, dos por fila", "flex:0 1 calc(50% - 1rem)!important" in TU._CSS_TC)

print("\n=== %d verde · %d rojo ===" % (n_ok, len(fallos)))
if fallos:
    for f in fallos:
        print("  ✗", f)
    sys.exit(1)
