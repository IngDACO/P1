# -*- coding: utf-8 -*-
"""Batería de roturas de v778 (10ª de la auditoría del 22/12/2026: cuentas, sesiones y avisos). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: quien ya no está sigue dentro (o recibiendo), el token del bot a la vista y una
sesión que se cree cerrada y no lo está.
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
G = "verif_v778"
TOPE_S = 900
AU, AUI, AP, CU, SC = "core/auth.py", "core/auth_ui.py", "app.py", "core/chat_ui.py", "core/session_cookie.py"
NO, AL, CR, RD, J = "core/notify.py", "core/alerts.py", "core/credentials.py", "core/resumen_dia.py", "core/jobs.py"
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
    ('⚠️ ACC-03 · cambiar el acceso no corta la sesión', AU,
     [('        cs += _sin_sesion(row)\n',
       '        pass\n')]),
    ('⚠️ ACC-03 · solo desactivar no la corta', AU,
     [('"SI" if activar else "NO", expulsa=not activar)',
       '"SI" if activar else "NO", expulsa=False)')]),
    ('ACC-03 · a mano en la hoja, sigue dentro', AU,
     [('        if not activo(rec):             # v778',
       '        if False:             # v778')]),
    ('ACC-03 · se expulsa a sí mismo', AU,
     [('if expulsa and str(usuario or "").strip().casefold() != _yo:',
       'if expulsa:')]),
    ('ACC-03 · guardar el mismo rol echa a la gente', AU,
     [('_celdas_de_acceso(row, usuario, 3, rol, str(rec.get("Role", "")).strip().lower() != rol)',
       '_celdas_de_acceso(row, usuario, 3, rol)')]),
    ('⚠️ ACC-12 · una empresa con gente se borra', AU,
     [('    if _n["activos"] or _n["obras"]:\n',
       '    if False:\n')]),
    ('ACC-12 · con obras, también', AU,
     [('    if _n["activos"] or _n["obras"]:\n',
       '    if _n["activos"]:\n')]),
    ('⚠️ ACC-12 · sin poder mirar, se borra', AU,
     [('        return False, t("What this company has could not be checked just now, so it was not deleted. Try again in a few seconds.")\n',
       '        _n = {"activos": 0, "obras": 0}\n')]),
    ('⚠️ ACC-13 · el último propietario se baja de rol', AU,
     [('        if rol != "owner" and _ultimo_propietario(lws, rec):\n',
       '        if False:\n')]),
    ('ACC-13 · se desactiva', AU,
     [('        if not activar and _ultimo_propietario(lws, rec):\n',
       '        if False:\n')]),
    ('ACC-13 · se borra', AU,
     [('        if _ultimo_propietario(lws, rec):\n            return False, _es_el_ultimo()\n        try:\n            lws.delete_rows(row)\n',
       '        try:\n            lws.delete_rows(row)\n')]),
    ('ACC-13 · uno inactivo cuenta como otro', AU,
     [('str(r.get("Role", "")).strip().lower() == "owner" and activo(r)) <= 1',
       'str(r.get("Role", "")).strip().lower() == "owner") <= 1')]),
    ('⚠️ ACC-14 · «ana;luis» se admite', AU,
     [('re.fullmatch(r"[\\w.@+-]+", usuario)',
       're.fullmatch(r"[\\w.@+;-]+", usuario)')]),
    ('ACC-15 · el reloj dice qué cuentas hay', AU,
     [('        verify_password(pw, _HASH_DE_NADIE)\n',
       '        pass\n')]),
    ('⚠️ ACC-10 · la cookie no se borra', SC,
     [('f"{_COOKIE}=; max-age=0; path=/; SameSite=Lax; Secure"',
       'f"{_COOKIE}=; path=/; SameSite=Lax; Secure"')]),
    ('ACC-10 · la pantalla de entrada no la borra', AUI,
     [('        if st.session_state.pop("_borrar_cookie", None):      # v778',
       '        if False:      # v778')]),
    ('⚠️ ACC-10 · no se pudo cerrar y se calla', AUI,
     [('        if not _cerrada:\n',
       '        if False:\n')]),
    ('ACC-10 · `end_session` siempre dice que sí', AU,
     [('"→ su próximo login puede salir bloqueado", usuario, e)\n                return False\n',
       '"→ su próximo login puede salir bloqueado", usuario, e)\n')]),
    ('ACC-10 · el reintento cierra la sesión nueva', AU,
     [('                    if row is not None and _token_igual(rec.get("SessionToken", ""), token):\n                        lws.batch_update',
       '                    if row is not None:\n                        lws.batch_update')]),
    ('ACC-10 · se rinde al primer fallo', AU,
     [('logger.warning("auth: cerrar la sesión de %s, otra vez: %s", usuario, type(e).__name__)\n',
       'return\n')]),
    ('⚠️ IAS-03 · el panel no mira la sesión', CU,
     [('    if not _auth.sesion_viva():  ',
       '    if False:  ')]),
    ('IAS-03 · ni vuelve a preguntar', AU,
     [('    if (entrada or _ult) and time.time() - (_ult or 0) > HB_CADA_S:\n',
       '    if entrada and time.time() - (_ult or 0) > HB_CADA_S:\n')]),
    ('IAS-03 · app.py, sin la regla', AP,
     [('if not sesion_viva(entrada=True):',
       'if False:')]),
    ('⚠️ ACC-07 · a una cuenta desactivada se le manda', NO,
     [('    if not rec or not auth.activo(rec):\n',
       '    if not rec:\n')]),
    ('⚠️ ACC-08 · el token, en pantalla', NO,
     [('"detalle": sin_token(e)',
       '"detalle": str(e)')]),
    ('ACC-08 · y en el registro', NO,
     [('logger.warning("notify telegram a %s: %s", usuario, sin_token(e))',
       'logger.warning("notify telegram a %s: %s", usuario, e)')]),
    ('⚠️ IAS-18 · un enlace ajeno sale como de COPEX', AL,
     [('{notify.ajeno(creado_por)}:", notify.ajeno(mensaje),',
       '{notify.ajeno(creado_por)}:", mensaje,')]),
    ('IAS-18 · el aviso a la cuadrilla', AL,
     [('<b>{_p}</b>:", notify.ajeno(mensaje)])',
       '<b>{_p}</b>:", mensaje])')]),
    ('IAS-18 · el resumen de la mañana', RD,
     [('    return [ajeno(x) for x in',
       '    return [x for x in')]),
    ('IAS-18 · la obra asignada', NO,
     [('    nombre = ajeno(prj.get("Name") or prj.get("nombre") or "")\n',
       '    nombre = prj.get("Name") or prj.get("nombre") or ""\n')]),
    ('IAS-18 · el trabajo', J,
     [('    nom = ajeno(" · ".join(x for x in (str(info.get("type") or ""), str(info.get("name") or "")) if x) or jid)\n',
       '    nom = " · ".join(x for x in (str(info.get("type") or ""), str(info.get("name") or "")) if x) or jid\n')]),
    ('⚠️ ACC-11 · la entrada espera al correo', CR,
     [('    if not en_fondo:\n',
       '    if True:\n')]),
    ('⚠️ ACC-11 · dos entradas a la vez, dos veces', CR,
     [('        if str(grupo) in _AVISANDO:\n            return 0 ',
       '        if False:\n            return 0 ')]),
    ('ACC-11 · el sello, al final', CR,
     [('        nuevas = {x[0] for x in suyas} - selladas\n        if nuevas:\n',
       '        nuevas = {x[0] for x in suyas} - selladas\n        if quien == list(por_persona)[-1]:\n            nuevas = {y[0] for v in por_persona.values() for y in v}\n')]),
    ('ACC-11 · con el correo caído se sella', CR,
     [('        if not (rr.get("email") or rr.get("telegram")):\n            continue\n',
       '')]),
    ('ACC-11 · la entrada, en primer plano', AP,
     [('notify_expiring(_g, en_fondo=True)',
       'notify_expiring(_g)')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           AU, [('(la misma regla que el login)."""', '(la misma regla que el login: control)."""')])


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
