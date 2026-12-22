# -*- coding: utf-8 -*-
"""Batería de roturas de v770 (2ª de la auditoría del 22/12/2026: un guardado que empieza, termina, y un segundo toque no lo
repite). ⚠️ Verde de BASE primero (v459). Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un near miss sin alarma, una certificación sin factura (o facturada dos
veces), dos facturas o dos obras por un doble toque, un gasto de 39.000 cargado dos veces, un día sin pagar.
⚠️ `core/sin_cortes` se rompe por cada una de sus piezas (cortar, esperar, no repetir, soltar en `st.rerun`): las pruebas usan
`ScriptRunner` reales, así que una rotura puede tardar unos segundos más.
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
G = "verif_v770"
TOPE_S = 900
SC, IN, CL, PJ, QU = "core/sin_cortes.py", "core/invoices.py", "core/claims.py", "core/projects.py", "core/quotes.py"
OR, IV, WU, WA, SP = "core/orders.py", "core/inventory.py", "core/whatsapp_ui.py", "core/whatsapp.py", "core/stage_progress.py"
TC, PS, FC, HO, HU = "core/timeclock.py", "core/prestart.py", "core/falsecar.py", "core/hojas.py", "core/handover_ui.py"
CU, CT, FL, DS, NO, XE = "core/chat_ui.py", "core/chat_tools.py", "core/flash.py", "core/drive_store.py", "core/notify.py", "core/xero.py"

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
    ('⚠️ la pasada que escribe se vuelve a cortar', SC,
     [('        if p is not None and p.protegida and self._is_in_script_thread():\n',
       '        if False:\n')]),
    ('⚠️ la pasada nueva no espera a la que escribe', SC,
     [('        while p.hilo is not yo and not p.fin.wait(0.05):\n',
       '        while False:\n')]),
    ('⚠️ el mismo botón se repite', SC,
     [('            repetidos = clics & p.clics\n',
       '            repetidos = set()\n')]),
    ('un guardado de verdad, después, tampoco cuenta', SC,
     [('PEGADO_S = 0.25 ',
       'PEGADO_S = 9.0 ')]),
    ('tras escribir, `st.rerun()` y `st.stop()` dejan de parar', SC,
     [('            soltar()\n            return _orig(*a, **k)\n',
       '            return _orig(*a, **k)\n')]),
    ('`soltar` no suelta', SC,
     [('    if p is not None:\n        p.protegida = False\n\n\n# ── Las piezas',
       '    if p is not None:\n        pass\n\n\n# ── Las piezas')]),
    ('al acabar no se avisa a quien espera', SC,
     [('        p.t_fin = time.monotonic()\n        p.fin.set()\n',
       '        p.t_fin = time.monotonic()\n')]),
    ('⚠️ tras un despliegue sin reiniciar, lo viejo se queda puesto', SC,
     [('    if getattr(cortar, _MARCA, None) is _POR_HILO:\n',
       '    if hasattr(cortar, _MARCA):\n')]),
    ('toda pasada queda protegida, también la que solo lee', SC,
     [('    _POR_HILO[threading.get_ident()] = _Pasada(s, clics)\n',
       '    _POR_HILO[threading.get_ident()] = _Pasada(s, clics)\n    marcar()\n')]),
    ('no se dice que el segundo toque no contó', FL,
     [('sin_cortes.REPETIDO, False) and not cola:',
       'sin_cortes.REPETIDO, False) and False:')]),
    ('…o tapa el aviso del primero', FL,
     [('sin_cortes.REPETIDO, False) and not cola:',
       'sin_cortes.REPETIDO, False):')]),
    ('app.py no lo pone', 'app.py',
     [('_sin_cortes.instalar()\n',
       '')]),
    ('⚠️ escribir en la hoja no protege', TC,
     [('                    sin_cortes.marcar()          # v770',
       '                    pass          # v770')]),
    ('leer en la hoja protege', TC,
     [('                if str(_m).upper() not in ("GET", "HEAD") and',
       '                if True and')]),
    ('borrar en Drive no protege', DS,
     [('        sin_cortes.marcar()\n        r = requests.delete(f"{_API}/{file_id}"',
       '        r = requests.delete(f"{_API}/{file_id}"')]),
    ('mandar a Xero no protege', XE,
     [('    if str(metodo).upper() not in ("GET", "HEAD"):\n        sin_cortes',
       '    if False:\n        sin_cortes')]),
    ('avisar no protege', NO,
     [('    sin_cortes.marcar()                      # v770\n',
       '')]),
    ('⚠️ la factura repetida con su marca sale otra vez', IN,
     [('            if _ya:\n                _invalidate()\n                return True, _ya\n',
       '')]),
    ('⚠️ la factura que llegó se da por fallida', IN,
     [('                if any(str(r.get("ID", "")) == fid for r in hojas.filas_para_id(w)):\n                    return True, fid\n',
       '                pass\n')]),
    ('⚠️ la certificación se anula con su factura viva', CL,
     [('    if _f:\n        return str(_f.get("Number", "") or _f.get("ID", "")), False, ""\n',
       '')]),
    ('⚠️ se emite otra certificación encima de la que no tiene factura', CL,
     [('        if sin_su_factura(pid, grupo):              # v770 · COB-02: primero',
       '        if False:              # v770 · COB-02: primero')]),
    ('«Issue its invoice» la emite dos veces', CL,
     [('    return {} if factura_de(r.get("ID"), grupo) else r\n',
       '    return r\n')]),
    ('«Issue its invoice» sin la retención', CL,
     [('"bruto": _bruto, "retencion": _num(r.get("Retention"))',
       '"bruto": _bruto, "retencion": 0.0')]),
    ('sin poder leer las facturas: «no tiene»', CL,
     [('    except LecturaFallida:                 # v770 · sin leer no se puede decir «esta certificación no tiene factura»\n        raise\n',
       '')]),
    ('⚠️ la obra antes que sus actividades', PJ,
     [('        if act_rows:\n            aws.append_rows(act_rows, value_input_option="RAW")\n        pws.append_row(row, value_input_option="RAW")\n',
       '        pws.append_row(row, value_input_option="RAW")\n        if act_rows:\n            aws.append_rows(act_rows, value_input_option="RAW")\n')]),
    ('la obra que llegó se da por fallida (y nace otra)', PJ,
     [('            if any(str(r.get("ID", "")) == pid for r in hojas.filas_para_id(pws)):\n                return True, pid\n',
       '            pass\n')]),
    ('tras un cobro con error, el saldo viejo', IN,
     [('            _invalidate()          # v770 · tras un error',
       '            pass          # v770 · tras un error')]),
    ('tras el reintento del cobro, el saldo viejo', IN,
     [('            _invalidate()          # v770 · COB-05: sin esto',
       '            pass          # v770 · COB-05: sin esto')]),
    ('la fecha del cobro que se quitó se queda', IN,
     [('"values": [[fecha_ultimo_cobro(cobros)]]}',
       '"values": [[str(f.get("CollectionDate", ""))]]}')]),
    ('⚠️ dos personas convierten la cotización a la vez', QU,
     [('            if not libre:\n                return False, t("Someone is creating the project',
       '            if False:\n                return False, t("Someone is creating the project')]),
    ('⚠️ se convierte con la caché, sin mirar la fila', QU,
     [('            if str((r or {}).get("ProjectID", "") or "").strip():\n                _invalidate() ',
       '            if False:\n                _invalidate() ')]),
    ('⚠️ dos personas reciben la orden a la vez', OR,
     [('            if not libre:\n                return False, t("Someone is receiving',
       '            if False:\n                return False, t("Someone is receiving')]),
    ('⚠️ una recibida sin enlazar carga otro gasto', OR,
     [('        return completar_gasto.__wrapped__(oid, creado_por)      # recibida',
       '        pass      # recibida')]),
    ('los gastos de hace un momento no se miran', OR,
     [('    _E._invalidate()                        # v770',
       '    pass                        # v770')]),
    ('una orden cancelada se recibe', OR,
     [('    if str(r.get("Status", "")) != PENDIENTE:\n        return False, t("That order is no longer pending.")\n    valor',
       '    if False:\n        return False, t("That order is no longer pending.")\n    valor')]),
    ('⚠️ dos salidas del mismo equipo', IV,
     [('        if si and any(',
       '        if False and any(')]),
    ('el traslado no compara', IV,
     [('    ok, msg = update_activo(aid, cambios, si=a)\n',
       '    ok, msg = update_activo(aid, cambios)\n')]),
    ('⚠️ el parte de WhatsApp se confirma dos veces', WU,
     [('        if _ahora and str(_ahora.get("Status", "")) != str(item.get("Status", "")):\n',
       '        if False:\n')]),
    ('el mismo parte se guarda otra vez', WU,
     [('            _ya = DL.igual(pid, autor, dia, _txt)',
       '            _ya = {}')]),
    ('si falla apuntarlo, «could not be saved»', WU,
     [('        logger.warning("whatsapp_ui._apuntado(%s): %s", item.get("ItemID"), e)\n',
       '        raise\n')]),
    ('la tarea que ya está no se confirma', WU,
     [(' and res != t("That task is already on the list."):',
       ':')]),
    ('la propuesta se mira en la caché', WA,
     [('        recs = hojas.filas_para_id(ws)\n    return _ultimas(recs, "ItemID")',
       '        recs = _registros(SHEET_ITEMS, grupo)\n    return _ultimas(recs, "ItemID")')]),
    ('DAT-06 · la etapa atrasada no se detecta', SP,
     [('and abs(_num(e["pct"]) - _guardado[e["orden"]]) > 0.11]',
       'and False]')]),
    ('DAT-06 · «Update the project» no recalcula', SP,
     [('{int(_num(o)) for o in recalcular or ()}, [], []',
       'set(), [], []')]),
    ('⚠️ HOR-11 · sin jornada, se ficha la obra igual', TC,
     [('            if not open_sessions(nombre, grupo, usuario).get(TIPO_GENERAL):\n',
       '            if False:\n')]),
    ('HOR-11 · con la jornada ya abierta, no deja fichar', TC,
     [('            _invalidate_records()\n            if not open_sessions(nombre, grupo, usuario).get(TIPO_GENERAL):\n',
       '            if True:\n')]),
    ('CAM-05 · la firma sin su hoja se da por puesta', PS,
     [('dict(nuevo) if archivado else dict(nuevo, archivado=False)',
       'dict(nuevo)')]),
    ('CAM-05 · Pre-Start: no deja volver a firmar', PS,
     [('        if ya_firmo(_ya, nombre, usuario) and not firma_sin_hoja(_ya, nombre, usuario):\n',
       '        if ya_firmo(_ya, nombre, usuario):\n')]),
    ('CAM-05 · quien vuelve a firmar sale dos veces', PS,
     [('            puesto = True\n',
       '            puesto = False\n')]),
    ('CAM-05 · false car: no deja volver a firmar', FC,
     [('        if ya_firmo(asist, nombre, usuario) and not firma_sin_hoja(asist, nombre, usuario):\n',
       '        if ya_firmo(asist, nombre, usuario):\n')]),
    ('⚠️ CAM-10 · Pre-Start: la hoja cogida mientras Drive sube', PS,
     [('    with hojas.turno(w, ("firma", ps_id)):\n',
       '    with hojas.cerrojo(w):\n')]),
    ('CAM-10 · false car: la hoja cogida mientras Drive sube', FC,
     [('    with hojas.turno(w, ("firma", cid)):',
       '    with hojas.cerrojo(w):')]),
    ('⚠️ CAM-10 · dos firmas del mismo documento se pisan', HO,
     [('        with en_curso(w, clave) as libre:\n            if libre:\n',
       '        with en_curso(w, clave) as libre:\n            if True:\n')]),
    ('CAM-11 · el PDF del Pre-Start sin fila se queda', PS,
     [('            quitar_archivo(pid, drive_id)       # v770',
       '            pass       # v770')]),
    ('CAM-11 · el del false car', FC,
     [('            quitar_archivo(pid, drive_id)       # v770',
       '            pass       # v770')]),
    ('⚠️ CAM-01 · un near miss sin alarma se queda así', PS,
     [('        if str(r.get("NearMiss", "")).upper() == "YES" and str(r.get("ID", "")) not in _con:\n',
       '        if False:\n')]),
    ('CAM-01 · la alarma repuesta se abre cada vez', PS,
     [('        if _no and not any(',
       '        if _no or not any(')]),
    ('CAM-01 · se duplica la del que se está guardando', PS,
     [('(ahora - _c).total_seconds() < 120',
       '(ahora - _c).total_seconds() < -9')]),
    ('CAM-01 · la X del false car', FC,
     [('    return bool(alerts.report_problem(d.get("pid"), grupo, msg,',
       '    return bool((False,)[0]) and bool(alerts.report_problem(d.get("pid"), grupo, msg,')]),
    ('⚠️ PRB-03 · otro toque adjunta al requisito siguiente', HU,
     [('                            st.session_state[_kg] = _gen + 1\n',
       '                            pass\n'),
      ('list(_op.keys()), index=None,',
       'list(_op.keys()), index=0,')]),
    ('⚠️ IAS-04 · la tarjeta cortada desaparece', CU,
     [('        pendientes().append(a)\n        _hist.append',
       '        _hist.append')]),
    ('IAS-04 · no se sabe que ya se guardó', CU,
     [('        h["hecho"] = str(msg)\n',
       '        pass\n')]),
    ('IAS-04 · al acabar bien, vuelve', CU,
     [('    st.session_state.pop(_HACIENDO, None)\n    if not ok:\n',
       '    if not ok:\n')]),
    ('IAS-04 · el parte se suelta sin apuntarlo', CT,
     [('        (ctx.get("apuntar") or (lambda _m: None))(',
       '        (lambda _m: None)(')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           SC, [('# ── Las piezas de Streamlit ─', '# ── Las piezas de Streamlit (control) ─')])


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
