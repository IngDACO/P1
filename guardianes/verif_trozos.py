# -*- coding: utf-8 -*-
"""Una rotura contra la SECCIÓN del guardián que la caza (24/12/2026): `trozos.py` y lo que `memoria_roturas.py` hace con él.

La tanda gana tiempo así solo si no pierde nada. Lo que más daño haría, y en silencio:
  · dar por cazada una rotura con una sección que sola sale en rojo SIEMPRE (le falta lo que dejó puesto otra);
  · dar por buena una sección que sola comprueba menos;
  · quedarse con el «no la caza» de la sección, sin mirar el guardián entero;
  · que la noche o `--completa` dejen de correr los guardianes enteros;
  · dejar la copia sin su rotura (o con ella) después de mirar la sección sin romper.
Todo, con un proyecto de juguete: nada de aquí toca la app ni la memoria de verdad.
"""
import ast
import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import copias as C                                                 # noqa: E402
import memoria_roturas as M                                        # noqa: E402
import tanda as T                                                  # noqa: E402
import trozos as Z                                                 # noqa: E402

n_ok, fallos = 0, []
_tmp = Path(tempfile.mkdtemp(prefix="verif_trozos_"))
# ⚠️ v790 · antes de la primera sección, que va con cualquiera: una suelta de `verif_trozos`, sin la línea que la cambia más abajo, vació la
# memoria DE VERDAD el 25/12/2026 (`olvida`)
M.BASE_DATOS = str(_tmp / "sin_estrenar.db")


def chk(q, c, d=""):
    global n_ok
    if c:
        n_ok += 1
        print("  ok    %s" % q)
    else:
        fallos.append(q)
        print("  FALLO %s %s" % (q, str(d)[:400]))


def pon(raiz, **ficheros):
    """Escribe en `raiz`, siempre dentro de `_tmp` (verif_v573)."""
    assert _tmp in Path(raiz).parents, raiz
    for k, v in ficheros.items():
        p = Path(raiz) / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(v.encode("utf-8"))


def lleva(texto, k):
    """Las sentencias que corren con la sección `k`, por su primera línea."""
    a = ast.parse(texto)
    ls = texto.split("\n")
    return [ls[n.lineno - 1].strip() for i, n in enumerate(a.body) if i in Z.cuales(a, k)]


# ─────────────────────────────────────────────────────────────────────────────
print("1. Por dónde se parte un guardián")
G1 = '''import sys
malo, total = [], 0
def chk(q, c):
    global total
    total += 1
    print(("  ok   " if c else "  FALLO ") + q)
    if not c:
        malo.append(q)
def sec(x):
    print("\\n== " + x)
print("1. El principio de todo")
base = [1, 2]
suma = sum(base)
chk("suma", suma == 3)
chk("dos", len(base) == 2)
sec("2. Lo segundo (%d)" % suma)
x = 5
chk("cinco", x == 5)
print(f"\\n== C · lo tercero {x}")
nada = [x for x in "abc"]
chk("tres", len(nada) == 3)
chk("usa lo primero", suma + 1 == 4)
print("=== %d ===" % total)
for q in malo:
    print("  - " + q)
if malo:
    sys.exit(1)
print("TODO OK")
'''
_p, _fin = Z.partes(ast.parse(G1))
chk("reconoce los títulos de `print` y de `sec`, con su parte fija", [t for t, _, _ in _p] ==
    ["1. El principio de todo", "2. Lo segundo (", "== C · lo tercero"], _p)
