# -*- coding: utf-8 -*-
"""v708 · Lo TÉCNICO de la parte 2 del diseño visual (lo estético, el Home nuevo, quedó aparte el 29/11: «la parte de
estética la vamos a dejar como está en producción»; guardado en C:\\CopeX\\diseno\\home_oficina_v708):

1. El resumen del día (`admin_digest.group_digest`) cuenta las obras activas como la lista del Home (`P.es_activa`:
   planificada o en curso): una obra EN PAUSA no sale en «Past due date», «Due soon» ni «No crew yet», ni en «N active»
   (decisión del usuario sobre la maqueta: PRJ-0029, «On hold», era una de las 5 vencidas y no salía en Jobs).
   ⚠️ Sus alarmas SÍ siguen (pausar no contesta a quien pidió algo), y `_base` no cambia: la lista de obras del
   Management assistant (`chat_tools`) sigue viendo las que están en pausa.
2. El panel del asistente deja 56 px abajo y su caja baja 50: la insignia de Streamlit Cloud tapaba el extremo derecho
   de «Clear the conversation» (medido en producción con v707).

Nada sale a la red ni escribe: sustitutos de las lecturas.
"""
import os
import re
import sys
from datetime import date, timedelta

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


print("== 1 · El resumen del día: una obra en pausa no cuenta ==")
AD_SRC = _fuente("core/admin_digest.py")
_gd = AD_SRC[AD_SRC.index("def group_digest("):AD_SRC.index("\ndef ", AD_SRC.index("def group_digest(") + 10)]
chk("se extrajo `group_digest` (no pasar en vacío)", len(_gd) > 500, len(_gd))
chk("`en_marcha` = las activas con la regla de Jobs (`P.es_activa`)",
    "en_marcha = [p for p in activos if P.es_activa(p)]" in _gd)
chk("las fechas (vencidas / por vencer) recorren `en_marcha`",
    re.search(r"por_vencer, vencidos = \[\], \[\]\n\s+for p in en_marcha:", _gd) is not None)
chk("«sin gente» recorre `en_marcha`", re.search(r"sin_asig = \[.*\n\s+for p in en_marcha\n", _gd) is not None)
chk("«N active» cuenta `en_marcha`", '"n_activos": len(en_marcha)' in _gd)
chk("las alarmas siguen sobre `activos` (sin cerrar): pausar no las esconde",
    re.search(r"for p in activos if alarmas\.get", _gd) is not None)
_bs = AD_SRC[AD_SRC.index("def _base("):AD_SRC.index("def group_digest(")]
chk("`_base` no cambia: sus «activos» son las no cerradas (el Management assistant ve las de en pausa)",
    '"activos": [p for p in proys if str(p.get("Status", "")) not in _DONE]' in _bs, _bs[:300])

from core import admin_digest, alerts, auth, clock, prestart, projects as P      # noqa: E402
HOY = date(2026, 11, 24)
_obras = [
    {"ID": "PRJ-A", "Name": "En curso vencida", "Status": "In progress", "EndDateEst": str(HOY - timedelta(days=5)),
     "FieldAssigned": "u1", "Progress": "40"},
    {"ID": "PRJ-H", "Name": "En pausa vencida", "Status": "On hold", "EndDateEst": str(HOY - timedelta(days=10)),
     "FieldAssigned": "", "Progress": "20"},
    {"ID": "PRJ-P", "Name": "Planificada", "Status": "Planned", "EndDateEst": str(HOY + timedelta(days=3)),
     "FieldAssigned": "", "Progress": "0"},
    {"ID": "PRJ-C", "Name": "Completada", "Status": "Completed", "EndDateEst": str(HOY - timedelta(days=20)),
     "FieldAssigned": "u1", "Progress": "100"},
]
_rr = [_sustituir(P, list_projects=lambda grupo=None, agrupacion_id=None, incluir_archivados=False, incluir_internos=False:
                  [dict(p) for p in _obras], delays_for=lambda proys: {}, project_hours_bulk=lambda g: {}),
       _sustituir(alerts, is_configured=lambda: True, open_counts_all=lambda: {"PRJ-H": 2, "PRJ-A": 1},
                  seguridad_abiertas_por_obra=lambda: {}),
       _sustituir(prestart, list_prestarts=lambda pid: []),
       _sustituir(auth, list_users=lambda *a, **k: []),
       _sustituir(clock, today=lambda *a, **k: HOY)]
try:
    admin_digest.group_digest.clear()
    D = admin_digest.group_digest("G708")
    _ids = lambda k: sorted(str(x.get("id")) for x in (D.get(k) or []))      # noqa: E731
    chk("«N active»: la en curso y la planificada (2), no la en pausa ni la completada", D.get("n_activos") == 2,
        D.get("n_activos"))
    chk("…de 4 en total", D.get("n_total") == 4, D.get("n_total"))
    chk("«Past due date»: solo la en curso (la en pausa ya no)", _ids("vencidos") == ["PRJ-A"], D.get("vencidos"))
    chk("«Due soon»: la planificada", _ids("por_vencer") == ["PRJ-P"], D.get("por_vencer"))
    chk("«No crew yet»: la planificada (la en pausa sin gente ya no)", _ids("sin_asignar") == ["PRJ-P"],
        D.get("sin_asignar"))
    _al = {str(a.get("id")): a.get("n") for a in D.get("alarmas") or []}
    chk("las alarmas de la obra en pausa SIGUEN (2) junto a las de la en curso (1)", _al == {"PRJ-H": 2, "PRJ-A": 1}, _al)
    _txt = admin_digest.digest_text(D)
    chk("el texto de respaldo dice «2 active project(s) of 4»", "2 active project(s) of 4" in _txt, _txt[:200])
    chk("`_base` sigue dando la en pausa entre las activas (lo que lee `chat_tools`)",
        "PRJ-H" in [str(p.get("ID")) for p in admin_digest._base("G708")["activos"]])
finally:
    for _x in _rr:
        _x()
    admin_digest.group_digest.clear()

print("\n== 2 · El panel del asistente deja sitio a la insignia de Streamlit Cloud ==")
TH = _fuente("core/theme.py")
chk("el panel del asistente deja 56 px abajo",
    '[data-testid="stDialog"] [role="dialog"]:has(.st-key-cpx_chat_hist) {{ padding-bottom: 56px !important; }}' in TH)
# ⚠️ v709 · al día: en el Cloud el panel es un `<section role="dialog">` y `div[role="dialog"]` no encajaba en nada
chk("…con el selector del marcado REAL (`<section role=\"dialog\">` en `stDialog`), no `div[role=\"dialog\"]`",
    'div[role="dialog"]' not in re.sub(r"/\*.*?\*/", "", TH, flags=re.S))
chk("…y la caja de la conversación baja 50 px (base Y alto, que la base manda)",
    "flex: 0 0 max(220px, calc(100vh - 340px)) !important; height: max(220px, calc(100vh - 340px)) !important;" in TH
    and "100vh - 290px" not in TH)
from core import theme                                                           # noqa: E402
_capt = []
_rt = _sustituir(theme.st, markdown=lambda s, *a, **k: _capt.append(str(s)), html=lambda s, *a, **k: _capt.append(str(s)))
try:
    theme.inject()
finally:
    _rt()
_css = "\n".join(_capt)
chk("lo que se inyecta lleva la regla con las llaves bien (una sola, no `{{`)",
    '[data-testid="stDialog"] [role="dialog"]:has(.st-key-cpx_chat_hist) { padding-bottom: 56px !important; }' in _css,
    _css[-300:])

print()
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
