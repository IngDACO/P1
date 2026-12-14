# -*- coding: utf-8 -*-
"""Batería de roturas de v728 («job» → «project» en lo que habla de una obra; H1 el ID en «Earned, not invoiced»; H3 el
tipo de trabajo desde la cotización; H4 «Quoted vs. actual» de un trabajo; WhatsApp en C:). ⚠️ Verde de BASE primero
(v459) y NO en paralelo con la suite (v455). ⚠️ Toca `whatsapp_puente.py`: con el puente de WhatsApp en PAUSA."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v728"
TOPE_S = 900
PU = "core/projects_ui.py"
FI = "core/finance.py"
QS = "core/quotes.py"
QU = "core/quotes_ui.py"
RU = "core/roster_ui.py"
TU = "core/timeclock_ui.py"

ROTURAS = [
    # ── los nombres ──
    ("vuelve «On a job today» en el tablero (d8: «Assigned today»)", RU,
     [('t("Assigned today")', 't("On a job today")')]),
    ("vuelve «Running jobs with nobody planned this week»", RU,
     [('Running projects with nobody planned this week', 'Running jobs with nobody planned this week')]),
    ("vuelve «Job group» en WhatsApp", "core/whatsapp_ui.py",
     [('t("Project group")', 't("Job group")')]),
    ("⚠️ un texto de una obra vuelve a decir «job» (los partes)", "core/daily_log_ui.py",
     [('t("No daily logs yet for this project.")', 't("No daily logs yet for this job.")')]),
    ("una obra cancelada vuelve a ser «Job cancelled.»", PU,
     [('t("Project cancelled.")', 't("Job cancelled.")')]),
    ("al renombrar de más: «Standalone projects» (SON trabajos)", PU,
     [('t("Standalone jobs")', 't("Standalone projects")')]),
    ("al renombrar de más: «New project here» en el tablero (crea un TRABAJO)", RU,
     [('t(":material/add: New job here")', 't(":material/add: New project here")')]),
    ("⚠️ el fichaje en un trabajo en pausa dice «This project is on hold»", TU,
     [('    _job = projects_data.es_trabajo(pid)\n', '    _job = False\n')]),
    ("el fichaje en un trabajo que exige credenciales dice «This project requires…»", TU,
     [('    if projects_data.es_trabajo(pid):                  # v728', '    if False:                  # v728')]),
    ("el Pre-Start repetido de un trabajo dice «This project already has…»", "core/prestart.py",
     [('if _pid0.startswith("JOB-")\n', 'if False\n')]),
    ("el asistente vuelve a llamar «job» a una obra en el dinero", "core/chat_tools.py",
     [('"One project, like PRJ-0027, or a job (delivery,"', '"One job, like PRJ-0027, or a delivery/"')]),
    ("el agente del parte vuelve a «the job's stage plan»", "core/parte_agente.py",
     [("onto the project's stage plan", "onto the job's stage plan")]),
    # ── H1 · el ID en «Earned, not invoiced» ──
    ("⚠️ H1 · el trabajo vuelve a salir SIN su ID (dos líneas iguales)", PU,
     [('return f":material/handyman: {_nom_trabajo(pid, nombre)} · {T.dinero(importe, 0)}"',
       'return f":material/handyman: {nombre} · {T.dinero(importe, 0)} · " + t("job")')]),
    ("H1 · `_nom_trabajo` sin el ID", PU,
     [('    return f"{nombre} ({jid} · " + t("job") + ")"', '    return f"{nombre} (" + t("job") + ")"')]),
    ("H1 · la obra de nombre repetido sin su ID (sin `etiqueta_proyectos`)", FI,
     [('    _nom = P.etiqueta_proyectos([p for p in _todos if not P.es_trabajo(str(p.get("ID", "")))])\n',
       '    _nom = {str(p.get("ID", "")): str(p.get("Name", "")) for p in _todos}\n')]),
    ("H1 · en «Contract still ahead» el trabajo sin su ID", PU,
     [('{_nom_trabajo(_pid, _nom) if P.es_trabajo(_pid) else _nom} · "', '{_nom} · "')]),
    # ── H3 · el tipo desde la cotización ──
    ("⚠️ H3 · el tipo vuelve a nacer en el primero (Cages)", QU,
     [('index=_ids.index(_tipo_de_lineas(tipos, _lineas) or _ids[0]),\n                            ', '')]),
    ("H3 · con dos servicios, el de la PRIMERA línea (no la que más vale)", QU,
     [('        if _tid and _num(li.get("precio_total")) > _valor:', '        if _tid and not _mejor:')]),
    ("H3 · el servicio de la cotización no se mira (todos sin tipo)", QU,
     [('        _tid = _por_serv.get(str(li.get("catalogo_id", "") or "").strip())',
       '        _tid = _por_serv.get(str(li.get("servicio", "") or "").strip())')]),
    # ── H4 · «Quoted vs. actual» de un trabajo ──
    ("⚠️ H4 · la comparación no sabe que es un trabajo", QS,
     [('    _trab = {}\n    if P.es_trabajo(pid):\n', '    _trab = {}\n    if False:\n')]),
    ("H4 · la ganancia del trabajo, la de una obra (precio − lo gastado)", QS,
     [('"ganancia_trabajo": round(_num(_rv.get("ganancia")), 2)',
       '"ganancia_trabajo": round(_tot["subtotal"] - real["total"], 2)')]),
    ("⚠️ H4 · la pantalla lo trata como una obra («no progress»)", QU,
     [('    _es_job = bool(comp.get("trabajo"))', '    _es_job = False')]),
    ("H4 · «Expected profit» con la proyección de una obra (—)", QU,
     [('_g, _lbl_g = comp.get("ganancia_trabajo"), t("Expected profit")',
       '_g, _lbl_g = comp.get("ganancia_proyectada"), t("Expected profit")')]),
    ("H4 · la cabecera sin el ID del trabajo", QU,
     [("""    _quien = (f"{comp['proyecto']} ({comp['proyecto_id']})" if _es_job else comp["proyecto"])""",
       """    _quien = comp["proyecto"]""")]),
    ("H4 · el botón del trabajo abre la cartera de OBRAS", QU,
     [('            st.session_state["_job_open"] = comp["proyecto_id"]          # su ficha, en Projects → Jobs\n'
       '            home_ui.navegar("proyectos", "🧰 Trabajos")',
       '            st.session_state["_prjsel_pending"] = comp["proyecto_id"]\n'
       '            home_ui.navegar("proyectos", "📊 Proyectos")')]),
    ("H4 · un trabajo hecho se PROYECTA como una obra", QU,
     [('if comp["costo_proyectado"] is not None and not _es_job:', 'if comp["costo_proyectado"] is not None:')]),
    # ── WhatsApp en C: ──
    ("la captura de WhatsApp vuelve a D:", "whatsapp_puente.py",
     [('CARPETA = os.environ.get("COPEX_WHATSAPP", r"C:\\CopeX\\whatsapp")',
       'CARPETA = os.environ.get("COPEX_WHATSAPP", r"D:\\CopeX\\whatsapp")')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", QU,
           [("def _tipo_de_lineas(tipos, lineas) -> str:\n",
             "# (control) comentario inocuo\ndef _tipo_de_lineas(tipos, lineas) -> str:\n")])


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
