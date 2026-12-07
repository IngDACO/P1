# -*- coding: utf-8 -*-
"""v732 · Planning con sábado, domingo y copiar A LA VISTA, y los cuatro avances que la red de v731 no veía.

P1  Planning → Panel: «+ Sat», «+ Sun» y «Copy previous week» vuelven a la barra (decisión del usuario, 07/12/2026:
    «es mejor mantener los botones de sábado, domingo y copiar semana»; v725 los había metido en «⋯»). Mismo
    comportamiento: el día añadido pasa a «× Sat», no se quita con trabajo dentro, copiar sigue preguntando (v551).
    En el móvil bajan a una fila suya.
B2  La red de v731 reconocía el avance por el NOMBRE (`avance`, `_av`, `Progress`…) y quedaban cuatro con otro nombre
    (`pct`, `d['pv']`, `d['ev']`), vistos leyendo el Home para la maqueta de «Needs you today» (trampa 30 otra vez):
    Home → Next 7 days «should finish · 0% done» (`int(pct)`), la actividad a medias del Stage progress «100% done»
    con 99,6, «Should be at» del plan y «**0%** still to complete» con 99,6 hecho. La red de aquí suma esos nombres, y
    lo que caza sin ser avance queda EXENTO con su razón (y se exige que la red lo siga viendo: si no, la red se rompió).
H   «Needs you today» decía «asfgjjd · » (una corrección sin obra): el detalle, sin partes vacías.

Sin red ni escrituras: lo sustituido se guarda al principio y se devuelve al acabar (trampa 48).
"""
import ast
import copy
import io
import os
import re
import sys
import tokenize
from datetime import timedelta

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


from core import clock, roster as R                                             # noqa: E402
from core import operaciones_ui as OU, stage_progress_ui as SPU                 # noqa: E402
from core import admin_digest as AD, orders as O, ausencias as AU              # noqa: E402
from core import correcciones as CO, invoices as I, jobs as J, whatsapp as WA   # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(O, "list_group", "atrasadas")
guarda(AU, "pendientes")
guarda(CO, "pendientes")
guarda(I, "list_facturas")
guarda(J, "list_jobs")
guarda(WA, "esperan", "sin_respuesta")
guarda(AD, "nombres_usuarios")

# ── la red de v731, con los nombres que no veía (`pct`, `ev`, `pv`) ──────────────────────────────────────────────
TOK = re.compile(r"(?<![A-Za-z])(_?av|avance\w*|_av\w*|av_\w*|Progress|progress|pcl|avg\w*|_pct(?![\w(])"
                 r"|pct(?![\w(])|ev|pv)(?![A-Za-z])")


def _es_pct(n):
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and (n.func.id.startswith("_pct") or n.func.id in ("pct", "pct_tabla")))


class _SinPct(ast.NodeTransformer):
    def visit_Call(self, n):
        if _es_pct(n):
            return ast.Constant("")
        return self.generic_visit(n)


def menciona(nodo):
    return bool(TOK.search(ast.unparse(_SinPct().visit(copy.deepcopy(nodo)))))


def _entero(n):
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


_SPEC = re.compile(r"%(?:\([^)]*\))?[-+ 0#]*\d*(?:\.\d+)?[diouxXeEfFgGcrsa%]")


def red_pformat(src):
    out = []
    for n in ast.walk(ast.parse(src)):
        if not (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant)
                and isinstance(n.left.value, str)):
            continue
        specs = [s for s in _SPEC.findall(n.left.value) if s != "%%"]
        args = n.right.elts if isinstance(n.right, ast.Tuple) else [n.right]
        for s, a in zip(specs, args):
            if re.fullmatch(r"%[-+ 0#]*\d*(\.0)?[dif]", s) and menciona(a):
                out.append((n.lineno, ast.unparse(a)))
    return out


def _plantilla(n):
    while isinstance(n, ast.Call):
        if isinstance(n.func, ast.Name) and n.func.id == "t" and n.args and isinstance(n.args[0], ast.Constant):
            return str(n.args[0].value)
        if isinstance(n.func, ast.Attribute):
            n = n.func.value
        else:
            return None
    return None


def red_t(src):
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


