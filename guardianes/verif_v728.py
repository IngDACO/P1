# -*- coding: utf-8 -*-
"""v728 · «job» → «project» en los textos que hablan de una OBRA, y lo visto al medir v727 (el «arreglalo y no dejes
nada pendiente» del usuario del 07/12/2026), sobre la maqueta `C:\\CopeX\\diseno\\trabajos_v727` (d8 «Names»):

  (1) los NOMBRES (regla del 06/12): Project = instalación (PRJ-####), Job = trabajo (JOB-####), y lo que habla de los
      dos lo dice («Assigned today», «project or job»). Fuera de los ficheros de trabajos (y MYOB), ningún texto de
      pantalla llama «job» a una obra: lo que queda está en una lista cerrada, y es de trabajos;
  (2) H1 · «Earned, not invoiced» (Summary y el Home que lleva ahí): un trabajo con su ID («(JOB-0002 · job)»), y el
      nombre repetido de una OBRA con el suyo (`etiqueta_proyectos`): dos líneas iguales no se distinguían;
  (3) H3 · cotización → trabajo: el tipo que ya dice la cotización (`JobTypes.ServiceID` en sus líneas), no el primero;
  (4) H4 · «Quoted vs. actual» de una cotización que pasó a trabajo: la regla del trabajo (la de su ficha), su ID y su
      ficha; ni «no progress» ni la proyección de una obra;
  (5) la captura de WhatsApp, en `C:\\CopeX\\whatsapp` («ya no vamos a usar más el disco D»).
H2 y H5 (los trabajos de prueba y el coste de JOB-0003) son DATOS: `sueltos/datos_v728.py`, contra la hoja real.
Sin red ni hoja real: todo sustituido, y la red CORTADA.
"""
import ast
import html
import io
import os
import re
import sys
from datetime import date, datetime

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

n_ok, fallos = 0, []


