# -*- coding: utf-8 -*-
"""Bateria de roturas de v757 (el tracker validado el 14/12, 7ª tanda: el OFICIO de cada persona con su precio de venta
(D7) —catálogo, cotización, ficha, precio de un trabajo, ganancia por hora de una obra—, la IA que lee la foto de la
credencial (D9) —alta y «Renew»— y lo visto al medir v756: el adelante del navegador en el Cloud y «Clear»).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un precio de venta que pisa una ganancia tecleada (o el margen que
pisa al precio de venta), un oficio de OTRA empresa o sin precio guardado en una persona, un precio de trabajo que
cuenta las horas de quien no tiene oficio, una lectura de la IA que pisa lo corregido o que gasta en cada pasada, una
fecha imposible o una caducidad anterior a la emisión que pasa, y un adelante del navegador que se pierde.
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
G = "verif_v757"
TOPE_S = 900
CAT = "core/catalogo.py"
CU = "core/catalogo_ui.py"
QT = "core/quotes.py"
QU = "core/quotes_ui.py"
AU = "core/auth.py"
AUI = "core/auth_ui.py"
FI = "core/finance.py"
JU = "core/jobs_ui.py"
PU = "core/projects_ui.py"
CL = "core/credencial_lectura.py"
NU = "core/necesita_ui.py"
HU = "core/home_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── D7 el catálogo ──
    ("⚠️ un producto también vende por hora", CAT,
     [('    if str((item or {}).get("Type", "")) != SERVICIO:\n        return 0.0', '    if False:\n        return 0.0')]),
    ("un precio de venta negativo se acepta", CAT,
     [('    if tarifa_venta_ is not None and _num(tarifa_venta_) < 0:',
       '    if False and tarifa_venta_ is not None and _num(tarifa_venta_) < 0:')]),
    ("los oficios incluyen servicios SIN precio de venta", CAT,
     [('    out = [i for i in list_items(grupo, tipo=SERVICIO) if tarifa_venta(i) > 0]',
       '    out = [i for i in list_items(grupo, tipo=SERVICIO)]')]),
    ("el oficio guardado desaparece del selector", CAT,
     [('    for cid in incluir or ():', '    for cid in ():')]),
    ("el alta no guarda el precio de venta", CU,
     [('creado_por=_creado_por(), qty_rule=regla, tarifa_venta_=venta)', 'creado_por=_creado_por(), qty_rule=regla)')]),
    ("la ficha no guarda el precio de venta", CU,
     [('"SellRate": str(venta) if venta > 0 else ""}', '}')]),
    ("la tabla escapa el «$» en una celda", CU,
     [('"Venta": (T.dinero_justo(CAT.tarifa_venta(i), html=True) + "/h"', '"Venta": (T.dinero_justo(CAT.tarifa_venta(i)) + "/h"')]),
    # ── D7 la cotización ──
    ("⚠️ el margen por defecto pisa al precio de venta", QT,
     [('    elif _venta > 0:\n        precio = CAT.precio_venta_de(item, cant)', '    elif False:\n        precio = CAT.precio_venta_de(item, cant)')]),
    ("⚠️ el precio de venta pisa una ganancia ESCRITA", QT,
     [('    if ganancia is not None:\n        m = margen_de(costo, ganancia)\n        precio = round(costo + _num(ganancia), 2)\n    elif _venta > 0:',
       '    if ganancia is not None and not _venta:\n        m = margen_de(costo, ganancia)\n        precio = round(costo + _num(ganancia), 2)\n    elif _venta > 0:')]),
    ("teclear otra ganancia no suelta la línea del precio de venta", QT,
     [('        l["tarifa_venta"] = 0.0\n    return l', '        pass\n    return l')]),
    ("el precio de venta cambiado no deja la línea vieja", QT,
     # v764 · re-anclada: la condición mira también las horas (A6f); la misma rotura
     [('        if abs(hoy - _num(l.get("costo_total"))) > 0.005 or _vend or _hcambia:',
       '        if abs(hoy - _num(l.get("costo_total"))) > 0.005 or _hcambia:')]),
    ("la tabla de líneas no dice cuáles salen del precio de venta", QU,
     [('    if _por_venta:\n', '    if False:\n')]),
    # ── D7 la persona ──
    ("⚠️ se guarda un oficio de OTRA empresa", AU,
     [('        if not it or str(it.get("Group", "")) != str(_antes.get("Group", "")):', '        if not it:')]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("⚠️ se guarda un oficio SIN precio de venta", AU,
     [('            if CAT.tarifa_venta(it) <= 0:\n                return False, t("That service has no sell price',
       '            if False:\n                return False, t("That service has no sell price')]),
    ("el oficio no deja rastro", AU,
     [('        auditoria.registrar("usuario", usuario, auditoria.diff(_antes, {"Trade": _val}),',
       '        (lambda *a, **k: None)("usuario", usuario, auditoria.diff(_antes, {"Trade": _val}),')]),
    ("`trade_map` cuenta a la gente sin oficio", AU,
     [('for u in list_users(grupo) if u.get("User") and str(u.get("Trade", "")).strip()}',
       'for u in list_users(grupo) if u.get("User")}')]),
    ("la ficha no enseña el oficio", AUI,
     [('            _oficio(u, sel, grupo, k)        # v757', '            pass  # _oficio(u, sel, grupo, k)        # v757')]),
    ("«Save trade» activo sin cambio", AUI,
     [('key=f"{k}_saveoficio", width="stretch", disabled=of == _t0):', 'key=f"{k}_saveoficio", width="stretch"):')]),
    # ── D7 el trabajo y la obra ──
    ("⚠️ el precio por oficios cuenta las horas de quien no tiene oficio (a 0)", FI,
     [('        if v <= 0:\n            sin.append(u)\n            continue', '        if False:\n            sin.append(u)\n            continue')]),
    ("⚠️ el oficio de OTRA empresa cuenta", FI,
     [('v = CAT.tarifa_venta(it) if it and str(it.get("Group", "")) == str(grupo) else 0.0',
       'v = CAT.tarifa_venta(it) if it else 0.0')]),
    ("los recibos no suman al precio por oficios", FI,
     [('    return {"total": round(mo + _num(c.get("compras")), 2),', '    return {"total": round(mo, 2),')]),
    ("la caja del precio no trae lo de los oficios", JU,
     [('value=float(_po["total"] if _po["personas"] else 0.0),', 'value=0.0,')]),
    ("no se nombra a quien no tiene oficio", JU,
     [('        if _po["sin_oficio"]:\n', '        if False:\n')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("«Use their trade prices» borra la ganancia de los demás", PU,
     [('P.cambiar_ganancia_hora(pid, {u: g for u',
       'P.set_ganancia_hora(pid, {u: g for u')]),
    ("⚠️ un oficio que vende por debajo del costo se aplica (ganancia negativa)", PU,
     [('        if v <= c:\n            _bajo.append(', '        if False:\n            _bajo.append(')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("la tabla de la ganancia/h no cambia de clave tras el botón", PU,
     [('            edicion.soltar(f"gh_ed_{pid}")\n',
       '            pass\n')]),
    # ── D9 la lectura ──
    ("⚠️ una caducidad anterior a la emisión pasa", CL,
     [('    if emi and ven and ven < emi:', '    if False and emi and ven and ven < emi:')]),
    ("una White Card con caducidad leída la pone", CL,
     [('    if tipo in C.SIN_VENCIMIENTO:\n        ven = None', '    if False:\n        ven = None')]),
    ("⚠️ una fecha imposible pasa (sin el tope de 1990-2100)", CL,
     [('    return d if date(1990, 1, 1) <= d <= date(2100, 12, 31) else None', '    return d')]),
    ("las otras clases de la tarjeta se pierden", CL,
     [('    otras = [n for n in _hrw if n != tipo]', '    otras = []')]),
    ("la clase de carné se queda en otro tipo", CL,
     [('    if tipo != "Driver License" or clase not in C.CLASES_LICENCIA:', '    if clase not in C.CLASES_LICENCIA:')]),
    ("⚠️ un rechazo se lee como JSON", CL,
     [('    if r.stop_reason == "refusal":\n        raise _Fallo("refusal")', '    if False:\n        raise _Fallo("refusal")')]),
    ("sin el día de hoy en el mensaje (trampa 54)", CL,
     [('{"type": "text", "text": f"Today is {_dia}. Read this credential."}', '{"type": "text", "text": "Read this credential."}')]),
    ("⚠️ un PDF enorme se manda", CL,
     [('        if len(datos) > MAX_PDF:\n            raise _Fallo("too_big")', '        if False:\n            raise _Fallo("too_big")')]),
    ("el nombre no se compara (cualquiera «se parece»)", CL,
     [('    return not a or not b or bool(a & b)', '    return True')]),
    # ── D9 la pantalla ──
    ("⚠️ lo leído se vuelve a poner en CADA pasada (pisa lo corregido)", AUI,
     [('    if nueva:\n        _poner_lectura(kp, cg, _l)', '    _poner_lectura(kp, cg, _l)')]),
    ("⚠️ lee la foto en CADA pasada (gasta)", AUI,
     [('    nueva = lec.get("sha") != sha', '    nueva = True')]),
    ("no se avisa de una tarjeta de otra persona", AUI,
     [('    if CLX.parecido_nombre(titular, nombre):', '    if True:')]),
    ("la foto del alta ya no se lee", AUI,
     [('        _leer_tarjeta(arch, key_prefix, _cg, grupo, usuario)\n', '\n')]),
    ("lo leído no se pone en el número", AUI,
     [('        st.session_state[f"{kp}_num_{cg}"] = lec["numero"]', '        pass')]),
    ("⚠️ «Renew» pone una caducidad ya pasada", NU,
     [('    if _v and _v > _hoy:\n', '    if _v:\n')]),
    ("«Renew» no avisa de otro tipo de tarjeta", NU,
     [('        st.warning(t(":material/warning: This card looks like a **{x}**, not a {y}."',
       '        st.caption(t(":material/warning: This card looks like a **{x}**, not a {y}."')]),
    # ── lo visto al medir v756 ──
    ("⚠️ tras un atrás, la navegación de la app borra lo de adelante", HU,
     [('"H.pushState=function(s,ti,u){var r;if(Date.now()<T.__copexUntil){', '"H.pushState=function(s,ti,u){var r;if(false){')]),
    ("el atrás no abre la ventana de los 4 s", HU,
     [('"if(hit){T.__copexUntil=Date.now()+4000;hit.click();}', '"if(hit){hit.click();}')]),
    ("la dirección vuelve al idx del envoltorio (falla con las entradas reescritas)", HU,
     [("var posOf=function(s){return s&&typeof s.__cpx==='number'?s.__cpx:(s&&typeof s.idx==='number'?s.idx:null);};",
       "var posOf=function(s){return s&&typeof s.idx==='number'?s.idx:null;};")]),
    ("«Clear» vuelve a estirarse en su hueco", HU,
     [('        if st.button(t("Clear"), key="busq_limpiar", width="content", wrap=False):',
       '        if st.button(t("Clear"), key="busq_limpiar", width="stretch"):')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           CL, [('MAX_PDF = 5 * 1024 * 1024', 'MAX_PDF = 5 * 1024 * 1024  # control')])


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
