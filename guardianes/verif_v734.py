# -*- coding: utf-8 -*-
"""v734 · La página ya no SALTA tras una acción, y el panel de «Needs you today» cabe en el móvil y en la tableta
(visto al medir v733 en producción; «Dale no dejes nada pendiente»).

A   `flash.mostrar` emite su bloque SIEMPRE (vacío sin aviso): Streamlit coloca cada elemento por su posición, y un
    bloque que solo existía con aviso desplazaba todo lo de detrás (medido en producción a 375 px: 1142 → 970 → 806 al
    tocar «Save the renewed one» y a 0 al resolver una alarma; en una mini-app con los módulos reales, el botón tocado
    de 300 a 593 px antes y 0 px después). Y como Streamlit reusa los nodos, cada aviso NUEVO va en la ranura `_a`/`_b`
    alterna; la repetición de v560 conserva la suya.
B   `theme`: el bloque vacío no se ve; con la ranura `_b` la animación se llama `cpxFlashFueraB` (idéntica): un nombre
    nuevo la reinicia (con el mismo nodo, el segundo aviso salía ya desvanecido: medido en la mini-app). También con
    «reducir movimiento».
C   `necesita_ui`: las filas con campos se apilan por el ancho del PANEL (`@container`), en dos escalones fijados con
    lo medido en producción (contenido del panel: 395 px a 1280, 295 a 1024, 292 a 375, 194 a 768).
D   El paginador «‹ 1 of 3 ›» con iconos de 21 px, de la escala (el carácter salía a 14 px).

Sin red ni escrituras.
"""
import ast
import io
import os
import re
import sys
import time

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


from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import flash                                                          # noqa: E402
from core import theme                                                          # noqa: E402
from core import necesita_ui as NU                                              # noqa: E402

# ═════════════════════════════════════════════════════════════════
print("A. El aviso: su bloque, SIEMPRE")
G = ("import sys\n"
     "sys.path.insert(0, %r)\n"
     "import streamlit as st\n"
     "from core import flash\n"
     "flash.mostrar()\n"
     "st.markdown('MARCA')\n") % RAIZ


def _id(n):
    return str(getattr(getattr(n, "proto", None), "id", "") or "")


def _marca(at):
    return next((i for i, n in at.main.children.items() if getattr(n, "value", None) == "MARCA"), None)


def _bloque(at):
    n = at.main.children.get(0)
    return n if n is not None and _id(n).endswith("-" + flash.BLOQUE) else None


def _ranura(at):
    b = _bloque(at)
    if b is None:
        return None
    h = list(b.children.values())
    return _id(h[0]).rsplit("-", 1)[-1] if h else ""


at = AppTest.from_string(G, default_timeout=60).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:2])
_sin = _marca(at)
chk("SIN aviso, el bloque `cpx_flash` está igual (vacío) y lo de detrás va en la posición 1",
    _bloque(at) is not None and _ranura(at) == "" and _sin == 1, (_sin, [_id(n) for n in at.main.children.values()]))
at.session_state["_flash_cola"] = [("success", "Hola")]
at.run()
_con = _marca(at)
chk("⚠️ CON aviso, lo de detrás NO se mueve de posición (era lo que hacía saltar la página)",
    _con == _sin == 1, (_sin, _con))
_r1 = _ranura(at)
chk("…el aviso va dentro del bloque, en su ranura `cpx_flash_a`/`_b`", _r1 in ("cpx_flash_a", "cpx_flash_b")
    and [s.value for s in at.success] == ["Hola"], (_r1, [s.value for s in at.success]))
at.run()
chk("…la repetición de v560 (otra pasada enseguida, sin aviso nuevo) lo enseña con la MISMA ranura",
    _ranura(at) == _r1 and [s.value for s in at.success] == ["Hola"], (_ranura(at), [s.value for s in at.success]))
