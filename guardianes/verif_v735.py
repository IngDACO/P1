# -*- coding: utf-8 -*-
"""v735 · El verbo de cada fila cerrada de «Needs you today» se estrecha por el ancho del CUADRO, no de la pantalla
(visto al medir v734 en producción; «Dale»).

A   El cuadro (`ops_necesita`) es un contenedor con nombre (`opsbox`) y, bajo `_VERBO_ESTRECHO_PX`, el verbo pasa de
    118 px con su icono a 86 sin icono. Antes era `@media (max-width:640px)`: a 768 (la tableta) el cuadro mide 256 px
    y el verbo (118) era más ancho que su texto (100 px), y las filas ocupaban 2-3 líneas.
B   El umbral, contra lo MEDIDO en producción (contenido del cuadro: 427 px a 1280, 327 a 1024, 323 a 375, 227 a 768):
    a 1280 sigue el verbo ancho con su icono; a 1024, 375 y 768, el estrecho.
C   Todos los verbos caben en 86 px: medido en una mini-app con los módulos reales (8 caracteres, «New date» y
    «Schedule», en una línea a 86 px con 6 px de relleno). Un verbo más largo pide volver a medir.

Sin red ni escrituras.
"""
import ast
import io
import os
import re
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS = []
N_OK = [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


from core import necesita_ui as NU                                              # noqa: E402
from core import operaciones_ui as OU                                           # noqa: E402

P = NU._CSS
ANCHO = '[class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{flex:0 0 118px!important}'
ESTRECHO = '[class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{flex:0 0 86px!important}'
SIN_ICONO = '[class*="st-key-opsn_v_"] button span:has(> [data-testid="stIconMaterial"]){display:none!important}'
RELLENO = '[class*="st-key-opsn_v_"] button{padding-left:6px!important;padding-right:6px!important}'

# ═════════════════════════════════════════════════════════════════
print("A. El verbo, por el ancho del cuadro")
chk("el cuadro es un contenedor con nombre (`opsbox`)", ".st-key-ops_necesita{container:opsbox/inline-size}" in P, P[-900:])
chk("…y es el cuadro de verdad: `render` lo abre con `key=\"ops_necesita\"`",
    'with st.container(key="ops_necesita"):' in fuente("core/necesita_ui.py"))
chk("…y su CSS se emite dentro (`st.markdown(_CSS`)", "st.markdown(_CSS" in fuente("core/necesita_ui.py"))
_otros = [f for f in os.listdir(os.path.join(RAIZ, "core")) if f.endswith(".py") and f != "necesita_ui.py"
          and "opsbox" in fuente("core/" + f)]
chk("`opsbox` no lo usa otro módulo (la consulta no la captura otro contenedor)", not _otros, _otros)
chk("ningún otro estilo del Home le cambia el `container` al cuadro",
    not re.search(r"\.st-key-ops_necesita\{[^}]*container", OU._CSS), re.findall(r"\.st-key-ops_necesita\{[^}]*\}", OU._CSS))
_ini = P.find("@container opsbox (max-width:%dpx){" % NU._VERBO_ESTRECHO_PX)
chk("la consulta `@container opsbox (max-width:%d px)`" % NU._VERBO_ESTRECHO_PX, _ini > 0)
_bloq = P[_ini:]
_bloq = _bloq[:_bloq.find("\n}")]
chk("dentro, el verbo a 86 px, sin su icono y con 6 px de relleno",
    ESTRECHO in _bloq and SIN_ICONO in _bloq and RELLENO in _bloq, _bloq)
chk("fuera, el verbo de 118 px (sin condición) y ANTES de la consulta (gana la de dentro)",
    P.count(ANCHO) == 1 and 0 < P.find(ANCHO) < _ini and ANCHO not in _bloq, (P.find(ANCHO), _ini))
chk("y la de 86 px, solo dentro (una vez)", P.count(ESTRECHO) == 1 and P.count(SIN_ICONO) == 1)
chk("⚠️ ninguna regla del panel depende del ancho de la PANTALLA (`@media`): el cuadro va en columnas del Home",
    "@media" not in P, re.findall(r"@media[^{]*", P))
_src = fuente("core/necesita_ui.py")
_css_src = _src[_src.find('_CSS = f"""<style>'):]
_css_src = _css_src[:_css_src.find('</style>"""')]
chk("en el código, el CSS sin `@media (max-width:640px)`", _css_src and "640px" not in _css_src, _css_src[-500:])

# ═════════════════════════════════════════════════════════════════
print("B. El umbral, contra lo medido")
# lo medido en producción el 08/12/2026 (ancho de CONTENIDO del cuadro `ops_necesita`, en px, con v734)
MEDIDO = {"1280": 427, "1024": 327, "375": 323, "768": 227}
GAP = 8                                         # el hueco entre columnas del cuadro (`.5rem`, operaciones_ui)
chk("el hueco es el del Home", '.st-key-ops_necesita [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;'
    'gap:.5rem!important}' in OU._CSS)
chk("a 1280 (427 px) el verbo ancho, con su icono", MEDIDO["1280"] > NU._VERBO_ESTRECHO_PX)
chk("a 1024, 375 y 768 (327, 323 y 227 px), el estrecho",
    max(MEDIDO["1024"], MEDIDO["375"], MEDIDO["768"]) <= NU._VERBO_ESTRECHO_PX)
_txt_antes = MEDIDO["768"] - 118 - GAP
_txt_ahora = MEDIDO["768"] - 86 - GAP
chk("⚠️ a 768 el texto deja de ser más estrecho que su verbo (%d < 118 → %d > 86)" % (_txt_antes, _txt_ahora),
    _txt_antes < 118 and _txt_ahora > 86)
chk("a 1280 el texto sigue con más de 280 px junto al verbo ancho", MEDIDO["1280"] - 118 - GAP > 280)
chk("el umbral del verbo y el primer escalón del panel no se cruzan: el panel vive DENTRO del cuadro (más estrecho)",
    NU._APILA_PX <= NU._VERBO_ESTRECHO_PX)

# ═════════════════════════════════════════════════════════════════
print("C. Los verbos caben en 86 px")
_verbos = {}
for n in ast.walk(ast.parse(fuente("core/operaciones_ui.py"))):
    if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_tipo" and len(n.args) > 3:
        a = n.args[3]
        if isinstance(a, ast.Call) and getattr(a.func, "id", "") == "t" and isinstance(a.args[0], ast.Constant):
            _verbos[n.args[0].value] = a.args[0].value
chk("se leen los verbos de las filas (15 tipos)", len(_verbos) >= 15, _verbos)
MAX_MEDIDO = 8                                  # «New date» y «Schedule», en una línea a 86 px (mini-app, 08/12/2026)
chk("ninguno pasa de %d caracteres (lo medido)" % MAX_MEDIDO, all(len(v) <= MAX_MEDIDO for v in _verbos.values()),
    {k: v for k, v in _verbos.items() if len(v) > MAX_MEDIDO})
from core.lang_es import TEXTOS                                                 # noqa: E402
_es = {v: TEXTOS[v] for v in list(_verbos.values()) + ["Hide"] if v in TEXTOS}
chk("…ni su traducción al español, si la tienen (hoy ninguna)", all(len(x) <= MAX_MEDIDO for x in _es.values()), _es)
chk("el verbo sigue en una línea (`nowrap`): si no cupiera, se vería", '[class*="st-key-opsn_v_"] button p{font-size:'
    in OU._CSS and "font-weight:700!important;white-space:nowrap!important}" in OU._CSS)

print()
print("verif_v735: %d FALLOS (%d OK)" % (len(FALLOS), N_OK[0]) if FALLOS else "verif_v735: TODO OK (%d)" % N_OK[0])
sys.exit(1 if FALLOS else 0)
