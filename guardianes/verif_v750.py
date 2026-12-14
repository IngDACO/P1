# -*- coding: utf-8 -*-
"""v750 · Una batería se protege sola (`bateria_segura.py`).

En v749 lancé `romper_v633.py --anclas` para mirar un ancla: esa batería no entiende la opción, corrió ENTERA y sin el
arnés, y al pararla dejó una rotura puesta en `ausencias.py` (trampa de v600). Sin el arnés, una rotura puede llegar a
escribir de verdad (v643: 4 alarmas reales y aviso a 5 cuentas), y 89 baterías ARRANCAN al importarse (trampa 57).
Ahora la primera sentencia de cada `romper_*.py` es la guarda: importada no corre, con una opción que no entiende no
corre, y sola se relanza con el arnés.

Este guardián NO corre ninguna batería: las lanza con `COPEX_SOLO_GUARDA=1` (la guarda dice lo que vio y sale).
"""
import ast
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = Path(__file__).resolve().parent
sys.path.insert(0, str(G))
import bateria_segura as BS                                          # noqa: E402
import baterias_afectadas as BA                                      # noqa: E402

n_ok, n_mal = 0, 0


def chk(desc, cond, det=""):
    global n_ok, n_mal
    if cond:
        n_ok += 1
        print("  ok     %s" % desc)
    else:
        n_mal += 1
        print("  FALLO  %s%s" % (desc, ("  ·  " + str(det)[:300]) if det else ""))


# ── 1. La guarda es la PRIMERA sentencia de cada batería ──
print("1. La guarda, primera sentencia de cada romper_*.py")
GUARDA = ast.dump(ast.parse(BS.LINEA).body[0])


def guarda_primero(fuente):
    cuerpo = ast.parse(fuente).body
    i = 1 if (cuerpo and isinstance(cuerpo[0], ast.Expr) and isinstance(cuerpo[0].value, ast.Constant)
              and isinstance(cuerpo[0].value.value, str)) else 0
    return i < len(cuerpo) and ast.dump(cuerpo[i]) == GUARDA


chk("la sonda ve una guarda tras el docstring (conocido-bueno)",
    guarda_primero('"""doc"""\n%s\nimport os\n' % BS.LINEA))
chk("la sonda NO acepta una guarda detrás de un import (conocido-malo)",
    not guarda_primero('"""doc"""\nimport os\n%s\n' % BS.LINEA))
chk("la sonda NO acepta una batería sin guarda (conocido-malo)", not guarda_primero('import os\n'))
_bats = sorted(G.glob("romper_*.py"))
_sin = [p.name for p in _bats if not guarda_primero(p.read_text(encoding="utf-8"))]
chk("hay baterías que mirar (%d; no pasa en vacío)" % len(_bats), len(_bats) >= 250)
chk("TODAS empiezan por la guarda", not _sin, ", ".join(_sin[:12]))

# ── 2. Las piezas ──
print("2. Las piezas de la guarda")
chk("una opción que el texto no menciona es «rara»", BS.opciones_raras(["--anclas"], "nada") == ["--anclas"])
chk("una que menciona, no", BS.opciones_raras(["--anclas"], 'if "--anclas" in sys.argv:') == [])
chk("«--x=3» se busca por «--x»", BS.opciones_raras(["--x=3"], 'a.startswith("--x")') == [])
chk("un argumento sin guion no es opción", BS.opciones_raras(["v749"], "") == [])
_a = {"a.py": "1", "b.py": "2"}
_inf = BS.informe("romper_x.py", _a, {"a.py": "1", "b.py": "9"}, 0)
chk("si dejó el código cambiado, lo dice con el fichero", len(_inf) == 1 and "DEJÓ EL CÓDIGO CAMBIADO: b.py" in _inf[0],
    _inf)
_inf = BS.informe("romper_x.py", _a, dict(_a), 2)
chk("si intentó escribir, lo dice con cuántas", len(_inf) == 1 and "2 vez/veces" in _inf[0], _inf)
chk("si nada, no dice nada", BS.informe("romper_x.py", _a, dict(_a), 0) == [])
chk("la huella ve la guarda (sin «_» delante: la de tanda no cuenta los «_*.py»)",
    str(G / "bateria_segura.py") in BS.huella())

# ── 3. Lanzadas de verdad, SIN correr la batería ──
print("3. Lanzadas (COPEX_SOLO_GUARDA: la guarda sale antes de la batería)")
_limpio = {k: v for k, v in os.environ.items() if not k.startswith("COPEX_") and k != "PYTHONPATH"}
_limpio.update(PYTHONIOENCODING="utf-8", COPEX_SOLO_GUARDA="1")
_tmp = tempfile.mkdtemp(prefix="verif_v750_")
CON = dict(_limpio, PYTHONPATH=str(G / "arnes"), COPEX_RED=os.path.join(_tmp, "red.log"))
SIN = dict(_limpio)
OK = "GUARDA OK · con el arnés · red apuntada"


