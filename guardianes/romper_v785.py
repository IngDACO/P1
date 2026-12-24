# -*- coding: utf-8 -*-
"""Batería de roturas de v785 (Absences: festivos, cierres, días libres de varios, calendario del equipo, D1–D4 del 24/12/2026).
⚠️ Verde de BASE primero (v459). Cada rotura es una LISTA de cambios (v526).

⚠️ Las que harían daño de verdad: un festivo pagado dos veces o a quien no toca, unas vacaciones gastadas en un día que nadie trabaja, un
cierre a medias, lo de otra empresa, y lo que un cierre le quita a quien sí trabaja en él.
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
G = "verif_v785"
TOPE_S = 900
CA, DE, CD, AU, RO = "core/calendario.py", "core/dias_empresa.py", "core/condiciones.py", "core/ausencias.py", "core/roster.py"
CI, AT, AI, PJ, CO = "core/cierres.py", "core/auth.py", "core/auditoria.py", "core/projects.py", "core/contable.py"
AE, DU, UI, AK, XN = ("core/ausencias_equipo_ui.py", "core/dias_empresa_ui.py", "core/ausencias_ui.py", "core/auth_ui.py",
                      "core/xero_nomina.py")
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
    # ── el plan y los días de la empresa (D1)
    ("⚠️ el plan de una obra vuelve a contar los festivos y los cierres", CA,
     [("        return laborable(d) and d not in self.libres and not any(", "        return laborable(d) and not any(")]),
    ("⚠️ project_schedule arma el plan sin los días de SU empresa", PJ,
     [("    cal = dias_empresa.calendario(str(prj.get(\"Group\", \"\")), start,", "    cal = dias_empresa.calendario(\"\", start,")]),
    ("⚠️ los días de la empresa de OTRO cliente cuentan aquí", DE,
     [("        if str(r.get(\"Group\", \"\")) != str(grupo) or (not quitados and str(r.get(\"Status\", \"\")) != ACTIVO):",
       "        if (not quitados and str(r.get(\"Status\", \"\")) != ACTIVO):")]),
    ("un día quitado sigue contando", DE,
     [("or (not quitados and str(r.get(\"Status\", \"\")) != ACTIVO):", "or False:")]),
    ("dentro de un cierre, el festivo deja de mandar (se le quita de las vacaciones)", DE,
     [("                if _f or d not in m:", "                if d not in m:")]),
    ("se pueden poner dos cierres encima", DE,
     [("        if x and x <= b and a <= y:", "        if False and x and x <= b and a <= y:")]),
    ("⚠️ a quien trabaja un cierre se le trata como si librara", DE,
     [("    return {} if r and str(usuario) in exceptos(r) else r", "    return r")]),
    ("los festivos ya pasados se ofrecen también", DE,
     [("if d >= hoy and d not in ya]", "if d not in ya]")]),

    # ── lo que gasta una ausencia, y los días al año (D4)
    ("⚠️ un festivo dentro de unas vacaciones gasta un día", AU,
     [("        if (incluir_findes or d.weekday() < 5) and d not in _fest:", "        if (incluir_findes or d.weekday() < 5):")]),
    ("a unas ya aprobadas no se les devuelve el festivo cargado después", AU,
     [("    return dias_del_rango(r.get(\"From\"), r.get(\"To\"), incluye_findes(r), grupo=r.get(\"Group\"))",
       "    return dias_del_rango(r.get(\"From\"), r.get(\"To\"), incluye_findes(r))")]),
    ("⚠️ los días al año de una persona no se miran", AU,
     [("    return _CD.dias_al_anio(auth.get_user(usuario), tipo, base)", "    return base")]),
    ("un 0 escrito vuelve a ser «sin tope»", AU,
     [("            \"ilimitado\": float(TIPOS.get(str(tipo), {}).get(\"dias_anio\", 0) or 0) <= 0, \"periodo\": p}",
       "            \"ilimitado\": asignados <= 0, \"periodo\": p}")]),

    # ── la nómina de un festivo (D3)
    ("⚠️ un casual cobra el festivo que no trabaja", AU,
     [("    return _CD.en_plantilla(u[\"ficha\"], d, u[\"activo\"]) and not _CD.es_casual(u[\"ficha\"], d) and _TF.en(",
       "    return _CD.en_plantilla(u[\"ficha\"], d, u[\"activo\"]) and _TF.en(")]),
    ("⚠️ el festivo se le paga a quien entró después o ya se había ido", AU,
     [("    return _CD.en_plantilla(u[\"ficha\"], d, u[\"activo\"]) and not", "    return not")]),
    ("nadie cobra el festivo", AU,
     [("    if _fest:\n        for u in con_festivo(grupo):", "    if False:\n        for u in con_festivo(grupo):")]),
    ("⚠️ ser casual vale también para antes de ese día", CD,
     [("        if d is None or (dia is not None and d <= dia):", "        if True:")]),
    ("poner a alguien casual borra lo que era antes", CD,
     [("    antes = [(d, c) for d, c in _tramos(celda) if d is None or d < desde] or [(None, False)]",
       "    antes = [(None, bool(casual))]")]),
    ("al desactivar a alguien no se apunta su último día", AT,
     [("                             + [_celda_login(row, \"LeftOn\", _dia)], value_input_option=\"RAW\")",
       "                             , value_input_option=\"RAW\")")]),
    ("⚠️ el cambio de condiciones no deja rastro", AI,
     [("\"Trade\", \"CasualHistory\", \"AnnualLeaveDays\", \"SickLeaveDays\",", "\"Trade\",")]),
    ("el concepto del festivo no existe en la nómina", CO,
     [("        pag = tuple(k for k, v in {**_AU.TIPOS, **_AU.TIPOS_EMPRESA}.items() if v.get(\"pagado\"))",
       "        pag = tuple(k for k, v in _AU.TIPOS.items() if v.get(\"pagado\"))")]),

    # ── cerrar la empresa (D2)
    ("⚠️ a quien no le alcanzan las vacaciones se le deja en negativo", CI,
     [("                    if libres[per[\"desde\"]] > 0:", "                    if True:")]),
    ("⚠️ el mismo saldo se gasta en cada fecha repetida", CI,
     [("                        libres[per[\"desde\"]] -= 1\n", "")]),
    ("a un casual se le gastan vacaciones en un cierre", CI,
     [("                if CD.es_casual(u, d):", "                if False:")]),
    ("⚠️ a quien ya tenía esos días se le apuntan otra vez", CI,
     [("            suyos = [d for d in suyos if not ya(d)]", "            suyos = list(suyos)")]),
    ("⚠️ quien se queda trabajando también se va de vacaciones", CI,
     [("        if usr in set(excepto) or (solo is not None and usr not in solo):", "        if (solo is not None and usr not in solo):")]),
    ("⚠️ si no se guardan las ausencias, el cierre se queda puesto", CI,
     [("            mal = [c for c in ids if not DE.quitar(grupo, c, quien)[0]]", "            mal = []")]),
    ("⚠️ el tablero de un cierre no se libera", CI,
     [("        okt, n = R.poner_ausencias(grupo, res[\"creadas\"])", "        okt, n = True, 0")]),
    ("al reabrir, los días se quedan marcados en el tablero", CI,
     [("    okt, n = R.poner_ausencias(grupo, x, quitar=True)\n    ok2,", "    okt, n = True, 0\n    ok2,")]),
    ("⚠️ reabrir un cierre cancela las ausencias de todos, no solo las suyas", CI,
     [("    ok, x = AU.cancelar_varias(grupo, lambda a: str(a.get(\"CompanyDay\", \"\") or \"\") == str(cid), quien)\n    if not ok:\n        return False, x\n    okt",
       "    ok, x = AU.cancelar_varias(grupo, lambda a: True, quien)\n    if not ok:\n        return False, x\n    okt")]),
    ("quien pasa a trabajar el cierre no recupera sus días", CI,
     [("    if nuevos:\n        ok, fuera", "    if False:\n        ok, fuera")]),
    ("nadie avisa de que un cierre necesita 28 días", CI,
     [("AVISO_DIAS = 28", "AVISO_DIAS = 0")]),
    ("la obra que se mueve no se dice", CI,
     [("            \"obras\": obras_que_se_mueven(grupo, lab) if lab else [],", "            \"obras\": [],")]),
    ("cargar un festivo no libera el tablero", CI,
     [("        okt, n = R.liberar_dias(grupo, [d for a, b in rangos for d in AU.dias_del_rango(a, b, True) if d >= hoy], set(excepto))",
       "        okt, n = True, 0")]),
    ("⚠️ el motivo que teclea la oficina entra en el correo como etiqueta de la app", CI,
     [("        _m = notify.ajeno(str(a.get(\"Reason\", \"\") or \"\").strip())", "        _m = str(a.get(\"Reason\", \"\") or \"\").strip()")]),
    ("un RDO repetido avisa a cada uno una vez por fecha", CI,
     [("        por.setdefault(str(a.get(\"User\", \"\")), []).append(a)", "        por.setdefault(str(a.get(\"User\", \"\")) if len(por) < 0 else str(a.get(\"ID\", \"\")), []).append(a)")]),

    # ── el tablero
    ("⚠️ copiar una semana pone a la gente en obra el día del cierre", RO,
     [("        if not f or not dias_empresa.libra(grupo, usuario, f):", "        if True:")]),
    ("⚠️ planificar una obra llena el día del festivo", RO,
     [("                    if dias_empresa.libra(grupo, u, fdia):\n                        continue\n", "")]),

    ("⚠️ lo que queda en el tablero de un cierre no se dice", CI,
     [("    return sum(en_tablero(grupo, [d for d in ds if d in v], solo={u}) for u, v in suyas.items())", "    return 0")]),
    ("«Free the board» quita también lo de quien trabaja el festivo", CI,
     [("if d >= hoy], DE.exceptos(r))\n    else:", "if d >= hoy])\n    else:")]),
    ("⚠️ si el tablero falla al cambiar quién trabaja, se calla", CI,
     [("\"libran\": n, \"sin_tablero\": sin_tab}", "\"libran\": n, \"sin_tablero\": \"\"}")]),

    # ── de varias a la vez, y cambiar las fechas
    ("un día pagado por la empresa no se puede mover", AU,
     [("        _mal = (problema_solicitud(grupo, usuario, LIBRE if tipo == EMPRESA else tipo, desde, hasta, incluir_findes, excluir=aid)", "        _mal = (problema_solicitud(grupo, usuario, tipo, desde, hasta, incluir_findes, excluir=aid)")]),
    ("⚠️ cuatro viernes con tres días de saldo pasan todos", AU,
     [("                if gastado.get(k, 0) + p[\"dias\"] > max(p[\"disponibles\"], 0):", "                if False:")]),
    ("la misma ausencia se apunta dos veces", AU,
     [("                    else msg_solape(grupo, f[\"usuario\"], _d0, _d1, recs=recs + creadas))", "                    else \"\")")]),
    ("⚠️ cambiar las fechas choca con ella misma", AU,
     [("    _sol = solapadas(grupo, usuario, desde, hasta, excluir=excluir, recs=recs)", "    _sol = solapadas(grupo, usuario, desde, hasta, recs=recs)")]),
    ("cambiar las fechas no devuelve los días de antes", AU,
     [("    _suyos = dias_de(get(excluir)) if excluir else []", "    _suyos = []")]),
    ("⚠️ el día de un cierre se cambia suelto", AU,
     [("        if str(r.get(\"CompanyDay\", \"\") or \"\").strip():\n            return False, t(\"It comes from", "        if False:\n            return False, t(\"It comes from")]),
    ("⚠️ el campo puede cancelar su parte de un cierre", AU,
     [("    if str(r.get(\"CompanyDay\", \"\") or \"\").strip():\n        return False   ", "    if False:\n        return False   ")]),

    # ── las pantallas
    ("⚠️ lo que el campo escribió en el motivo llega como HTML", AE,
     [("\"\".join(f\"<small class='{c}'>{_esc(x)}</small>\" for x, c in pie if x)", "\"\".join(f\"<small class='{c}'>{x}</small>\" for x, c in pie if x)")]),
    ("no se dice a qué obras deja sin gente", UI,
     [("    if ch:\n        pie.append((t(\"On the board", "    if False:\n        pie.append((t(\"On the board")]),
    ("⚠️ «Reject» rechaza sin preguntar", UI,
     [("            ss[\"_aus_rechazar\"] = aid\n", "            ss[\"_aus_accion\"] = {\"aid\": aid, \"aprobar\": False, \"nota\": \"\"}\n")]),
    ("la nota del rechazo se pierde", UI,
     [("                ss[\"_aus_accion\"] = {\"aid\": aid, \"aprobar\": False, \"nota\": nota}", "                ss[\"_aus_accion\"] = {\"aid\": aid, \"aprobar\": False, \"nota\": \"\"}")]),
    ("«Register an absence» desde la ficha no elige a esa persona", UI,
     [("    _pre = st.session_state.pop(\"_aus_of_pers_pending\", None)", "    _pre = st.session_state.pop(\"_aus_of_pers_pending\", None) and \"\"")]),
    ("⚠️ a quien no le alcanza se le apunta igual", UI,
     [("    malas = AU.problemas_varias(grupo, filas)\n", "    malas = []\n")]),
    ("⚠️ la baja que ya tenía desaparece debajo del cierre", AE,
     [("            if ini <= d <= fin:", "            if ini <= d <= fin and not DE.libra(grupo, str(a.get(\"User\", \"\")), d):")]),
    ("⚠️ un festivo oficial sin cargar sale de las vacaciones sin decirlo (cierre)", DU,
     [("        tx.append(_sin_cargar(grupo, rangos))\n        ya = ", "        ya = ")]),
    ("…ni al dárselo a una persona", DU,
     [("            tx.append(_sin_cargar(grupo, rangos))\n", "")]),
    ("dice que se vuelve un festivo", DU,
     [("DE.no_laborables(grupo) | {x for x, _n in DE.por_cargar(grupo)}", "DE.no_laborables(grupo)")]),
    ("⚠️ el estilo de la línea alcanza a los botones de la ficha", AE,
     [('st-key-cpd_line_"] [data-testid="stColumn"]:last-child', 'st-key-cpd_row_"] [data-testid="stColumn"]:last-child')]),
    ("a un casual se le ponen 10 días de baja", AE,
     [("'–' if casual and not e['usados'] else ", "")]),
    ("⚠️ lo que se toca en el calendario se abre fuera de la pantalla", AE,
     [("            ss[\"_bajar_cpx_aus_calsel\"] = True\n", "            pass\n")]),
    ("cada clic devuelve la vista al calendario", AE,
     [("        if r and ss.get(\"_aus_cal_tocada\") != _id:\n", "        if r:\n")]),
    ("no se ve cuál se tocó", AE,
     [("alt.condition(toque, alt.value(1), alt.value(0.35))", "alt.condition(toque, alt.value(1), alt.value(1))")]),
    ("en el teléfono, «101010» de gente disponible", AE,
     [("labelLimit=88 if movil else 130", "labelLimit=130")]),
    ("⚠️ quien trabaja el cierre sale como que libra", AE,
     [("DE.libra(grupo, g[\"usuario\"], d))\n    return n, total", "bool(DE.de_dia(grupo, d)))\n    return n, total")]),
    ("⚠️ cerrar ya no deja elegir cómo se paga", DU,
     [("        paga = st.radio(t(\"How are those days paid?\"), DE.PAGAS, format_func", "        paga = st.radio(t(\"How are those days paid?\"), DE.PAGAS[:1], format_func")]),
    ("no se dice a quién no le alcanzan las vacaciones", DU,
     [("            falta = [p for p in con if p[\"faltan\"]]", "            falta = []")]),
    ("«Remove» quita el cierre sin preguntar", DU,
     [("            ss[\"_cpd_quitar\"] = cid\n", "            _quitar([cid])\n")]),
    ("veintiséis RDO salen en veintiséis líneas", DU,
     [("if str(r.get(\"Kind\")) == DE.RDO else r[\"ID\"]", "if False else r[\"ID\"]")]),
    ("⚠️ en un día repetido se elige una fecha y la ficha sigue en la primera", DU,
     [("key=f\"cpd_date_{r.get('ID', '')}\"), r)", "key=f\"cpd_date_{r.get('ID', '')}\") and None, r)")]),
    ("⚠️ «Only…» quita la primera fecha y no la elegida", DU,
     [("        _quitar([cid])\n    if _b and", "        _quitar([str(s[0].get('ID', ''))])\n    if _b and")]),
    ("los días de la empresa no le salen al campo", DU,
     [("    v = [s for s in series(grupo, hoy) if str(usuario) not in DE.exceptos(s[0])]", "    v = []")]),
    ("al pedir vacaciones no se dice qué festivos no gastan", DU,
     [("    fest = [x for x in sorted(DE.festivos(grupo)) if d <= x <= h and x.weekday() < 5]\n    if not fest:", "    fest = []\n    if not fest:")]),
    # ── v786 · lo visto al medir en producción
    ("⚠️ todos trabajan y aun así cuenta como que alguien libra", CI,
     [("    return bool(excepto) and not {", "    return False and not {")]),
    ("⚠️ cerrar con todos trabajando se guarda", CI,
     [("    if nadie_libra(grupo, excepto):\n        return False, t(\"Everyone is on", "    if False:\n        return False, t(\"Everyone is on")]),
    ("⚠️ después de cerrar se puede poner a todos a trabajar", CI,
     [("    if nadie_libra(grupo, ahora):", "    if False:")]),
    ("⚠️ la ventana deja confirmar un cierre en el que todos trabajan", DU,
     [("    if cierres.nadie_libra(grupo, excepto):", "    if False:")]),
    ("«Except» vuelve a ofrecer a todos de un toque", DU,
     [("key=f\"aus_alta_exc_{g}\", select_all=False)", "key=f\"aus_alta_exc_{g}\")")]),
    ("«They work it» vuelve a ofrecer a todos", DU,
     [("{'|'.join(ya)}\", select_all=False)", "{'|'.join(ya)}\")")]),
    ("sin nadie nuevo que librar, promete avisar a cada uno", DU,
     [("    if con:\n        tx.append(t(\"Each person", "    if clase != DE.FESTIVO:\n        tx.append(t(\"Each person")]),
    ("sin nadie nuevo que librar, dice que a todos les alcanza", DU,
     [("        if not con:\n            pass ", "        if False:\n            pass ")]),
    ("«1 people off»", DU, [("r=_fechas_txt(rangos)) if len(con) == 1\n", "r=_fechas_txt(rangos)) if False\n")]),
    ("«1 do not have enough»", DU, [("l=_cortos(falta)) if len(falta) == 1\n", "l=_cortos(falta)) if False\n")]),
    ("⚠️ para abrir un día de empresa hay que acertar con la flecha", AE,
     [("button::after{{content:\"\";position:absolute;inset:0}}", "button::after{{content:none}}")]),
    ("⚠️ el envoltorio de la flecha se queda con el toque", AE,
     [("[data-testid=\"stElementContainer\"]{{position:static!important}}", "[data-testid=\"stElementContainer\"]{{position:relative}}")]),
    ("⚠️ al pulsar, el botón encoge y el clic se pierde", AE,
     [("button:active{{transform:none!important}}", "button:active{{}}")]),
    ("⚠️ con poco sitio vuelven todas las fechas, pisadas", AE,
     [("json.dumps(_solo_lunes(x['etiquetas']))", "json.dumps(x['etiquetas'])")]),
    ("con poco sitio se pierde el cambio de mes", AE,
     [("if f.month != mes else \"\", *e[1:]]", "if not mes else \"\", *e[1:]]")]),
    ("⚠️ el calendario se da por ancho cuando no caben dos cifras", AE, [("DIA_PX = 17 ", "DIA_PX = 8 ")]),
    ("⚠️ los números de cada día y los de la semana salen a la vez", AE,
     [("f\"{ESTRECHO} ? 1 : 0\"", "\"1\"")]),
    ("⚠️ el menor de la semana, por orden de letras («10» antes que «2»)", AE,
     [("key=lambda d: int(d[\"n\"])", "key=lambda d: d[\"n\"]")]),
    ("la semana con poca gente no sale en rojo", AE,
     [("\"bajo\": any(d[\"bajo\"] for d in l)", "\"bajo\": False")]),
    ("la fila de la semana se llama igual que la del día", AE,
     [("json.dumps(t('Crew, at least'))", "json.dumps(nombres[ARRIBA])")]),
    ("la primera fila vuelve a salir más baja que sus cifras", AE, [(" labelFlush=False,        #", " #")]),
    ("⚠️ el festivo cae debajo de la raya en el tablero", "core/roster_ui.py",
     [(".st-key-roshead [data-testid=\"stMarkdownContainer\"] { margin-bottom: 0 !important; }\n", "")]),
    ("⚠️ lo reservado del año que viene no se dice", AE,
     [("    n = s[\"usados\"] + s[\"pendientes\"]\n", "    n = 0\n")]),
    ("lo pendiente del año que viene no cuenta", AE,
     [("    n = s[\"usados\"] + s[\"pendientes\"]\n", "    n = s[\"usados\"]\n")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           "core/dias_empresa.py", [('def nombre_clase(', '# (control)\ndef nombre_clase(')])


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
