# -*- coding: utf-8 -*-
"""v729 · lo visto midiendo v728 en producción («Arreglalos», 07/12/2026):

  (1) Planning → Panel: las cinco cifras en una fila piden ~985 px. «PROJECTS WITH NOBODY» mide 152 px de texto (el
      nombre de v728; «Jobs with nobody» cabía) y a 1024 px tenía 146 («…»); a 800 se cortaban también «Assigned
      today» y «Clocked in now»; y en el MÓVIL, de dos en dos (172 px), tampoco cabía. Ahora, por el SITIO
      (`@container`): bajo 1000, 3 + 2 sin estirar; bajo 600, de dos en dos con «Projects with nobody» la última, a lo
      ancho; el móvil sigue con lo de v725 (hueco de 8 px), DETRÁS.
  (2) Projects → WhatsApp → Chats: anchos fijos — «Kind» 120 («Project gro…» a 800 px), «Person» 200 («campo000 ·
      hjg,uj…» a 1024) y «Project» 300 (a 400 dejaba sin sitio a los demás).
Las cifras de abajo son las MEDIDAS en producción (v728, 07/12, Source Sans): si la regla cambia, se recalcula con
ellas si caben. Sin red ni hoja real: todo sustituido.
"""
import io
import json
import os
import re
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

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


# ── medidas de producción (v728, 07/12/2026) ──
TXT_NADIE = 152      # «PROJECTS WITH NOBODY» con su icono, px (Range sobre el <p>)
RELLENO = 31.4       # 14 + 14 de relleno + 2,4 de borde izquierdo + 1 del derecho
HUECO = 16           # el `gap` de la fila de columnas
MOVIL_TARJETA = 172  # una tarjeta de dos en dos en un móvil de 375 px (la de v725)
KIND_VISTO = 100     # «Project group» entero en una columna de 100 px (a 1024)
PERSON_CORTADO = 111  # «campo000 · hjg,ujgjg» salía «…» en 111 px
TABLA_1024 = 958     # el ancho de la tabla de chats a 1024 px
AUTO_CHAT, AUTO_ACTIVA = 122, 144   # lo que Streamlit les da a «Chat» y «Assistant reads it» (sin ancho)

from streamlit.testing.v1 import AppTest                          # noqa: E402

sec("1. Planning → Panel: las cifras")
GUION_P = r'''
import streamlit as st
from core import roster as R, roster_ui as RU, timeclock as TC
TC.is_configured = lambda: False
RU._etq = lambda staff=None, grupo="": {}
RU._panel_kpis("G", R.semana_de_trabajo(), [{"User": "ana", "Name": "Ana"}], {}, [], [],
               sp={"obras": ["PRJ-9"], "jefes": []}, quien={})
'''
at = AppTest.from_string(GUION_P, default_timeout=60)
at.run()
chk("el Panel pinta sus cifras sin excepción", not at.exception, [e.value for e in at.exception][:1])
_css = next((m.value for m in at.markdown if "pnl_kpis" in m.value and "<style>" in m.value), "")
_keys = [b.key for b in at.button]
chk("las cinco cifras, y «Projects with nobody» con su clave (`cpxkpi_pnl_sinnadie`, la que busca el `:has`)",
    "cpxkpi_pnl_sinnadie" in _keys and len([k for k in _keys if str(k).startswith("cpxkpi_pnl_")]) == 5, _keys)
chk("el bloque de las cifras mide SU sitio (`container-type`), no la pantalla",
    ".st-key-pnl_kpis{container-type:inline-size}" in _css, _css[:300])
_cont = re.findall(r"@container \(max-width:(\d+)px\)\{(.*?\}\})", _css)
_ws = sorted((int(w) for w, _b in _cont), reverse=True)
chk("dos cortes por el sitio: de tres en tres y de dos en dos", len(_ws) == 2, _ws)
W3, W2 = (_ws + [0, 0])[:2]
_b3 = dict((int(w), b) for w, b in _cont).get(W3, "")
_b2 = dict((int(w), b) for w, b in _cont).get(W2, "")
_cinco = (W3 - 4 * HUECO) / 5 - RELLENO
chk("⚠️ por ENCIMA del corte de tres, las cinco en una fila caben: (%d − 64) / 5 − 31,4 ≥ 152" % W3,
    _cinco >= TXT_NADIE, round(_cinco, 1))
