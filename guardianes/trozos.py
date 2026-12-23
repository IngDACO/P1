# -*- coding: utf-8 -*-
"""Una rotura, contra la SECCIÓN del guardián que la caza (24/12/2026). Módulo auxiliar: lo usa `memoria_roturas.py`, y
él mismo es el guion que corre una sección:

    py -3.12 trozos.py verif_v782.py 3        # el arranque, la sección 3 (desde 0) y el final de ese guardián

Una batería lanza el guardián ENTERO por cada rotura, y la caza una sección de ocho. Medido con romper_v782 (84
roturas): 222 s enteras y 85 s por secciones, las 84 cazadas en los dos casos y por la misma comprobación.

⚠️ Un guardián no se escribió para partirse: una sección puede apoyarse en lo que dejó puesto otra. Aquí se añade lo
que NOMBRA de las demás; lo que no se ve (una función de la app que otra sección dejó sustituida) no. Por eso
nadie se fía de una sección hasta verla, sin la rotura, en verde y con las mismas líneas que en el guardián entero
(`memoria_roturas._Estado._vale`). Y si ella no caza la rotura, corre el guardián entero, como siempre.
"""
import ast
import os
import sys

MARCA_FIN = "·· fin de la sección ··"
_TITULAN = ("sec", "seccion", "bloque", "titulo")
_COMPRUEBAN = ("chk", "ck", "check", "print") + _TITULAN
_LIMPIAN = ("rmtree", "cleanup", "unlink", "remove")
# Llamadas que solo leen o arman texto: una asignación hecha solo con ellas no depende del escenario de su sección
_LEEN = ("fuente", "read", "read_text", "index", "find", "split", "splitlines", "len", "set", "dict", "list", "tuple", "sorted",
         "compile", "sub", "join", "replace", "search", "group", "strip")


def _llama(n):
    """El nombre de lo que llama una sentencia suelta, `chk` o `shutil.rmtree` → «rmtree»; o «»."""
    if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
        f = n.value.func
        return getattr(f, "id", getattr(f, "attr", ""))
    return ""


def _titulo(n):
    """El texto FIJO con que empieza un título de sección (`sec("1. …")`, `print("\\n== A · …")`), o None."""
    f = _llama(n)
    if (f != "print" and f not in _TITULAN) or not isinstance(n.value.func, ast.Name) or not n.value.args:
        return None
    a = n.value.args[0]
    if isinstance(a, ast.BinOp) and isinstance(a.op, ast.Mod) and isinstance(a.left, ast.Constant):
        a = ast.Constant(str(a.left.value).split("%")[0])
    if isinstance(a, ast.JoinedStr) and a.values:
        a = a.values[0]
    if not isinstance(a, ast.Constant) or not isinstance(a.value, str):
        return None
    t = next((x.strip() for x in a.value.splitlines() if x.strip()), "")
    return t if sum(c.isalpha() for c in t) >= 4 else None


def _es_final(n):
    """El recuento, la limpieza y la salida: lo último del guardián, que va con CUALQUIER sección."""
    if any(isinstance(x, ast.Call) and getattr(x.func, "id", "") in _COMPRUEBAN and x.func.id != "print" for x in ast.walk(n)):
        return False
    return isinstance(n, (ast.If, ast.For, ast.Raise)) or _llama(n) in ("print", "exit") + _LIMPIAN


def _sale(n):
    return any(isinstance(x, ast.Raise) or (isinstance(x, ast.Call) and getattr(x.func, "attr", "") == "exit") for x in ast.walk(n))


def partes(arbol):
    """([(título, desde, hasta)], desde dónde es el final), en sentencias del módulo; ([], n) si no se puede partir:
    sin dos secciones, sin un final que SALGA con código, o con dos títulos iguales."""
    n = len(arbol.body)
    fin = n
    while fin and _es_final(arbol.body[fin - 1]):
        fin -= 1
    tits = [(t, i) for i, t in enumerate(map(_titulo, arbol.body[:fin])) if t]
    if len(tits) < 2 or len({t for t, _ in tits}) != len(tits) or not any(map(_sale, arbol.body[fin:])):
        return [], n
    return [(t, i, (tits[k + 1][1] if k + 1 < len(tits) else fin)) for k, (t, i) in enumerate(tits)], fin


# ── Lo que imprime ──────────────────────────────────────────────────────────────────────────────────────────

