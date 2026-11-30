# -*- coding: utf-8 -*-
"""v561 · LO VISTO VERIFICANDO v560 (decisión del usuario: «Dale»).

  1. Cronograma: «TODAY» ya no pisaba el subtítulo, pero quedaba PEGADO debajo (a 472 px,
     menos de 1 px entre «14 activities» y «TODAY», medido en producción) → aire de verdad.
  2. Home a ≤1280 px CON el menú: las 3 columnas no cabían (a 840, tarjetas KPI de 37 px;
     a 1280, el pie recortado). Por debajo de 1140 px de fila, KPI + mapa a todo el ancho
     y Projects | agenda debajo; los indicadores del resumen, 3 por fila bajo 560 px
     («Credenti als» se partía a mitad de palabra).
  3. La lectura de la IA (y el texto de respaldo sin IA): fechas ISO, «VENCIDA» / «en N d» /
     «s/d» y logins → DD/MM/YYYY, inglés y nombres. El Home: «tipo·login (-3d)» → nombre y
     «expired 3 d ago».

El 4º punto (el clic que se pierde) se reprodujo en una mini-app y su cura va APARTE.
AppTest y funciones con sus dependencias sustituidas: ninguna hoja se toca.
"""
import io
import os
import re
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
fallos, n_ok = [], 0


def chk(q, cond, det=""):
    global n_ok
    if cond:
        n_ok += 1
        print("  ok   " + q)
    else:
        fallos.append(q)
        print("  FALLO " + q + (("  -> " + str(det)) if det != "" else ""))


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


import datetime as dt                                                       # noqa: E402
from core import schedule as S                                              # noqa: E402

# ══════════════════════════════════════════════════════════════════════════════
print("1. Cronograma: aire entre el subtítulo y «TODAY»")
_sch = S.build_schedule(2, dt.date(2026, 10, 1), {}, custom_rows=None)
for _vw in (700, 1000, 1280):
    _svg = S.schedule_svg(_sch, today_day=2, titulo="Obra con un nombre bastante largo", vw=_vw)
    _yt = [float(m.group(1)) for m in re.finditer(r'<text x="18" y="([\d.]+)" font-size="13"', _svg)]
    _ys = [float(m.group(1)) for m in re.finditer(r'<text x="18" y="([\d.]+)" font-size="8.5"', _svg)]
    _yh = [float(m.group(1)) for m in re.finditer(
        r'<text x="[\d.]+" y="([\d.]+)" text-anchor="middle" font-size="8.5" fill="#c0392b" '
        r'font-weight="bold">TODAY<', _svg)]
    chk("lienzo %d: se leen título, subtítulo y «TODAY»" % _vw, bool(_yt and _ys and _yh),
        (_yt, _ys, _yh))
    if _yt and _ys and _yh:
        # tinta a 8,5 px: el subtítulo baja ~2 de su base; «TODAY» (mayúsculas) sube ~6,5.
        _aire = (_yh[0] - 6.5) - (_ys[0] + 2.0)
        chk("⚠️ lienzo %d: ≥ 3 unidades de aire entre subtítulo y «TODAY» (v560 dejaba 0,5)"
            % _vw, _aire >= 3.0, _aire)
        chk("lienzo %d: el título no se sale por arriba y no toca el subtítulo" % _vw,
            _yt[0] - 13 * 0.75 >= 0 and _ys[0] - 8.5 * 0.75 - (_yt[0] + 3) >= 0, (_yt, _ys))

# ══════════════════════════════════════════════════════════════════════════════
print("\n2. Home: lo que se reparte por ancho no parte palabras ni se sale")
# ⚠️ v713 · el Home de tres columnas (`cpx_home_fila`, KPI + mapa | Projects | agenda) y el resumen en desplegable
# (`cpxresumen`, 3 indicadores por fila bajo 560 px) se fueron con el Home viejo. El Home «Operations» reparte por el
# ancho de SU caja (`@container`, no la ventana: el menú abierto o cerrado cambia 300 px), como pedía v561: las cifras
# de 3 en 3 y el dinero de 2 en 2 por debajo de 700 px, la tabla sin «Next step» por debajo de 520, y las píldoras del
# resumen a su ancho (`width="content"`), que pasan enteras a la línea de abajo en vez de partirse.
from core import operaciones_ui as _HO                                       # noqa: E402
_c = _HO._CSS
chk("las cifras y el dinero son contenedores de consultas por ancho",
    ".st-key-ops_cifras,.st-key-ops_cash{container-type:inline-size}" in _c)
_m700 = _c.split("@container (max-width:700px){", 1)[1].split("\n}\n", 1)[0] if "@container (max-width:700px){" in _c else ""
chk("⚠️ bajo 700 px de caja, las cifras de 3 en 3",
    '.st-key-ops_cifras [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{flex:0 1 calc(33.3% - 1rem)' in _m700,
    _m700[:200])
chk("⚠️ …y el dinero de 2 en 2",
    '.st-key-ops_cash [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{flex:0 1 calc(50% - 1rem)' in _m700)
