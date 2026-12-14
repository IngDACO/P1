# -*- coding: utf-8 -*-
"""Batería de roturas de v717 (Timeclock y la regla de salida: Pre-Start y false car FIRMADOS). ⚠️ Verde de BASE
primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v717"
TOPE_S = 600
TC = "core/timeclock.py"
TU = "core/timeclock_ui.py"
HU = "core/home_ui.py"
PSF = "core/prestart.py"
FCF = "core/falsecar.py"

ROTURAS = [
    ("⚠️ `clock_out` sin la regla (se sale sin firmar)", TC,
     [("    if tipo == TIPO_PROYECTO and not _de_otro_dia(target_in):\n"
       "        _falta = falta_para_salir(target_pid, grupo, nombre, usuario)\n"
       "        if _falta:\n            return False, msg_salida(_falta)\n", "")]),
    ("⚠️ `out_ts` como salida de emergencia (la regla solo «ahora»)", TC,
     [("    if tipo == TIPO_PROYECTO and not _de_otro_dia(target_in):\n",
       "    if tipo == TIPO_PROYECTO and out_ts is None and not _de_otro_dia(target_in):\n")]),
    ("⚠️ R3 roto: lo olvidado de otro día también se bloquea", TC,
     [("    if tipo == TIPO_PROYECTO and not _de_otro_dia(target_in):\n", "    if tipo == TIPO_PROYECTO:\n")]),
    ("⚠️ `switch_project` vuelve a ignorar el resultado de `clock_out`", TC,
     [("    if not ok and msg != _msg_sin_abierta(TIPO_PROYECTO):\n        return False, msg\n", "")]),
    ("`switch_project` se para también sin obra abierta", TC,
     [("    if not ok and msg != _msg_sin_abierta(TIPO_PROYECTO):\n", "    if not ok:\n")]),
    ("⚠️ R1 roto: basta con que la charla esté hecha", TC,
     [("                _pf = PS.pendiente_de_firma(pid, grupo, nombre, usuario, dia=dia)\n",
       "                _pf = {}\n")]),
    ("⚠️ el login no manda: un homónimo que firmó deja salir", TC,
     [("                _pf = PS.pendiente_de_firma(pid, grupo, nombre, usuario, dia=dia)\n",
       "                _pf = PS.pendiente_de_firma(pid, grupo, nombre, \"\", dia=dia)\n")]),
    ("la oficina y el almacén piden Pre-Start", TC,
     [("        if not prj or P.es_interno(prj):\n            return []\n", "        if not prj:\n            return []\n")]),
    ("⚠️ el false car montado no se exige", TC,
     # (v718 · re-anclada: la línea lleva ahora el encargado, `FC.le_toca`)
     [("        if FC.is_configured() and FC.activo(prj, dia) and FC.le_toca(prj, usuario):\n",
       "        if FC.is_configured() and not FC.activo(prj, dia) and FC.le_toca(prj, usuario):\n")]),
    ("el checklist hecho por otro vale sin mi firma", TC,
     [("                _e = SAL_FIRMAR if FC.pendiente_de_firma(pid, grupo, nombre, usuario, dia=dia) else SAL_OK\n",
       "                _e = SAL_OK\n")]),
    ("⚠️ un fallo de lectura deja a todos sin poder salir", TC,
     [('        logger.warning("requisitos_salida %s: %s", pid, e)\n        return []\n',
       '        logger.warning("requisitos_salida %s: %s", pid, e)\n'
       '        return [{"doc": DOC_PRESTART, "estado": SAL_HACER, "quien": ""}]\n')]),
    ("`hm` vuelve a decimales", TC,
     [('    return f"{m // 60} h {m % 60:02d}" if m % 60 else f"{m // 60} h"\n',
       '    return f"{m / 60:.2f} h"\n')]),
    ("el aviso de salida vuelve a decimales", TC,
     [("\n                          h=_ts_legible(out_ts), n=hm(horas))", "\n                          h=_ts_legible(out_ts), n=horas)")]),
    ("el Pre-Start de otro día se mira con hoy (`dia` ignorado)", PSF,
     [("        return False\n    hoy = dia or clock.today(grupo)\n    for r in _records():",
       "        return False\n    hoy = clock.today(grupo)\n    for r in _records():")]),
    ("la firma del checklist de otro día se mira con hoy", FCF,
     [("    reg = del_dia(pid, dia or clock.today(grupo))\n", "    reg = del_dia(pid, clock.today(grupo))\n")]),
    ("⚠️ «Leave the site» de la pantalla sin bloquear", TU,
     [('key="tc_prj_out", width="stretch", disabled=not libre):', 'key="tc_prj_out", width="stretch"):')]),
    ("⚠️ «Close the workday» de la pantalla sin bloquear", TU,
     [('key="tc_gen_out", width="stretch", disabled=not libre):', 'key="tc_gen_out", width="stretch"):')]),
    ("«Switch» sin bloquear", TU,
     [("                 disabled=(_nuevo is None) or not libre):", "                 disabled=(_nuevo is None)):")]),
    ("⚠️ el «Leave the project» del menú lateral sin bloquear", TU,
     [('key="sb_tc_prj_out", disabled=bool(_falta)):', 'key="sb_tc_prj_out"):')]),
    ("el cierre de la jornada del menú lateral sin bloquear", TU,
     [('key="sb_tc_gen_out", disabled=bool(_falta)):', 'key="sb_tc_gen_out"):')]),
    ("⚠️ D2 roto: en Timeclock el menú lateral repite cronómetros y salidas", TU,
     [("    if en_timeclock():\n        _sidebar_estado(", "    if False:\n        _sidebar_estado(")]),
    ("la banda de arriba vuelve a salir en Timeclock", HU,
     [('    if _donde(st.session_state.get("_admin_sec", ""))[0] != "fichaje" and not _banda_prestart():',
       "    if not _banda_prestart():")]),
    ("⚠️ R3: la corrección no dice qué faltaba ese día", TU,
     # v742 · re-anclada: el apunte va por `_anotar` (4 espacios menos y un paréntesis más). La misma rotura
     [('                    motivo=t("Forgotten clock out (session left open)")\n'
       '                    + (f" · {_texto_falta(_sin[tipo])}" if _sin.get(tipo) else "")):',
       '                    motivo=t("Forgotten clock out (session left open)")):')]),
    ("R3 mira el día de HOY, no el de la entrada", TU,
     [("grupo, nombre, usuario, dia=_d)\n", "grupo, nombre, usuario)\n")]),
    ("la ventana al fichar no dice que sin firmarlo no se sale", TU,
     [("        st.caption(t(\":material/lock: You won't be able to clock out of this site until it is done and signed by \"\n"
       "                     \"you.\"))\n", "        pass\n")]),
    ("⚠️ quién hizo el Pre-Start, sin escapar en el HTML", TU,
     [("f\"<span class='q'>· {html.escape(q)}</span></span></div>\")", "f\"<span class='q'>· {q}</span></span></div>\")")]),
    ("el cronómetro vuelve a empezar en «--:--:--»", TU,
     [('            f"{e0 // 3600:02d}:{e0 % 3600 // 60:02d}:{e0 % 60:02d}</span>"', '            "--:--:--</span>"')]),
    ("tocar una cifra ya no abre el historial", TU,
     [('                            st.session_state["_tc_hist_gen"] = int(st.session_state.get("_tc_hist_gen", 0)) + 1\n',
       "                            pass\n")]),
    ("el historial vuelve a decimales", TU,
     [('            t("Hours"): timeclock.hm(f["horas"]) if _s else "—",',
       "            t(\"Hours\"): f\"{f['horas']:.2f}\" if _s else \"—\",")]),
    ("los avisos vuelven a mirar la firma solo por el nombre", TU,
     [('        return prestart.pendiente_de_firma(pid, grupo, a.get("nombre") or a.get("usuario", ""),\n'
       '                                           a.get("usuario", "")) or {}',
       '        return prestart.pendiente_de_firma(pid, grupo, a.get("nombre") or a.get("usuario", "")) or {}')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", TU,
           [("def _antes_de_salir(pid, grupo, nombre, usuario) -> bool:\n",
             "# (control) comentario inocuo\ndef _antes_de_salir(pid, grupo, nombre, usuario) -> bool:\n")])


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
