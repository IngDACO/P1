# -*- coding: utf-8 -*-
"""Batería de roturas de «una rotura contra su sección» (24/12/2026): `verif_trozos` contra piezas ROTAS.
Rompe GUARDIANES, no la app. ⚠️ Verde de BASE primero (v459). Con TOPE de tiempo (v522).

⚠️ Las marcadas son las que dejarían pasar por cazada una rotura que el guardián no ve.
⚠️ v784 · en dos mitades, para que corran a la vez (era la batería más lenta: 43 min): la otra, `romper_trozos_b`.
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
