# -*- coding: utf-8 -*-
"""Bateria de roturas de v768 (informes de Codex del 21/12, 8ª de v761–v769: A16 sin leer la hoja no hay ID; D3 lo que
encuentra una fila y lo que la escribe, juntos bajo el cerrojo de la hoja, y los cobros con su marca; A17 los casos).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un ID inventado sin leer la hoja (pisa una ficha), un cobro sumado
dos veces, un parte revisado en la fila de al lado, una agrupación borrada que no era, dos facturas o dos cotizaciones con
el mismo número, dos certificaciones (dos facturas), la misma ausencia o el mismo día pagados dos veces, una cuenta de la
memoria perdida y dos «Settle» sumados.
⚠️ Trampa 55: las redes AST son las ÚNICAS que ven un generador que devuelve desde un `except`, una llamada sin su `try`
donde no hay prueba con hilos, una escritura por posición sin cerrojo en un módulo sin prueba (los manuales), una hoja
de `hojas.escribir` fuera de sus `cerrojos`, un cerrojo dentro de otro y un alta nueva con «already» fuera de la lista:
esas roturas existen para probarlas a ellas.
⚠️ Algunas tardan: el cerrojo no reentrante espera `CERROJO_S` (30 s) antes de `HojaOcupada`.
⚠️ Junto a cada rotura se dice lo que el arnés PARÓ (con `COPEX_RED`, la batería lanzada sola): la 1ª pasada dijo
«intentó escribir de verdad 1 vez» sin decir con cuál (era la del cálculo sin ID, que llegaba a `add_document`).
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
G = "verif_v768"
TOPE_S = 600
HO = "core/hojas.py"
CL = "core/clientes.py"
INV = "core/inventory.py"
FA = "core/invoices.py"
QU = "core/quotes.py"
CLM = "core/claims.py"
TR = "core/toolruns.py"
CA = "core/catalogo.py"
DL = "core/daily_log.py"
PJ = "core/projects.py"
CR = "core/credentials.py"
TA = "core/tareas.py"
PS = "core/prestart.py"
FC = "core/falsecar.py"
PR = "core/payroll.py"
RA = "core/rails.py"
FI = "core/finance.py"
CH = "core/chat_tools.py"
IU = "core/inventory_ui.py"
FU = "core/invoices_ui.py"
NU = "core/necesita_ui.py"
PU = "core/payroll_ui.py"
SP = "core/stage_progress.py"
AU = "core/ausencias.py"
TC = "core/timeclock.py"
RE = "core/resumen_envio.py"
AM = "core/agente_memoria.py"
MA = "core/manuals.py"
LB = "core/library.py"
UC = "core/ui_common.py"
HU = "core/home_ui.py"
TU = "core/timeclock_ui.py"
CU = "core/chat_ui.py"
AUI = "core/auth_ui.py"
_CJ = "  # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)"
_A16 = "                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe"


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
    # ── A16 · sin leer la hoja no hay ID ──
    ("⚠️ A16: `filas_para_id` con la lectura que falla da la lista vacía (el «0001» otra vez)", HO,
     [("        raise SinIDs(str(e)) from e\n    return valores.canonizar(recs, hoja) if hoja else recs",
       "        recs = []\n    return valores.canonizar(recs, hoja) if hoja else recs")]),
    ("A16: `valores_para_id` sin hoja da la lista vacía", HO,
     [('        raise SinIDs("no sheet")\n    try:\n        return w.get_all_values()',
       '        return []\n    try:\n        return w.get_all_values()')]),
    ("⚠️ A16: los clientes sin la columna del ID = «ninguno» (el CLI-0001 otra vez)", CL,
     [("        raise hojas.SinIDs(col) from None", "        return []")]),
    ("A16: el inventario sin la columna del ID = «ninguno»", INV,
     [("        raise hojas.SinIDs(col) from None", "        return []")]),
    ("A16: las facturas sin la columna del ID = «ninguno»", FA,
     [("        raise hojas.SinIDs(col) from None", "        return []")]),
    ("⚠️ A16: un cliente sin poder leer la hoja sigue con un ID inventado (pisa una ficha)", CL,
     [("        except hojas.SinIDs:" + _A16 + "\n            return False, hojas.aviso_sin_ids()\n"
       "        row = [cid, grupo, nombre,",
       "        except hojas.SinIDs:\n            cid = \"CLI-0001\"\n        row = [cid, grupo, nombre,")]),
    ("⚠️ A16: el cálculo sigue sin ID y sube el PDF a Drive (huérfano)", TR,
     [('        res["error"] = hojas.aviso_sin_ids()\n        return res\n\n    # 1) Archivar el PDF',
       '        res["error"] = hojas.aviso_sin_ids()\n        cid = ""\n\n    # 1) Archivar el PDF')]),
    ("A16 (red AST): un generador vuelve a dar su ID desde un `except` (se salta la reserva de v654)", QU,
     [('    from core import hojas\n    return hojas.siguiente_id_libre("COT-", mx_id, propia=SHEET)',
       '    from core import hojas\n    try:\n        return hojas.siguiente_id_libre("COT-", mx_id, propia=SHEET)\n'
       '    except Exception:\n        return "COT-%04d" % (mx_id + 1)')]),
    ("A16 (red AST): el catálogo llama a su generador sin el `try` (sin prueba con hilos)", CA,
     [("    try:\n        cid = _next_id()\n    except hojas.SinIDs:" + _A16 + "\n        return False, hojas.aviso_sin_ids()\n"
       "    try:\n        w.append_row([cid,",
       "    cid = _next_id()\n    try:\n        w.append_row([cid,")]),
    # ── D3 · el cerrojo y la reserva ──
    ("⚠️ D3: el cerrojo por OBJETO (dos objetos de la misma hoja no se esperan)", HO,
     [('    return (libro, hoja) if (libro or hoja) else ("objeto", id(w))', '    return ("objeto", id(w))')]),
    ("D3: el cerrojo no es reentrante (la misma pasada se queda esperándose)", HO,
     [("        lk = _CERROJOS.setdefault(clave, threading.RLock())",
       "        lk = _CERROJOS.setdefault(clave, threading.Lock())")]),
    ("D3: sin tope, una hoja ocupada se espera para siempre", HO,
     [("    if not lk.acquire(timeout=CERROJO_S):", "    if not lk.acquire():")]),
    ("⚠️ D3: `cerrojos` en el orden en que llegan (dos pasadas se abrazan)", HO,
     [("    _claves = sorted({_clave_cerrojo(w) for w in hojas_ if w is not None}, key=lambda c: tuple(str(x) for x in c))",
       "    _claves = list(dict.fromkeys(_clave_cerrojo(w) for w in hojas_ if w is not None))")]),
    ("⚠️ D3: `en_curso` no aparta nada (el doble envío pasa)", HO,
     [("        libre = k not in _EN_CURSO\n", "        libre = True\n")]),
    # ── D3 · con hilos ──
    ("⚠️ ACL05: revisar un parte sin el cerrojo (marca la fila de al lado)", DL,
     [("    with hojas.cerrojo(w):              " + _CJ + "\n        try:\n"
       "            recs = columnas.canonizar(w.get_all_records(numericise_ignore=[\"all\"]))\n"
       "        except Exception as e:\n            logger.warning(\"daily_log.marcar_revisado",
       "    if True:\n        try:\n"
       "            recs = columnas.canonizar(w.get_all_records(numericise_ignore=[\"all\"]))\n"
       "        except Exception as e:\n            logger.warning(\"daily_log.marcar_revisado")]),
    ("⚠️ ACL05: retirar un parte sin el cerrojo", DL,
     [("    with hojas.cerrojo(w):              " + _CJ + "\n        try:\n            recs = columnas.canonizar(\n"
       "                w.get_all_records(numericise_ignore=[\"all\"]))\n        except Exception as e:\n"
       "            logger.warning(\"daily_log.borrar(",
       "    if True:\n        try:\n            recs = columnas.canonizar(\n"
       "                w.get_all_records(numericise_ignore=[\"all\"]))\n        except Exception as e:\n"
       "            logger.warning(\"daily_log.borrar(")]),
    ("⚠️ AGL05: la agrupación se borra por la fila encontrada FUERA del cerrojo", PJ,
     [('    with hojas.cerrojo(gws):\n        row = _find_row(gws, "ID", gid)\n        if row is None:\n'
       '            return False, t("Grouping not found.")\n        gws.delete_rows(row)',
       '    with hojas.cerrojo(gws):\n        gws.delete_rows(row)')]),
    ("AGL05: borrar la agrupación sin el cerrojo", PJ,
     [('    with hojas.cerrojo(gws):\n        row = _find_row(gws, "ID", gid)',
       '    if True:\n        row = _find_row(gws, "ID", gid)')]),
    ("⚠️ ABL03: el cobro repetido con la misma marca se suma otra vez", FA,
     [('        if _marca and any(isinstance(c, dict) and str(c.get("marca", "")) == _marca for c in cobros):',
       '        if False:')]),
    ("⚠️ ABL04: dos cobros a la vez sin el cerrojo (el segundo pisa al primero)", FA,
     [('    _marca = str(marca or "").strip()\n    with hojas.cerrojo(w):',
       '    _marca = str(marca or "").strip()\n    if True:')]),
    ("quitar un cobro: el reintento quita OTRO", FA,
     [('        if indice is not None and any(isinstance(c, dict) and c.get("origen") == QUITADO',
       '        if False and any(isinstance(c, dict) and c.get("origen") == QUITADO')]),
    ("quitar un cobro: el último ya no es el que se vio y se quita igual", FA,
     [("        if indice is not None and i != indice:", "        if False:")]),
    ("⚠️ quitar un cobro con lo cobrado de la CACHÉ", FA,
     [('        if estado_cobro(f) == "anulada":\n            return False, t("A voided invoice has no payments to remove.")',
       '        f = get_factura(fid)\n        if estado_cobro(f) == "anulada":\n'
       '            return False, t("A voided invoice has no payments to remove.")')]),
    ("⚠️ D3: los avisos de credenciales se sellan por la fila de cuando se leyó", CR,
     [('                _filas = [i + 2 for i, _r in enumerate(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])))\n'
       '                          if str(_r.get("ID", "")) in _ids]',
       '                _filas = [i + 2 for i, _r in enumerate(recs) if str(_r.get("ID", "")) in _ids]')]),
    ("⚠️ AAL05: la misma tarea dos veces a la vez (sin el cerrojo)", TA,
     [("        with hojas.cerrojo(w):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas "
       "(`hojas.cerrojo`)\n            recs = _frescos(w)\n            if any(str(r.get(\"ProjectID\", \"\")) == str(pid)",
       "        if True:\n            recs = _frescos(w)\n            if any(str(r.get(\"ProjectID\", \"\")) == str(pid)")]),
    ("⚠️ el mismo cliente dos veces a la vez: sin la comprobación FRESCA bajo el cerrojo", CL,
     [('            if any(str(r.get("Group", "")) == str(grupo) and _norm(r.get("Name")) == _norm(nombre)\n'
       '                   for r in hojas.filas_para_id(w, CLIENTES_SHEET)):',
       '            if False:')]),
    ("dos variaciones a la vez sin el cerrojo (las dos con el 1)", CLM,
     [("    with hojas.cerrojo(w):\n        try:\n            n = _siguiente(VARIACIONES, V_HEADERS, pid)",
       "    if True:\n        try:\n            n = _siguiente(VARIACIONES, V_HEADERS, pid)")]),
    ("⚠️ dos certificaciones a la vez sin el cerrojo (dos facturas)", CLM,
     [("    with hojas.cerrojo(w):\n        _leer_fresco()                              # v710 · lo que se factura",
       "    if True:\n        _leer_fresco()                              # v710 · lo que se factura")]),
    ("la liberación lee lo retenido FUERA del cerrojo", CLM,
     [("    with hojas.cerrojo(w):\n        _leer_fresco()                              # v710 · lo retenido, con la hoja de AHORA",
       "    _leer_fresco()                              # v710 · lo retenido, con la hoja de AHORA\n    with hojas.cerrojo(w):")]),
    ("⚠️ Pre-Start: el doble envío no espera (`en_curso` sin mirar)", PS,
     [('        if not _libre:\n            res["error"] = t("This Pre-Start is being recorded right now',
       '        if False:\n            res["error"] = t("This Pre-Start is being recorded right now')]),
    ("⚠️ Pre-Start: sin la comprobación contra la hoja FRESCA (dos actas del mismo día)", PS,
     [('        if _pid0 and not data.get("forzar"):\n            _ya = [r for r in _fr if',
       '        if False:\n            _ya = [r for r in _fr if')]),
    ("false car: el doble envío no espera", FC,
     [('        if not _libre:\n            res["error"] = t("This checklist is being recorded right now',
       '        if False:\n            res["error"] = t("This checklist is being recorded right now')]),
    ("false car: sin la comprobación contra la hoja fresca (dos del mismo día)", FC,
     [('        if any(str(r.get("ProjectID", "")).strip() == pid and _parse_date(r.get("Date")) == dia\n'
       '               for r in recs):', '        if False:')]),
    ("⚠️ «Settle»: lo que se vio no se compara (suma sobre lo ya saldado)", PR,
     [("            if abs(horas_en_colillas(n) - _num(en_colilla)) > 0.005:", "            if False:")]),
    ("⚠️ «Settle»: dos a la vez sin el cerrojo", PR,
     [("    with hojas.cerrojo(w):\n        if en_colilla is not None:", "    if True:\n        if en_colilla is not None:")]),
    ("Payroll «Generate»: lo que ya hay, de la caché (sin `_invalidate` bajo el cerrojo)", PR,
     [("    with hojas.cerrojo(w):\n        _invalidate()\n        existentes = {",
       "    with hojas.cerrojo(w):\n        existentes = {")]),
    ("⚠️ la misma ausencia dos veces a la vez (sin el cerrojo)", AU,
     [('    with hojas.cerrojo(w):\n        try:\n'
       '            _fr = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)',
       '    if True:\n        try:\n'
       '            _fr = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)')]),
    ("ausencias: el solape solo contra la caché (sin la hoja fresca)", AU,
     [("        _sol = msg_solape(grupo, usuario, desde, hasta, recs=_fr)\n        if _sol:\n            return False, _sol\n",
       "")]),
    ("⚠️ el mismo día añadido dos veces por la oficina (sin el cerrojo)", TC,
     [("    with hojas.cerrojo(ws):\n        try:\n"
       "            registros = columnas.canonizar(ws.get_all_records(numericise_ignore=['all']))",
       "    if True:\n        try:\n"
       "            registros = columnas.canonizar(ws.get_all_records(numericise_ignore=['all']))")]),
    ("⚠️ el Orden de una actividad, de la caché (dos con el mismo)", PJ,
     [('        orden = int(max([_num(a.get("Order")) for a in _fr if str(a.get("ProjectID", "")) == str(pid)],\n'
       '                        default=0) + 1)',
       '        orden = int(max([_num(a.get("Order")) for a in list_activities(pid)], default=0) + 1)')]),
    ("⚠️ dos actividades a la vez sin el cerrojo", PJ,
     [("    with hojas.cerrojo(aws):\n        try:\n            _fr = valores.canonizar",
       "    if True:\n        try:\n            _fr = valores.canonizar")]),
    ("dos revisiones a la vez sin el cerrojo (dos «B»)", PJ,
     [("        with hojas.cerrojo(dws):\n            _filas = [r for r in _documentos_frescos(dws)",
       "        if True:\n            _filas = [r for r in _documentos_frescos(dws)")]),
    ("«Every morning too» dos veces sin el cerrojo (dos filas, dos correos)", RE,
     [("        with hojas.cerrojo(w):\n            # ⚠️ FRESCO: para decidir DÓNDE escribir, nunca la caché (v323)",
       "        if True:\n            # ⚠️ FRESCO: para decidir DÓNDE escribir, nunca la caché (v323)")]),
    ("⚠️ la memoria del agente sin el cerrojo (se pierde una cuenta)", AM,
     [("    with hojas.cerrojo(w):\n        try:\n            from core import columnas\n",
       "    if True:\n        try:\n            from core import columnas\n")]),
    ("⚠️ dos facturas a la vez con el mismo NÚMERO (sin el cerrojo)", FA,
     [("    with hojas.cerrojo(w):\n        try:\n            _ya = _con_marca(",
       "    if True:\n        try:\n            _ya = _con_marca(")]),
    ("⚠️ dos cotizaciones a la vez con el mismo número (sin el cerrojo)", QU,
     [("    with hojas.cerrojo(w):\n        try:\n            mx_id, mx_num = _ids_frescos()\n",
       "    if True:\n        try:\n            mx_id, mx_num = _ids_frescos()\n")]),
    ("la versión nueva se calcula FUERA del cerrojo (dos «v2»)", QU,
     [("            if version is None:\n                version = _version_siguiente(grupo, numero)\n", ""),
      ("                      version=None,\n",
       "                      version=_version_siguiente(c.get(\"Group\"), c.get(\"Number\")),\n")]),
    # ── A17 ──
    ("⚠️ AHL05: el motivo de una baja de ANTES de reactivar", INV,
     [('    _b = [m for m in _m[_ult + 1:] if str(m.get("Type", "")) == "written off"]',
       '    _b = [m for m in _m if str(m.get("Type", "")) == "written off"]')]),
    ("AHL05: reintentar la baja sin motivo no lo apunta", INV,
     [('        if not motivo_baja(grupo or str(a.get("Group", "")), aid):\n'
       '            return anotar_motivo_baja(aid, grupo, motivo, creado_por)\n', "")]),
    ("AHL05: el motivo se apunta dos veces", INV,
     [('        if _motivo_de(_fr):\n            return False, t("This write-off already has its reason.")',
       '        if False:\n            return False, t("This write-off already has its reason.")')]),
    ("⚠️ AHL02: las etiquetas solo de los movidos en el reintento", IU,
     [("                _todos = sorted(set(_prev.pop(_quitar, [])) | set(_movidos))",
       "                _todos = sorted(set(_movidos))")]),
    ("AHL02: el corte no se recuerda", IU,
     [("                _prev[_quitar] = sorted(set(_prev.get(_quitar, [])) | (set(_movidos) - _siguen))",
       "                pass")]),
    ("⚠️ ADL05: Finance por el NOMBRE de la factura (el renombrado, partido en dos)", FI,
     [("        k, nom = _clave(f)", '        k = nom = str(f.get("ClientName", "") or "").strip()')]),
    ("ADL05: el asistente por el nombre", CH,
     [("        _k, _n = _clave(f)", '        _k = _n = str(f.get("ClientName", "") or "").strip()')]),
    ("ADL05: sin el nombre de HOY de la ficha", CL,
     [('            return "id:" + cid, por_id.get(cid) or nom', '            return "id:" + cid, nom')]),
    ("ADL05: una factura sin ID se une a una ficha aunque haya DOS con ese nombre", CL,
     [("        if not cid and nom and len(por_nombre.get(_norm(nom)) or []) == 1:",
       "        if not cid and nom and len(por_nombre.get(_norm(nom)) or []) >= 1:")]),
    ("la categoría: sin la comprobación fresca (dos iguales)", INV,
     [('        if any(str(r.get("Group", "")) == str(grupo)\n'
       '               and " ".join(str(r.get("Name", "")).split()).casefold() == nombre.casefold() for r in _fr):',
       "        if False:")]),
    ("el riel: sin la comprobación fresca", RA,
     [('        if any(_norm(r.get("Reference", "")) == _norm(referencia) for r in _fr):', "        if False:")]),
    # ── la pantalla ──
    ("⚠️ ABL03: el formulario cambia la marca aunque el cobro falle (el reintento suma dos veces)", FU,
     [("                    if ok:\n                        st.session_state.pop(_mk, None)\n                        st.rerun()",
       "                    st.session_state.pop(_mk, None)\n                    if ok:\n                        st.rerun()")]),
    ("la bandeja del Home cobra sin marca", NU,
     [('        return I.registrar_cobro(acc["id"], acc["monto"], acc["fecha"], marca=acc.get("marca", ""))',
       '        return I.registrar_cobro(acc["id"], acc["monto"], acc["fecha"])')]),
    ("quitar un cobro sin decir cuál se confirmó", FU,
     [("        _ok, _msg = I.quitar_ultimo_cobro(_qf, quien=_creado_por(), indice=_qi)",
       "        _ok, _msg = I.quitar_ultimo_cobro(_qf, quien=_creado_por())")]),
    ("«Settle» sin decir lo que se vio", PU,
     [('                                         en_colilla=_acc.get("en"))', "                                         en_colilla=None)")]),
    # ── las redes AST de D3 (trampa 55: sin prueba con hilos detrás) ──
    ("D3 (red AST): una escritura por posición sin el cerrojo en un módulo con borrados (los manuales)", MA,
     [("    with hojas.cerrojo(w):              " + _CJ + "\n        try:\n"
       "            recs = columnas.canonizar(w.get_all_records(numericise_ignore=[\"all\"]))\n"
       "        except Exception:\n            return False",
       "    if True:\n        try:\n"
       "            recs = columnas.canonizar(w.get_all_records(numericise_ignore=[\"all\"]))\n"
       "        except Exception:\n            return False")]),
    ("D3 (red AST): `hojas.escribir` con una hoja fuera de sus `cerrojos`", SP,
     [("        return False, _e_act or _e_prj\n"
       "    # v768 · D3: las tres hojas, leídas FRESCAS y escritas bajo sus cerrojos (`hojas.cerrojos`):\n"
       "    # nada de la app mueve sus filas en medio.\n    with hojas.cerrojos(w, aws, pws):",
       "        return False, _e_act or _e_prj\n"
       "    # v768 · D3: las tres hojas, leídas FRESCAS y escritas bajo sus cerrojos (`hojas.cerrojos`):\n"
       "    # nada de la app mueve sus filas en medio.\n    with hojas.cerrojos(w, aws):")]),
    ("D3 (red AST): una función con cerrojo llamada DENTRO de otro", FA,
     [('            w.append_row(row, value_input_option="RAW")\n        except Exception as e:                  # v770',
       '            w.append_row(row, value_input_option="RAW")\n            registrar_cobro(fid, 0)\n'
       '        except Exception as e:                  # v770')]),
    ("D3 (red AST): un alta nueva que comprueba «ya está», fuera de la lista y sin guarda", LB,
     [('        return False, "%s %s" % (t("Invalid type:"), tipo)\n',
       '        return False, "%s %s" % (t("Invalid type:"), tipo)\n    if titulo == "__nunca__":\n'
       '        return False, t("That item already exists.")\n')]),
    # ── D3 · una hoja OCUPADA en pantalla (`ui_common.avisa_si_ocupada`) ──
    ("⚠️ D3: la red de pantalla no atrapa `HojaOcupada` (sale la traza roja)", UC,
     [("        except hojas.HojaOcupada as e:\n", "        except ZeroDivisionError as e:\n")]),
    ("D3: la red de pantalla se traga CUALQUIER error (un fallo de verdad, escondido)", UC,
     [("        except hojas.HojaOcupada as e:\n", "        except Exception as e:\n")]),
    ("D3: la red de pantalla sin el aviso (se corta en silencio)", UC,
     [("            st.warning(str(e))\n            return None\n", "            return None\n")]),
    ("D3: la red sin `functools.wraps` (un diálogo cambia de identidad entre pasadas)", UC,
     [("    @functools.wraps(fn)\n    def envuelta(*a, **k):\n", "    def envuelta(*a, **k):\n")]),
    ("⚠️ D3: las secciones sin la red (`render_admin_content`)", HU,
     [("@_ui.avisa_si_ocupada\ndef render_admin_content(key, grupo):\n", "def render_admin_content(key, grupo):\n")]),
    ("D3: el fichaje del menú lateral sin la red", TU,
     [("@ui.avisa_si_ocupada                    # v768 · D3: fichar con la hoja ocupada → el aviso, no una traza\n"
       "def render_sidebar_chrono():\n", "def render_sidebar_chrono():\n")]),
    ("D3: el diálogo del false car sin la red", TU,
     [("@ui.avisa_si_ocupada                    # v768 · D3: `HojaOcupada` → el aviso\n"
       "def _dialogo_falsecar(obra: str, toca: str):\n", "def _dialogo_falsecar(obra: str, toca: str):\n")]),
    ("D3: el asistente (su Confirm) sin la red", CU,
     [("@_ui.avisa_si_ocupada                   # v768 · D3: un Confirm con la hoja ocupada → el aviso, no una traza\n"
       "def conversacion(rol, grupo) -> None:\n", "def conversacion(rol, grupo) -> None:\n")]),
    ("D3: la entrada sin la red", AUI,
     [("@ui.avisa_si_ocupada                    # v768 · D3: entrar con `Login` ocupada → el aviso (y sin sesión: False)\n"
       "def render_login() -> bool:\n", "def render_login() -> bool:\n")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           HO, [("def en_curso(w, clave):", "def en_curso(w, clave):  # control")])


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
