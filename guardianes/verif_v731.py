# -*- coding: utf-8 -*-
"""v731 · lo visto midiendo v730 en producción, «Ok dale con todo y no dejes nada pendiente».

B2  El avance seguía redondeando a 0 en la CABECERA de la obra (PRJ-0049, 0,5 → «0% progress», medido con v730
    desplegada): la red de v730 solo veía `{avance:.0f}%` y ahí iba `int(round(avance))` guardado en una variable
    (trampa 30). Ahora `_pct` en los 12 sitios que quedaban —cabecera, aviso de archivar, tarjetas de la cartera y de
    agrupaciones, «too early», Home (lista y promedio), stage progress, el punto de HOY de la curva S, el texto del
    asistente, la cotización contra lo real, los botones de obras de la ficha del cliente— y, en las TABLAS (que pintan
    un número con `%d%%` y no pueden decir «<1»), `pct_tabla`: «1» y «99». «Avance» en español en la cartera del
    propietario. El «<1» va ESCAPADO dentro del SVG del cronograma (sigue siendo XML).
A5  Las tarjetas de totales de Quotes con céntimos partían la cifra («$81,061.2 / 0», 0009 v2 a 700 px): `kpi_row`
    acepta `minimo` y `theme.ancho_cifras` da la base de la tarjeta según la cifra más larga.

Sin red ni escrituras: lo sustituido se guarda al principio y se devuelve al acabar (trampa 48).
"""
import ast
import io
import os
import re
import sys
import tokenize
import xml.etree.ElementTree as ET
from datetime import date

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
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def sin_comentarios(src):
    """El código sin comentarios ni docstrings (trampa 2: un comentario mío no es uso)."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            continue
        out.append(tok.string if tok.type != tokenize.STRING or not tok.string.startswith(('"""', "'''")) else '""')
    return " ".join(out)


def funcion(src, nombre):
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


def seg(src, nombre):
    n = funcion(src, nombre)
    return ast.get_source_segment(src, n) if n else ""


import streamlit as st                                                         # noqa: E402
from core import num, theme as T, schedule as S                               # noqa: E402
from core import projects as P, alerts, auth, jobs as J, timeclock as TC      # noqa: E402
from core import projects_ui as PU, operaciones_ui as OU, admin_digest as AD  # noqa: E402
from core import quotes_ui as QU                                              # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(st, "markdown", "caption")
guarda(T, "kpi_row")
guarda(P, "list_projects", "project_hours_bulk", "delays_of_group")
guarda(alerts, "is_configured", "open_counts_all")
guarda(auth, "list_groups")
guarda(J, "list_jobs")
guarda(TC, "open_now", "group_hours")
guarda(PU, "_kpis", "_diagnostico")
guarda(AD, "nombres_usuarios", "group_digest")

SVG = "{http://www.w3.org/2000/svg}"

# ── las redes (B2): un avance que llega a pantalla sin `_pct`/`_pct_tabla` ────────────────────────────────────────
# Un avance se reconoce por el NOMBRE de lo que se pinta: avance, av, _av, av_x, Progress, pcl, avg, avance_prom… y
# la VARIABLE `_pct` (stage_progress_ui la usaba para el avance de la etapa). Una llamada a `_pct*`/`pct` no cuenta.
TOK = re.compile(r"(?<![A-Za-z])(_?av|avance\w*|_av\w*|av_\w*|Progress|progress|pcl|avg\w*|_pct(?![\w(]))(?![A-Za-z])")
CLAVES_TABLA = {"Progress", "Progress %", "Avance %", "Avance", "Avance%"}


def _es_pct(n):
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and (n.func.id.startswith("_pct") or n.func.id in ("pct", "pct_tabla")))


class _SinPct(ast.NodeTransformer):
    def visit_Call(self, n):
        if _es_pct(n):
            return ast.Constant("")
        return self.generic_visit(n)


def menciona(nodo):
    """¿Menciona un avance FUERA de una llamada a `_pct*`? (`_esc(_pct(av))` no; `_av` sí)."""
    import copy
    return bool(TOK.search(ast.unparse(_SinPct().visit(copy.deepcopy(nodo)))))