at.session_state["_flash_cola"] = [("error", "Otra")]
at.run()
_r2 = _ranura(at)
chk("⚠️ un aviso NUEVO cambia de ranura (el CSS cambia el nombre de la animación: vuelve a empezar)",
    _r2 in ("cpx_flash_a", "cpx_flash_b") and _r2 != _r1 and [e.value for e in at.error] == ["Otra"], (_r1, _r2))
at.session_state["_flash_cola"] = [("info", "Tercera")]
at.run()
chk("…y el siguiente, a la otra (alternan)", _ranura(at) == _r1, (_r1, _ranura(at)))
at.session_state["_flash_vistos"] = ([("info", "Tercera")], time.monotonic() - 60)
at.run()
chk("pasado el margen, el bloque se queda VACÍO pero en su sitio", _bloque(at) is not None and _ranura(at) == ""
    and _marca(at) == 1 and not at.info, (_ranura(at), _marca(at)))
_fn = next(n for n in ast.walk(ast.parse(fuente("core/flash.py"))) if isinstance(n, ast.FunctionDef)
           and n.name == "mostrar")
_w = [n for n in _fn.body if isinstance(n, ast.With) and "key=BLOQUE)" in ast.unparse(n.items[0].context_expr)]
chk("en el código, el `with st.container(key=BLOQUE)` va en el cuerpo de `mostrar`, fuera de todo `if`",
    len(_w) == 1, [ast.unparse(n)[:60] for n in _fn.body])

# ═════════════════════════════════════════════════════════════════
print("B. El estilo del aviso")
CSS = theme._CSS
chk("el bloque vacío no se ve", '.st-key-cpx_flash:not(:has([data-testid="stAlert"])) { display: none !important; }'
    in CSS)
chk("con la ranura `_b`, la animación se llama `cpxFlashFueraB`", ".st-key-cpx_flash:has(.st-key-%s_b) { "
    "animation-name: cpxFlashFueraB; }" % flash.BLOQUE in CSS)
_kf = dict(re.findall(r"@keyframes (cpxFlashFuera\w*) \{(.*?\})\s*\}", CSS, flags=re.S))
chk("…y las dos animaciones son IDÉNTICAS (solo cambia el nombre)", set(_kf) == {"cpxFlashFuera", "cpxFlashFueraB"}
    and _kf["cpxFlashFuera"] == _kf["cpxFlashFueraB"], _kf)
_red = re.findall(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\n\}", CSS, flags=re.S)
chk("con «reducir movimiento» también (su regla fija el nombre con `!important`: la de `_b` gana por especificidad)",
    any(".st-key-cpx_flash:has(.st-key-cpx_flash_b) { animation-name: cpxFlashFueraB !important; }" in b
        and "animation: cpxFlashFuera 9s steps(1, end) forwards !important" in b for b in _red), _red)
chk("la ranura de `flash` y la del CSS son la misma", "with st.container(key=BLOQUE + (\"_b\"" in fuente("core/flash.py"))

# ═════════════════════════════════════════════════════════════════
print("C. El panel se apila por SU ancho")
P = NU._CSS
chk("el panel es un contenedor con nombre (`opsn`): la consulta no la captura otro de Streamlit",
    ".st-key-opsn_panel{" in P and "container:opsn/inline-size" in P[P.find(".st-key-opsn_panel{"):][:120])
chk("dos escalones: `@container opsn` a %d y a %d px" % (NU._APILA_PX, NU._APILA_TODO_PX),
    "@container opsn (max-width:%dpx){" % NU._APILA_PX in P and "@container opsn (max-width:%dpx){" % NU._APILA_TODO_PX
    in P and NU._APILA_TODO_PX < NU._APILA_PX)