chk("…y el final (el recuento y la salida), que no es de ninguna", ast.parse(G1).body[_fin].lineno == G1.split("\n").index('print("=== %d ===" % total)') + 1)
chk("⚠️ sin un final que SALGA con código no se parte (sería verde siempre)", Z.partes(ast.parse(G1.replace("sys.exit(1)", "pass"))) [0] == [])
chk("con dos títulos iguales, tampoco: no se sabría cuál es", Z.partes(ast.parse(G1.replace("== C · lo tercero", "1. El principio de todo")))[0] == [])
chk("con uno solo, tampoco: no se ganaría nada", Z.partes(ast.parse("import sys\nprint('1. Todo junto')\nsys.exit(0)\n"))[0] == [])
_l2, _l3 = lleva(G1, 1), lleva(G1, 2)
chk("una sección lleva el arranque, ella y el final", 'chk("cinco", x == 5)' in _l2 and "import sys" in _l2 and "if malo:" in _l2
    and 'chk("tres", len(nada) == 3)' not in _l2, _l2)
chk("⚠️ …y lo que nombra de otra (`suma`, y lo que `suma` necesita), sin sus comprobaciones",
    "suma = sum(base)" in _l3 and "base = [1, 2]" in _l3 and 'chk("suma", suma == 3)' not in _l3, _l3)
chk("el `x` de una lista por comprensión no arrastra el `x` de otra sección… salvo que se nombre de verdad",
    "x = 5" in _l3 and "x = 5" not in lleva(G1.replace("lo tercero {x}", "lo tercero {total}"), 2), _l3)
_deps = {"lambda y: y": False, "[y for y in (1,)]": False, "{y: 1 for y in (1,)}": False, "(lambda z: y)": True, "[z for z in (y,)]": True}
for _e, _si in _deps.items():
    _t = 'import sys\nprint("uno uno")\ny = int("1")\nprint("dos dos")\nw = %s\nsys.exit(0)\n' % _e
    chk("«%s» %s el `y` de la otra" % (_e, "necesita" if _si else "no necesita"), ('y = int("1")' in lleva(_t, 1)) == _si, lleva(_t, 1))
_deps = {"for y in (1, 2):\n    print(y)": False, "for z in (1, 2):\n    print(y)": True, "y = y + 1": True, "y = 3; print(y)": False,
         "for y in y:\n    print(y)": True, "with open(q) as y:\n    y.read()": False, "print(y); y = 3": True}
for _e, _si in _deps.items():
    _t = 'import sys\nprint("uno uno")\ny = int("1")\nprint("dos dos")\n%s\nfinal = 1\nsys.exit(0)\n' % (_e if _e.startswith(("for", "with", "y = y")) else "if 1:\n    " + _e)
    chk("«%s»: %s el `y` de la otra" % (_e.replace("\n   ", ""), "necesita" if _si else "pone el suyo, no necesita"), ('y = int("1")' in lleva(_t, 1)) == _si, lleva(_t, 1))
_t = 'import sys\nprint("uno uno")\nr = open("a")\ndef f():\n    global r\n    return r\nprint("dos dos")\nw = f()\nsys.exit(0)\n'
chk("lo que usa una función de otra sección también viene", 'r = open("a")' in lleva(_t, 1) and "def f():" in lleva(_t, 1), lleva(_t, 1))
_t = 'import sys\nprint("uno uno")\nn = int("0")\nn += 1\nprint("dos dos")\nw = n\nsys.exit(0)\n'
chk("`n += 1` necesita el `n` de antes", 'n = int("0")' in lleva(_t, 1), lleva(_t, 1))

_t = ('import sys, os\nchk = print\nprint("uno uno")\nos.zz = 5\nchk("antes")\nr = str(os.zz)\nprint("dos dos")\nw = r\nfinal = 1\nsys.exit(0)\n')
chk("⚠️ con lo que hay que dejar puesto ANTES de eso (aunque no se nombre), y sin comprobarlo", "os.zz = 5" in lleva(_t, 1)
    and "r = str(os.zz)" in lleva(_t, 1) and 'chk("antes")' not in lleva(_t, 1), lleva(_t, 1))

