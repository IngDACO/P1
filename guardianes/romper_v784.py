# -*- coding: utf-8 -*-
"""Batería de roturas de v784 (el resumen de la mañana desde el PC, con GitHub de respaldo): `verif_v784` contra el código ROTO, una a una.
⚠️ Verde de BASE primero (v459). Con TOPE de tiempo (v522).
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
G = "verif_v784"
TOPE_S = 200
PS, RE, XU = "../resumen_manana.ps1", "../survey_app/core/resumen_envio.py", "../survey_app/core/xero_ui.py"

# ⚠️ Ninguna rotura lanza `-Instalar` sin `-Ensayo`: el guardián mira que el freno esté ANTES de ejecutar nada.
ROTURAS = [
    # ── una pasada ──
    ("⚠️ la tarea sale en verde aunque falle", PS, [("exit $codigo\n", "exit 0\n")]),
    ("el registro no dice con qué código", PS, [("| salida {2}\" -f (Get-Date), $dice, $codigo", "\" -f (Get-Date), $dice")]),
    ("un fallo ocupa varias líneas", PS, [('.Trim() -replace "\\s*\\r?\\n\\s*", " / "', ".Trim()")]),
    ("lo que dice por la salida de error se pierde", PS, [(' 2>&1 < nul"', ' 2>nul < nul"')]),
    ("cada pasada borra la anterior", PS, [('"resumen.log") -Append -Encoding', '"resumen.log") -Encoding')]),
    # ── la tarea ──
    ("⚠️ el ensayo la crea", PS, [("        exit 0\n    }\n    Register", "    }\n    Register")]),
    ("⚠️ empieza a las 6 (nada que mandar, y al cambiar la hora peor)", PS, [('+ "T07:02:00"', '+ "T06:02:00"')]),
    ("⚠️ la hora, con su huso", PS, [('+ "T07:02:00"', '+ "T07:02:00+11:00"')]),
    ("⚠️ una sola pasada al día", PS, [("New-TimeSpan -Hours 3 -Minutes 50", "New-TimeSpan -Minutes 5")]),
    ("sigue cuando ya no se manda", PS, [("New-TimeSpan -Hours 3 -Minutes 50", "New-TimeSpan -Hours 5")]),
    ("a la vez que GitHub", PS, [('+ "T07:02:00"', '+ "T07:00:00"')]),
    ("⚠️ con el PC apagado a las 7, ese día ya no", PS, [(" -StartWhenAvailable `", " `")]),
    ("con batería no", PS, [("New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries ", "New-ScheduledTaskSettingsSet ")]),
    ("una colgada estorba a la siguiente", PS, [("-ExecutionTimeLimit (New-TimeSpan -Minutes 10)", "-ExecutionTimeLimit (New-TimeSpan -Hours 2)")]),
    ("dos a la vez", PS, [("-MultipleInstances IgnoreNew", "-MultipleInstances Parallel")]),
    ("⚠️ el lanzador, partido en trozos (como salió la primera vez)", PS, [("      ('WScript.Quit", "      'WScript.Quit"), ("0, True)')) |", "0, True)') |")]),
    ("⚠️ el lanzador no espera ni dice cómo acabó", PS, [("'\", 0, True)')", "'\", 0, False)')")]),
    ("lanza otra cosa", PS, [('Join-Path $Carpeta "oculto.vbs"', 'Join-Path $Carpeta "otro.vbs"')]),
    # ── lo lanzan dos ──
    ("⚠️ no se vuelve a mirar antes de mandar", RE, [("    ya = _ya_lo_tienen(ahora.date())\n", "    ya = set()\n")]),
    ("⚠️ se mira la fila de al lado", RE, [("return {i + 1 for i, v in", "return {i + 2 for i, v in")]),
    ("⚠️ el de ayer cuenta como el de hoy", RE, [("if _pdt(v) == hoy} if w is not None", "if _pdt(v)} if w is not None")]),
    ("se mira otra columna", RE, [('w.col_values(_COL["LastSent"])', 'w.col_values(_COL["Since"])')]),
    ("no se cuentan como «ya hoy»", RE, [('    cuenta["ya_hoy"] += sum(1 for n, _ in gente if n in ya)\n', "")]),
    ("⚠️ sin poder releer, nadie lo recibe", RE, [('LastSent sin releer: %s", type(e).__name__)\n        return set()', 'LastSent sin releer: %s", type(e).__name__)\n        raise')]),
    # ── Accounting ──
    ("⚠️ dice otra vez que no se ha enviado ninguna a Xero", XU, [("has been sent to this Xero organisation yet", "has been sent to Xero yet")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", PS, [("# SIN huso en la hora de inicio", "# (control) SIN huso en la hora de inicio")])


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
