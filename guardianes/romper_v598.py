# -*- coding: utf-8 -*-
"""Bateria de roturas de v598 (un toque en la celda elige la fila en toda la app). ⚠️ Verde de BASE
primero (v459) y NO en paralelo con la suite (v455). Anclas en LÍNEA y literales (v570). `--anclas`
solo comprueba que cada ancla casa UNA vez.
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
G = "verif_v598"
PU = "core/projects_ui.py"
AU = "core/auth_ui.py"
IU = "core/inventory_ui.py"
LU = "core/library_ui.py"
TOPE_S = 600
_LEE8 = ('        _s = _ev.selection        # v598 · la fila de la CELDA tocada (o la de la casilla)\n'
         '        _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])\n')
_LEE4 = ('    _s = _ev.selection            # v598 · la fila de la CELDA tocada (o la de la casilla)\n'
         '    _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])\n')

ROTURAS = [
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ la cartera vuelve a `single-row` (tocar el nombre solo enmarca)", PU,
     [('        on_select="rerun", selection_mode="single-cell", key=_clave_t,\n',
       '        on_select="rerun", selection_mode="single-row", key=_clave_t,\n')]),
    ("…o lee solo `.rows` (en `single-cell`, el toque no hace nada)", PU,
     [(_LEE8, "        _sr = list(_ev.selection.rows)\n")]),
    ("People vuelve a `single-row`", AU,
     # v756 · re-anclada: el toque va a un callback (#10) y la clave en `_clave_gu`; la misma rotura
     [('                       selection_mode="single-cell",\n'
       '                       key=_clave_gu,',
       '                       selection_mode="single-row",\n'
       '                       key=_clave_gu,')]),
    ("…o lee solo `.rows`", AU, [(_LEE8, "        _sr = list(_ev.selection.rows)\n")]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("Inventory vuelve a `single-row`", IU,
     # v599 · re-anclada: la tabla va ahora dentro del bloque al que bajan las cifras
     [('            on_select="rerun", selection_mode="single-cell", key=_clave_t,\n',
       '            on_select="rerun", selection_mode="single-row", key=_clave_t,\n')]),
    ("…o lee solo `.rows`", IU, [(_LEE4, "    _sr = list(_ev.selection.rows)\n")]),
    # (v604 · re-ancladas: la tabla va dentro de su bloque y su clave lleva generación)
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("Library vuelve a `single-row`", LU,
     [('on_select="rerun", selection_mode="single-cell",\n                           key=edicion.de_filas("lib_tbl_%d" % _gen',
       'on_select="rerun", selection_mode="single-row",\n                           key=edicion.de_filas("lib_tbl_%d" % _gen')]),
    ("…o lee solo `.rows`", LU,
     [('        _s = _ev.selection            # v598 · la fila de la CELDA tocada (o la de la casilla)\n'
       '        _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])\n',
       "        _sr = list(_ev.selection.rows)\n")]),
    ("⚠️ el ayudante `_tabla_abre_obra` lee solo `.rows` (tres tablas de Expenses y Contacts mudas)", PU,
     [('    _f = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])\n',
       '    _f = list(getattr(_s, "rows", None) or [])\n')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("otra tabla de la app vuelve a `single-row` (Quotes): la vigila el barrido", "core/quotes_ui.py",
     [('selection_mode="single-cell", key=edicion.de_filas(f"cot_tbl_{_gen}"',
       'selection_mode="single-row", key=edicion.de_filas(f"cot_tbl_{_gen}"')]),
]
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", LU,
           # (v604 · re-anclado: `_tabla` recibe también las páginas y projects_ui)
           [("def _tabla(items, pags, _PU):\n", "def _tabla(items, pags, _PU):   # (control)\n")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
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
    if "--anclas" in sys.argv:
        _m = 0
        for desc, rel, cambios in ROTURAS + [CONTROL]:
            txt = io.open(os.path.join(RAIZ, rel.replace("/", os.sep)), encoding="utf-8", newline="").read()
            for viejo, _ in cambios:
                if txt.count(viejo) != 1:
                    _m += 1
                    print("  x%d  %s" % (txt.count(viejo), desc))
        print("anclas: %d mal de %d roturas" % (_m, len(ROTURAS) + 1))
        sys.exit(1 if _m else 0)
    if not corre():
        print("⚠️ %s YA esta rojo: la tanda no probaria nada" % G)
        sys.exit(1)
    print("0. %s verde de base" % G)
    cazadas = total = 0
    for desc, rel, cambios in ROTURAS:
        _ok, bak, p, det = aplica(rel, cambios)
        if _ok is None:
            print("  ??      ancla %s -> %s" % (det, desc))
            continue
        total += 1
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)   # ⚠️ SIEMPRE
        cazadas += (verde is False)
        print("  %s %s" % ("CAZADA  " if verde is False else "ESCAPADA", desc), flush=True)
    _ok, bak, p, det = aplica(*CONTROL[1:])
    try:
        control_ok = corre() is True
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok     " if control_ok else "MAL    ", CONTROL[0]))
    print("\n=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(0 if cazadas == total == len(ROTURAS) and control_ok else 1)
