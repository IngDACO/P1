# -*- coding: utf-8 -*-
"""Bateria de roturas de v614 (un email que no es un email no cuenta como contacto). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE
de tiempo (v522). Cada rotura es una LISTA de cambios (v526); el 4º campo, el guardián que la caza.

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
G = "verif_v614"
NT = "core/notify.py"
APPF = "app.py"
AD = "core/admin_digest.py"
AU = "core/auth_ui.py"
PU = "core/projects_ui.py"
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
    ("⚠️ «driver 1» vuelve a contar como email (la regla solo mira que no esté vacío)", NT,
     [('    return bool(e) and bool(auth.revisar_email(e).get("ok"))\n', '    return bool(e)\n')]),
    ("un email vacío cuenta (`revisar_email` da ok al vacío)", NT,
     [('    return bool(e) and bool(auth.revisar_email(e).get("ok"))\n',
       '    return bool(auth.revisar_email(e).get("ok"))\n')]),
    ("⚠️ una errata probable invalida el email (demasiado estricta: dejaría fuera a quien sí recibe)", NT,
     [('    return bool(e) and bool(auth.revisar_email(e).get("ok"))\n',
       '    return bool(e) and bool(auth.revisar_email(e).get("ok")) and not auth.revisar_email(e).get("sugerencia")\n')]),
    ("⚠️ la regla de contacto vuelve a mirar solo que no esté vacío", NT,
     [('    if not email_campo_ok(u):\n        return False\n',
       '    if not str(u.get("Email", "")).strip():\n        return False\n')]),
    ("⚠️ la puerta vuelve a mirar solo que no esté vacío", APPF,
     [('    _has_mail = notify.email_campo_ok(_rec)\n',
       '    _has_mail = bool(str(_rec.get("Email", "")).strip())\n')]),
    ("a quien tiene un email que no es correo se le dice «te falta el email»", APPF,
     [('        elif _falta_mail and str(_rec.get("Email", "")).strip():\n', '        elif False:\n')]),
    ("el aviso al asignar vuelve a «Without an email»", PU,
     [('**Without a valid email:**', '**Without an email:**')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           NT, [('def email_campo_ok(u) -> bool:\n', 'def email_campo_ok(u) -> bool:   # (control)\n')])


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
