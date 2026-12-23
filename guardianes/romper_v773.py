# -*- coding: utf-8 -*-
"""Batería de roturas de v773 (5ª de la auditoría del 22/12/2026: el dinero que entra y Xero). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: el cliente que paga sin el GST, la retención cobrada dos veces, la cotización sin
las puertas, la factura enlazada con la de otro, el mismo dinero dos veces en el banco de Xero.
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
G = "verif_v773"
TOPE_S = 900
CP, CL, CU, IN, IU = "core/claim_pdf.py", "core/claims.py", "core/claims_ui.py", "core/invoices.py", "core/invoices_ui.py"
IP, PT, QU, QI, CO = "core/invoice_pdf.py", "core/pdf_texto.py", "core/quotes.py", "core/quotes_ui.py", "core/contable.py"
X, XU, CT, CI, PJ = "core/xero.py", "core/xero_ui.py", "core/clientes.py", "core/clientes_ui.py", "core/projects.py"
OU, JU = "core/operaciones_ui.py", "core/jobs_ui.py"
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
    ('⚠️ COB-01 · la certificación pide el neto, sin el impuesto', CP,
     [('    if not factura:\n        return [[d("NET AMOUNT PAYABLE (before tax)")',
       '    if True:\n        return [[d("NET AMOUNT PAYABLE (before tax)")')]),
    ('⚠️ COB-01 · la referencia de pago no es la de la factura', CP,
     [('str(_fac.get("Number", "") or rec.get("ID", "") or rec.get("Number", ""))',
       'str(rec.get("ID", "") or rec.get("Number", ""))')]),
    ('COB-01 · cobrada, sigue pidiendo el dinero', CP,
     [('elif not _pagada and not (_fac and _cobrada(_fac)):',
       'elif not _pagada:')]),
    ('COB-01 · lo ya pagado no se resta', CP,
     [('_money(_tot - _cob)]]',
       '_money(_tot)]]')]),
    ('COB-01 · la pantalla no le pasa la factura al papel', CU,
     [('_factura=dict(factura or {}))',
       '_factura={})')]),
    ('⚠️ COB-06 · la retención vuelve a ser siempre el 5 %', CL,
     [('max(0.0, min(100.0, _num(ret_pct))) if ret_pct is not None else retencion_pct(grupo, pid)',
       'retencion_pct(grupo)')]),
    ('COB-06 · la siguiente certificación vuelve al 5 %', CL,
     [('    if pid:\n        _avs = ',
       '    if False:\n        _avs = ')]),
    ('⚠️ COB-06 · la caja no llega a lo que se emite', CU,
     [('get("usuario", ""), prj, _rp)',
       'get("usuario", ""), prj)')]),
    ('⚠️ COB-09 · el depósito anulado se queda sin facturar', CL,
     [('    if _de_mas > 0.005:\n',
       '    if False:\n')]),
    ('⚠️ COB-09 · sin trabajo nuevo, no se puede recuperar', CL,
     [('if d["bruto"] <= 0 and d["menos_deposito"] >= 0:',
       'if d["bruto"] <= 0:')]),
    ('COB-09 · sin trabajo nuevo, ni se mira el depósito', CL,
     [('if _bruto > 0 or _antes > 0 else',
       'if _bruto > 0 else')]),
    ('COB-09 · su línea no va en la factura', CL,
     [('    elif d["menos_deposito"] < 0:                     # v773',
       '    elif False:                     # v773')]),
    ('COB-09 · anular el depósito no dice nada', IU,
     [('                        if _rec > 0.005:\n',
       '                        if False:\n')]),
    ('⚠️ COB-10 · la v2 y sus extras se suman dos veces', QU,
     [('    if _extras and incluye_variaciones:\n',
       '    if False:\n')]),
    ('⚠️ COB-10 · no se pregunta', QU,
     [('    if _extras and incluye_variaciones is None:\n',
       '    if False:\n')]),
    ('COB-10 · la pantalla no pregunta', QI,
     [('            if Q.extras_aprobados(c):                # v773',
       '            if False:                # v773')]),
    ('COB-10 · «No» se guarda como «Yes»', QI,
     [('ok, msg = Q.set_estado(cid, Q.ACEPTADA, incluye_variaciones=_inc)',
       'ok, msg = Q.set_estado(cid, Q.ACEPTADA, incluye_variaciones=True)')]),
    ('COB-10 · no hay vuelta atrás desde la obra', CL,
     [('_de, _a = (APROBADA, INCLUIDA) if si else (INCLUIDA, APROBADA)',
       '_de, _a = (APROBADA, INCLUIDA)')]),
    ('COB-10 · marca las de otra obra', CL,
     [('if str(r.get("ProjectID", "")) == str(pid)\n                 and str(r.get("Status", "")) == _de',
       'if str(r.get("Status", "")) == _de')]),
    ('COB-10 · el papel de una certificación vieja pierde el detalle', CP,
     [('or _de((_C0.APROBADA, _C0.INCLUIDA))',
       'or []')]),
    ('COB-15 · la descripción de la variación, sin escapar', CU,
     [('literal_md(str(v.get("Description", "")))',
       'str(v.get("Description", ""))')]),
    ('⚠️ COB-04 · la retención vuelve a estar «lista para facturar»', IN,
     [('        certificable = round(min(pendiente - retenido, max(0.0, ganado - ya - retenido)), 2)',
       '        certificable = round(min(pendiente, max(0.0, ganado - ya)), 2)')]),
    ('⚠️ COB-04 · y en la barra de la obra', IN,
     [('    certificable = round(min(pendiente - retenido, max(0.0, ganado - facturado - retenido)), 2)',
       '    certificable = round(min(pendiente, max(0.0, ganado - facturado)), 2)')]),
    ('COB-04 · la retención cuenta como contrato por ganar', IN,
     [('pendiente - certificable - retenido), 2)}',
       'pendiente - certificable), 2)}')]),
    ('⚠️ COB-04 · «New invoice» la pone en una línea', IU,
     [('        if _num(_c.get("retenido")) > 0.005:\n',
       '        if False:\n')]),
    ('COB-04 · liberar lo ya facturado no avisa', CU,
     [('    if _av:\n        st.warning(_av',
       '    if False:\n        st.warning(_av')]),
    ('⚠️ INI-03 · el Home cuenta solo una parte', OU,
     [('        _sf = F.sin_facturar_ids(grupo)\n',
       "        _sf = [x for x in F.sin_facturar_ids(grupo) if x[0] in {f['pid'] for f in filas}]\n")]),
    ('⚠️ COB-07 · el impuesto de la empresa, no el que aceptó el cliente', IU,
     [('        if _cimp:\n            _imp0',
       '        if False:\n            _imp0')]),
    ('COB-07 · cambiarlo no avisa', IU,
     [('    if _cimp and abs(_num(_imp) - _imp0) > 1e-9:',
       '    if False:')]),
    ('⚠️ COB-08 · «None» en la factura del cliente', IU,
     [('con = "" if pd.isna(r.get("Concepto")) else str(r.get("Concepto")).strip()',
       'con = str(r.get("Concepto", "")).strip()')]),
    ('COB-08 · una línea con importe y sin concepto se emite', IU,
     [('        if _sin_concepto:  ',
       '        if False:  ')]),
    ('⚠️ COB-11 · la factura con fecha imposible desaparece callada', CO,
     [('                if _rango(f.get("Date"), desde, hasta) or not _parse_date(f.get("Date"))]',
       '                if _rango(f.get("Date"), desde, hasta)]')]),
    ('COB-11 · y el gasto', CO,
     [('               for g in _todos if _num(g.get("Amount")) and not _parse_date(g.get("Date"))]',
       '               for g in []]')]),
    ('COB-11 · el 7,5 % va como «GST on Income» sin decirlo', CO,
     [('if perfil == "xero" and doc["pct"] and abs(',
       'if False and doc["pct"] and abs(')]),
    ('⚠️ COB-12 · 0 días vuelven a ser 14', CO,
     [('max(0, int(_num(celda, PLAZO_DEFECTO)))',
       '(int(_num(celda)) or PLAZO_DEFECTO)')]),
    ('⚠️ COB-13 · los $600 de más se pierden sin decirlo', IN,
     [('    if real < _m - 0.005:\n',
       '    if False:\n')]),
    ('COB-14 · las líneas no suman el subtotal', IN,
     [('    lineas = [dict(ln, importe=round(_num(ln.get("importe")), 2)) for ln in lineas]\n    subtotal = round(sum(ln["importe"] for ln in lineas), 2)',
       '    subtotal = round(sum(_num(ln.get("importe")) for ln in lineas), 2)')]),
    ('COB-14 · el 7,5 % sale «8%» en el PDF', IP,
     [('pct=f"{imp_pct:g}")',
       'pct=f"{imp_pct:.0f}")')]),
    ('COB-14 · y en la ficha', IU,
     [('f"{_imp_pct:g}"',
       'f"{_imp_pct:.0f}"')]),
    ('COB-14 · «$-2,500.00»', PT,
     [('return ("-" if x < 0 else "") + f"${abs(x):,.2f}"',
       'return f"${x:,.2f}"')]),
    ('COB-16 · la serie de cotizaciones de otra empresa', QU,
     [('mx_id, mx_num = _ids_frescos(grupo)',
       'mx_id, mx_num = _ids_frescos()')]),
    ('⚠️ XER-02 · la línea sin cantidad desaparece (cotización más barata)', QI,
     [('        _c0, _g0 = _num(l.get("cantidad")), Q.ganancia_de(l)\n',
       '        if cant <= 0:\n            continue\n        _c0, _g0 = _num(l.get("cantidad")), Q.ganancia_de(l)\n')]),
    ('⚠️ XER-02 · se crea con una línea a 0', QU,
     [('    if not lineas:\n        return False, t("Add at least one line to the quote.")\n    if sin_cantidad(lineas):',
       '    if not lineas:\n        return False, t("Add at least one line to the quote.")\n    if False:')]),
    ('XER-02 · se guarda con una línea a 0', QU,
     [('(antes de abrir la hoja, trampa 59)\n    if sin_cantidad(lineas):',
       '(antes de abrir la hoja, trampa 59)\n    if False:')]),
    ('XER-02 · se envía con una línea a 0', QU,
     [('antes == BORRADOR and sin_cantidad(lineas_de(c)):',
       'False:')]),
    ('⚠️ XER-02 · al poner la cantidad, sale a precio de costo', QU,
     [('else CAT.costo_de(item, 1) * _num(margen_pct, 0.0) / 100.0),',
       'else 0.0),')]),
    ('XER-02 · no se dice cuál falta', QI,
     [('    if Q.sin_cantidad(nuevas):\n',
       '    if False:\n')]),
    ('⚠️ XER-06 · la cotización de un cliente con el plano de otro', CI,
     [('            QU._limpiar_nueva()\n',
       '            st.session_state.pop("_cot_borrador", None)\n')]),
    ('XER-11 · con un alta a medias no se abre la factura pedida', IU,
     [('for _k in ("_fac_nueva", "_fac_cli_falta"',
       'for _k in ("_fac_cli_falta"')]),
    ('XER-11 · ni la cotización', QI,
     [('    st.session_state.pop("_cot_nueva", None)\n    st.session_state["_cot_open"] = str(cid)\n',
       '    st.session_state["_cot_open"] = str(cid)\n')]),
    ('XER-11 · alguien la abre a mano otra vez', JU,
     [('            _IU.abrir(facs[0].get("ID", ""))  ',
       '            st.session_state["_fac_open"] = str(facs[0].get("ID", ""))  ')]),
    ('⚠️ XER-07 · la ficha se renombra aunque fallen sus obras', CT,
     [('    try:\n        from core import projects as P, quotes as Q\n        n_obras, n_trab',
       '    update_cliente(cid, {"Name": nuevo})\n    try:\n        from core import projects as P, quotes as Q\n        n_obras, n_trab')]),
    ('XER-07 · que fallen los borradores se calla', QU,
     [('    w.batch_update(lote, value_input_option="RAW")\n    _invalidate()\n    return len(lote)',
       '    try:\n        w.batch_update(lote, value_input_option="RAW")\n    except Exception:\n        return 0\n    _invalidate()\n    return len(lote)')]),
    ('XER-07 · la obra que casaba por el nombre se queda sin enlazar', PJ,
     [('for k, v in (("Client", nuevo), ("ClientID", cid))]',
       'for k, v in (("Client", nuevo),)]')]),
    ('XER-07 · se renombran las de otros', PJ,
     [('                 and _C.es_del_cliente(r, cid, _C._norm(viejo))\n',
       '')]),
    ('XER-07 · archivarlo no cuenta sus trabajos', CT,
     [('        if _jobs:\n',
       '        if False:\n')]),
    ('XER-12 · la obra nace con el nombre viejo', QU,
     [('        cliente=cliente_hoy(c), cliente_id=str(c.get("ClientID", "")),      # v773',
       '        cliente=str(c.get("ClientName", "")), cliente_id=str(c.get("ClientID", "")),      # v773')]),
    ('⚠️ XER-12 · la obra de un archivado sale «No record»', CI,
     [('for f in C.list_clientes(grupo, incluir_inactivos=True)}\n',
       'for f in fichas}\n')]),
    ('XER-13 · las condiciones, seguidas en un renglón', PT,
     [('.replace("\\n", "<br/>")',
       '')]),
    ('⚠️ XER-01 · se enlaza con la factura de otro cliente', X,
     [('                if not es_la_misma(doc, _x):',
       '                if False:')]),
    ('⚠️ XER-01 · basta con que el total sea igual', X,
     [('    return bool(_norm(c.get("Name"))) and _norm(c.get("Name")) in {',
       '    return True or _norm(c.get("Name")) in {')]),
    ('XER-01 · basta con que el cliente sea el mismo', X,
     [('    if inv.get("Total") in (None, "") or abs(round(_num(inv.get("Total")), 2) - round(_num(doc.get("total")), 2)) > 0.005:',
       '    if False:')]),
    ('XER-01 · dos empresas en la misma organización, sin avisar', X,
     [('    if any(_norm(x.get("Group")) != _norm(grupo) and str(x.get("TenantID"',
       '    if False and any(_norm(x.get("Group")) != _norm(grupo) and str(x.get("TenantID"')]),
    ('⚠️ XER-03 · con otra organización, nada se puede mandar', X,
     [('    return "" if hoy and hoy != suya else xid',
       '    return xid')]),
    ('XER-03 · la factura no apunta a qué organización fue', IN,
     [('                if ct is not None:\n',
       '                if False:\n')]),
    ('XER-03 · la cuenta del banco de la otra', X,
     [('return {} if _suya and _hoy and _suya != _hoy else dict(v)',
       'return dict(v)')]),
    ('⚠️ XER-03 · la anulada en Xero, sin salida', XU,
     [('    _sueltas_section(grupo)\n\n',
       '\n')]),
    ('⚠️ XER-03 · se manda dos veces una que sigue viva', X,
     [('        if est and est not in _MUERTAS:\n',
       '        if False:\n')]),
    ('⚠️ XER-04 · el anticipo se ofrece mandar otra vez', X,
     [('if pagado + credito < _copex - _mov - 0.005:',
       'if pagado < _copex - _mov - 0.005:')]),
    ('⚠️ XER-04 · y se manda', X,
     [('inv.get("AmountPaid"), inv.get("AmountCredited"), inv.get("AmountDue")):',
       'inv.get("AmountPaid")):')]),
    ('XER-04 · se manda más de lo que allí se debe', X,
     [('    if debe is not None:\n',
       '    if False:\n')]),
    ('⚠️ XER-05 · anular no dice nada de Xero', IU,
     [('                if _ax:\n                    st.warning(_ax)',
       '                if False:\n                    st.warning(_ax)')]),
    ('XER-05 · ni al acabar', IN,
     [('res = (True, (res[1] + " " + _ax).strip()) if _ax else res',
       'res = res')]),
    ('⚠️ XER-05 · el cobro movido va dos veces al banco de Xero', IN,
     [('_en_x = {"xero": True} if str(f.get("XeroInvoiceID"',
       '_en_x = {} if str(f.get("XeroInvoiceID"')]),
    ('XER-05 · la anulada aquí y viva allí no se nombra', X,
     [('        if _anuladas:\n',
       '        if False:\n')]),
    ('⚠️ XER-08 · un cliente renombrado, dos contactos en Xero', X,
     [('            doc["contacto_id"] = _cont.get(doc.get("cliente_id"), "")',
       '            doc["contacto_id"] = ""')]),
    ('XER-08 · el nombre viejo de la factura', CO,
     [('"contacto": str(cli.get("Name", "") or f.get("ClientName", "")),',
       '"contacto": str(f.get("ClientName", "") or cli.get("Name", "")),')]),
    ('XER-08 · un enlace equivocado de antes se propaga', X,
     [('if str(c.get("ContactID", "") or "") and _norm(c.get("Name")) in {',
       'if str(c.get("ContactID", "") or "") or _norm(c.get("Name")) in {')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PT, [('Módulo HOJA: solo', 'Módulo HOJA (control): solo')])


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
