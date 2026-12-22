# -*- coding: utf-8 -*-
"""Bateria de roturas de v764 (informes de Codex del 21/12, 4ª de v761–v769: cotizaciones A6, órdenes A7, D2 y la
trampa 63 — una pantalla que PARA la app suelta los controles).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un impuesto que el navegador enseña a 0 con el 7,5 % en el
servidor, una cotización que se envía a $0 o cuyo PDF no es lo de la pantalla, un costo que se aleja céntimo a
céntimo al cambiar la cantidad, «Refresh» que le cambia al cliente el nombre de lo ofrecido, una orden cargada por lo
pedido y no por lo recibido (o enlazada al gasto de OTRA obra) y una orden duplicada sin preguntar.
⚠️ Trampa 55: `crear` y `guardar_lineas` paran una cotización sin importe, y la pantalla lo avisa — cada rotura se
prueba por el camino donde es la ÚNICA (el motor sin la pantalla; el aviso de la pantalla con el motor sustituido).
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
G = "verif_v764"
TOPE_S = 900
EV = "core/estado_vivo.py"
AP = "app.py"
SV = "core/survey_ui.py"
QQ = "core/quotes.py"
QU = "core/quotes_ui.py"
OR = "core/orders.py"
PU = "core/projects_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── trampa 63: la pantalla que para la app ──
    ("⚠️ `al_parar` no suelta nunca (el navegador enseña «Tax 0» con el 7,5 % en el servidor)", EV,
     [("    if st.session_state.get(_CUENTA) is None or st.session_state.get(marca):",
       "    if True:")]),
    ("`al_parar` suelta también los DATOS de trabajo (lo abierto se pierde al salir y volver)", EV,
     [("        if _ctl is not None and k not in _ctl:", "        if False:")]),
    ("`al_parar` suelta lo tecleado en las herramientas", EV,
     [("k.startswith(_PARADA) or es_entrada(k):", "k.startswith(_PARADA):")]),
    ("la marca no se pone: cada pasada de la entrada suelta lo que se está tecleando en ella", EV,
     [("    st.session_state[marca] = True", "    st.session_state[marca] = False")]),
    ("al entrar no se quita la marca: salir la SEGUNDA vez ya no suelta", EV,
     [("    seguir(ENTRADA)                                 # v764", "    pass  # seguir(ENTRADA)                       # v764")]),
    ("no se sabe qué claves son de un control (se suelta todo lo que no es infraestructura)", EV,
     [("        return {str(k) for k in _map}", "        return None")]),
    ("⚠️ app.py: la entrada no suelta (la cura, fuera)", AP,
     [("    _ev_entrada.al_parar(_ev_entrada.ENTRADA)", "    pass")]),
    ("app.py: la puerta del contacto no suelta", AP,
     [("        _estado_vivo.al_parar(_estado_vivo.CONTACTO)   # v764", "        pass   # v764")]),
    ("app.py: pasar la puerta del contacto no quita su marca", AP,
     [("        _estado_vivo.seguir(_estado_vivo.CONTACTO)\n", "        pass\n")]),
    ("⚠️ el Survey vuelve a PARAR la app con un error de los datos (`st.stop()`)", SV,
     [("            # pinta (trampa 63), y el resto de la pantalla se queda como estaba; quien llama no pasa a resultados\n"
       "            return False",
       "            # pinta (trampa 63), y el resto de la pantalla se queda como estaba; quien llama no pasa a resultados\n"
       "            st.stop()")]),
    ("el Survey relanza aunque el cálculo no se pudo hacer (se pierde el porqué)", SV,
     [("                _calc_ok = _do_calculo()                   # v764 · False = no se pudo (lo dice arriba)\n"
       "                if _calc_ok:",
       "                _calc_ok = _do_calculo()                   # v764 · False = no se pudo (lo dice arriba)\n"
       "                if True:")]),
    ("una pantalla nueva que para la app sin pasar por `al_parar` (`st.stop()` en una herramienta)", SV,
     [("            return False                                   # v764 · como arriba (trampa 63)",
       "            st.stop()                                      # v764 · como arriba (trampa 63)")]),

    # ── A6d: la cantidad escala desde lo de UNA unidad ──
    ("⚠️ AOL04: lo de una unidad de un servicio, redondeado (120 × 118.86 = 14 263,20)", QQ,
     [('        "costo_unit_x": (_num(item.get("EstHours")) * _num(item.get("HourlyRate"))) if _serv',
       '        "costo_unit_x": round(_num(item.get("EstHours")) * _num(item.get("HourlyRate")), 2) if _serv')]),
    ("`escalar` escala desde el costo unitario redondeado", QQ,
     [('    cu = _num(l.get("costo_unit_x")) if "costo_unit_x" in l else (',
       '    cu = round(_num(l.get("costo_unit_x")), 2) if "costo_unit_x" in l else (')]),
    ("⚠️ AO13: la ganancia se escala desde la de la FILA, redondeada (33,33 → 8,33 → 33,32)", QQ,
     [('        gu = _num(l.get("ganancia_unit")) if "ganancia_unit" in l else ganancia_de(linea) / cant_ant',
       '        gu = ganancia_de(linea) / cant_ant')]),
    ("una ganancia tecleada no queda como la de esa cantidad", QQ,
     [('            l["ganancia_unit"] = _num(ganancia) / _cq', '            pass')]),
    ("`escalar` no guarda lo de una unidad (una línea de antes pierde céntimos de ida y vuelta)", QQ,
     [('    l["costo_unit_x"], l["horas_unit"] = cu, hu       #', '    pass       #')]),
    ("las horas se escalan desde las de la fila, redondeadas (1 → 0,01 → 1 da 1,00 h)", QQ,
     [('    hu = _num(l.get("horas_unit")) if "horas_unit" in l else _num(l.get("horas")) / cant_ant',
       '    hu = _num(l.get("horas")) / cant_ant')]),
    ("el editor: una fila SIN tocar se recalcula (le salen campos nuevos y «Save»)", QU,
     [("        if not _gan_tecleada and not _cant_cambia:", "        if False:")]),
    ("⚠️ el editor: con SOLO la cantidad, la ganancia de la fila no escala", QU,
     [("        nuevas.append(Q.escalar(l, cant, ganancia=gan) if _gan_tecleada else Q.escalar(l, cant))",
       "        nuevas.append(Q.escalar(l, cant, ganancia=gan))")]),

    # ── A6b: sin una línea con importe ──
    ("`sin_importe` solo mira si hay líneas (una a $0 cuenta como importe)", QQ,
     [('    return not any(_num(l.get("precio_total")) > 0.005 and _num(l.get("cantidad")) > 0 for l in lineas or [])',
       '    return not lineas')]),
    ("`crear` guarda una cotización a $0", QQ,
     [("    if sin_importe(lineas):                         # v764 · A6b",
       "    if False:                                       # v764 · A6b")]),
    ("`guardar_lineas` guarda una cotización a $0", QQ,
     [("    if sin_importe(lineas):\n        return False", "    if False:\n        return False")]),
    ("⚠️ se ENVÍA un borrador sin una línea con importe (W10/WL05)", QQ,
     [("    if estado == ENVIADA and antes == BORRADOR and sin_importe(lineas_de(c)):",
       "    if False:")]),
    ("la pantalla no dice que falta una línea con importe", QU,
     [("        if Q.sin_importe(nuevas):                   # v764", "        if False:                                   # v764")]),

    # ── A6f / A6e ──
    ("las HORAS de un servicio que cambiaron no salen como desactualizadas", QQ,
     [('        _hcambia = str(it.get("Type", "")) == CAT.SERVICIO and abs(_h - _num(l.get("horas"))) > 0.005',
       '        _hcambia = False')]),
    ("un artículo que cambió de TIPO no se distingue", QQ,
     [('        if str(it.get("Type", "")) != str(l.get("tipo", "")):', '        if False:')]),
    ("«Refresh» rehace la línea que cambió de tipo", QQ,
     [('        if d.get("otro_tipo"):', '        if False:')]),
    ("⚠️ BEL04: «Refresh» le pone al cliente el nombre y la descripción de HOY", QQ,
     [('        for _k in ("concepto", "descripcion", "tipo", "unidad"):', '        for _k in ():')]),
    ("«Refresh» no dice que el artículo se llama de otra forma", QQ,
     [('    if nombres:\n        txt += " "', '    if False:\n        txt += " "')]),

    # ── A6c / A6a / A6e en la pantalla ──
    ("⚠️ BE15: el impuesto del alta no está en su borrador (vuelve a 10 al ir al catálogo)", QU,
     [('             "cot_new_nota", "cot_new_imp")', '             "cot_new_nota")')]),
    # v764 · RETIRADA, con su razón: se ESCAPÓ en la tanda 2, y tenía razón (como la de la nota en v583). Tras
    # «Cancel» el alta no se pinta y Streamlit borra el impuesto solo; lo que protege es tirar `_cot_borrador`
    # (rotura «Cancel deja el borrador», romper_v583). El impuesto salió de esa lista y verif_v764 sigue
    # comprobando que la siguiente nace con 10.
    ("⚠️ el impuesto sin guardar de un borrador se pierde al salir y volver (no se lee su respaldo)", QU,
     [('            st.session_state[_ki] = float(_num(_bk.get("imp"), _imp0)) if "imp" in _bk else float(_imp0)',
       '            st.session_state[_ki] = float(_imp0)')]),
    ("lo sin guardar no deja respaldo", QU,
     [('            st.session_state[_kb] = {"imp": float(_num(imp)), "nota": str(nota)}',
       '            st.session_state[_kb] = {}')]),
    ("«Discard changes» no devuelve el impuesto a lo guardado", QU,
     [("            st.session_state[_ki] = float(_imp0)\n            st.session_state[_kn] = _nota0",
       "            pass\n            pass")]),
    ("⚠️ A6a: con cambios sin guardar se ofrece el PDF (de lo guardado: 61,21 de diferencia)", QU,
     [("    if _cambia:\n        st.caption(t(\":material/picture_as_pdf:",
       "    if False:\n        st.caption(t(\":material/picture_as_pdf:")]),
    ("⚠️ BEL05: «Refresh prices» con cambios sin guardar (los tira)", QU,
     [('key="cot_upd_" + str(cid), disabled=_cambia,', 'key="cot_upd_" + str(cid), disabled=False,')]),

    # ── A7: el gasto de una orden ──
    ("⚠️ YL04: recibir no apunta lo RECIBIDO en la orden", OR,
     [(',\n                            "ReceivedAmount": valor})', '})')]),
    ("⚠️ YL04: «Record the cost now» carga lo PEDIDO", OR,
     [('    ok, msg = _crear_gasto(r, _rec if _rec > 0 else _num(r.get("Amount")), creado_por)',
       '    ok, msg = _crear_gasto(r, _num(r.get("Amount")), creado_por)')]),
    ("⚠️ YL05: el gasto se enlaza al mayor «G-» de TODOS", OR,
     [('    return True, tras_guardar(gasto_de_la_orden, r, por_defecto="")',
       '    _u = [x for x in E._records() if str(x.get("ID", "")).startswith("G-")]\n'
       '    return True, (max(_u, key=lambda x: str(x.get("ID", ""))).get("ID", "") if _u else "")')]),
    ("`crear` abre la hoja antes de validar (la migra: trampa 59)", OR,
     [("    # v764 · lo que se rechaza sin la hoja, ANTES de abrirla (abrirla la migra, trampa 59)\n",
       "    _ws()\n")]),
    ("la fila nueva de una orden lleva una celda menos", OR,
     [('                      str(actividad or ""),           # v505: actividad que la espera\n'
       '                      ""],                            # v764 · ReceivedAmount',
       '                      str(actividad or "")],          # v505: actividad que la espera')]),
    ("deshacer la recepción deja lo recibido", OR,
     [('"ReceivedDate": "", "ReceivedAmount": ""})', '"ReceivedDate": ""})')]),
    ("recibir con el gasto aún sin encontrar apunta un gasto VACÍO", OR,
     [("    if ok_g and not str(msg_g).strip():", "    if False:")]),
    ("«Record the cost now» con el gasto aún sin encontrar apunta un gasto VACÍO", OR,
     [("    if not str(msg).strip():\n        return False, t(\"The expense was recorded but could not be found",
       "    if False:\n        return False, t(\"The expense was recorded but could not be found")]),

    # ── D2: la orden igual ──
    ("⚠️ Y05: una orden igual a una de hace minutos se crea sin preguntar", PU,
     [("                    if _igual:\n                        # ⚠️ v764 · D2",
       "                    if False:\n                        # ⚠️ v764 · D2")]),
    ("«Yes, create another» no la crea", PU,
     [('                        _crear_orden(_dup["datos"])', '                        pass')]),
    ("«No» deja la pregunta puesta", PU,
     [('width="stretch"):\n                        st.session_state.pop(_kpend, None)\n                        st.rerun()',
       'width="stretch"):\n                        st.rerun()')]),
    ("crearla deja la pregunta puesta", PU,
     [("                    if ok:\n                        st.session_state.pop(_kpend, None)\n",
       "                    if ok:\n")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           QQ, [("def sin_importe(lineas) -> bool:", "def sin_importe(lineas) -> bool:  # control")])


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
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
