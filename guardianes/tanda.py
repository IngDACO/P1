# -*- coding: utf-8 -*-
"""La tanda de una versión, de principio a fin: suite → baterías → anclas.

⚠️ En ESTE orden: un rojo de la suite salía antes al final, después de una hora de baterías. Con la
suite primero, lo que esté mal se sabe en 10 min, y si está en rojo las baterías no se corren.

⚠️ Desde el 22/12/2026 trabaja en COPIAS (`copias.py`): el proyecto no se toca, así que corren varias baterías a la
vez, se puede seguir escribiendo mientras tanto y ninguna rotura puede quedarse puesta en el código. Lo que se
prueba es la FOTO del principio: si el código cambia después, la tanda lo dice al acabar y `--comprobar` (que corre
el despliegue) no deja subirlo.

⚠️ Qué se corre (`memoria_roturas.py`): toda batería a la que le haya cambiado ALGO de lo que la rodea —ella, su
guardián, la función donde rompe, las que la llaman o las que ella llama—, y dentro de ella, solo las roturas a las
que les haya cambiado. Lo demás ya se cazó con todo igual.
⚠️ La suite va ENTERA (v385: un subconjunto elegido a mano tapó 13 rojos)… salvo que desde la última entera en verde solo
hayan cambiado PRUEBAS o documentos (v790, `suite_corta`): entonces van las que han cambiado, las que leen algo de lo
que ha cambiado (el arnés lo apunta en cada suite) y todas las `check_`. Con un solo fichero de la app distinto, entera.
La pasada de NOCHE las corre todas de verdad, por turnos: cubre lo que esa cuenta no ve.
⚠️ Desde el 24/12/2026 la rotura que hay que correr va primero contra la SECCIÓN del guardián que la cazó la última vez
(`trozos.py`), y contra el guardián entero si esa no la caza. La noche y `--completa`, siempre enteras.

⚠️ Las baterías viejas van con CORTE (`COPEX_CORTE`: el guardián termina en su primer FALLO). Las
NUEVAS, sin él: son las que prueban que el guardián sale con código de error (`arnes/sitecustomize.py`).

⚠️ Tras CADA batería se compara su copia con el patrón: lo que dejó tocado se dice (es un fallo suyo) y se
restaura. Y ninguna lleva tiempo máximo: el suyo lo pone cada una.

    py -3.12 tanda.py                      # suite + lo que haga falta de las 278 + anclas
    py -3.12 tanda.py --suite-entera       # entera aunque solo hayan cambiado pruebas
    py -3.12 tanda.py --sin-suite          # solo baterías y anclas
    py -3.12 tanda.py romper_v440          # además, estas (aunque no les haga falta)
    py -3.12 tanda.py --solo romper_v440   # solo estas, sin suite
    py -3.12 tanda.py --completa           # sin mirar la memoria: cada rotura, de verdad
    py -3.12 tanda.py --copias=4           # cuántas a la vez
    py -3.12 tanda.py --salida=CARPETA     # dónde guardar lo que imprime cada una
    py -3.12 tanda.py --sin=romper_v625    # sin esa
    py -3.12 tanda.py --noche=180          # la pasada completa, por turnos, de lo ya desplegado (minutos)
    py -3.12 tanda.py --comprobar          # ¿el código de ahora es el de una tanda en verde? (1 = no)
"""
import atexit
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import anclas_lectura as AL                                        # noqa: E402
import baterias_afectadas as BA                                    # noqa: E402
import copias as C                                                 # noqa: E402
import memoria_roturas as M                                        # noqa: E402

COPIAS = 4
_MALAS = ("ESCAPA", "COLGADA", "YA esta", "ya falla", "ABORT")
_pantalla = threading.Lock()


def entorno(nueva, raiz=None):
    """El de una batería: el arnés siempre; el corte, solo si NO es nueva. `raiz`: la copia donde trabaja."""
    arnes = (Path(raiz) / "guardianes" if raiz else AQUI) / "arnes"
    # ⚠️ Nadie escribe .pyc: dos roturas del mismo tamaño en el mismo segundo, y el de la primera valdría para la
    # segunda (la fecha se guarda en segundos). Los buenos ya vienen hechos en la copia (`copias.compilar`).
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "GIT_OPTIONAL_LOCKS": "0", "PYTHONDONTWRITEBYTECODE": "1",
           "PYTHONPATH": os.pathsep.join(x for x in (str(arnes), os.environ.get("PYTHONPATH")) if x)}
    env.pop("COPEX_CORTE", None)
    if not nueva:
        env["COPEX_CORTE"] = "1"
    if raiz:
        env["COPEX_REAL"] = str(C.REPO)
    return env


