"""v428: ningún generador cuenta FILAS, y los que se borran no reciclan.

v427 arregló proyecto/cliente/gasto. Al barrer el resto apareció algo peor que el
reciclaje: **`roster._next_id` contaba FILAS** (`len(get_all_values()) - 1`), no el
máximo. Y `delete_trabajo` borra la fila de verdad cuando el trabajo no está asignado
en ningún roster.

⚠️ Estaba ROTO en producción: 4 filas con IDs `TRB-0002..TRB-0005`, así que el
siguiente alta emitía **TRB-0005**, que ya existía. Y `trabajos_idx` indexa por ID, o
sea que uno de los dos habría desaparecido del índice y las celdas del tablero
asignadas a él resolverían al trabajo equivocado —nombre y color de otro— sin ningún
error visible.

Lo que se protege:
  (a) ningún generador deriva el ID del NÚMERO DE FILAS;
  (b) los seis generadores de entidades que se borran Y se referencian saltan los IDs
      en uso (v427);
  (c) el caso concreto que estaba roto no puede volver.

⚠️ v768 · A16 (Codex; caducado A PROPÓSITO, decisión del usuario): el «respaldo si falla» se fue. Daba un ID
sin haber leído la hoja («TRB-0001», que podía existir ya); ahora sin la lectura fresca no hay ID
(`hojas.SinIDs`) y quien da de alta lo dice sin escribir. (b) afirma lo contrario de antes (ningún `except`
del generador arma un ID) y (c) espera `SinIDs`.
"""
import ast
import io
import re
import sys
import tokenize
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(r"C:\Users\diego\P1\survey_app")
sys.path.insert(0, str(RAIZ))

ok = True


def chk(n, real, esp=True):
    global ok
    b = (real == esp)
    ok = ok and b
    print(f"  {'OK  ' if b else 'FALLO'}  {n}: {real!r}")
    if not b:
        print(f"           esperado: {esp!r}")


def arbol(p: Path):
    src = p.read_text(encoding="utf-8")
    sin = tokenize.untokenize(
        [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
         if t.type != tokenize.COMMENT])
    return ast.parse(sin)


def cont(a, ln):
    m = None
    for n in ast.walk(a):
        if isinstance(n, ast.FunctionDef) and n.lineno <= ln <= (n.end_lineno or ln):
            if m is None or n.lineno > m.lineno:
                m = n
    return m


def _id_en_except(f):
    """v768 · A16: ¿algún `except` de `f` arma un ID numerado (`f"…{x:04d}"` o `"…%04d" % x`)?"""
    for h in ast.walk(f):
        if not isinstance(h, ast.ExceptHandler):
            continue
        for n in ast.walk(h):
            if isinstance(n, ast.FormattedValue) and n.format_spec is not None:
                spec = "".join(c.value for c in n.format_spec.values if isinstance(c, ast.Constant))
                if re.fullmatch(r"0\d+d", spec):
                    return True
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.search(r"%0\d+d", n.value):
                return True
    return False


# ── (a) Nadie deriva un ID del número de filas ──────────────────────────────
print("== a) ningún ID sale de contar filas ==")
# El patrón roto: `len(...get_all_values()) - 1` dentro de un generador de ID.
_malos = []
for p in sorted(RAIZ.glob("core/*.py")):
    a = arbol(p)
    for n in ast.walk(a):
        if not (isinstance(n, ast.Call) and getattr(n.func, "id", "") == "len"):
            continue
        # ¿el len() envuelve una lectura de la hoja?
        _dump = ast.dump(n)
        if "get_all_values" not in _dump and "get_all_records" not in _dump:
            continue
        f = cont(a, n.lineno)
        if f and ("next" in f.name.lower() and "id" in f.name.lower()):
            _malos.append(f"{p.name}:{n.lineno} ({f.name})")
chk("ningún `_next_*id*` usa `len(hoja)`", _malos, [])