def _entero(n):
    """¿Esta expresión pasa un número a texto SIN decimales? int(…), round(x), «%.0f» % x, f"{x:.0f}", str(int(…))."""
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        if n.func.id == "int":
            return True
        if n.func.id == "round":
            nd = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "ndigits"), None)
            return nd is None or (isinstance(nd, ast.Constant) and nd.value == 0)
        if n.func.id == "str" and n.args:
            return _entero(n.args[0])
    if (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant)
            and isinstance(n.left.value, str)):
        return bool(re.search(r"%[-+ 0#]*\d*(\.0)?[dif]", n.left.value)) and not re.search(r"\.[1-9]", n.left.value)
    if isinstance(n, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) and v.format_spec is not None
                   and re.fullmatch(r"\.0f|d", ast.unparse(v.format_spec).strip("f'\"") or "x")
                   for v in n.values)
    return any(_entero(h) for h in ast.iter_child_nodes(n) if isinstance(h, ast.expr)) \
        if isinstance(n, ast.Call) and not _es_pct(n) else False


def red_fstring(src):
    """`{X}%` en una f-string con X un avance y sin `_pct` (salvo CSS: `width:{x}%`, `{x}%,#…`, `{x}%)`)."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if not isinstance(n, ast.JoinedStr):
            continue
        vals = n.values
        for i, v in enumerate(vals):
            if not isinstance(v, ast.FormattedValue):
                continue
            sig = vals[i + 1] if i + 1 < len(vals) else None
            if not (isinstance(sig, ast.Constant) and isinstance(sig.value, str) and sig.value.startswith("%")):
                continue
            ant = vals[i - 1] if i > 0 else None
            if isinstance(ant, ast.Constant) and isinstance(ant.value, str) and re.search(r"(width|height):\s*$",
                                                                                           ant.value):
                continue
            if re.match(r"^%\s*[,;)]", sig.value):
                continue
            if menciona(v.value):
                out.append((v.lineno, ast.unparse(v.value)))
    return out


def red_concat(src):
    """`X + "%"` con X un avance sin `_pct`."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and isinstance(n.right, ast.Constant)
                and isinstance(n.right.value, str) and n.right.value.startswith("%")
                and not isinstance(n.left, (ast.Constant, ast.JoinedStr, ast.BinOp)) and menciona(n.left)):
            out.append((n.lineno, ast.unparse(n.left)))
    return out


_SPEC = re.compile(r"%(?:\([^)]*\))?[-+ 0#]*\d*(?:\.\d+)?[diouxXeEfFgGcrsa%]")


def red_pformat(src):
    """`"… %.0f%% …" % (…, avance, …)`: cada especificador con SU argumento; sin decimales y con un avance = fallo."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if not (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant)
                and isinstance(n.left.value, str)):
            continue
        specs = [s for s in _SPEC.findall(n.left.value) if s != "%%"]
        args = n.right.elts if isinstance(n.right, ast.Tuple) else [n.right]
        for s, a in zip(specs, args):
            if re.fullmatch(r"%[-+ 0#]*\d*(\.0)?[dif]", s) and menciona(a):
                out.append((n.lineno, s, ast.unparse(a)))
    return out


def _plantilla(n):
    """La plantilla de `t("…")` al final de una cadena de `.replace(…)`."""
    while isinstance(n, ast.Call):
        if isinstance(n.func, ast.Name) and n.func.id == "t" and n.args and isinstance(n.args[0], ast.Constant):
            return str(n.args[0].value)
        if isinstance(n.func, ast.Attribute):
            n = n.func.value
        else:
            return None
    return None


def red_t(src):
    """`t("… {p}% …", p=int(avance))` y `t("… {p}% …").replace("{p}", "%.0f" % _av)`: sin decimales y sin `_pct`."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if not isinstance(n, ast.Call):
            continue
        pares = []
        if isinstance(n.func, ast.Name) and n.func.id == "t" and n.args and isinstance(n.args[0], ast.Constant):
            tpl = str(n.args[0].value)
            pares = [k.value for k in n.keywords if k.arg and ("{%s}%%" % k.arg) in tpl]
        elif (isinstance(n.func, ast.Attribute) and n.func.attr == "replace" and len(n.args) == 2
              and isinstance(n.args[0], ast.Constant)):
            tpl = _plantilla(n.func.value) or ""
            if (str(n.args[0].value) + "%") in tpl:
                pares = [n.args[1]]
        for v in pares:
            if menciona(v) and _entero(v):
                out.append((n.lineno, ast.unparse(v)))
    return out


