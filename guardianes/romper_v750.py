# -*- coding: utf-8 -*-
"""Bateria de roturas de v750 (una batería se protege sola: `bateria_segura.py`).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una batería importada o con una opción que no entiende que corre
entera, una batería lanzada sola que corre SIN el arnés (escrituras reales), o una batería sin su guarda.
(verif_v750 no lanza nunca una batería que no empiece por la guarda: las roturas que se la quitan no la hacen correr.)
"""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v750"
TOPE_S = 600
BS = "../guardianes/bateria_segura.py"
BA = "../guardianes/baterias_afectadas.py"
GUARDA = '__import__("bateria_segura").proteger(__name__, __file__)\n'


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── la guarda ──
    ("⚠️ importada, la batería corre", BS,
     [('    if nombre != "__main__":\n        raise ImportError(', '    if False:\n        raise ImportError(')]),
    ("⚠️ una opción que no entiende ya no la para", BS,
     [('    if raras:\n        print("PARADA: %s no entiende', '    if False:\n        print("PARADA: %s no entiende')]),
    ("«--x=3» se busca entero (una opción que sí entiende, rara)", BS,
     [('a.startswith("-") and a.split("=", 1)[0] not in fuente', 'a.startswith("-") and a not in fuente')]),
    ("⚠️ cree que el arnés está siempre: sola, corre sin él", BS,
     [("        return bool(f) and Path(f).resolve().parent == ARNES", "        return True")]),
    ("no ve el arnés nunca (dentro de la tanda se relanzaría)", BS,
     [("        return bool(f) and Path(f).resolve().parent == ARNES", "        return False")]),
    ("⚠️ se relanza SIN el arnés", BS,
     [('(str(ARNES), os.environ.get("PYTHONPATH"))', '(os.environ.get("PYTHONPATH"),)')]),
    ("se relanza sin apuntar la red (no sabría qué intentó escribir)", BS,
     [('PYTHONIOENCODING="utf-8", COPEX_RED=red, **{', 'PYTHONIOENCODING="utf-8", **{')]),
    ("ya relanzada sin el arnés, se relanza otra vez (bucle)", BS,
     [("    if os.environ.get(_RELANZADA):\n        print(", "    if False:\n        print(")]),
    ("⚠️ no avisa del código que dejó cambiado", BS,
     [('    if cambiados:\n        lineas.append("⚠ %s DEJÓ', '    if False:\n        lineas.append("⚠ %s DEJÓ')]),
    ("no dice lo que intentó escribir", BS,
     [("    if bloqueadas:\n        lineas.append(", "    if False:\n        lineas.append(")]),
    # v756 · la lista salió a `_ficheros()` (la comparte `con_crlf`): la línea es la misma y la rotura, la misma
    ("la huella no cuenta la guarda", BS,
     [('    fs += [f for f in AQUI.glob("*.py") if not f.name.startswith("_")]',
       '    fs += [f for f in AQUI.glob("*.py") if not f.name.startswith(("_", "bateria_segura"))]')]),
    # ── las baterías ──
    ("⚠️ una batería sin la guarda", "../guardianes/romper_v633.py",
     [(GUARDA, "")]),
    ("la guarda detrás de un import (ese import ya corrió)", "../guardianes/romper_v516.py",
     [(GUARDA, ""), ("import io\n", "import io\n" + GUARDA)]),
    # ── baterias_afectadas ──
    ("cualquier cambio de una batería pasa por «solo la guarda»", BA,
     [("    return all(0 < l <= len(texto) and texto[l - 1].strip() == GUARDA for l in lineas)", "    return True")]),
    ("la guarda sola vuelve a contar como cambio (las 259 otra vez)", BA,
     [('                 if k.startswith("guardianes/") and not solo_la_guarda(k, v)}',
       '                 if k.startswith("guardianes/")}')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           BS, [("        # ⚠️ Son datos reales (las hojas leídas)", "        # ⚠️ (c) Son datos reales (las hojas leídas)")])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle). Respeta el final de línea del fichero."""
    p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in bak
    for viejo, nuevo in cambios:
        if crlf:
            viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if "--anclas" in sys.argv:
        _malas = 0
        for desc, rel, cambios in ROTURAS + [CONTROL]:
            p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
            txt = io.open(p, encoding="utf-8", newline="").read()
            for viejo, _ in cambios:
                if txt.count(viejo) != 1:
                    _malas += 1
                    print("  x%d  %s" % (txt.count(viejo), desc))
        print("anclas: %d malas de %d roturas" % (_malas, len(ROTURAS) + 1))
        sys.exit(1 if _malas else 0)
    print("0. Verde de base")
    if not corre():
        print("  MAL    el guardián NO está en verde sin roturas: no se sigue")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (cada una debe ponerlo ROJO)")
    cazadas, total, saltadas, colgadas = 0, len(ROTURAS), [], []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, det = aplica(rel, cambios)
        if ok is None:
            saltadas.append(desc)
            print("  ??       %s  (ancla %s)" % (desc, det))
            continue
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        if not verde:
            cazadas += 1
        print("  %s %s" % ("CAZADA  " if not verde else "ESCAPADA", desc))

    print("")
    print("2. Control (debe seguir VERDE)")
    _d, _r, _c = CONTROL
    _ok, bak, p, det = aplica(_r, _c)
    control_ok = False
    if _ok is None:
        print("  ??      ancla del control %s" % det)
    else:
        try:
            control_ok = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        print("  %s %s" % ("ok     " if control_ok else "MAL    ", _d))

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado"
              % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGARON el guardian (tope %d s): no son detecciones"
              % (len(colgadas), TOPE_S))
    sys.exit(0 if cazadas == total and not saltadas and not colgadas and control_ok else 1)