# ─────────────────────────────────────────────────────────────────────────────
print("\n2. Lo que se lee de lo que imprime")
_ts = ["1. Uno", "2. Dos", "3. Tres"]
_sal = "arranque\n1. Uno\n  ok a\n  ok b\n\n2. Dos\n  ok FALLO de nombre\n  FALLO c\n3. Tres\n  FALLO d\n"
chk("la sección del PRIMER FALLO, y una línea buena que lo nombra no cuenta", Z.donde(_sal, _ts) == 1, Z.donde(_sal, _ts))
chk("sin FALLO, o antes de la primera sección: no se sabe", Z.donde("1. Uno\n ok\n", _ts) is None and Z.donde("FALLO x\n1. Uno\n", _ts) is None)
chk("«FALLOS: 3» es el recuento, no un FALLO (como el corte del arnés)", Z.donde("1. Uno\nFALLOS: 3\n", _ts) is None)
_v = "1. Uno\n  ok a\n  ok b\n\n2. Dos\n  ok c\n3. Tres\n  ok d\n%s\n=== 4 ===\n" % Z.MARCA_FIN
chk("cuenta las líneas de cada sección, sin los huecos ni el final", [Z.lineas(_v, _ts, k) for k in (0, 1, 2)] == [2, 1, 1])
chk("…y la última, entera (sin la marca), con su recuento", Z.lineas(_v.replace(Z.MARCA_FIN, ""), _ts, 2) == 2)
chk("si falta un título o no van en orden, no se cuenta", Z.lineas(_v.replace("2. Dos", "2. Otra"), _ts, 0) is None)

# ─────────────────────────────────────────────────────────────────────────────
print("\n3. Una sección sola, corrida de verdad")
_g1 = _tmp / "suelto" / "verif_g1.py"
pon(_tmp / "suelto", **{"verif_g1.py": G1, "ayuda.py": "z = 7\n",
                        "verif_g2.py": G1.replace("nada = [x", "import ayuda, os\nchk(\"su carpeta\", ayuda.z == 7)\nchk(\"su nombre\", "
                                                  "os.path.basename(sys.argv[0]) == \"verif_g2.py\" == os.path.basename(__file__))\nnada = [x")})


