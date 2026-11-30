"""v303: HOME mas denso (KPIs con contexto junto al mapa, resumen compacto, 3 columnas)
       + fix de los deep-links del resumen del dia.

Chequeos que NO son "compila": el AST de los saltos de navegacion contra los IDs
reales de home_ui, los pies de las tarjetas contra el ancho medido, y que no quede
ni un resto del toggle borrado.
"""
import ast
import importlib
import pathlib
import py_compile
import sys
import tokenize

sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
BASE = pathlib.Path(r"C:\Users\diego\P1\survey_app")

ok = True


def check(n, real, esp=True):
    global ok
    b = (real == esp)
    ok = ok and b
    print(f"  {'OK  ' if b else 'FALLO'}  {n}: {real!r}")
    if not b:
        print(f"           esperado: {esp!r}")


def _sin_comentarios(ruta):
    """Codigo SIN comentarios ni docstrings (trampa nº2 de v289-v299: un grep cuenta
    mis propios comentarios como si el simbolo siguiera vivo)."""
    out = []
    with open(ruta, "rb") as fh:
        for tok in tokenize.tokenize(fh.readline):
            if tok.type == tokenize.COMMENT:
                continue
            out.append(tok.string)
    src = "\n".join(out)
    # fuera docstrings
    arbol = ast.parse(pathlib.Path(ruta).read_text(encoding="utf-8"))
    docs = set()
    for n in ast.walk(arbol):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            d = ast.get_docstring(n, clean=False)
            if d:
                docs.add(d)
    for d in docs:
        src = src.replace(d, "")
    return src


print("== 1) los IDs de sub-pestana existen DE VERDAD (el bug que cazamos) ==")
from core import home_ui as H

# ⚠️ La union de los TRES roles (v478): `navegar()` se usa tambien desde pantallas del
# CAMPO —el atajo de Fichaje a «avisar de una baja»— y su destino no existe en la nav
# del admin, que era contra la unica que se validaba.
# ⚠️ Esto ENSANCHA el universo a proposito: un destino valido solo para el campo pasaria
# aunque se llamara desde una pantalla de admin. Se asume, porque lo que este chequeo
# existe para cazar es el destino que no existe para NADIE —una errata o un ID
# renombrado, que navega a ninguna parte SIN dar error (el fallo real de v303)— y de
# que rol se ejecuta cada call-site no es decidible estaticamente.
_IDS = {}
for _tabla in (H._SUBSECCIONES, H._SUBSECCIONES_CAMPO, H._SUBSECCIONES_OWNER):
    for _sec, _v in _tabla.items():
        _IDS.setdefault(_sec, [])
        _IDS[_sec] += [i for i, _d in _v[1] if i not in _IDS[_sec]]
_SECS = {k for _t in (H._SECCIONES, H._SECCIONES_CAMPO, H._SECCIONES_OWNER)
         for k, _l in _t}
print(f"  secciones={sorted(_SECS)}")

# (a) los saltos con literales: _ir_a(...) / navegar(...) en todo el repo
_saltos = []
for p in sorted(BASE.rglob("*.py")):
    arbol = ast.parse(p.read_text(encoding="utf-8"))
    for n in ast.walk(arbol):
        if not isinstance(n, ast.Call):
            continue
        _nom = (n.func.id if isinstance(n.func, ast.Name) else
                n.func.attr if isinstance(n.func, ast.Attribute) else "")
        if _nom not in ("_ir_a", "navegar"):
            continue
        args = [a.value if isinstance(a, ast.Constant) else None for a in n.args]
        if len(args) >= 2 and isinstance(args[0], str) and isinstance(args[1], str):
            _saltos.append((p.name, n.lineno, args[0], args[1]))

# (b) ⚠️ v713 · el resumen del día vive en el Home «Operations» (`operaciones_ui`): sus indicadores son dicts y
# saltan por `ir_indicador`, y todo el Home salta por `_ir(seccion, sub)`. Se leen esos saltos (lo que aquí se
# protege es lo mismo: que cada destino sea un ID que existe). El reparto en filas con `zip` (v305) ya no existe: las
# píldoras van en un contenedor horizontal, que no trunca.
_pu = ast.parse((BASE / "core" / "projects_ui.py").read_text(encoding="utf-8"))
_ho1 = ast.parse((BASE / "core" / "operaciones_ui.py").read_text(encoding="utf-8"))
for n in ast.walk(_ho1):
    if isinstance(n, ast.Call) and ast.unparse(n.func) in ("_ir", "PU._ir_a"):
        args = [a.value if isinstance(a, ast.Constant) else None for a in n.args]
        if len(args) >= 2 and isinstance(args[0], str) and isinstance(args[1], str):
            _saltos.append(("operaciones_ui.py", n.lineno, args[0], args[1]))
_fn = next(n for n in ast.walk(_ho1) if isinstance(n, ast.FunctionDef) and n.name == "indicadores")
_inds = sum(1 for n in ast.walk(_fn) if isinstance(n, ast.Dict)
            and any(isinstance(k, ast.Constant) and k.value == "slug" for k in n.keys))
# v646 · el décimo, los partes sin revisar
check("los 10 indicadores del resumen se pudieron LEER", _inds, 10)   # no pasar en vacio
check("hay saltos que revisar (no es una lista vacia)", len(_saltos) >= 12, True)

_malos = [(f, l, s, sub) for (f, l, s, sub) in _saltos
          if s not in _SECS or (s in _IDS and sub not in _IDS[s])]
check("TODOS los saltos apuntan a un ID que existe", _malos, [])
print(f"         (revisados {len(_saltos)} saltos con destino literal)")

