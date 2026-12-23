# -*- coding: utf-8 -*-
"""Batería de roturas de v779 (11ª de la auditoría del 22/12/2026: seguridad en obra, entrega y borrado). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un registro de seguridad sin documento, un papel que no dice quién asistió, una obra a
medio borrar y un expediente que afirma lo que no lleva dentro.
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
G = "verif_v779"
TOPE_S = 900
PT, PP, FP, PS, FC = "core/pdf_texto.py", "core/prestart_pdf.py", "core/falsecar_pdf.py", "core/prestart.py", "core/falsecar.py"
PSU, HO, P, PU, H = "core/prestart_ui.py", "core/hojas.py", "core/projects.py", "core/projects_ui.py", "core/handover.py"
HP, HU, DLU, LUI, DS = "core/handover_pack.py", "core/handover_ui.py", "core/daily_log_ui.py", "core/library_ui.py", "core/drive_store.py"
TA = "core/tareas.py"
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
    ('⚠️ CAM-08 · los nombres, en cuadros negros', PT,
     [('    s = escape(letras(v))\n',
       '    s = escape("" if v is None else str(v))\n')]),
    ('CAM-08 · «Đ» se pierde', PT,
     [('_SUELTAS = {"Đ": "D", ',
       '_SUELTAS = {')]),
    ('CAM-08 · un nombre chino sin su usuario', PT,
     [('    return s + (f" ({esc_pdf(u)})" if u and',
       '    return s + (f" ({esc_pdf(u)})" if False and')]),
    ('CAM-08 · en los dibujos, no', PT,
     [('    s = letras(svg)\n',
       '    s = svg\n')]),
    ('⚠️ CAM-09 · unas notas largas impiden registrar la charla', PP,
     [('    t = Table([[p]], colWidths=[W], splitInRow=1)\n',
       '    t = Table([[p]], colWidths=[W])\n')]),
    ('PRB-16 · se pierde el «.pdf»', HP,
     [('    return ((s[:-len(e)] if e else s)[:tope - len(e)].rstrip() + e) or "file"\n',
       '    return s[:tope].rstrip() or "file"\n')]),
    ('⚠️ CAM-04 · no hay forma de archivarlo después', PS,
     [('            did = drive_store.upload(pid, fname, pdf or rehacer(fila), "application/pdf")\n',
       '            did = drive_store.upload(pid, fname, rehacer(fila), "application/pdf")\n')]),
    ('CAM-04 · se archiva dos veces', PS,
     [('            if str(fila.get("DriveID", "") or "").strip():\n                return dict(',
       '            if False:\n                return dict(')]),
    ('⚠️ CAM-04 · firma alguien y queda SOLO su hoja', PS,
     [('orig = drive_store.download(drive_id) if drive_id else _pdf_de_la_fila(fila, grupo)',
       'orig = drive_store.download(drive_id) if drive_id else anexo')]),
    ('CAM-04 · el papel no dice que está rehecho', PP,
     [('    if data.get("rehecho"):                 # v779',
       '    if False:                 # v779')]),
    ('⚠️ CAM-04 · el false car, sin original, no archiva nunca', FC,
     [('            if drive_store.is_available():         # ⚠️ v779',
       '            if drive_id and drive_store.is_available():         # ⚠️ v779')]),
    ('CAM-04 · el historial no dice que falta el PDF', PSU,
     [('            _sin_pdf(d, f"ps_h_{d[\'id\']}", PS, str((P.get_project(pid) or {}).get("Group", "")))\n',
       '')]),
    ('CAM-04 · el campo lo rehace', PSU,
     [('    _ofi = _a.get("rol", "") in ("administrator", "owner")\n',
       '    _ofi = True\n')]),
    ('CAM-04 · quien la hizo no puede repetirlo', PSU,
     [('        _sin_pdf(r, f"ps_{r[\'id\']}", PS, grupo, pdf=r.get("pdf"))\n',
       '')]),
    ('⚠️ CAM-06 · los asistentes de hoy en la charla de otro día', PSU,
     [('proyectos_por_usuario_dia(grupo, dia or clock.today(grupo))',
       'proyectos_por_usuario_dia(grupo, clock.today(grupo))')]),
    ('CAM-06 · la pantalla no pasa el día', PSU,
     [('_cuadrilla(prj, pid, pgrupo, f_fecha)',
       '_cuadrilla(prj, pid, pgrupo)')]),
    ('⚠️ DAT-09 · fila a fila otra vez', HO,
     [('    w.spreadsheet.batch_update({"requests": [{',
       '    for f in reversed(fs):\n        w.delete_rows(f)\n    return len(fs)\n    w.spreadsheet.batch_update({"requests": [{')]),
    ('⚠️ DAT-09 · de arriba abajo: se lleva las de otra obra', HO,
     [('for a, b in reversed(tramos)]})',
       'for a, b in tramos]})')]),
    ('⚠️ PRB-08 · la fila de la obra, la primera', P,
     [('    cuenta = {}\n    for que, borra in _de_la_obra():\n',
       '    cuenta = {}\n    hojas.borrar_de(pws, "ID", pid)\n    for que, borra in _de_la_obra():\n')]),
    ('⚠️ PRB-08 · si algo falla, sigue y dice «deleted»', P,
     [('            logger.warning("projects.delete_project(%s): %s: %s", pid, que, e)\n            _invalidate()\n            return False,',
       '            logger.warning("projects.delete_project(%s): %s: %s", pid, que, e)\n            _invalidate()\n            continue\n            return False,')]),
    ('PRB-08 · los días del tablero se quedan', P,
     [('        if _R.is_configured() and _R.limpiar_proyecto(prj.get("Group"), pid) is None:\n',
       '        if False:\n')]),
    ('PRB-08 · sin apunte en la auditoría', P,
     [('        auditoria.registrar("proyecto", pid, {"Name": [str(prj.get("Name", "")), ""],',
       '        (lambda *a, **k: None)("proyecto", pid, {"Name": [str(prj.get("Name", "")), ""],')]),
    ('PRB-08 · las órdenes y los trabajos no se cuentan', P,
     [('                                    ("Purchase orders", _OR.SHEET, "ProjectID"),\n',
       '')]),
    ('PRB-08 · las tareas no se van', P,
     [('("To-do tasks", _TA.borrar_de_obra),',
       '("To-do tasks", lambda pid: 0),')]),
    ('⚠️ PRB-09 · el ID se recicla', P,
     [('for pid in (str(r.get("ID", "")), str(r.get("ParentID", "") or "")):',
       'for pid in (str(r.get("ID", "")),):')]),
    ('⚠️ PRB-06 · con cualquier otro vigente vale', H,
     [('    return [(x, mios[x]) for x in mira if dia and mios[x] is not None and mios[x] < dia], falta\n',
       '    return ([(x, mios[x]) for x in mira] if dia and mios and all(v is not None and v < dia for v in mios.values()) else []), falta\n')]),
    ('PRB-06 · lo que la obra exige no se mira', H,
     [('    req = [str(x).strip() for x in ctx.get("certs_req") or [] if str(x).strip()]\n',
       '    req = []\n')]),
    ('PRB-06 · renovado, sigue vencido', H,
     [('        if tipo not in out or v is None or (out[tipo] is not None and v > out[tipo]):\n',
       '        if tipo not in out:\n')]),
    ('⚠️ PRB-05 · «3 on file» con uno dentro', H,
     [('    n = sum(1 for f in filas or [] if isinstance(f, dict) and f.get("PDF") is False)\n',
       '    n = 0\n')]),
    ('PRB-05 · el borrado de Files cuenta', HU,
     [('in _en_files - {""}\n',
       "not in ('',)\n")]),
    ('PRB-05 · «no plumb verification» con ella dentro', HU,
     [(' or _con_plomada(pid),',
       ',')]),
    ('PRB-05 · los cálculos se quedan fuera', HP,
     [('            "calculo": "check_sheets"}',
       '            }')]),
    ('PRB-05 · el de plomada, en (a)', HP,
     [('            clave = "as_built"\n',
       '            pass\n')]),
    ('⚠️ PRB-05 · lo que no va, callado', HP,
     [('    resto = no_van(docs, plan)\n',
       '    resto = []\n')]),
    ('PRB-05 · lo preparado no caduca con un archivo nuevo', HP,
     [('_empresa(grupo), no_van(docs, plan),',
       '_empresa(grupo),')]),
    ('PRB-05 · el certificado sin archivo no se nombra', HP,
     [('    if algunas:\n',
       '    if False:\n')]),
    ('PRB-16 · un «1a» rompe el índice', HP,
     [('key=lambda x: num(x.get("Order")))',
       'key=lambda x: float(str(x.get("Order", 0) or 0)))')]),
    ('CAM-12 · la frase larga no cabe', DLU,
     [('    return tx if len(tx) <= _cabe else tx[:_cabe - 1].rstrip() + "…"\n',
       '    return tx\n')]),
    ('CAM-12 · «Bolts» consta por «Bolts for…»', DLU,
     [('== TA.normaliza(tx) for r in TA.pendientes(pid)):',
       '[:len(TA.normaliza(tx))] == TA.normaliza(tx) for r in TA.pendientes(pid)):')]),
    ('CAM-14 · el parte, como Markdown', DLU,
     [('    st.markdown(literal_md(str(r.get("Text", ""))).replace(',
       '    st.markdown(str(r.get("Text", "")).replace(')]),
    ('⚠️ PRA-07 · el plano no guardado, «it feeds your 5 tools»', PU,
     [('                    _okd, _msgd = plan_data.guardar(pid, res)\n',
       '                    plan_data.guardar(pid, res)\n                    _okd, _msgd = True, ""\n')]),
    ('⚠️ PRB-04 · se abre otra obra', PU,
     [('            _fich = str((plan_ui.obra_del_fichaje(_ses.get(timeclock.TIPO_PROYECTO) or _ses.get(timeclock.TIPO_GENERAL) or {},\n                                                  proys) or {}).get("ID", ""))\n',
       '            _n = str((_ses.get(timeclock.TIPO_PROYECTO) or {}).get("proyecto", ""))\n            _fich = next((i for i, lab in idmap.items() if lab.startswith(_n + " (")), "")\n')]),
    ('PRB-14 · una foto no se puede borrar', PU,
     [('puede_borrar=_oficina)',
       'puede_borrar=False)')]),
    ('PRB-17 · ocho y nada más', PU,
     [('            for _pid, _nom, _v in _primeras(_sf, "pnlfac"):\n',
       '            for _pid, _nom, _v in _sf[:8]:\n')]),
    ('⚠️ XER-09 · un HEIC rompe la ficha', LUI,
     [('    if str(it.get("MimeType", "")).lower() in _MIME_IMAGEN:\n',
       '    if str(it.get("MimeType", "")).lower().startswith("image/"):\n')]),
    ('XER-09 · lo que no es imagen la corta', LUI,
     [('            _foto(lid, _bytes)\n        except Exception as e: ',
       '            _foto(lid, _bytes)\n        except ZeroDivisionError as e: ')]),
    ('XER-09 · la miniatura que falla se baja siempre', DS,
     [('                        alm["fallidas"][_f] = time.monotonic()\n',
       '                        pass\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PT, [('y solo con letras que se pueden escribir."""', 'y solo con letras que se pueden escribir (control)."""')])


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
