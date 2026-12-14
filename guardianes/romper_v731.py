# -*- coding: utf-8 -*-
"""Batería de roturas de v731 (lo visto midiendo v730: el avance que aún redondeaba a 0 en la cabecera de la obra y en
otros 11 sitios, `pct_tabla` en las tablas, el «<1» escapado en el SVG del cronograma, y los totales de Quotes con
céntimos que partían la cifra: `ancho_cifras` + `kpi_row(minimo=)`).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v731"
TOPE_S = 600
NU = "core/num.py"
PU = "core/projects_ui.py"
OU = "core/operaciones_ui.py"
CU = "core/clientes_ui.py"
QU = "core/quotes_ui.py"
SU = "core/stage_progress_ui.py"
SC = "core/schedule.py"
AD = "core/admin_digest.py"
TH = "core/theme.py"

ROTURAS = [
    # ── el helper de las tablas ──
    ("`pct_tabla`: 0,5 vuelve a «0» en una tabla", NU,
     [("    if 0 < x < 1:\n        return 1\n", "")]),
    ("`pct_tabla`: 99,6 vuelve a «100» sin estar terminada", NU,
     [("    if 99 < x < 100:\n        return 99\n", "")]),
    ("`pct_tabla` trunca (45,6 → 45: la tabla y el texto dirían distinto)", NU,
     [("    return int(round(x))", "    return int(x)")]),
    # ── projects_ui ──
    ("⚠️ H10: la cabecera de la obra vuelve a «0% progress» (la variable `_av`, lo medido con v730)", PU,
     [("f'<b>{_pct(avance)}%</b> ' + t('progress')", "f'<b>{_av}%</b> ' + t('progress')")]),
    ("el aviso de archivar vuelve a «at 100%» con 99,6", PU,
     [("p=_pct(avance)))", 'p="%.0f" % avance))')]),
    ("las tarjetas de la cartera vuelven a `int()`", PU,
     [(">{_pct(p.get('Progress'))}%</span></div>\"", ">{_av}%</span></div>\"")]),
    ("la tabla de la cartera vuelve a truncar", PU,
     [('"Progress": max(0, min(100, _pct_tabla(p.get("Progress")))),',
       '"Progress": max(0, min(100, int(P._num(p.get("Progress"))))),')]),
    ("la cartera del propietario vuelve a decir «Avance» (trampa 28)", PU,
     [('<span>{t("Progress")}</span>\'', "<span>Avance</span>'")]),
    ("la tabla de la agrupación vuelve a truncar", PU,
     [('"Avance %": _pct_tabla(p.get("Progress")),', '"Avance %": int(P._num(p.get("Progress"))),')]),
    ("las tarjetas de agrupaciones vuelven a `int()`", PU,
     [("{_pct(r['av'])}%{_extra}", "{int(r['av'])}%{_extra}")]),
    ("«too early to project» vuelve a «with 0%»", PU,
     [("a=_pct(_av_obra),", 'a="%.0f" % _av_obra,')]),
    ("la tabla del presupuesto vuelve a redondear a mano", PU,
     [('"Avance %": _pct_tabla(f["avance"]),', '"Avance %": round(f["avance"]),')]),
    ("`_kpis` vuelve a dar solo la media redondeada", PU,
     [('"avg_x":   (sum(avances) / len(avances)) if avances else 0.0,',
       '"avg_x":   round(sum(avances) / len(avances)) if avances else 0,')]),
    # ── el Home ──
    ("Home: «what's next» vuelve a `int()`", OU,
     [("{_pct(x['avance'])}%", "{int(x['avance'])}%")]),
    ("Home: la barra vuelve a pintar el entero", OU,
     [("{_pct(f.get('av_x', f['avance']))}%</span>", "{f['avance']}%</span>")]),
    ("Home: `obras` sin el avance de verdad (`av_x` redondeado)", OU,
     [('"av_x": P._num(p.get("Progress")),', '"av_x": int(P._num(p.get("Progress"))),')]),
    ("Home: «Average progress» vuelve a la media redondeada", OU,
     [("f\"{_pct(k.get('avg_x', k['avg']))}%\"", "f\"{k['avg']}%\"")]),
    ("⚠️ trampa 29: una variable `_pct` en `_barra` sombrea la función", OU,
     [('    col = ROJO_TX if f["retraso"] else VERDE_TX\n    return ("<div style=\'display:flex',
       '    col = ROJO_TX if f["retraso"] else VERDE_TX\n    _pct = col\n    return ("<div style=\'display:flex')]),
    # ── clientes_ui ──
    ("la tabla de obras del cliente vuelve a `int(round())`", CU,
     [('"Avance":   _pct_tabla(f["av"]),', '"Avance":   int(round(f["av"])),')]),
    ("la lista de clientes vuelve a `int(round())`", CU,
     [('"Avance":    _pct_tabla(r["av"]),', '"Avance":    int(round(r["av"])),')]),
    ("los botones de obras de la ficha del cliente vuelven a `int()`", CU,
     [("{_pct(p.get('Progress'))}%\"", "{int(_num(p.get('Progress')))}%\"")]),
    # ── Quotes ──
    ("«Quoted vs. actual» (por encima) vuelve a «%.0f»", QU,
     [('.replace("{m}", T.dinero(comp["costo"]["dif"], 0))\n                   .replace("{p}", _pct_av(_av)))',
       '.replace("{m}", T.dinero(comp["costo"]["dif"], 0))\n                   .replace("{p}", "%.0f" % _av))')]),
    ("«Quoted vs. actual» (por debajo) vuelve a «%.0f»", QU,
     [('.replace("{m}", T.dinero(abs(comp["costo"]["dif"]), 0))\n                   .replace("{p}", _pct_av(_av)))',
       '.replace("{m}", T.dinero(abs(comp["costo"]["dif"]), 0))\n                   .replace("{p}", "%.0f" % _av))')]),
    ("⚠️ los totales con céntimos vuelven a la base de siempre («$81,061.2 / 0»)", QU,
     [('    T.kpi_row(_it, minimo=T.ancho_cifras([x[1] for x in _it]))\n    if _tot["horas"]:',
       '    T.kpi_row(_it)\n    if _tot["horas"]:')]),
    ("la fila del trabajo (precio con céntimos) sin `minimo`", QU,
     [("        T.kpi_row(_it, minimo=T.ancho_cifras([x[1] for x in _it]))      # v731",
       "        T.kpi_row(_it)      # v731")]),
    # ── stage progress, cronograma, asistente ──
    ("el título de la etapa vuelve a «%.0f%%» (100 % al lado del círculo sin marcar)", SU,
     [('"%s **%d · %s** — %s%% (%d/%d)"', '"%s **%d · %s** — %.0f%% (%d/%d)"'),
      ('e["orden"], e["nombre"], _pct_txt(_pct), _n_ok', 'e["orden"], e["nombre"], _pct, _n_ok')]),
    ("el punto de HOY de la curva S vuelve a «{pcl:.0f}%»", SC,
     [("{_esc(_pct(pcl))}%</text>", "{pcl:.0f}%</text>")]),
    ("⚠️ el «<1» del punto de HOY SIN escapar (el SVG deja de ser XML)", SC,
     [("{_esc(_pct(pcl))}%</text>", "{_pct(pcl)}%</text>")]),
    ("⚠️ el «<1» del Gantt SIN escapar", SC,
     [("{_esc(_pct(av))}%</text>", "{_pct(av)}%</text>")]),
    ("`group_digest` vuelve a dar solo la media redondeada", AD,
     [('"avance_prom_x": (sum(avances) / len(avances)) if avances else 0.0,',
       '"avance_prom_x": round(sum(avances) / len(avances)) if avances else 0,')]),
    ("el texto del asistente vuelve a «average progress 0%»", AD,
     [("{_pct(d.get('avance_prom_x', d['avance_prom']))}%", "{d['avance_prom']}%")]),
    ("la tabla del propietario por empresa vuelve a la media redondeada", AD,
     [('"avance": _pct_tabla(d.get("avance_prom_x", d["avance_prom"])),', '"avance": d["avance_prom"],')]),
    # ── la base de las tarjetas ──
    ("`ancho_cifras` con 12 px por carácter (la cifra se parte en algún ancho)", TH,
     [("    return max(150, 13 * n + 34)", "    return max(150, 12 * n + 34)")]),
    ("`ancho_cifras` sin el suelo de 150", TH,
     [("    return max(150, 13 * n + 34)", "    return 13 * n + 34")]),
    ("`ancho_cifras` cuenta la barra del `\\$` de `dinero`", TH,
     [('    n = max((len(str(v).replace("\\\\$", "$")) for v in valores), default=0)',
       "    n = max((len(str(v)) for v in valores), default=0)")]),
    ("`kpi_row` ignora `minimo`", TH,
     [("    _st = f' style=\"--cpx-min:{int(minimo)}px\"' if minimo else \"\"", '    _st = ""')]),
    ("la rejilla cambia de hueco sin recalcular la simulación", TH,
     [("  display: grid; gap: 10px; margin: 2px 0 12px;", "  display: grid; gap: 16px; margin: 2px 0 12px;")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", NU,
           [("def pct_tabla(v) -> int:\n", "# (control) comentario inocuo\ndef pct_tabla(v) -> int:\n")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak.replace("\r\n", "\n")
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
    print("0. Verde de base: ok")
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg))
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if r is False:
            cazadas += 1
            print("  ok    cazada: %s" % desc)
        else:
            print("  ESCAPA %s (%s)" % (desc, "COLGADA" if r is None else "verde"))
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok   " if r is True else "ESCAPA", desc))
    if r is not True:
        malas.append(desc)
    if corre() is not True:
        print("⚠️ el guardian NO vuelve a verde tras restaurar")
        malas.append("restaurar")
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
