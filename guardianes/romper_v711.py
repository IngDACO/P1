# -*- coding: utf-8 -*-
"""Batería de roturas de v711 (alarma = lo que le pide algo a la oficina). ⚠️ Verde de BASE primero (v459) y NO en
paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v711"
TOPE_S = 300
AL, PU, HO = "core/alerts.py", "core/projects_ui.py", "core/home_ui.py"

ROTURAS = [
    ("todo cuenta como alarma (también los avisos de la oficina)", AL,
     [('    return str((al or {}).get("Type", "")) == "problema"\n\n\ndef list_alerts',
       '    return True\n\n\ndef list_alerts')]),
    ("`open_counts_all` vuelve a contar los avisos", AL,
     [('        if str(r.get("Status", "")) == "abierta" and es_alarma(r):',
       '        if str(r.get("Status", "")) == "abierta":')]),
    ("la oficina vuelve a contar los avisos en la cabecera de la obra", PU,
     [('    if gestor:\n        abiertas = [a for a in abiertas if alerts.es_alarma(a)]\n', '')]),
    ("los avisos enviados desaparecen de la obra", PU,
     [('    _avisos = [a for a in abiertas if not alerts.es_alarma(a)] if gestor else []', '    _avisos = []')]),
    ("el campo también ve las alarmas separadas", PU,
     [('    if gestor:\n        abiertas = [a for a in abiertas if alerts.es_alarma(a)]\n',
       '    if True:\n        abiertas = [a for a in abiertas if alerts.es_alarma(a)]\n')]),
    ("archivar vuelve a contar los avisos", PU,
     [('_n = len([a for a in alerts.list_alerts(pid, "abierta") if alerts.es_alarma(a)])',
       '_n = len(alerts.list_alerts(pid, "abierta"))')]),
    # v713 · re-anclada a «Today's crew» del Home «Operations» (`operaciones_ui._equipo`); la rotura es la misma
    ("vuelve «Today is sun»", "core/operaciones_ui.py",
     [('d=t(DIAS[eq["hoy"].weekday()])))', 'd=DIAS[eq["hoy"].weekday()][:3].lower()))')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", AL,
           [('    """v711 · ¿Le pide algo a la OFICINA?', '    """v711 · (control) ¿Le pide algo a la OFICINA?')])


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
