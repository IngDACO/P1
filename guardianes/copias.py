# -*- coding: utf-8 -*-
"""Las copias donde trabaja la tanda (22/12/2026). Módulo auxiliar: lo usan `tanda.py` y `memoria_roturas.py`.

Una batería rompe el código a propósito. Hasta aquí lo rompía EN EL PROYECTO: solo podía correr una a la vez, no se
podía tocar nada mientras tanto (horas), y una que se cortaba dejaba la rotura puesta (v600, v646, v749, v767).
Ahora cada una trabaja en su copia:

    copex_tanda_XXXX/patron   el proyecto tal cual al empezar (nadie lo toca: con él se compara y se restaura)
    copex_tanda_XXXX/c1…cN    donde se rompe

⚠️ Los guardianes llevan la ruta del proyecto ESCRITA (278 baterías y 367 guardianes, en cuatro formas): en las
copias se cambia por la suya. Y si alguna se escapara, el arnés PARA todo acceso al proyecto real desde una copia
(`COPEX_REAL`, `arnes/sitecustomize.py`): probaría el código que no es, y una batería lo rompería.
⚠️ Llevan `secrets.toml` (enlace, no otra copia del contenido) y se borran al acabar.
"""
import hashlib
import io
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_SECRETOS = "survey_app/.streamlit/secrets.toml"
_PYC = ".cpython-312.pyc"


def borrar(ruta):
    """Una carpeta de la tanda, entera y sin quejarse. ⚠️ v784 · también lo de SOLO LECTURA (los objetos de git de un proyecto de
    juguete): en Windows `rmtree(ignore_errors=True)` lo deja, y con él la carpeta, para siempre."""
    def abre(fn, p, _):
        try:
            os.chmod(p, stat.S_IWRITE)
            fn(p)
        except OSError:
            pass
    shutil.rmtree(ruta, onexc=abre)


