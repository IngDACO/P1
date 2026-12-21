# -*- coding: utf-8 -*-
"""Bateria de roturas de v762 (informes de Codex del 21/12, A4 + A5 + A11: las cotas con sus decimales en las cinco
herramientas, los números que no son finitos y lo de cada herramienta: el sentido de Plumb, su ficha, el hidráulico de
Buffers, el lector de «435.5 −5/0», Belting y Rails caso 1).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una cota que el plano no dice, un «$nan» o un «−inf» guardado, mover
las plomadas al revés, una ficha que da por buena una obra que no encaja y un corte de buffer con el HKP mal leído.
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
G = "verif_v762"
TOPE_S = 900
NU = "core/num.py"
TS = "core/tool_save_ui.py"
PL = "core/plumb_ui.py"
PM = "core/plumb.py"
RC = "core/rail_cut_ui.py"
RM = "core/rail_cut.py"
BC = "core/buffer_cut_ui.py"
BM = "core/buffer_cut.py"
BE = "core/belting_ui.py"
BL = "core/belting.py"
DG = "core/diagrams.py"
RP = "core/report.py"
SV = "core/survey_ui.py"
XS = "extractors/schindler.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── A5 · no finitos ──
    ("⚠️ `num()` devuelve el NaN tal cual (los «$nan» de cotizaciones, facturas y reclamaciones)", NU,
     [('        return f if f == f and f not in (float("inf"), float("-inf")) else default', '        return f')]),
    ("⚠️ Rails toma «inf» / «1e309» como una lectura (−inf en la tabla y el PDF)", RC,
     [('    return f if finito(f) else None', '    return None if f != f else f')]),
    ("Rails no dice qué celda no es un número (lo cuenta como «Fill in»)", RC,
     [('            _malas = [(i, k) for i, r in enumerate(rows) for k in _R4 if _no_es_numero(r[k])]',
       '            _malas = []')]),
    ("⚠️ `render_guardar` ofrece el PDF y el guardado con un no finito", TS,
     [('    _mal = no_finitos(datos)\n    if _mal:', '    _mal = no_finitos(datos)\n    if False and _mal:')]),
    # ── A4 · cotas ──
    ("⚠️ `cota` pierde la centésima («36.01 > 36» vuelve a ser «36.0 > 36.0»)", NU,
     [('    if minimo <= 1 and round(r, 1) == r:', '    if minimo <= 1:')]),
    ("Buffers: `_mm` vuelve a redondear al milímetro", BM,
     [('    return cota(v)                         # v762 · A4: los decimales que tiene, hasta 2 (`num.cota`)',
       '    return f"{float(v):.0f}"')]),
    ("Rails: `_m1` pierde la centésima", RM,
     [('    return cota(v, 1)                      # v762 · A4: y el 2º decimal si lo hay', '    return f"{float(v):.1f}"')]),
    ("Plumb: `_n` pierde la centésima", PM, [('    return cota(v, 1)\n', '    return f"{float(v):.1f}"\n')]),
    ("Plumb: `_n0` vuelve a redondear al milímetro («2000 vs 2000, +0 mm»)", PM,
     [('    return cota(v)\n', '    return f"{float(v):.0f}"\n')]),
    ("Diagramas: `_mm` vuelve a redondear al milímetro", DG, [('    return cota(v)\n', '    return f"{float(v):.0f}"\n')]),
    ("Belting: `mm_txt` vuelve a redondear al milímetro", BL,
     [('    return cota(x if x not in (None, "") else 0)', '    return f"{float(x or 0):.0f}"')]),
    ("⚠️ Buffers: la cifra del HKP vuelve a «436 mm (drawing)» con 435.5", BC,
     [("""f"{cota(res['HKP'])} mm", "cpx_bc_dibujo"),""", """f"{res['HKP']:.0f} mm", "cpx_bc_dibujo"),""")]),
    ("⚠️ Belting: la fórmula resta 280 con sumandos que dan 280.5", BE,
     [("c=cota(_hgp + _hq / 1000.0, 1))", 'c=f"{_hgp + _hq / 1000.0:.0f}")')]),
    ("el informe del Survey vuelve a «TKSW = 965 mm» con un «:.0f»", RP,
     [('f"    TKSW    = {cota(tksw)} mm   (front wall -> rail centre)",',
       'f"    TKSW    = {tksw:.0f} mm   (front wall -> rail centre)",')]),
    ("el aviso «BS does not add up» del Survey vuelve a «+0 mm»", SV,
     [("c=cota(_bs['dif'], signo=True)))   # v762 · A4", """c=f"{_bs['dif']:+.0f}"))""")]),
    ("Plumb: la tabla por ascensor vuelve al décimo (la suma impresa no cuadra)", PL,
     [('            "di+DBP+dd": round(cierre, 2),', '            "di+DBP+dd": round(cierre, 1),')]),
    # ── A11 · Plumb ──
    ("⚠️ Plumb: el sentido vuelve a ser el lado Z (mover las plomadas al revés)", PL,
     [('    return "R" if _x > 0 else "L" if _x < 0 else ""',
       '    return str((disp or {}).get("z_side", "")) if _x else ""')]),
    ("Plumb: con 0 dice «move 0.0 mm left»", PL,
     [('    return "R" if _x > 0 else "L" if _x < 0 else ""', '    return "R" if _x > 0 else "L"')]),
    ("Plumb: el aviso de pantalla vuelve a `z_side`", PL,
     [("s=_lado(_sentido(disp)), o=_lado(disp['omega_side'])))", "s=_lado(disp['z_side']), o=_lado(disp['omega_side'])))")]),
    ("⚠️ Plumb: la ficha dice «CHECK» aunque no encaje", PM,
     [('    _nofit = bool(_disp.get("fuera_rango"))', '    _nofit = False')]),
    # ── A11 · Buffers ──
    ("Buffers: «(drawing)» aunque el HKP se haya tecleado", BC,
     [("firma=_ahora, del_plano=_es_del_plano(hkp, _plano, _kd, _cw))", "firma=_ahora, del_plano=True)")]),
    ("Buffers hidráulico: «Cutting diagram» otra vez", BC,
     [('        st.subheader(t(":material/architecture: Shims diagram") if _rhyd else t(":material/architecture: Cutting diagram"))',
       '        st.subheader(t(":material/architecture: Cutting diagram"))')]),
    ("Buffers hidráulico: el PDF «Buffer cutting» otra vez", BC,
     [('        d("Buffer shims") if _rhyd else d("Buffer cutting"),       # v762 · A11', '        d("Buffer cutting"),')]),
    ("⚠️ el lector vuelve a leer HKP 5 de «435.5 -5/0»", XS,
     [(r'_VAL_TOL = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)(?:\s*[-+\u2212\u2013]\s*|\s+)\d+(?:\.\d+)?\s*/\s*[-+\u2212\u2013]?\s*\d*(?:\.\d+)?")',
       r'_VAL_TOL = re.compile(r"(\d+)\s*[-+]?\d+\s*/\s*[-+]?\d*")')]),
    # ── A11 · Belting ──
    ("Belting caso I: HQ en metros pasa sin aviso", BE, [('        if 0 < medida(hq) < 1000:', '        if False:')]),
    ("⚠️ Belting caso II: una tolerancia mayor que el HGP calcula (mínimo negativo)", BE,
     [('        if medida(tol) > 0 and medida(hgp2) > 0 and medida(tol) >= medida(hgp2):', '        if False:')]),
    ("Belting caso II: el PDF sin el aviso de los ascensores en negativo", BE,
     [('        notas=([d("WARNING: {x}", x=_aviso_neg)] if _aviso_neg else []) + [_formula2, _de_e,',
       '        notas=[_formula2, _de_e,')]),
    # ── A11 · Rails caso 1 ──
    ("Rails caso 1: L en metros calcula", RC, [('            _en_m = [i for i, x in enumerate(L_list) if 0 < x < 1000]',
                                               '            _en_m = []')]),
    ("Rails caso 1: los datos guardados sin la composición", RC,
     [('datos=dict(res, n2500=_e["n2500"], n5000=_e["n5000"]),   # v762 · AZL05', 'datos=res,')]),
    ("Rails caso 1: el resumen guardado sin la composición (dos pilas distintas, «Saved» igual)", RC,
     [("""m=f"{_e['n2500']}×2500 + {_e['n5000']}×5000", x=", ".join(""", 'm="", x=", ".join(')]),
    ("Rails caso 1: un corte mayor que un riel entero no avisa", RC,
     [('abs(float(x.get("CutRCW") or 0))) > _largo]', 'abs(float(x.get("CutRCW") or 0))) > _largo * 100]')]),
    ("Rails caso 1: el aviso del corte de más, solo en pantalla (no en el PDF)", RC,
     [('                notas=([d("WARNING: {x}", x=_aviso_largo)] if _aviso_largo else []) + [', '                notas=[')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           NU, [('def finito(v) -> bool:', 'def finito(v) -> bool:  # control')])


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel)
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in txt
    for viejo, nuevo in cambios:
        if crlf:
            viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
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
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
