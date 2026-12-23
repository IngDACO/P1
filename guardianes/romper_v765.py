# -*- coding: utf-8 -*-
"""Bateria de roturas de v765 (informes de Codex del 21/12, 5ª de v761–v769: cobros, facturas y exportes A9,
reclamaciones A10, el P&L sin el GST de las compras D4 y el aviso del emisor solo con el PDF).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un cobro de 0 o a una anulada apuntado como «Payment recorded», dos
cobros seguidos que se pisan, una factura con OTRO cliente sin decirlo, un parte a medias exportado o mandado a Xero, una
factura que sale del exporte en silencio, una certificación con neto ≤ 0 emitida (o sin restar el depósito), el PDF de
una reclamación vieja con lo de hoy y el P&L con las compras CON el GST.
⚠️ Trampa 55: `crear_reclamacion` y la pantalla miran los dos `no_se_emite`, y `enviar` (Xero Payroll) y la descarga
miran los dos `incompleto` — cada rotura se prueba por el camino donde es la ÚNICA.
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
G = "verif_v765"
TOPE_S = 600
IN = "core/invoices.py"
IU = "core/invoices_ui.py"
CU = "core/clientes_ui.py"
CT = "core/contable.py"
CTU = "core/contable_ui.py"
XN = "core/xero_nomina.py"
XR = "core/xero.py"
PR = "core/projects.py"
CL = "core/claims.py"
CLU = "core/claims_ui.py"
CP = "core/claim_pdf.py"
FI = "core/finance.py"
PU = "core/projects_ui.py"
CH = "core/chat_tools.py"
QU = "core/quotes_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── A9 · cobros ──
    ("⚠️ un cobro de 0 (o negativo) se apunta y dice «Payment recorded»", IN,
     [("    if _m <= 0:\n        return False, t(\"A payment has to be more than 0",
       "    if _m < -1e12:\n        return False, t(\"A payment has to be more than 0")]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("⚠️ una factura ANULADA acepta cobros", IN,
     [('        if estado_cobro(f) == "anulada":\n            return False, t("This invoice is voided',
       '        if False:\n            return False, t("This invoice is voided')]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("una cobrada entera apunta un cobro de 0", IN,
     [('        if real <= 0:\n            return False, t("This invoice is already fully collected',
       '        if real < 0:\n            return False, t("This invoice is already fully collected')]),
    # v768 · D3: re-anclada (casaba dos veces: quitar un cobro también lee `_fila_fresca`): la de `registrar_cobro`, bajo su cerrojo; la misma rotura
    ("⚠️ el saldo de antes sale de la caché de 120 s (dos cobros seguidos se pisan)", IN,
     [('    _marca = str(marca or "").strip()\n    with hojas.cerrojo(w):\n        try:\n            row, f = _fila_fresca(w, fid)\n',
       '    _marca = str(marca or "").strip()\n    with hojas.cerrojo(w):\n        try:\n            row, f = _fila_fresca(w, fid)[0], get_factura(fid)\n')]),
    # v768 · D3: re-anclada: la de `registrar_cobro`, bajo su cerrojo (+4 y la marca delante); la misma rotura
    ("⚠️ con la lectura fresca fallida, escribe con lo de la caché", IN,
     [('    _marca = str(marca or "").strip()\n    with hojas.cerrojo(w):\n        try:\n            row, f = _fila_fresca(w, fid)\n        except Exception as e:\n            return False, str(e)\n',
       '    _marca = str(marca or "").strip()\n    with hojas.cerrojo(w):\n        try:\n            row, f = _fila_fresca(w, fid)\n        except Exception as e:\n            row, f = 2, get_factura(fid)\n')]),
    # ── A9 · el alta de una factura y el cliente ──
    ("⚠️ un cliente preseleccionado que no está: Streamlit elige OTRO sin decirlo", IU,
     [('    if _pre is not None and _pre not in _by_name:\n        st.session_state.pop("fac_cli", None)\n',
       '    if False:\n        st.session_state.pop("fac_cli", None)\n')]),
    ("el selector vuelve a elegir el primero aunque falte el preseleccionado", IU,
     [("index=None if _falta else 0, placeholder=t(\"Choose the client\")",
       "index=0, placeholder=t(\"Choose the client\")")]),
    ("sin el aviso de por qué no hay cliente elegido", IU,
     [("    if cli_sel is None:\n        if _falta:\n", "    if cli_sel is None:\n        if False:\n")]),
    ("la ficha de un archivado vuelve a ofrecer «New invoice» (un «NO» no cuenta como archivado)", CU,
     [('        if str(f.get("Active", "SI")).upper() in ("NO", "FALSE", "0"):\n            st.caption(t(":material/archive: '
       'Archived: restore this client to invoice them."))',
       '        if str(f.get("Active", "SI")).upper() in ("FALSE", "0"):\n            st.caption(t(":material/archive: '
       'Archived: restore this client to invoice them."))')]),
    ("la factura lleva a su cliente por el NOMBRE (dos con el mismo, a la equivocada)", IU,
     [('st.session_state["_cli_open"] = str(f.get("ClientID", "") or "").strip() or C._norm(_cn)',
       'st.session_state["_cli_open"] = C._norm(_cn)')]),
    # ── A9 · «Collected» ──
    ("«Collected» vuelve a enseñar solo las cobradas ENTERAS (la tarjeta suma también las parciales)", IU,
     [("    if _filt == \"Cobradas\":\n        return [f for f in facturas if con_cobro(f)]",
       "    if _filt == \"Cobradas\":\n        return [f for f in facturas if I.estado_cobro(f) == \"cobrada\"]")]),
    ("`con_cobro` cuenta una ANULADA con abono", IU,
     [('    return I.estado_cobro(f) != "anulada" and _num(f.get("Collected")) > 0.005',
       '    return _num(f.get("Collected")) > 0.005')]),
    ("la tarjeta «Collected» suma con otra regla que la lista", IU,
     [('    _cob = sum(_num(f.get("Collected")) for f in facturas if con_cobro(f))',
       '    _cob = sum(_num(f.get("Collected")) for f in facturas if I.estado_cobro(f) != "anulada")')]),
    # ── A9 · el parte de horas ──
    ("⚠️ el código de nómina repetido no se avisa (el proveedor les suma las horas)", CT,
     [("    if _repes:\n        avisos.append(t(\"The same payroll ID", "    if False:\n        avisos.append(t(\"The same payroll ID")]),
    ("el aviso de los 62 días no dice hasta qué día entra", CT,
     [('"exported (up to {f}). A timesheet goes per pay period."', '"exported. A timesheet goes per pay period."')]),
    ("el nombre del archivo lleva el último día PEDIDO, no el que entra", CTU,
     [('    _hasta_f = r["dias"][-1] if r["dias"] else hasta', "    _hasta_f = hasta")]),
    ("⚠️ sin leer el fichaje, el parte sale como completo", CT,
     [('        fallidas.append("jornada")', "        pass")]),
    ("sin leer las ausencias, el parte sale como completo", CT,
     [('        fallidas.append("ausencias")', "        pass")]),
    ("sin leer las personas, el parte sale como completo", CT,
     [('        fallidas.append("usuarios")', "        pass")]),
    ("`partes` no devuelve que está incompleto", CT,
     [('"incompleto": bool(fallidas), "fallidas": fallidas}', '"incompleto": False, "fallidas": fallidas}')]),
    ("`csv_partes` no lo pasa a la pantalla", CT,
     [('"incompleto": r.get("incompleto", False)}', '"incompleto": False}')]),
    ("⚠️ la pantalla deja DESCARGAR un parte incompleto", CTU,
     [('disabled=not r["filas"] or bool(r.get("incompleto")), width="stretch", key="cont_dl_partes"',
       'disabled=not r["filas"], width="stretch", key="cont_dl_partes"')]),
    ("⚠️ un parte incompleto se manda a Xero Payroll", XN,
     [('    if p.get("incompleto"):\n        res["errores"].append', '    if False:\n        res["errores"].append')]),
    # ── A9 · el exporte de ventas ──
    ("las líneas no se cuadran con el subtotal (99.99 en vez de 100.00)", CT,
     [("    if _dif and abs(_dif) <= 0.01 * len(netos) + 1e-9:", "    if False:")]),
    ("las líneas salen con fracciones de céntimo (33.333)", CT,
     [('    netos = [round(_num(ln.get("importe")), 2) for ln in lineas]',
       '    netos = [_num(ln.get("importe")) for ln in lineas]')]),
    ("⚠️ una factura con las líneas ilegibles sale del exporte EN SILENCIO", CT,
     [("            _m = motivo_fuera(f)\n            if _m:\n", "            _m = motivo_fuera(f)\n            if False:\n")]),
    ("`motivo_fuera` confunde unas líneas ilegibles con «no tiene líneas»", CT,
     [('        return t("its lines could not be read")', '        return t("it has no lines")')]),
    ("un vencimiento que no es una fecha no se dice", CT,
     [('"vence_malo": vence if (vence and not _parse_date(vence)) else "",', '"vence_malo": "",')]),
    ("una factura que no cuadra con sus líneas no se dice", CT,
     [('        if abs(doc["descuadre"]) > 0.005:\n            avisos.append', '        if False:\n            avisos.append')]),
    ("el envío a Xero manda una factura con el vencimiento roto", XR,
     [('                if doc.get("vence_malo"):\n                    problemas.append',
       '                if False:\n                    problemas.append')]),
    ("⚠️ el envío a Xero manda una factura descuadrada", XR,
     [('                if abs(doc.get("descuadre") or 0) > 0.005:\n', '                if False:\n')]),
    ("el envío a Xero no dice por qué no manda una de líneas ilegibles", XR,
     [('                problemas.append(t("It cannot be sent: {m}.", m=_m) if _m else t("It is voided or has no lines."))',
       '                problemas.append(t("It is voided or has no lines."))')]),
    # ── A9 · BFL04 ──
    ("⚠️ dos obras comparten etiqueta («Muelle (PRJ-8001)» y la repetida «Muelle»)", PR,
     [('        _cambia = [k for k, e in out.items() if _cuenta[_clave(e)] > 1 and not str(e).endswith(f"({k})")]',
       "        _cambia = []")]),
    ("la etiqueta distingue mayúsculas y espacios (la contabilidad no)", PR,
     [('        return " ".join(str(x).casefold().split())', "        return str(x)")]),
    # ── A10 · reclamaciones ──
    ("⚠️ se emite una certificación con el neto ≤ 0", CL,
     [('    if d.get("bruto", 0) > 0 and _num(d.get("neto")) <= 0:', '    if d.get("bruto", 0) > 0 and _num(d.get("neto")) < 0:')]),
    ("⚠️ sin leer las facturas, se emite sin restar el depósito", CL,
     [('    if d.get("lectura_fallida"):\n        return t("The invoices could not be read',
       '    if False:\n        return t("The invoices could not be read')]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("⚠️ `crear_reclamacion` no mira `no_se_emite` (solo la pantalla lo para)", CL,
     [('        _no = no_se_emite(d)\n        if _no:\n            return False, _no\n', "        _no = ''\n")]),
    ("`deposito_de` vuelve a dar 0 cuando la lectura falla", CL,
     [("    for f in _facturas_vivas(grupo, estricta=True):", "    for f in _facturas_vivas(grupo, estricta=False):")]),
    ("`calcular` no marca la lectura fallida", CL,
     [('        _fallo = str(e) or "?"', '        _fallo = ""')]),
    ("⚠️ la pantalla deja pulsar «Issue claim» cuando no se emite", CLU,
     [('width="stretch", disabled=bool(_no)):', 'width="stretch", disabled=False):')]),
    ("⚠️ el PDF de una reclamación vieja lista variaciones aprobadas DESPUÉS", CP,
     # v767 · re-anclada: `DecidedDate` se lee con `num.parse_date` (A15); la misma rotura
     [('                       or _pdt(v.get("DecidedDate")) <= _fecha_doc)]',
       '                       or True)]')]),
    ("el PDF desglosa variaciones que no suman lo congelado", CP,
     [('            return _l if abs(round(sum(_num(v.get("Amount")) for v in _l), 2) - round(_vv, 2)) <= 0.005 else []\n', '            return _l\n')]),
    ("⚠️ la liberación vieja usa la retención de HOY", CL,
     [('        _rs = [r for r in _rs if _num(r.get("Number")) <= _num(hasta)]', "        pass")]),
    ("el PDF no pide la retención de SU momento", CLU,
     [('CL.retenido(pid, hasta=r.get("Number"))', "CL.retenido(pid)")]),
    # ── D4 · el P&L ──
    ("⚠️ el P&L vuelve a contar las compras CON el GST", FI,
     [("            compras = round(sum(_CT.compra_sin_impuesto(r.get(\"Amount\"), _num(_pct), True)[0] for r in _filas_c), 2)",
       "            compras = compras_bruto")]),
    ("el P&L no marca que va sin el GST", FI,
     [("            _sin_gst = True", "            _sin_gst = False")]),
    ("`compra_sin_impuesto` no saca el impuesto de dentro", CT,
     [("        neto = round(bruto / (1.0 + pct / 100.0), 2)", "        neto = round(bruto, 2)")]),
    ("el exporte vuelve a su propia cuenta (dos definiciones)", CT,
     [("        neto, imp = compra_sin_impuesto(bruto, pct, dentro)",
       "        neto, imp = round(bruto, 2), round(bruto * pct / 100.0, 2)")]),
    ("⚠️ la tarjeta no dice que las compras van sin impuesto", PU,
     [('t("payroll + purchases ex tax") if d.get("compras_sin_gst")', 't("payroll + purchases") if d.get("compras_sin_gst")')]),
    ("el pie no dice el GST que queda fuera", PU,
     [('    if d.get("compras_sin_gst") and d.get("compras_gst", 0) > 0.005:', "    if False:")]),
    ("el asistente no sabe que las compras van sin el GST", CH,
     [('"purchases_ex_tax": bool(p.get("compras_sin_gst")),', '"purchases_ex_tax": False,')]),
    # ── lo visto al medir v764 ──
    ("el aviso del emisor vuelve a salir sin el PDF (con cambios sin guardar)", QU,
     [('''        # v689 · H5: sin razón social el PDF sale con el identificador interno de la empresa (como avisa la factura, v672)
        # ⚠️ v765 · y solo junto al PDF: con cambios sin guardar el PDF no se ofrece, y el aviso hablaba de un PDF que
        # no estaba en la pantalla (visto al medir v764)
        try:
            from core import contable as _CB
            # ⚠️ v691 · `tiene_razon_social`: `identidad()["legal"]` cae al nombre del grupo y el aviso no salía nunca
            if not _CB.tiene_razon_social(grupo):
                st.caption(t(":material/warning: This PDF shows «{g}» as the issuer: the company has no legal name yet. "
                             "The account owner sets it in Administration → Groups → «Tax identity and payment terms».",
                             g=str(grupo)))
        except Exception as e:
            logger.warning("quotes_ui: no se pudo leer la identidad de %s: %s", grupo, e)
''', '''    try:
        from core import contable as _CB
        if not _CB.tiene_razon_social(grupo):
            st.caption(t(":material/warning: This PDF shows «{g}» as the issuer: the company has no legal name yet. "
                         "The account owner sets it in Administration → Groups → «Tax identity and payment terms».",
                         g=str(grupo)))
    except Exception as e:
        logger.warning("quotes_ui: no se pudo leer la identidad de %s: %s", grupo, e)
''')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           CL, [("def no_se_emite(d) -> str:", "def no_se_emite(d) -> str:  # control")])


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