_tres = (W2 - 2 * HUECO) / 3 - RELLENO
chk("⚠️ de tres en tres, cabe hasta el corte de dos: (%d − 32) / 3 − 31,4 ≥ 152" % W2, _tres >= TXT_NADIE,
    round(_tres, 1))
chk("…y de tres en tres, la fila se parte (`flex-wrap`) y la última NO se estira (como el Home y `por_fila`)",
    "flex-wrap:wrap!important" in _b3 and "flex:0 1 calc((100% - 2rem) / 3)!important" in _b3
    and "min-width:calc((100% - 2rem) / 3)!important" in _b3, _b3)
chk("de dos en dos bajo el corte de dos", "flex:1 1 calc(50% - 0.5rem)!important" in _b2, _b2)
chk("⚠️ …y «Projects with nobody» la ÚLTIMA (va a lo ancho: en %d px no cabe)" % MOVIL_TARJETA,
    MOVIL_TARJETA - RELLENO < TXT_NADIE
    and ".st-key-pnl_kpis [data-testid='stColumn']:has(.st-key-cpxkpi_pnl_sinnadie){order:9}" in _b2, _b2)
_i_media = _css.find("@media (max-width: 640px){.st-key-pnl_kpis")
chk("⚠️ lo del móvil de v725 sigue y va DETRÁS (misma especificidad: su hueco de 8 px gana en el teléfono)",
    _i_media > max(_css.rfind("@container"), 0) and "flex:1 1 calc(50% - 4px)!important" in _css[_i_media:],
    _i_media)

sec("2. Projects → WhatsApp → Chats: los anchos")
GUION_W = r'''
import streamlit as st
from core import whatsapp as W, whatsapp_ui as U
W.chats = lambda g=None: [
    {"Chat": "Obra", "Kind": "group", "ProjectID": "PRJ-1", "Person": "", "Active": "YES"},
    {"Chat": "VDCO", "Kind": "person", "ProjectID": "", "Person": "campo000", "Active": "YES"}]
U._obras = lambda g: {"PRJ-1": "QA COPEX 2026-11-27 - Lift 4 - prueba integral"}
U._usuarios = lambda g: {"campo000": "campo000 · hjg,ujgjg"}
U._chats("cliente1")
'''
aw = AppTest.from_string(GUION_W, default_timeout=60)
aw.run()
chk("la tabla de chats se pinta sin excepción", not aw.exception, [e.value for e in aw.exception][:1])
_cols = json.loads(aw.dataframe[0].proto.columns) if aw.dataframe else {}
_w = {c: (_cols.get(c) or {}).get("width") for c in ("Chat", "Kind", "Job", "Person", "Active")}
chk("«Kind» con ancho fijo, y que enseña «Project group» entero (se vio en %d px)" % KIND_VISTO,
    isinstance(_w["Kind"], int) and _w["Kind"] >= KIND_VISTO, _w)
chk("⚠️ «Person» con ancho fijo, más de lo que la cortaba (%d px)" % PERSON_CORTADO,
    isinstance(_w["Person"], int) and _w["Person"] > PERSON_CORTADO + 40, _w)
chk("«Project» con ancho fijo y ya no «large» (400)", isinstance(_w["Job"], int) and _w["Job"] < 400, _w)
_suma = sum(v for v in (_w["Kind"], _w["Job"], _w["Person"]) if isinstance(v, int)) + AUTO_CHAT + AUTO_ACTIVA
chk("⚠️ a 1024 px caben las cinco columnas sin desplazar: %d ≤ %d" % (_suma, TABLA_1024), _suma <= TABLA_1024,
    _w)
chk("…y la tabla sigue diciendo nombres: el tipo, la obra y la persona",
    {o["value"]: o["label"] for o in _cols["Kind"]["type_config"]["options"]}.get("group") == "Project group"
    and {o["value"]: o["label"] for o in _cols["Person"]["type_config"]["options"]}.get("campo000")
    == "campo000 · hjg,ujgjg", _cols.get("Kind"))

print("\n=== verif_v729: %d ok, %d fallos ===" % (n_ok, len(fallos)))
for f in fallos:
    print("   ·", f)
sys.exit(1 if fallos else 0)
