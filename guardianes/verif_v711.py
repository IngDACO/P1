# -*- coding: utf-8 -*-
"""v711 · «Open alarms» cuenta solo lo que le pide algo a la OFICINA (decisión del usuario, 29/11, validando los
reportes de uso de Codex): `alerts.es_alarma` = tipo «problema» (lo del campo y lo de seguridad). Los avisos que la
oficina MANDA al campo («cambio»: en pausa, reanudada, datos cambiados) no cuentan en el resumen del día, la campana,
la cartera, Contacts ni la lista para archivar; en la obra, la oficina los ve aparte («Notices sent to the field, not
read yet») y el campo lo sigue viendo todo junto. En cliente1, las 11 «alarmas» abiertas eran avisos de la oficina.
Y «Today is sun» → «Today is Sunday» (visto midiendo v710).

Nada sale a la red ni escribe: sustitutos y AppTest.
"""
import os
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
FALLOS = []


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if not cond:
        FALLOS.append(nombre)


def _sustituir(obj, **kw):
    viejo = {k: getattr(obj, k) for k in kw}
    for k, v in kw.items():
        setattr(obj, k, v)
    return lambda: [setattr(obj, k, v) for k, v in viejo.items()]


def _fuente(rel):
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read().replace("\r\n", "\n")


print("== 1 · qué es una alarma para la oficina ==")
from core import alerts as AL                                                      # noqa: E402
_P = {"ID": "ALR-1", "ProjectID": "P1", "Type": "problema", "Status": "abierta", "Message": "Rail bent", "CreatedBy": "f1"}
_S = {"ID": "ALR-2", "ProjectID": "P1", "Type": "problema", "Status": "abierta",
      "Message": "Near Miss/Hazard reported: loose guard", "CreatedBy": "f1"}
_C = {"ID": "ALR-3", "ProjectID": "P2", "Type": "cambio", "Status": "abierta",
      "Message": "This project is on hold from today.", "CreatedBy": "admin"}
_C2 = dict(_C, ID="ALR-4", ProjectID="P1")
_R = dict(_P, ID="ALR-5", Status="resuelta")
chk("es_alarma: lo del campo y lo de seguridad sí; el aviso de la oficina no",
    (AL.es_alarma(_P), AL.es_alarma(_S), AL.es_alarma(_C)) == (True, True, False))
_r = _sustituir(AL, _alarmas_visibles=lambda: [_P, _S, _C, _C2, _R])
try:
    chk("open_counts_all: solo las alarmas abiertas (P1: 2; P2, que solo tiene un aviso, no sale)",
        AL.open_counts_all() == {"P1": 2}, AL.open_counts_all())
finally:
    _r()

print("\n== 2 · la obra: la oficina ve los avisos aparte; el campo, todo junto ==")
from streamlit.testing.v1 import AppTest                                           # noqa: E402
_GUION = '''
import sys
sys.path.insert(0, r"C:\\Users\\diego\\P1\\survey_app")
import streamlit as st
from core import projects_ui as PU, alerts
_A = [{"ID": "ALR-1", "ProjectID": "P1", "Type": "problema", "Status": "abierta", "Message": "Rail bent on level 3",
       "CreatedBy": "f1", "Date": "2026-11-28 10:00"},
      {"ID": "ALR-3", "ProjectID": "P1", "Type": "cambio", "Status": "abierta",
       "Message": "This job is on hold from today.", "CreatedBy": "adm", "Date": "2026-11-28 11:00"}]
alerts.list_alerts = lambda pid, estado=None: [a for a in _A if estado in (None, a["Status"])]
PU._nombres_de = lambda l, g=None: [str(x) for x in l]
st.session_state["auth"] = {"usuario": "u", "rol": ROL, "grupo": "G"}
PU._alerts_section("P1", "G", "Obra 1", allow_report=False)
'''


def _pasada(rol):
    at = AppTest.from_string(_GUION.replace("ROL", repr(rol)), default_timeout=60).run()
    md = " ".join(m.value for m in at.markdown)
    exps = [e.label for e in list(at.expander) + list(getattr(at, "status", []))]
    return at, md, exps


_at, _md, _ex = _pasada("administrator")
chk("oficina: el guion pinta sin errores", not _at.exception, [e.value for e in _at.exception][:2])
chk("oficina: la cabecera cuenta 1 (la alarma), no 2", "1 Alerts" in _md and "2 Alerts" not in _md, _md[:300])
chk("oficina: la alarma del campo arriba", "Rail bent on level 3" in _md)
_av = [e for e in _ex if "Notices sent to the field" in e]
chk("oficina: los avisos enviados, aparte y contados («… not read yet (1)»)",
    len(_av) == 1 and "(1)" in _av[0], _ex)
_at2, _md2, _ex2 = _pasada("field")
chk("campo: el guion pinta sin errores", not _at2.exception, [e.value for e in _at2.exception][:2])
chk("campo: lo ve TODO junto, como antes (2, y sin el desplegable de la oficina)",
    "2 Alerts" in _md2 and "This job is on hold" in _md2 and not [e for e in _ex2 if "Notices sent" in e], (_md2[:300], _ex2))

print("\n== 3 · la lista para archivar y quién usa la cuenta ==")
PU_SRC = _fuente("core/projects_ui.py")
chk("archivar: «N open alert(s)» cuenta solo alarmas",
    '_n = len([a for a in alerts.list_alerts(pid, "abierta") if alerts.es_alarma(a)])' in PU_SRC)
_usos = []
for raiz, _d, fs in os.walk(os.path.join(RAIZ, "core")):
    for f in fs:
        if f.endswith(".py"):
            s = open(os.path.join(raiz, f), encoding="utf-8").read()
            if "open_counts_all()" in s and f != "alerts.py":
                _usos.append(f)
chk("`open_counts_all` solo lo usan vistas de oficina/propietario (las que deben contar alarmas)",
    # v713 · la tabla de obras del Home vive en «Operations» (`operaciones_ui`), una vista de oficina
    set(_usos) <= {"admin_digest.py", "clientes_ui.py", "home_ui.py", "operaciones_ui.py", "projects_ui.py"},
    sorted(set(_usos)))

print("\n== 4 · «Today is Sunday», no «Today is sun» ==")
_G2 = '''
import sys
sys.path.insert(0, r"C:\\Users\\diego\\P1\\survey_app")
from datetime import date
from core import operaciones_ui as HO, roster as R, clock
clock.today = lambda *a, **k: date(2026, 11, 29)
R.get_semana = lambda g, l: {}
R.trabajos_idx = lambda g: {}
R.dia_tiene_datos = lambda sem, d: False
HO._equipo("G", HO.equipo_hoy("G"), [])      # v713 · la agenda de Home es «Today's crew» del Home «Operations»
'''
_at3 = AppTest.from_string(_G2, default_timeout=60).run()
_inf = " ".join(i.value for i in list(_at3.info) + list(_at3.caption))
chk("el domingo sin nada: «Today is Sunday and nothing is planned»", "Today is Sunday and nothing is planned" in _inf,
    _inf[:200])
chk("…y ya no «Today is sun»", "Today is sun " not in _inf)

print()
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