def lanza(args, env):
    # ⚠️ Solo se lanza una batería que EMPIECE por la guarda: sin ella correría de verdad (una rotura de
    # romper_v750 se la quita a romper_v633), y el tope de abajo la cortaría a medias con una rotura puesta (v600).
    bat = Path(args[0]) if args[0].endswith(".py") else None
    if bat is not None and not guarda_primero(bat.read_text(encoding="utf-8")):
        return None, "NO SE LANZA: %s no empieza por la guarda" % bat.name
    try:
        r = subprocess.run([sys.executable, *args], env=env, cwd=str(G), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
    except subprocess.TimeoutExpired:
        return None, "COLGADA"
    return r.returncode, r.stdout + r.stderr


_h0 = BS.huella()
MUESTRA = ["romper_v749", "romper_v633", "romper_v516", "romper_arnes", "romper_v750"]
chk("la muestra existe", all((G / (b + ".py")).is_file() for b in MUESTRA))
for b in MUESTRA:
    c, t = lanza([str(G / (b + ".py"))], CON)
    chk("%s con el arnés: sigue sin relanzar" % b, c == 0 and t.count(OK) == 1 and "relanza" not in t, (c, t))
    c, t = lanza([str(G / (b + ".py"))], SIN)
    chk("%s SOLA: se relanza con el arnés y lo apunta" % b,
        c == 0 and "se relanza CON él" in t and t.count(OK) == 1, (c, t))

_633 = (G / "romper_v633.py").read_text(encoding="utf-8")
chk("romper_v633 no entiende --anclas (lo que pasó en v749)", "--anclas" not in _633)
c, t = lanza([str(G / "romper_v633.py"), "--anclas"], CON)
chk("romper_v633 --anclas: PARADA, sin correr", c == 2 and "PARADA" in t and "GUARDA OK" not in t, (c, t))
c, t = lanza([str(G / "romper_v633.py"), "--anclas"], SIN)
chk("…y lanzada sola, también (antes de relanzarse)", c == 2 and "PARADA" in t and "relanza" not in t, (c, t))
c, t = lanza([str(G / "romper_v749.py"), "--anclas"], CON)
chk("romper_v749 --anclas (la entiende): sigue (conocido-bueno)", c == 0 and OK in t, (c, t))

for b in ("romper_v633", "romper_v516"):
    if not guarda_primero((G / (b + ".py")).read_text(encoding="utf-8")):
        chk("importar %s: no se prueba, no empieza por la guarda" % b, False)
        continue
    c, t = lanza(["-c", "import sys; sys.path.insert(0, r'%s'); import %s" % (G, b)], CON)
    chk("importar %s: ImportError, sin correr" % b,
        c not in (0, None) and "ImportError" in t and "trampa 57" in t and "GUARDA OK" not in t, (c, t))
c, t = lanza(["-c", "import sys; sys.path.insert(0, r'%s'); import bateria_segura" % G], CON)
chk("importar la guarda misma sí se puede (conocido-bueno)", c == 0, (c, t))

c, t = lanza([str(G / "romper_v749.py")], dict(SIN, COPEX_BATERIA_RELANZADA="1"))
chk("ya relanzada y sin el arnés: PARADA, no se relanza otra vez (sin bucle)",
    c == 3 and "PARADA" in t and "relanza CON" not in t, (c, t))

chk("nada de lo anterior tocó el código", BS.huella() == _h0)

# ── 4. `baterias_afectadas`: la guarda sola no obliga a repetir una batería ──
print("4. baterias_afectadas")
_l = next(i for i, x in enumerate(_633.splitlines(), 1) if x.strip() == BS.LINEA)
_r = BA.cruzar({"guardianes/romper_v633.py": {_l}})
chk("solo la línea de la guarda: romper_v633 no «se cambió»",
    "se cambió la batería" not in _r.get("romper_v633", []), _r.get("romper_v633"))
_r = BA.cruzar({"guardianes/romper_v633.py": {_l + 1}})
chk("otra línea: sí (conocido-malo)", "se cambió la batería" in _r.get("romper_v633", []), _r.get("romper_v633"))
_r = BA.cruzar({"guardianes/romper_v633.py": {_l, _l + 1}})
chk("la guarda y otra: sí", "se cambió la batería" in _r.get("romper_v633", []), _r.get("romper_v633"))
chk("un guardián (no batería) nunca es «solo la guarda»", not BA.solo_la_guarda("guardianes/verif_v750.py", {1}))

print("")
print("verif_v750: %d ok · %d FALLOS" % (n_ok, n_mal))
sys.exit(1 if n_mal else 0)