def red_tabla(src, exentas=()):
    """Una columna «Progress»/«Avance %» de tabla con el avance redondeado a mano (`int`, `round`) y no `_pct_tabla`."""
    out = []
    arbol = ast.parse(src)
    _ex = set()
    for f in ast.walk(arbol):
        if isinstance(f, ast.FunctionDef) and f.name in exentas:
            _ex |= {id(x) for x in ast.walk(f)}
    for n in ast.walk(arbol):
        if isinstance(n, ast.Dict) and id(n) not in _ex:
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and k.value in CLAVES_TABLA and menciona(v) and _entero(v):
                    out.append((n.lineno, k.value, ast.unparse(v)))
    return out


def modulos():
    import glob
    rutas = sorted(glob.glob(os.path.join(RAIZ, "core", "*.py"))) + [os.path.join(RAIZ, "app.py")]
    return [(os.path.relpath(r, RAIZ).replace("\\", "/"), open(r, encoding="utf-8").read()) for r in rutas]


# ⚠️ exenta, con su razón: el editor de avance del CAMPO (`projects_ui._field_activities`) es una columna EDITABLE de
# enteros de 5 en 5 (`step=5`) que teclea la persona; no se pinta un avance calculado.
EXENTAS_TABLA = ("_field_activities",)

try:
    print("A. `pct_tabla`: la regla de `pct` en una columna de tabla")
    for v, esp in ((0, 0), (0.5, 1), (0.99, 1), (1, 1), (45.4, 45), (45.6, 46), (99.2, 99), (99.6, 99),
                   (100, 100), ("0.5", 1), ("", 0), (None, 0)):
        chk(f"pct_tabla({v!r}) → {esp}", num.pct_tabla(v) == esp and isinstance(num.pct_tabla(v), int),
            num.pct_tabla(v))
    _dist = [x / 10 for x in range(0, 1001) if not (num.pct(x / 10) == str(num.pct_tabla(x / 10))
                                                  or (num.pct(x / 10) == "<1" and num.pct_tabla(x / 10) == 1))]
    chk("de 0 a 100 de décima en décima, la tabla dice lo mismo que el texto (o «1» donde el texto dice «<1»)",
        not _dist, _dist[:10])

    print("\nB. Lo que se PINTA (trampa 27: la salida, no el fuente)")
    _sched = S.build_schedule(6, date(2026, 12, 1))
    chk("(hay un plan con actividades para dibujar)", len(_sched.get("activities") or []) >= 2,
        len(_sched.get("activities") or []))

    def _rotulos(real, avs):
        svg = S.schedule_svg(_sched, real_curve=real, today_day=real[-1][0], avances=avs)
        raiz = ET.fromstring(svg)                       # ⚠️ el SVG tiene que seguir siendo XML (el «<1», escapado)
        hoy = [x.text for x in raiz.iter(SVG + "text") if x.get("font-weight") == "bold" and x.get("font-size") == "9"
               and (x.text or "").endswith("%")]
        barras = [x.text for x in raiz.iter(SVG + "text") if x.get("font-size") == "8" and (x.text or "").endswith("%")]
        return hoy, barras

    # sonda validada con un caso conocido-bueno (trampa 12): 45,6 → «46%» con el MISMO selector
    _h, _b = _rotulos([(0, 0.0), (4, 45.6)], [45.6, 45.6])
    chk("(la sonda ve el punto de HOY y los rótulos del Gantt: 45,6 → «46%»)",
        _h == ["46%"] and _b[:2] == ["46%", "46%"], (_h, _b[:3]))
    try:
        _h, _b = _rotulos([(0, 0.0), (4, 0.5)], [0.5, 99.6])
        _xml = True
    except ET.ParseError as e:
        _h, _b, _xml = [], [], e
    chk("el cronograma con «<1» sigue siendo XML (escapado: un PDF con svglib no se rompería)", _xml is True, _xml)
    chk("la curva S real: el punto de HOY con 0,5 dice «<1%» (era «0%»)", _h == ["<1%"], _h)
    chk("el Gantt: 0,5 → «<1%» y 99,6 → «99%»", _b[:2] == ["<1%", "99%"], _b[:3])

    chk("Home · la barra de una obra con 0,5: «<1%» (y la barra, 0 px)",
        "><1%</span>" in OU._barra({"avance": 0, "av_x": 0.5, "retraso": 0})
        and "width:0%" in OU._barra({"avance": 0, "av_x": 0.5, "retraso": 0}),
        OU._barra({"avance": 0, "av_x": 0.5, "retraso": 0}))
    chk("Home · la barra con 99,6: «99%»", ">99%</span>" in OU._barra({"avance": 99, "av_x": 99.6, "retraso": 0}),
        OU._barra({"avance": 99, "av_x": 99.6, "retraso": 0}))
    chk("Home · una fila sin `av_x` (la forma de antes) sigue pintando su avance",
        ">45%</span>" in OU._barra({"avance": 45, "retraso": 0}))
    _ob = seg(fuente("core/operaciones_ui.py"), "obras")
    chk("Home · `obras` da `av_x` SIN redondear (`P._num(...)` a secas)",
        '"av_x": P._num(p.get("Progress"))' in _ob, "")

    PU._diagnostico = lambda ps: {"paradas": [], "proximo": None, "en_curso": [{"nombre": "Rails", "avance": 0.5}]}
    _sg = OU.siguiente({"sched": {"activities": [1]}})
    chk("Home · «what's next» con la actividad en curso a 0,5: «Rails · <1%» (era `int()`: «0%»)",
        _sg.get("texto") == "Rails · <1%", _sg)

    J.list_jobs = lambda *a, **k: []
    TC.open_now = lambda *a, **k: []
    TC.group_hours = lambda *a, **k: []
    for avg, avx, esp in ((0, 0.4, "<1%"), (100, 99.7, "99%"), (46, 45.6, "46%")):
        PU._kpis = lambda grupo, _a=avg, _x=avx: {"activos": 3, "avg": _a, "avg_x": _x}
        _c = {x["slug"]: x["valor"] for x in OU.cifras("g", {"finde": True})}
        chk(f"Home · «Average progress» con una media de {avx}: «{esp}»", _c.get("avance") == esp, _c)
    PU._kpis = lambda grupo: {"activos": 3, "avg": 7}
    chk("Home · sin `avg_x` (la forma de antes) sigue diciendo su media",
        {x["slug"]: x["valor"] for x in OU.cifras("g", {"finde": True})}.get("avance") == "7%")
    PU._kpis = _G[(PU, "_kpis")]

    P.list_projects = lambda *a, **k: [{"ID": "PRJ-1", "Progress": "0.4", "Status": "In progress"},
                                       {"ID": "PRJ-2", "Progress": "0.4", "Status": "In progress"}]
    P.project_hours_bulk = lambda *a, **k: {}
    P.delays_of_group = lambda *a, **k: {}
    alerts.is_configured = lambda: False
    _k = PU._kpis("g")
    chk("`_kpis` da la media SIN redondear (`avg_x` 0,4) junto a la de siempre (`avg` 0)",
        _k.get("avg") == 0 and abs(_k.get("avg_x", -1) - 0.4) < 1e-9, _k)

    _ph = PU._portfolio_html([{"ID": "PRJ-1", "Name": "Obra", "Progress": "0.5", "Status": "In progress"}], {}, {}, {})
    chk("cartera (tarjetas del propietario): 0,5 → «<1%»", "><1%</span>" in _ph, _ph[-600:])
    chk("cartera del propietario: la etiqueta «Progress», no «Avance» (trampa 28)",
        "<span>Progress</span>" in _ph and ">Avance<" not in _ph, _ph[-600:])

    AD.nombres_usuarios = lambda *a, **k: {}
    _d = {"grupo": "g", "n_activos": 1, "n_total": 1, "avance_prom": 0, "avance_prom_x": 0.5, "horas": 0,
          "vencidos": [], "por_vencer": [], "retrasos": [], "alarmas": [], "near_miss": [], "sin_asignar": [],
          "campo_sin_contacto": []}
    _tx = AD.digest_text(_d)
    chk("lo que lee el asistente (`digest_text`): «average progress <1%» (era «0%»)", "average progress <1%" in _tx, _tx)
    chk("`digest_text` sin `avance_prom_x` (lo guardado de antes) sigue funcionando",
        "average progress 7%" in AD.digest_text({**{k: v for k, v in _d.items() if k != "avance_prom_x"},
                                                 "avance_prom": 7}))
    auth.list_groups = lambda *a, **k: [{"Group": "g1"}]
    AD.group_digest = lambda g: dict(_d)
    _od = AD.owner_digest()
    chk("la tabla del propietario por empresa: una media de 0,5 → 1 (`pct_tabla`; era 0)",
        len(_od) == 1 and _od[0]["avance"] == 1, _od)
    _gd = funcion(fuente("core/admin_digest.py"), "group_digest")
    _vx = [v for n in ast.walk(_gd) if isinstance(n, ast.Dict)
           for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and k.value == "avance_prom_x"]
    chk("`group_digest` da `avance_prom_x` sin redondear (sin `round`)",
        len(_vx) == 1 and "round(" not in ast.unparse(_vx[0]), [ast.unparse(x) for x in _vx])

    print("\nC. Las redes (varias formas: trampa 30), cada una validada con su sonda (trampa 12)")
    _sondas_f = {
        "f'<b>{_av}%</b> progress'": 1,                           # la cabecera de v730 (H10)
        "f\"{int(x['avance'])}%\"": 1,                            # `siguiente` de v730
        "f\"{k['avg']}%\"": 1,                                    # el promedio del Home de v730
        "f\"{int(_num(p.get('Progress')))}%\"": 1,                # los botones de la ficha del cliente
        "f'{pcl:.0f}%</text>'": 1,                                # el punto de HOY de v730
        "f'{_pct}%'": 1,                                          # la VARIABLE `_pct` de stage_progress_ui
        "f'width:{_av}%;height:6px'": 0,                          # CSS
        "f'{_tint} {_av}%,#f4f6f9 {_av}%)'": 0,                   # un degradado CSS
        "f'{_pct(av)}%'": 0, "f'{_esc(_pct(av))}%'": 0, "f\"{_pct_tabla(f['av'])}%\"": 0,
    }
    for s, n in _sondas_f.items():
        chk(f"(sonda f-string) {s} → {n}", len(red_fstring(s)) == n, red_fstring(s))
    _sondas_p = {
        '"%s **%d · %s** — %.0f%% (%d/%d)" % (a, e["orden"], e["nombre"], _pct, ok, n)': 1,   # stage de v730
        '"%.0f" % _av': 1,                                                                     # quotes de v730
        "'#%d %.1f%%' % (c['orden'], c['avance'])": 0,                                         # un decimal
        '"%s **%d · %s** — %s%% (%d/%d)" % (a, e["orden"], e["nombre"], _pct_txt(_pct), ok, n)': 0,
    }
    for s, n in _sondas_p.items():
        chk(f"(sonda %) {s[:60]} → {n}", len(red_pformat(s)) == n, red_pformat(s))
    _sondas_t = {
        't("at {p}%", p=int(round(avance)))': 1,
        't("with the project at {p}%.").replace("{m}", x).replace("{p}", "%.0f" % _av)': 1,
        't("at {p}%", p=_pct(avance))': 0,
        't("at {pct}%", pct=round(_av, 1))': 0,                   # un decimal: no redondea a 0 ni a 100 (salvo ≥ 99,95)
        't("x {pct}%", pct=f"{_pct:g}")': 0,
        't("{a}: {b}").replace("{a}", str(_av))': 0,              # `_av` = un aviso, sin «%» detrás
    }
    for s, n in _sondas_t.items():
        chk(f"(sonda t/replace) {s[:60]} → {n}", len(red_t(s)) == n, red_t(s))
    _sondas_d = {
        '{"Avance": int(round(f["av"]))}': 1,                     # clientes_ui de v730
        '{"Progress": max(0, min(100, int(P._num(p.get("Progress")))))}': 1,
        '{"Avance %": round(f["avance"])}': 1,
        '{"Avance %": _pct_tabla(f["avance"])}': 0,
        '{"Progress": max(0, min(100, _pct_tabla(p.get("Progress"))))}': 0,
        '{"Avance %": P._num(p.get("Progress"))}': 0,             # el número tal cual (columna genérica: «0.5»)
    }
    for s, n in _sondas_d.items():
        chk(f"(sonda tabla) {s[:60]} → {n}", len(red_tabla(s)) == n, red_tabla(s))
    chk("(sonda concat) `str(int(av)) + \"%\"` → 1 y `_pct(av) + \"%\"` → 0",
        len(red_concat('str(int(av)) + "%"')) == 1 and not red_concat('_pct(av) + "%"'))
    chk("(la exención del editor del campo se aplica solo a SU función)",
        len(red_tabla('def _field_activities():\n    x = {"Avance %": int(avance)}\n'
                      'def otra():\n    y = {"Avance %": int(avance)}\n', EXENTAS_TABLA)) == 1)
    chk("(el editor del campo exento es el de `step=5`: lo que teclea la persona)",
        "step=5" in seg(fuente("core/projects_ui.py"), "_field_activities"), "")

    _mods = modulos()
    chk("(las redes miran toda la app: core/*.py y app.py)", len(_mods) > 100, len(_mods))
    _hall = {"f-string": [], "%": [], "t/replace": [], "tabla": [], "concat": []}
    for rel, src in _mods:
        _hall["f-string"] += [(rel,) + x for x in red_fstring(src)]
        _hall["%"] += [(rel,) + x for x in red_pformat(src)]
        _hall["t/replace"] += [(rel,) + x for x in red_t(src)]
        _hall["tabla"] += [(rel,) + x for x in red_tabla(src, EXENTAS_TABLA)]
        _hall["concat"] += [(rel,) + x for x in red_concat(src)]
    for red, h in _hall.items():
        chk(f"red «{red}»: ningún avance llega a la pantalla sin `_pct`/`_pct_tabla` en toda la app", not h, h)
    chk("(la exención del editor del campo tapa algo de verdad: sin ella, la red de tabla lo ve)",
        any(x for x in red_tabla(fuente("core/projects_ui.py"))))

    print("\nD. Cada sitio, con su helper (afirmaciones POSITIVAS: trampa 28)")
    _pu = fuente("core/projects_ui.py")
    for fn, frag in (("_cartera_clickeable", "{_pct(p.get('Progress'))}%"),
                     ("_cartera_lista", '"Progress": max(0, min(100, _pct_tabla(p.get("Progress"))))'),
                     ("_portfolio_html", '<span>{t("Progress")}</span>'),
                     ("_detalle_proyecto", "<b>{_pct(avance)}%</b>"),
                     ("_detalle_proyecto", "p=_pct(avance)"),
                     ("_dashboard_agrupacion", '"Avance %": _pct_tabla(p.get("Progress"))'),
                     ("_cartera_agrupaciones", "{_pct(r['av'])}%"),
                     ("_costos_section", "a=_pct(_av_obra)"),
                     ("render_group_expenses", '"Avance %": _pct_tabla(f["avance"])')):
        chk(f"projects_ui.{fn}: {frag}", frag in sin_comentarios(seg(_pu, fn)).replace(" ", "")
            or frag in seg(_pu, fn), frag)
    _cu = fuente("core/clientes_ui.py")
    chk("clientes_ui: las dos columnas «Avance» con `_pct_tabla`",
        '"Avance":   _pct_tabla(f["av"])' in seg(_cu, "_desglose_obras")
        and '"Avance":    _pct_tabla(r["av"])' in seg(_cu, "_tabla_clientes"), "")
    chk("clientes_ui: los botones de obras de la ficha del cliente con `_pct`",
        "{_pct(p.get('Progress'))}%\"" in _cu, "")
    _qu = seg(fuente("core/quotes_ui.py"), "_comparacion")
    chk("quotes_ui: «Quoted vs. actual» con `_pct_av` las dos veces", _qu.count('.replace("{p}", _pct_av(_av))') == 2,
        _qu.count("_pct_av("))
    chk("stage_progress_ui: el título de la etapa con `_pct_txt`",
        "_pct_txt(_pct)" in seg(fuente("core/stage_progress_ui.py"), "render"), "")
    _sc = fuente("core/schedule.py")
    chk("schedule: los dos rótulos con `_esc(_pct(…))`",
        "{_esc(_pct(av))}%</text>" in _sc and "{_esc(_pct(pcl))}%</text>" in _sc, "")
    _ad = fuente("core/admin_digest.py")
    chk("admin_digest: el texto y la tabla del propietario",
        "_pct(d.get('avance_prom_x', d['avance_prom']))" in _ad
        and '"avance": _pct_tabla(d.get("avance_prom_x", d["avance_prom"]))' in _ad, "")
    # ⚠️ trampa 29: un nombre importado de core.num (`_pct`, `_pct_tabla`, `_pct_av`, `_pct_txt`) que una función
    # también ASIGNA pasa a ser local en TODA la función y la llamada revienta
    _choques = []
    for rel, src in _mods:
        arbol = ast.parse(src)
        _imp = {a.asname or a.name for n in arbol.body if isinstance(n, ast.ImportFrom) and n.module == "core.num"
                for a in n.names if (a.name in ("pct", "pct_tabla"))}
        for f in ast.walk(arbol):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _loc = {n.id for n in ast.walk(f) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
                _loc |= {a_.arg for a_ in f.args.args + f.args.kwonlyargs}
                if _imp & _loc:
                    _choques.append(f"{rel}:{f.name}:{sorted(_imp & _loc)}")
    chk("(la sonda de la trampa 29 ve el choque: `_pct` importado y asignado en una función)",
        bool([1 for f in ast.walk(ast.parse("from core.num import pct as _pct\ndef f():\n    _pct = 1\n"))
              if isinstance(f, ast.FunctionDef)]))
    chk("ninguna función asigna un `pct`/`pct_tabla` importado de core.num (trampa 29)", not _choques, _choques)

    print("\nA5. Los totales de Quotes con céntimos, en una línea")
    for vals, esp in (([], 150), (["$7,369.20"], 151), (["$81,061.20"], 164), (["$365,586.00"], 177),
                      (["$1,234,567.89"], 203), (["8.59 h"], 150), (["$16.50", "$81,061.20", "$1.65"], 164),
                      ([T.dinero(81061.2, 2)], 164)):           # `dinero` da «\$81,061.20»: se cuenta lo que se ve
        chk(f"ancho_cifras({vals}) → {esp}", T.ancho_cifras(vals) == esp, T.ancho_cifras(vals))
    # La rejilla de `.cpx-kpis`: `repeat(auto-fit, minmax(min(100%, base), 1fr))`, hueco 10 px; la cifra tiene el
    # ancho de la tarjeta menos 26 de relleno y 4 de borde. Lo que MIDE cada cifra a 26 px/700 (medido en producción
    # en 0009 v2 y en la sonda temporal de v731): 9 caracteres 112 px, 10 → 125, 11 → 139, 13 → 161.
    MEDIDO = {9: 112, 10: 125, 11: 139, 13: 161}
    _css = fuente("core/theme.py")
    chk("(la rejilla es la que se simula: hueco 10, relleno 13, bordes 1 + 3)",
        "display: grid; gap: 10px;" in _css and "repeat(auto-fit, minmax(min(100%, var(--cpx-min, 150px)), 1fr))"
        in _css and "padding: 10px 13px;" in _css and "border-left: 3px solid" in _css, "")

    def _ancho_cifra(W, base, n_items=4, gap=10):
        b = min(W, base)
        n = max(1, min(n_items, int((W + gap) // (b + gap))))
        return (W - (n - 1) * gap) / n - 30

    def _partidas(base_de):
        out = []
        for nch, px in MEDIDO.items():
            base = base_de("$" + "9" * (nch - 1))
            for W in range(300, 1401):
                if _ancho_cifra(W, base) < px:
                    out.append((nch, W))
                    break
        return out

    # con la base de siempre (150) la de 10 caracteres ya se parte a 310 px (2 por fila de 150) y de 630 a 649 (4 por
    # fila de 150-154): la 2ª es la de producción, 0009 v2 a 636 px de rejilla
    chk("(la simulación ve el fallo de producción: con la base de siempre, «$81,061.20» se parte a 636 px)",
        _ancho_cifra(636, 150) < MEDIDO[10] <= _ancho_cifra(636, T.ancho_cifras(["$81,061.20"]))
        and (10, 310) in _partidas(lambda v: 150), (_ancho_cifra(636, 150), _partidas(lambda v: 150)))
    chk("con `ancho_cifras`, ninguna cifra de 9 a 13 caracteres se parte en ningún ancho de 300 a 1400 px",
        not _partidas(lambda v: T.ancho_cifras([v])), _partidas(lambda v: T.ancho_cifras([v])))
    _md = []
    st.markdown = lambda h, **k: _md.append(h)
    T.kpi_row = _G[(T, "kpi_row")]
    T.kpi_row([("A", "$1.00")])
    T.kpi_row([("A", "$81,061.20")], minimo=164)
    chk("`kpi_row` sin `minimo`, la fila de siempre; con él, `--cpx-min` en la fila",
        len(_md) == 2 and _md[0].startswith('<div class="cpx-kpis">')
        and _md[1].startswith('<div class="cpx-kpis" style="--cpx-min:164px">'), [m[:60] for m in _md])
    _kr = []
    T.kpi_row = lambda items, minimo=None: _kr.append((items, minimo))
    st.caption = lambda *a, **k: None
    QU._totales_html({"subtotal": 73692.0, "impuesto": 7369.2, "total": 81061.2, "ganancia": 12345.67,
                      "margen_pct": 20.1, "horas": 0}, 10)
    chk("Quotes · los totales pasan `minimo` = `ancho_cifras` de SUS cifras (0009 v2: «$81,061.20» → 164)",
        len(_kr) == 1 and _kr[0][1] == T.ancho_cifras([x[1] for x in _kr[0][0]]) == 164
        and "$81,061.20" in [x[1].replace("\\$", "$") for x in _kr[0][0]], _kr)
    _ct = funcion(fuente("core/quotes_ui.py"), "_crear_trabajo")
    _llam = [n for n in ast.walk(_ct) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "kpi_row"]
    chk("Quotes · la fila del trabajo (precio con céntimos) también pasa `minimo = ancho_cifras(...)`",
        len(_llam) == 1 and any(k.arg == "minimo" and "ancho_cifras" in ast.unparse(k.value)
                                for k in _llam[0].keywords), [ast.unparse(x) for x in _llam])

    def red_kpi(src):
        """Una fila de `kpi_row` con cifras de CÉNTIMOS (`dinero(…, 2)`) sin `minimo`."""
        out = []
        for f in ast.walk(ast.parse(src)):
            if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for n in ast.walk(f):
                if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "kpi_row"
                        and n.args):
                    continue
                txt = ast.unparse(n.args[0])
                if isinstance(n.args[0], ast.Name):
                    txt += " ".join(ast.unparse(a.value) for a in ast.walk(f) if isinstance(a, ast.Assign)
                                    and any(isinstance(x, ast.Name) and x.id == n.args[0].id for x in a.targets))
                if re.search(r"dinero\([^()]*(\([^()]*\)[^()]*)*,\s*2\)", txt) and not any(
                        k.arg == "minimo" for k in n.keywords):
                    out.append((n.lineno, f.name))
        return out

    chk("(sonda) la fila de totales de v730, sin `minimo` → la red la ve",
        len(red_kpi('def f():\n    T.kpi_row([("S", T.dinero(x["subtotal"], 2))])\n')) == 1
        and len(red_kpi('def f():\n    _it = [("S", T.dinero(x["s"], 2))]\n    T.kpi_row(_it)\n')) == 1
        and not red_kpi('def f():\n    _it = [("S", T.dinero(x["s"], 2))]\n    T.kpi_row(_it, minimo=9)\n')
        and not red_kpi('def f():\n    T.kpi_row([("S", T.dinero(x["s"], 0))])\n'))
    _sin_min = [(rel,) + x for rel, src in _mods for x in red_kpi(src)]
    chk("ninguna fila de `kpi_row` con céntimos sin `minimo` en toda la app", not _sin_min, _sin_min)
    chk("IDENTIDAD_VISUAL.md dice cuándo pasar `minimo`",
        "minimo=theme.ancho_cifras(valores)" in open(os.path.join(os.path.dirname(RAIZ), "IDENTIDAD_VISUAL.md"),
                                                    encoding="utf-8").read(), "")
finally:
    devuelve()

print(f"\n=== {N_OK[0]} ok · {len(FALLOS)} fallo(s) ===")
if FALLOS:
    print("FALLOS:", FALLOS)
sys.exit(1 if FALLOS else 0)