def chk(q, cond, det=""):
    global n_ok
    if cond:
        n_ok += 1
        print("   ok   %s" % q)
    else:
        fallos.append(q)
        print("   FALLO %s%s" % (q, ("  -> " + str(det)) if det else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def textos_t(rel):
    """Los textos de pantalla (1er argumento de t()) de un fichero."""
    out = []
    for n in ast.walk(ast.parse(fuente(rel))):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "t" and n.args \
                and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
            out.append(n.args[0].value)
    return out


import streamlit as st                                              # noqa: E402
st.session_state["auth"] = {"usuario": "ofi", "nombre": "Ofi", "rol": "administrator", "grupo": "G"}
from core import clock, timeclock, hojas                            # noqa: E402
from core import expenses as E                                      # noqa: E402
from core import finance as F                                       # noqa: E402
from core import invoices as INV                                    # noqa: E402
from core import jobs as J                                          # noqa: E402
from core import projects as P                                      # noqa: E402
from core import quotes as Q                                        # noqa: E402

RED = []


def _sin_red(*a, **k):
    RED.append(a[:1])
    raise RuntimeError("verif_v728: sin red")


timeclock._abrir = _sin_red
timeclock._libro = _sin_red
hojas._lote = _sin_red
hojas._libro = _sin_red
clock.today = lambda *a, **k: date(2026, 12, 7)
clock.now = lambda *a, **k: datetime(2026, 12, 7, 10, 30)

# ── (1) los nombres ────────────────────────────────────────────────────────────────────────────────────────────
sec("1. Los nombres: «job» que era una OBRA → «project» (regla del 06/12, maqueta d8)")
# los ficheros donde «job» ES el trabajo (o MYOB, o un término del oficio): ahí se queda
K_FICH = {"core/jobs.py", "core/jobs_ui.py", "core/contable.py", "core/contable_ui.py", "core/invoices_ui.py",
          "core/operaciones_ui.py", "core/payroll_ui.py", "core/quotes.py", "core/quotes_ui.py", "core/roster.py",
          "core/hojas.py", "core/home_ui.py", "core/chat_agent.py", "core/projects.py", "core/stages.py",
          "core/timeclock.py", "core/vocabulario.py"}
# fuera de ellos, lo ÚNICO que dice «job» sin decir también «project»: todo habla de trabajos JOB-####
SOLO_JOB = {
    "core/prestart.py": {"This job already has today's Pre-Start"},
    "core/projects_ui.py": {"job", "Standalone jobs", "**Standalone jobs**", "+ {n} h in jobs", "incl. {x} of jobs", "Jobs",
                            ":material/info: Rounded to whole dollars. Exact: purchases {c} + labour {m} + jobs {j} = "
                            "{tot}.",
                            "{n} job(s) with no price add nothing to the profit until you set it (open the job).",
                            "{n} job(s) · see below", "each one includes the cost of its jobs", "Jobs' profit",
                            "{n} job(s) with a price", "job of {p}", "What its jobs cost (deliveries, scaffolding…)."},
    # v733 · cerrar un TRABAJO (JOB-####) hecho, desde «Needs you today» del Home
    "core/necesita_ui.py": {"Job {j} closed.", "Job {j} closed. Its invoice, ready to check:",
                             "Job {j} closed. Its invoice could not be prepared just now: open the job to invoice it.",
                            "Closes the job and opens the new invoice with its client, its line and its price.",
                            "It has no price yet: set it in the job to invoice it."},
    "core/roster_ui.py": {":material/handyman: Jobs", ":material/add: New job here",
                          "No job types yet (Delivery, Cages, Scaffolding…).",
                          "That day is already past: plan the job from today on.",
                          "Job {j} created."},                    # v777 · el trabajo creado que no llegó al tablero (PLA-08)
    # v773 · archivar un cliente cuenta también sus TRABAJOS sin acabar (JOB-####)
    "core/clientes.py": {"{n} job(s) not finished"},
    "core/timeclock_ui.py": {":material/badge: This job requires certificates you don't meet: {x}. Tell the office "
                             "before doing that work.",
                             ":material/pause_circle: This job is on hold: these hours go to a paused job.",
                             ":material/event_upcoming: This job starts on {d}: these hours go to a job that hasn't "
                             "started yet."},
}
_PAT = re.compile(r"\bjobs?\b", re.I)
_vistos, _malos, _n_proj = 0, [], 0
for _f in sorted(os.listdir(os.path.join(RAIZ, "core"))):
    if not _f.endswith(".py"):
        continue
    rel = "core/" + _f
    for tx in textos_t(rel):
        _n_proj += bool(re.search(r"\bprojects?\b", tx))
        if rel in K_FICH or not _PAT.search(tx):
            continue
        _vistos += 1
        if "project" not in tx.lower() and tx not in SOLO_JOB.get(rel, set()):
            _malos.append((rel, tx[:90]))
chk("se miraron los textos con «job» fuera de los ficheros de trabajos (trampa 1: no pasar en vacío)", _vistos > 60,
    _vistos)
chk("ninguno llama «job» a una OBRA: o dice también «project», o es de trabajos (la lista cerrada)", not _malos,
    _malos[:8])
chk("…y la lista cerrada está viva (cada texto sigue en su fichero: si no, sobra)",
    all(tx in textos_t(rel) for rel, s in SOLO_JOB.items() for tx in s),
    [(rel, tx) for rel, s in SOLO_JOB.items() for tx in s if tx not in textos_t(rel)][:5])
# los más visibles de la maqueta (d8), antes → después
_D8 = {
    "core/roster_ui.py": ["**:blue[:material/event_busy:] Running projects with nobody planned this week:**",
                          "Assigned today", "Assigned on Monday", "Projects with nobody",
                          ":orange[:material/person_off: **{n} running projects with nobody this week**]",
                          "**:red[:material/event_busy:] Planned on a closed project or job (completed, cancelled or "
                          "archived):**"],
    "core/projects_ui.py": [":material/flag: **The project is complete — before closing it:**", "Open the project",
                            "#### :material/block: Cancel this project?", "Project cancelled.",
                            ":material/savings: How much you make on this project"],
    "core/daily_log_ui.py": ["No daily logs yet for this project.", "— choose the project —", "Not one of my projects"],
    "core/whatsapp_ui.py": ["Project group", "— choose the project —", "Choose the project first."],
    "core/claims_ui.py": [":material/info: This project has no accepted quote, so there is no contract value. Accept a "
                          "quote for it and the claims will become available."],
    "core/timeclock_ui.py": [":material/pause_circle: This project is on hold: these hours go to a paused project.",
                             ":material/pause_circle: This job is on hold: these hours go to a paused job."],
    "core/prestart.py": ["This project already has today's Pre-Start", "This job already has today's Pre-Start"],
}
for rel, lista in _D8.items():
    _tt = textos_t(rel)
    for tx in lista:
        chk("%s: «%s»" % (rel.split("/")[-1], tx[:70]), tx in _tt)
for rel, viejo in (("core/roster_ui.py", "On a job today"), ("core/roster_ui.py", "Running jobs with nobody planned"),
                   ("core/whatsapp_ui.py", "Job group"), ("core/daily_log_ui.py", "No daily logs yet for this job."),
                   ("core/projects_ui.py", "The job is complete"), ("core/claims_ui.py", "This job has no accepted"),
                   ("core/stage_progress.py", "This job has no stage plan")):
    chk("%s ya no dice «%s»" % (rel.split("/")[-1], viejo), not any(viejo in x for x in textos_t(rel)))
chk("se quedan los de TRABAJOS: la pestaña «Jobs» del tablero, «New job here», «Standalone jobs», «Open jobs»",
    ":material/handyman: Jobs" in textos_t("core/roster_ui.py") and ":material/add: New job here" in
    textos_t("core/roster_ui.py") and "Standalone jobs" in textos_t("core/projects_ui.py")
    and "Open jobs" in textos_t("core/operaciones_ui.py"))
chk("…y MYOB llama «jobs» a los suyos («In MYOB, the job must already exist in the file.»)",
    "In MYOB, the job must already exist in the file." in textos_t("core/contable.py"))
# el fichaje y el Pre-Start dicen cuál de los dos (AST: la rama del trabajo, por el ID)
_tc = fuente("core/timeclock_ui.py")
_fn_tc = {x.name: ast.get_source_segment(_tc, x) for x in ast.parse(_tc).body if isinstance(x, ast.FunctionDef)}
chk("el fichaje elige el texto por el ID (`es_trabajo`) en la nota de la obra y en la de las credenciales",
    "_job = projects_data.es_trabajo(pid)" in _fn_tc.get("nota_obra", "")
    and "if projects_data.es_trabajo(pid):" in _fn_tc.get("nota_credenciales", ""))
_ps = fuente("core/prestart.py")
chk("el Pre-Start repetido, por el ID («JOB-»)", '(t("This job already has today\'s Pre-Start") if _pid0.startswith('
    '"JOB-")' in _ps)
from core import timeclock_ui as TCU                                # noqa: E402
_PJ = {"PRJ-0001": {"ID": "PRJ-0001", "Status": "On hold"}, "JOB-0001": {"ID": "JOB-0001", "Status": "On hold"},
       "PRJ-0002": {"ID": "PRJ-0002", "Status": "In progress", "StartDate": "2026-12-10"},
       "JOB-0002": {"ID": "JOB-0002", "Status": "Scheduled", "StartDate": "2026-12-10"}}
_gp0 = P.get_project
P.get_project = lambda pid: dict(_PJ.get(pid, {}))
try:
    _n = {k: TCU.nota_obra(k, "G") for k in _PJ}
finally:
    P.get_project = _gp0
chk("…en pausa: «This project is on hold…» o «This job is on hold…»", "This project is on hold" in _n["PRJ-0001"]
    and "This job is on hold" in _n["JOB-0001"], _n)
chk("…sin empezar: «This project starts on…» o «This job starts on…»", "This project starts on" in _n["PRJ-0002"]
    and "This job starts on" in _n["JOB-0002"], _n)
chk("el asistente: el dinero de «one project … or a job (delivery, cages…), like JOB-0003»",
    "One project, like PRJ-0027, or a job (delivery," in fuente("core/chat_tools.py"))
chk("los partes y WhatsApp a sus agentes: «the project's stage plan», «about the project»",
    "onto the project's stage plan" in fuente("core/parte_agente.py")
    and "office must know about the project" in fuente("core/whatsapp_agente.py"))

# ── (2) H1 · «Earned, not invoiced» con el ID ──────────────────────────────────────────────────────────────────
sec("2. H1 · «Earned, not invoiced»: el trabajo con su ID, y la obra de nombre repetido con el suyo")
_FIL = [{"ID": "PRJ-0001", "Group": "G", "Name": "Bondi L2"}, {"ID": "PRJ-0002", "Group": "G", "Name": "Bondi L2"},
        {"ID": "PRJ-0003", "Group": "G", "Name": "Ryde"},
        {"ID": "JOB-0004", "Group": "G", "Name": "C8 — Test delivery"},
        {"ID": "JOB-0006", "Group": "G", "Name": "C8 — Test delivery"}]
_lp0, _dp0 = P.list_projects, INV.dinero_por_proyecto
P.list_projects = lambda *a, **k: [dict(r) for r in _FIL]
INV.dinero_por_proyecto = lambda g: {"PRJ-0001": {"certificable": 300}, "PRJ-0002": {"certificable": 200},
                                     "PRJ-0003": {"certificable": 100, "adelanto": 50},
                                     "JOB-0004": {"certificable": 500}, "JOB-0006": {"certificable": 500}}
try:
    _sf = F.sin_facturar_ids("G")
    _sc = F.contrato_sin_ganar_ids("G")
finally:
    P.list_projects, INV.dinero_por_proyecto = _lp0, _dp0
_nm = {k: n for k, n, v in _sf}
chk("la OBRA de nombre repetido lleva su ID; la que no se repite, limpia",
    _nm.get("PRJ-0001") == "Bondi L2 (PRJ-0001)" and _nm.get("PRJ-0002") == "Bondi L2 (PRJ-0002)"
    and _nm.get("PRJ-0003") == "Ryde", _nm)
chk("…el trabajo, su nombre limpio (la pantalla le pone el JOB siempre)", _nm.get("JOB-0004") == "C8 — Test delivery",
    _nm)
chk("…y lo de delante sigue igual (importes, orden)", [v for k, n, v in _sf] == [500.0, 500.0, 300.0, 200.0, 100.0]
    and [k for k, n, v in _sc] == ["PRJ-0003"], (_sf, _sc))
from core import projects_ui as PU                                  # noqa: E402
_r4, _r6 = (PU._rot_sinfac(j, "C8 — Test delivery", 500, "G").replace(chr(92) + "$", "$") for j in ("JOB-0004", "JOB-0006"))
chk("los dos trabajos de mismo nombre ya NO salen iguales: «C8 — Test delivery (JOB-0004 · job) · $500»",
    _r4 != _r6 and "C8 — Test delivery (JOB-0004 · job) · $500" in _r4 and "(JOB-0006 · job)" in _r6, (_r4, _r6))
_pu = fuente("core/projects_ui.py")
chk("…y en «Contract still ahead» también (`_nom_trabajo`)",
    'st.button(f":material/schedule: {_nom_trabajo(_pid, _nom) if P.es_trabajo(_pid) else _nom} · "' in _pu)

# ── (3) H3 · el tipo de trabajo desde la cotización ────────────────────────────────────────────────────────────
sec("3. H3 · Cotización → trabajo: el tipo que ya dice la cotización")
from core import quotes_ui as QU                                    # noqa: E402
_TIP = [{"ID": "JT-0002", "Name": "Cages", "ServiceID": ""}, {"ID": "JT-0001", "Name": "Delivery",
                                                              "ServiceID": "CAT-00008"},
        {"ID": "JT-0005", "Name": "Crane", "ServiceID": "CAT-00005"}, {"ID": "JT-0004", "Name": "Repair",
                                                                       "ServiceID": ""}]
_L1 = [{"catalogo_id": "CAT-00008", "precio_total": 561.0}]
_L2 = [{"catalogo_id": "CAT-00008", "precio_total": 622.2}, {"catalogo_id": "CAT-00005", "precio_total": 2196.0}]
_L3 = [{"catalogo_id": "CAT-00099", "precio_total": 10.0}, {"concepto": "free text", "precio_total": 50.0}]
chk("una entrega (CAT-00008) → Delivery, no Cages (el primero)", QU._tipo_de_lineas(_TIP, _L1) == "JT-0001")
chk("…con dos servicios con tipo, el de la línea que MÁS vale (la grúa)", QU._tipo_de_lineas(_TIP, _L2) == "JT-0005")
chk("…sin ninguno, nada (el primero de la lista)", QU._tipo_de_lineas(_TIP, _L3) == ""
    and QU._tipo_de_lineas(_TIP, []) == "")
_qs = fuente("core/quotes_ui.py")
chk("…y el desplegable nace en él", "index=_ids.index(_tipo_de_lineas(tipos, _lineas) or _ids[0])" in _qs)

# ── (4) H4 · «Quoted vs. actual» de un trabajo ─────────────────────────────────────────────────────────────────
sec("4. H4 · «Quoted vs. actual» de una cotización que pasó a trabajo")
_COT = {"ID": "COT-0023", "Group": "G", "Number": "0011", "TaxPct": "10", "ProjectID": "JOB-0008"}
_LIN = [{"concepto": "Delivery & transport", "cantidad": 1, "precio_total": 561.0, "costo_total": 510.0,
         "horas": 6.0}]
_JOB8 = {"ID": "JOB-0008", "Group": "G", "Name": "Delivery & transport · Coastal", "Status": "Scheduled",
         "JobJSON": '{"precio": {"origen": "quote", "precio": 561, "costo": 510, "horas": 6}}'}
_orig = (Q.get_cotizacion, Q.lineas_de, E.project_cost, P.get_project, P.project_hours, E.labor_breakdown,
         E.project_expenses, E.desglose_cotizado)
Q.get_cotizacion = lambda cid: dict(_COT)
Q.lineas_de = lambda c: [dict(x) for x in _LIN]
E.project_cost = lambda pid, g: {"total": 0.0, "mano_obra": 0.0, "compras": 0.0}
P.get_project = lambda pid: dict(_JOB8)
P.project_hours = lambda *a, **k: 0.0
E.labor_breakdown = lambda pid, g: {"items": [], "total": 0.0, "horas": 0.0, "sin_tarifa": [], "de_baja": []}
E.project_expenses = lambda pid: {"total": 0.0}
E.desglose_cotizado = lambda pid: None
try:
    _cmp = Q.comparacion("COT-0023")
    _JOB8["Status"] = "Done"
    _cmp_h = Q.comparacion("COT-0023")
finally:
    _JOB8["Status"] = "Scheduled"
chk("la comparación sabe que es un TRABAJO, con la ganancia de su ficha: 561 − 510 = 51 (nada gastado aún)",
    _cmp.get("trabajo") is True and _cmp.get("ganancia_trabajo") == 51.0 and _cmp.get("costo_ref") == 510.0, _cmp)
chk("…sin avance ni proyección (no está hecho)", _cmp["avance"] == 0.0 and _cmp["costo_proyectado"] is None
    and not _cmp["terminado"], _cmp)
chk("…hecho: terminado, y la ganancia real = precio − lo gastado (561)", _cmp_h["terminado"]
    and _cmp_h["ganancia_real"] == 561.0, _cmp_h)
from streamlit.testing.v1 import AppTest                            # noqa: E402
_CMP = {"v": _cmp}
Q.comparacion = lambda cid: dict(_CMP["v"])
GUION = r'''
import streamlit as st
from core import botones as _b
_b.instalar()
st.session_state.setdefault("auth", {"usuario": "ofi", "nombre": "Ofi", "rol": "administrator", "grupo": "G"})
from core import quotes_ui as QU
QU._comparacion("COT-0023", {"ID": "COT-0023", "ProjectID": "JOB-0008"})
_b.fin_de_pasada()
'''


def textos(a):
    return html.unescape(" | ".join([m.value for m in a.markdown] + [m.value for m in a.warning]
                                    + [m.value for m in a.info] + [m.value for m in a.caption]
                                    + [m.value for m in a.success] + [m.value for m in a.error]))


a = AppTest.from_string(GUION, default_timeout=120)
a.run()
chk("el bloque pinta sin errores", not a.exception, [e.message for e in a.exception][:2])
_t = textos(a)
_kp = " | ".join(str(b.label) for b in a.button)
chk("la cabecera lleva el ID del trabajo", "Quoted vs. actual — Delivery & transport · Coastal (JOB-0008)" in _t, _t[:300])
chk("«Expected profit» $51 (la regla del trabajo), y NO «there is no progress and no cost yet»",
    "Expected profit" in (_t + _kp) and "$51" in (_t + _kp) and "there is no progress" not in (_t + _kp), (_t + _kp)[:600])
chk("…ni la proyección ni el «with the project at 0%» de una obra", "At the current rate" not in _t
    and "with the project at" not in _t)
_bo = [b for b in a.button if b.key == "cot_job_open_COT-0023"]
chk("el botón abre EL TRABAJO, con su icono y su ID", len(_bo) == 1 and ":material/handyman:" in str(_bo[0].label)
    and "(JOB-0008)" in str(_bo[0].label) and not [b for b in a.button if b.key == "cot_prj_open_COT-0023"],
    [(b.key, b.label) for b in a.button])
_bo[0].click().run()
chk("…a su ficha (Projects → Jobs)", a.session_state["_job_open"] == "JOB-0008"
    and a.session_state["_admin_nav_pending"] == ("proyectos", "🧰 Trabajos"))
# ⚠️ trampa 1 (vista en la 1ª tanda de v728): sin nada gastado, la ganancia del trabajo (561 − 510) y la COTIZADA
# (la del pie, «you quoted $51») valen lo mismo, y «$51» salía aunque la cifra fuera «—». Con otro valor, la cifra
# tiene que ser la de su ficha.
_CMP["v"] = {**_cmp, "ganancia_trabajo": 77.0}
a = AppTest.from_string(GUION, default_timeout=120)
a.run()
_t77 = textos(a) + " | ".join(str(b.label) for b in a.button)
chk("…la cifra es la de su ficha (`ganancia_trabajo`), no la cotizada: con 77, «$77» y el pie con «$51»",
    "Expected profit" in _t77 and "$77" in _t77 and "you quoted $51" in _t77, _t77[:600])
_CMP["v"] = _cmp_h
a = AppTest.from_string(GUION, default_timeout=120)
a.run()
_t = textos(a) + " | ".join(str(b.label) for b in a.button)
chk("hecho: «Actual profit» $561 y «the job is done»", "Actual profit" in _t and "$561" in _t
    and "the job is done" in _t, _t[:500])
chk("…y tampoco proyecta un trabajo hecho («At the current rate…» es de una obra)", "At the current rate" not in _t
    and _cmp_h["costo_proyectado"] is not None, _cmp_h["costo_proyectado"])
_CMP["v"] = {**_cmp, "trabajo": False, "proyecto_id": "PRJ-0001", "proyecto": "Bondi L2"}
a = AppTest.from_string(GUION, default_timeout=120)
a.run()
_t = textos(a) + " | ".join(str(b.label) for b in a.button)
chk("una OBRA sigue como antes: «there is no progress and no cost yet» y su botón de carpeta",
    "there is no progress and no cost yet" in _t and [b for b in a.button if b.key == "cot_prj_open_COT-0023"]
    and "Quoted vs. actual — Bondi L2" in _t and "(PRJ-0001)" not in _t, _t[:400])
(Q.get_cotizacion, Q.lineas_de, E.project_cost, P.get_project, P.project_hours, E.labor_breakdown,
 E.project_expenses, E.desglose_cotizado) = _orig

# ── (5) WhatsApp en C: ─────────────────────────────────────────────────────────────────────────────────────────
sec("5. La captura de WhatsApp, en C:\\CopeX\\whatsapp («ya no vamos a usar más el disco D»)")
_pt = fuente("whatsapp_puente.py")
chk("el puente la busca en C: por defecto", 'CARPETA = os.environ.get("COPEX_WHATSAPP", r"C:\\CopeX\\whatsapp")' in _pt)
_conD = [f for f in ("whatsapp_puente.py", "core/whatsapp.py", "core/whatsapp_ui.py", "core/whatsapp_agente.py")
         if re.search(r"D:[\\/]+CopeX", fuente(f))]
chk("…y ningún fichero de WhatsApp de la app nombra ya D:", not _conD, _conD)

chk("nada de lo de arriba leyó la hoja (la red estaba cortada)", not RED, RED[:3])
print("\n" + "=" * 70)
print("RESULTADO: %d/%d OK" % (n_ok, n_ok + len(fallos)))
if fallos:
    print("FALLOS:")
    for f in fallos:
        print("  -", f)
    sys.exit(1)
print("TODO OK")