def _es_fallo(linea):
    """Lo mismo que `arnes/sitecustomize._es_fallo`: donde corta el corte."""
    t = linea.lstrip(" \n*")
    return t == "FALLO" or t.startswith(("FALLO ", "FALLO:"))


def donde(salida, titulos):
    """El nº de la sección donde sale el PRIMER FALLO, o None: no hay, o va antes de la primera."""
    yo = None
    for l in (salida or "").splitlines():
        if _es_fallo(l):
            return yo
        j = next((j for j in range(0 if yo is None else yo + 1, len(titulos)) if titulos[j] in l), None)
        yo = yo if j is None else j
    return None


def lineas(salida, titulos, k):
    """Cuántas líneas dice la sección `k` (la suya, sin el título): hasta el título siguiente o la marca del final; la
    última, sin marca, hasta el final de todo (entero no la hay: se comparan las dos con su recuento).
    None si su título no está, o no están todos en orden (un guardián que no imprime lo que su texto dice)."""
    pos, ls = [], [l for l in (salida or "").splitlines() if l.strip()]
    for t in titulos:
        i = next((i for i in range(pos[-1] + 1 if pos else 0, len(ls)) if t in ls[i]), None)
        if i is None:
            return None
        pos.append(i)
    hasta = pos[k + 1] if k + 1 < len(pos) else next((i for i in range(pos[k], len(ls)) if MARCA_FIN in ls[i]), len(ls))
    return hasta - pos[k] - 1


# ── De qué depende una sección ──────────────────────────────────────────────────────────────────────────────

class _Nombres(ast.NodeVisitor):
    """Lo que una sentencia deja puesto en el módulo y lo que lee de él. Lo de una lista por comprensión, un `lambda` o
    una función es suyo, y lo que ella misma puso antes (`for f in …: print(f)`) no lo lee de nadie: sin esa cuenta, un
    `f` cualquiera arrastraba medio guardián. Se recorre en el orden en que se EJECUTA: `x = x + 1` sí lo lee."""

    def __init__(self):
        self.pone, self.lee, self.suyos, self.globales = set(), set(), [], set()

    def visit_Name(self, x):
        if any(x.id in t for t in self.suyos):
            return
        if isinstance(x.ctx, ast.Load):
            if x.id not in self.pone:
                self.lee.add(x.id)
        elif not self.suyos or x.id in self.globales:
            self.pone.add(x.id)

    def _en_orden(self, *que):
        for q in que:
            for y in (q if isinstance(q, list) else [q] if q is not None else []):
                self.visit(y)

    def visit_AugAssign(self, x):
        if isinstance(x.target, ast.Name):
            self.visit(ast.Name(x.target.id, ast.Load()))
        self._en_orden(x.value, x.target)

    def visit_Assign(self, x):
        self._en_orden(x.value, x.targets)

    def visit_AnnAssign(self, x):
        self._en_orden(x.value, x.target)
    visit_NamedExpr = visit_AnnAssign

    def visit_For(self, x):
        self._en_orden(x.iter, x.target, x.body, x.orelse)

    def _dentro(self, nombres, partes_):
        self.suyos.append(set(nombres))
        for p in partes_:
            self.visit(p)
        self.suyos.pop()

    def _bucle(self, x):
        n = {y.id for g in x.generators for y in ast.walk(g.target) if isinstance(y, ast.Name)}
        self.visit(x.generators[0].iter)
        que = [x.key, x.value] if isinstance(x, ast.DictComp) else [x.elt]
        for i, g in enumerate(x.generators):
            que += ([g.iter] if i else []) + g.ifs
        self._dentro(n, que)
    visit_ListComp = visit_SetComp = visit_GeneratorExp = visit_DictComp = _bucle

    @staticmethod
    def _args(a):
        return {y.arg for y in a.posonlyargs + a.args + a.kwonlyargs + [z for z in (a.vararg, a.kwarg) if z]}

    def visit_Lambda(self, x):
        for d in x.args.defaults + [q for q in x.args.kw_defaults if q]:
            self.visit(d)
        self._dentro(self._args(x.args), [x.body])

    def visit_FunctionDef(self, x):
        if not self.suyos:
            self.pone.add(x.name)
        for d in x.decorator_list + x.args.defaults + [q for q in x.args.kw_defaults if q]:
            self.visit(d)
        glob, loc = set(), self._args(x.args)
        for y in ast.walk(x):
            if isinstance(y, (ast.Global, ast.Nonlocal)):
                glob |= set(y.names)
            elif isinstance(y, ast.Name) and isinstance(y.ctx, ast.Store):
                loc.add(y.id)
            elif isinstance(y, (ast.FunctionDef, ast.ClassDef)) and y is not x:
                loc.add(y.name)
            elif isinstance(y, (ast.Import, ast.ImportFrom)):
                loc |= {(z.asname or z.name).split(".")[0] for z in y.names}
        self.globales |= glob
        antes = set(self.pone)
        self._dentro(loc - glob, x.body)
        self.lee |= glob - antes

    def visit_ClassDef(self, x):
        if not self.suyos:
            self.pone.add(x.name)
        for d in x.bases + x.decorator_list:
            self.visit(d)
        suyo = {q.name for q in x.body if isinstance(q, ast.FunctionDef)}
        for q in x.body:
            if not isinstance(q, ast.FunctionDef):
                suyo |= {y.id for y in ast.walk(q) if isinstance(y, ast.Name) and isinstance(y.ctx, ast.Store)}
        self._dentro(suyo, x.body)

    def visit_Import(self, x):
        if not self.suyos:
            self.pone |= {(y.asname or y.name).split(".")[0] for y in x.names}
    visit_ImportFrom = visit_Import

    def visit_ExceptHandler(self, x):
        if x.name and not self.suyos:
            self.pone.add(x.name)
        self.generic_visit(x)


