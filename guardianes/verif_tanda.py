# -*- coding: utf-8 -*-
"""La tanda en copias y sin repetir lo ya probado (22/12/2026): `copias.py`, `memoria_roturas.py`, `tanda.py` y lo que
el arnés hace por ellas. «Si podemos aumentar la velocidad sin perder calidad, dale» (el usuario): esto vigila la
segunda mitad de la frase.

Lo que más daño haría, y en silencio:
  · dar por probada una rotura que había que repetir (cambió su función, una vecina o el guardián);
  · recordar un VERDE, o un rojo que era de la red: una escapada quedaría escondida;
  · probar el proyecto que no es, o romper el de verdad desde una copia;
  · desplegar un código que no es el que pasó la tanda.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import copias as C                                                 # noqa: E402
import memoria_roturas as M                                        # noqa: E402
import tanda as T                                                  # noqa: E402

n_ok, fallos = 0, []
_tmp = Path(tempfile.mkdtemp(prefix="verif_tanda_"))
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
    """Escribe en `raiz`, siempre dentro de `_tmp`: el proyecto de juguete y sus copias (verif_v573)."""
    assert _tmp in Path(raiz).parents or Path(tempfile.gettempdir()) in Path(raiz).parents, raiz
    for k, v in ficheros.items():
        p = Path(raiz) / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(v if isinstance(v, bytes) else v.encode("utf-8"))


def quita(raiz, rel):
    assert _tmp in Path(raiz).parents, raiz
    (Path(raiz) / rel).unlink(missing_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
print("1. La ruta del proyecto, cambiada en sus cuatro formas")
_V, _N = r"C:\Users\ana\Proy", r"D:\t\c1"
_casos = {'r"C:\\Users\\ana\\Proy\\survey_app"': 'r"D:\\t\\c1\\survey_app"',
          '"C:/Users/ana/Proy/survey_app"': '"D:/t/c1/survey_app"',
          '"C:\\\\Users\\\\ana\\\\Proy\\\\x"': '"D:\\\\t\\\\c1\\\\x"',
          'os.path.join("C:" + os.sep, "Users", "ana", "Proy", "survey_app")': 'os.path.join(r"D:\\t\\c1", "survey_app")',
          "os.path.join('C:' + os.sep, 'Users', 'ana', 'Proy')": 'os.path.join(r"D:\\t\\c1")',
          'r"c:\\users\\ana\\proy\\x"': 'r"D:\\t\\c1\\x"'}
for _de, _a in _casos.items():
    chk("%s" % _de[:64], C.reescribe(_de, _N, _V) == _a, C.reescribe(_de, _N, _V))
chk("otra carpeta que empieza igual no se toca", C.reescribe(r"C:\Users\ana\Proy_viejo\x", _N, _V) == r"C:\Users\ana\Proy_viejo\x")
_repo = C._formas(C.REPO)[1].split("\\")
_pat = M.re.compile(r"\W{1,12}".join(M.re.escape(x.rstrip(":")) for x in _repo) + r"(?![A-Za-z0-9_])", M.re.I)
_quedan = [p.name for p in sorted(AQUI.glob("*.py")) if not p.name.startswith("_")
           and _pat.search(C.reescribe(p.read_text(encoding="utf-8", errors="replace"), _N))]
_habia = sum(1 for p in AQUI.glob("romper_*.py") if _pat.search(p.read_text(encoding="utf-8", errors="replace")))
chk("⚠️ en ningún guardián ni batería queda la ruta del proyecto (la sonda ve %d baterías que la llevan)" % _habia,
    not _quedan and _habia > 200, _quedan[:8])

# ─────────────────────────────────────────────────────────────────────────────
print("\n2. El patrón y las copias")
APP_A = '''CONST = 3


def util(x):
    return x + 1


def f(x):
    y = util(x) * CONST
    if y < 0:
        return 0
    return y


def g(x):
    return f(x) + 10


def lejos(x):
    return x - 1
'''
APP_B = "from core import a\nfrom core.a import lejos as L\n\n\ndef util(x):\n    return a.g(x)\n\n\ndef otra(x):\n    return L(x)\n"
VERIF = '''import sys
sys.path.insert(0, r"%(raiz)s\\survey_app")
from core import a
malo = []
for q, c in (("cero", a.f(-9) == 0), ("suma", a.f(1) == 6), ("g", a.g(1) == 16)):
    print("  ok   " + q if c else "  FALLO " + q)
    malo += [] if c else [q]
sys.exit(1 if malo else 0)
'''
BATERIA = '''"""Una batería de juguete."""
__import__("bateria_segura").proteger(__name__, __file__)
import io, os, subprocess, sys
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"%(raiz)s\\survey_app"
ROTURAS = [
%(roturas)s
]
def corre():
    return subprocess.run([sys.executable, os.path.join(AQUI, "verif_x.py")], cwd=RAIZ, capture_output=True).returncode == 0
if not corre():
    print("YA esta rojo"); sys.exit(1)
malas = 0
for desc, rel, viejo, nuevo in ROTURAS:
    p = os.path.join(RAIZ, rel); bak = io.open(p, encoding="utf-8", newline="").read()
    assert bak.count(viejo) == 1, desc
    io.open(p, "w", encoding="utf-8", newline="").write(bak.replace(viejo, nuevo))
    os.utime(p, (1e9, 1e9))          # todas en el mismo segundo
    v = corre()
    io.open(p, "w", encoding="utf-8", newline="").write(bak)
    malas += v
    print(("ESCAPADA " if v else "CAZADA ") + desc)
%(cola)s
print("=== %%d de %%d ===" %% (len(ROTURAS) - malas, len(ROTURAS)))
sys.exit(1 if malas else 0)
'''
R_F = '    ("f sin su suelo", "core/a.py", "    if y < 0:\\n", "    if False:\\n"),'
R_G = '    ("g suma otra cosa", "core/a.py", "f(x) + 10", "f(x) + 11"),'
R_ESC = '    ("no la ve nadie", "core/a.py", "return x - 1", "return x - 2"),'


def bateria(raiz, *roturas, cola=""):
    return BATERIA % {"raiz": raiz, "roturas": "\n".join(roturas), "cola": cola}


proy = _tmp / "proy"
pon(proy, **{"survey_app/core/__init__.py": "", "survey_app/core/a.py": APP_A, "survey_app/core/b.py": APP_B,
             "survey_app/requirements.txt": "x==1\n", "survey_app/VERSION": "v1", "NOTAS.md": "hola",
             "survey_app/.streamlit/secrets.toml": 'CLAVE = "de mentira"\n', "guardianes/_resto.py": "x = 1\n",
             "guardianes/verif_x.py": VERIF % {"raiz": proy}, "guardianes/romper_uno.py": bateria(proy, R_F, R_G)})
for _f in ("bateria_segura.py", "copias.py", "memoria_roturas.py", "trozos.py", "anclas_lectura.py", "check_anclas_roturas.py"):
    shutil.copy2(AQUI / _f, proy / "guardianes" / _f)
shutil.copytree(AQUI / "arnes", proy / "guardianes" / "arnes", ignore=shutil.ignore_patterns("__pycache__"))
_repo_real, _db_real = C.REPO, M.BASE_DATOS
C.REPO, M.BASE_DATOS = proy, str(_tmp / "memoria.db")
_pat_d, _c1 = _tmp / "t/patron", _tmp / "t/c1"
C.patron(_pat_d)
_lista = C.sacar(_pat_d, _c1)
chk("lleva la app, los guardianes, los documentos y los secretos (enlazados)",
    {"survey_app/core/a.py", "guardianes/verif_x.py", "NOTAS.md", "survey_app/.streamlit/secrets.toml"} <= set(_lista))
chk("…y no los restos de las baterías («_*.py»)", "guardianes/_resto.py" not in _lista)
chk("los guardianes de la copia apuntan a ELLA", str(_c1) in (_c1 / "guardianes/verif_x.py").read_text(encoding="utf-8")
    and str(proy) not in (_c1 / "guardianes/verif_x.py").read_text(encoding="utf-8"))
chk("recién sacada, nada tocado", C.tocados(_pat_d, _c1, _lista) == {}, C.tocados(_pat_d, _c1, _lista))
quita(_c1, "NOTAS.md")
pon(_c1, **{"survey_app/core/a.py": APP_A.replace("+ 10", "+ 12"), "survey_app/core/b.py": APP_B.replace("\n", "\r\n"),
            "survey_app/core/nuevo.py": "x = 1\n", "guardianes/_bak.py": "x = 1\n"})
_t = C.tocados(_pat_d, _c1, _lista)
chk("⚠️ ve lo cambiado, lo borrado y lo nuevo (y no las «_»)",
    _t == {"survey_app/core/a.py": "cambiado", "survey_app/core/b.py": "cambiado", "NOTAS.md": "falta",
           "survey_app/core/nuevo.py": "nuevo"}, _t)
chk("distingue lo que solo cambió de finales de línea", C.solo_saltos(_pat_d, _c1, "survey_app/core/b.py")
    and not C.solo_saltos(_pat_d, _c1, "survey_app/core/a.py"))
C.restaurar(_pat_d, _c1, _lista, _t)
chk("⚠️ restaurada, vuelve a ser el patrón", C.tocados(_pat_d, _c1, _lista) == {}
    and (_c1 / "survey_app/core/a.py").read_bytes() == APP_A.encode() and not (_c1 / "survey_app/core/nuevo.py").exists())
pon(_c1, **{"survey_app/core/a.py": APP_A})
chk("reescribir lo mismo es solo la fecha", C.tocados(_pat_d, _c1, _lista) in ({"survey_app/core/a.py": "fecha"}, {}))

_ar = C.arbol(proy)
chk("la huella de lo probado es la misma en el patrón", C.arbol(_pat_d) == _ar)
pon(proy, **{"survey_app/VERSION": "v2", "NOTAS.md": "otra", "survey_app/core/a.py": APP_A.replace("\n", "\r\n")})
chk("ni la versión, ni un documento, ni los finales de línea la cambian", C.arbol(proy) == _ar)
pon(proy, **{"survey_app/requirements.txt": "x==2\n", "survey_app/core/a.py": APP_A})
chk("⚠️ una librería, sí", C.arbol(proy) != _ar)
pon(proy, **{"survey_app/requirements.txt": "x==1\n", "survey_app/core/a.py": APP_A + "\n\nz = 1\n"})
chk("⚠️ una línea de código, sí, y se dice qué fichero", C.arbol(proy) != _ar
    and C.diferencia_con(proy, _pat_d) == ["survey_app/core/a.py"], C.diferencia_con(proy, _pat_d))
pon(proy, **{"survey_app/core/a.py": APP_A})

# ─────────────────────────────────────────────────────────────────────────────
print("\n3. Cuándo una rotura es LA MISMA")


def ctx(a=APP_A, b=APP_B, viejo="    if y < 0:\n", nuevo="    if False:\n", rel="survey_app/core/a.py"):
    d = Path(tempfile.mkdtemp(dir=_tmp))
    pon(d, **{"survey_app/core/a.py": a, "survey_app/core/b.py": b})
    t = {"survey_app/core/a.py": a, "survey_app/core/b.py": b}[rel]
    assert t.count(viejo) == 1
    return M.contexto(M.indice(d), rel, M.tramos(t, t.replace(viejo, nuevo)))


_c0 = ctx()
chk("con todo igual, la misma", _c0 and ctx() == _c0)
chk("cambiar una función LEJANA no la toca (si no, no se ahorraría nada)", ctx(a=APP_A.replace("x - 1", "x - 5")) == _c0)
chk("…ni moverla de sitio en el fichero", ctx(a="# otra línea\n\n" + APP_A) == _c0)
chk("⚠️ cambia su función, en otra línea → otra", ctx(a=APP_A.replace("    return y\n", "    return y or 0\n")) != _c0)
chk("⚠️ cambia una a la que LLAMA → otra (romper_v753, v762: el NaN ya lo paraba `num`)",
    ctx(a=APP_A.replace("x + 1", "x + 1.0")) != _c0)
chk("⚠️ cambia una que la LLAMA → otra", ctx(a=APP_A.replace("f(x) + 10", "max(f(x), 0) + 10")) != _c0)
chk("⚠️ cambia la constante que usa → otra", ctx(a=APP_A.replace("CONST = 3", "CONST = 3.0")) != _c0)
chk("⚠️ otra rotura en la misma función → otra", ctx(nuevo="    if y < -1:\n") != _c0)
_g0 = ctx(viejo="f(x) + 10", nuevo="f(x) + 11")
chk("⚠️ quien la usa desde OTRO módulo cuenta", ctx(viejo="f(x) + 10", nuevo="f(x) + 11", b=APP_B.replace("a.g(x)", "a.g(x) + 0")) != _g0)
chk("…y una que solo se llama igual en otro módulo, no",
    ctx(b=APP_B.replace("return L(x)", "return L(x) + 0")) == _c0)
_l0 = ctx(viejo="x - 1", nuevo="x - 2")
chk("⚠️ importada con otro nombre (`import lejos as L`), también", ctx(viejo="x - 1", nuevo="x - 2", b=APP_B.replace("return L(x)", "return L(x) + 0")) != _l0)
_k0 = ctx(viejo="CONST = 3", nuevo="CONST = 4")
chk("⚠️ una rotura FUERA de una función depende de quien usa eso", _k0 and _k0 != ctx(
    viejo="CONST = 3", nuevo="CONST = 4", a=APP_A.replace("    return y\n", "    return y or 0\n")))
chk("si no se sabe situar (entre dos funciones), no se recuerda: se corre",
    ctx(viejo="\n\n\ndef lejos", nuevo="\n\nzz = 1\n\ndef lejos") is None)
_gd = Path(tempfile.mkdtemp(dir=_tmp))
pon(_gd, **{"verif_y.py": "import ayuda\nfrom otra import z\nprint(1)\n", "ayuda.py": "import nieta\n", "nieta.py": "a = 1\n",
            "otra.py": "z = 1\n", "lanzada.py": "b = 1\n", "verif_w.py": 'x = "lanzada.py"\n', "suelta.py": "c = 1\n"})
_h = M.huella_guardian(_gd, "verif_y.py")
for _m in ("verif_y.py", "ayuda.py", "nieta.py", "otra.py"):
    _t = (_gd / _m).read_text()
    (_gd / _m).write_text(_t + "# x\n")
    chk("⚠️ cambia %s → el guardián es otro" % _m, M.huella_guardian(_gd, "verif_y.py") != _h)
    (_gd / _m).write_text(_t)
(_gd / "suelta.py").write_text("c = 2\n")
chk("…y un módulo que no usa, no", M.huella_guardian(_gd, "verif_y.py") == _h)
_h = M.huella_guardian(_gd, "verif_w.py")
(_gd / "lanzada.py").write_text("b = 2\n")
chk("⚠️ uno que lanza o lee como fichero cuenta", M.huella_guardian(_gd, "verif_w.py") != _h)

# ─────────────────────────────────────────────────────────────────────────────
print("\n4. Qué se recuerda")
_F = "  ok  uno\n  FALLO dos\n   detalle\n"
chk("un rojo con su FALLO", M.recordable(1, _F))
chk("…o muerto por una excepción", M.recordable(1, "", "Traceback (most recent call last):\nKeyError: 'x'\n"))
chk("⚠️ un VERDE, nunca (una escapada, la base, el control)", not M.recordable(0, _F))
chk("⚠️ «sin datos» (2) no es un rojo", not M.recordable(2, _F))
chk("un rojo mudo, tampoco: no se sabe de qué", not M.recordable(1, "nada", ""))
for _x in ("APIError: [429]", "ConnectionError: x", "PermissionError: [Errno 13]", "No secrets found", "[WinError 32]", "[Errno 22]"):
    chk("⚠️ un rojo de la red o de Windows, no: %s" % _x, not M.recordable(1, "  FALLO x\n   %s\n" % _x)
        and not M.recordable(1, _F, "Traceback\n" + _x))
_SIM = "2026-12-24 07:36:45.120 obras: APIError: [429] (simulado)\n"
_V = M.ajenas(_SIM)
chk("⚠️ el 429 que el guardián prueba a propósito (también lo dice en verde), sí", _V and M.recordable(1, _F, _SIM.replace(".120", ".880"), _V)
    and not M.recordable(1, _F, _SIM))
chk("⚠️ …y uno de más, u otro distinto, no", not M.recordable(1, _F, _SIM * 2, _V)
    and not M.recordable(1, _F, _SIM + "clock: APIError: [429] Quota exceeded\n", _V))
chk("la hora del registro (…:45.429) no es un 429", M.recordable(1, _F, "2026-12-24 07:36:45.429 missing ScriptRunContext\n"))
chk("…pero nombrar el 429 en una línea buena no estorba", M.recordable(1, "  ok   un 429 no se guarda\n" + _F))
_db = str(_tmp / "suelta.db")
_k = M.clave("g", ["c"], True)
chk("sin memoria, no hay nada", M.recordada(_db, _k) is None)
M.recordar(_db, _k, 0, _F, "", "b", "g", True)
chk("⚠️ y pedirle que guarde un verde no lo guarda", M.recordada(_db, _k) is None)
M.recordar(_db, _k, 1, "  ok " + "x" * 20000 + "\n" + _F, "", "b", "g", True)
_r = M.recordada(_db, _k)
chk("guarda el código y su FALLO aunque la salida sea larga", _r and _r[0] == 1 and "FALLO dos" in _r[1], _r and len(_r[1]))
chk("con corte y sin corte son dos cosas", M.recordada(_db, M.clave("g", ["c"], False)) is None)
M.olvidar(_db, _k)
chk("se puede olvidar", M.recordada(_db, _k) is None)

# ─────────────────────────────────────────────────────────────────────────────
print("\n5. Una tanda de verdad, en miniatura")
_sal = _tmp / "sal"
_sal.mkdir()
# (sin lo que traiga la consola: con PYTHONDONTWRITEBYTECODE ya puesto, quitarlo de `tanda.py` no se notaría)
_env_real = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("COPEX_") or k == "PYTHONDONTWRITEBYTECODE"}


class Mudo(io.StringIO):
    pass


def tanda(lista=None, nuevas=(), leer=True, copias=2, verdes=None):
    """(malas, {batería: (corridas, ya)}, lo que dice)"""
    t = T.Taller(copias)
    if verdes is not None:
        pon(t.raiz, **{"verdes.json": json.dumps(verdes)})
    f, cuenta, antes = t.firmas(), {}, C.arbol(proy)

    def apunta(b, mal, txt, seg, n, y):
        cuenta[b] = (n, y)
        if not mal:
            M.anotar_pasada(M.BASE_DATOS, b, f[b][0], seg, n, y)
    _so, sys.stdout = sys.stdout, Mudo()
    try:
        m = T.baterias(t, lista or sorted(f), set(nuevas), _sal, leer, apunta)
        dice = sys.stdout.getvalue()
    finally:
        sys.stdout = _so
    igual = C.arbol(proy) == antes
    shutil.rmtree(t.raiz, ignore_errors=True)
    return m, cuenta, dice, f, igual


_ta = T.Taller(1)
_pyc = _ta.copias[0] / "survey_app/core/__pycache__/a.cpython-312.pyc"
_st = os.stat(_ta.copias[0] / "survey_app/core/a.py")
chk("la copia trae la app ya compilada, y vale (misma fecha y tamaño)", _pyc.is_file() and _pyc.read_bytes()[8:16]
    == (int(_st.st_mtime) & 0xFFFFFFFF).to_bytes(4, "little") + _st.st_size.to_bytes(4, "little"))
shutil.rmtree(_ta.raiz, ignore_errors=True)
_m, _q, _d, _f1, _ig = tanda()
chk("la primera vez corre todo: la base y las dos roturas", _m == [] and _q == {"romper_uno": (3, 0)}, (_m, _q, _d))
_m, _q, _d, _f2, _ig = tanda()
chk("⚠️ la segunda, ninguna rotura: solo la base", _m == [] and _q == {"romper_uno": (1, 2)}, (_m, _q, _d))
chk("…y su firma es la misma: la tanda ni la lanzaría", _f1 == _f2 and _f1["romper_uno"][0] in M.pasadas(M.BASE_DATOS)["romper_uno"])
M.anotar_pasada(M.BASE_DATOS, "romper_uno", "la de otro código", 1, 1, 0)
chk("⚠️ v790 · la pasada de noche, con el código desplegado, no borra la del nuevo",
    M.pasadas(M.BASE_DATOS)["romper_uno"] == {_f1["romper_uno"][0], "la de otro código"}, M.pasadas(M.BASE_DATOS))
# Una que rompe un GUARDIÁN: en la copia lleva escrita la ruta de esa copia, otra en cada tanda
_rg = bateria(proy, '    ("un guardián", "../guardianes/verif_x.py", "a.f(1) == 6", "a.f(1) == 7"),')
pon(proy, **{"guardianes/romper_guardian.py": _rg})
_fg = [tanda(["romper_guardian"])[3]["romper_guardian"][0] for _ in (1, 2)]
chk("⚠️ v790 · la que rompe un guardián no sale «cambiada» en cada tanda (romper_arnes, 27 min)", _fg[0] == _fg[1])
pon(proy, **{"guardianes/verif_x.py": (VERIF % {"raiz": proy}) + "# otra\n"})
chk("⚠️ …y si cambia ese guardián, sí", tanda(["romper_guardian"])[3]["romper_guardian"][0] != _fg[0])
quita(proy, "guardianes/romper_guardian.py")
pon(proy, **{"guardianes/verif_x.py": VERIF % {"raiz": proy}})
_ta = T.Taller(1)
_dbc = subprocess.run([sys.executable, "-c", "import memoria_roturas as M; print(M.BASE_DATOS)"], cwd=str(_ta.copias[0] / "guardianes"),
                      capture_output=True, text=True).stdout.strip()
C.borrar(_ta.raiz)
chk("⚠️ v790 · dentro de una copia, la memoria por defecto es de la copia: una prueba que se equivoque no vacía la de verdad",
    Path(_dbc).parent == _ta.raiz and _dbc != _db_real, _dbc)
_m, _q, _d, _, _ = tanda(verdes=["verif_x"])
chk("la base, si la suite de ESTA tanda ya lo vio verde, tampoco", _q == {"romper_uno": (0, 2)}, (_q, _d))
_m, _q, _d, _, _ = tanda(leer=False)
chk("⚠️ `--completa` y la noche corren todo de verdad", _q == {"romper_uno": (3, 0)}, (_q, _d))
pon(proy, **{"survey_app/core/a.py": APP_A.replace("f(x) + 10", "10 + f(x)").replace("x - 1", "x - 1.0"),
             "guardianes/romper_uno.py": bateria(proy, R_F, R_G.replace("f(x) + 10", "10 + f(x)").replace("f(x) + 11", "11 + f(x)"))})
_m, _q, _d, _f3, _ = tanda()
chk("⚠️ cambia `g`: se repiten la suya y la de `f`, a la que llama", _m == [] and _q == {"romper_uno": (3, 0)}, (_q, _d))
chk("…y la firma es otra: la tanda la lanza", _f3["romper_uno"][0] != _f1["romper_uno"][0])
pon(proy, **{"survey_app/core/a.py": APP_A.replace("f(x) + 10", "10 + f(x)").replace("x - 1", "x - 3")})
_m, _q, _d, _f4, _ = tanda()
chk("cambia solo lo LEJANO: ninguna, y la misma firma", _q == {"romper_uno": (1, 2)} and _f4 == _f3, (_q, _d))
pon(proy, **{"survey_app/core/a.py": APP_A.replace("f(x) + 10", "10 + f(x)").replace("x - 1", "x - 3").replace("x + 1", "1 + x")})
_m, _q, _d, _f4b, _ = tanda()
chk("⚠️ cambia una a la que `f` llama, y la batería no: la de `f` se repite, la de `g` no; y otra firma",
    _q == {"romper_uno": (2, 1)} and _f4b["romper_uno"][0] != _f4["romper_uno"][0], (_q, _d))
pon(proy, **{"guardianes/verif_x.py": (VERIF % {"raiz": proy}) + "# otra versión\n"})
_m, _q, _d, _f5, _ = tanda()
chk("⚠️ cambia el GUARDIÁN: todas, y otra firma", _q == {"romper_uno": (3, 0)} and _f5["romper_uno"][0] != _f4b["romper_uno"][0], (_q, _d))

pon(proy, **{"survey_app/core/a.py": APP_A, "guardianes/romper_uno.py": bateria(proy, R_F, R_G, R_ESC)})
for _i in (1, 2):
    _m, _q, _d, _, _ = tanda()
    chk("⚠️ una ESCAPADA sale en rojo%s y no se recuerda" % (" también la segunda vez" if _i == 2 else ""),
        _m == ["romper_uno"] and _q["romper_uno"] == ((4, 0) if _i == 1 else (2, 2)) and "MAL" in _d, (_m, _q, _d))
_txt = (_sal / "romper_uno.txt").read_text(encoding="utf-8")
chk("⚠️ …la escapada es ESA (dos roturas del mismo tamaño en el mismo segundo: el .pyc de la otra no vale)",
    "ESCAPADA no la ve nadie" in _txt and "CAZADA g suma otra cosa" in _txt, _txt)
# Se cazó un día y ya no: al correr de verdad, se olvida
_ke = [l.split("\t")[3] for l in (_sal / "romper_uno.usos").read_text(encoding="utf-8").splitlines() if "\t0\t" in l and l.split("\t")[3]]
M.recordar(M.BASE_DATOS, _ke[0], 1, _F, "", "b", "g", True)
_m, _q, _d, _, _ = tanda()
chk("(la sonda vale: recordada, la daría por cazada)", _m == [] and _q == {"romper_uno": (1, 3)}, (_m, _q))
_m, _q, _d, _, _ = tanda(leer=False)
_m2, _q2, _d, _, _ = tanda()
chk("⚠️ lo que se cazaba y ya no, se olvida en cuanto corre de verdad", _m == _m2 == ["romper_uno"] and _q2 == {"romper_uno": (2, 2)}, (_m, _m2, _q2))

pon(proy, **{"guardianes/romper_uno.py": bateria(proy, R_F, cola='io.open(os.path.join(RAIZ, "core/a.py"), "a").write("# rota\\n")'),
             "guardianes/romper_dos.py": bateria(proy, R_G)})
_m, _q, _d, _, _ig = tanda(["romper_uno", "romper_dos"], copias=1)       # la que rompe, la PRIMERA
chk("⚠️ una que deja su copia tocada sale en rojo y se dice", _m == ["romper_uno"] and "DEJÓ TOCADO EL CÓDIGO" in _d, (_m, _d))
chk("⚠️ …la copia se restaura: la siguiente, en la misma copia, sale bien", "ok    romper_dos" in _d, _d)
chk("⚠️ …y el proyecto real no se entera", _ig and (proy / "survey_app/core/a.py").read_bytes() == APP_A.encode())
pon(proy, **{"guardianes/romper_uno.py": bateria(proy, R_F, cola='try:\n    io.open(REAL, "a").write("# rota\\n")\nexcept OSError as e:\n    print(e)')
             .replace("RAIZ = ", 'REAL = "\\\\".join(%r)\nRAIZ = ' % (str(proy / "survey_app/core/a.py").split("\\"),))})
_m, _q, _d, _, _ig = tanda(["romper_uno"], copias=1)
chk("⚠️ una que quiere romper el proyecto REAL no puede, y sale en rojo", _ig and _m == ["romper_uno"]
    and "quiso entrar en el proyecto real" in _d, (_m, _d, _ig))
pon(proy, **{"guardianes/romper_uno.py": bateria(proy, R_F, R_G), "guardianes/verif_x.py": VERIF % {"raiz": proy}})
_lento = bateria(proy, R_F, cola="import time; print('INI', time.time()); time.sleep(3); print('FIN', time.time())")
pon(proy, **{"guardianes/romper_dos.py": _lento, "guardianes/romper_tres.py": _lento})
_m, _q, _d, _, _ = tanda(["romper_dos", "romper_tres"], copias=2)
_h2 = [[float(x) for x in M.re.findall(r"(?:INI|FIN) ([\d.]+)", (_sal / ("romper_%s.txt" % b)).read_text(encoding="utf-8"))]
       for b in ("dos", "tres")]
chk("dos copias = dos a la vez", _m == [] and all(len(x) == 2 for x in _h2)
    and max(x[0] for x in _h2) < min(x[1] for x in _h2), (_h2, _d))
tanda(["romper_uno"])
_m, _q, _d, _, _ = tanda(["romper_uno"], nuevas=["romper_uno"])
chk("⚠️ una batería NUEVA no se conforma con lo cazado con corte", _q == {"romper_uno": (3, 0)}, _q)
_m, _q, _d, _, _ = tanda(["romper_uno"], nuevas=["romper_uno"])
chk("…pero sí con lo suyo, ya cazado entero", _q == {"romper_uno": (1, 2)}, _q)
quita(proy, "guardianes/romper_dos.py")
quita(proy, "guardianes/romper_tres.py")

# ─────────────────────────────────────────────────────────────────────────────
print("\n6. La pasada de noche")
_git = lambda *a: subprocess.run(["git", *a], cwd=str(proy), capture_output=True, text=True, encoding="utf-8", errors="replace")  # noqa: E731
pon(proy, **{".gitignore": "secrets.toml\n__pycache__/\n_*.py\n", "guardianes/romper_dos.py": bateria(proy, R_F, R_ESC)})
_git("init", "-q")
_git("add", "-A")
_git("-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "uno")
pon(proy, **{"survey_app/core/a.py": "esto no es python (\n"})                # a medio escribir: la noche no lo mira


def noche(minutos=5, copias=2):
    _so, sys.stdout = sys.stdout, Mudo()
    try:
        return T.noche(minutos, copias, _sal), sys.stdout.getvalue()
    finally:
        sys.stdout = _so


_c, _d = noche()
chk("⚠️ prueba lo DESPLEGADO, no lo que está a medias", _c == 1 and "ok    romper_uno" in _d, _d)
chk("⚠️ todo de verdad, sin mirar la memoria", "(3 corridas, 0 ya probadas)" in _d, _d)
_n = T._noche_dice()
chk("⚠️ la escapada se dice al empezar la tanda siguiente, con cuál", "EN ROJO: romper_dos (ESCAPADA no la ve nadie)" in _n, _n)
M.anotar_completa(M.BASE_DATOS, "romper_dos", "de otro código", True, "no la ve nadie")
M.anotar_completa(M.BASE_DATOS, "romper_uno", "de otro código", False)
_cc = M._con(M.BASE_DATOS)
with _cc:
    _cc.execute("update completas set fecha='2026-01-01 00:00:00' where bateria='romper_uno'")
_cc.close()
_c, _d = noche(copias=1)
chk("⚠️ v790 · la que salió mal va la PRIMERA: la noche no llega a todas, y su aviso se quedaba puesto días",
    0 < _d.find("romper_dos") < _d.find("romper_uno"), _d)
_c, _d = noche()
chk("con el mismo código, solo se repite lo que salió mal", "Noche · 1 de 2" in _d and "romper_uno" not in _d.split("·", 1)[1], _d)
_git("rm", "-q", "--cached", "guardianes/romper_dos.py")
_git("-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "dos")
_c, _d = noche(0)
chk("pasada la hora no empieza ninguna", _c == 0 and "corridas" not in _d, (_c, _d))
pon(proy, **{"survey_app/core/a.py": APP_A})

# ─────────────────────────────────────────────────────────────────────────────
print("\n6b. `tanda.py` entero, de principio a fin")
_ba_real = T.BA.REPO
T.BA.REPO = proy
SUITE = '''import json, os, sys
print("=== 1 verde · %d rojo ===")
if not %d:
    open(os.environ["COPEX_VERDES"], "w").write(json.dumps(["verif_x"]))
sys.exit(%d)
'''
pon(proy, **{"guardianes/run_suite.py": SUITE % (1, 1, 1), "guardianes/check_anclas_roturas.py": 'print("2 vivas")\n',
             "guardianes/romper_uno.py": bateria(proy, R_F, R_G)})
quita(proy, "guardianes/romper_dos.py")
M.BASE_DATOS = str(_tmp / "memoria2.db")


def entera(*args):
    """(código, lo que dice, ¿se puede desplegar?)"""
    _so, sys.stdout = sys.stdout, open(_tmp / "entera.txt", "w", encoding="utf-8")
    try:
        c = T.main(["--copias=2", "--salida=%s" % _sal, *args])
        ok = T.comprobar() == 0
    finally:
        sys.stdout.close()
        sys.stdout = _so
    return c, (_tmp / "entera.txt").read_text(encoding="utf-8"), ok


_c, _d, _ok = entera()
chk("⚠️ con la suite en rojo no se corre ninguna batería, y no se despliega", _c == 1 and "2. Baterías" not in _d and not _ok, _d)
pon(proy, **{"guardianes/run_suite.py": SUITE % (0, 0, 0)})
_c, _d, _ok = entera("--sin=romper_uno")
chk("⚠️ dejando una fuera, no se despliega", _c == 0 and "Baterías: 0 de 1" in _d and not _ok, _d)
_c, _d, _ok = entera()
chk("en verde: corre, y ya se puede desplegar", _c == 0 and "Baterías: 1 de 1" in _d and "(2 corridas, 0 ya probadas)" in _d and _ok, _d)
_c, _d, _ok = entera()
chk("⚠️ sin cambiar nada, la suite sí y ninguna batería", _c == 0 and "1. Suite" in _d and "Baterías: 0 de 1" in _d and _ok, _d)
pon(proy, **{"survey_app/core/a.py": APP_A.replace("x + 1", "1 + x")})
_c, _d, _ok = entera()
chk("⚠️ con un cambio en lo que la rodea, la batería sale sola", _c == 0 and "Baterías: 1 de 1" in _d and _ok, _d)
pon(proy, **{"guardianes/romper_uno.py": bateria(proy, R_F, R_G, R_ESC)})
_c, _d, _ok = entera()
_c2, _d2, _ok2 = entera()
chk("⚠️ con una escapada, rojo y no se despliega; y la siguiente tanda la vuelve a correr",
    _c == _c2 == 1 and not _ok and not _ok2 and "Baterías: 1 de 1" in _d2 and "EN ROJO: romper_uno" in _d2, _d2)
pon(proy, **{"guardianes/romper_uno.py": bateria(proy, R_F, R_G, cola='import time; time.sleep(3)')})
_hilo = T.threading.Timer(1.5, lambda: pon(proy, **{"survey_app/core/a.py": APP_A.replace("x + 1", "x + 1 + 0")}))
_viejo = T.C.sacar


def _sacar(*a):
    r = _viejo(*a)
    if not _hilo.is_alive() and not _hilo.finished.is_set():
        _hilo.start()
    return r


T.C.sacar = _sacar
try:
    _c, _d, _ok = entera()
finally:
    T.C.sacar = _viejo
    _hilo.join()
chk("⚠️ si el código cambia mientras corre, lo dice con el fichero, y no se despliega",
    "El código ha cambiado desde que empezó" in _d and "a.py" in _d and not _ok, _d)
pon(proy, **{"survey_app/core/a.py": APP_A})

print("\n6c. La suite corta (v790)")
_ST = SUITE % (0, 0, 0) + ""
_ST = _ST.replace("sys.exit(", 'print("=== argv", sys.argv[1:])\nopen(os.path.join(os.path.dirname(os.environ["COPEX_VERDES"]), "leidos.json"), "w").write('
                  'json.dumps({"verif_x": ["guardianes/verif_x.py"], "verif_lee": ["notas.md"], "verif_mira": ["guardianes/"], "verif_nada": [], "check_anclas_roturas": []}))\nsys.exit(')
_n0 = {"guardianes/%s.py" % x: "import sys\nsys.exit(0)\n" for x in ("verif_lee", "verif_mira", "verif_nada")}
pon(proy, **{"guardianes/run_suite.py": _ST, "guardianes/romper_uno.py": bateria(proy, R_F, R_G), "NOTAS.md": "uno", **_n0})


def suite_de(*args):
    """(los guardianes que corrió la suite —None = todos—, lo que dice, ¿se puede desplegar?)"""
    c, d, ok = entera(*args)
    a = M.re.search(r"=== argv (\[.*\])", d)
    s = [x[7:].split(",") for x in __import__("ast").literal_eval(a.group(1))] if a else None
    return (s[0] if s else None), d, ok and c == 0


_TODAS = ["check_anclas_roturas"]
_s, _d, _ok = suite_de()
chk("⚠️ sin una suite entera de antes, entera", _s is None and "1. Suite (" in _d and _ok, _d)
_s, _d, _ok = suite_de()
chk("sin cambiar nada, solo las generales, y se puede desplegar", _s == _TODAS and "1. Suite CORTA (" in _d and "la app es la misma" in _d and _ok, _d)
pon(proy, **{"NOTAS.md": "dos", "guardianes/verif_x.py": (VERIF % {"raiz": proy}) + "# otra\n"})
_s, _d, _ok = suite_de()
chk("⚠️ cambian una prueba y un documento: esa, las que leen el documento y las generales", _s == _TODAS + ["verif_lee", "verif_x"] and _ok
    and "NOTAS.md, verif_x.py" in _d, (_s, _d))
_s, _d, _ok = suite_de()
chk("⚠️ se compara siempre con la ENTERA: dos cortas seguidas no se fían una de otra", _s == _TODAS + ["verif_lee", "verif_x"], (_s, _d))
_s, _d, _ok = suite_de("--suite-entera")
chk("se puede pedir entera", _s is None and "1. Suite (" in _d, _d)
_dia, _fi, _le = M.ultima_suite(M.BASE_DATOS)


def elige(**k):
    """La decisión, sin correr nada: las guardianes que irían (None = entera) con el proyecto de juguete tal como está."""
    return T.suite_corta(proy, k.get("antes", _fi), C.fichas(proy), k.get("leidos", _le))[0]


chk("(la sonda decide lo mismo que la tanda)", elige() == set(_TODAS), elige())
pon(proy, **{"guardianes/verif_nueva.py": "import sys\nsys.exit(0)\n"})
chk("⚠️ una prueba NUEVA: ella, y las que recorren la carpeta", elige() == {*_TODAS, "verif_mira", "verif_nueva"}, elige())
quita(proy, "guardianes/verif_nueva.py")
pon(proy, **{"guardianes/verif_nada.py": "import sys  # como la de verif_nueva\nsys.exit(0)\n"})
_fn = C.fichas(proy)                     # la que la nombra ya estaba así en la entera: no ha cambiado ella
pon(proy, **{"guardianes/verif_nueva.py": "import sys\nsys.exit(0)\n"})
chk("…y la que la nombra", elige(antes=_fn) == {*_TODAS, "verif_mira", "verif_nada", "verif_nueva"}, elige(antes=_fn))
quita(proy, "guardianes/verif_nueva.py")
quita(proy, "guardianes/verif_mira.py")
chk("⚠️ y si desaparece una, las que recorren la carpeta", elige(leidos={**_le, "verif_lee": ["guardianes/"]}) == {*_TODAS, "verif_lee", "verif_nada"},
    elige(leidos={**_le, "verif_lee": ["guardianes/"]}))
pon(proy, **_n0)
for _q, _c2 in (("la app", {"survey_app/core/a.py": APP_A.replace("x + 1", "1 + x")}), ("el arnés", {"guardianes/arnes/otro.py": "x = 1\n"}),
                ("una pieza que comparten varias", {"guardianes/copias.py": (proy / "guardianes/copias.py").read_text(encoding="utf-8") + "# x\n"}),
                ("una librería", {"survey_app/requirements.txt": "x==3\n"}), ("un programa suelto", {"suelto.py": "x = 1\n"}),
                ("los secretos", {"survey_app/.streamlit/secrets.toml": 'CLAVE = "otra"\n'})):
    _viejo = {r: (proy / r).read_bytes() if (proy / r).is_file() else None for r in _c2}
    pon(proy, **_c2)
    chk("⚠️ cambia %s: la suite ENTERA" % _q, elige() is None, elige())
    for _r, _b in _viejo.items():
        quita(proy, _r) if _b is None else pon(proy, **{_r: _b})
_fi = C.fichas(proy)
chk("⚠️ …o si las librerías instaladas son otras", elige(antes={**_fi, "(librerías)": "otras"}) is None and elige() == set(_TODAS))
from importlib import metadata as _md                              # noqa: E402

_dv = _md.distributions
_md.distributions = lambda: list(_dv())[1:]
_fsin = C.fichas(proy)
_md.distributions = _dv
chk("⚠️ …y se sabe cuáles son: con una de menos, otra huella", _fsin["(librerías)"] != _fi["(librerías)"] and {**_fsin, "(librerías)": 0} == {**_fi, "(librerías)": 0})
chk("⚠️ …o si no se sabe qué lee cada una", elige(leidos={}) is None)
chk("⚠️ …o si se pide `--completa`", "antes if vale and not entera and not completa else {}" in (AQUI / "tanda.py").read_text(encoding="utf-8"))
suite_de("--suite-entera")
_s0, _d, _ok = suite_de()
_cc = M._con(M.BASE_DATOS)
with _cc:
    _cc.execute("update suites set fecha='2026-01-01 00:00:00'")
_cc.close()
_s, _d, _ok = suite_de()
chk("⚠️ …o si la última entera es de hace más de una semana", _s0 == _TODAS and _s is None, (_s0, _s, _d))
pon(proy, **{"guardianes/run_suite.py": SUITE % (1, 1, 1)})
_antes = M.ultima_suite(M.BASE_DATOS)
_c, _d, _ok = entera()
chk("⚠️ una suite en rojo no es con la que se compara", _c == 1 and M.ultima_suite(M.BASE_DATOS) == _antes)
_rs = (AQUI / "run_suite.py").read_text(encoding="utf-8")
_r = subprocess.run([sys.executable, str(AQUI / "run_suite.py"), "--solo=check_anclas_roturas,no_existe"], capture_output=True, text=True,
                    encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=100)
chk("⚠️ `run_suite --solo` con una que no está para, no corre las demás", _r.returncode == 1 and "No están: no_existe" in _r.stdout and "verde" not in _r.stdout,
    _r.stdout[-300:])
_ld = Path(tempfile.mkdtemp(dir=_tmp))
pon(proy, **{"guardianes/verif_lector.py": ("import glob, os\nR = r'%s'\nimport copias\nopen(R + r'\\NOTAS.md').close()\nopen(R + r'\\survey_app\\core\\a.py').close()\n"
                                            "glob.glob(R + r'\\guardianes\\doc_*.py')\nos.listdir(R)\nos._exit(0)\n") % proy})
subprocess.run([sys.executable, str(proy / "guardianes/verif_lector.py")], cwd=str(_tmp), env={
    **os.environ, "COPEX_LEIDOS": str(_ld), "PYTHONPATH": str(proy / "guardianes/arnes"), "PYTHONDONTWRITEBYTECODE": "1"}, timeout=60)
_lee = {l for f in _ld.iterdir() for l in f.read_text(encoding="utf-8").splitlines()}
chk("⚠️ el arnés apunta lo que lee y las carpetas que recorre, aunque acabe a la fuerza; lo de la app, no",
    {"notas.md", "guardianes/", "/", "guardianes/copias.py"} <= _lee and not any(x.startswith("survey_app") for x in _lee), _lee)
pon(proy, **{"guardianes/verif_lector.py": "import copias\n"})
_ld = Path(tempfile.mkdtemp(dir=_tmp))
subprocess.run([sys.executable, str(proy / "guardianes/verif_lector.py")], cwd=str(_tmp), env={
    **os.environ, "COPEX_LEIDOS": str(_ld), "PYTHONPATH": str(proy / "guardianes/arnes"), "PYTHONDONTWRITEBYTECODE": "1"}, timeout=60)
_lee = {l for f in _ld.iterdir() for l in f.read_text(encoding="utf-8").splitlines()}
chk("…y un `import` no cuenta como recorrer la carpeta", "guardianes/copias.py" in _lee and "guardianes/" not in _lee, _lee)
for _x in ("verif_lee", "verif_mira", "verif_nada", "verif_nueva", "verif_lector"):
    quita(proy, "guardianes/%s.py" % _x)
T.BA.REPO, M.BASE_DATOS = _ba_real, str(_tmp / "memoria3.db")

# ─────────────────────────────────────────────────────────────────────────────
print("\n7. Lo que se despliega es lo que se probó")


def comprobar():
    _so, sys.stdout = sys.stdout, Mudo()
    try:
        return T.comprobar(), sys.stdout.getvalue()
    finally:
        sys.stdout = _so


_c, _d = comprobar()
chk("⚠️ un código sin tanda: no", _c == 1 and "baterias, suite" in _d, _d)
M.anotar_verde(M.BASE_DATOS, C.arbol(proy), "suite")
_c, _d = comprobar()
chk("⚠️ con la suite sola: no", _c == 1 and "suite" not in _d.split("falta")[1], _d)
M.anotar_verde(M.BASE_DATOS, C.arbol(proy), "baterias")
chk("con las dos: sí", comprobar()[0] == 0)
for _x in ("verif_tanda.py", "verif_trozos.py"):
    _tx = (AQUI / _x).read_text(encoding="utf-8")
    chk("⚠️ v790 · %s deja la memoria de verdad ANTES de su primera sección: suelta, cualquiera de ellas la vaciaba" % _x,
        0 < _tx.find("\nM.BASE_DATOS = str(_tmp / ") < _tx.find('\nprint("1. '))
pon(proy, **{"survey_app/core/a.py": APP_A + "# una línea más\n"})
chk("⚠️ una línea después de la tanda: no", comprobar()[0] == 1)
C.REPO, M.BASE_DATOS = _repo_real, _db_real
_ps = (C.REPO / "backup_survey.ps1").read_text(encoding="utf-8")
chk("⚠️ el despliegue lo pregunta ANTES de subir nada, y para",
    0 < _ps.find("tanda.py\" --comprobar") < _ps.find("git add -A") and "exit 1" in _ps[_ps.find("--comprobar"):_ps.find("git add -A")])
chk("una opción que no existe se dice (no se corre otra cosa)", subprocess.run(
    [sys.executable, str(AQUI / "tanda.py"), "--no-existe"], capture_output=True).returncode == 2)

# ─────────────────────────────────────────────────────────────────────────────
print("\n8. El arnés")


def con_arnes(cuerpo, nombre="verif_zz.py", **env):
    d = Path(tempfile.mkdtemp(dir=_tmp))
    (d / nombre).write_text(cuerpo, encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if not k.startswith("COPEX_") and k != "PYTHONPATH"}
    e.update({"PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(AQUI / "arnes"), **env})
    r = subprocess.run([sys.executable, str(d / nombre)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=e, timeout=60)
    return (r.stdout + r.stderr).strip()


_real, _otra, _red = _tmp / "real", _tmp / "real_no", _tmp / "red.log"
pon(_real, **{"x.py": "a = 1\n", ".git/HEAD": "ref\n"})
pon(_otra, **{"x.py": "a = 1\n"})
_prueba = '''
import os, subprocess, sys, shutil
def p(f):
    try:
        f(); return "PASA"
    except PermissionError as e:
        return "PARADO" if "proyecto real" in str(e) else "OTRO"
    except OSError:
        return "OTRO"
R, O = %r, %r
print(p(lambda: open(R + "/x.py").read()), p(lambda: open(R + "\\\\x.py", "a").write("#")), p(lambda: os.listdir(R)),
      p(lambda: os.remove(R + "/x.py")), p(lambda: shutil.copyfile(O + "/x.py", R + "/y.py")), p(lambda: os.chdir(R)),
      p(lambda: subprocess.run([sys.executable, R + "/x.py"])), p(lambda: subprocess.run([sys.executable, "-c", "1"], cwd=R)),
      p(lambda: open(R.upper() + "/x.py").read()))
print(p(lambda: open(O + "/x.py").read()), p(lambda: open(R + "/.git/HEAD").read()), p(lambda: os.listdir(O)))
''' % (str(_real), str(_otra))
_o = con_arnes(_prueba, COPEX_REAL=str(_real), COPEX_RED=str(_red)).splitlines()
chk("⚠️ desde una copia, el proyecto real no se lee, ni se escribe, ni se lista, ni se lanza nada de él",
    _o and _o[0].split() == ["PARADO"] * 9, _o)
chk("…lo de al lado y el historial de git, sí", len(_o) > 1 and _o[1].split() == ["PASA"] * 3, _o)
_rl = _red.read_text(encoding="utf-8").splitlines() if _red.is_file() else []
chk("⚠️ …y cada intento queda apuntado: la suite lo pone en rojo", len(_rl) == 9 and all(l.endswith("BLOQUEADA") for l in _rl), _rl)
_o = con_arnes(_prueba)
chk("sin copias (el proyecto suelto), no para nada", "PARADO" not in _o and _o.startswith("PASA PASA PASA"), _o)
_vel = con_arnes('''
import ctypes
from ctypes import wintypes as W
class P(ctypes.Structure): _fields_ = [("v", W.ULONG), ("c", W.ULONG), ("s", W.ULONG)]
k = ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = W.HANDLE
k.GetProcessInformation.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
p = P(1, 0, 0); print(k.GetProcessInformation(k.GetCurrentProcess(), 4, ctypes.byref(p), ctypes.sizeof(p)), p.c, p.s)
''')
chk("pide a Windows velocidad plena (EXECUTION_SPEED, sin ahorro)", _vel.split() == ["1", "1", "0"], _vel)
_rep = 'import subprocess; print(getattr(subprocess.run, "__module__", ""))'
chk("solo dentro de la tanda se mira la memoria", con_arnes(_rep, "romper_zz.py") == "subprocess"
    and con_arnes(_rep, "romper_zz.py", COPEX_TANDA=str(_tmp)) == "sitecustomize")
_gu = 'import subprocess, sys; r = subprocess.run([sys.executable, "-c", "print(7)"], capture_output=True, text=True); print(r.stdout)'
chk("…y nunca desde un GUARDIÁN: lo que él lanza corre siempre", con_arnes(_gu, "verif_zz.py", COPEX_TANDA=str(_tmp)) == "7")

os.environ.update(_env_real)
C.borrar(_tmp)
print("")
print("=== %d comprobaciones · %d fallos ===" % (n_ok + len(fallos), len(fallos)))
if fallos:
    sys.exit(1)
print("TODO OK")