def suelta(f, k, **env):
    e = {x: v for x, v in os.environ.items() if not x.startswith("COPEX_") and x != "PYTHONPATH"}
    e.update({"PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(AQUI / "arnes"), **env})
    r = subprocess.run([sys.executable, str(AQUI / "trozos.py"), str(f), str(k)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=e, timeout=60, cwd=str(_tmp))
    return r.returncode, r.stdout + r.stderr


_c, _s = suelta(_g1, 1)
chk("corre solo la suya y sale en verde", _c == 0 and "ok   cinco" in _s and "ok   suma" not in _s and "TODO OK" in _s, _s)
_c, _s = suelta(_tmp / "suelto" / "verif_g2.py", 2)
chk("importa lo de su carpeta y se llama como el guardián", _c == 0 and "ok   su carpeta" in _s and "ok   su nombre" in _s, _s)
pon(_tmp / "suelto", **{"verif_g3.py": G1.replace("x = 5", "x = 6")})
_c, _s = suelta(_tmp / "suelto" / "verif_g3.py", 1)
chk("⚠️ en rojo, sale con código (el final es el del guardián)", _c == 1 and "FALLO cinco" in _s and "  - cinco" in _s, _s)
_c, _s = suelta(_tmp / "suelto" / "verif_g3.py", 1, COPEX_CORTE="1")
chk("…y con el corte, se corta en su primer FALLO", _c == 1 and "FALLO cinco" in _s and "  - cinco" not in _s, _s)

# El final se apoya en algo de la 3, que para dejarlo puesto comprueba por el camino: esas líneas no son de la 2
pon(_tmp / "suelto", **{"verif_g4.py": G1.replace("nada = [x", 'for v in (1, 2):\n    chk("de paso", v)\nresto = list(str(x))\nnada = [x')
                        .replace("for q in malo:", "for q in malo + [y for y in resto if y == \"no\"]:")})
_ti = [t for t, _, _ in _p]
_we = subprocess.run([sys.executable, str(_tmp / "suelto" / "verif_g4.py")], capture_output=True, text=True, encoding="utf-8",
                     env={**os.environ, "PYTHONIOENCODING": "utf-8"}).stdout
_c, _s = suelta(_tmp / "suelto" / "verif_g4.py", 1)
chk("lo que el final arrastra de otra sección va detrás de la marca: no cuenta como suyo", _c == 0 and _s.count("de paso") == 2
    and Z.lineas(_s, _ti[1:2], 0) == Z.lineas(_we, _ti, 1) == 1, (_s, _we))

# ─────────────────────────────────────────────────────────────────────────────
print("\n4. En una tanda de verdad, en miniatura")
# `a.f` la caza la sección 2; `a.g`, la 3. La 4 se apoya en algo que NO se nombra: la 1 deja `a.h` sustituida.
APP = "def f(x):\n    return x + 1\n\n\ndef g(x):\n    return x + 2\n\n\ndef h(x):\n    return x + 3\n\n\ndef lejos(x):\n    return x - 1\n"
GUARDIAN = '''import os, sys
sys.path.insert(0, r"%(raiz)s\\survey_app")
from core import a
malo = []
def chk(q, c):
    print(("  ok   " if c else "  FALLO ") + q)
    if not c:
        malo.append(q)
open(os.path.join(r"%(marcas)s", "%%s" %% os.path.basename(sys.argv[0])), "a").write(os.environ.get("COPEX_CORTE", "") + ".")
print("1. Lo que deja puesto")
a.h = lambda x: 99
chk("puesta", a.h(1) == 99)
print("2. La primera función")
chk("f", a.f(1) == 2)
chk("f otra vez", a.f(2) == 3)
print("3. La segunda función")
%(tres)s
print("4. Se apoya en la uno sin nombrarla")
chk("h", a.h(1) == 99)
chk("h y f", a.h(1) + a.f(0) == 100)
print("=== final ===")
sys.exit(1 if malo else 0)
'''
TRES = 'chk("g", a.g(1) == 3)'
BATERIA = '''"""Una batería de juguete."""
__import__("bateria_segura").proteger(__name__, __file__)
import io, os, subprocess, sys
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"%(raiz)s\\survey_app"
ROTURAS = [
%(roturas)s
]
def corre():
    return subprocess.run([sys.executable, os.path.join(AQUI, "verif_x.py")], cwd=RAIZ, capture_output=True, timeout=60).returncode == 0
if not corre():
    print("YA esta rojo"); sys.exit(1)
malas = 0
for desc, rel, viejo, nuevo in ROTURAS:
    p = os.path.join(RAIZ, rel); bak = io.open(p, encoding="utf-8", newline="").read()
    assert bak.count(viejo) == 1, desc
    io.open(p, "w", encoding="utf-8", newline="").write(bak.replace(viejo, nuevo))
    v = corre()
    if io.open(p, encoding="utf-8", newline="").read() != bak.replace(viejo, nuevo):
        print("ESCAPADA (la rotura ya no estaba puesta) " + desc)
    io.open(p, "w", encoding="utf-8", newline="").write(bak)
    malas += v
    print(("ESCAPADA " if v else "CAZADA ") + desc)
print("=== %%d de %%d ===" %% (len(ROTURAS) - malas, len(ROTURAS)))
sys.exit(1 if malas else 0)
'''
F = ['    ("f suma %d", "core/a.py", "x + 1", "x + 1%d"),' % (i, i) for i in range(3)]
G = ['    ("g suma %d", "core/a.py", "x + 2", "x + 2%d"),' % (i, i) for i in range(3)]
ESC = '    ("no la ve nadie", "core/a.py", "return x - 1", "return x - 2"),'
proy, _marcas = _tmp / "proy", _tmp / "marcas"
_marcas.mkdir()


def guardian(tres=TRES, cola=""):
    return GUARDIAN % {"raiz": proy, "marcas": _marcas, "tres": tres} + cola


def bateria(*roturas):
    return BATERIA % {"raiz": proy, "roturas": "\n".join(roturas)}


pon(proy, **{"survey_app/core/__init__.py": "", "survey_app/core/a.py": APP, "survey_app/requirements.txt": "x==1\n",
             "guardianes/verif_x.py": guardian(), "guardianes/romper_uno.py": bateria(*F, *G)})
for _f in ("bateria_segura.py", "copias.py", "memoria_roturas.py", "trozos.py", "anclas_lectura.py"):
    shutil.copy2(AQUI / _f, proy / "guardianes" / _f)
shutil.copytree(AQUI / "arnes", proy / "guardianes" / "arnes", ignore=shutil.ignore_patterns("__pycache__"))
_repo_real, _db_real = C.REPO, M.BASE_DATOS
C.REPO, M.BASE_DATOS = proy, str(_tmp / "memoria.db")
_env_real = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("COPEX_") or k == "PYTHONDONTWRITEBYTECODE"}
_sald = _tmp / "sal"
_sald.mkdir()


def olvida(*tablas):
    """Lo cazado, como si le hubiera cambiado lo que la rodea: hay que correrlas otra vez."""
    c = sqlite3.connect(M.BASE_DATOS)
    with c:
        for t in tablas or ("cazadas",):
            c.execute("delete from %s" % t)
    c.close()


def caras(entero=9):
    """Como en un guardián de verdad: entero tarda mucho más que su sección. ⚠️ v784 · puesto, no medido: con el PC cargado, uno de
    juguete tardaba más que su sección por azar y el rojo no era de nadie."""
    c = sqlite3.connect(M.BASE_DATOS)
    with c:
        c.execute("update secciones set entero=?, trozo=1", (entero,))
    c.close()


def tanda(leer=True, nuevas=(), suite=None):
    """(malas, corridas, solo contra su sección, lo que imprime la batería, veces que arrancó el guardián, el rastro)"""
    for f in _marcas.iterdir():
        f.unlink()
    t, antes = T.Taller(1), C.arbol(proy)
    if suite is not None:                    # lo que deja la suite: los verdes, y lo que dijo cada uno
        (t.raiz / "verdes.json").write_text('["verif_x"]')
        (t.raiz / "salidas").mkdir()
        if suite:
            (t.raiz / "salidas" / "verif_x.py.txt").write_text(suite, encoding="utf-8")
    _so, sys.stdout = sys.stdout, io.StringIO()
    try:
        m = T.baterias(t, ["romper_uno"], set(nuevas), _sald, leer)
    finally:
        dice, sys.stdout = sys.stdout.getvalue(), _so
    assert C.arbol(proy) == antes
    us = (_sald / "romper_uno.usos").read_text(encoding="utf-8")
    n, y, s = T._usos(_sald / "romper_uno.usos")
    limpio = not list(t.raiz.glob("tmp_c1/*"))
    C.borrar(t.raiz)
    ar = (_marcas / "verif_x.py").read_text() if (_marcas / "verif_x.py").is_file() else ""
    return m, n, s, (_sald / "romper_uno.txt").read_text(encoding="utf-8"), ar.count("."), us + dice, limpio


_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("la primera vez, enteras: no se sabe dónde se caza cada una", _m == [] and (_n, _s, _ar) == (7, 0, 7) and "6 de 6" in _x, (_m, _n, _s, _ar, _x))
_sec = {t for t, _, _ in M.secciones(M.BASE_DATOS, "romper_uno.py", "verif_x.py").values()}
chk("…y queda apuntado en qué sección", _sec == {"2. La primera función", "3. La segunda función"}, _sec)
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("con todo igual siguen sin correr (manda lo recordado)", _m == [] and (_n, _s) == (1, 0), (_n, _s))
olvida()
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("⚠️ al tener que repetirlas, cada una contra su sección, y las 6 cazadas", _m == [] and (_n, _s) == (7, 6) and "6 de 6" in _x, (_m, _n, _s, _x))
chk("⚠️ …y antes, cada sección UNA vez sin la rotura (la base + 6 + 2)", _ar == 9 and _u.count("sección\t") == 2 and _u.count("\tvale") == 2, (_ar, _u))
chk("la tanda dice cuántas fueron así", "(7 corridas, 0 ya probadas; 6 por su sección)" in _u, _u)
caras(1)
olvida()
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("si la sección tarda como el guardián entero, no se gana nada: entero", _m == [] and _s == 0, (_s, _u))
caras()                                      # (con ellas caras: si no compensa, irían enteras de todas formas)
_m, _n, _s, _x, _ar, _u, _ = tanda(leer=False)
chk("⚠️ la noche y `--completa`, siempre enteras", _m == [] and (_n, _s, _ar) == (7, 0, 7), (_n, _s, _ar))
caras()
olvida()
_m, _n, _s, _x, _ar, _u, _ = tanda(nuevas=["romper_uno"])
chk("una batería nueva también, y sin corte: el final del guardián sale con su código", _m == [] and (_n, _s) == (7, 6), (_n, _s, _x))

olvida()
_m, _n, _s, _x, _ar, _u, _ = tanda(suite=subprocess.run([sys.executable, str(proy / "guardianes" / "verif_x.py")], capture_output=True,
                                                         text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}).stdout)
chk("si la suite de la tanda ya lo corrió, vale lo que dijo ahí: ni la base", _m == [] and (_n, _s, _ar) == (6, 6, 8), (_n, _s, _ar))
olvida()
_m, _n, _s, _x, _ar, _u, _ = tanda(suite="")
chk("⚠️ sin saber qué dice entero, no se fía de la sección", _m == [] and (_n, _s) == (6, 0), (_n, _s, _u))

# Dos roturas en una sección no compensan verla sin romper; y tres, sí
olvida("cazadas", "secciones")
pon(proy, **{"guardianes/romper_uno.py": bateria(*F[:2], *G[:3])})
tanda()
olvida()
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("con dos en la sección no se intenta (verla sin romper cuesta más), con tres sí", _m == [] and _s == 3 and _u.count("sección\t") == 1, (_s, _u))

print("\n5. Cuándo NO vale la sección")
# La 4 se apoya en lo que dejó puesto la 1: sola sale en rojo sin ninguna rotura. Se le dice que ahí se caza «lejos», que nadie ve
# ⚠️ con UNA comprobación, y sin ser la última: si no, el corte le quita líneas y quien la para es el recuento, no el rojo
_una = guardian().replace('chk("h y f", a.h(1) + a.f(0) == 100)\n', 'print("5. Otra detrás")\nchk("f de nuevo", a.f(1) == 2)\n')
assert _una != guardian()
pon(proy, **{"guardianes/verif_x.py": _una, "guardianes/romper_uno.py": bateria(*F, ESC)})
olvida("cazadas", "secciones")
tanda()


def di_que_se_caza_en(titulo, *descs):
    """Escribe en la memoria la sección de esas roturas, como si la última vez se hubieran cazado ahí."""
    for viejo, nuevo in descs:
        r = M.rotura("romper_uno.py", "verif_x.py", {"survey_app/core/a.py": (APP, APP.replace(viejo, nuevo))})
        M.anotar_seccion(M.BASE_DATOS, r, "romper_uno.py", "verif_x.py", titulo, 5.0)
        M.anotar_trozo(M.BASE_DATOS, r, 0.1)


_lejos = ("return x - 1", "return x - 2")
di_que_se_caza_en("4. Se apoya en la uno sin nombrarla", _lejos)
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("⚠️ una sección que sola sale en rojo SIN romper nada no caza: la escapada sale escapada",
    _m == ["romper_uno"] and "ESCAPADA no la ve nadie" in _x and "NO vale" in _u, (_m, _x, _u))
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("…y con el mismo guardián no se vuelve a mirar", _m == ["romper_uno"] and "sección\t" not in _u, _u)
di_que_se_caza_en("3. La segunda función", _lejos)
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("⚠️ si la sección no la caza, manda el guardián entero (aquí tampoco: escapada)", _m == ["romper_uno"] and "ESCAPADA no la ve nadie" in _x
    and "\tvale" in _u and _s == 0, (_m, _x, _u))
olvida("cazadas")
di_que_se_caza_en("3. La segunda función", *[("x + 1", "x + 1%d" % i) for i in range(3)])
_m, _n, _s, _x, _ar, _u, _ = tanda()
_sec = M.secciones(M.BASE_DATOS, "romper_uno.py", "verif_x.py")
chk("⚠️ …y si la caza otra sección, cazada, y se apunta la de ahora", _x.count("CAZADA f suma") == 3 and _s == 0
    and sum(t == "2. La primera función" for t, _, _ in _sec.values()) == 3, (_x, _s, _sec))
olvida("cazadas")
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("(la siguiente ya va por la buena)", _s == 3 and _x.count("CAZADA f suma") == 3, (_s, _x))

# Un guardián que en la 3 comprueba según lo que dejó puesto la 1, sin nombrarlo: sola, mira menos
pon(proy, **{"guardianes/verif_x.py": guardian(TRES + '\nfor i in range(3 if a.h(1) == 99 else 0):\n    chk("más %d" % i, a.g(i) == i + 2)'),
             "guardianes/romper_uno.py": bateria(*G)})
olvida("cazadas")
di_que_se_caza_en("3. La segunda función", *[("x + 2", "x + 2%d" % i) for i in range(3)])
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("⚠️ una sección que sola comprueba MENOS que en su guardián no vale, aunque salga en verde",
    _m == [] and _s == 0 and "1 líneas de 4" in _u, (_s, _u))
pon(proy, **{"guardianes/verif_x.py": guardian("pass").replace('print("=== final', 'print("5. La última de todas")\nchk("g", a.g(1) == 3)\nprint("=== final')})
olvida("cazadas")
di_que_se_caza_en("5. La última de todas", *[("x + 2", "x + 2%d" % i) for i in range(3)])
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("la última sección, que en el guardián entero no tiene marca de final, también vale", _m == [] and _s == 3, (_s, _u))
# …y una que, rota, MUERE sin decir FALLO: eso lo dice el guardián entero, no ella
pon(proy, **{"guardianes/verif_x.py": guardian('_g = {3: 1}[a.g(1)]\n' + TRES)})
olvida("cazadas")
di_que_se_caza_en("3. La segunda función", *[("x + 2", "x + 2%d" % i) for i in range(3)])
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("⚠️ una sección que muere sin su FALLO no ha cazado nada: lo dice el guardián entero", _m == [] and _s == 0 and "\tvale" in _u, (_s, _u))
_rot = "ESCAPADA (la rotura ya no estaba puesta)"
chk("⚠️ tras mirar la sección sin romper, la rotura vuelve a estar puesta", _rot not in _x and "3 de 3" in _x, _x)

# Una batería que rompe un GUARDIÁN o una pieza de la tanda (romper_tanda, romper_arnes): también, y aunque rompa `trozos.py`
pon(proy, **{"guardianes/verif_x.py": guardian('chk("trozos", "\\ndef main(" in open(os.path.join(os.path.dirname(__file__), "trozos.py"), encoding="utf-8").read())'),
             "guardianes/romper_uno.py": bateria(*['    ("trozos roto %d", "../guardianes/trozos.py", "\\ndef main(", "\\ndef mai%dn("),' % (i, i)
                                                   for i in range(3)])})
olvida("cazadas", "secciones")
_m, _n, _s, _x, _ar, _u, _ = tanda()
caras()
_m2, _n2, _s2, _x2, _ar2, _u2, _ = tanda()
chk("⚠️ las que rompen un guardián también, con el `trozos.py` BUENO aunque el roto sea él", _m == _m2 == [] and (_s, _s2) == (0, 3)
    and "3 de 3" in _x2, (_m, _m2, _s, _s2, _x2, _u2))

# Un guardián que prueba un fallo de Google a propósito, y lo dice en su registro: lo cazado se recuerda como lo de cualquiera
_429 = 'print("obras: APIError: [429] (simulado)", file=sys.stderr)\n' + TRES
pon(proy, **{"guardianes/verif_x.py": guardian(_429), "guardianes/romper_uno.py": bateria(*F, *G)})
olvida("cazadas", "secciones")
tanda()
_m, _n, _s, _x, _ar, _u, _ = tanda()
chk("⚠️ con un 429 simulado, lo cazado se recuerda (se repetía en cada tanda)", _m == [] and (_n, _s) == (1, 0) and "6 de 6" in _x, (_n, _s, _x))

print("\n6. Lo que queda en el disco")
pon(proy, **{"guardianes/verif_x.py": guardian().replace('print("1. Lo', 'import tempfile\n_t = os.path.join(tempfile.mkdtemp(prefix="resto_"), "x")\nopen(_t, "w").close()\nos.chmod(_t, 0o444)\nprint("1. Lo'),
             "guardianes/romper_uno.py": bateria(*F[:1])})
_antes = set(Path(tempfile.gettempdir()).glob("resto_*"))
_m, _n, _s, _x, _ar, _u, _limpio = tanda()
chk("⚠️ un guardián cortado no deja su carpeta en el temporal del PC, y la de la copia queda vacía (también lo de solo lectura)",
    _m == [] and set(Path(tempfile.gettempdir()).glob("resto_*")) == _antes and _limpio, (_m, _limpio))
_tv = tempfile.tempdir
tempfile.tempdir = str(_tmp / "temporal")
pon(_tmp / "temporal", **{"copex_tanda_muerta/pid": "999999", "copex_tanda_muerta/x": "1", "copex_tanda_viva/pid": str(os.getpid()),
                          "copex_tanda_ajena/x": "1", "otra_cosa/pid": "999999"})
os.chmod(_tmp / "temporal" / "copex_tanda_muerta" / "x", 0o444)      # v784 · como los objetos de git
T.barrer_restos()
tempfile.tempdir = _tv
chk("⚠️ barre lo de una tanda que ya no existe, y nada más (ni la que sigue viva ni lo que no es suyo)",
    sorted(p.name for p in (_tmp / "temporal").iterdir()) == ["copex_tanda_ajena", "copex_tanda_viva", "otra_cosa"],
    sorted(p.name for p in (_tmp / "temporal").iterdir()))


print("\n7. Lo que deja la suite")
pon(proy, **{"guardianes/run_suite.py": C.reescribe((AQUI / "run_suite.py").read_text(encoding="utf-8"), proy, AQUI.parent),
             "guardianes/verif_x.py": guardian(_429), "guardianes/verif_rojo.py": 'print("1. Mal todo")\nprint("  FALLO x")\nraise SystemExit(1)\n'})
(_tmp / "ts").mkdir()
_r = subprocess.run([sys.executable, str(proy / "guardianes" / "run_suite.py")], capture_output=True, text=True, encoding="utf-8",
                    errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8", "COPEX_VERDES": str(_tmp / "ts" / "verdes.json")}, timeout=100)
_ss = {p.name: p.read_text(encoding="utf-8") for p in (_tmp / "ts" / "salidas").glob("*")} if (_tmp / "ts" / "salidas").is_dir() else {}
chk("⚠️ lo que dijo cada guardián en verde, entero (y su registro); de uno en rojo, nada", sorted(_ss) == ["verif_x.py.err.txt", "verif_x.py.txt"]
    and "4. Se apoya" in _ss["verif_x.py.txt"] and "ok   h y f" in _ss["verif_x.py.txt"] and "APIError: [429]" in _ss["verif_x.py.err.txt"], (_ss, _r.stdout[-600:], _r.stderr[-300:]))

C.REPO, M.BASE_DATOS = _repo_real, _db_real
os.environ.update(_env_real)
C.borrar(_tmp)
print("")
print("=== %d comprobaciones · %d fallos ===" % (n_ok + len(fallos), len(fallos)))
if fallos:
    sys.exit(1)
print("TODO OK")
