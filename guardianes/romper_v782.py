# -*- coding: utf-8 -*-
"""Batería de roturas de v782 (las mejoras de los informes de Codex, sección B del 21/12/2026). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: el dinero de un cliente decidido sin elegirlo, un certificado que no se abre dado por
entregado, un documento interno a la vista del campo y lo tecleado que se pierde.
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
G = "verif_v782"
TOPE_S = 900
HO, TA, TH, DS, HU = "core/home_ui.py", "core/tareas.py", "core/theme.py", "core/drive_store.py", "core/handover_ui.py"
PU, HP, IU, CL, F = "core/projects_ui.py", "core/handover_pack.py", "core/invoices_ui.py", "core/claims_ui.py", "core/finance.py"
QU, CO, BU, C, CU = "core/quotes_ui.py", "core/contable_ui.py", "core/busqueda.py", "core/clientes.py", "core/clientes_ui.py"
CA, JU, J, TC, TU = "core/catalogo_ui.py", "core/jobs_ui.py", "core/jobs.py", "core/timeclock.py", "core/timeclock_ui.py"
PS, PL, SU, RC, BE = "core/plan_store.py", "core/plan_ui.py", "core/survey_ui.py", "core/rail_cut_ui.py", "core/belting_ui.py"
BC, PB, EV, PR, LI = "core/buffer_cut_ui.py", "core/plumb_ui.py", "core/estado_vivo.py", "core/prestart_ui.py", "core/library.py"
UC, NE, DL, TP = "core/ui_common.py", "core/necesita_ui.py", "core/daily_log_ui.py", "core/tool_pdf.py"
AU = "core/ausencias_ui.py"
_RED = os.environ.get("COPEX_RED", "")
INTENTOS = []        # lo que el arnés paró en la ÚLTIMA pasada («host MÉTODO»), para decir QUÉ rotura abre el camino


def _tam_red():
    try:
        return os.path.getsize(_RED) if _RED else 0
    except OSError:
        return 0


def _intentos(desde):
    if not _RED:
        return []
    try:
        with open(_RED, "rb") as f:
            f.seek(desde)
            texto = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [l.strip() for l in texto.splitlines() if l.rstrip().endswith("BLOQUEADA")]


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope). En `INTENTOS`, lo que el arnés paró en ella."""
    desde = _tam_red()
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        INTENTOS[:] = _intentos(desde)
        return None
    INTENTOS[:] = _intentos(desde)
    return r.returncode == 0


def di_intentos():
    if INTENTOS:
        print("           ↳ el arnés paró %d intento(s) de escribir: %s" % (len(INTENTOS), "; ".join(sorted(set(INTENTOS)))))