def compilar(raiz):
    """Los .pyc de la app, una vez y con la fecha de cada fichero: las copias los heredan válidos. Medido: importar la
    app sin ellos cuesta 3,4 s y con ellos 2,3 s, y una tanda lo hace miles de veces."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPATH")}
    subprocess.run([sys.executable, "-m", "compileall", "-q", "-j", "0", str(Path(raiz) / "survey_app")], env=env,
                   capture_output=True)      # un fichero que no compila lo dirá la suite, no esto


def _formas(ruta):
    r = str(ruta).rstrip("\\/").replace("/", "\\")
    return r.replace("\\", "\\\\"), r, r.replace("\\", "/")


def reescribe(texto, nueva, vieja=None):
    """El texto con la ruta del proyecto cambiada por `nueva`, en las cuatro formas en que está escrita."""
    vieja = str(vieja or REPO)
    fin = r"(?![A-Za-z0-9_])"
    for de, a in zip(_formas(vieja), _formas(nueva)):
        texto = re.sub(re.escape(de) + fin, lambda _m, a=a: a, texto, flags=re.IGNORECASE)
    # os.path.join("C:" + os.sep, "Users", "diego", "P1", …)
    trozos = _formas(vieja)[1].split("\\")
    pat = (r"([\"'])%s\1\s*\+\s*os\.sep" % re.escape(trozos[0])
           + "".join(r"\s*,\s*([\"'])%s\%d" % (re.escape(t), i) for i, t in enumerate(trozos[1:], 2)))
    return re.sub(pat, lambda _m: 'r"%s"' % _formas(nueva)[1], texto)


def _entra(rel):
    ps = rel.split("/")
    if ps[0] in (".git", ".claude") or ps[-1].endswith((".zip", ".log")):
        return False
    if "__pycache__" in ps:                 # los .pyc de la app, sí: sin ellos cada copia recompila la app entera
        return ps[0] == "survey_app" and ps[-1].endswith(_PYC)
    if ps[0] == "guardianes" and any(x.startswith("_") for x in ps[1:]):
        return False                        # respaldos y copias que dejan las baterías
    return True


def _andar(raiz):
    """Las rutas (con «/», desde `raiz`) de todo lo que hay."""
    raiz = str(raiz)
    for d, ds, fs in os.walk(raiz):
        rd = os.path.relpath(d, raiz).replace("\\", "/")
        rd = "" if rd == "." else rd + "/"
        ds[:] = [x for x in ds if (rd + x) not in (".git", ".claude") and not (rd == "guardianes/" and x.startswith("_"))]
        for f in fs:
            yield rd + f


def _poner(de, a):
    a.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(de, a)


def patron(destino, origen=None, commit=None):
    """El proyecto tal cual está ahora (o tal como quedó en `commit`: la pasada de noche no prueba algo a medias)."""
    destino, origen = Path(destino), Path(origen or REPO)
    destino.mkdir(parents=True, exist_ok=True)
    if commit:
        # ⚠️ sin autocrlf: con él, `git archive` saca en CRLF lo que no es .py y mata 16 anclas (config.toml, el .yml…)
        t = subprocess.run(["git", "-c", "core.autocrlf=false", "archive", commit], cwd=str(origen),
                           capture_output=True, check=True).stdout
        with tarfile.open(fileobj=io.BytesIO(t)) as z:
            z.extractall(destino, filter="data")
        for rel in [r for r in _andar(destino) if not _entra(r)]:
            os.remove(destino / rel)
    else:
        for rel in _andar(origen):
            if _entra(rel) and rel != _SECRETOS:
                _poner(origen / rel, destino / rel)
    s = origen / _SECRETOS
    if s.is_file():
        (destino / _SECRETOS).parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(s, destino / _SECRETOS)
        except OSError:
            shutil.copy2(s, destino / _SECRETOS)
    return destino


def _de_copia(pat, copia, rel):
    """Los bytes que `rel` debe tener en la copia: los del patrón, con la ruta cambiada si es un guardián."""
    b = (Path(pat) / rel).read_bytes()
    if rel.startswith("guardianes/") and rel.endswith((".py", ".ps1", ".mjs")):
        t = b.decode("utf-8", "surrogateescape")
        n = reescribe(t, copia)
        if n != t:
            return n.encode("utf-8", "surrogateescape")
    return b


def sacar(pat, copia):
    """Una copia para romper. Devuelve su lista {rel: [tamaño, fecha]}: lo que no la cumple es que se tocó."""
    pat, copia = Path(pat), Path(copia)
    lista = {}
    for rel in _andar(pat):
        a = copia / rel
        a.parent.mkdir(parents=True, exist_ok=True)
        if rel == _SECRETOS:
            try:
                os.link(pat / rel, a)
            except OSError:
                shutil.copy2(pat / rel, a)
        else:
            b = _de_copia(pat, copia, rel)
            a.write_bytes(b)
            s = os.stat(pat / rel)
            os.utime(a, ns=(s.st_atime_ns, s.st_mtime_ns))      # con su fecha: el .pyc sigue valiendo
        s = os.stat(a)
        lista[rel] = [s.st_size, s.st_mtime_ns]
    real = REPO / ".git"                    # tres guardianes leen el historial (solo leer: GIT_OPTIONAL_LOCKS=0)
    if real.is_dir():
        (copia / ".git").write_text("gitdir: %s\n" % str(real).replace("\\", "/"), encoding="utf-8")
    elif real.is_file():                    # el proyecto ya es un árbol de trabajo aparte
        shutil.copy2(real, copia / ".git")
    return lista


def _cuenta(rel):
    return "__pycache__" not in rel.split("/") and rel != ".git"


def tocados(pat, copia, lista, solo=None):
    """{rel: «cambiado» | «falta» | «nuevo» | «fecha»} de la copia contra su lista. «fecha» = mismo contenido."""
    pat, copia = Path(pat), Path(copia)
    out = {}
    for rel, (tam, fecha) in lista.items():
        if not _cuenta(rel) or (solo and not rel.startswith(solo)):
            continue
        try:
            s = os.stat(copia / rel)
        except OSError:
            out[rel] = "falta"
            continue
        if s.st_size == tam and s.st_mtime_ns == fecha:
            continue
        igual = rel != _SECRETOS and (copia / rel).read_bytes() == _de_copia(pat, copia, rel)
        out[rel] = "fecha" if igual else "cambiado"
    for rel in _andar(copia):
        if rel not in lista and _cuenta(rel) and _entra(rel) and (not solo or rel.startswith(solo)):
            out[rel] = "nuevo"
    return out


def solo_saltos(pat, copia, rel):
    """¿Lo único que cambió son los finales de línea? (74 baterías viejas guardaban en CRLF o en LF, v625/v756)"""
    try:
        return ((Path(copia) / rel).read_bytes().replace(b"\r\n", b"\n")
                == _de_copia(pat, copia, rel).replace(b"\r\n", b"\n"))
    except OSError:
        return False


def restaurar(pat, copia, lista, cuales):
    """Deja la copia como salió del patrón. (Al proyecto real no le hace falta: nadie lo tocó.)"""
    pat, copia = Path(pat), Path(copia)
    for rel, que in cuales.items():
        if que == "nuevo":
            try:
                os.remove(copia / rel)
            except OSError:
                pass
            continue
        if que in ("cambiado", "falta"):
            (copia / rel).parent.mkdir(parents=True, exist_ok=True)
            (copia / rel).write_bytes(_de_copia(pat, copia, rel))
        os.utime(copia / rel, ns=(lista[rel][1], lista[rel][1]))
        lista[rel] = [os.stat(copia / rel).st_size, lista[rel][1]]


def arbol(raiz):
    """La huella de lo que se prueba y se despliega: la app, los guardianes, las librerías y su configuración.
    (Ni VERSION ni los documentos: el despliegue sube la versión, y un cambio de texto no pide otra tanda.)"""
    raiz = Path(raiz)
    m = hashlib.sha256()
    for rel in sorted(r for r in _andar(raiz) if _entra(r) and "__pycache__" not in r):
        if rel.endswith((".py", ".mjs")) or rel in ("survey_app/requirements.txt", "survey_app/.streamlit/config.toml"):
            m.update(rel.encode() + b"\0" + hashlib.sha256((raiz / rel).read_bytes().replace(b"\r\n", b"\n")).digest())
    return m.hexdigest()


def fichas(raiz):
    """{fichero: huella} de TODO lo que hay en la copia, no solo el código, y de las librerías instaladas: con la de la última suite entera
    se sabe qué ha cambiado desde entonces (`tanda.suite_corta`)."""
    from importlib import metadata
    raiz = Path(raiz)

    def _h(b):
        return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()[:20]
    out = {r: _h((raiz / r).read_bytes()) for r in _andar(raiz) if _entra(r) and "__pycache__" not in r and r != _SECRETOS}
    libs = sorted({"%s %s" % (d.metadata["Name"], d.version) for d in metadata.distributions()})
    s = raiz / _SECRETOS                    # su fecha, no su contenido
    out["(secretos)"] = str(os.stat(s).st_mtime_ns) if s.is_file() else ""
    out["(librerías)"] = _h("\n".join([sys.version, *libs]).encode("utf-8"))
    return out


def diferencia_con(raiz, pat):
    """Los ficheros probados que ya no son iguales en `raiz` (el proyecto) y en el patrón."""
    raiz, pat = Path(raiz), Path(pat)

    def _los(r):
        return {x for x in _andar(r) if _entra(x) and "__pycache__" not in x and x.endswith((".py", ".mjs"))}

    def _b(p):
        return p.read_bytes().replace(b"\r\n", b"\n")
    a, b = _los(raiz), _los(pat)
    return sorted((a ^ b) | {x for x in a & b if _b(raiz / x) != _b(pat / x)})
