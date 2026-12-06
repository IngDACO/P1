# -*- coding: utf-8 -*-
"""Batería de roturas de v727 (el DINERO de los trabajos: su coste y el de la obra con los suyos, su precio y su ganancia,
Finance, lo que falta por facturar, la contabilidad, el asistente, cotización → trabajo, el buscador, el Home, la ficha
con «Close and invoice» y E1, y los nombres de Finance). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite
(v455)."""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v727"
TOPE_S = 900
EX = "core/expenses.py"
FI = "core/finance.py"
IN = "core/invoices.py"
CO = "core/contable.py"
CT = "core/chat_tools.py"
QS = "core/quotes.py"
QU = "core/quotes_ui.py"
HU = "core/home_ui.py"
OU = "core/operaciones_ui.py"
JU = "core/jobs_ui.py"
PU = "core/projects_ui.py"

ROTURAS = [
    # ── el coste ──
    ("⚠️ el coste de los trabajos NO suma al total de la obra (D3)", EX,
     [('    total = round(compras + mo + tr["total"], 2)\n', '    total = round(compras + mo, 2)\n')]),
    ("los trabajos de una obra cogen los de OTRA obra", "core/jobs.py",
     [('if str(j.get("ParentID", "")) == str(pid)]', 'if str(j.get("ParentID", ""))]')]),
    ("⚠️ T5 · lo de los trabajos CRECE con el avance al proyectar", EX,
     [('    return {"proyectado": round(mo_proj + compras + comp + trab, 2), "metodo": "sin_cotizacion"}',
       '    return {"proyectado": round((mo + trab) * 100.0 / av + compras + comp, 2), "metodo": "sin_cotizacion"}')]),
    # ── el ingreso ──
    ("⚠️ sin hacer, la ganancia contra lo gastado (no contra el coste con que se valoró)", FI,
     [('        ref = max(ref, round(_num(_pr.get("costo")), 2))\n', '        pass\n')]),
    ("un trabajo sin precio sale con ganancia (− su coste)", FI,
     [('            "ganancia": round(precio - ref, 2) if precio > 0 else 0.0,',
       '            "ganancia": round(precio - ref, 2),')]),
    ("el cancelado vale su precio (no lo facturado)", FI,
     [('    if est == J.CANCELADO or (est == J.ARCHIVADO and J.datos(job).get("antes") == J.CANCELADO):',
       '    if False:')]),
    ("⚠️ el de una obra tiene ingreso propio (se facturaría dos veces)", FI,
     [('        return {**base, "margen_pct": 0.0, "ingreso": 0.0, "ganancia": 0.0, "modelo": "trabajo_obra"}\n', '')]),
    ("la obra no lleva lo de sus trabajos a COSTO", FI,
     [('    mat = round(E.project_expenses(pid)["total"] + _trab, 2)', '    mat = round(E.project_expenses(pid)["total"], 2)')]),
    # ── Finance ──
    ("⚠️ Expenses no ve los aislados (su dinero desaparece)", EX,
     [('    proys = proys + [j for j in _todos_trab if str(j.get("ParentID", "")).strip() not in _ids_obra]\n', '')]),
    ("las compras de un trabajo salen como huérfanas", EX,
     [('    _ids = {str(p.get("ID", "")) for p in proys} | {str(j.get("ID", "")) for j in _todos_trab}',
       '    _ids = {str(p.get("ID", "")) for p in proys if not P.es_trabajo(p)}')]),
    ("Profitability mete los aislados entre las obras", FI,
     [('        if r.get("trabajo"):\n            _j = prjs.get(pid) or {}', '        if False:\n            _j = prjs.get(pid) or {}')]),
    ("Profitability: uno sin precio suma a la ganancia", FI,
     [('    _tc = [x for x in trabajos if not x["sin_precio"]]', '    _tc = list(trabajos)')]),
    ("«con precio» cuenta el cancelado", FI,
     [('          "n_precio": sum(1 for x in _tc if x.get("modelo") == "trabajo"),', '          "n_precio": len(_tc),')]),
    # ── facturar ──
    ("⚠️ el aislado se gana ANTES de hacerse (se facturaría por adelantado sin decirlo)", IN,
     [('            ganado = ingreso if _J.estado(p) in (_J.HECHO, _J.CERRADO, _J.ARCHIVADO) else 0.0',
       '            ganado = ingreso')]),
    ("⚠️ el de una obra se factura SOLO (dos veces)", IN,
     [('    for p in _P.list_projects(grupo=grupo, incluir_archivados=incluir_archivados, incluir_trabajos=True):\n'
       '        if _P.es_trabajo(p) and str(p.get("ParentID", "")).strip():\n            continue\n',
       '    for p in _P.list_projects(grupo=grupo, incluir_archivados=incluir_archivados, incluir_trabajos=True):\n')]),
    ("pendiente por obra CON trabajos no los trae", IN,
     [('    for p in _P.list_projects(grupo=grupo, incluir_archivados=incluir_archivados, incluir_trabajos=incluir_trabajos):',
       '    for p in _P.list_projects(grupo=grupo, incluir_archivados=incluir_archivados):')]),
    ("⚠️ el de una obra sale en lo pendiente por obra (su factura, dos veces)", IN,
     [('        pid = str(p.get("ID", ""))\n        if _P.es_trabajo(p) and str(p.get("ParentID", "")).strip():\n'
       '            continue\n        try:\n            v = pendiente_de_facturar(pid, grupo, p)',
       '        pid = str(p.get("ID", ""))\n        try:\n            v = pendiente_de_facturar(pid, grupo, p)')]),
    ("P&L por obra: el de una obra con su fila (contado dos veces)", FI,
     [('        if P.es_trabajo(p) and str(p.get("ParentID", "")).strip() in _obras:\n            continue\n', '')]),
    ("P&L por obra: la obra sin lo de sus trabajos", FI,
     [('            mo, co = round(mo + _tr["mo"], 2), round(co + _tr["compras"], 2)', '            pass')]),
    # ── contabilidad y asistente ──
    ("⚠️ contabilidad: el de una obra con su PROPIA opción (su coste no caería en la obra)", CO,
     [('            etq[jid] = (_opcion_seguimiento(par, etq.get(par, "")) if par\n',
       '            etq[jid] = (f"{jid}" if par\n')]),
    ("contabilidad: el aislado sin su código", CO,
     [('                        else f"{jid} {str(j.get(\'Name\', \'\')).strip()}".strip())',
       '                        else str(j.get(\'Name\', \'\')).strip())')]),
    ("el asistente da precio $0 a uno sin precio", CT,
     [('    return {**out, "price_ex_tax": r.get("ingreso") if not r.get("sin_precio") else None,',
       '    return {**out, "price_ex_tax": r.get("ingreso"),')]),
    ("el asistente da precio al de una obra", CT,
     [('    if par:\n        return {**out, "part_of_project": par,', '    if False:\n        return {**out, "part_of_project": par,')]),
    # ── cotización → trabajo ──
    ("⚠️ el trabajo de una cotización se valora CON impuesto", QS,
     [('              "precio": round(_num(_tot["subtotal"]), 2), "costo": round(_num(_tot["costo"]), 2),',
       '              "precio": round(_num(_tot["total"]), 2), "costo": round(_num(_tot["costo"]), 2),')]),
    ("⚠️ una cotización que ya creó algo crea otro trabajo", QS,
     [('    c = get_cotizacion(cid)\n    if not c:\n        return False, t("Quote not found.")\n'
       '    if str(c.get("ProjectID", "")).strip():\n        return False, (t("This quote already created project") + f" {c.get(\'ProjectID\')}.")\n'
       '    _pid_t = obra_del_trato(c)[0]\n    if _pid_t:\n'
       '        return False, t("This project already exists: {p}. Accepting this version updates it instead.", p=_pid_t)\n'
       '    lineas = lineas_de(c)\n    if not lineas:\n        return False, t("The quote has no lines.")\n'
       '    _tot = totales(lineas, _num(c.get("TaxPct")))\n    from core import jobs as J\n',
       '    c = get_cotizacion(cid)\n    if not c:\n        return False, t("Quote not found.")\n'
       '    lineas = lineas_de(c)\n    if not lineas:\n        return False, t("The quote has no lines.")\n'
       '    _tot = totales(lineas, _num(c.get("TaxPct")))\n    from core import jobs as J\n')]),
    ("la cotización no apunta al trabajo", QS,
     [('    _set(w, row, {"Status": ACEPTADA, "ProjectID": res})\n    _invalidate()\n    try:\n'
       '        from core import auditoria\n        auditoria.registrar("cotizacion", cid, {"Status": [estado_de(c), ACEPTADA], '
       '"ProjectID": ["", res]},\n                            grupo=str(c.get("Group", "")))\n'
       '    except Exception as e:\n        logger.warning("quotes: no se pudo auditar la aceptación de %s (trabajo): %s", cid, e)\n',
       '    _invalidate()\n    try:\n'
       '        from core import auditoria\n        auditoria.registrar("cotizacion", cid, {"Status": [estado_de(c), ACEPTADA], '
       '"ProjectID": ["", res]},\n                            grupo=str(c.get("Group", "")))\n'
       '    except Exception as e:\n        logger.warning("quotes: no se pudo auditar la aceptación de %s (trabajo): %s", cid, e)\n')]),
    ("«Create the job» no pasa la dirección", QU,
     [('            ok, msg = Q.aceptar_y_crear_trabajo(c.get("ID"), tipo_id=tipo, titulo=titulo, ubicacion=ubic,',
       '            ok, msg = Q.aceptar_y_crear_trabajo(c.get("ID"), tipo_id=tipo, titulo=titulo, ubicacion="",')]),
    # ── el buscador y el Home ──
    ("el buscador no encuentra por el ID viejo (T1)", HU,
     [('            r = _rank(jid, _jb.get("Name"), _jb.get("Type"), _jb.get("Client"), _jb.get("Location"), _desde)',
       '            r = _rank(jid, _jb.get("Name"), _jb.get("Type"), _jb.get("Client"), _jb.get("Location"))')]),
    ("«Open jobs» cuenta también los cerrados", OU,
     [('        _abiertos = [j for j in J.list_jobs(grupo) if J.estado(j) in J.ABIERTOS]',
       '        _abiertos = J.list_jobs(grupo)')]),
    ("«Work to bill» no suma los trabajos", OU,
     [('            _c = _num(I.por_certificar(str(j.get("ID", "")), grupo, j).get("certificable"))\n            _cert += _c\n',
       '            _c = 0.0\n            _cert += _c\n')]),
    ("Next 7 days: el que empieza no sale", OU,
     [('            if _e == J.PROGRAMADO and fi and hoy <= fi <= lim:', '            if False:')]),
    ("Needs you: los hechos por cerrar no salen", OU,
     [('        _hechos = [j for j in _js if J.estado(j) == J.HECHO]', '        _hechos = []')]),
    # ── la ficha ──
    ("⚠️ E1 · «Close and invoice» cierra a $0 uno SIN precio", JU,
     [('                if F.precio_trabajo(job) > 0:\n                    _diferir("cerrar_facturar", jid)\n',
       '                _diferir("cerrar_facturar", jid)\n')]),
    ("E1 · el precio tecleado no se guarda antes de cerrar", JU,
     [('            if p.get("precio"):\n', '            if False:\n')]),
    ("«Close and invoice» cierra pero no abre la factura", JU,
     [('            if ok:\n                from core.projects_ui import _ir_a_facturar\n                _ir_a_facturar(jid, grupo)\n'
       '                msg = t("Job {j} closed. Its invoice, ready to check:", j=jid)\n',
       '            if ok:\n                msg = t("Job {j} closed. Its invoice, ready to check:", j=jid)\n')]),
    ("cerrado y sin facturar: no ofrece «Invoice»", JU,
     [('        if _pend > 0:\n            if st.button(t(":material/receipt_long: Invoice {x}", x=T.dinero(_pend, 0)),',
       '        if False:\n            if st.button(t(":material/receipt_long: Invoice {x}", x=T.dinero(_pend, 0)),')]),
    # ── pantallas de Finance y nombres ──
    ("Profitability sin el bloque de los aislados", PU,
     [('    _rent_trabajos(data, grupo)\n', '')]),
    ("«Open» de un aislado en Profitability abre la cartera", PU,
     [('                st.session_state["_job_open"] = str(x["id"])\n                _ir_a("proyectos", "🧰 Trabajos")\n'
       '        if tt.get("n_sin_precio"):',
       '                st.session_state["_prjsel_pending"] = str(x["id"])\n                _ir_a("proyectos", "📊 Proyectos")\n'
       '        if tt.get("n_sin_precio"):')]),
    ("vuelve «Cost charged to jobs» (las obras llamadas «jobs» junto a «Standalone jobs»)", PU,
     [('t("Cost charged to projects and jobs")', 't("Cost charged to jobs")')]),
    ("un día olvidado ya no se añade a un trabajo", PU,
     [('P.list_projects(grupo=grupo, incluir_internos=True, incluir_trabajos=True)\n',
       'P.list_projects(grupo=grupo, incluir_internos=True)\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", FI,
           [("def precio_trabajo(job) -> float:\n", "# (control) comentario inocuo\ndef precio_trabajo(job) -> float:\n")])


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
