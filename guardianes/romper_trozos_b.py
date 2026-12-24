# -*- coding: utf-8 -*-
"""Batería de roturas de las secciones, la otra mitad de `romper_trozos`: `verif_trozos` contra el código ROTO, una a una.
⚠️ Verde de BASE primero (v459). Con TOPE de tiempo (v522).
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
G = "verif_trozos"
TOPE_S = 600
Z = "trozos.py"
M = "memoria_roturas.py"
T = "tanda.py"
S = "run_suite.py"

ROTURAS = [
    # ── lo que huele a red ──
    ("un 429 simulado deja lo cazado sin recordar", M, [("not ajenas(error) - (verde or Counter())", "not ajenas(error)")]),
    ("…porque nadie guarda lo que dice en verde", M, [("        if error and not f.is_file():\n", "        if False:\n")]),
    ("…ni la suite", S, [("            if r.stderr:  ", "            if False:  ")]),
    # ── partir el guardián ──
    ("⚠️ se parte uno que no sale con código", Z, [(" or not any(map(_sale, arbol.body[fin:])):", ":")]),
    ("dos títulos iguales, y se parte", Z, [("len({t for t, _ in tits}) != len(tits) or ", "")]),
    ("lo de una lista por comprensión arrastra otra sección", Z, [("        self._dentro(n, que)\n", "        self._dentro(set(), que)\n")]),
    ("el `for f in …` del final, también", Z, [("            if x.id not in self.pone:\n", "            if True:\n")]),
    ("⚠️ no trae lo que hay que dejar puesto antes", Z,
     [("            nuevas |= {q for q in range(ini, j) if _llama(arbol.body[q]) not in _COMPRUEBAN}\n", "            pass\n")]),
    ("trae también sus comprobaciones", Z, [("if _llama(arbol.body[q]) not in _COMPRUEBAN}", "if True}")]),
    ("lo que el final arrastra cuenta como suyo", Z, [("if i in dentro and i < hasta] + marca\n", "if i in dentro] + marca\n"),
                                                     ("if i in dentro and i >= hasta])\n", "if False])\n")]),
    ("⚠️ una línea buena que nombra un FALLO lo es", Z,
     [('    return t == "FALLO" or t.startswith(("FALLO ", "FALLO:"))\n', '    return "FALLO" in linea\n')]),
    ("no importa lo de la carpeta del guardián", Z, [("    sys.path[0], sys.argv = os.path.dirname(ruta), ", "    sys.argv = ")]),
    ("⚠️ …ni se llama como él (el corte no lo reconoce)", Z, [("os.path.dirname(ruta), [ruta] + argv[2:]\n", "os.path.dirname(ruta), sys.argv\n")]),
    # ── el disco ──
    ("⚠️ lo de solo lectura se queda para siempre", "copias.py", [("    shutil.rmtree(ruta, onexc=abre)\n", "    shutil.rmtree(ruta, ignore_errors=True)\n")]),
    ("lo de un guardián cortado se queda en el temporal del PC", T,
     [('COPEX_RED=str(red),\n                       TEMP=str(taller.temporal(c)), TMP=str(taller.raiz / ("tmp_" + c.name)))\n', "COPEX_RED=str(red))\n")]),
    ("…y en el de la copia", T, [("            taller.temporal(c)\n            n, y, sola", "            n, y, sola")]),
    ("⚠️ se borra la carpeta de una tanda que sigue corriendo", T, [("        if not _vivo(pid):\n", "        if True:\n")]),
    ("lo de una tanda parada no lo borra nadie", T, [("        if not _vivo(pid):\n", "        if False:\n")]),
]
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", Z,
           [('_LIMPIAN = ("rmtree"', '# (control)\n_LIMPIAN = ("rmtree"')])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.normpath(os.path.join(SCRW, rel))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if corre() is not True:
        print("⚠️ el guardian YA esta rojo: la tanda saldria «cazada» sin probar nada")
        sys.exit(1)
    print("0. Verde de base: ok", flush=True)
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg), flush=True)
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        cazadas += r is False
        print("  %s %s" % ("CAZADA  " if r is False else "COLGADA " if r is None else "ESCAPADA", desc), flush=True)
        if r is not False:
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok      " if r is True else "ESCAPADA", desc))
    if r is not True:
        malas.append(desc)
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
