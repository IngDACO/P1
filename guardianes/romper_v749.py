# -*- coding: utf-8 -*-
"""Bateria de roturas de v749 (lo visto al medir v748: las etiquetas que cambian, quién ve una revisión anterior y el
aviso al borrar una revisión).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un filtro, una credencial o un ascensor elegidos que se pierden en
el clic siguiente sin avisar, decir que el campo ve una revisión que no ve, o un aviso de borrado que nombra la que se
queda.
(«asignar aunque la opción ya no esté» no es rotura: Streamlit vuelve a la primera igual, medido en AppTest y en la
mini-app; por eso el ayudante no lo mira.)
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
G = "verif_v749"
TOPE_S = 600
UC = "core/ui_common.py"
PU = "core/projects_ui.py"
AU = "core/auth_ui.py"
PL = "core/plumb_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── el ayudante ──
    ("⚠️ el ayudante no asigna (la caja cerrada se queda con la etiqueta vieja)", UC,
     [("        if clave in ss:\n            ss[clave] = ss[clave]", "        if clave in ss:\n            pass")]),
    ("el ayudante no guarda la firma: asigna en cada pasada", UC,
     [("            ss[clave] = ss[clave]\n        ss[marca] = firma", "            ss[clave] = ss[clave]\n        pass")]),
    # ── los tres selectores ──
    ("⚠️ Files · Type sin el ayudante", PU,
     [('    ui.etiquetas_al_dia(f"arch_t_{pid}", tipos, _tlabel)\n', "")]),
    ("⚠️ Files · Type con OTRA etiqueta en el ayudante (no ve el recuento)", PU,
     [('    ui.etiquetas_al_dia(f"arch_t_{pid}", tipos, _tlabel)', '    ui.etiquetas_al_dia(f"arch_t_{pid}", tipos, str)')]),
    ("⚠️ la credencial sin el ayudante", AU,
     [('            ui.etiquetas_al_dia(f"{key_prefix}_eselid", list(idmap), _etq_cred)\n', "")]),
    ("la plomada sin el ayudante", PL,
     [('    _ui.etiquetas_al_dia("plb_sel_e", list(range(1, n + 1)), _et)\n', "")]),
    ("la plomada con OTRA clave en el ayudante", PL,
     [('    _ui.etiquetas_al_dia("plb_sel_e", list(range(1, n + 1)), _et)',
       '    _ui.etiquetas_al_dia("plb_sel", list(range(1, n + 1)), _et)')]),
    # ── quién ve una revisión anterior ──
    ("⚠️ una revisión anterior dice otra vez «Visible to field»", PU,
     [('_TIPO_LABEL.get(_tp, _tp or t("other")), _quien_ve_antes(_tp), _por,',
       '_TIPO_LABEL.get(_tp, _tp or t("other")), _quien_ve(_tp), _por,')]),
    ("todas las anteriores «Office only»", PU,
     [('    return t("Field sees it only if made current") if str(tipo) in _CAMPO_VER else t("Office only")',
       '    return t("Office only")')]),
    # ── el aviso al borrar una revisión ──
    ("⚠️ el aviso de borrar una revisión vuelve a ««x» deleted.» a secas", PU,
     [('                if _pend.get("antes"):\n                    flash.exito(t("Rev {r} of «{x}» deleted.',
       '                if False:\n                    flash.exito(t("Rev {r} of «{x}» deleted.')]),
    ("el aviso nombra la revisión que VUELVE, no la borrada", PU,
     [('                                  r=_pend.get("letra") or _pend.get("rev") or "?",',
       '                                  r=_pend["antes"],')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PU, [("    # v749 · el recuento cambia al subir o borrar:", "    # v749 · (c) el recuento cambia al subir o borrar:")])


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