def _mira(n):
    v = _Nombres()
    v.visit(n)
    return v.pone, v.lee


def _inocua(n):
    """Un `def`, un `import` o una asignación que solo lee texto: vale igual con o sin el escenario de su sección."""
    if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)):
        return True
    return all(getattr(c.func, "id", getattr(c.func, "attr", "")) in _LEEN for c in ast.walk(n) if isinstance(c, ast.Call))


def cuales(arbol, k):
    """Las sentencias (por su nº) que corren con la sección `k`: el arranque, ella, el final y, de las otras, lo que
    alguna de esas nombra — con el escenario de donde se apoya, sin sus comprobaciones."""
    secs, fin = partes(arbol)
    a, b = secs[k][1:]
    dentro = set(range(0, secs[0][1])) | set(range(a, b)) | set(range(fin, len(arbol.body)))
    pl = [_mira(n) for n in arbol.body]
    cola, vistos = [(i, u) for i in dentro for u in pl[i][1]], set()
    while cola:
        i, u = cola.pop()
        if (i, u) in vistos:
            continue
        vistos.add((i, u))
        j = next((j for j in range(i - 1, -1, -1) if u in pl[j][0]), None)     # lo pone la última de antes que lo pone
        if j is None or j in dentro:
            continue
        nuevas = {j}
        if not _inocua(arbol.body[j]):
            ini = max(c for _, c, _ in secs if c <= j)
            nuevas |= {q for q in range(ini, j) if _llama(arbol.body[q]) not in _COMPRUEBAN}
        for q in nuevas - dentro:
            dentro.add(q)
            cola += [(q, w) for w in pl[q][1]]
    return dentro


def recortado(arbol, k):
    """El guardián con solo eso, y la marca justo detrás de lo suyo (para contar sus líneas): lo de una sección posterior
    que el final necesite va después."""
    dentro, hasta = cuales(arbol, k), partes(arbol)[0][k][2]
    marca = ast.parse("print(%r)" % MARCA_FIN).body
    arbol.body = ([n for i, n in enumerate(arbol.body) if i in dentro and i < hasta] + marca
                  + [n for i, n in enumerate(arbol.body) if i in dentro and i >= hasta])
    return ast.fix_missing_locations(arbol)


def main(argv):
    ruta, k = os.path.abspath(argv[0]), int(argv[1])
    with open(ruta, encoding="utf-8") as f:
        arbol = recortado(ast.parse(f.read(), ruta), k)
    # Como si se hubiera lanzado el guardián: su carpeta, y no la de este guion, y su nombre (el corte del arnés lo mira)
    sys.path[0], sys.argv = os.path.dirname(ruta), [ruta] + argv[2:]
    exec(compile(arbol, ruta, "exec"), {"__name__": "__main__", "__file__": ruta, "__builtins__": __builtins__})


if __name__ == "__main__":
    main(sys.argv[1:])
