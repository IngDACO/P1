# -*- coding: utf-8 -*-
"""Batería de roturas de v769 (1ª de la auditoría del 22/12/2026: el libro de cada empresa, y «no se pudo leer» no es
«no hay»). ⚠️ Verde de BASE primero (v459). Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: lo de una empresa en el libro de otra, la empresa entera en el maestro,
la nómina dos veces o sin las vacaciones, la semana del tablero borrada, «All clear» sin haber mirado, los chats de
WhatsApp vueltos a su semilla, las carpetas de obras vivas borradas de Drive, una fila duplicada tras un 503.
⚠️ Trampa 55: el libro se resuelve en UN sitio (`sheet_id_para`) y va en la clave de TRES cachés (`_hoja_del_libro`,
`_cached_ws`, `_lote_leido`): cada una tiene su rotura.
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
G = "verif_v769"
TOPE_S = 900
TC, HO, FL, AU = "core/timeclock.py", "core/hojas.py", "core/fallos.py", "core/auth.py"
PR, RO, RU, AS = "core/payroll.py", "core/roster.py", "core/roster_ui.py", "core/ausencias.py"
OU, NU, HU, AP = "core/operaciones_ui.py", "core/necesita_ui.py", "core/home_ui.py", "app.py"
WA, WP, MA, CU, CM = "core/whatsapp.py", "whatsapp_puente.py", "core/manuals.py", "core/chat_ui.py", "core/chat_memoria.py"
PJ, AL, TE, PU, AX = "core/projects.py", "core/alerts.py", "core/tenant.py", "core/projects_ui.py", "core/auth_ui.py"
_PASA = "    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»\n        raise\n"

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
    ('⚠️ ACC-01 · la hoja se guarda sin el libro en la clave', TC,
     [('    return _hoja_del_libro(sheet_id_para(title, grupo), title, tuple(headers))\n',
       '    return _hoja_del_libro("", title, tuple(headers))\n'),
      ('    _sid = sheet_id\n    # v465',
       '    _sid = sheet_id or sheet_id_para(title)\n    # v465')]),
    ('⚠️ ACC-01 · el fichaje, igual', TC,
     [('        return _cached_ws(sheet_id_para("Sheet1")), None\n',
       '        return _cached_ws(""), None\n'),
      ('    ws = _abrir(sheet_id).sheet1\n',
       '    ws = _abrir(sheet_id or sheet_id_para("Sheet1")).sheet1\n')]),
    ('⚠️ ACC-01 · el lote se guarda sin el libro en la clave', HO,
     [('        out = _lote_leido(sheet_id)\n',
       '        _FALLO_LOTE["_libro"] = sheet_id\n        out = _lote_leido("")\n'),
      ('    lib = _libro(sheet_id)\n    if lib is None:\n        return {}\n    _reales = _reales_del_lote(sheet_id)\n',
       '    sheet_id = _FALLO_LOTE["_libro"]\n    lib = _libro(sheet_id)\n    if lib is None:\n        return {}\n    _reales = _reales_del_lote(sheet_id)\n')]),
    ('⚠️ ACC-02 · sin poder leer «Groups», al maestro', TC,
     [('    return auth.libro_del_grupo(g) or maestro\n',
       '    try:\n        return auth.libro_del_grupo(g) or maestro\n    except Exception:\n        return maestro\n')]),
    ('⚠️ ACC-02 · «Groups» sin leer = «no hay empresas»', AU,
     [('        if not _GRUPOS_BUENOS:\n            raise\n',
       '        if not _GRUPOS_BUENOS:\n            return []\n')]),
    ('ACC-02 · no se recuerda lo último leído bien', AU,
     [('    _GRUPOS_BUENOS[:] = [dict(r) for r in recs]\n',
       '')]),
    ('⚠️ ACC-02 · tras cambiar de libro, lo de antes sigue valiendo', AU,
     [('    _GRUPOS_BUENOS.clear()              # v769',
       '    pass              # v769')]),
    ('⚠️ DAT-03 · la hoja suelta que falla vuelve a ser []', HO,
     [('        raise LecturaFallida(texto_lectura()) from e\n',
       '        return []\n')]),
    ('⚠️ DAT-03 · sin cabeceras, None sin mirar si existe', HO,
     [('            if w is None:\n                return None\n            return _a_registros(w.get_all_values(), titulo)\n',
       '            return None\n')]),
    ('DAT-03 · se insiste en cada hoja con Google caído', HO,
     [('SUELTA_SIN_INSISTIR_S = 5\n',
       'SUELTA_SIN_INSISTIR_S = 0\n')]),
    ('DAT-03 · quien acaba de escribir hereda el fallo de hace un momento', HO,
     [('        d.pop(sheet_id[0], None) if sheet_id else d.clear()\n',
       '        pass\n')]),
    ('DAT-03 · se crea la pestaña sin haber podido volver a mirar', TC,
     [('            logger.warning("get_sheet: no se pudo refrescar el indice: %s", e)\n            raise\n',
       '            logger.warning("get_sheet: no se pudo refrescar el indice: %s", e)\n')]),
    ('DAT-03 · la red: una función cacheada vuelve a tragarse la lectura', PJ,
     [('    try:\n        libros = _auth.grupos_por_libro()\n    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»\n        raise\n    except Exception as e:\n        logger.warning("projects: no se pudieron listar los libros: %s", e)\n        return _records(title)\n',
       '    try:\n        libros = _auth.grupos_por_libro()\n    except Exception as e:\n        logger.warning("projects: no se pudieron listar los libros: %s", e)\n        return _records(title)\n')]),
    ('DAT-03 · la red: una que decide (el PDF de la factura sin ABN)', 'core/invoice_pdf.py',
     [('except LecturaFallida:',
       'except ZeroDivisionError:')]),
    ('⚠️ DAT-05 · un 503 al añadir se repite', TC,
     [('                        if cod >= 500 and not _se_puede_repetir(_m, _ep):\n',
       '                        if False:\n')]),
    ('DAT-05 · escribir en su sitio deja de repetirse', TC,
     [(' or m == "PUT" or "/values:batchUpdate" in e',
       ' or "/values:batchUpdate" in e')]),
    ('DAT-05 · un 429 deja de repetirse al añadir', TC,
     [('                        if cod >= 500 and not _se_puede_repetir(_m, _ep):\n',
       '                        if not _se_puede_repetir(_m, _ep):\n')]),
    ('DAT-08 · el cliente sin tiempo límite', TC,
     [('    client.http_client.set_timeout(TIEMPO_HTTP)\n',
       '')]),
    ('⚠️ GAS-03 · la nómina sin las vacaciones de quien no se pudo leer', PR,
     [('    aus = AU.horas_pagadas_dia(grupo, d0, d1) or {}\n',
       '    try:\n        aus = AU.horas_pagadas_dia(grupo, d0, d1) or {}\n    except Exception:\n        aus = {}\n')]),
    ('GAS-03 · «Generate» lanza en vez de decirlo', PR,
     [('@si_no_se_lee(lambda x: {"error": x})',
       '@(lambda f: f)')]),
    ('⚠️ HOR-04 · se parte de una semana vacía y no de la de la hoja', RO,
     [('_compact(cambia(_celdas if isinstance(_celdas, dict) else {}))',
       '_compact(cambia({}))')]),
    ('⚠️ HOR-04 · guardar unos días escribe la semana entera', RO,
     [('    if solo is None:\n        return cambiar_persona',
       '    if True:\n        return cambiar_persona')]),
    ('HOR-04 · mover días desde el asistente pisa lo demás', RO,
     [('guardar_persona(grupo, lunes, usuario, celdas, solo=_suyos)',
       'guardar_persona(grupo, lunes, usuario, celdas)')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ('HOR-04 · la celda del Panel, igual', RU,
     [('sem, solo=list(dias_destino or []),',
       'sem, solo=None,')]),
    ('HOR-04 · los choques con el tablero sin leer: «no tiene obras»', AS,
     [('            sem = R.get_semana(grupo, lunes)\n        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»\n            raise\n',
       '            sem = R.get_semana(grupo, lunes)\n')]),
    ('⚠️ HOR-09 · sin poder leer los Pre-Start, la salida revienta', TC,
     [('    except Exception as e:\n        logger.warning("requisitos_salida',
       '    except ZeroDivisionError as e:\n        logger.warning("requisitos_salida')]),
    ('HOR-09 · PreStarts fuera del lote', HO,
     [('    "PreStarts",\n',
       '')]),
    ('⚠️ INI-07 · lo que no se pudo mirar, a «All clear»', OU,
     [('                (sin_ver if fallo else limpio).append(vacio)\n',
       '                limpio.append(vacio)\n')]),
    ('⚠️ INI-07 · el resumen caído = todo limpio', OU,
     [('    _sin_d = d is None\n',
       '    _sin_d = False\n')]),
    ('INI-07 · WhatsApp sin leer no se dice', OU,
     [('            sin_ver.append(t("WhatsApp"))\n',
       '            pass\n')]),
    ('⚠️ INI-07 · «Nothing needs you» con algo sin mirar', NU,
     [('            if not sin_ver:\n                st.success',
       '            if True:\n                st.success')]),
    ('INI-07 · la campana, «No alerts» con algo sin leer', HU,
     [('            if not _mal:\n                st.caption(t("No alerts',
       '            if True:\n                st.caption(t("No alerts')]),
    ('INI-07 · la página no lo dice arriba', HU,
     [('    if _mal:\n        hueco.warning',
       '    if False:\n        hueco.warning')]),
    ('INI-07 · el lector no apunta lo que falla', FL,
     [('    if not s:                              # un script',
       '    if True:                              # un script')]),
    ('INI-07 · lo de la pasada anterior se queda', AP,
     [('_fallos.empezar_pasada()\n',
       '')]),
    ('⚠️ WHA-01 · las filas viejas se quedan al final (y mandan)', WA,
     [('            nuevas += [[""] * len(cab) for _ in range(len(actual) - len(nuevas))]\n',
       '')]),
    ('⚠️ WHA-01 · los chats sin leer = «no hay chats»', WA,
     [('    return _registros_cached(timeclock.sheet_id_para(hoja, grupo), hoja, grupo)\n',
       '    try:\n        return _registros_cached(timeclock.sheet_id_para(hoja, grupo), hoja, grupo)\n    except Exception:\n        return []\n')]),
    ('WHA-01 · la pasada avanza sin haber leído COPEX', WP,
     [('        if oficina[grupo] is None:\n            continue\n        filas, sigue',
       '        oficina[grupo] = oficina[grupo] or {"chats": {}, "personas": {}}\n        filas, sigue')]),
    # v780: una empresa sin leer se salta entera; para que la foto se vaya hay que quitar las dos barreras
    ('⚠️ WHA-01 · la foto que esperaba va a la obra vieja', WP,
     [('        if oficina[grupo] is None:\n            continue\n        filas, sigue', '        filas, sigue'),
      ('        if of is None:\n            return ""                    # sin saber qué dijo la oficina, no se elige obra\n',
       '        of = of or {}\n')]),
    ('WHA-01 · la señal no lo dice', WP,
     [('"COPEX could not be read, retrying" if grupo in sin_leer else ""',
       '""')]),
    ('IAS-14 · el índice a medias se guarda para siempre', MA,
     [('        raise _Incompleto(idx)             # una excepción',
       '        return idx             # una excepción')]),
    ('⚠️ IAS-15 · la pregunta siguiente borra los 14 días', CU,
     [('                   sumar=not st.session_state.get(_RECORDADA))\n',
       '                   sumar=False)\n')]),
    ('IAS-15 · lo que no se pudo leer se da por cargado', CU,
     [('        return                    # v769 · IAS-15',
       '        _guardada = []            # v769 · IAS-15')]),
    ('IAS-15 · al recordar, la conversación sale dos veces', CM,
     [('    if n and [_k(m) for m in g[-len(n):]] == [_k(m) for m in n]:\n',
       '    if False:\n')]),
    ('⚠️ ACC-04 · dentro de la empresa B se ve la obra de A', PJ,
     [('    if not tenant.es_propietario() or tenant.grupo_activo():       # v769 · ACC-04: en el ámbito de una empresa, su libro\n        return _records(title)\n',
       '    if not tenant.es_propietario():\n        return _records(title)\n')]),
    ('ACC-04 · y sus alarmas', AL,
     [('    if not tenant.es_propietario() or tenant.grupo_activo():',
       '    if not tenant.es_propietario():')]),
    ('⚠️ ACC-04 · «Open project» sin la empresa de la fila', PU,
     [('        with tenant.como_grupo(idmap[sel].get("Group", "")):\n',
       '        if True:\n')]),
    ('⚠️ PRB-10 · al propietario ninguna obra le sale con retraso', PU,
     [('"delays": _delays(_ps), ', '"delays": {}, ')]),
    ('ACC-04 · la cartera del propietario mezcla empresas', PU,
     [('        with tenant.como_grupo(_ge):\n            _datos_emp[_ge]',
       '        if True:\n            _datos_emp[_ge]')]),
    ('⚠️ PRB-01 · la obra nueva del propietario, en el maestro', PU,
     [('        with tenant.como_grupo(_g):\n            _nuevo_proyecto_form',
       '        if True:\n            _nuevo_proyecto_form')]),
    ('⚠️ ACC-05 · lo que guarda el propietario en Tools, en el maestro', TE,
     [('    if g and es_propietario():\n        st.session_state[_CLAVE_ACTIVO] = g\n',
       '    if g and es_propietario():\n        pass\n')]),
    ('⚠️ ACC-05 · una cuenta de empresa puede cambiarse de libro', TE,
     [('    if g and es_propietario():\n',
       '    if g:\n')]),
    ('ACC-05 · el ámbito pasa a la pasada siguiente', TE,
     [('    if st.session_state.get(_CLAVE_ACTIVO):\n        st.session_state[_CLAVE_ACTIVO] = ""\n',
       '    pass\n')]),
    ('ACC-05 · el selector de Tools no entra en el libro de la obra', 'core/plan_ui.py',
     [('    tenant.quedarse_en(prj.get("Group"))          # v769',
       '    pass          # v769')]),
    ('ACC-05 · el guardado de Tools tampoco', 'core/tool_save_ui.py',
     [('        tenant.quedarse_en(prj.get("Group"))      # v769',
       '        pass      # v769')]),
    ('ACC-05 · ni el Pre-Start', 'core/prestart_ui.py',
     [('    tenant.quedarse_en(pgrupo)          # v769',
       '    pass          # v769')]),
    ('ACC-05 · ni el Survey', 'core/survey_ui.py',
     [('                        tenant.quedarse_en(_prj.get("Group"))      # v769',
       '                        pass      # v769')]),
    ('⚠️ ACC-09 · se borra con la lista de la pantalla, sin volver a leer', AX,
     [('                    _ahora = P.ids_vivos_frescos()\n',
       '                    _ahora = {"X"}\n')]),
    ('⚠️ ACC-09 · sin ninguna obra viva, se borra todo', AX,
     [('                if not _ahora:\n                    st.error',
       '                if False:\n                    st.error')]),
    ('⚠️ ACC-09 · solo se miran las obras del maestro', PJ,
     [('    _libros |= {timeclock.sheet_id_para(PROJECTS_SHEET, g) for g, _sid in _auth.grupos_por_libro()}\n',
       '')]),
    ('⚠️ PRB-12 · el paquete de entrega sale con una fuente sin leer', 'core/handover_ui.py',
     [('    if estricto and isinstance(e, LecturaFallida):\n        raise e\n',
       '')]),
    ('PRB-12 · …y con Documents sin leer', 'core/handover_pack.py',
     [('        docs = P.documentos_vigentes(pid) or []        # v748 · solo la revisión vigente de cada documento (D2a)\n    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»\n        raise\n',
       '        docs = P.documentos_vigentes(pid) or []        # v748 · solo la revisión vigente de cada documento (D2a)\n'),
      ('HU.contexto(pid, grupo, prj, estricto=True)\n    filas = H.estado(ctx)\n    res =',
       'HU.contexto(pid, grupo, prj)\n    filas = H.estado(ctx)\n    res =')]),
    ('⚠️ IAS-05 · el resumen del día se escribe con bloques sin leer', 'core/resumen_dia.py',
     [('        except LecturaFallida:             # v769 · IAS-05: se guardaba para todo el día (y se mandaba) un resumen sin el dinero\n            raise\n',
       '')]),
    ('DAT-08 · el archivo del recibo se borra con la hoja cogida', 'core/expenses.py',
     [('                _invalidate()\n                break\n    if did is None:\n        return False, t("Receipt not found.")\n    _borrar_archivo(did)\n',
       '                _invalidate()\n                _borrar_archivo(did)\n                break\n    if did is None:\n        return False, t("Receipt not found.")\n')]),
    ('⚠️ tras guardar, un fallo de lectura dice que no se guardó', FL,
     [('    except LecturaFallida as e:\n        logger.warning("tras guardar',
       '    except ZeroDivisionError as e:\n        logger.warning("tras guardar')]),
    ('tras guardar · la alarma del campo', AL,
     [('    _notify(tras_guardar(_admins_and_owners, grupo),\n',
       '    _notify(_admins_and_owners(grupo),\n')]),
    ('tras guardar · avisar a la persona', 'core/notify.py',
     [('fallos.tras_guardar(auth.get_user, usuario)',
       'auth.get_user(usuario)')]),
    ('⚠️ tras guardar · el avance de la obra', PJ,
     [('    return tras_guardar(_recalcular_avance, pid)\n',
       '    return _recalcular_avance(pid)\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           FL, [('# ── Lo que la pantalla NO pudo leer ─', '# ── Lo que la pantalla NO pudo leer (control) ─')])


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
