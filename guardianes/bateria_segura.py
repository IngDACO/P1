# -*- coding: utf-8 -*-
"""Una batería se protege sola (v750). Es la PRIMERA línea de cada `romper_*.py` (tras su docstring):

    __import__("bateria_segura").proteger(__name__, __file__)

1. IMPORTADA, no corre: `ImportError`. 89 baterías no llevan `if __name__` y ARRANCAN al importarse
   (trampa 57: en v646 dejó una rotura puesta en `daily_log.py`). Se leen del TEXTO (`anclas_lectura`).
2. Con una OPCIÓN que su texto no menciona, no corre (sale con 2). Una batería que no entiende `--anclas`
   se ejecutaba ENTERA con él (v600: dos roturas puestas; v749: una en `ausencias.py`, y sin el arnés).
   Sus anclas, con `check_anclas_roturas.py`, que las lee del texto.
3. Lanzada SOLA (sin `PYTHONPATH=guardianes/arnes`), se RELANZA con el arnés: ninguna escritura real en Sheets
   o Drive, ni Telegram ni correo (v643: una rotura llevó a 4 alarmas reales y al aviso a 5 cuentas). Al acabar
   dice lo que intentó escribir (parado) y si dejó el código cambiado, como `tanda.py`.
   Dentro de `tanda.py` o `run_suite.py` el arnés ya está: la guarda no hace nada.

`COPEX_SOLO_GUARDA=1` = solo la guarda (verif_v750): dice cómo encontró el arnés y sale SIN correr la batería.
⚠️ SIN «_» delante: la huella de `tanda.py` no cuenta los «_*.py» (son las copias que escriben las baterías), y
una guarda que una batería dejara rota no se vería.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARNES = AQUI / "arnes"
APP = AQUI.parent / "survey_app"
LINEA = '__import__("bateria_segura").proteger(__name__, __file__)'
_RELANZADA = "COPEX_BATERIA_RELANZADA"


def arnes_puesto():
    """¿Arrancó este proceso con el `sitecustomize` del arnés? (el de otra carpeta no cuenta)"""
    f = getattr(sys.modules.get("sitecustomize"), "__file__", None)
    try:
        return bool(f) and Path(f).resolve().parent == ARNES
    except OSError:
        return False


def opciones_raras(argv, fuente):
    """Las opciones («-x», «--x», «--x=1») que el texto de la batería no menciona: las ignoraría y correría entera."""
    return [a for a in argv if a.startswith("-") and a.split("=", 1)[0] not in fuente]


def _ficheros():
    """Los .py de la app y de los guardianes, sin los «_» (las copias que escriben las baterías)."""
    fs = [f for f in APP.rglob("*.py") if "__pycache__" not in f.parts]
    fs += [f for f in AQUI.glob("*.py") if not f.name.startswith("_")]
    return fs


def huella():
    """La de `tanda.huella`: la app y los guardianes (sin los «_»), sin los finales de línea."""
    return {str(f): hashlib.md5(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in _ficheros()}


def con_crlf():
    """v756 · Los .py de la app y de los guardianes (sin los «_») con algún CRLF. El código va en LF desde v752."""
    return {str(f) for f in _ficheros() if b"\r\n" in f.read_bytes()}


def devolver_lf(ya_estaban):
    """v756 · Lo que una batería dejó en CRLF vuelve a LF, y se dice. La huella no cuenta los finales de línea
    (v625), así que nadie lo veía: romper_v459 (`write_text` sin `newline`) dejó survey_ui.py y email_notify.py
    en CRLF con el contenido igual, y la tanda acabó con 82 anclas muertas (`anclas_lectura` lee tal cual)."""
    vueltos = []
    for f in sorted(con_crlf() - set(ya_estaban)):
        p = Path(f)
        p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n"))
        vueltos.append(p.name)
    return vueltos


def informe(bateria, antes, despues, bloqueadas, a_lf=()):
    """Lo que hay que decir al acabar una batería relanzada."""
    cambiados = sorted(Path(f).name for f in set(antes) | set(despues) if antes.get(f) != despues.get(f))
    lineas = []
    if a_lf:
        lineas.append("%s dejó en CRLF %s: vueltos a LF (v756)." % (bateria, ", ".join(a_lf)))
    if bloqueadas:
        lineas.append("%s intentó escribir de verdad %d vez/veces: el arnés lo paró." % (bateria, bloqueadas))
    if cambiados:
        lineas.append("⚠ %s DEJÓ EL CÓDIGO CAMBIADO: %s. Mirar `git diff` antes de seguir."
                      % (bateria, ", ".join(cambiados)))
    return lineas


def _bloqueadas(red, desde):
    try:
        with open(red, "rb") as f:
            f.seek(desde)
            texto = f.read().decode("utf-8", "replace")
    except OSError:
        return 0
    return sum(1 for l in texto.splitlines() if l.rstrip().endswith("BLOQUEADA"))


def _relanzar(bateria, archivo):
    tmp = tempfile.mkdtemp(prefix="bateria_")
    red = os.environ.get("COPEX_RED") or os.path.join(tmp, "red.log")
    desde = os.path.getsize(red) if os.path.exists(red) else 0
    env = dict(os.environ, PYTHONIOENCODING="utf-8", COPEX_RED=red, **{_RELANZADA: "1"})
    env["PYTHONPATH"] = os.pathsep.join(x for x in (str(ARNES), os.environ.get("PYTHONPATH")) if x)
    if not env.get("COPEX_CACHE_HOJA"):
        # ⚠️ Son datos reales (las hojas leídas): en la carpeta temporal, que se borra al acabar
        env["COPEX_CACHE_HOJA"] = os.path.join(tmp, "hoja")
        os.makedirs(env["COPEX_CACHE_HOJA"], exist_ok=True)
    print("%s: lanzada sin el arnés → se relanza CON él (ninguna escritura real; v750)." % bateria, flush=True)
    antes, crlf = huella(), con_crlf()
    codigo, lineas = 1, []
    try:
        codigo = subprocess.run([sys.executable, archivo, *sys.argv[1:]], env=env).returncode
    finally:
        lineas = informe(bateria, antes, huella(), _bloqueadas(red, desde), devolver_lf(crlf))
        shutil.rmtree(tmp, ignore_errors=True)
        for l in lineas:
            print(l, flush=True)
    sys.exit(codigo or (1 if any("DEJÓ" in l for l in lineas) else 0))


def proteger(nombre, archivo):
    bateria = Path(archivo).name
    if nombre != "__main__":
        raise ImportError("%s es una batería: importarla la EJECUTA (trampa 57). Se lee del texto: "
                          "anclas_lectura.py o check_anclas_roturas.py." % bateria)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    raras = opciones_raras(sys.argv[1:], Path(archivo).read_text(encoding="utf-8", errors="replace"))
    if raras:
        print("PARADA: %s no entiende %s y se ejecutaría ENTERA (v600, v749). Sus anclas: check_anclas_roturas.py."
              % (bateria, " ".join(raras)), flush=True)
        sys.exit(2)
    if arnes_puesto():
        if os.environ.get("COPEX_SOLO_GUARDA"):
            print("GUARDA OK · con el arnés · red %s"
                  % ("apuntada" if os.environ.get("COPEX_RED") else "sin apuntar"), flush=True)
            sys.exit(0)
        return
    if os.environ.get(_RELANZADA):
        print("PARADA: %s se relanzó y el arnés sigue sin entrar (%s)." % (bateria, ARNES), flush=True)
        sys.exit(3)
    _relanzar(bateria, archivo)
