# -*- coding: utf-8 -*-
"""Batería de roturas de v777 (9ª de la auditoría del 22/12/2026: el tablero, los trabajos y las rutas). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: alguien en la obra equivocada, unas vacaciones aprobadas pisadas, un trabajo que
desaparece del tablero sin decirlo, un precio pactado que cambia solo y la baja de un compañero a la vista de todos.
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
G = "verif_v777"
TOPE_S = 900
R, RU, J, JU, RT = "core/roster.py", "core/roster_ui.py", "core/jobs.py", "core/jobs_ui.py", "core/route_ui.py"
LU, PU, CT, NU, AU = "core/location_ui.py", "core/projects_ui.py", "core/chat_tools.py", "core/necesita_ui.py", "core/auth.py"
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
    ('⚠️ PLA-03 · la celda, por el nombre de la obra', RU,
     [('op.append((_ep[str(p.get("ID", ""))], str(p.get("ID", ""))))',
       'op.append((str(p.get("Name", "")), str(p.get("ID", ""))))')]),
    ('⚠️ PLA-04 · lo que ya no se ofrece se borra al guardar', RU,
     [('        if _a not in etq_by_val:\n',
       '        if False:\n'),
      ('    _def = [etq_by_val[a] for a in dict.fromkeys(asigs)]\n',
       '    _def = [etq_by_val[a] for a in dict.fromkeys(asigs) if a in etq_by_val]\n')]),
    ('⚠️ PLA-05 · guardar varios días pisa las vacaciones', R,
     [('            if d in (saltados or ()):\n',
       '            if False:\n')]),
    ('PLA-05 · …y no lo dice', RU,
     [('        if ok and (_salt or _no): ',
       '        if False: ')]),
    ('⚠️ PLA-05 · un día de baja se cambia sin confirmar', RU,
     [('or bool(_al_reves) or (_aus and not _seguro)):',
       'or bool(_al_reves)):')]),
    ('⚠️ PLA-06 · la baja de la semana pasada se copia', R,
     [('        if es_ausencia(cel):                # v777',
       '        if False:                # v777')]),
    ('⚠️ PLA-06 · copiar borra unas vacaciones aprobadas', R,
     [('        if con_estado(cel) or separa_marca(c["nota"])[0]:          # v787 · también el que se planificó a pesar de sus vacaciones\n'
       '            out[dk] = cel\n            continue\n',
       '')]),
    ('⚠️ PLA-06 · copiar se lleva los trabajos puestos', R,
     [('        if suyos:\n',
       '        if False:\n')]),
    ('PLA-06 · la copia que falla dice «copied»', R,
     [('    if mal:\n        return False,',
       '    if False:\n        return False,')]),
    ('PLA-06 · «replace» también a quien no pierde nada', RU,
     [('if _con_algo(datos.get(u, {})) and _pierde(datos.get(u), _tras[u])]',
       'if _con_algo(datos.get(u, {})) and datos.get(u) != origen[u]]')]),
    ('PLA-10 · la nota del día se pierde', R,
     [('"i": "", "f": ""}], "nota": cell["nota"]}',
       '"i": "", "f": ""}], "nota": ""}')]),
    ('⚠️ PRA-08 · quitar a alguien borra sus días pasados', PU,
     [('quitados, desde=clock.today(grupo))',
       'quitados)')]),
    ('⚠️ PRA-09 · limpiar que falla devuelve 0', R,
     [('            logger.warning("limpiar_proyecto: %s", e)\n            return None\n',
       '            logger.warning("limpiar_proyecto: %s", e)\n            return 0\n')]),
    ('PRA-09 · y sin poder leer, también', R,
     [('            logger.warning("limpiar_proyecto: el tablero no se pudo leer: %s", e)\n            return None\n',
       '            logger.warning("limpiar_proyecto: el tablero no se pudo leer: %s", e)\n            return 0\n')]),
    ('⚠️ PRA-09 · llenar que falla, como si no hubiera nada', R,
     [('            logger.warning("autopoblar_proyecto: %s", e)\n            return {**vacio, "error": True}\n',
       '            logger.warning("autopoblar_proyecto: %s", e)\n            return vacio\n')]),
    ('PRA-09 · la obra no dice que nadie quedó planificado', PU,
     [('            if r.get("error"):              # ⚠️ v777',
       '            if False:              # ⚠️ v777')]),
    ('PRA-09 · ni quién sigue en ella', PU,
     [('            if n is None:\n                raise R.SinTablero()\n',
       '')]),
    ('PRA-09 · «0 day(s) freed» en la obra', PU,
     [('    if n is None:                            # v777 · PRA-09\n',
       '    if False:                            # v777 · PRA-09\n')]),
    ('PRA-09 · …y en el Radar', RU,
     [('    if n is None:                           # v777',
       '    if False:                           # v777')]),
    ('PRA-09 · pausar no dice que el tablero sigue igual', PU,
     [('            if _n is None:                   # v777',
       '            if False:                   # v777')]),
    ('PRA-16 · la obra en pausa se planifica', PU,
     [('[] if cierre or _sigue_parada else nuevos',
       '[] if cierre else nuevos')]),
    ('⚠️ PLA-07 · guardar una nota borra la cotización', JU,
     [('    if actual and _def not in sid and abs(float(precio)',
       '    if False and _def not in sid and abs(float(precio)'),
      ('    if _de_cot:                                    # otro',
       '    if False:                                    # otro')]),
    ('⚠️ PLA-07 · otro importe: sin cotización ni coste', JU,
     [('    if _de_cot:                                    # otro',
       '    if False:                                    # otro')]),
    ('⚠️ PLA-07 · el catálogo recalcula el precio pactado', JU,
     [('        _pactado = bool(actual) and actual.get("catalogo_id") == el and',
       '        _pactado = False and actual.get("catalogo_id") == el and')]),
    ('PLA-07 · la ficha manda siempre el precio', JU,
     [('            if _px is not None:\n                cambios',
       '            if True:\n                cambios')]),
    ('⚠️ PLA-08 · crear no mira si llegó al tablero', J,
     [('            mal = bool(r.get("error"))\n',
       '            mal = False\n')]),
    ('⚠️ PLA-08 · reprogramar quita y luego pone', J,
     [('quitar_desde=hoy if quitar else None)',
       'quitar_desde=None) if not quitar else (R.limpiar_proyecto(grupo, jid, desde=hoy), R.anadir_trabajo(grupo, jid, crew, d1, d2, a, b))[1]')]),
    ('PLA-08 · la pantalla se lo calla', JU,
     [('    for _x in avisos:                                   # v777',
       '    for _x in ():                                   # v777')]),
    ('PLA-08 · añadir no quita lo de antes', R,
     [('                if _tq:\n',
       '                if False:\n')]),
    ('⚠️ PLA-14 · un trabajo nuevo no avisa', J,
     [('    if crew and d1 and est in (PROGRAMADO, EN_CURSO):\n        avisar_cuadrilla(',
       '    if False:\n        avisar_cuadrilla(')]),
    ('PLA-14 · cada guardado avisa a todos', J,
     [('if _antes[0] and _antes != _ahora_ else ())',
       'if _antes[0] else ())')]),
    ('PLA-14 · quien sale no se entera', J,
     [('        avisar_cuadrilla(g, jid, _info(job), (), _sale if d1 else _crew0, _antes)\n',
       '')]),
    ('⚠️ PLA-14 · cancelado, sin aviso', J,
     [('avisar_cuadrilla(g, jid, dict(_info(job), cancelado=True), (), cuadrilla(job),',
       'avisar_cuadrilla(g, jid, dict(_info(job), cancelado=True), (), (),')]),
    ('PLA-14 · avisa de lo que ya pasó', J,
     [('    if not d1 or (d2 or d1) < clock.today(grupo).isoformat():\n',
       '    if not d1:\n')]),
    ('PLA-14 · puesto desde el tablero, sin aviso', J,
     [('        if _ok and usuario_campo and na:\n',
       '        if False:\n')]),
    ('PLA-14 · una obra desde el tablero, sin aviso', RU,
     [('    if ok and nuevo:\n',
       '    if False:\n')]),
    ('PLA-14 · …o cada vez que se guarda', RU,
     [('    if ok and nuevo:\n',
       '    if ok:\n')]),
    ('⚠️ PLA-11 · quien ya no entra, en el tablero', RU,
     [('                and (auth.activo(u) or any(',
       '                and (True or any(')]),
    ('PLA-11 · con algo puesto, desaparece', RU,
     [('or any(R.celda_items(datos or {}, str(u.get("User", "")), d) for d in R.DIAS_TODOS))]',
       ')]')]),
    ('PLA-11 · sin decir que ya no está activo', RU,
     [('        if not auth.activo(u):\n            out[',
       '        if False:\n            out[')]),
    ('⚠️ PLA-11 · «Assign» lo sugiere', RU,
     [('        staff = _activos(staff)                      # PLA-11\n',
       '')]),
    ('PLA-11 · la cuadrilla de una obra, también', PU,
     [('if str(u.get("Role", "")) == "field" and auth.activo(u)]',
       'if str(u.get("Role", "")) == "field"]')]),
    ('⚠️ PLA-12 · la entrega de las 07:00, la última', RT,
     [('    if con:\n',
       '    if False:\n'),
      ('    rest = [p for p in paradas if not str(p.get("ini") or "").strip()]\n',
       '    rest = list(paradas)\n')]),
    ('PLA-12 · «9:30» detrás de «11:30»', RT,
     [('key=lambda p: str(p["ini"]).strip().zfill(5))',
       'key=lambda p: str(p["ini"]).strip())')]),
    ('PLA-12 · la hora no llega del tablero', RT,
     [('out.append(dict(p, _ini=str(a.get("ini") or "")))',
       'out.append(dict(p))')]),
    ('⚠️ PLA-13 · un corte de red se guarda 24 h', LU,
     [('        raise SinServicio() from None\n\n\ndef _nominatim',
       '        return []\n\n\ndef _nominatim'),
      ('        raise SinServicio() from None\n\n\ndef geocode_candidates',
       '        return []\n\n\ndef geocode_candidates')]),
    ('PLA-13 · la cuota de Google, como «no existe»', LU,
     [('        elif j.get("status") != "ZERO_RESULTS":\n',
       '        elif False:\n')]),
    ('PLA-13 · se pide en cada pasada', LU,
     [('    if _f and time.monotonic() - _f[0] < _REINTENTO_S:\n        return list(_f[1])\n',
       '')]),
    ('⚠️ PLA-15 · la baja de un compañero, a la vista', RU,
     [('            if not _mio:        # v787',
       '            if False:        # v787')]),
    ('PLA-15 · ni ella ve la suya', RU,
     [('            if not _mio:        # v787',
       '            if True:        # v787')]),
    ('⚠️ PLA-16 · la noche no choca con nada', RU,
     [('    a2, b2 = a2 + (1440 if a2 <= a1 else 0), b2 + (1440 if b2 <= b1 else 0)\n',
       '')]),
    ('PLA-16 · «Assign» con las horas al revés', RU,
     [('        if _franja_mal(ini, fin):  ',
       '        if False:  ')]),
    ('PLA-16 · la celda, también', RU,
     [('            _al_reves.append(R.etiqueta_de(_v, tidx))\n',
       '')]),
    ('PLA-19 · un solo enlace para 14 paradas', RT,
     [('MAX_PARADAS = 10 ',
       'MAX_PARADAS = 99 ')]),
    ('⚠️ PLA-19 · el segundo tramo se salta una', RT,
     [('        i += n if desde_actual else n - 1 ',
       '        i += n + 1 if desde_actual else n - 1 ')]),
    ('PLA-20 · dos «Mei Chen» iguales en la ruta', RT,
     [('        nom = _et.get(usr) or _nom_f\n',
       '        nom = _nom_f\n')]),
    ('PLA-21 · lo cerrado no se reabre', J,
     [('permitido=(HECHO, CERRADO))',
       'permitido=(HECHO,))')]),
    ('PLA-21 · y la factura, sin avisar', JU,
     [('            if ok and _cerrado and _facturado(jid, grupo) > 0: ',
       '            if False: ')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           R, [('(un estado, no una obra)."""', '(un estado, no una obra: control)."""')])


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