# ── (b) Los generadores que importan saltan los IDs en uso ──────────────────
print("\n== b) los seis generadores saltan los IDs en uso ==")
ESPERADOS = {
    ("projects.py", "_next_project_id"): "PRJ-",
    ("projects.py", "create_grouping"):  "AGR-",   # el generador vive dentro
    ("clientes.py", "_next_id"):         "CLI-",
    ("expenses.py", "_next_id"):         "G-",
    ("credentials.py", "_next_id"):      "CR-",
    ("roster.py", "_next_id"):           "TRB-/ROS-",
    ("toolruns.py", "_next_id"):         "CAL-",
}
for (fich, nom), pref in ESPERADOS.items():
    a = arbol(RAIZ / "core" / fich)
    f = next((n for n in ast.walk(a)
              if isinstance(n, ast.FunctionDef) and n.name == nom), None)
    usa = f is not None and any(
        isinstance(n, ast.Call)
        and getattr(n.func, "attr", getattr(n.func, "id", "")) == "siguiente_id_libre"
        for n in ast.walk(f))
    chk(f"{fich}:{nom} ({pref})", usa)
    # ⚠️ v768 · A16: era «...con respaldo si falla» (un `try` cuyo `except` daba `max + 1`). Y pasaba en falso:
    # el `try` que les queda es el de leer el número de una fila, que no es un respaldo.
    chk("   ...y sin un ID de respaldo en un `except` (A16)",
        f is not None and not _id_en_except(f))

# la red sabe ver lo que busca (trampa 12): un ID armado en un `except`, con f-string o con `%`; y no confunde
# el `try` de leer un número con un respaldo
_SONDA_EXC = ast.parse(
    'def g(ws, mx):\n    try:\n        return h(ws)\n    except Exception:\n        return f"TRB-{mx + 1:04d}"\n'
    'def k(ws, mx):\n    try:\n        return h(ws)\n    except Exception:\n        return "COT-%04d" % (mx + 1)\n'
    'def b(ws):\n    for x in ws:\n        try:\n            n = int(x)\n        except Exception:\n            pass\n'
    '    return h(ws)\n')
chk("   la sonda: ve el ID de un `except` (f-string y %) y no el `try` de leer un número",
    [_id_en_except(f) for f in _SONDA_EXC.body], [True, True, False])

# ── (c) El caso concreto que estaba roto ────────────────────────────────────
print("\n== c) la colisión de trabajos no puede volver ==")
import streamlit as st                                              # noqa: E402
st.session_state["auth"] = {"usuario": "v", "rol": "administrator", "grupo": "g"}
from core import roster as R, hojas as H, timeclock as _TC          # noqa: E402


class _WS:
    """La hoja REAL que estaba rota: 4 filas con IDs 0002..0005."""
    def get_all_values(self):
        return [["ID", "Grupo"], ["TRB-0002", "g"], ["TRB-0003", "g"],
                ["TRB-0004", "g"], ["TRB-0005", "g"]]


_o = H.siguiente_id_libre
H.siguiente_id_libre = lambda pref, mx, propia="", ancho=4, tope=200: f"{pref}{mx+1:0{ancho}d}"
try:
    _r = R._next_id(_WS(), "TRB")
    chk("con 4 filas e IDs 0002..0005 emite TRB-0006, no TRB-0005", _r, "TRB-0006")
    chk("...o sea: NO colisiona con uno existente",
        _r in ("TRB-0002", "TRB-0003", "TRB-0004", "TRB-0005"), False)

    class _Hueco:
        """Un hueco en medio: 0001 y 0009. El siguiente debe ser 0010."""
        def get_all_values(self):
            return [["ID"], ["TRB-0001"], ["TRB-0009"]]
    chk("con huecos, sigue el MÁXIMO (no el conteo)",
        R._next_id(_Hueco(), "TRB"), "TRB-0010")

    class _Vacia:
        def get_all_values(self):
            return [["ID"]]
    chk("hoja vacía → el primero", R._next_id(_Vacia(), "TRB"), "TRB-0001")

    class _Rota:
        def get_all_values(self):
            raise RuntimeError("sin red")
    # ⚠️ v768 · A16 (caducado A PROPÓSITO): «no revienta» era dar «TRB-0001», que podía existir ya (con la hoja
    # sin leer no se sabe). Ahora sin la lectura no hay ID: `hojas.SinIDs`, y el alta lo dice sin escribir.
    try:
        _r = R._next_id(_Rota(), "TRB")
    except H.SinIDs:
        _r = "SinIDs"
    chk("si la hoja no se puede leer, NO da ID (`SinIDs`, A16)", _r, "SinIDs")
finally:
    H.siguiente_id_libre = _o

print("\n" + ("TODO OK" if ok else "HAY FALLOS"))
sys.exit(0 if ok else 1)