def _de_funcion(src):
    """{línea: la función que la contiene} (la más interna)."""
    out = {}
    for f in ast.walk(ast.parse(src)):
        if isinstance(f, ast.FunctionDef):
            for ln in range(f.lineno, (f.end_lineno or f.lineno) + 1):
                if ln not in out or f.lineno > out[ln][1]:
                    out[ln] = (f.name, f.lineno)
    return {k: v[0] for k, v in out.items()}


def cazas(rel, src):
    fun = _de_funcion(src)
    return sorted({(rel, fun.get(ln, ""), expr) for red in (red_fstring, red_pformat, red_t) for ln, expr in red(src)})


# ⚠️ Lo que la red caza sin ser un AVANCE, cada uno con su razón. Se exige que la red los siga viendo: un exento que
# deja de salir es que la red (o el código) cambió y hay que mirarlo.
EXENTOS = {
    ("core/projects_ui.py", "_barras_html", "pct"):
        "el reparto del COSTE por categoría o cliente (dinero), no un avance",
    ("core/projects_ui.py", "_cartera_clickeable", "int(round(P._num(_c.get('pct'))))"):
        "«N% of budget» de la tarjeta: lo gastado contra el presupuesto (dinero); pasarse lo dice «over»",
    ("core/projects_ui.py", "_cartera_lista", "int(round(P._num(_c.get('pct'))))"):
        "la misma cuenta del presupuesto, en la lista de la cartera",
    ("core/quotes_ui.py", "_totales_html", "_num(imp_pct)"):
        "el tipo del IMPUESTO de la cotización (10 %), no un avance",
    ("core/quotes_ui.py", "_tarj", "d['pct']"):
        "«Quoted vs. actual»: la DIFERENCIA con lo cotizado (+12 %), con signo",
    ("core/schedule.py", "schedule_svg", "pct"):
        "los rótulos FIJOS de la rejilla de la curva S (0, 25, 50, 75, 100 %)",
}

