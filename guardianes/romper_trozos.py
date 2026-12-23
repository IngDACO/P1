# -*- coding: utf-8 -*-
"""Batería de roturas de «una rotura contra su sección» (24/12/2026): `verif_trozos` contra piezas ROTAS.
Rompe GUARDIANES, no la app. ⚠️ Verde de BASE primero (v459). Con TOPE de tiempo (v522).

⚠️ Las marcadas son las que dejarían pasar por cazada una rotura que el guardián no ve.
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
    # ── cuándo se fía de una sección ──
    ("⚠️ no se mira la sección sin la rotura", M, [("        vale = r.returncode == 0 and sola == entera\n", "        vale = True\n")]),
    ("⚠️ sola en rojo sin romper nada, y vale", M, [("        vale = r.returncode == 0 and sola == entera\n", "        vale = sola == entera\n")]),
    ("⚠️ sola comprueba menos, y vale", M, [("        vale = r.returncode == 0 and sola == entera\n", "        vale = r.returncode == 0\n")]),
    ("⚠️ sin saber qué dice entero, vale", M,
     [("        if not entera or no_se_parte(self.memoria, malo):\n            return False\n", "        if no_se_parte(self.memoria, malo):\n            return False\n"),
      ("        vale = r.returncode == 0 and sola == entera\n", "        vale = r.returncode == 0 and entera in (None, sola)\n")]),
    ("⚠️ si la sección no la caza, se queda con eso", M,
     [("        if not recordable(r.returncode, sal) or Z.donde(sal, [tit]) != 0:\n", "        if False:\n")]),
    ("⚠️ una sección que muere cuenta como cazada", M,
     [("        if not recordable(r.returncode, sal) or Z.donde(sal, [tit]) != 0:\n", "        if r.returncode == 0:\n")]),
    ("⚠️ la noche y `--completa`, también por secciones", M,
     [("por_seccion(real, a, k, ps, i, g) if e.leer and not extra else", "por_seccion(real, a, k, ps, i, g) if not extra else")]),
    ("⚠️ tras mirarla sin romper, la rotura no vuelve", M, [("                _escribe(self.copia / rel, b, fecha)\n", "                pass\n")]),
    ("la sección se mira CON la rotura puesta", M,
     [("                _escribe(self.copia / rel, self.copias._de_copia(self.patron, self.copia, rel), self.lista[rel][1])\n",
       "                pass\n")]),
    ("⚠️ el guion es el de la copia, que puede ser lo roto", M,
     [('[str(self.patron / "guardianes" / "trozos.py"), ps[i], str(n)]', '[str(self.copia / "guardianes" / "trozos.py"), ps[i], str(n)]')]),
    # ── dónde se caza cada una ──
    ("no se apunta en qué sección se cazó", M, [("            e.situa(g, _texto(r.stdout), time.time() - t, fallada)\n", "            pass\n")]),
    ("cambia de sección y se sigue probando en la vieja", M, [("        if v is None or segundos:  ", "        if v is None:  ")]),
    ("una que no vale se vuelve a mirar en cada tanda", M, [("            no_se_parte(self.memoria, malo, anotar=True)\n", "            pass\n")]),
    ("se intenta aunque no compense", M, [("        return len(suyas) >= 3\n", "        return True\n")]),
    ("…ni se mira lo que tardó cada una", M, [("        if ent and tro:\n", "        if False:\n")]),
    ("la última sección no vale nunca", M,
     [('Z.lineas(sal if k + 1 < len(tits) else sal.replace(Z.MARCA_FIN, ""), [tits[k]], 0)', "Z.lineas(sal, [tits[k]], 0)")]),
    ("lo que dice la suite se pierde", S, [("        if SALIDAS and r.returncode == 0:\n", "        if False:\n")]),
    ("⚠️ …o se guarda también lo de uno en rojo", S, [("        if SALIDAS and r.returncode == 0:\n", "        if SALIDAS:\n")]),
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
