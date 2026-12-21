# -*- coding: utf-8 -*-
"""Bateria de roturas de v596 (Belting: el DSTS con un decimal en todas partes). ⚠️ Verde de BASE
primero (v459) y NO en paralelo con la suite (v455). Anclas en LÍNEA y literales (v570).
`--anclas` solo comprueba que cada ancla casa UNA vez.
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
G = "verif_v596"
BE = "core/belting_ui.py"
BL = "core/belting.py"
TOPE_S = 600

# ⚠️ v597 · Re-ancladas con su razón: el formato vive ahora en `tabla.mm1` (lo usan las cuatro
# herramientas) y `belting._mm` ya no existe — la rotura del diagrama rompía por un NameError, no
# por el formato; ahora devuelve el «21» a pelo.
TB = "core/tabla.py"
ROTURAS = [
    ("⚠️ la columna DSTS vuelve sin formato («21» junto a «21.0»)", BE,
     [('"DSTS (mm)": tabla.mm1(t("DSTS (mm)"))', '"DSTS (mm)": st.column_config.Column(t("DSTS (mm)"))')]),
    # ⚠️ v739 · re-anclada con su razón: `mm1` lleva ahora `width`/`help` (la tabla del belting caso II a 375 px)
    ("…o con otro formato (sin decimal)", TB,
     # v763 · re-anclada: `mm1` es texto a la derecha (las celdas, `cota(v, 1)`); la misma rotura (un número sin decimal)
     [('        return st.column_config.Column(label, width=width, help=help, alignment="right")\n',
       '        return st.column_config.NumberColumn(label, format="%.0f", width=width, help=help)\n')]),
    ("…o pierde su etiqueta (la regla de v579)", TB,
     # v763 · re-anclada: `mm1` es texto a la derecha; la misma rotura (sin etiqueta)
     [('        return st.column_config.Column(label, width=width, help=help, alignment=',
       '        return st.column_config.Column(width=width, help=help, alignment=')]),
    # v762 · re-anclada: las cotas pasan por `num.cota` (A4 de Codex, 21/12) y cambiaron la forma; la misma rotura
    ("⚠️ el diagrama vuelve a «DSTS 21 mm»", BL,
     [("DSTS {cota(dsts, 1)} mm</text>", "DSTS {dsts:.0f} mm</text>")]),
]
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", BE,
           [("def _posicion(dsts) -> str:\n", "def _posicion(dsts) -> str:   # (control)\n")])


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
