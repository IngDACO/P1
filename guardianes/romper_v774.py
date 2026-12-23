# -*- coding: utf-8 -*-
"""Batería de roturas de v774 (6ª de la auditoría del 22/12/2026: horas, nóminas y costes). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: reescribir lo ya facturado al subir una tarifa, cobrar el GST dos veces, pagar dos
veces el mismo día o no pagarlo, y dejar a alguien sin poder salir de la obra.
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
G = "verif_v774"
TOPE_S = 900
TF, PS, AT, AUI, TC = "core/tarifas.py", "core/pasada.py", "core/auth.py", "core/auth_ui.py", "core/timeclock.py"
CO, PRS, EX, OR, FI = "core/correcciones.py", "core/prestart_ui.py", "core/expenses.py", "core/orders.py", "core/finance.py"
PY, PYU, PDF, IN, QU = "core/payroll.py", "core/payroll_ui.py", "core/payslip_pdf.py", "core/invoices.py", "core/quotes.py"
AU, AUU, CT, CN, PU = "core/ausencias.py", "core/ausencias_ui.py", "core/chat_tools.py", "core/contable.py", "core/projects_ui.py"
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
    ('⚠️ GAS-05 · el coste de la obra, a la tarifa de HOY', EX,
     [('lambda: auth.tarifas(grupo))\n',
       "lambda: __import__('core.tarifas', fromlist=['x']).Tarifas({k: [(None, v)] for k, v in auth.rate_map(grupo).items()}))\n")]),
    ('⚠️ GAS-05 · la curva de gasto, a la de hoy', EX,
     [('dia[f]["mo"] += h * tarifas.en(clave, d)',
       'dia[f]["mo"] += h * tarifas.en(clave, clock.today(grupo))')]),
    ('⚠️ GAS-05 · la nómina, a la de hoy', PY,
     [('    tf = auth.tarifas(grupo)\n',
       '    from core.tarifas import Tarifas\n    tf = Tarifas({k: [(None, v)] for k, v in auth.rate_map(grupo).items()})\n')]),
    ('GAS-05 · la ausencia pagada, a la de hoy', PY,
     [('round(tf.importe(clave, aus_segs), 2)',
       'round(aus_h * auth.rate_map(grupo).get(clave, 0), 2)')]),
    ('GAS-05 · la conciliación, a la de hoy', TC,
     [('            _im[_que] += tarifas.importe(clave, _segs)\n',
       '            _im[_que] += tarifas.en(clave, clock.today(grupo)) * h\n')]),
    ('GAS-05 · Horas, a la de hoy', TC,
     [('"costo": round(_tfs.importe(clave, a.get("segs", {}).get("proyecto", [])) if _tfs else 0.0, 2),',
       '"costo": round(_tfs.en(clave, clock.today(grupo)) * sum(h for _d, h in a.get("segs", {}).get("proyecto", [])) if _tfs else 0.0, 2),')]),
    ('⚠️ GAS-05 · guardar una tarifa con fecha borra la de antes', AT,
     [('_hist = _TF.poner(_antes.get("RateHistory"), _antes.get("HourlyRate"), tarifa, desde)',
       '_hist = _TF.poner(_antes.get("RateHistory"), _antes.get("HourlyRate"), tarifa, None)')]),
    ('⚠️ GAS-05 · la que empieza la semana que viene vale ya', AT,
     [('_hoy = _TF.en(_TF.leer(_hist), clock.today(',
       '_hoy = _TF.leer(_hist)[-1][1] or _TF.en(_TF.leer(_hist), clock.today('),
      ('    return {k: _TF.en(tr, _hoy) for k, tr in',
       '    return {k: tr[-1][1] for k, tr in')]),
    ('GAS-05 · un cambio con fecha anterior deja vivo el de después', TF,
     [('if d is None or d < desde]',
       'if d is None or d != desde]')]),
    ('GAS-05 · un historial ilegible, sin tarifa', TF,
     [('        return [(None, max(0.0, _num(actual)))]\n',
       '        return [(None, 0.0)]\n')]),
    ('GAS-05 · el corte entra un día tarde', TF,
     [('and d <= dia:',
       'and d < dia:')]),
    ('GAS-05 · el PDF de una nómina con dos tarifas, en un renglón', PDF,
     [('    _tr = _PR.tramos_de(nomina)\n',
       '    _tr = []\n')]),
    ('GAS-05 · la nómina no guarda los tramos', PY,
     [('                json.dumps(info["tramos"]) if info["tramos"] else "", ',
       '                "", ')]),
    ('⚠️ GAS-05 · la ficha no pregunta desde cuándo', AUI,
     [('    if max(r for _d, r in _tr) > 0:\n',
       '    if False:\n')]),
    ('⚠️ GAS-05 · la pregunta y no la usa', AUI,
     [('auth.set_rate(sel, tar, _desde)',
       'auth.set_rate(sel, tar)')]),
    ('GAS-05 · quien no tenía ninguna: solo desde hoy', AUI,
     [('    _desde = None\n    if max(',
       '    _desde = _hoy\n    if max(')]),
    ('⚠️ GAS-06 · el GST del recibo vuelve al coste de la obra (y a la factura del cliente)', EX,
     [('if dentro and _num(pct) else round(_num(importe), 2)',
       'if False else round(_num(importe), 2)')]),
    ('GAS-06 · la curva, con GST', EX,
     [('dia[f]["compras"] += sin_impuesto(r.get("Amount"), grupo)',
       'dia[f]["compras"] += _num(r.get("Amount"))')]),
    ('GAS-06 · la lista del grupo, con GST', EX,
     [('            _v = sin_impuesto(r.get("Amount"), grupo) ',
       '            _v = _num(r.get("Amount")) ')]),
    ('GAS-06 · lo pedido, con GST', OR,
     [('return round(sum(E.sin_impuesto(r.get("Amount"), str(r.get("Group", ""))) for r in',
       'return round(sum(_num(r.get("Amount")) for r in')]),
    ('GAS-06 · lo pedido por obra, con GST', OR,
     [('out.get(pid, 0.0) + E.sin_impuesto(r.get("Amount"), grupo)',
       'out.get(pid, 0.0) + _num(r.get("Amount"))')]),
    ('GAS-06 · se le quita también a quien los apunta sin él', EX,
     [('if dentro and _num(pct) else round(_num(importe), 2)',
       'if _num(pct) else round(_num(importe), 2)')]),
    ('GAS-06 · el recibo no dice «incl. GST»', PU,
     [('t("Total value of the receipt (incl. GST)") if E.lleva_impuesto(grupo)',
       't("Total value of the receipt (incl. GST)") if False')]),
    ('GAS-06 · el coste no dice «ex GST»', PU,
     [('pie=t("ex GST") if E.lleva_impuesto(grupo) else ""',
       'pie=""')]),
    ('⚠️ GAS-13 · el recibo vuelve a llevar la fecha de hoy', PU,
     [('fecha=(_fr or _hoy_r).isoformat())',
       'fecha=_hoy_r.isoformat())')]),
    ('⚠️ PRB-15 · la curva sin los trabajos de la obra', EX,
     [('        _todas += J.de_obra(grupo, pid)\n',
       '        pass\n')]),
    ('GAS-18 · Profitability no publica la previsión de una ya pasada', FI,
     [('if E.publica_prevision(_av, _c.get("total"), _c.get("presupuesto")):',
       'if _av >= E.AVANCE_MIN_PROYECCION:')]),
    ('⚠️ HOR-01 · el parte vuelve a contar lo abierto', CN,
     [('jornada = _TC.horas_por_usuario_dia(grupo, d0, d1, solo_cerradas=True) or {}',
       'jornada = _TC.horas_por_usuario_dia(grupo, d0, d1) or {}'),
      ('        _abiertas = _TC.jornadas_abiertas(grupo, d0, d1)\n',
       '        _abiertas = {}\n')]),
    ('HOR-01 · quien tiene una abierta sale con lo demás', CN,
     [('        fuera = set(_abiertas) | set(_largas)\n',
       '        fuera = set(_largas)\n')]),
    ('HOR-01 · la de 50 h, en el parte', CN,
     [('        fuera = set(_abiertas) | set(_largas)\n',
       '        fuera = set(_abiertas)\n')]),
    ('HOR-01 · quién falta, sin decirlo', CN,
     [('        if _abiertas:\n            avisos.append(',
       '        if False:\n            avisos.append(')]),
    ('⚠️ HOR-02 · un olvido borra las vacaciones pagadas', AU,
     [('fichadas = timeclock.horas_por_usuario_dia(grupo, d0, d1, solo_cerradas=True)',
       'fichadas = timeclock.horas_por_usuario_dia(grupo, d0, d1)')]),
    ('HOR-02 · la colilla de $0', PY,
     [('            if base <= 0 and monto_aus <= 0:\n',
       '            if False:\n'),
      ('            if clave in _abiertas:\n',
       '            if False:\n')]),
    ('⚠️ GAS-16 · quien tiene una abierta sale en la nómina sin ese día', PY,
     [('            if clave in _abiertas:\n',
       '            if False:\n')]),
    ('⚠️ HOR-07 · la oficina no ve lo que otro dejó abierto', TC,
     [('                or not _de_otro_dia(r.get("Clock In"))):\n            continue\n        clave',
       '                or True):\n            continue\n        clave')]),
    ('HOR-07 · se cierra antes de entrar', TC,
     [('        if salida <= _ci:\n            return False, t("The end has to be after the start of every',
       '        if False:\n            return False, t("The end has to be after the start of every')]),
    ('HOR-07 · se cierra con 26 h', TC,
     [('        if horas_entre(_ci, salida, _zona(grupo)) > JORNADA_MAX_H:\n',
       '        if False:\n')]),
    ('HOR-07 · se cierra en el futuro', TC,
     [('    if salida > datetime.strptime(_now(), FMT):\n        return False, t("That end time hasn\'t come yet.")',
       '    if False:\n        return False, t("That end time hasn\'t come yet.")')]),
    ('HOR-07 · solo la jornada: la obra sigue abierta', TC,
     [('    for x in sorted(suyas, key=lambda y: y["tipo"] == TIPO_GENERAL): ',
       '    for x in [y for y in suyas if y["tipo"] == TIPO_GENERAL]: ')]),
    ('HOR-07 · sin motivo', CO,
     [('    if not _mot:\n        return False, t("Say why you are closing it',
       '    if False:\n        return False, t("Say why you are closing it')]),
    ('HOR-07 · sin rastro', CO,
     [('            _oka, _ma = aprobar(cid, revisor, nota=_mot)\n',
       '            _oka, _ma = True, ""\n')]),
    ('HOR-07 · dar de baja a quien sigue fichado, sin decirlo', AUI,
     [('        if _s:\n            flash.aviso(',
       '        if False:\n            flash.aviso(')]),
    ('⚠️ GAS-11 · quien se quedó fuera no se vuelve a nombrar', PYU,
     [('    sin_colilla_section(grupo)\n',
       '')]),
    ('GAS-11 · se nombra a quien ya la tiene', PY,
     [('            if clave in por[(d, h)] or ',
       '            if ')]),
    ('GAS-11 · el botón abre el periodo siguiente', PYU,
     [('    if _ped:\n        _d0, _h0 = ',
       '    if False:\n        _d0, _h0 = ')]),
    ('⚠️ GAS-07 · la baja tardía no dice qué colilla se queda corta', AUU,
     [('    _n = colillas_de(grupo, r)\n    if not _n:',
       '    _n = ""\n    if not _n:')]),
    ('GAS-07 · ni en Payroll', PYU,
     [('    ausencias_distintas_section(grupo)\n',
       '')]),
    ('GAS-07 · cancelar la ya pagada, sin decirlo', AUU,
     [('flash.exito(msg + _extra + (_aviso_colilla(grupo, r, True) if _estaba else ""))',
       'flash.exito(msg + _extra)')]),
    ('GAS-07 · la oficina no se entera de la del campo', AUU,
     [('        if colilla: ',
       '        if False: ')]),
    ('⚠️ GAS-08 · el segundo pago tardío paga el día dos veces', PY,
     [('            if aus_h - quitadas > 0.005:\n',
       '            if False:\n')]),
    ('⚠️ GAS-08 · el ajuste pierde el super', PY,
     [('        if sup_pct > 0:\n            con.append(',
       '        if sup_pct > 0 and bruto > 0:\n            con.append(')]),
    ('⚠️ GAS-09 · se anula la que tiene un ajuste vivo', PY,
     [('    if _aj:\n        return False, t("It has an adjustment payslip',
       '    if False:\n        return False, t("It has an adjustment payslip')]),
    ('GAS-09 · el ajuste que tapa el periodo, sin nombrar', PY,
     [('                if _aj:\n                    ajustes_sueltos.append(',
       '                if False:\n                    ajustes_sueltos.append(')]),
    ('GAS-12 · el super vuelve al 11,5', PY,
     [('SUPER_DEFECTO = 12.0',
       'SUPER_DEFECTO = 11.5')]),
    ('⚠️ GAS-14 · «Monthly», 30 días', PYU,
     [('    return d.replace(year=a, month=m, day=min(d.day, calendar.monthrange(a, m)[1])) - timedelta(days=1)',
       '    return d + timedelta(days=29)')]),
    ('GAS-14 · sin ninguna antes, los últimos 30 días', PYU,
     [('if per != "Mensual" else (hoy.replace(day=1) - timedelta(days=1)).replace(day=1)',
       'if per != "Mensual" else hoy - timedelta(days=29)')]),
    ('GAS-15 · noviembre se compara con octubre hasta el 30', FI,
     [('        if hasta.day == calendar.monthrange(hasta.year, hasta.month)[1]:\n',
       '        if False:\n')]),
    ('⚠️ GAS-17 · la vista previa redondea las horas', PY,
     [('        base = round(sum(r * x for r, x, _a, _b in tr), 2)\n',
       '        base = round(sum(r * round(x, 2) for r, x, _a, _b in tr), 2)\n')]),
    ('GAS-17 · la cuenta impresa no da', PY,
     [('    return f"{x:.2f}" if abs(x - round(x, 2)) < 5e-5 else f"{x:.4f}".rstrip("0")',
       '    return f"{x:.2f}"')]),
    ('⚠️ HOR-05 · el saldo, siempre el de este año', AU,
     [('saldo(grupo, usuario, tipo, ref=d), "dias": 0}',
       'saldo(grupo, usuario, tipo), "dias": 0}')]),
    ('HOR-05 · los días de dos años, todos en el primero', AU,
     [('        if not out or not out[-1]["periodo"]["desde"] <= d <= out[-1]["periodo"]["hasta"]:\n',
       '        if not out:\n')]),
    ('HOR-05 · de qué año se habla, sin decirlo', AU,
     [('    if p["desde"] <= clock.today(grupo) <= p["hasta"]:\n        return ""\n',
       '    return ""\n')]),
    ('⚠️ HOR-08 · la obra completada con él dentro no se puede firmar', PRS,
     [('    return con_la_fichada(timeclock_ui._proyectos_para(rol, usuario, grupo)[0], usuario, grupo)',
       '    return timeclock_ui._proyectos_para(rol, usuario, grupo)[0]')]),
    ('HOR-08 · la de otra empresa', PRS,
     [('return list(proys) + [_p] if _p and str(_p.get("Group", "")) == str(grupo) else proys',
       "return list(proys) + [_p, dict(_p, ID='PRJ-0009')] if _p else proys")]),
    ('⚠️ HOR-10 · la revertida sigue tapando a la primera', CO,
     [('                and str(o.get("Status", "")).strip().lower() != REVERTIDA\n',
       '')]),
    ('HOR-12 · la noche del cambio de hora son 8 h', TC,
     [('            h -= (zona.utcoffset(b) - zona.utcoffset(a)).total_seconds() / 3600.0\n',
       '            pass\n')]),
    ('⚠️ HOR-13 · la entrada de obra vieja se queda con 72 h', TC,
     [('    return valores.canonizar(columnas.canonizar(ws.get_all_records(numericise_ignore=[\'all\'])), "Sheet1")',
       "    return columnas.canonizar(ws.get_all_records(numericise_ignore=['all']))")]),
    ('HOR-14 · la que uno se aprueba, sin señalar', CO,
     [('    return bool(_u) and _u == _q\n',
       '    return False\n')]),
    ('HOR-14 · la ausencia que uno se aprueba, sin señalar', AUU,
     [('" · " + t("approved by themselves") if AU.propia(r) else ""',
       '""')]),
    ('HOR-14 · y antes de pagarlas, tampoco', PYU,
     [('    if _prop:\n        st.caption(',
       '    if False:\n        st.caption(')]),
    ('⚠️ COB-17 · las facturas, una vez por obra', IN,
     [('    return pasada.memo(("facturado", str(grupo)), lambda: _facturado_por_proyecto(grupo))',
       '    return _facturado_por_proyecto(grupo)')]),
    ('⚠️ GAS-19 · el fichaje entero, una vez por obra', EX,
     [('    por, sin_id = pasada.memo(("fichaje_por_obra", str(grupo)), _reparte)\n',
       '    por, sin_id = _reparte()\n')]),
    ('GAS-19 · Payroll, el fichaje entero por periodo', TC,
     [('    return pasada.memo(("jornadas_por_dia", grupo), _reparte)\n',
       '    return _reparte()\n')]),
    ('⚠️ GAS-19 · lo guardado sobrevive a la pasada (una cifra vieja tras guardar)', PS,
     [('        _GUARDADO.reset(ficha)\n',
       '        pass\n')]),
    ('⚠️ IAS-07 · «¿cuánto nos deben?» vuelve a ser lo de este mes', CT,
     [('    _hoy = F.pnl(g) ',
       '    _hoy = p ')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           TF, [('Módulo HOJA (solo `core.num`)', 'Módulo HOJA (control) (solo `core.num`)')])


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
