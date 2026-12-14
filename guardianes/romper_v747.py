# -*- coding: utf-8 -*-
"""Bateria de roturas de v747 (D1: To-do con «For» y «By»).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: la fila de 12 en una hoja de 14 (la tarea con su «For» en la
columna equivocada), una fecha pasada o alguien de fuera de la obra, la tarea de otra empresa en el Home, o el panel
del Home marcando sin pasar por la acción diferida.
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
G = "verif_v747"
TOPE_S = 600
TA = "core/tareas.py"
TU = "core/tareas_ui.py"
OU = "core/operaciones_ui.py"
NU = "core/necesita_ui.py"
PU = "core/projects_ui.py"
CT = "core/chat_tools.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── el módulo ──
    ("⚠️ la fila de 12 de antes (sin «For» ni «By») en una hoja de 14 columnas", TA,
     [('"", "", "", "", "", "", _para, _vence], value_input_option="RAW")',
       '"", "", "", "", "", ""], value_input_option="RAW")')]),
    ("las columnas nuevas, en otro orden", TA,
     [('           "AssignedTo", "Due"]', '           "Due", "AssignedTo"]')]),
    ("⚠️ una fecha pasada se acepta", TA,
     [("        if _d < clock.today(grupo):", "        if False and _d < clock.today(grupo):")]),
    ("⚠️ alguien de fuera de la cuadrilla se acepta", TA,
     [("        if _para not in _crew:", "        if False:")]),
    ("la fecha se guarda como se tecleó (no en ISO)", TA,
     [("        _vence = _d.isoformat()", "        _vence = str(vence)")]),
    ("la oficina deja de ver como suyas las de «For Office»", TA,
     [("(bool(gestor) and p == OFICINA))", "False)")]),
    ("las de todos cuentan como «Mine»", TA,
     [("    return bool(p) and (p == str(usuario or \"\")", "    return (not p) or (p == str(usuario or \"\")")]),
    ("una hecha sigue contando días de retraso", TA,
     [("if (d and not hecha(r) and d < hoy) else 0", "if (d and d < hoy) else 0")]),
    ("⚠️ las de la oficina, de TODAS las empresas", TA,
     [('                   if str(r.get("Group", "")) == str(grupo) and _activa(r) and not hecha(r)',
       '                   if _activa(r) and not hecha(r)')]),
    ("sin fecha, PRIMERO (no al final)", TA,
     [("    return (d is None, d.isoformat()", "    return (d is not None, d.isoformat()")]),
    # ── la pantalla de To-do ──
    ("la pasada, sin rojo ni días", TU,
     [('            partes.append(":red[" + t("by {d} · {n} d late", d=_dia(d, hoy), n=_tarde) + "]")',
       '            partes.append(t("by {d}", d=_dia(d, hoy)))')]),
    ("el nombre de «For», sin escapar (un «*» del nombre haría cursiva)", TU,
     [('t("For {q}", q=literal_md(para_txt(p, usuario)))', 't("For {q}", q=para_txt(p, usuario))')]),
    ("«Mine» no filtra nada", TU,
     [("        _p, _h = _mp, [r for r in _h if T.es_mia(r, usuario, gestor)]", "        _p, _h = _p, _h")]),
    ("«Delete a task» ofrece solo las filtradas", TU,
     [("    _mias = [r for r in _todas if T.puede_borrar(r, usuario, gestor)]",
       "    _mias = [r for r in _p + _h if T.puede_borrar(r, usuario, gestor)]")]),
    ("«For» sin generación: tras apuntar se queda en la persona de antes", TU,
     [('    return f"{kp}_td_for_{pid}_{int(st.session_state.get(_clave_gen(kp, pid), 0))}"',
       '    return f"{kp}_td_for_{pid}_0"')]),
    ("⚠️ lo elegido en «For» no llega a la tarea", TU,
     [('"para": str(st.session_state.get(_clave_para(kp, pid)) or ""),', '"para": "",')]),
    ("lo elegido en «By» no llega a la tarea", TU,
     [('                            vence=pet.get("vence", ""))', '                            vence="")')]),
    ("⚠️ Enter vuelve a enviar el formulario (la tarea, para todos, antes de elegir)", TU,
     [('st.form(f"{kp}_td_form_{pid}", border=False, enter_to_submit=False):',
       'st.form(f"{kp}_td_form_{pid}", border=False):')]),
    ("«By» deja elegir una fecha pasada", TU,
     [("value=None, min_value=_hoy, format=", "value=None, format=")]),
    # ── el botón del campo ──
    ("«n tasks for you» no cuenta las pasadas", TU,
     [("    _n, _tarde = len(_m), sum(1 for r in _m if T.dias_tarde(r, _hoy))", "    _n, _tarde = len(_m), 0")]),
    ("el botón sale también sin ninguna", TU,
     [("    if not _m:\n        return 0\n", "    if False:\n        return 0\n")]),
    ("el botón abre To-do sin «Mine»", PU,
     [('    st.session_state[_TDU.clave_filtro("fld", pid)] = "mine"', '    pass')]),
    ("el botón, sin su clave de siempre", PU,
     [('key=f"fld_td_mias_{pid}", on_click=_ir_tareas_mias_campo', 'key=f"fld_td_x_{pid}", on_click=_ir_tareas_mias_campo')]),
    # ── el Home ──
    ("la fila, siempre en ámbar (también con una pasada)", OU,
     [('"rojo" if _tarde else "ambar", _ta, vacio=t("office tasks")', '"ambar", _ta, vacio=t("office tasks")')]),
    ("tocar una abre la obra en OTRA pestaña", OU,
     [('    st.session_state["_prj_sec_pending"] = "✅ Tareas"', '    st.session_state["_prj_sec_pending"] = "✏️ Datos"')]),
    ("el texto de la tarea, sin escapar en la etiqueta del botón", OU,
     [("f\"{literal_md(str(r.get('Text', ''))[:60])} · ", "f\"{str(r.get('Text', ''))[:60]} · ")]),
    ("⚠️ la empresa no se mira otra vez al hacerlo (trampa 55)", NU,
     [('                   and str(r.get("Group", "")) == g for r in TA._records())',
       '                   for r in TA._records())')]),
    ("⚠️ el panel marca DIRECTAMENTE (sin la acción diferida, trampa 37)", NU,
     [('        _pedir(a="tarea", id=str(c.get("ID", "")), pid=pid)',
       '        TA.marcar(str(c.get("ID", "")), pid, True, _yo())')]),
    ("«Done» marca sin decir quién", NU,
     [('TA.marcar(acc["id"], acc["pid"], True, yo)', 'TA.marcar(acc["id"], acc["pid"], True, "")')]),
    # ── el asistente ──
    ("el asistente no sabe que está pasada", CT,
     [('            out["days_late"] = _n', '            pass')]),
    ("el asistente recibe «#office» en vez de «the office»", CT,
     [('        out["for"] = "the office"', '        out["for"] = _p')]),
    ("las tareas abiertas, sin «for» ni «by»", CT,
     [('"text": _corto(r.get("Text", "")), **_para_y_fecha(r, ctx)}', '"text": _corto(r.get("Text", ""))}')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           TA, [("# v747 · D1 · Para quién y para cuándo, mirados ANTES", "# v747 · D1 · (c) Para quién y para cuándo, mirados ANTES")])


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
