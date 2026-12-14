# -*- coding: utf-8 -*-
"""Bateria de roturas de v612 (las etiquetas que distinguen dos lecciones iguales; el aviso del
duplicado). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de
tiempo (v522). Cada rotura es una LISTA de cambios (v526).

⚠️ Anclas en LÍNEA y literales: check_anclas_roturas no lee variables (v570).
`--anclas` solo comprueba que cada ancla casa UNA vez; un argumento suelto filtra roturas.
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
G = "verif_v612"
DLU = "core/daily_log_ui.py"
TOPE_S = 600


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    ("una regla sale como aprendida", DLU,
     [('    if str(r.get("Kind", "")) == MEM.REGLA:\n        tipo = t("rule")\n',
       '    if False:\n        tipo = t("rule")\n')]),
    ("sin las veces que se rechazó", DLU,
     [('        tipo = (t("learned {c}× · rejected {x}×", c=c, x=x) if x else t("learned {c}×", c=c))\n',
       '        tipo = t("learned {c}×", c=c)\n')]),
    ("⚠️ sin la HORA del olvido (dos olvidadas del mismo día, iguales)", DLU,
     [('(" " + _u[11:16] if len(_u) >= 16 else "")', '""')]),
    ("⚠️ «Forget these» vuelve a «frase → actividad» a secas", DLU,
     [('            _mias = {str(r["ID"]): _etq_leccion(r) for r in _l\n',
       '            _mias = {str(r["ID"]): "«%s» → %s" % (r["Phrase"], r["Activity"]) for r in _l\n')]),
    ("«Restore these» sin decir cuándo se olvidó", DLU,
     [('            _rec = {str(r["ID"]): _etq_leccion(r, olvidada=True) for r in _olv}\n',
       '            _rec = {str(r["ID"]): _etq_leccion(r) for r in _olv}\n')]),
    ("⚠️ el aviso del duplicado vuelve a «learned again… they are»", DLU,
     [('                    "Already back in the memory (learned or taught again after it was forgotten), "\n'
       '                    "so left as is: {r}.", r=rep)\n',
       '                    "{r} already back in the memory (learned again since), left as they are.", r=rep)\n')]),
    ("un número raro en la hoja revienta la etiqueta", DLU,
     [('        return int(float(str(v or 0)))\n    except ValueError:\n        return 0\n',
       '        return int(float(str(v or 0)))\n    except TypeError:\n        return 0\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           DLU, [('def _veces(v) -> int:\n', 'def _veces(v) -> int:   # (control)\n')])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle)."""
    p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    _filtro = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--anclas" in sys.argv:
        _m = 0
        for r in ROTURAS + [CONTROL]:
            desc, rel, cambios = r[:3]
            txt = io.open(os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep))),
                          encoding="utf-8", newline="").read()
            for viejo, _ in cambios:
                if txt.count(viejo) != 1:
                    _m += 1
                    print("  x%d  %s  <- %s" % (txt.count(viejo), desc, viejo[:60]))
        print("anclas: %d mal de %d roturas" % (_m, len(ROTURAS) + 1))
        sys.exit(1 if _m else 0)

    _rot = [r for r in ROTURAS if not _filtro or any(f in r[0] for f in _filtro)]
    print("0. Verde de base")
    for _g in sorted({r[3] if len(r) > 3 else G for r in _rot} | {G}):
        _base = corre(_g)
        if not _base:
            print("   ⚠️ %s YA esta %s: la tanda saldria «cazada» sin probar nada"
                  % (_g, "COLGADO" if _base is None else "rojo"))
            sys.exit(1)
        print("   %s verde" % _g)

    print("")
    print("1. Roturas (cada una debe ponerse ROJA)")
    cazadas = total = 0
    saltadas, colgadas = [], []
    for r in _rot:
        desc, rel, cambios = r[:3]
        _g = r[3] if len(r) > 3 else G
        _ok, bak, p, det = aplica(rel, cambios)
        if _ok is None:
            print("  ??      ancla %s en %s -> %s" % (det, rel, desc))
            saltadas.append(desc)
            continue
        total += 1
        try:
            verde = corre(_g)
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)   # ⚠️ SIEMPRE
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        cazadas += (not verde)
        print("  %s %s%s" % ("CAZADA  " if not verde else "ESCAPADA", desc,
                             "" if _g == G else "  [%s]" % _g), flush=True)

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
