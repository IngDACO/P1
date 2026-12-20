# -*- coding: utf-8 -*-
"""v760 · los controles segmentados (`st.radio` con clave `cpxseg_*`) en FILAS REPARTIDAS cuando no caben.

Visto al medir v759: a 375 px las pestañas de la obra partían «To-do» a una segunda línea; medidos los 13 segmentados
de producción (y los del campo y la ficha de Workers en una mini-app con el tema real), se partían SEIS, siempre con una
o dos opciones sueltas abajo. Decisión del usuario (21/12, maqueta en C:\\CopeX\\diseno\\segmentado_movil): «Me gusta
mas las filas repartidas / Dale con esa».

- `theme.py`: la raya entre opciones es un hueco de 1 px del color del borde, cada fila se llena, el texto centrado en
  los horizontales (no en los verticales) y, en el teléfono, 8 px a cada lado y 44 de alto.
- `core/segmentado.py` (instalado por `botones.instalar()`): por cada control, una regla `@container` con el ancho de
  UNA línea (de sus textos, con el ancho de cada carácter medido en el navegador) y, por debajo, celdas iguales.

Lo medido en local con el código de v760 (mini-app con el tema real, 21/12): a 375 px las pestañas de la obra en una
línea (328 de 353), con WhatsApp 3 + 3, las del campo 3 + 3, WhatsApp 2 + 2, Quotes 4 + 3, la ficha 3 + 2, los días
4 + 3, todas de 44 px y sin un texto cortado; a 320 px Quotes 4 + 3 y la ficha 2 + 2 + 1; en el escritorio, todo en una
línea y con los anchos de antes; en un hueco de 422 px (el menú abierto a 796), la obra en una línea y con WhatsApp
3 + 3. Este guardián DERIVA esas filas de la regla y las compara con lo medido.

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
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="").read()


import streamlit as st                                                         # noqa: E402
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import theme, botones, segmentado as S                               # noqa: E402

# ─────────────────────────────────────────────────────────────────────────────
print("1. El CSS del kit (theme.py)")
_css = theme._CSS
_blq = re.search(r'\[class\*="st-key-cpxseg_"\] \{ ([^}]*) \}', _css)
chk("el bloque de cada segmentado toma todo el ancho y es un contenedor (`@container` mide SU hueco)",
    bool(_blq) and "width: 100% !important" in _blq.group(1) and "container-type: inline-size" in _blq.group(1),
    _blq and _blq.group(1))
_grp = re.search(r'\[class\*="st-key-cpxseg_"\] div\[role="radiogroup"\] \{\{?\n([^}]*)\}', _css)
_g = _grp.group(1) if _grp else ""
chk("el grupo: hueco de 1 px sobre el fondo del color del borde (la raya entre opciones y entre filas)",
    "gap: 1px !important" in _g and f"background: {theme.BORDE};" in _g, _g)
chk("…se parte en filas sin salirse (`flex-wrap`, `max-width: 100%`)",
    "flex-wrap: wrap !important" in _g and "max-width: 100%" in _g, _g)
chk("…y las opciones llenan el alto de la fila (sin esto salía una franja gris de ~3 px arriba y abajo)",
    "align-items: stretch !important" in _g, _g)
chk("…con su borde y sus esquinas de siempre", f"border: 1px solid {theme.BORDE}; border-radius: 9px; overflow: hidden;"
    in _g, _g)
_env = re.search(r'\[class\*="st-key-cpxseg_"\] div\[role="radiogroup"\] > div \{\n([^}]*)\}', _css)
chk("cada opción crece para llenar su fila, en blanco sobre el fondo del grupo",
    bool(_env) and "flex: 1 1 auto" in _env.group(1) and "background: #fff" in _env.group(1), _env and _env.group(1))
_opc = re.search(r'\[class\*="st-key-cpxseg_"\] \[data-testid="stRadioOption"\] \{\n([^}]*)\}', _css)
_o = _opc.group(1) if _opc else ""
chk("la opción ya no lleva borde a la derecha (la raya es el hueco: así separa también una fila de otra)",
    bool(_o) and "border-right" not in _o and "padding: 6px 14px !important" in _o, _o)
chk("…ni queda la regla vieja de «la última sin borde»",
    'div[role="radiogroup"] > div:last-child [data-testid="stRadioOption"]' not in _css)
_cen = [m.group(1) for m in re.finditer(r'([^{}]*\[data-testid="stRadioOption"\] > div) \{[^}]*justify-content: center',
                                         _css)]
chk("el texto, centrado SOLO en los horizontales (un vertical, como el de Xero, sigue a la izquierda)",
    len(_cen) == 1 and '[aria-orientation="horizontal"]' in _cen[0] and 'st-key-cpxseg_' in _cen[0]
    and re.search(r'\[class\*="st-key-cpxseg_"\] \[data-testid="stRadioOption"\] > div \{ flex: 1 1 auto; \}', _css)
    is not None, _cen)
_mov = re.search(r'@media \(max-width: (\d+)px\) \{\n  \[class\*="st-key-cpxseg_"\] \[data-testid="stRadioOption"\] '
                 r'\{ ([^}]*) \}', _css)
chk("en el teléfono: 8 px a cada lado y 44 de alto (el de los botones del móvil)",
    bool(_mov) and "padding: 6px 8px !important" in _mov.group(2) and "min-height: 44px" in _mov.group(2),
    _mov and _mov.group(0))
_app = fuente("app.py")
chk("el corte del teléfono es el MISMO en theme.py, en app.py y en la regla (`MOVIL_MAX_PX`)",
    bool(_mov) and int(_mov.group(1)) == S.MOVIL_MAX_PX == 640 and "@media (max-width: 640px)" in _app,
    (_mov and _mov.group(1), S.MOVIL_MAX_PX))
chk("y el relleno de la regla es el del CSS (14 en el escritorio, 8 en el teléfono)",
    S.RELLENO_PX == 14 and S.RELLENO_MOVIL_PX == 8)
chk("se conservan la bolita oculta y el resaltado de la elegida (v551)",
    ':not([data-testid]) {\n  display: none !important;' in _css
    and '[data-testid="stRadioOption"][data-selected="true"] p {' in _css and "background: #e8eef6 !important;" in _css)

# ─────────────────────────────────────────────────────────────────────────────
print("\n2. El ancho de los textos (medido en el navegador, 21/12, mini-app con el tema real)")
# (etiqueta, elegida, ancho del texto en px que pintó el navegador)
MEDIDO = [
    (":material/insights: Status", 1, 55.9), (":material/edit: Data", 0, 43.8), (":material/payments: Costs", 0, 48.4),
    (":material/folder: Files", 0, 43.6), (":material/checklist: To-do", 0, 50.8), (":material/forum: WhatsApp", 0, 75.9),
    (":material/trending_up: Progress", 1, 70.9), (":material/edit_note: Daily log", 0, 67.1),
    (":material/report: Alerts", 0, 50.2), (":material/receipt: Receipts", 0, 66.1),
    (":material/inbox: To confirm", 1, 82.3), (":material/forum: Chats", 0, 49.7), (":material/group: People", 0, 57.2),
    (":material/tune: Assistant settings", 0, 118.1), ("All", 1, 16.0), ("Draft", 0, 28.5), ("Sent", 0, 26.8),
    ("Expired", 0, 43.9), ("Accepted", 0, 53.5), ("Rejected", 0, 50.7), ("Decided", 0, 47.9),
    (":material/key: Access", 1, 56.8), (":material/contact_page: Contact", 0, 62.5),
    (":material/badge: Credentials", 0, 83.5), (":material/work: Their work", 0, 79.4), (":material/delete:", 0, 14.0),
    ("Mon 21", 1, 44.0), ("Tue 22", 0, 38.1), ("Wed 23", 0, 42.4), ("Thu 24", 0, 39.5), ("Fri 25", 0, 31.7),
    ("Sat 26", 0, 35.8), ("Sun 27", 0, 39.5), (":red[:material/trending_down:] Behind", 0, 58.5),
    (":material/trending_up: Ahead", 0, 53.6), (":material/pause: On hold", 0, 63.1),
]
_dif = [(e, round(S.ancho_texto(e, bool(b)) - r, 2)) for e, b, r in MEDIDO]
chk(f"la estimación NUNCA se queda corta ({len(MEDIDO)} textos medidos): una celda que «cabe» cabe de verdad",
    len(MEDIDO) >= 36 and all(d >= -0.05 for _, d in _dif), [x for x in _dif if x[1] < -0.05])
chk("…y se pasa como mucho 1,5 px (si no, se partirían controles que caben)",
    all(d <= 1.5 for _, d in _dif), [x for x in _dif if x[1] > 1.5])
chk("un icono cuenta 14 px y el color de `:red[…]` no cuenta",
    S.ancho_texto(":material/delete:") == 14.0
    and S.ancho_texto(":red[:material/trending_down:] Behind") == S.ancho_texto(":material/trending_down: Behind"))
chk("la negrita (la elegida) es más ancha que el texto normal", S.ancho_texto("Accepted", True) > S.ancho_texto("Accepted"))
chk("un carácter fuera de la tabla no hace caer nada y cuenta por lo alto (8 px; 18 uno ancho)",
    S.ancho_texto("ab\u20ac") == S.ancho_texto("ab") + 8.0 and S.ancho_texto("\u6f22") == 18.0)

# ─────────────────────────────────────────────────────────────────────────────
print("\n3. Las filas: derivadas de la regla y comparadas con lo medido")


def por_fila(rep, ancho, n):
    """Cuántas por fila con un hueco de `ancho` px: la última regla cuyo umbral supera el hueco manda."""
    k = n
    for u, kk in rep:
        if ancho < u - 0.01:
            k = kk
    return k


def filas(k, n):
    out, quedan = [], n
    while quedan > 0:
        out.append(min(k, quedan))
        quedan -= k
    return out


I = lambda ico, txt: f":material/{ico}: {txt}"                                # noqa: E731
CTL = {
    "obra": [I("insights", "Status"), I("edit", "Data"), I("payments", "Costs"), I("folder", "Files"),
             I("checklist", "To-do")],
    "campo": [I("trending_up", "Progress"), I("edit_note", "Daily log"), I("checklist", "To-do"),
              I("report", "Alerts"), I("receipt", "Receipts"), I("folder", "Files")],
    "whatsapp": [I("inbox", "To confirm"), I("forum", "Chats"), I("group", "People"), I("tune", "Assistant settings")],
    "quotes": ["All", "Draft", "Sent", "Expired", "Accepted", "Rejected", "Decided"],
    "ficha": [I("key", "Access"), I("contact_page", "Contact"), I("badge", "Credentials"), I("work", "Their work"),
              ":material/delete:"],
    "dias": ["Mon 21", "Tue 22", "Wed 23", "Thu 24", "Fri 25", "Sat 26", "Sun 27"],
    "cartera": ["All", ":red[:material/trending_down:] Behind", I("trending_up", "Ahead"), I("pause", "On hold")],
}
CTL["obra_wa"] = CTL["obra"] + [I("forum", "WhatsApp")]
# (control, hueco en px, teléfono, filas MEDIDAS en el navegador)
ESPERADO = [
    ("obra", 353, True, [5]), ("obra_wa", 353, True, [3, 3]), ("campo", 353, True, [3, 3]),
    ("whatsapp", 353, True, [2, 2]), ("quotes", 353, True, [4, 3]), ("ficha", 353, True, [3, 2]),
    ("dias", 353, True, [4, 3]), ("cartera", 353, True, [4]),
    ("obra", 298, True, [3, 2]), ("quotes", 298, True, [4, 3]), ("ficha", 298, True, [2, 2, 1]),
    ("whatsapp", 298, True, [2, 2]), ("dias", 298, True, [4, 3]),
    ("obra", 1206, False, [5]), ("obra_wa", 1206, False, [6]), ("quotes", 1206, False, [7]),
    ("whatsapp", 1206, False, [4]), ("ficha", 1206, False, [5]),
    ("obra", 422, False, [5]), ("obra_wa", 422, False, [3, 3]),
]
for nom, ancho, movil, medido in ESPERADO:
    ops = CTL[nom]
    rep = S.repartos(ops, S.RELLENO_MOVIL_PX if movil else S.RELLENO_PX)
    got = filas(por_fila(rep, ancho, len(ops)), len(ops))
    chk(f"{nom} en {ancho} px ({'teléfono' if movil else 'escritorio'}) → {' + '.join(map(str, medido))}, "
        "lo medido", got == medido, (got, rep))
chk("⚠️ las cinco pestañas de la obra caben en UNA línea en el teléfono (lo que vio la medida de v759)",
    S.repartos(CTL["obra"], 8)[0][0] <= 353, S.repartos(CTL["obra"], 8))
_ok_mono = True
for nom, ops in CTL.items():
    for rel in (8, 14):
        rep = S.repartos(ops, rel)
        us, ks = [u for u, _ in rep], [k for _, k in rep]
        if us != sorted(us, reverse=True) or ks != sorted(set(ks), reverse=True) or (ks and ks[0] >= len(ops)):
            _ok_mono = False
            print("        ", nom, rel, rep)
chk("en todos: a menos hueco, menos por fila (umbrales que bajan y `k` que baja, nunca uno que repite)", _ok_mono)
_ok_cabe, _n_cabe = True, 0
for nom, ops in CTL.items():
    for rel in (8, 14):
        mayor = max(S.ancho_texto(e, True) + 2 * rel for e in ops)
        rep = S.repartos(ops, rel)
        # ⚠️ por encima del umbral i manda la `k` ANTERIOR (la del umbral i-1): es la que tiene que caber. Emparejado con
        # la `k` nueva (más celdas anchas) pasaba siempre: romper_v760 lo vio con «la negrita no cuenta» escapada.
        for (_u0, k_prev), (u, _k) in zip(rep, rep[1:]):
            _n_cabe += 1
            if k_prev > 1 and (u - 2 - (k_prev - 1)) / k_prev < mayor - 0.01:
                _ok_cabe = False
                print("        ", nom, rel, u, k_prev, mayor)
chk("…y justo por encima de cada umbral, la opción más ancha (EN NEGRITA, la elegida) cabe en su celda",
    _ok_cabe and _n_cabe >= 20, _n_cabe)
chk("un control de una sola opción no lleva regla", S.repartos(["Solo"]) == [] and S.css("cpxseg_x", ["Solo"]) == "")
chk("el vertical de Xero (dos frases largas) solo tiene «una por fila», que es lo que ya es",
    [k for _, k in S.repartos(["Draft — your accountant approves them in Xero",
                               "Approved — they go straight to accounts receivable"], 8)] == [1])

# ─────────────────────────────────────────────────────────────────────────────
print("\n4. La regla de CSS de un control")
chk("la clase sale como la pone el navegador (`st-key-` + lo que no sea letra, cifra, «_» o «-» cambiado por «-»)",
    S.clase("cpxseg_fu_ana.b@x_sec") == "st-key-cpxseg_fu_ana-b-x_sec" and S.clase(" cpxseg_a-b ") == "st-key-cpxseg_a-b"
    and S.clase("cpxseg_á z") == "st-key-cpxseg_--z")
_wa = S.css("cpxseg_wa_sec", CTL["whatsapp"])
_m, _e = _wa.split("@media (min-width:", 1) if "@media (min-width:" in _wa else ("", "")
_rm, _re = S.repartos(CTL["whatsapp"], 8), S.repartos(CTL["whatsapp"], 14)
chk("dos bloques: el teléfono con SUS umbrales (8 px) y lo demás con los suyos (14 px)",
    _m.startswith("@media (max-width:640px){") and _e.startswith("640.02px){")
    and f"max-width:{_rm[0][0] - 0.02:.2f}px" in _m and f"max-width:{_re[0][0] - 0.02:.2f}px" in _e
    and f"max-width:{_re[0][0] - 0.02:.2f}px" not in _m, _wa[:400])
chk("cada regla reparte con celdas iguales (2 por fila: `calc(50% - 1px)`) y pone el grupo a todo el ancho",
    "flex:1 1 calc(50.0000% - 1px)!important" in _wa and "{display:flex!important;width:100%}" in _wa)
chk("la clase va DOS veces (gana al CSS del kit pase lo que pase con el orden de las hojas de estilo)",
    ".st-key-cpxseg_wa_sec.st-key-cpxseg_wa_sec div[role='radiogroup']" in _wa)
chk("sin `<`, `>` sueltos que rompan el `<style>` (solo el combinador `>div`)",
    "<" not in _wa and _wa.count(">") == _wa.count(">div"))

# ─────────────────────────────────────────────────────────────────────────────
print("\n5. El envoltorio de `radio`")
_llam, _html = [], []
_st_html = S.st.html


def _orig(self, label, options=(), *args, **kwargs):
    _llam.append((label, options, args, kwargs))
    return "R"


S.st.html = lambda body, **k: _html.append(body)
try:
    w = S._envolver(_orig)
    _gen = (x for x in ["Uno", "Dos", "Tres"])
    r = w(None, "x", _gen, horizontal=True, key="cpxseg_t_gen", format_func=str.upper)
    chk("un segmentado horizontal emite su `<style>` con SU regla", len(_html) == 1
        and _html[0] == "<style>" + S.css("cpxseg_t_gen", ["UNO", "DOS", "TRES"]) + "</style>", _html)
    chk("…con las etiquetas de su `format_func` (la regla de «UNO» no es la de «Uno»: la anterior distingue)",
        S.css("cpxseg_t_gen", ["UNO", "DOS", "TRES"]) != S.css("cpxseg_t_gen", ["Uno", "Dos", "Tres"]))
    chk("⚠️ un generador NO se consume: Streamlit recibe la lista ya leída, entera",
        _llam and _llam[-1][1] == ["Uno", "Dos", "Tres"], _llam[-1:])
    chk("lo que devuelve el control no cambia", r == "R")
    _html.clear()
    _l = ["A", "B"]
    w(None, "x", _l, horizontal=True, key="otra_clave")
    w(None, "x", ["A", "B"], key="cpxseg_vertical")
    w(None, "x", ["A", "B"], horizontal=True)
    chk("ni otra clave, ni un vertical, ni uno sin clave llevan regla", _html == [], _html)
    chk("…y a esos les llegan las opciones TAL CUAL (el mismo objeto)", _llam[-3][1] is _l)

    def _falla(o):
        raise ValueError("no")
    _n = len(_llam)
    try:
        r2 = w(None, "x", ["A", "B"], horizontal=True, key="cpxseg_falla", format_func=_falla)
        _sigue = len(_llam) == _n + 1 and r2 == "R"
    except Exception as e:
        _sigue = repr(e)
    chk("⚠️ si algo falla al calcular, el control se pinta igual (sin regla) y no tumba la pantalla",
        _sigue is True and _html == [], _sigue)
    _html.clear()
    w(None, "x", ["A", "B", "C"], 0, str, "cpxseg_posicional", horizontal=True)
    chk("la clave y el `format_func` también se leen si van por posición", len(_html) == 1
        and "st-key-cpxseg_posicional" in _html[0], _html)
finally:
    S.st.html = _st_html

from streamlit.delta_generator import DeltaGenerator                            # noqa: E402
botones.instalar()
botones.instalar()
_rad = DeltaGenerator.radio
chk("`botones.instalar()` envuelve `radio` (y `st.radio`), una sola vez aunque se llame dos",
    getattr(_rad, S._MARCA, False) and getattr(st.radio, S._MARCA, False)
    and not getattr(getattr(_rad, "__wrapped__", None), S._MARCA, False))
_bot = fuente("core/botones.py")
chk("…desde `instalar()`, que llama app.py antes de pintar nada",
    "segmentado.instalar()" in _bot and "_botones.instalar()" in _app)

SCRIPT = '''
import streamlit as st
from core import botones
botones.instalar()
v = st.radio("x", (o for o in ["Uno", "Dos", "Tres"]), horizontal=True, key="cpxseg_t_gen", label_visibility="collapsed")
st.radio("y", ["A", "B"], horizontal=True, key="otro")
st.radio("z", ["A", "B"], key="cpxseg_t_vert")
st.write("valor:" + str(v))
'''
at = AppTest.from_string(SCRIPT, default_timeout=60).run()
_h = [h.proto.body for h in at.get("html")]
chk("AppTest: sin excepción, las opciones del generador enteras y su valor",
    not at.exception and at.radio[0].options == ["Uno", "Dos", "Tres"] and at.radio[0].value == "Uno",
    (at.exception, [r.options for r in at.radio]))
chk("AppTest: un solo `<style>` (el del segmentado horizontal), de solo estilo (no ocupa sitio)",
    len(_h) == 1 and _h[0].startswith("<style>") and _h[0].endswith("</style>") and "cpxseg_t_gen" in _h[0], _h)
at.radio[0].set_value("Tres").run()
chk("AppTest: al elegir otra opción, el valor llega y la regla se vuelve a emitir",
    any("valor:Tres" in m.value for m in at.markdown) and len(at.get("html")) == 1)

# ─────────────────────────────────────────────────────────────────────────────
print("\n6. Los segmentados de la app")
_seg, _malos = [], []
for raiz, _, fichs in os.walk(os.path.join(RAIZ, "core")):
    for f in fichs:
        if not f.endswith(".py"):
            continue
        rel = os.path.relpath(os.path.join(raiz, f), RAIZ).replace("\\", "/")
        arbol = ast.parse(fuente(rel))
        padre = {}
        for n in ast.walk(arbol):
            for h in ast.iter_child_nodes(n):
                padre[h] = n

        def _es_horizontal(c):
            return (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "container"
                    and any(k.arg == "horizontal" and isinstance(k.value, ast.Constant) and k.value.value is True
                            for k in c.keywords))
        nombres_h = {t.id for n in ast.walk(arbol) if isinstance(n, ast.Assign) and _es_horizontal(n.value)
                     for t in n.targets if isinstance(t, ast.Name)}
        def _pref(v):
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                return v.value
            if isinstance(v, ast.JoinedStr) and v.values and isinstance(v.values[0], ast.Constant):
                return str(v.values[0].value)
            return ""
        for n in ast.walk(arbol):
            if not isinstance(n, ast.Call):
                continue
            if isinstance(n.func, ast.Attribute) and n.func.attr == "radio":
                kv = next((k.value for k in n.keywords if k.arg == "key"), None)
                if not _pref(kv).startswith("cpxseg_"):
                    continue
            elif (isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop", "setdefault", "__setitem__")
                  or not any(_pref(a).startswith("cpxseg_") for a in n.args)):
                continue                   # una función que lo crea con la clave que le pasan (`invoices_ui.filtrar`);
                #                            leer o poner su valor (`session_state.get(…)`) no es un control
            _seg.append(f"{rel}:{n.lineno}")
            p = padre.get(n)
            while p is not None:
                if isinstance(p, ast.With) and any(_es_horizontal(i.context_expr) or (
                        isinstance(i.context_expr, ast.Name) and i.context_expr.id in nombres_h) for i in p.items):
                    _malos.append(f"{rel}:{n.lineno}")
                p = padre.get(p)
chk(f"se encuentran los segmentados de la app ({len(_seg)}; eran 23 al escribir esto, 2 por `invoices_ui.filtrar`: "
    "el barrido no pasa en vacío)", len(_seg) >= 23, _seg)
chk("⚠️ ninguno dentro de un `st.container(horizontal=True)` (ahí el bloque no puede tomar todo el ancho)",
    not _malos, _malos)

# ─────────────────────────────────────────────────────────────────────────────
print("\n7. Lo de siempre")
_iv = io.open(r"C:\Users\diego\P1\IDENTIDAD_VISUAL.md", encoding="utf-8").read()
_fila = next((l for l in _iv.splitlines() if l.startswith("| Radio `cpxseg_*`")), "")
chk("IDENTIDAD_VISUAL.md: la pieza dice las filas repartidas, los 44 px y dónde vive la regla",
    "filas REPARTIDAS" in _fila and "44 px" in _fila and "core/segmentado.py" in _fila and "(v760)" in _fila, _fila)
chk("los `.py` de v760 en LF", all("\r\n" not in fuente(r) for r in ("core/segmentado.py", "core/theme.py",
                                                                      "core/botones.py")))

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
sys.exit(1 if FALLOS else 0)
