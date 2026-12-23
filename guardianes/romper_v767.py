# -*- coding: utf-8 -*-
"""Bateria de roturas de v767 (informes de Codex del 21/12, 7ª de v761–v769: A13 partes, trabajos, clientes, To-do y
cotizaciones; A14 agrupaciones, localizaciones, Pre-Start, inventario, biblioteca y expediente; A15 las fechas; D1 el
peso mínimo; y el «+0.01 h» visto al medir v766).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: guardar la agrupación entera y deshacer lo que otra sesión movió, un
peso 0 que saca un ascensor del avance del edificio, un parte guardado dos veces, un «Done» que pierde la foto, un
cliente guardado a medias con un nombre que no vale, un activo «en reparación» que se presta, un valor mayor que su
compra, una fecha DD/MM leída como otra o como hoy, el acta vieja como «Latest», la tarjeta con la charla de otro y el
false car de HOY cuando la oficina estaba en un día pasado.
⚠️ Trampa 55: la red de fechas es la ÚNICA que ve un `strptime` de solo ISO en un sitio donde la prueba funcional pasa
(credentials, `proyectos_por_usuario_dia`): esas dos roturas existen para probarla a ella.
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
G = "verif_v767"
TOPE_S = 600
PR = "core/payroll.py"
TC = "core/timeclock.py"
PJ = "core/projects.py"
PU = "core/projects_ui.py"
EX = "core/expenses.py"
HU = "core/handover_ui.py"
PSU = "core/prestart_ui.py"
PS = "core/prestart.py"
INV = "core/inventory.py"
IU = "core/inventory_ui.py"
LB = "core/library_ui.py"
HO = "core/handover.py"
HP = "core/handover_pack.py"
TA = "core/tareas.py"
JO = "core/jobs.py"
JU = "core/jobs_ui.py"
CL = "core/clientes.py"
CU = "core/clientes_ui.py"
QU = "core/quotes.py"
DL = "core/daily_log.py"
DU = "core/daily_log_ui.py"
CH = "core/chat_tools.py"
CR = "core/credentials.py"
SP = "core/stage_progress.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── lo visto al medir v766 ──
    ("⚠️ `horas_sin_pagar` vuelve a comparar solo con las exactas (el «+0.01 h» de Bobo)", PR,
     [("        if round(min(ahora, _guard) - en, 2) < 0.01:", "        if round(ahora - en, 2) < 0.01:")]),
    ("`_segmentos_como_antes` cuenta por las marcas (no reconoce lo que pagó la colilla)", TC,
     [('        return [(segs[0][0], _num(r.get("Hours")))]', "        return segs")]),
    ("`horas_por_usuario_rango` no da `guardadas`", TC,
     [('        a["guardadas"] += sum(hh for d, hh in _segmentos_como_antes(r) if desde <= d <= hasta)',
       '        a["guardadas"] += 0')]),
    # ── D1 y A14 · agrupaciones ──
    ("⚠️ D1: `problema_peso` acepta el 0", PJ,
     [("    return _num(peso, -1.0) < PESO_MIN - 1e-9", "    return _num(peso, -1.0) < 0")]),
    ("⚠️ D1: `set_grouping_members` no mira el peso", PJ,
     [("    if _malos:\n        return False, t(\"The weight of a lift in its group has to be at least",
       "    if False:\n        return False, t(\"The weight of a lift in its group has to be at least")]),
    ("⚠️ AGL04: se escribe la tabla entera que se vio (vuelve el ascensor que otra sesión movió)", PJ,
     [("        if cambiados is not None and pid not in cambiados:\n            continue\n", "")]),
    ("⚠️ AGL04: una baja quita también al que otra sesión añadió", PJ,
     [("        if pid not in nuevos and (cambiados is None or pid in cambiados):", "        if pid not in nuevos:")]),
    ("AGL04: lo de ahora de la caché (sin `_invalidate`)", PJ,
     [("    _invalidate()                                      # v767 · lo de AHORA, no lo de hace 30 s\n", "")]),
    ("AGL03: con una fallida, solo el error", PJ,
     [('        return False, t("{n} project(s) updated, but these could not be saved: {e}",\n'
       '                        n=cambios, e="  ·  ".join(errores[:3]))',
       '        return False, "  ·  ".join(errores[:3])')]),
    ("el editor no devuelve los pesos que no valen (no avisa)", PU,
     [('    return out, malos', '    return out, []')]),
    # ── A14 · AIL04 nombres repetidos ──
    ("⚠️ `nombre_de_respaldo` devuelve el nombre aunque se repita", PJ,
     [('            return ""\n    return str(nombre or "")', '            pass\n    return str(nombre or "")')]),
    ("`project_hours_bulk` deja los nombres repetidos en el índice", PJ,
     [("        idx.pop(n, None)", "        idx.get(n, None)")]),
    ("el coste de mano de obra vuelve al nombre (uno de los dos sitios)", EX,
     [('        nombre = P.nombre_de_respaldo(_id, p.get("Name", ""), grupo)      # v767 · AIL04\n',
       '        nombre = p.get("Name", "")\n')]),
    ("el expediente vuelve al nombre", HU,
     [('        _nom = P.nombre_de_respaldo(pid, prj.get("Name", "") or "", grupo)    # v767 · AIL04',
       '        _nom = prj.get("Name", "") or ""')]),
    # ── A14 · Locations ──
    ("AIL05: una lectura de horas fallida no se apunta", PU,
     [('        fallos.append("hours")', "        pass")]),
    ("AIL05: la lista no lo dice", PU,
     [('    if st.session_state.get("_loc_fallos"):\n        # v767', '    if False:\n        # v767')]),
    # ── A14 · Pre-Start = Fichaje ──
    ("⚠️ `_projects_for` vuelve a su propia lista", PSU,
     [('    return con_la_fichada(timeclock_ui._proyectos_para(rol, usuario, grupo)[0], usuario, grupo)', '    return []')]),
    # ── A14 · inventario ──
    ("⚠️ una compra en el futuro vale", INV,
     [("    if str(fecha_compra or \"\").strip() and _d and _d > clock.today():", "    if False:")]),
    ("el alta abre la hoja antes de mirar la fecha", INV,
     [("    _p = problema_compra(fecha_compra)                 # v767 · Codex BA10/BAL03 (antes de abrir la hoja)\n"
       "    if _p:\n        return False, _p\n", "")]),
    ("⚠️ AHL03: el alta en reparación nace disponible", INV,
     [("           MANTENIMIENTO if str(ubicacion_tipo or \"\") == REPARACION else DISPONIBLE,", "           DISPONIBLE,")]),
    ("⚠️ el valor puede pasar de lo que costó", INV,
     [("    anios = max(0.0, (clock.today() - fc).days / 365.25)", "    anios = (clock.today() - fc).days / 365.25"),
      ("    return round(min(vc, max(0.0, vc * (1 - anios / vida))), 2)",
       "    return round(max(0.0, vc * (1 - anios / vida)), 2)")]),
    ("la pantalla del alta sube la foto antes de mirar la fecha", IU,
     [("        _pc = INV.problema_compra(f_compra)\n        if _pc:\n            st.error(_pc)\n            return\n", "")]),
    # ── A14 · biblioteca ──
    ("⚠️ sin Drive se borra la ficha y el archivo queda suelto", LB,
     [("                if _did and dr is None:", "                if False:")]),
    # ── A14 · expediente ──
    ("BGL04: quien firmó y no fichó, con su primer día", HO,
     [('        if str(d) > str(trabajaron.get(u) or ""):', "        if u not in trabajaron:")]),
    ("BGL04: (l) comprueba solo a los que ficharon", HO,
     [("    trabajaron = quienes_trabajaron(ctx)                # v767 · la misma lista que adjunta el paquete",
       '    trabajaron = dict(ctx.get("trabajaron") or {})')]),
    ("⚠️ BGL05: la celda lleva todos los nombres", HP,
     [("    if len(nombres) <= _EN_CELDA:", "    if True:")]),
    ("BGL05: la lista entera no va debajo", HP,
     [("            _largas.append((f, _inc))", "            pass")]),
    ("BGL04: la nota de (l) no va en el índice", HP,
     [('    if nota_l and "installer_certs" in {f["clave"] for f in filas}:', "    if False:")]),
    # ── A13 · To-do ──
    ("⚠️ AA08: la nota de reabrir se la come el freno de duplicados", TA,
     [("normaliza(c.get(\"Text\")) == normaliza(_txt)), None) if unico else None",
       "normaliza(c.get(\"Text\")) == normaliza(_txt)), None)")]),
    ("AA08: `marcar` reabre sin `unico=False`", TA,
     [("texto_reabierta(r), quien, unico=False)", "texto_reabierta(r), quien)")]),
    # ── A13 · trabajos ──
    ("⚠️ ALL04: el motor marca HECHO sin la foto", JO,
     [("            if not drive_store.is_configured():", "            if False:")]),
    ("⚠️ ALL04: la pantalla no pregunta", JU,
     [("    if _fot and not _drive_listo():", "    if False:")]),
    ("ALL04: «Send without the photo» no envía", JU,
     [('            _diferir("hecho", jid, nota=nota, marcados=marcados, fotos=[])', "            pass")]),
    ("la cantidad 0 vuelve a 1", JU,
     [("value=float(_cant0), step=1.0,", "value=float(_cant0 or 1), step=1.0,")]),
    # ── A13 · clientes ──
    ("el nombre de otra empresa cuenta como repetido", CL,
     [('        if (str(r.get("Group", "")) == str(grupo) and str(r.get("ID", "")) != str(cid)',
       '        if (str(r.get("ID", "")) != str(cid)')]),
    ("⚠️ AK08: la ficha guarda lo demás con un nombre malo", CU,
     [("                if _pn:\n                    ok, msg = False, _pn\n                else:\n"
       "                    ok, msg = C.update_cliente(cid, campos)",
       "                ok, msg = C.update_cliente(cid, campos)\n                if _pn:\n"
       "                    ok, msg = False, _pn")]),
    # ── A13 · cotizaciones ──
    ("AKL04: la v2 con el nombre viejo", QU,
     [('            return str(_f.get("Name"))\n', '            pass\n')]),
    ("AKL04: el nombre de una ficha de OTRA empresa", QU,
     [('        if _f and str(_f.get("Group", "")) == str(c.get("Group", "")) and str(_f.get("Name", "") or "").strip():',
       '        if _f and str(_f.get("Name", "") or "").strip():')]),
    # ── A13 · el mismo parte ──
    ("⚠️ `igual` compara la fecha como texto (un «03/12/2026» no casa)", DL,
     [('        if (str(r.get("Author", "")) == str(autor) and _parse_date(r.get("Date")) == _d',
       '        if (str(r.get("Author", "")) == str(autor) and str(r.get("Date"))[:10] == str(_d)')]),
    ("⚠️ el mismo parte se guarda sin preguntar", DU,
     [("        if _igual:", "        if False:")]),
    ("«No, do not save it» deja el texto", DU,
     [("                st.session_state.pop(_kdup, None)\n                st.session_state[_kv] = True    ",
       "                st.session_state.pop(_kdup, None)\n                pass    ")]),
    ("la pregunta sigue con otro texto", DU,
     [('    if _dup and _dup.get("firma") != _firma:', "    if False:")]),
    ("⚠️ el asistente guarda el mismo parte otra vez", CH,
     [("            if _ya:\n                return True, t(\"That daily log is already saved",
       "            if _ya and False:\n                return True, t(\"That daily log is already saved")]),
    # ── A15 · fechas ──
    ("⚠️ la red de fechas: `credentials._parse` vuelve a sus `strptime` (pasa la prueba funcional)", CR,
     [("    from core.num import parse_date               # v767 · A15: UNA manera de leer una fecha\n"
       "    return parse_date(d)",
       '    for f in ("%Y-%m-%d", "%d/%m/%Y"):\n        try:\n'
       '            return __import__("datetime").datetime.strptime(str(d).strip()[:10], f).date()\n'
       "        except Exception:\n            pass\n    return None")]),
    ("⚠️ la red de fechas: `proyectos_por_usuario_dia` solo ISO", TC,
     [("    fecha_d = _pdt(fecha)\n", '    fecha_d = datetime.strptime(str(fecha)[:10], "%Y-%m-%d").date()\n')]),
    ("⚠️ el avance de un parte DD/MM se apunta HOY", SP,
     [("    _d = _pdt(fecha)\n    if _d is None:\n        return hoy.isoformat()",
       "    _d = _pdt(fecha) if str(fecha or \"\")[:4].isdigit() else None\n    if _d is None:\n        return hoy.isoformat()")]),
    ("`de_hoy` compara texto", PS,
     [('    return [r for r in _records() if str(r.get("Group", "")).strip().lower() == g\n            and _parse_date(r.get("Date")) == hoy]',
       '    return [r for r in _records() if str(r.get("Group", "")).strip().lower() == g\n            and str(r.get("Date", ""))[:10] == hoy.isoformat()]')]),
    ("⚠️ BCL02: las actas al revés de como se cargaron", PS,
     [("    return sorted(out, key=_orden, reverse=True)", "    return list(reversed(out))")]),
    ("⚠️ BCL04: la tarjeta enseña la última charla, no la suya", PS,
     [("            if ya_firmo(_a, persona, usuario):", "            if False:")]),
    ("BCL04: la tarjeta no dice quién mira", PSU,
     [("            _tarjeta_hecho(pid, pgrupo, _pf_ok, nombre=nombre or usuario, usuario=usuario)",
       "            _tarjeta_hecho(pid, pgrupo, _pf_ok)")]),
    ("⚠️ BC16: al pasar al false car, HOY", PSU,
     [("                if _d0 and _d0 != _hoy_doc:\n                    _dia_fc = _d0",
       "                if False:\n                    _dia_fc = _d0")]),
    ("BC16: el día se pide en CADA pasada (rehace el checklist)", PSU,
     [('            if not _dia_fc and _ult == "prestart" and rol != "field":',
       '            if not _dia_fc and rol != "field":')]),
    ("BC16: al volver al Pre-Start, HOY", PSU,
     [("            if _d0 and _d0 != _hoy_doc:\n                _ps_dia = _d0",
       "            if False:\n                _ps_dia = _d0")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           HP, [("def en_celda(nombres) -> str:", "def en_celda(nombres) -> str:  # control")])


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
    if not corre():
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
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
