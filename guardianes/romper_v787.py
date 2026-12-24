# -*- coding: utf-8 -*-
"""Batería de roturas de v787 (el tablero y Absences dicen lo mismo; la copia a Drive con una tanda corriendo).
⚠️ Verde de BASE primero (v459). Cada rotura es una LISTA de cambios (v526).

⚠️ Las que harían daño de verdad: la obra que se borra al cancelar unas vacaciones, la marca de una ausencia copiada a días que no lo son,
un «Leave» que Absences no conoce, la baja de un compañero a la vista, y una copia de anoche que se hace pasar por la de hoy.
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
G = "verif_v787"
TOPE_S = 900
PZ, AU, RO, RU = "core/presencia.py", "core/ausencias.py", "core/roster.py", "core/roster_ui.py"
AE, UI, DU, OP, RT = ("core/ausencias_equipo_ui.py", "core/ausencias_ui.py", "core/dias_empresa_ui.py", "core/operaciones_ui.py",
                      "core/route_ui.py")
CO, FS = "../copia_copex.ps1", "../foto_sqlite.py"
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
    # ── la regla
    ("la formación deja de contar como día puesto", PZ,
     [('MARCAS = ("OFF", "LEAVE")', 'MARCAS = ("OFF", "LEAVE", "FORMACION")')]),
    ("⚠️ el festivo de dentro de unas vacaciones vuelve a ser «Leave»", PZ,
     [("        aus = {} if festivo else (", "        aus = {} if False else (")]),
    ("⚠️ en un festivo, la gente vuelve a salir libre", PZ,
     [("else CERRADO if emp else", "else LIBRE if emp else")]),
    ("⚠️ el cierre también saca a quien trabaja en él", PZ,
     [("        emp = DE.libra(self.grupo, u, d)\n", "        emp = DE.de_dia(self.grupo, d)\n")]),
    ("⚠️ una ausencia aprobada sin marca en el tablero no cuenta", PZ,
     [("(self._si.get(u, {}).get(d) or self._de_la_nota(c[\"nota\"], d))", "(marca and self._si.get(u, {}).get(d) or self._de_la_nota(c[\"nota\"], d))")]),
    ("⚠️ una solicitud sin decidir ya saca a la persona", PZ,
     [("por_dia(grupo, AU.APROBADA), por_dia(grupo, AU.PENDIENTE)", "{**por_dia(grupo, AU.PENDIENTE), **por_dia(grupo, AU.APROBADA)}, por_dia(grupo, AU.PENDIENTE)")]),
    ("lo pedido no se dice", PZ,
     [('"pedida": {} if aus or festivo else', '"pedida": {} if True else')]),
    ("⚠️ la obra puesta un día de vacaciones no se señala", PZ,
     [('"choque": bool(trabajo and aus)', '"choque": False')]),
    ("⚠️ la marca puesta a mano no se señala", PZ,
     [('"suelta": bool(marca) and not aus and not emp', '"suelta": False')]),
    ("⚠️ las ausencias de OTRA empresa cuentan aquí", AU,
     [('    out = [r for r in _records() if str(r.get("Group", "")) == str(grupo)]\n    if estado:', '    out = list(_records())\n    if estado:')]),
    ("⚠️ Absences vuelve a contar por su lado (con los festivos)", AE,
     [("    return {u: set(v) for u, v in presencia.por_dia(grupo, AU.APROBADA).items()}",
       "    return {str(a.get('User')): set(AU.dias_del_rango(a.get('From'), a.get('To'))) for a in AU.list_group(grupo, estado=AU.APROBADA)}")]),
    # ── lo que se guarda
    ("⚠️ cancelar unas vacaciones se lleva la obra planificada a pesar de ellas", AU,
     [("        if _queda or _nota:\n", "        if False:\n")]),
    ("cancelar deja la marca en la celda", AU,
     [('if it["asig"] not in ("OFF", "LEAVE")], R.separa_marca(_c["nota"])[1]', 'if it["asig"] not in ("OFF", "LEAVE")], _c["nota"]')]),
    ("cancelar deja el «Leave» junto a la obra", AU,
     [('[it for it in _c["items"] if it["asig"] not in ("OFF", "LEAVE")]', 'list(_c["items"])')]),
    ("⚠️ cambiar las fechas borra la obra de un día que sigue siendo suyo", AU,
     [('                if d in de_ahora and (aid in c["nota"] or d in de_antes and c["items"]):\n                    continue',
       '                if False:\n                    continue')]),
    ("cambiar las fechas no libera los días que salen", AU,
     [("quitar=d not in de_ahora):", "quitar=False) if d in de_ahora else False:")]),
    ("⚠️ copiar la semana arrastra la marca de las vacaciones", RO,
     [('"nota": separa_marca(c["nota"])[1]}', '"nota": c["nota"]}')]),
    ("copiar pisa el día planificado a pesar de sus vacaciones", RO,
     [('        if con_estado(cel) or separa_marca(c["nota"])[0]:', '        if con_estado(cel):')]),
    ("la marca se come el resto de la nota", RO,
     [('    return m.group(0), " ".join(', '    return m.group(0), "" and " ".join(')]),
    ("⚠️ la marca se pega en todos los días que se guardan a la vez", RU,
     [("if d == visto and marca else dict(cell)", "if marca else dict(cell)")]),
    ("⚠️ al guardar un día de vacaciones se pierde su marca", RU,
     [("visto=d, saltados=_salt, marca=marca)", "visto=d, saltados=_salt)")]),
    ("en un festivo se propone a alguien para cubrir", AU,
     [("or us in fuera or DE.libra(grupo, us, fecha):", "or us in fuera:")]),
    # ── el head installer
    ("⚠️ el head installer de vacaciones vuelve a ser un olvido", RO,
     [("if presencia.fuera_toda(_foto, u, lunes, datos.get(u))}}", "if False}}")]),
    ("con un día libre ya se le da por ausente toda la semana", PZ,
     [("    return all(foto.de(usuario,", "    return any(foto.de(usuario,")]),
    ("«Needs attention» lo mezcla con los olvidados", RU,
     [('        _van = {u for u, _p in _sp["jefes"]} & set(_sp.get("fuera", ()))\n', '        _van = set()\n')]),
    # ── el tablero
    ("⚠️ el festivo vuelve a ser un «＋» en la semana", RU,
     [('"txt": t("off") if x["que"] == presencia.CERRADO else', '"txt": "＋" if x["que"] == presencia.CERRADO else')]),
    ("⚠️ lo pedido no se ve en la celda", RU,
     [('else t("Requested") if x["que"] == presencia.LIBRE and x["pedida"] else "＋"}', 'else "＋"}')]),
    ("…ni debajo de la obra", RU,
     [('            if asigs and _v["pedida"]:', '            if False:')]),
    ("⚠️ quien está de vacaciones vuelve a leerse «free all week»", RU,
     [('    if not _fin:\n        return t(":green[free all week]")\n', '    if True:\n        return t(":green[free all week]")\n')]),
    ("⚠️ la vista Día cuenta a todos los que no tienen obra como libres", RU,
     [('_cuentan([x[\'que\'] for *_r, x in filas])', "_cuentan([presencia.OBRA if i else presencia.LIBRE for _u, i, _c, _x in filas])")]),
    ("la vista Día no dice por qué no viene", RU,
     [('            _q = (t("off · {n}", n=_por_que_no(x, tidx)) if x["que"] == presencia.CERRADO\n', '            _q = (t("free") if x["que"] == presencia.CERRADO\n')]),
    ("la vista Día no dice que lo ha pedido", RU,
     [('else t("free · has asked for {x}", x=_aus_txt(x["pedida"])) if x["pedida"] else t("free"))', 'else t("free"))')]),
    # ── el editor
    ("⚠️ «Leave» vuelve a escribirse a mano", RU,
     [("    if _falta:      ", "    if False:      ")]),
    ("la ventana abre con el día de hoy, no con el de la celda", DU,
     [('    hoy = parse_date((st.session_state.get("_aus_alta") or {}).get("dia")) or clock.today(grupo)\n', '    hoy = clock.today(grupo)\n')]),
    ("«OFF» abre unas vacaciones", RU,
     [('AU.LIBRE if marca == "OFF" else AU.VACACIONES', 'AU.VACACIONES')]),
    ("la ventana no se abre en el tablero", RU,
     [("    dias_empresa_ui.ventana(grupo)      ", "    pass  # ventana(grupo)      ")]),
    ("⚠️ lo que se confirma en el tablero no se registra", RU,
     [('    ausencias_ui._accion_pendiente(grupo, str((st', '    str((st')]),
    ("⚠️ «The whole week» vuelve a poner la obra en el festivo", RU,
     [("    _destino = [x for x in (dias if _all else _dd) if x not in _no]\n", "    _destino = list(dias) if _all else _dd\n")]),
    ("no avisa de que lo ha pedido", RU,
     [('    elif x_p["pedida"]:\n', '    elif False:\n')]),
    ("el campo «Note» vuelve a traer la marca", RU,
     [('    marca, nota = R.separa_marca(_cruda(datos, usuario, d).get("nota", ""))\n', '    marca, nota = "", _cruda(datos, usuario, d).get("nota", "")\n')]),
    ("⚠️ lo que no concuerda no sale en «Needs attention»", RU,
     [("    _dd = presencia.desacuerdos(foto, lunes, datos, dias, staff)\n", "    _dd = []\n")]),
    ("tocar la marca de una cancelada no libera el día", RU,
     [('        AU.marca_dia(celdas, f, {"ID": aid}, quitar=True)\n', '')]),
    ("«Assign» no dice quién ha pedido esos días", RU,
     [('                     + ("  · " + t("has asked for time off") if f["pide"] else ""): f["usr"]', '                     : f["usr"]')]),
    ("…ni avisa al elegirlo", RU,
     [("            if _piden:      ", "            if False:      ")]),
    ("⚠️ «Assign» ofrece a quien está de vacaciones", RU,
     [('if _px[d]["que"] == presencia.FUERA or _px[d]["choque"]\n', 'if False\n')]),
    ("«Assign» dice «Busy in that slot» de quien está de vacaciones", RU,
     [('"fuera": all(_px[d]', '"fuera": False and all(_px[d]')]),
    # ── los enlaces, el Home y el campo
    ("de Absences no se llega a la semana del tablero", AE,
     [('    ss["ros_lunes"] = R.lunes_de(', '    ss["ros_lunes_"] = R.lunes_de(')]),
    ("⚠️ del tablero se llega a Absences sin esa ausencia abierta", AE,
     [('        _id = _id or str(ss.get("_aus_ver") or "")', '        _id = _id or ""')]),
    ("la solicitud no se abre donde se decide", AE,
     [('    if str(r.get("Status", "")) == AU.PENDIENTE:\n        ss["_aus_detalle"]', '    if False:\n        ss["_aus_detalle"]')]),
    ("la ausencia de la oficina lleva a un tablero donde no está", UI,
     [('    if str((auth.get_user(str(r.get("User", ""))) or {}).get("Role", "")).lower() != "field":\n        return\n', '')]),
    ("⚠️ el Home vuelve a contar a quien está en formación como libre", OP,
     [('        if x_p["que"] == presencia.OBRA:\n', '        if x_p["que"] == presencia.OBRA and [i for i in items if i["asig"] not in R.ESTADOS]:\n')]),
    ("la ruta del día vuelve a contar por su lado", RT,
     [("        _p = foto.de(usr, fecha, ", "        _p = foto.de('', fecha, ")]),
    ("⚠️ PRIVACIDAD · la baja de un compañero, a la vista en el tablero del campo", RU,
     [('else R.separa_marca(nota)[1]\n', 'else nota\n')]),
    ("⚠️ PRIVACIDAD · la solicitud de un compañero, a la vista", RU,
     [('            elif _v and _mio and _v["que"]', '            elif _v and _v["que"]')]),
    ("el festivo no se ve en el tablero del campo", RU,
     [('            if _v and _v["que"] == presencia.CERRADO:\n                cont', '            if False:\n                cont')]),
    # ── lo visto al medirla (v788)
    ("⚠️ la ventana promete días que no va a tocar", RU,
     [('== presencia.FUERA or R.con_estado(_cruda(datos, usuario, x))\n', '== presencia.FUERA\n')]),
    ("⚠️ …solo lo mira con «The whole week»", RU,
     [('for x in (dias if _all else _dd) if x != d}', 'for x in (dias if _all else ()) if x != d}')]),
    ("un festivo elegido a mano ya no se puede planificar", RU,
     [('           or (_all and _px[x]["que"] == presencia.CERRADO)]', '           or _px[x]["que"] == presencia.CERRADO]')]),
    ("no dice qué tiene puesto el día que se salta", RU,
     [('else ", ".join(R.etiqueta_de(a, tidx) for a in R.celda_asigs(datos, usuario, x))) + ")" for x in _no))))', 'else "") + ")" for x in _no))))')]),
    ("la obra en un día de vacaciones, también como choque de turnos", RU,
     [('            items = [it for it in R.celda_items(datos, usr, d) if it["asig"] not in presencia.MARCAS]\n            ov',
       '            items = R.celda_items(datos, usr, d)\n            ov')]),
    ("⚠️ un choque de turnos de verdad deja de verse", RU,
     [('            items = [it for it in R.celda_items(datos, usr, d) if it["asig"] not in presencia.MARCAS]\n            ov',
       '            items = [it for it in R.celda_items(datos, usr, d) if it["asig"] not in R.ESTADOS]\n            ov')]),
    ("«1 shift clashes»", RU,
     [('n=len(_scan[0])) if len(_scan[0]) > 1\n', 'n=len(_scan[0])) if len(_scan[0])\n')]),
    ("al cancelar vuelve a decir «freed»", UI,
     [('t("Its mark is off the board on {n} day(s).", n=_n)', 't("{n} day(s) freed in the planner.", n=_n)')]),
    ("el Home en un festivo no dice cuál", OP,
     [(' if eq.get("cerrado") else t("nothing planned today")', ' if False else t("nothing planned today")')]),
    # ── la copia a Drive
    ("⚠️ un registro que crece vuelve a hacer fallar la copia", CO,
     [(' --local-no-check-updated `', ' `')]),
    ("la memoria de las tandas se sube en vivo", CO,
     [(' --filter "- /tandas/memoria_roturas.db*"', '')]),
    ("⚠️ la foto que falla deja la de otra noche", FS,
     [("    for f in (destino, tmp): ", "    for f in (tmp,): ")]),
    ("⚠️ la foto es una copia del fichero vivo", FS,
     [("            a.backup(b)      ", "            __import__('shutil').copyfile(origen, tmp)      ")]),
    ("la foto se vuelve a subir aunque no cambie", FS,
     [("        os.utime(tmp, ns=(fecha.st_atime_ns, fecha.st_mtime_ns))\n", "")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           "core/presencia.py", [('def propia(', '# (control)\ndef propia(')])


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