def salio_mal(codigo, texto):
    """⚠️ Por código Y por texto: las baterías viejas pueden acabar con 0 y una rotura escapada."""
    return codigo != 0 or any(m in texto for m in _MALAS)


def _ultima(texto):
    return ([l.strip() for l in texto.splitlines() if l.strip()][-1:] or [""])[0][:90]


def _reloj(s):
    return "%d:%02d" % (s // 60, s % 60)


def correr(nombre, salida, env, raiz, *args):
    """(código, texto, segundos). Lo que imprime queda en `salida/<nombre>.txt`."""
    t = time.time()
    fich, aqui = Path(salida) / (nombre + ".txt"), Path(raiz) / "guardianes"
    with open(fich, "w", encoding="utf-8", errors="replace") as fh:
        r = subprocess.run([sys.executable, str(aqui / (nombre + ".py")), *args], cwd=str(aqui), env=env,
                           stdout=fh, stderr=subprocess.STDOUT)
    return r.returncode, fich.read_text(encoding="utf-8", errors="replace"), time.time() - t


_PRUEBA = re.compile(r"guardianes/(?:verif|check|romper)_\w+\.py")
_DOCUMENTO = re.compile(r"[^/]+\.(?:md|ps1)|survey_app/VERSION")
DIAS_ENTERA = 7


def suite_corta(patron, antes, ahora, leidos):
    """(guardianes que hacen falta, ficheros que han cambiado) desde la suite entera de `antes`; None = va ENTERA.
    `leidos`: {guardián: lo que leyó en ella} (lo apunta el arnés). Van: los que han cambiado, los que leen o nombran algo de lo que
    ha cambiado, los que miran una carpeta donde aparece o desaparece un fichero, y todas las `check_`.
    ⚠️ Solo si lo que ha cambiado son pruebas o documentos: una prueba no puede estropear la app, y la app ya pasó. Lo que comparten
    varias (el arnés, `libro_foto.py`, esta misma tanda), un programa suelto o una librería: entera."""
    cambia = {r for r in antes.keys() | ahora.keys() if antes.get(r) != ahora.get(r)}
    if not antes or not leidos or any(not _PRUEBA.fullmatch(r) and not _DOCUMENTO.fullmatch(r) for r in cambia):
        return None, cambia
    g, out = Path(patron) / "guardianes", set()
    nombres = {Path(r).stem if _PRUEBA.fullmatch(r) else Path(r).name for r in cambia}
    toca = {r.lower() for r in cambia} | {r.lower()[:r.rfind("/") + 1] or "/" for r in cambia if (r in antes) != (r in ahora)}
    for p in g.glob("*.py"):
        if p.name.startswith(("verif_", "check_")) and (
                p.name.startswith("check_") or p.stem in nombres or p.stem not in leidos or toca & set(leidos[p.stem])
                or any(n in M.leer(p) for n in nombres)):
            out.add(p.stem)
    return out, cambia


class Taller:
    """La carpeta de la tanda: el patrón, las copias y lo que las baterías necesitan saber."""

    def __init__(self, cuantas, commit=None):
        barrer_restos()
        self.raiz = Path(tempfile.mkdtemp(prefix="copex_tanda_"))
        (self.raiz / "pid").write_text(str(os.getpid()))
        atexit.register(C.borrar, self.raiz)
        self.patron = C.patron(self.raiz / "patron", commit=commit)
        C.compilar(self.patron)
        self.copias, self.listas = [], {}
        for i in range(1, cuantas + 1):
            c = self.raiz / ("c%d" % i)
            self.listas[c] = C.sacar(self.patron, c)
            self.copias.append(c)
            self._lista(c)
        self.arbol, self.fichas = C.arbol(self.patron), C.fichas(self.patron)
        self.indice = M.indice(self.patron)
        M.guardar_indice(self.indice, self.raiz / "indice.json")

    def _lista(self, c):
        (self.raiz / (c.name + ".json")).write_text(json.dumps(self.listas[c]), encoding="utf-8")

    def temporal(self, c):
        """La carpeta temporal de lo que corra en esa copia, vacía. ⚠️ El corte sale con `os._exit`: un guardián cortado
        no borra lo suyo, y en %TEMP% quedaban para siempre (432 carpetas el 23/12, con su enlace a los secretos)."""
        t = self.raiz / ("tmp_" + c.name)
        C.borrar(t)
        t.mkdir(exist_ok=True)
        return t

    def limpiar(self, c):
        """Lo que dejó tocado en su copia (ya restaurado): ([cambiados], [solo finales de línea])."""
        t = C.tocados(self.patron, c, self.listas[c])
        saltos = [r for r, q in t.items() if q == "cambiado" and C.solo_saltos(self.patron, c, r)]
        mal = [r for r, q in t.items() if q != "fecha" and r not in saltos]
        if t:
            C.restaurar(self.patron, c, self.listas[c], t)
            self._lista(c)
        return sorted(mal), sorted(saltos)

    def firmas(self):
        """{batería: firma} de TODAS, leídas en la primera copia (las rutas) y en el patrón (los textos)."""
        c = self.copias[0]
        AL.GUAR, AL.APP = c / "guardianes", c / "survey_app"
        g_pat, hg, out = self.patron / "guardianes", {}, {}
        for p in sorted(g_pat.glob("romper_*.py")):
            t = M.leer(p)
            gs = []
            for g in sorted(set(M.re.findall(r"\b(?:verif|check)_\w+", t))):
                if (g_pat / (g + ".py")).is_file():
                    if g not in hg:
                        hg[g] = M.huella_guardian(g_pat, g + ".py")
                    gs.append(hg[g])
            out[p.stem] = (M.firma(self.indice, c, p.stem, t, gs, AL.analiza(c / "guardianes" / p.name)["sitios"], self.patron),
                           t.count("\n"))
        return out


def _vivo(pid):
    """¿Sigue ese proceso? (Si no se puede saber, se da por vivo: no se borra.)"""
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        p = k.OpenProcess(0x1000, False, int(pid))           # PROCESS_QUERY_LIMITED_INFORMATION
        if not p:
            return ctypes.get_last_error() != 87             # 87 = no existe; 5 = existe y es de otro
        cod = ctypes.c_ulong()
        k.GetExitCodeProcess(p, ctypes.byref(cod))
        k.CloseHandle(p)
        return cod.value == 259                              # STILL_ACTIVE
    except Exception:                                        # noqa: BLE001
        return True


def barrer_restos():
    """Las carpetas de una tanda que se paró a medias (nadie más las borra, y llevan el enlace a los secretos): solo las
    que apuntaron su proceso, y ese ya no está."""
    for d in Path(tempfile.gettempdir()).glob("copex_tanda_*"):
        try:
            pid = (d / "pid").read_text()
        except OSError:
            continue
        if not _vivo(pid):
            C.borrar(d)


def _usos(fich):
    """(corridas de verdad, recordadas, de las corridas cuántas solo contra su sección) de una batería."""
    try:
        ls = [l.split("\t")[0] for l in Path(fich).read_text(encoding="utf-8").splitlines()]
    except OSError:
        return 0, 0, 0
    return ls.count("corre"), ls.count("ya"), ls.count("sola")


def _paradas(fich):
    try:
        return sum(1 for l in Path(fich).read_text(encoding="utf-8").splitlines() if l.rstrip().endswith("BLOQUEADA"))
    except OSError:
        return 0


def baterias(taller, lista, nuevas, salida, leer_memoria, al_acabar=None, hasta=None):
    """Corre `lista`, una en cada copia. Devuelve las que salieron mal. `hasta`: no EMPEZAR ninguna después."""
    libres, malas = queue.Queue(), []
    for c in taller.copias:
        libres.put(c)

    def una(b):
        if hasta and time.time() >= hasta:          # «>» no: el reloj de Windows da dos veces la misma hora
            return b, None
        c = libres.get()
        try:
            red, usos = Path(salida) / (b + ".red"), Path(salida) / (b + ".usos")
            for f in (red, usos):
                f.unlink(missing_ok=True)
            env = entorno(b in nuevas, c)
            env.update(COPEX_TANDA=str(taller.raiz), COPEX_COPIA=str(c), COPEX_MEMORIA=M.BASE_DATOS,
                       COPEX_MEMORIA_LEER="1" if leer_memoria else "0", COPEX_USOS=str(usos), COPEX_RED=str(red),
                       TEMP=str(taller.temporal(c)), TMP=str(taller.raiz / ("tmp_" + c.name)))
            cod, txt, seg = correr(b, salida, env, c)
            tocado, saltos = taller.limpiar(c)
            taller.temporal(c)
            n, y, sola = _usos(usos)
            p, red_real = _paradas(red), red.is_file() and "proyecto-real" in red.read_text(encoding="utf-8")
            red.unlink(missing_ok=True)
            mal = salio_mal(cod, txt) or bool(tocado) or red_real
            with _pantalla:
                print("  %-5s %-16s %6s  %s  (%d corridas, %d ya probadas%s)"
                      % ("MAL" if mal else "ok", b, _reloj(seg), _ultima(txt), n, y, "; %d por su sección" % sola if sola else ""))
                if saltos:
                    print("        ↳ dejó con otros finales de línea: %s" % ", ".join(Path(x).name for x in saltos))
                if tocado:
                    print("        ↳ ⚠️ DEJÓ TOCADO EL CÓDIGO de su copia: %s" % ", ".join(tocado))
                if red_real:
                    print("        ↳ ⚠️ quiso entrar en el proyecto real: lo paró el arnés")
                elif p:
                    print("        ↳ el arnés paró %d intento(s) de escribir o avisar" % p)
            if al_acabar:
                al_acabar(b, mal, txt, seg, n, y)
            return b, mal
        finally:
            libres.put(c)

    with ThreadPoolExecutor(len(taller.copias)) as varios:
        for f in as_completed([varios.submit(una, b) for b in lista]):
            b, mal = f.result()
            if mal:
                malas.append(b)
    return sorted(malas)


def comprobar():
    """¿Lo que hay ahora es lo que pasó una tanda? Lo corre `backup_survey.ps1` antes de subir."""
    faltan = {"suite", "baterias"} - M.verdes(M.BASE_DATOS, C.arbol(C.REPO))
    if faltan:
        print("⚠️ Este código NO ha pasado por una tanda en verde (falta: %s). `py -3.12 tanda.py`" % ", ".join(sorted(faltan)))
        return 1
    print("El código es el de una tanda en verde.")
    return 0


def _noche_dice():
    """Lo que dejó la última pasada de noche, en la primera línea de cada tanda: si nadie lo lee, no sirve."""
    c = M.completas(M.BASE_DATOS)
    if not c:
        return "Pasada completa de noche: todavía ninguna."
    malas = sorted(b for b, (_, m, _, _) in c.items() if m)
    return "Pasada completa: %d baterías, la más antigua del %s%s" % (
        len(c), min(f for *_, f in c.values())[:10],
        "" if not malas else ". ⚠️ EN ROJO: " + "; ".join("%s (%s)" % (b, c[b][2][:80]) for b in malas))


def noche(minutos, cuantas, salida):
    """Todas las roturas de verdad, de lo DESPLEGADO (HEAD), por turnos: primero las que llevan más sin correr enteras.
    Las que ya corrieron enteras con este mismo código, no."""
    t = Taller(cuantas, commit="HEAD")
    hechas, todas = M.completas(M.BASE_DATOS), sorted(p.stem for p in (t.patron / "guardianes").glob("romper_*.py"))
    lista = sorted((b for b in todas if b not in hechas or hechas[b][0] != t.arbol or hechas[b][1]),
                   key=lambda b: (not (b in hechas and hechas[b][1]), hechas[b][3] if b in hechas else "", b))    # v790 · la que salió mal, la primera
    print("Noche · %d de %d baterías por correr enteras con este código · hasta %d min" % (len(lista), len(todas), minutos))
    firmas = t.firmas()

    def apunta(b, mal, txt, seg, n, y):
        d = next((l.strip() for l in txt.splitlines() if any(m in l for m in _MALAS)), "") if mal else ""
        M.anotar_completa(M.BASE_DATOS, b, t.arbol, mal, d or (_ultima(txt) if mal else ""))
        if not mal:
            M.anotar_pasada(M.BASE_DATOS, b, firmas[b][0], seg, n, y)
    malas = baterias(t, lista, set(), salida, False, apunta, time.time() + minutos * 60)
    print("\n=== Noche %s ===" % ("EN VERDE" if not malas else "EN ROJO: " + ", ".join(malas)))
    return 1 if malas else 0


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    base, salida, sin_suite, extra, sin = "HEAD", None, False, [], set()
    solo, completa, cuantas, minutos, entera = False, False, COPIAS, None, False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--base":
            i += 1
            base = argv[i]
        elif a == "--comprobar":
            return comprobar()
        elif a.startswith("--salida="):
            salida = a.split("=", 1)[1]
        elif a == "--suite-entera":
            entera = True
        elif a == "--sin-suite":
            sin_suite = True
        elif a == "--solo":
            solo = sin_suite = True
        elif a == "--completa":
            completa = True
        elif a.startswith("--copias="):
            cuantas = max(1, int(a.split("=", 1)[1]))
        elif a.startswith("--noche="):
            minutos = int(a.split("=", 1)[1])
        elif a.startswith("--sin="):
            sin.add(a.split("=", 1)[1])
        elif a.startswith("-"):
            print("tanda.py no entiende %s" % a)
            return 2
        else:
            extra.append(a)
        i += 1
    salida = salida or tempfile.mkdtemp(prefix="tanda_")
    os.makedirs(salida, exist_ok=True)
    # ⚠️ Una sola carpeta de lecturas para toda la tanda, suite y baterías: cada rotura repite el
    # guardián, y sin esto cada repetición volvía a pedir las mismas hojas. Datos reales: se borra.
    _cache = tempfile.mkdtemp(prefix="tanda_hoja_")
    atexit.register(shutil.rmtree, _cache, ignore_errors=True)
    os.environ["COPEX_CACHE_HOJA"] = _cache
    t0 = time.time()
    if minutos is not None:
        return noche(minutos, cuantas, salida)
    print("Tanda · base %s · salidas en %s" % (base, salida))
    print(_noche_dice())
    taller = Taller(cuantas)
    c1 = taller.copias[0]

    if not sin_suite:
        env = entorno(True, c1)
        env.update(COPEX_VERDES=str(taller.raiz / "verdes.json"), TEMP=str(taller.temporal(c1)), TMP=str(taller.raiz / ("tmp_" + c1.name)))
        dia, antes, leidos = M.ultima_suite(M.BASE_DATOS)
        vale = dia >= time.strftime("%Y-%m-%d", time.localtime(time.time() - DIAS_ENTERA * 86400))
        corta, cambia = suite_corta(taller.patron, antes if vale and not entera and not completa else {}, taller.fichas, leidos)
        cod, txt, seg = correr("run_suite", salida, env, c1, *(["--solo=" + ",".join(sorted(corta))] if corta else []))
        taller.limpiar(c1)
        print("\n1. Suite%s (%s)" % (" CORTA" if corta else "", _reloj(seg)))
        if corta:
            print("  %d guardianes: la app es la misma que pasó ENTERA el %s; solo ha cambiado %s"
                  % (len(corta), dia[:16], ", ".join(sorted(Path(x).name for x in cambia))[:200] or "nada"))
        for l in txt.splitlines():
            if l.startswith(("===", "  ROJO", "  ROTO", "  Hoja real", "  ⚠️")):
                print("  " + l[:150])
        if cod != 0:
            print("\n⚠️ LA SUITE ESTÁ EN ROJO: no se corren las baterías.")
            return 1
        M.anotar_verde(M.BASE_DATOS, taller.arbol, "suite")
        if not corta:                       # ⚠️ se compara siempre con una ENTERA: dos cortas seguidas no se fían una de otra
            leidos = taller.raiz / "leidos.json"
            M.anotar_suite(M.BASE_DATOS, taller.fichas, json.loads(leidos.read_text(encoding="utf-8")) if leidos.is_file() else {})

    _nuevas = set(BA.nuevas(base))
    firmas, hechas = taller.firmas(), M.pasadas(M.BASE_DATOS)
    if solo:
        lista = [b for b in extra if b in firmas]
    else:
        lista = [b for b, (f, _) in firmas.items() if b in extra or completa or f not in hechas.get(b, ())]
    lista = [b for b in lista if b not in sin]
    # La más larga, la primera: la última en acabar no se queda sola
    lista.sort(key=lambda b: (b not in _nuevas, -firmas[b][1]))
    print("\n2. Baterías: %d de %d (%d nuevas, sin corte) · %d a la vez" % (
        len(lista), len(firmas), len(_nuevas & set(lista)), len(taller.copias)))

    def apunta(b, mal, txt, seg, n, y):
        if not mal:
            M.anotar_pasada(M.BASE_DATOS, b, firmas[b][0], seg, n, y)
    malas = baterias(taller, lista, _nuevas, salida, not completa, apunta)

    cod, txt, seg = correr("check_anclas_roturas", salida, entorno(False, c1), c1)
    print("\n3. Anclas: %s" % ("ok" if cod == 0 else "MAL"))
    for l in txt.splitlines():
        if "vivas" in l or "FALLO" in l:
            print("  " + l.strip()[:120])
    if cod != 0:
        malas.append("check_anclas_roturas")

    if not malas and not solo and not sin:
        M.anotar_verde(M.BASE_DATOS, taller.arbol, "baterias")
    _d = C.diferencia_con(C.REPO, taller.patron)
    if _d:
        print("\n⚠️ El código ha cambiado desde que empezó: esto NO prueba lo que hay ahora en %s"
              % ", ".join(Path(x).name for x in _d[:12]))
    print("\n=== Tanda %s · %s ===" % ("EN VERDE" if not malas else "EN ROJO: " + ", ".join(malas),
                                       _reloj(time.time() - t0)))
    return 0 if not malas else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