# lo medido en producción el 08/12/2026 (ancho de CONTENIDO del panel, en px)
MEDIDO = {"1280": 395, "1024": 295, "375": 292, "768": 194}
chk("a 1280 (395 px) no se apila nada: todo cabe", MEDIDO["1280"] > NU._APILA_PX)
chk("a 1024 y a 375 (295 y 292 px) se apilan las de campo estrecho", max(MEDIDO["1024"], MEDIDO["375"]) <= NU._APILA_PX)
chk("…pero facturas y «fecha + botón» siguen en línea en el móvil (caben a 292)", MEDIDO["375"] > NU._APILA_TODO_PX)
chk("a 768 (194 px), toda fila con un campo", MEDIDO["768"] <= NU._APILA_TODO_PX)
chk("se apilan la nota de la alarma y la fecha de la credencial (las medidas cortadas) y las de selector",
    {"alarmas", "credenciales", "sin_asignar", "jobs_programar"} <= set(NU._APILA_SLUGS), NU._APILA_SLUGS)
chk("cada slug apilado es un panel de verdad", all(s in NU.PANELES for s in NU._APILA_SLUGS))
chk("…y ninguno es prefijo de otro (`opsn_<slug>_` no casa con otro panel)",
    not [(s, x) for s in NU._APILA_SLUGS for x in NU.PANELES if x != s and x.startswith(s + "_")])
chk("…y sus claves son `opsn_<slug>_<ID>_…` (v771: las de `claves_de`; eran por su puesto)",
    all(k.startswith("opsn_%s_" % s) for s in NU._APILA_SLUGS for k in NU.claves_de(s, [{"ID": "X-1"}, {"id": "P1"}])))
_bloq = P[P.find("@container opsn (max-width:%dpx){" % NU._APILA_PX):]
_bloq = _bloq[:_bloq.find("\n}")]
chk("en el primer escalón, cada fila de esos paneles pasa a `wrap` y cada columna a todo el ancho",
    all(':has([class*="st-key-opsn_%s_"])' % s in _bloq for s in NU._APILA_SLUGS) and "flex-wrap:wrap!important"
    in _bloq and "flex:1 1 100%!important;width:100%!important;min-width:100%!important" in _bloq, _bloq[:300])
_bloq2 = P[P.find("@container opsn (max-width:%dpx){" % NU._APILA_TODO_PX):]
_bloq2 = _bloq2[:_bloq2.find("\n}")]
chk("en el segundo, toda fila con un campo, pero las casillas y los radios NO cuentan como campo",
    ':has(input:not([type="checkbox"]):not([type="radio"]))' in _bloq2 and "flex-wrap:wrap!important" in _bloq2,
    _bloq2[:300])
chk("la raya y el ancho del verbo de v733 siguen solo en la fila", '[class*="st-key-opsn_fila_"] [data-testid="stColumn"]'
    ':last-child{flex:0 0 118px!important}' in P)

# ═════════════════════════════════════════════════════════════════
print("D. El paginador")
GP = ("import sys\n"
      "sys.path.insert(0, %r)\n"
      "import streamlit as st\n"
      "from core import necesita_ui as NU\n"
      "st.session_state['_i'] = NU._paginador('partes', 3)\n") % RAIZ
ap = AppTest.from_string(GP, default_timeout=60).run()
_b = {b.key: b for b in ap.button}
chk("se pinta sin excepción", not ap.exception, [e.value for e in ap.exception][:2])
chk("‹ y › son iconos (`chevron_left`/`chevron_right`), no caracteres",
    str(_b["opsn_pg_a_partes"].label) == ":material/chevron_left:"
    and str(_b["opsn_pg_b_partes"].label) == ":material/chevron_right:", {k: str(v.label) for k, v in _b.items()})
_b["opsn_pg_b_partes"].click()
ap.run()
chk("…› sigue pasando al siguiente", ap.session_state["_i"] == 1, ap.session_state["_i"])
chk("…a %d px (la escala de `theme`)" % theme.FS_H3, '[class*="st-key-opsn_pg_"] button [role="img"]{font-size:%dpx!important' % theme.FS_H3 in P)

print()
print("verif_v734: %d FALLOS (%d OK)" % (len(FALLOS), N_OK[0]) if FALLOS else "verif_v734: TODO OK (%d)" % N_OK[0])
sys.exit(1 if FALLOS else 0)
