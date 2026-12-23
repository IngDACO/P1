# -*- coding: utf-8 -*-
"""Batería de roturas de v772 (4ª de la auditoría del 22/12/2026: el avance, en SU actividad). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: el avance de una etapa en otra (lo que se certifica y se cobra), dos actividades con el
mismo número, el plan que se adelanta diez días al borrar una, el parte de hoy con la fecha de ayer, el edificio sin fecha de entrega.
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
G = "verif_v772"
TOPE_S = 900
SP, PJ, PU, OR, CT = "core/stage_progress.py", "core/projects.py", "core/projects_ui.py", "core/orders.py", "core/chat_tools.py"
DU, DL, OU, NU = "core/daily_log_ui.py", "core/daily_log.py", "core/operaciones_ui.py", "core/necesita_ui.py"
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
    ('⚠️ PRA-01 · la etapa vuelve a ir por su número (y no por su nombre)', SP,
     [('        if hay:\n            out[o] = hay.pop(0)\n',
       '        if False:\n            out[o] = hay.pop(0)\n'),
      ('_n(a.get("Name")) not in nombres\n                    and abs(_num(a.get("Weight")) - _num(e.get("peso"))) < 0.051):',
       'True):')]),
    ('⚠️ PRA-01 · una añadida después hereda el número (y el avance) de la etapa borrada', SP,
     [('                    and abs(_num(a.get("Weight")) - _num(e.get("peso"))) < 0.051):',
       '                    ):')]),
    ('PRA-01 · una etapa renombrada deja de reconocerse', SP,
     [('    for o, e in enumerate(plan or [], start=1):\n        if o in out:\n            continue\n',
       '    for o, e in enumerate(plan or [], start=1):\n        if True:\n            continue\n')]),
    ('⚠️ PRA-01 · sin su actividad, dice «Stages updated» y no escribe nada en la obra', SP,
     [('        _falta = [o for o in sorted(_tocadas) if o in _det and o not in _fila_de]\n        if _falta:\n            return False, _sin_actividad(_plan, _falta)\n',
       '        _tocadas = {o for o in _tocadas if o in _fila_de}\n')]),
    ('⚠️ PRA-01 · se escribe en la fila que tenga ese Orden', PJ,
     [('(c["fila"] + 2, recs[c["fila"]]) if c.get("fila") is not None else rowmap',
       'rowmap')]),
    ('PRA-01 · «no coinciden» mira el número y no la etapa', SP,
     [('{o: _num(_acts[i].get("Progress")) for o, i in actividad_de(plan_de_obra(prj), _acts).items()}',
       '{int(_num(a.get("Order"))): _num(a.get("Progress")) for a in _acts}')]),
    ('PRA-01 · la migración del catálogo renombra otra (o ninguna)', SP,
     [('[_recs_a[i] for i in _suyas], _al).items()}',
       '[_recs_a[i] for i in _suyas]).items()}')]),
    ('la actividad nueva vuelve a ser la 14', PJ,
     [(' + [_etapas], default=0) + 1)',
       ', default=0) + 1)')]),
    ('⚠️ PRA-02 · dos actividades con el mismo número', PJ,
     [('    if len(set(final.values())) == len(final) and min(final.values(), default=1) >= 1:',
       '    if True:')]),
    ('PRA-02 · un 0 deja la actividad sin sitio', PJ,
     [(' and min(final.values(), default=1) >= 1:',
       ':')]),
    ('PRA-02 · se pone, pero no en el sitio que se pidió', PJ,
     [('fila.insert(max(0, min(len(fila), n - 1)), i)',
       'fila.append(i)')]),
    ('⚠️ PRA-02 · con dos iguales de antes, el cambio va a la primera', PJ,
     [('            return next((i for i in hay if str(suyas[i]',
       '            return next((i for i in hay if False and str(suyas[i]')]),
    ('⚠️ la dependencia de una que no se tocó se queda con el número viejo', PJ,
     [('                if _p != _crudo:\n',
       '                if e and _p != _crudo:\n')]),
    ('⚠️ PRA-12 · el pedido se queda con el número viejo', PJ,
     [('        orders.remapear_actividades(pid, mapa)\n',
       '        pass\n')]),
    ('PRA-12 · se tocan los pedidos de otra obra', OR,
     [('            if str(r.get("ProjectID", "")) != str(pid) or not v:',
       '            if not v:')]),
    ('PRA-12 · si falla, no se dice', PJ,
     [('        return " " + t("The purchase orders waiting for them',
       '        return "" and t("The purchase orders waiting for them')]),
    ('PRA-12 · sin pedidos atados, abre la hoja igual', OR,
     [('        return 0                                    # lo normal',
       '        pass                                    # lo normal')]),
    ('⚠️ DAT-13 · la que iba detrás de la borrada empieza el primer día', PJ,
     [('        if _pred:\n',
       '        if False:\n')]),
    ('DAT-13 · los desfases se pierden', PJ,
     [('(o2, lag + l2) for o2, l2 in suyo',
       '(o2, lag) for o2, l2 in suyo')]),
    ('DAT-13 · la que iba detrás sin decirlo no hereda', PJ,
     [('            if i == j + 1 and crudo:',
       '            if False:')]),
    ('borrar con el número solo se lleva a otra', PJ,
     [('and (nombre is None or str(',
       'and (True or str(')]),
    ('⚠️ CAM-02 · el chat acredita la actividad entera', CT,
     [('DLU._a_medias(PP.creditos(ticks, lid), _plantas_del_parte(prj, plan, elegidas))',
       'PP.creditos(ticks, lid)')]),
    ('CAM-02 · la tarjeta no dice las plantas', CT,
     [('if (f["orden"], f["actividad"]) in _pl else "")',
       'if False else "")')]),
    ('⚠️ CAM-03 · la fecha del parte anterior se queda puesta', DU,
     [('            st.session_state[_kgf] = st.session_state.get(_kgf, 0) + 1',
       '            pass')]),
    ('⚠️ CAM-03 · de un día para otro, la fecha de ayer', DU,
     [('_dl_dia_{pid}_{_hoy.isoformat()}_{',
       '_dl_dia_{pid}_x_{')]),
    ('CAM-03 · no se dice para qué día quedó', DU,
     [('flash.exito(t("Daily log saved.") if dia == _hoy else',
       'flash.exito(t("Daily log saved.") if True else')]),
    ('⚠️ CAM-07 · «Delete» borra al primer toque', DU,
     [('                st.session_state[_kb] = str(r.get("ID", ""))\n                st.rerun()\n',
       '                DL.borrar(r.get("ID"), _autor)\n                st.rerun()\n')]),
    ('⚠️ CAM-07 · se borra un parte que ya acreditó avance', DL,
     [('                if _cr:\n',
       '                if False:\n')]),
    ('CAM-07 · sin saber qué acreditó, se borra', DL,
     [('                    return False, t("It could not be checked what this log credited, so it was not deleted. Try again in a minute.")',
       '                    _cr = []')]),
    ('CAM-13 · el primer parte de las puertas dice 0', SP,
     [('    return suyos + [r for r in vivos if',
       '    return suyos + [r for r in [] if')]),
    ('CAM-13 · cuenta lo que ya se desmarcó', SP,
     [('    vivos = [r for r in creditos(pid) if _num(r.get("Pct")) > 0]',
       '    vivos = creditos(pid)')]),
    ('⚠️ INI-02 · la que no empezó desaparece al pasar su ventana', PU,
     [('and pct < 100 and (pct <= 0 or hoy <= fin):',
       'and pct < 100 and hoy <= fin:')]),
    ('INI-02 · una empezada que se retrasa cuenta como no empezada', PU,
     [('    paradas = [x for x in tocaban if x["avance"] <= 0]',
       '    paradas = list(tocaban)')]),
    ('INI-02 · la que empieza hoy no se dice', OU,
     [('    if d.get("hoy_empieza"):',
       '    if False:')]),
    ('INI-15 · la frase cuenta obras', OU,
     [('          cuenta=sum(int(f["sig"].get("n") or 1) for f in _pa) or None)',
       '          )')]),
    ('INI-15 · el panel solo nombra una', NU,
     [('    if len(_todas) > 1:',
       '    if False:')]),
    ('⚠️ DAT-10 · las pausas viejas se olvidan a los 200 cambios', PJ,
     [('entidad_id=str(pid), limite=None)',
       'entidad_id=str(pid))')]),
    ('⚠️ DAT-12 · la obra sale entregada un día antes', PJ,
     [('today_day, _fin_ex)',
       'today_day, windows)')]),
    ('DAT-12 · el edificio no mira cuándo se terminó', PJ,
     [('        fecha = fecha_terminada(pid) or fecha ',
       '        fecha = fecha ')]),
    ('⚠️ PRB-07 · una cancelada marca la entrega', PJ,
     [('            out["canceladas"].append(nom)\n            continue\n',
       '            out["canceladas"].append(nom)\n')]),
    ('⚠️ PRB-07 · con una cancelada, el edificio nunca llega al 100 %', PJ,
     [('    proys = [p for p in _todos if not es_cancelada(p)]',
       '    proys = list(_todos)')]),
    ('PRB-07 · la cancelada cuenta en la curva', PJ,
     [('        if es_cancelada(p):                       # v772 · PRB-07\n            continue\n',
       '')]),
    ('PRB-07 · el panel no dice cuál no cuenta', PU,
     [('    if proj.get("canceladas"):',
       '    if False:')]),
    ('⚠️ DAT-14 · la línea base ilegible se da por vacía (se pierde la original)', PJ,
     [('        actual = json.loads(str(hay or "").strip() or "{}")          # ilegible',
       '        try:\n            actual = json.loads(str(hay or "").strip() or "{}")\n        except ValueError:\n            actual = {}          # ilegible')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           SP, [('# Lecturas\n', '# Lecturas (control)\n')])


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