print("\n== 2) los KPIs: contexto sin lecturas nuevas y pie que CABE ==")
# ⚠️ v713 · RETIRADO a propósito: las 3 tarjetas KPI (`render_kpis`, `_kpi_pies`) se fueron con el Home de
# v303-v712. El Home de la oficina es «Operations» (`core/operaciones_ui`, elegido por el usuario el 30/11/2026):
# seis cifras sin caja, con la cuenta de su pantalla. Lo que aquí se protegía (0 lecturas nuevas, cada cifra a su
# sitio) lo vigila verif_v713. Se afirma que ya no están, para que nadie las pruebe muertas.
from core import projects_ui as _PU
check("las tarjetas KPI del Home viejo ya no existen (v713)",
      [n for n in ("render_kpis", "_kpi_pies") if hasattr(_PU, n)], [])

print("\n== 3) el toggle de la columna derecha se fue ENTERO ==")
for _f in ("home_ui.py", "projects_ui.py"):
    _code = _sin_comentarios(BASE / "core" / _f)
    check(f"{_f}: 0 restos de home_right_view", "home_right_view" not in _code)
print("\n== 4) el reparto de HOME ==")
_h = ast.parse((BASE / "core" / "home_ui.py").read_text(encoding="utf-8"))
_rh = next(n for n in ast.walk(_h) if isinstance(n, ast.FunctionDef)
           and n.name == "render_home")
# ⚠️ por AST, no por texto: `_sin_comentarios` une tokens con \n, asi que buscar
# "def render_home" como cadena contigua NO encuentra nada (falso "OK" en potencia).
check("render_home ya no instancia ningun radio",
      [n for n in ast.walk(_rh) if isinstance(n, ast.Call)
       and getattr(n.func, "attr", "") == "radio"], [])
_cols = [n for n in ast.walk(_rh) if isinstance(n, ast.Call)
         and getattr(n.func, "attr", "") == "columns"]
# ⚠️ v713 · el reparto (3 columnas, KPIs, cabecera del grupo) era el del Home de v303-v712: ahora `render_home`
# delega en «Operations» (`operaciones_ui.render`, tres filas de dos), que vigila verif_v713.
check("render_home no crea columnas: delega en «Operations» (v713)", len(_cols), 0)
check("...y llama a operaciones_ui.render", "operaciones_ui.render(grupo)" in ast.unparse(_rh))

print("\n== 5) nombres libres en lo tocado (chequeo de v125) ==")
# ⚠️ Los nombres de MODULO se sacan del propio AST, no de una lista escrita a mano:
# con la lista manual, cualquier helper nuevo sale como falso positivo (paso con
# `_kpi_pies`) y la tentacion es apuntarlo a la lista en vez de mirar si es real.
import builtins
_BUILTINS = set(dir(builtins)) | {"__file__", "__name__"}


def _nivel_modulo(arbol):
    out = set()
    for n in arbol.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                out.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            for t in ([n.target] if isinstance(n, ast.AnnAssign) else n.targets):
                for sub in ast.walk(t):
                    if isinstance(sub, ast.Name):
                        out.add(sub.id)
        elif isinstance(n, ast.Try):            # imports perezosos en try/except
            for sub in ast.walk(n):
                if isinstance(sub, (ast.Import, ast.ImportFrom)):
                    for a in sub.names:
                        out.add((a.asname or a.name).split(".")[0])
    return out


def libres(fn, conocidos):
    asign, usados = set(conocidos), []
    for n in ast.walk(fn):
        if isinstance(n, ast.arg):
            asign.add(n.arg)
        elif isinstance(n, ast.Name):
            (asign.add(n.id) if isinstance(n.ctx, ast.Store) else usados.append(n.id))
        elif isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name):
            asign.add(n.target.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                asign.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            asign.add(n.name)
        elif isinstance(n, (ast.FunctionDef, ast.Lambda)):
            for a in getattr(n.args, "args", []):
                asign.add(a.arg)
            if isinstance(n, ast.FunctionDef):
                asign.add(n.name)
    return sorted({u for u in usados if u not in asign and u not in _BUILTINS})


# v713 · las del Home viejo se fueron; entran las de «Operations» (`operaciones_ui`)
_ho = ast.parse((BASE / "core" / "operaciones_ui.py").read_text(encoding="utf-8"))
for mod, arbol, nombres in (("projects_ui", _pu, ("_ir_a", "lectura_ia")),
                            ("home_ui", _h, ("render_home", "render_topbar", "sidebar_menu")),
                            ("operaciones_ui", _ho, ("render", "_resumen", "indicadores", "_equipo", "crew",
                                                     "necesita", "_mapa", "proximos", "dinero"))):
    _mn = _nivel_modulo(arbol)
    for nm in nombres:
        f = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)
                 and n.name == nm)
        check(f"{mod}.{nm} sin nombres libres", libres(f, _mn), [])

print("\n== 6) compila e importa de verdad ==")
mods = sorted((BASE / "core").glob("*.py"))
for p in mods:
    py_compile.compile(str(p), doraise=True)
py_compile.compile(str(BASE / "app.py"), doraise=True)
malos = []
for p in mods:
    try:
        importlib.import_module("core." + p.stem)
    except Exception as e:
        malos.append((p.stem, repr(e)[:80]))
check(f"{len(mods) - len(malos)}/{len(mods)} modulos + app.py", malos, [])

from core import projects_ui as PU
# v713 · el Home es «Operations»
from core import operaciones_ui as _OPS
check("operaciones_ui.render existe y es llamable", callable(getattr(_OPS, "render", None)))
check("el CSS de 3 lineas esta en el sistema de diseno",
      'p:nth-child(2):not(:last-child)' in (BASE / "core" / "theme.py").read_text(encoding="utf-8"))

print("\n" + ("TODO OK" if ok else "HAY FALLOS"))
sys.exit(0 if ok else 1)