ROTURAS = [
    ('B4 · las tareas no salen en el buscador', HO,
     [('            for _ta in _TA.del_grupo(grupo):\n',
       '            for _ta in []:\n')]),
    ('B4 · salen también las hechas', TA,
     [('and _activa(r) and not hecha(r)\n            and str(r.get("Text", "")).strip()]\n\n\ndef para_oficina',
       'and _activa(r)\n            and str(r.get("Text", "")).strip()]\n\n\ndef para_oficina')]),
    ('B4 · tocarla abre la obra en Status', HO,
     [('        st.session_state["_prj_sec_pending"] = "✅ Tareas"\n',
       '')]),
    ('⚠️ B4 · el campo ve las tareas de todos', HO,
     [('    if _rol() == "administrator":\n        try:\n            from core import admin_digest as _AD',
       '    if True:\n        try:\n            from core import admin_digest as _AD')]),
    ('B4 · las palabras, solo seguidas', HO,
     [('            elif busqueda.contiene(qn, cn):',
       '            elif qn in cn:')]),
    ('⚠️ B6 · «←» cae siempre en Status', HO,
     [('        st.session_state["_prj_sec_pending"] = _pest                # v782 · B6\n',
       '        pass\n')]),
    ('B6 · la pestaña no se apunta', HO,
     [('        _pest[_p] = st.session_state["cpxseg_prj_sec"]\n',
       '')]),
    ('B9 · la burbuja tapa lo último', TH,
     [('padding-top: 2.2rem; padding-bottom: 9.5rem;',
       'padding-top: 2.2rem; padding-bottom: 6rem;')]),
    ('B12 · plegado, no dice que el parte va a otro día', DL,
     [('if _dsel and _dsel != _hoy else',
       'if False else')]),
    ('⚠️ B3 · cualquier cosa vale como PDF', DS,
     [('.endswith(".pdf") and b"%PDF" not in bytes(datos or b"")[:1024]',
       '.endswith(".pdf") and False')]),
    ('B3 · un PDF con bytes delante se rechaza', DS,
     [('b"%PDF" not in bytes(datos or b"")[:1024]',
       'not bytes(datos or b"").startswith(b"%PDF")')]),
    ('⚠️ B3 · se adjunta al expediente', HU,
     [('        if DS.no_es_lo_que_dice(fh.name, fh.getvalue()):\n',
       '        if False:\n')]),
    ('B3 · Files lo sube igual', PU,
     [('            elif drive_store.no_es_lo_que_dice(up.name, up.getvalue()):',
       '            elif False:')]),
    ('B3 · el índice no dice qué es «On file»', HP,
     [('The app does not check what the file says: read it ',
       'Read it ')]),
    ('⚠️ B16 · en una sede, «Client report»', PU,
     [('and P.es_interno(P.get_project(pid) or {}) else 0)',
       'and False else 0)')]),
    ('B16 · el botón de subir, encendido sin archivo', PU,
     [('type="primary", disabled=up is None, help=t("Choose the file first.")',
       'type="primary", help=t("Choose the file first.")')]),
    ('B16 · la cabecera de las sedes no cuenta las archivadas', PU,
     [('str(len(_vis) + (len(_arch) if _ver_arch else 0))',
       'str(len(_vis))')]),
    ('B32 · borrar un archivo, en silencio', PU,
     [('        st.toast(t("Deleting «{x}»…", x=_pend.get("nombre") or t("file")), icon=":material/delete:", duration="long")\n',
       '')]),
    ('⚠️ B10 · «Refund it» viene puesto', IU,
     [('_ops, format_func=_rot, key=clave, index=None)',
       '_ops, format_func=_rot, key=clave)')]),
    ('⚠️ B10 · se anula sin decir qué pasa con el dinero', IU,
     [('type="primary", disabled=_sin_dest):',
       'type="primary"):')]),
    ('B28 · «Invoiced» enseña las anuladas', IU,
     [('t("all invoices"), "Emitidas")',
       't("all invoices"), "Todas")')]),
    ('B28 · el filtro nuevo las incluye', IU,
     [('"Emitidas": (("pendiente", "parcial", "vencida", "cobrada"), "Invoiced")',
       '"Emitidas": (("pendiente", "parcial", "vencida", "cobrada", "anulada"), "Invoiced")')]),
    ('B20 · la lista filtrada, sin decir que las cifras no lo están', UC,
     [('    if filtrado:\n        st.caption(',
       '    if False:\n        st.caption(')]),
    ('B20 · se dice siempre', UC,
     [('    if filtrado:\n        st.caption(',
       '    if True:\n        st.caption(')]),
    ('⚠️ B11 · «Cancel» tira la factura a medias', IU,
     [('    if _sale and st.session_state.get("_fac_borrador"):\n',
       '    if False:\n')]),
    ('B11 · pregunta aunque no haya nada', IU,
     [('bool(str(_nota or "").strip()) or edicion._con_ediciones(_klin)',
       'True')]),
    ('B11 · la siguiente hereda la pregunta', IU,
     [('        for _x in ("_fac_salir_conf", "_fac_borrador"):\n            st.session_state.pop(_x, None)\n',
       '')]),
    ('⚠️ B14 · el aviso dice el precio entero con un depósito tecleado', IU,
     [('    if abs(suma - n["prop"]) < 0.005:\n        return n["texto"]\n',
       '    return n["texto"]\n')]),
    ('B14 · lo hecho también es adelanto', IU,
     [('    de_mas = round(suma - max(0.0, n["cert"]), 2)\n',
       '    de_mas = round(suma, 2)\n')]),
    ('B14 · el aviso no se pinta', IU,
     [('            if _tx:\n                st.markdown(_tx)\n',
       '            if False:\n                st.markdown(_tx)\n')]),
    ('B14 · 33,33 % es «33.3%»', CL,
     [('    return f"{x:.1f}" if abs(x - round(x, 1)) < 0.005 else f"{x:.2f}"\n',
       '    return f"{x:.1f}"\n')]),
    ('B13 · las compras por categoría, con el impuesto dentro', F,
     [('            _de_cat = lambda f: _CT.compra_sin_impuesto(f.get("Amount"), _num(_pct), True)[0]       # noqa: E731\n',
       '            pass\n')]),
    ('B13 · una sin categoría se pierde', F,
     [('        _k = str(r.get("Category", "") or "").strip() or E.SIN_CATEGORIA\n',
       '        _k = str(r.get("Category", "") or "").strip()\n')]),
    ('B13 · Summary no las enseña', PU,
     [('                if len(_cats) > 1:       # v782',
       '                if False:       # v782')]),
    ('B13 · sin nóminas, sin categorías', PU,
     [('                if len(_cats) > 1:       # v782',
       '                if len(_comp) > 1 and len(_cats) > 1:       # v782')]),
    ('B13 · $56 es «0%»', PU,
     [('{_esc(_pct(pct))}%',
       '{pct:.0f}%')]),
    ('B20 · «Invoiced by client» no dice que va con GST', PU,
     [('+ " " + t("— GST included; «Income» above is without it"))',
       ')')]),
    ('B13 · se borra un recibo sin decir cuál', PU,
     [('                               + "  \\n" + _lbl)           # v782',
       '                               )           # v782')]),
    ('B5 · sin el importe exacto', QU,
     [('help=t("Exactly {x}. Shows them in the list.", x=T.dinero(_ex)) if _ex is not None else None',
       'help=None')]),
    ('B31 · el botón no dice de qué fechas es', CO,
     [('t(":material/download: Invoices (CSV)") + _peri',
       't(":material/download: Invoices (CSV)")')]),
    ('B17 · las palabras, solo en su orden', BU,
     [('    return all(p in _donde for p in normalizar(q).split())\n',
       '    return normalizar(q).strip() in _donde\n')]),
    ('B17 · una activa se da por archivada', C,
     [('            return str(r.get("ID", "")) if str(r.get("Active", "SI")).upper() in ("NO", "FALSE", "0") else ""\n    return ""\n',
       '            return str(r.get("ID", ""))\n    return ""\n')]),
    ('⚠️ B17 · «already exists» sin salida', CU,
     [('        if _ar:\n            st.warning(t("«{x}» already exists, archived.',
       '        if False:\n            st.warning(t("«{x}» already exists, archived.')]),
    ('B17 · recuperar no la abre', CU,
     [('                    st.session_state["_cli_open"] = _ar\n',
       '')]),
    ('B30 · el nombre de otro, sin avisar', CA,
     [('            _dups = CAT.homonimos(grupo, nombre, cid) if _nnorm(nombre) != _nnorm(it.get("Name", "")) else []\n',
       '            _dups = []\n')]),
    ('⚠️ B30 · y no hay forma de guardarlo', CA,
     [('            if _dups and st.session_state.get("_cat_ed_dup") != (str(cid), _nnorm(nombre)):\n',
       '            if _dups:\n')]),
    ('⚠️ B18 · un tipo rechazado borra lo escrito', JU,
     [('            if ok:                        # v782 · B18 (AL03 de Codex)',
       '            if True:                        # v782 · B18 (AL03 de Codex)')]),
    ('B18 · restaurado, sin decir dónde está', JU,
     [('                msg = t("Job {j} restored.", j=jid) + " " + (',
       '                msg = t("Job {j} restored.", j=jid) or " " + (')]),
    ('⚠️ B18 · «No charge» no se guarda', JU,
     [('    if gratis:\n        return {"origen": "typed", "horas": h_est, "precio": 0.0, "gratis": True}\n',
       '')]),
    ('B18 · abrirlo lo cambia', JU,
     [('            and gratis == bool(actual.get("gratis")):\n',
       '            and not actual.get("gratis"):\n')]),
    ('B18 · al cerrarlo pide precio', JU,
     [('        if aislado and not J.sin_cargo(job):\n',
       '        if aislado:\n')]),
    ('B18 · y en el Home, también', NE,
     [('    if _aisl and not J.sin_cargo(c):',
       '    if _aisl:')]),
    ('B18 · la hoja no lo reconoce', J,
     [('    return bool((datos(job).get("precio") or {}).get("gratis"))\n',
       '    return False\n')]),
    ('B19 · repetir un artículo, callado', QU,
     [('                flash.info(t("«{x}» is already on the quote',
       '                str(t("«{x}» is already on the quote')]),
    ('⚠️ B19 · quitar una línea no tiene vuelta', QU,
     [('                st.session_state[f"{key}_quitada"] = {"linea": dict(l), "en": i}\n',
       '                pass\n')]),
    ('B19 · vuelve al final', QU,
     [('            lineas.insert(min(_quit["en"], len(lineas)), _quit["linea"])\n',
       '            lineas.append(_quit["linea"])\n')]),
    ('B19 · la cotización nueva hereda la quitada', QU,
     [('"new_lineas", "new_quitada", "new_plano"',
       '"new_lineas", "new_plano"')]),
    ('B21 · 0,02 h es «0.0 h»', PU,
     [('    if h < 0.1:                                  # v782 · B21 (AT13 de Codex): 0,02 h no es «0.0 h»\n        return f"{max(h, 0.01):.2f} h"\n',
       '')]),
    ('B21 · y en las tarjetas de Hours', PU,
     [('    return f"{h:.2f} h" if 0 < abs(h) < 0.1 else f"{h:.1f} h"\n',
       '    return f"{h:.1f} h"\n')]),
    ('B21 · las filas no suman la tarjeta', PU,
     [('"Horas": round(h, 2)}',
       '"Horas": round(h, 1)}')]),
    ('B15 · la barra sin su número', PU,
     [('            "Avance txt": _pct(p.get("Progress")) + "%",\n',
       '            "Avance txt": "",\n')]),
    ('⚠️ B22 · el almacén es «On sites»', TC,
     [('                out["interno"] += h\n',
       '                pass\n')]),
    ('B22 · la tarjeta del campo no los separa', TU,
     [('timeclock.hm(round(hoy["proyecto"] - hoy.get("interno", 0.0), 2))',
       'timeclock.hm(hoy["proyecto"])')]),
    ('B7 · sin forma de olvidar el plano', PS,
     [('            limpiar()\n            st.rerun()\n',
       '            st.rerun()\n')]),
    ('⚠️ B7 · se olvida, y sigue mandando sobre el de la obra', PS,
     [('    for k in (_K_NOM, _K_BYT) + _IDENTIDADES + tuple(x + "_obra" for x in _IDENTIDADES):\n',
       '    for k in (_K_NOM, _K_BYT):\n')]),
    ('B7 · el cargador lo devuelve', PS,
     [('key=key + (f"_{_g}" if _g else "")',
       'key=key')]),
    ('B8 · la herramienta entra sin obra', PL,
     [('        ids = [str(st.session_state.get("_admin_open_proj") or "")]\n',
       '        ids = []\n')]),
    ('⚠️ B8 · y cambia la que ya se había elegido', PL,
     [('    if _ya is None:\n        st.session_state[f"pl_prj_{key}"] = _obra_delante',
       '    if True:\n        st.session_state[f"pl_prj_{key}"] = _obra_delante')]),
    ('B8 · el campo, sin la del tablero', PL,
     [('                   if not a.get("es_estado")]\n',
       '                   if False]\n')]),
    ('B23 · marcar los parámetros después, sin efecto y callado', SU,
     [('        if uploaded_excel is not None and _imp_todo and',
       '        if False and _imp_todo and')]),
    ('⚠️ B24 · bajar a un ascensor pierde las longitudes', RC,
     [('            _prev = [x or medida(_fuera.pop(f, 0.0)) for f, x in zip(_filas_n, _prev)]\n',
       '')]),
    ('B6 · la búsqueda del catálogo se olvida al volver', CA,
     [('label_visibility="collapsed", persist_state="session")\n    # v582',
       'label_visibility="collapsed")\n    # v582')]),
    ('B6 · Files olvida el tipo al volver', PU,
     [('key=f"arch_t_{pid}", persist_state="session")',
       'key=f"arch_t_{pid}")')]),
    ('B6 · Files olvida la búsqueda al volver', PU,
     [('placeholder=t("name, type…"), persist_state="session").strip()',
       'placeholder=t("name, type…")).strip()')]),
    ('B1 · al enviar, la solicitud fuera de la vista', AU,
     [('                # veía (en el móvil la lista queda debajo del botón)\n                st.session_state["_bajar_cpx_aus_lista"] = True\n',
       '                # veía (en el móvil la lista queda debajo del botón)\n')]),
    ('B24 · el PDF de un ascensor, en dos páginas', TP,
     [('        if _ENCOGE_MIN <= k < 1:\n',
       '        if False:\n')]),
    ('B24 · se encoge lo que haga falta', TP,
     [('_ENCOGE_MIN = 0.6\n',
       '_ENCOGE_MIN = 0.01\n')]),
    ('B25 · «Level» con 12,50', BE,
     [('            if _pos == "Level" and st.session_state.get(f"belt_dcs_{i}"):\n',
       '            if False:\n')]),
    ('B27 · tres por ajustar, «0»', BC,
     [('or (_rhyd and BC.accion(b, res) in ("quitar", "poner")))',
       ')')]),
    ('B33 · el signo de RW, sin explicar', PB,
     [('    if float(r0["rw"]) < 0:',
       '    if False:')]),
    ('⚠️ B29 · la nota del Pre-Start se pierde al cambiar de obra', EV,
     [('k.startswith(PREFIJOS + BORRADORES)',
       'k.startswith(PREFIJOS)')]),
    ('⚠️ B29 · se guardan también las respuestas', EV,
     [('BORRADORES = ("ps_loc_",',
       'BORRADORES = ("ps_s1_", "ps_loc_",')]),
    ('B29 · «Latest» enseña la lista plegada', PR,
     [('str(prev[0].get("id", "")) if _s == "ult" else ""',
       '""')]),
    ('B34 · «2/3» con una de otra sección', LI,
     [('_norm(r.get("Section", "")), _norm(r.get("Type", ""))), []).append(lid)',
       '"", ""), []).append(lid)')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           "core/maps.py", [('def literal_md(', '# (control)\ndef literal_md(')])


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
    _base = corre()
    di_intentos()
    if not _base:
        print("  ⚠️ el guardián NO está en verde sin roturas: la batería no prueba nada")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (deben poner ROJO al guardián)")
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
        di_intentos()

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
        di_intentos()

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