chk("la tabla de obras es un contenedor, y bajo 520 px esconde «Next step» (la 4ª columna)",
    ".st-key-ops_tabla{container-type:inline-size}" in _c
    and '@container (max-width:520px){.st-key-ops_tabla [data-testid="stColumn"]:nth-child(4){display:none!important}}'
    in _c)
_hs = fuente(os.path.join("core", "operaciones_ui.py"))
chk("el estilo va por `st.html` (solo <style>: no ocupa sitio)", "    st.html(_CSS)" in _hs)
chk("⚠️ las píldoras del resumen, a su ancho (no se parten «Credenti als»)",
    'key=f"opsr_{x[\'slug\']}", width="content",' in _hs)


# ══════════════════════════════════════════════════════════════════════════════
print("\n3. Lo que lee la IA (y el texto sin IA)")
from core import admin_digest as AD, auth                                    # noqa: E402
_lu = auth.list_users
auth.list_users = lambda *a, **k: [{"User": "appretince", "Name": "apprentice 1"},
                                   {"User": "jefa", "Name": "Bobo"}]
try:
    _d = {"grupo": "cliente1", "n_activos": 3, "n_total": 3, "avance_prom": 0, "horas": 4,
          "vencidos": [{"nombre": "PRUEBA MOVIL", "dias": -9, "fin": "2026-10-02"}],
          "por_vencer": [{"nombre": "88 walker", "dias": 3, "fin": "2026-10-14"}],
          "retrasos": [], "alarmas": [],
          "near_miss": [{"proyecto": "ZZ", "fecha": "2026-10-10", "desc": ""}],
          "sin_asignar": [], "campo_sin_contacto": ["appretince"],
          "avisos_sin_canal": [{"usuario": "jefa", "rol": "administrator"}],
          "cred_venc": [{"usuario": "appretince", "tipo": "White card", "dias": -3},
                        {"usuario": "appretince", "tipo": "First aid", "dias": 0},
                        {"usuario": "jefa", "tipo": "EWP", "dias": 5}],
          "sobre_presupuesto": []}
    _tx = AD.digest_text(_d)
finally:
    auth.list_users = _lu
chk("⚠️ fechas en DD/MM/YYYY («end 02/10/2026», «14/10/2026», «10/10/2026»)",
    "end 02/10/2026" in _tx and "14/10/2026" in _tx and "10/10/2026" in _tx, _tx)
chk("⚠️ ninguna fecha ISO", not re.search(r"\d{4}-\d{2}-\d{2}", _tx))
chk("⚠️ nombres, no logins (campo sin contacto, avisos sin canal, credenciales)",
    "apprentice 1" in _tx and "Bobo (administrator)" in _tx and "appretince" not in _tx
    and "jefa" not in _tx)
chk("⚠️ en inglés: «expired 3 d ago», «expires today», «in 5 d», «no description»",
    "(expired 3 d ago)" in _tx and "(expires today)" in _tx and "(in 5 d)" in _tx
    and "no description" in _tx)
chk("sin «VENCIDA», «en N d» ni «s/d»",
    "VENCIDA" not in _tx and not re.search(r"\ben \d+ d\b", _tx) and "s/d" not in _tx)

from streamlit.testing.v1 import AppTest                                    # noqa: E402

# ⚠️ v713 · el resumen del día es la franja del Home «Operations»: el detalle de cada indicador va en el `help` de su
# píldora (antes, un clic lo abría debajo). La regla, igual: el nombre y el plazo dicho.
G_CRED = r'''
import streamlit as st
from core import operaciones_ui as HO, auth
st.session_state.setdefault("auth", {"usuario": "jefa", "rol": "administrator", "grupo": "G"})
auth.list_users = lambda *a, **k: [{"User": "appretince", "Name": "apprentice 1"}]
HO._resumen("G", {"retrasos": [], "vencidos": [], "por_vencer": [], "sin_asignar": [], "alarmas": [],
                  "near_miss": [], "campo_sin_contacto": [], "sobre_presupuesto": [],
                  "cred_venc": [{"usuario": "appretince", "tipo": "White card", "dias": -3}]})
'''
at = AppTest.from_string(G_CRED, default_timeout=60)
at.run()
chk("Home: el resumen se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_b = [b for b in at.button if b.key == "opsr_cred"]
chk("se localiza el indicador «Credentials»", len(_b) == 1)
if _b:
    _cap = str(getattr(_b[0], "help", None) or getattr(_b[0].proto, "help", "") or "")
    chk("⚠️ Home: «White card · apprentice 1 (expired 3 d ago)» (salía «White card·appretince (-3d)»)",
        "White card · apprentice 1 (expired 3 d ago)" in _cap and "(-3d)" not in _cap, _cap)

print("")
print("=== %d comprobaciones · %d fallos ===" % (n_ok + len(fallos), len(fallos)))
if fallos:
    for f in fallos:
        print("  - " + f)
    sys.exit(1)
print("TODO OK")
