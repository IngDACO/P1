# -*- coding: utf-8 -*-
"""Batería de roturas de v726 (los TRABAJOS que no son obra: el cerrojo de la cartera, el ciclo, el tablero, el fichaje,
Projects → Jobs y el campo). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v726"
TOPE_S = 900
JB = "core/jobs.py"
JU = "core/jobs_ui.py"
PR = "core/projects.py"
PU = "core/projects_ui.py"
RO = "core/roster.py"
RU = "core/roster_ui.py"
TC = "core/timeclock.py"
TU = "core/timeclock_ui.py"

ROTURAS = [
    # ── el cerrojo ──
    ("⚠️ la cartera VE los trabajos (sus cifras, su avance y su SPI dejarían de ser de obras)", PR,
     [("        if not incluir_trabajos and es_trabajo(r):\n            continue\n", "")]),
    ("⚠️ el fichaje no ofrece los trabajos", TU,
     [("                usuario, grupo=grupo, incluir_internos=True, incluir_trabajos=True)",
       "                usuario, grupo=grupo, incluir_internos=True)")]),
    # v767 · re-anclada: el Pre-Start usa la lista de Fichaje (`timeclock_ui._proyectos_para`, AI18); la misma
    # rotura: los trabajos fuera de la lista del Pre-Start
    ("el Pre-Start del campo no ofrece los trabajos", "core/prestart_ui.py",
     [('    return con_la_fichada(timeclock_ui._proyectos_para(rol, usuario, grupo)[0], usuario, grupo)',
       '    return con_la_fichada([p for p in timeclock_ui._proyectos_para(rol, usuario, grupo)[0] if not P.es_trabajo(p)], usuario, grupo)')]),
    ("la lista de trabajos trae también las obras", JB,
     [("incluir_trabajos=True)\n           if P.es_trabajo(p)]", "incluir_trabajos=True)]")]),
    # ── validar ──
    ("⚠️ un tipo de OTRA empresa vale", JB,
     [('    if not tp or str(tp.get("Group", "")) != str(grupo):\n        return t("Choose the type of job.")\n'
       '    if not str(titulo',
       '    if not tp:\n        return t("Choose the type of job.")\n    if not str(titulo')]),
    ("⚠️ una obra de OTRA empresa vale como «parte de»", JB,
     [('if not _o or P.es_trabajo(_o) or P.es_interno(_o) or str(_o.get("Group", "")) != str(grupo):',
       'if not _o or P.es_trabajo(_o) or P.es_interno(_o):')]),
    ("«25:00» pasa como hora", JB,
     [('if 0 <= h <= 23 and 0 <= m <= 59 else ""', 'if True else ""')]),
    # ── crear ──
    ("con día y cuadrilla NO va al tablero", JB,
     [("    if al_tablero and crew and d1 and est in (PROGRAMADO, EN_CURSO):\n", "    if False:\n")]),
    ("el cliente no sale de la obra", JB,
     [('        cliente = cliente or str(obra.get("Client", ""))\n', "")]),
    ("el checklist no sale del tipo", JB,
     [("else checklist_de_tipo(tp)}", "else []}")]),
    # ── programar y el tablero ──
    ("⚠️ reprogramar NO quita lo viejo del tablero (el trabajo saldría dos veces)", JB,
     [('        R.limpiar_proyecto(job.get("Group"), jid, desde=clock.today(job.get("Group")))\n        if al_tablero',
       "        if al_tablero")]),
    ("asignado en el tablero, escribe aunque nada cambie", JB,
     [("    if campos:\n        _guardar(jid, d, campos)\n", "    _guardar(jid, d, campos)\n")]),
    # ── el ciclo ──
    ("⚠️ la oficina cierra uno que no está «Done» (T4)", JB,
     [("return _cambiar(jid, usuario, CERRADO, permitido=(HECHO,))", "return _cambiar(jid, usuario, CERRADO)")]),
    ("⚠️ «Done» sin una línea (D4)", JB,
     [('    if not str(nota or "").strip():\n        return False, t("Write one line',
       '    if False:\n        return False, t("Write one line')]),
    ("fichar en uno «Done» lo devuelve a «In progress»", JB,
     [("if job and estado(job) in (POR_PROGRAMAR, PROGRAMADO):", "if job and estado(job) in (POR_PROGRAMAR, PROGRAMADO, HECHO):")]),
    ("reanudar no vuelve a donde estaba", JB,
     [('    volver = d.pop("antes", "") or (PROGRAMADO if job.get("StartDate") and cuadrilla(job) else POR_PROGRAMAR)\n',
       "    volver = POR_PROGRAMAR\n")]),
    ("⚠️ cancelar NO lo saca del tablero", JB,
     [('            R.limpiar_proyecto(job.get("Group"), jid, desde=clock.today(job.get("Group")))\n'
       "        except Exception as e:\n            logger.warning(\"jobs.cancelar",
       "            pass\n        except Exception as e:\n            logger.warning(\"jobs.cancelar")]),
    ("⚠️ lo archivado no vuelve (v340)", JU,
     [('            _diferir("restaurar", jid)\n', "            pass\n")]),
    ("restaurar un archivado lo deja en «Closed» aunque estuviera cancelado", JB,
     [("        volver = volver if volver in (CERRADO, CANCELADO) else CERRADO\n", "        volver = CERRADO\n")]),
    ("se archiva uno abierto", JB,
     [("    if estado(job) not in (CERRADO, CANCELADO):\n        return False, t(\"Only a closed",
       "    if False:\n        return False, t(\"Only a closed")]),
    # ── el campo ──
    ("⚠️ el campo ve los trabajos de OTRO", JB,
     [("if str(usuario) not in cuadrilla(j) or estado(j) in FUERA:", "if estado(j) in FUERA:")]),
    ("el campo ve el trabajo de dentro de 4 semanas", JB,
     [("if a and (a > hasta or", "if a and (False or")]),
    ("el de hoy no va primero", JB,
     [("key=lambda j: (not del_dia(j, hoy), ", "key=lambda j: (")]),
    ("uno «In progress» atrasado se esconde", JB,
     [('(b and b < hoy.isoformat() and estado(j) != EN_CURSO)', '(b and b < hoy.isoformat())')]),
    ("⚠️ un tipo que no se encuentra NO pide el Pre-Start", JB,
     [('    if not tp:\n        return True\n    return str(tp.get("PreStart"',
       '    if not tp:\n        return False\n    return str(tp.get("PreStart"')]),
    ("T1 · un enlace viejo a la PRJ convertida no encuentra su trabajo", JB,
     [('        if datos(j).get("desde") == pid:', "        if False:")]),
    # ── el tablero ──
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("⚠️ poner un trabajo en el tablero PISA lo que la persona tenía ese día", RO,
     [('                items = [{"a": it["asig"], "i": it["ini"], "f": it["fin"]} for it in cell["items"]]\n                items.append({"a": str(jid)',
       '                items = []\n                items.append({"a": str(jid)')]),
    ("se ponen los días ya pasados", RO,
     [("ini0, ini = ini, max(ini, _hoy)", "ini0, ini = ini, ini")]),
    ("el sábado entra aunque el trabajo no empiece ni acabe en él", RO,
     [("if f.weekday() < 5 or f in (ini0, fin):", "if True:")]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("lo mismo otra vez: se pone dos veces", RO,
     [('                if str(jid) in cell["asigs"]:\n                    ya += 1\n                    continue\n', '')]),
    ("⚠️ copiar la semana arrastra los trabajos (repetiría una entrega hecha)", RO,
     [('                 and not str(proyecto_de(it["asig"], tidx) or it["asig"]).startswith("JOB-")]', "]")]),
    ("el tablero no pinta el trabajo con el color de su tipo", RO,
     [('"Color": J.color_tipo(_tp, _color_proyecto(pid))', '"Color": _color_proyecto(pid)')]),
    # ── el fichaje ──
    ("⚠️ salir de una ENTREGA pide el Pre-Start", TC,
     [("            if not _J.necesita_prestart(prj):\n                return []\n", "            pass\n")]),
    ("fichar en un trabajo no lo pasa a «In progress»", TC,
     [("            _J.al_fichar(str(proyecto_id), usuario or nombre)", "            pass")]),
    ("fichar en una entrega saca el aviso del Pre-Start", TU,
     [("            if not _JB.necesita_prestart(_JB.get(pid)):\n                return\n", "            pass\n")]),
    # ── Projects → Jobs ──
    ("⚠️ la puerta de las acciones no mira la empresa", JU,
     [('    if a not in ("tipo_nuevo", "sembrar"):\n', "    if False:\n")]),
    ("⚠️ la ficha de un trabajo de OTRA empresa se abre", JU,
     [('    if not tenant.exigir(job, t("This job")):\n        return\n', "")]),
    ("la ficha no sigue el enlace viejo", JU,
     [("        _alias = J.por_alias(jid)", '        _alias = ""')]),
    ("«Close» en uno «To schedule»", JU,
     # v727 · re-anclada: dentro de «Done» va primero «Close and invoice» (el aislado)
     [("    if est == J.HECHO:\n        if aislado:\n",
       "    if est in (J.HECHO, J.POR_PROGRAMAR):\n        if aislado:\n")]),
    ("el plan no se abre en uno «To schedule»", JU,
     [("_programar(job, grupo, abierto=(est == J.POR_PROGRAMAR))", "_programar(job, grupo, abierto=False)")]),
    ("la cifra «Done — to close» no filtra", JU,
     [('    if f == "done":\n        return e == J.HECHO', '    if f == "done":\n        return True')]),
    ("pulsar otra vez la cifra no quita el filtro", JU,
     [('st.session_state["_jobs_f"] = "" if _f == k else k', 'st.session_state["_jobs_f"] = k')]),
    ("«Open» no abre la ficha", JU,
     [('                if d.button(t("Open"), key="jobs_o_" + jid, width="stretch"):\n'
       '                    st.session_state["_job_open"] = jid\n',
       '                if d.button(t("Open"), key="jobs_o_" + jid, width="stretch"):\n'
       '                    pass\n')]),
    ("T3 · el beneficio no sale del margen de la empresa", JU,
     [("else round(costo * _m / 100.0, 2)", "else 0.0")]),
    ("el precio del catálogo se guarda como «typed»", JU,
     [('return {"origen": "catalogue", "catalogo_id": el,', 'return {"origen": "typed", "catalogo_id": el,')]),
    ("«Add the usual ones» no siembra", JU,
     [('                     width="stretch"):\n            _diferir("sembrar", "")\n',
       '                     width="stretch"):\n            pass\n')]),
    # ── el campo ──
    ("⚠️ «Clock in to this job» ficha en la OBRA, no en el trabajo", JU,
     [('timeclock_ui._fichar(_mi_nombre(), str(j.get("Name", "")), grupo, usuario, jid)',
       'timeclock_ui._fichar(_mi_nombre(), str(j.get("Name", "")), grupo, usuario, str(j.get("ParentID", "")) or jid)')]),
    ("la tarjeta de hoy sin la franja", JU,
     [('_chips.append(T.chip(t("today") + (f" · {h1}–{h2}" if h1 and h2 else ""), T.AZUL))',
       '_chips.append(T.chip(t("today"), T.AZUL))')]),
    # ── las piezas ──
    ("⚠️ `JobTypes` fuera del lote (leería vacío para siempre)", "core/hojas.py",
     [('    "JobTypes",\n', "")]),
    ("tocar Jobs en el menú no cierra la ficha", "core/home_ui.py",
     [('("proyectos", "🧰 Trabajos"): ("_job_open", "_job_nuevo", "_jobt_open"),',
       '("proyectos", "🧰 Trabajos"): ("_job_nuevo", "_jobt_open"),')]),
    ("T1 · en la cartera, el enlace viejo a la PRJ convertida se queda en «not found»", PU,
     [("            _jal = _JB.por_alias(str(_open))", '            _jal = ""')]),
    ("T5 · la pestaña Costs de la obra no enseña sus trabajos", PU,
     [("            _JBU.bloque_obra(pid, grupo)", "            pass")]),
    ("⚠️ «My jobs» del campo se va", PU,
     [("        _n_jobs = _JBU.tarjetas_campo(usuario, grupo)", "        _n_jobs = 0")]),
    ("el botón «Jobs» del tablero ya no lleva a Projects → Jobs", RU,
     [('            if _k == "cat":          # v726 · los trabajos viven en Projects → Jobs\n'
       '                st.session_state["_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")\n',
       '            if _k == "cat":          # v726 · los trabajos viven en Projects → Jobs\n'
       '                st.session_state["_panel_tool"] = "cat"\n')]),
    ("«→ trabajo» de una celda abre la cartera, no su ficha", RU,
     [('                st.session_state["_job_open"] = _pv\n'
       '                st.session_state["_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")\n',
       '                st.session_state["_prjsel_pending"] = _pv\n'
       '                st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", JB,
           [("def de_persona(grupo, usuario, desde=None, dias: int = 7) -> list:\n",
             "# (control) comentario inocuo\ndef de_persona(grupo, usuario, desde=None, dias: int = 7) -> list:\n")])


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