try:
    print("A. Los cuatro avances que la red de v731 no veía (B2)")
    hoy = clock.today()
    O.list_group = lambda grupo, estado=None: []

    def _next7(av):
        f = {"pid": "PRJ-T", "nombre": "Obra T", "fin": "",
             "ps": {"sched": {"activities": [{"nombre": "Doors", "fecha_inicio": hoy - timedelta(days=3),
                                              "fecha_fin": hoy + timedelta(days=2)}]}, "avances": [av]}}
        return [e["texto"] for e in OU.proximos("g", [f])]

    # sonda validada con un caso conocido-bueno (trampa 12)
    chk("(la sonda ve «should finish · 46% done» con 45,6)", _next7(45.6) == ["Doors should finish · 46% done"],
        _next7(45.6))
    chk("Home → Next 7 days: 0,5 → «<1% done» (decía «0% done»)", _next7(0.5) == ["Doors should finish · <1% done"],
        _next7(0.5))
    chk("…y 99,6 → «99% done»", _next7(99.6) == ["Doors should finish · 99% done"], _next7(99.6))
    _cred = {(3, "Doors"): {"Levels": "3,4"}}
    chk("(la sonda: Stage progress, 45,6 → «46%»)", "(46%)" in SPU._parcial(_cred, 3, "Doors", 45.6)
        and "46% done" in SPU._parcial({}, 3, "Doors", 45.6), SPU._parcial(_cred, 3, "Doors", 45.6))
    chk("Stage progress, a medias con niveles: 0,5 → «(<1%)» y 99,6 → «(99%)» (decía «(100%)»)",
        "(<1%)" in SPU._parcial(_cred, 3, "Doors", 0.5) and "(99%)" in SPU._parcial(_cred, 3, "Doors", 99.6),
        (SPU._parcial(_cred, 3, "Doors", 0.5), SPU._parcial(_cred, 3, "Doors", 99.6)))
    chk("…y sin niveles: «<1% done» y «99% done»",
        "<1% done" in SPU._parcial({}, 3, "Doors", 0.5) and "99% done" in SPU._parcial({}, 3, "Doors", 99.6),
        (SPU._parcial({}, 3, "Doors", 0.5), SPU._parcial({}, 3, "Doors", 99.6)))
    # por AST (sin comentarios, trampa 2): en 3.12 `tokenize` parte una f-string en trozos
    _est = ast.unparse(funcion(fuente("core/projects_ui.py"), "_estado_section"))
    chk("«Should be at» (el plan) por `_pct` (trampa 28: lo que SÍ está)",
        """_kpi_card(t('Should be at'), f"{_pct(d['pv'])}%")""" in _est, "")
    chk("«… still to complete» por `_pct` (con 99,6 hecho decía «**0%**»)",
        "**{_pct(100 - d['ev'])}%** still to complete." in _est
        and ":.0f}%** still to complete" not in _est and "{d['pv']:.0f}" not in _est, "")

    print("\nB. La red, con los nombres que faltaban")
    for nombre, src, n in (("f-string con `pct`", 'x = f"{pct:.0f}%"\n', 1),
                           ("…con `_pct(pct)`, no", 'x = f"{_pct(pct)}%"\n', 0),
                           ("`t()` con `int(pct)`", 'x = t("{p}% done", p=int(pct))\n', 1),
                           ("`%.0f` con `_num(pct)`", 'x = "%.0f" % _num(pct)\n', 1),
                           ("`d['pv']` con `:.0f`", "x = f\"{d['pv']:.0f}%\"\n", 1),
                           ("`100 - d['ev']`", "x = f\"{100 - d['ev']:.0f}%\"\n", 1),
                           ("…y un ancho de CSS, no", 'x = f"width:{pct}%"\n', 0)):
        _c = cazas("x.py", src)
        chk(f"(sonda) {nombre}: {n}", len(_c) == n, _c)
    import glob
    _rutas = sorted(glob.glob(os.path.join(RAIZ, "core", "*.py"))) + [os.path.join(RAIZ, "app.py")]
    _todas = []
    for r in _rutas:
        rel = os.path.relpath(r, RAIZ).replace("\\", "/")
        _todas += cazas(rel, open(r, encoding="utf-8").read())
    _malas = [c for c in _todas if c not in EXENTOS]
    chk("ningún avance redondeado a 0 o a 100 con los nombres nuevos en toda la app", not _malas, _malas)
    for k, razon in EXENTOS.items():
        chk(f"exento, y la red lo sigue viendo: {k[1]} · {razon[:60]}", k in _todas, k)

    print("\nC. Planning: sábado, domingo y copiar, a la vista (P1)")
    src_ru = fuente("core/roster_ui.py")
    _sc = sin_comentarios(src_ru)
    chk("sin el «⋯» (`ros_mas`)", '"ros_mas"' not in _sc and "popover ( \"⋯\"" not in _sc, "")
    _cd = funcion(src_ru, "_control_dias")
    chk("`_control_dias` acepta las columnas de la barra (`cols=None`)",
        _cd is not None and [a.arg for a in _cd.args.args][-1] == "cols" and _cd.args.defaults, "")
    # …y las USA: se le pasan dos columnas falsas y se mira dónde caen los botones (en la 1ª tanda escapó «ignora las
    # columnas y pinta las suyas»: la sonda miraba que el nombre `cols` apareciera, y aparece también al reasignarlo)
    from core import roster_ui as RU
    guarda(RU, "_extra_pedidos")
    RU._extra_pedidos = lambda lunes: []

    class _Col:
        def __init__(self):
            self.claves = []

        def button(self, label, key=None, **kw):
            self.claves.append(key)
            return False

    _c6, _c7 = _Col(), _Col()
    _propias = []
    _cols0 = RU.st.columns
    try:
        RU.st.columns = lambda *a, **k: _propias.append(a) or [_Col() for _ in range(len(R.DIAS_EXTRA))]
        _lun = R.semana_de_trabajo()
        RU._control_dias(_lun, {}, list(R.DIAS), cols=(_c6, _c7))
    finally:
        RU.st.columns = _cols0
    chk("…y las USA: «+ Sat» en la 6ª, «+ Sun» en la 7ª y ninguna columna propia",
        _c6.claves == ["rosadd_%s_sab" % _lun.strftime("%Y%m%d")]
        and _c7.claves == ["rosadd_%s_dom" % _lun.strftime("%Y%m%d")] and not _propias,
        (_c6.claves, _c7.claves, _propias))
    _barra = next((w for w in ast.walk(ast.parse(src_ru)) if isinstance(w, ast.With)
                   and "ros_barra" in ast.unparse(w.items[0].context_expr)), None)
    _bs = ast.unparse(_barra) if _barra else ""
    _cols = next((n for n in ast.walk(_barra) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                  and n.func.attr == "columns"), None) if _barra else None
    _n = len(_cols.args[0].elts) if _cols is not None and isinstance(_cols.args[0], ast.List) else 0
    chk("la barra con OCHO columnas (◀ · fechas · ▶ · Today · Week|Day · Sat · Sun · Copy)", _n == 8, _n)
    chk("…«+ Sat» y «+ Sun» en dos de ellas", "_control_dias(lunes, datos, dias, cols=(b6, b7))" in _bs, "")
    chk("…y «Copy previous week» en la última, sin desplegable",
        "b8.button(t(':material/assignment: Copy previous week'), key='ros_copy'" in _bs
        and "popover" not in _bs, "")
    _css = re.search(r"@media \(max-width: 640px\) \{(.*?)\n\}", src_ru, re.S)
    _css = _css.group(1) if _css else ""
    _vis = {i: re.search(r"nth-child\(%d\)[^{]*\{([^}]*)\}" % i, _css) for i in range(1, 10)}
    chk("en el móvil: Sat, Sun y Copy en una fila suya, visibles (25 % · 25 % · 50 %)",
        all(_vis[i] and "display: none" not in _vis[i].group(1) for i in (6, 7, 8))
        and "calc(25% - 6px)" in (_vis[6].group(1) if _vis[6] else "")
        and "calc(50% - 6px)" in (_vis[8].group(1) if _vis[8] else ""), {i: (v.group(1) if v else None)
                                                                         for i, v in _vis.items()})
    chk("…Week | Day, en su fila entera; «Today» sigue oculto en el móvil",
        # exacto: «calc(100% - 74px)» —lo de v725, con «⋯» al lado— también contiene «100%» (escapó en la 1ª tanda)
        _vis[5] and _vis[5].group(1).strip() == "flex: 1 1 100% !important;"
        and _vis[4] and "display: none" in _vis[4].group(1), _vis[5].group(1) if _vis[5] else None)
    chk("…y ninguna regla para una 9ª columna que ya no existe", not _vis[9], "")
    # a media anchura (la barra ≤840 px: una ventana de ~800, o 1024 con el menú abierto), medido en una mini-app con los
    # datos de cliente1: con la fila entera a 696 px, «Sun» (62 px) y «Copy previous week» (131) salían en DOS líneas
    _med = re.search(r"@container \(max-width: 840px\) \{(.*?)\n\}", src_ru, re.S)
    _med = _med.group(1) if _med else ""
    _mc = {i: re.search(r"nth-child\(%d\)[^{]*\{([^}]*)\}" % i, _med) for i in (6, 7, 8)}
    chk("a media anchura la fila BAJA, y Sat, Sun y Copy no se encogen (100 · 100 · 220 px)",
        ".st-key-ros_barra { container-type: inline-size; }" in src_ru
        and "flex-wrap: wrap !important" in _med
        and all(_mc[i] and "flex: 0 0 100px" in _mc[i].group(1) for i in (6, 7))
        and _mc[8] is not None and "flex: 0 0 220px" in _mc[8].group(1), _med[:300])
    chk("…y la regla del móvil va DETRÁS (gana en el teléfono)",
        0 <= src_ru.find("@container (max-width: 840px)") < src_ru.find("@media (max-width: 640px) {\n  .st-key-ros_barra"),
        "")

    print("\nH. «Needs you today»: el detalle sin partes vacías")
    O.atrasadas = lambda g: []
    AU.pendientes = lambda g: []
    CO.pendientes = lambda g: [{"Name": "Ana", "Project": ""}, {"Name": "Beto", "Project": "C3 L3"}]
    I.list_facturas = lambda g: []
    J.list_jobs = lambda g: []
    WA.esperan = lambda g: []
    WA.sin_respuesta = lambda g: []
    AD.nombres_usuarios = lambda: {}
    _it, _ = OU.necesita("g", [], {})
    _det = next((x["detalle"] for x in _it if "time fix" in x["frase"]), None)
    chk("una corrección SIN obra: «Ana» (decía «Ana · »), y la de Beto con la suya",
        _det == "Ana · Beto · C3 L3", _det)
finally:
    devuelve()

print(f"\n=== {N_OK[0]} ok · {len(FALLOS)} fallo(s) ===")
if FALLOS:
    print("FALLOS:", FALLOS)
sys.exit(1 if FALLOS else 0)
