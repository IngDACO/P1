# -*- coding: utf-8 -*-
"""Batería de roturas de v733 («Needs you today» se RESUELVE en el Home: cada fila despliega sus casos con la acción de
su pantalla, diferida y con la empresa mirada otra vez; D1 —el near miss sale al resolver su alarma—; la nueva fecha
de un pedido; la credencial con su ID; la raya de la fila, solo en la fila).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v733"
TOPE_S = 600
NU = "core/necesita_ui.py"
OU = "core/operaciones_ui.py"
OR = "core/orders.py"
PS = "core/prestart.py"
AD = "core/admin_digest.py"
CR = "core/credentials.py"

ROTURAS = [
    # ── lo que hace cada botón: la función de su pantalla ──
    ("la nota de la alarma no llega a `resolve_alert`", NU,
     [('return AL.resolve_alert(acc["id"], yo, gestor=True, nota=acc.get("nota", ""))',
       'return AL.resolve_alert(acc["id"], yo, gestor=True)')]),
    ("⚠️ trampa 55: la empresa no se mira al hacerlo", NU,
     [('    if not es_del_grupo(acc, grupo):\n', '    if False:\n')]),
    ("una alarma de otra empresa vale si su ID está entre las visibles", NU,
     [('str(r.get("Group", "") or g) == g for r in AL._alarmas_visibles())', 'True for r in AL._alarmas_visibles())')]),
    ("los pedidos, sin mirar la empresa", NU,
     [('return any(str(r.get("ID", "")) == _id for r in O.list_group(grupo))', 'return True')]),
    ("la fecha de fin, sin mirar la empresa", NU,
     [('return any(str(p.get("ID", "")) == _id for p in P.list_projects(grupo))', 'return True')]),
    ("el cobro, sin mirar la empresa", NU,
     [('return any(str(f.get("ID", "")) == _id for f in I.list_facturas(grupo))', 'return True')]),
    ("los trabajos, sin mirar la empresa", NU,
     [('return any(str(j.get("ID", "")) == _id for j in J.list_jobs(grupo))', 'return True')]),
    ("la credencial, sin mirar la empresa", NU,
     [('return any(str(r.get("ID", "")) == _id for r in C.list_group(grupo))', 'return True')]),
    ("⚠️ la tarjeta nueva no sube y la fecha se guarda igual", NU,
     [('        if not did:\n', '        if False:\n')]),
    ("la fecha de fin nueva, sin decírselo a la cuadrilla", NU,
     [('    if _us:\n        try:\n', '    if False:\n        try:\n')]),
    ("«Close and invoice» cierra y no abre la factura", NU,
     [('        _ir_a_facturar(acc["id"], grupo)\n', '        pass\n')]),
    ("«Close and invoice» pide solo cerrar", NU,
     [('_pedir(a="cerrar_facturar", id=jid)', '_pedir(a="cerrar_job", id=jid)')]),
    ("WhatsApp sin obra: la tarjeta sin el selector (solo se podría descartar)", NU,
     [('WAU.tarjeta(c, grupo, k, obras=None if c.get("ProjectID") else WAU._obras(grupo))',
       'WAU.tarjeta(c, grupo, k)')]),
    ("Renew busca la credencial por el usuario, no por su ID", NU,
     [('_pedir(a="renovar", id=str(c.get("id", "")),', '_pedir(a="renovar", id=str(c.get("usuario", "")),')]),
    ("la credencial sin fecha nueva, sin el aviso", NU,
     [('            if nf is None:\n                flash.error(t("Set the new expiry date."))\n                st.rerun()\n',
       '')]),
    ("los partes, en nombre de la obra y no de la oficina", NU,
     [('DLU._propuestas(r, c["id"], grupo, _yo(), k, oficina=True)', 'DLU._propuestas(r, c["id"], grupo, _yo(), k, oficina=False)')]),
    ("asignar, sin los certificados que pide la obra", NU,
     [('_req = [y.strip() for y in str(prj.get("RequiredCerts", "")).split(";") if y.strip()]', '_req = []')]),
    ("programar, sin la cuadrilla que ya tiene", NU,
     [('default=[u for u in J.cuadrilla(c) if u in staff]', 'default=[]')]),
    ("la fecha de fin no propone la proyectada", NU,
     [('    _def = _prev if (hasattr(_prev, "strftime") and _prev > _hoy) else None', '    _def = None')]),
    ("«Plan it» también con gente en la obra", NU,
     [('    if not _hoy and _rol() == "administrator":', '    if _rol() == "administrator":')]),
    ("«Revert» siempre ofrecido (también cuando no vale)", NU,
     [('    if not _no_r:\n', '    if True:\n')]),
    ("⚠️ «Resolve» apagado hasta que haya nota (dos clics)", NU,
     [('    if y.button(t("Resolve"), key=f"{k}_ok", width="stretch", type="primary",\n',
       '    if y.button(t("Resolve"), key=f"{k}_ok", width="stretch", type="primary", disabled=not nota,\n')]),
    ("«Resolve its alarm» no abre la fila de las alarmas", NU,
     [('        st.session_state[ABIERTA] = "alarmas"\n', '        st.session_state[ABIERTA] = None\n')]),
    # ── trampas 37 / 41 / 46 ──
    # v744 · re-anclada: B7 PREGUNTA antes de rechazar y la llamada vive bajo «Yes, reject». La misma rotura
    ("⚠️ trampa 37: un panel escribe directamente", NU,
     [('        _pedir(a="ausencia", id=_aid, aprobar=False, nota=nota)',
       '        AUI.decidir(grupo, _aid, False, _yo(), nota)')]),
    ("la acción pendiente, después de leer las filas", NU,
     [('    _hacer_pendiente(grupo)\n    items, limpio, sin_ver = OU.revisar(grupo, filas, d)\n',
       '    items, limpio, sin_ver = OU.revisar(grupo, filas, d)\n    _hacer_pendiente(grupo)\n')]),
    ("trampa 41: el aviso sin `st.rerun()` detrás", NU,
     [('    (flash.exito if ok else flash.error)(str(msg or "") or t("Done."))\n    st.rerun()\n',
       '    (flash.exito if ok else flash.error)(str(msg or "") or t("Done."))\n')]),
    ("trampa 46: el cobro se envía con Enter", NU,
     [('    with st.form(f"{k}_form", enter_to_submit=False, border=False):\n        a, b = st.columns(2)\n',
       '    with st.form(f"{k}_form", border=False):\n        a, b = st.columns(2)\n')]),
    # ── el cuadro: una abierta, de uno en uno, el enlace ──
    ("los partes, todos a la vez (sin «1 of 3»)", NU,
     [('DE_UNO_EN_UNO = ("partes", "whatsapp", "preguntas")', 'DE_UNO_EN_UNO = ("whatsapp", "preguntas")')]),
    ("con UN caso, el enlace es el de toda la fila", NU,
     [('            _txt_ir, _ir = _uno, _irs[0]', '            _txt_ir, _ir = _varios, x["ir"]')]),
    ("la fila abierta desaparece sin «Show all»", NU,
     [('    if abierta and abierta not in {x["slug"] for x in vis}:\n', '    if False:\n')]),
    # ── el estilo ──
    ("la raya de la fila, fuera de la fila", NU,
     [('[class*="st-key-opsn_fila_"] [data-testid="stHorizontalBlock"]{{border-bottom:1px solid {T.PISTA};padding:2px 0}}',
       '[class*="st-key-opsn_fila_"] [data-testid="stHorizontalBlock"]{{padding:2px 0}}')]),
    ("el verbo sin sus 118 px", NU,
     [('[class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{{flex:0 0 118px!important}}\n', '')]),
    ("un tamaño de letra suelto", NU,
     [('.opsn-pag{{text-align:center;font-size:{T.FS_MD}px;', '.opsn-pag{{text-align:center;font-size:13px;')]),
    ("⚠️ la raya otra vez en TODO bloque del cuadro (bajo cada campo del panel)", OU,
     [('.st-key-ops_necesita [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap!important;gap:.5rem!important}}',
       '.st-key-ops_necesita [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap!important;gap:.5rem!important;'
       'border-bottom:1px solid {T.PISTA}}}')]),
    # ── las filas (operaciones_ui) ──
    ("⚠️ la frase de las alarmas vuelve a contar OBRAS («1 field alarm open» con 2)", OU,
     [('cuenta=sum(int(a.get("n") or 0) for a in d.get("alarmas", [])) or None)', 'cuenta=None)')]),
    ("al desplegar, también las alarmas resueltas", OU,
     [('and str(r.get("Status", "")) == "abierta" and AL.es_alarma(r)', 'and AL.es_alarma(r)')]),
    ("al desplegar, también las de otra empresa", OU,
     [('\n                       and str(r.get("Group", "") or grupo) == str(grupo)),', '),')]),
    ("el Home no le pasa el tablero de hoy", OU,
     [('        _necesita(grupo, filas, d, eq)', '        _necesita(grupo, filas, d)')]),
    # ── la nueva fecha del pedido ──
    ("la fecha nueva, también en el pasado", OR,
     [('    if f < clock.today(r.get("Group")):\n', '    if False:\n')]),
    ("la fecha nueva, también en una orden recibida", OR,
     [('    if str(r.get("Status", "")) != PENDIENTE:\n        return False, t("That order is no longer pending.")\n    if f < ',
       '    if False:\n        return False, t("That order is no longer pending.")\n    if f < ')]),
    ("la nota sin la fecha de antes", OR,
     [(' + (" (was " + antes.strftime("%d/%m/%Y") + ")" if antes else "")', '')]),
    ("la nota pisa lo que había", OR,
     [('    nota = " · ".join(x for x in (str(r.get("Note", "") or "").strip(), _l) if x)', '    nota = _l')]),
    # ── D1: el near miss y SU alarma ──
    ("la alarma de OTRO autor vale", PS,
     [('                        and str(a.get("CreatedBy", "")).strip().lower() == autor\n', '')]),
    ("una alarma ANTERIOR al Pre-Start vale", PS,
     [('and str(a.get("Date", ""))[:16] >= desde)', 'and True)')]),
    ("una alarma sirve a dos near miss", PS,
     [('            usadas.add(str(cands[0].get("ID", "")))\n', '')]),
    ("lo añadido por `ampliar` la deja sin encontrar", PS,
     [('_llano(a.get("Message")).startswith(msg)', '_llano(a.get("Message")) == msg')]),
    ("`submit` con el texto suelto (no la constante con que se busca)", PS,
     [('            msg = MSG_NEAR_MISS               #', '            msg = "Near Miss/Hazard reported in the Pre-Start"               #')]),
    ("⚠️ D1 deshecho: con su alarma resuelta sigue contando", AD,
     [('        if _al and str(_al.get("Status", "")) != "abierta":\n            continue\n', '')]),
    ("las alarmas se leen SIEMPRE (también sin ningún near miss)", AD,
     [('    if _cand:\n        try:\n            _suyas', '    if True:\n        try:\n            _suyas')]),
    ("el near miss sin el ID de su alarma", AD,
     [('                     "alarma": str((_al or {}).get("ID", ""))})', '                     "alarma": ""})')]),
    ("`expiring` sin el ID de la credencial", CR,
     # v756 · re-anclada: detrás va su nivel (`"nivel"`, #16); la misma rotura
     [('"estado": status(r.get("ExpiryDate")), "id": str(r.get("ID", "")),', '"estado": status(r.get("ExpiryDate")),')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", NU,
           [("def _txt(x) -> str:\n", "# (control) comentario inocuo\ndef _txt(x) -> str:\n")])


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
