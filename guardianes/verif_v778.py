# -*- coding: utf-8 -*-
"""v778 · 10ª de la auditoría del 22/12/2026: cuentas, sesiones y avisos.

ACC-03 desactivar a alguien, cambiarle la clave, el rol o la empresa corta lo que tenga abierto. ACC-07 a una cuenta desactivada no se
le manda nada. ACC-08 el token del bot no sale en pantalla ni en el registro. ACC-10 «Sign out» cierra de verdad. ACC-11 un correo por
persona, en un hilo y sellado al salir. ACC-12 una empresa con gente u obras no se borra. ACC-13 el último propietario. ACC-14 el
usuario, sin «;» ni «|». ACC-15 el reloj no dice qué cuentas hay. IAS-03 el panel del asistente también mira la sesión. IAS-18 lo que
escribe una persona no pasa por una etiqueta de la app. Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import logging
import os
import re
import sys
import threading
import time
from datetime import timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import streamlit as st                                                        # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MAESTRO, MUNDO, limpia_caches, monta, soy         # noqa: E402

fallos, n = [], 0


def chk(q, bien, det=""):
    global n
    n += 1
    print(("  ok   " if bien else "  FALLO ") + q + ("" if bien else "  -> %s" % (str(det)[:700],)))
    if not bien:
        fallos.append(q)


def fuente(rel):
    with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
        return f.read()


def textos(at):
    return " ".join([str(e.value) for e in at.exception]
                    + [str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)])


from core import alerts as AL, auth, chat_ui as CU, clock, credentials as CR, jobs as J, notify, projects as P, resumen_dia as RD, session_cookie as SC  # noqa: E402

L = {}


def mundo(*mas):
    """El mundo falso, con más cuentas y las cinco con la contraseña «Clave-1234»."""
    global L
    L = monta()
    soy("dueno", "owner", "")
    h = L[MAESTRO].h["Login"]
    i = auth.LOGIN_HEADERS.index
    for g in mas:
        h.filas.append([str(dict({"Role": "administrator", "Active": "SI", "Group": "empA", "Name": g["User"], "Email": g["User"] + "@prueba.com"}, **g).get(c, "")) for c in auth.LOGIN_HEADERS])
    for f in h.filas:
        f[i("Password")] = _HASH
    with auth._HB_LOCK:
        auth._HB.clear()
    limpia_caches()


def fila(u):
    return next(d for d in L[MAESTRO].h["Login"].dicts() if d["User"] == u)


def dentro(u):
    """Abre la sesión de esa persona y devuelve su token."""
    ok, tok = auth.start_session(u)
    assert ok, tok
    limpia_caches()
    return tok


_HASH = auth.hash_password("Clave-1234", iterations=1000)
_env = {"mail": [], "tg": []}


def _mail(to, asunto, html):
    _env["mail"].append((to, asunto, html))
    return True


notify.send_email, notify.email_configured = _mail, lambda: True
notify.telegram_configured = lambda: False

# ═══════════════════ A · las cuentas ═══════════════════
print("\n== A · ACC-03 · cortar lo que esté abierto ==")
for _q, _hace, _dato in (("desactivar a alguien", lambda: auth.set_active("ofia", False), ("Active", "NO")),
                         ("cambiarle el rol", lambda: auth.set_role("ofia", "field"), ("Role", "field")),
                         ("cambiarle la empresa", lambda: auth.set_group("ofia", "empB"), ("Group", "empB")),
                         ("cambiarle la contraseña", lambda: auth.set_password("ofia", "Otra-Clave-9"), None)):
    mundo()
    _tk = dentro("ofia")
    _otro = dentro("ana")
    chk("(con la sesión abierta, el heartbeat la da por buena y la cookie la restaura)", auth.heartbeat("ofia", _tk) and auth.validate_session("ofia", _tk).get("usuario") == "ofia")
    _n0 = len(MUNDO.escrito)
    _ok, _m = _hace()
    chk("⚠️ ACC-03 · %s corta su sesión, y la cookie ya no vale" % _q, _ok and not auth.heartbeat("ofia", _tk) and auth.validate_session("ofia", _tk) == {} and (not _dato or fila("ofia")[_dato[0]] == _dato[1]), (_ok, _m, fila("ofia")))
    chk("…en UNA escritura, y sin tocar la de los demás", len(MUNDO.escrito) - _n0 == 1 and MUNDO.escrito[-1][0] == "Login", MUNDO.escrito[_n0:])
    chk("…(la de Ana sigue)", auth.heartbeat("ana", _otro))
chk("⚠️ …y con la clave nueva se entra; con la vieja, no", auth.verify_login("ofia", "Otra-Clave-9")["ok"] and not auth.verify_login("ofia", "Clave-1234")["ok"])
mundo()
_tk = dentro("ofia")
auth.set_active("ofia", False)
auth.set_active("ofia", True)
chk("⚠️ …y al reactivarlo no revive lo que tenía abierto: entra otra vez con su contraseña", auth.validate_session("ofia", _tk) == {} and not auth.heartbeat("ofia", _tk))
mundo()
_tk = dentro("ofia")
_i = auth.LOGIN_HEADERS.index("Active")
next(f for f in L[MAESTRO].h["Login"].filas if f[0] == "ofia")[_i] = "NO"
limpia_caches()
chk("⚠️ …y si se desactiva a mano en la hoja, el heartbeat también la saca", not auth.heartbeat("ofia", _tk))
mundo()
_tk = dentro("dueno")
_ok, _m = auth.set_password("dueno", "Otra-Clave-9")
chk("quien cambia su propia contraseña no se expulsa a sí mismo", _ok and auth.heartbeat("dueno", _tk), _m)
_tk = dentro("ofia")
_ok, _m = auth.set_role("ofia", "administrator")
_ok2, _m2 = auth.set_active("ofia", True)
_ok3, _m3 = auth.set_group("ofia", "empA")
chk("…y «guardar» lo que ya tenía no echa a nadie", _ok and _ok2 and _ok3 and auth.heartbeat("ofia", _tk), (_m, _m2, _m3))
chk("lo que dice, en inglés", "desactivado" not in fuente("core/auth.py").split("def set_active")[1][:1600] and "can sign in again" in _m2, _m2)

print("\n== B · ACC-12/13/14/15 ==")
mundo()
_ok, _m = auth.delete_group("empA")
chk("⚠️ ACC-12 · una empresa con gente activa u obras no se borra, y dice cuánta", not _ok and "3 active account(s)" in _m and "1 project(s)" in _m and [d["Group"] for d in L[MAESTRO].h["Groups"].dicts()] == ["empA", "empB"], _m)
for _u in ("ofia", "ana", "bob"):
    auth.set_active(_u, False)
_ok, _m = auth.delete_group("empA")
chk("…ni solo con obras", not _ok and "0 active account(s)" in _m and "1 project(s)" in _m, _m)
L[LA].h["Projects"].filas.clear()
limpia_caches()
MUNDO.sueltas_caidas = {"Projects"}
MUNDO.lote_caido = True
_ok, _m = auth.delete_group("empA")
MUNDO.sano()
chk("⚠️ …si no se puede mirar qué tiene, no se borra", not _ok and "could not be checked" in _m, _m)
limpia_caches()
_ok, _m = auth.delete_group("empA")
chk("…vacía, sí", _ok and [d["Group"] for d in L[MAESTRO].h["Groups"].dicts()] == ["empB"], _m)

mundo()
_r = [auth.set_role("dueno", "field"), auth.set_active("dueno", False), auth.delete_user("dueno")]
chk("⚠️ ACC-13 · el último propietario activo no se puede quitar por ninguna de las tres vías", all(not ok and "only active owner" in m for ok, m in _r) and fila("dueno")["Role"] == "owner" and fila("dueno")["Active"] == "SI", _r)
mundo({"User": "socio", "Role": "owner", "Group": ""}, {"User": "viejo", "Role": "owner", "Group": "", "Active": "NO"})
chk("…con otro activo, sí", auth.set_role("dueno", "field")[0] and fila("dueno")["Role"] == "field")
chk("…y uno inactivo no cuenta como otro", not auth.set_active("socio", False)[0] and auth.delete_user("viejo")[0])

mundo()
_r = {u: auth.add_user(u, "Clave-1234", "field", grupo="empA")[0] for u in ("ana;luis", "ana|luis", "ana luis", "ana(2)", "a,b", "josé.p-1_x@y", "maría")}
chk("⚠️ ACC-14 · «ana;luis» no se admite (se creaba y no veía ninguna obra), ni «|» (la sesión no se restauraba)", [u for u, ok in _r.items() if ok] == ["josé.p-1_x@y", "maría"], _r)

_ver, _vez = auth.verify_password, []
auth.verify_password = lambda pw, h: _vez.append(h) or _ver(pw, h)
try:
    mundo()
    _a, _b = auth.verify_login("noexiste", "x"), auth.verify_login("ana", "x")
finally:
    auth.verify_password = _ver
chk("⚠️ ACC-15 · con una cuenta que no existe se hace el mismo trabajo: una comprobación de contraseña, igual de cara", len(_vez) == 2 and _vez[0].split("$")[:2] == auth.hash_password("x").split("$")[:2] and _a == _b, (_vez, _a, _b))

# ═══════════════════ C · salir ═══════════════════
print("\n== C · ACC-10 · «Sign out» ==")
_GS = '''
import streamlit as st
from core import auth, auth_ui, incrustar, session_cookie, flash
_e = st.session_state.setdefault("esc", [])
_i = incrustar.script
incrustar.script = lambda h, *a, **k: _e.append(h)
try:
    if "auth" not in st.session_state:
        flash.mostrar()
        if st.session_state.pop("_borrar_cookie", None):
            session_cookie.clear()
    else:
        auth_ui.render_sign_out()
finally:
    incrustar.script = _i
'''


def sale():
    at_ = AppTest.from_string(_GS, default_timeout=120)
    at_.session_state["auth"] = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "token": _tk}
    at_.run()
    at_.button(key="logout_btn").click().run()
    return at_


mundo()
_tk = dentro("ofia")
at = sale()
chk("al salir se vacía el token y se borra la cookie, en la pantalla de entrada (una pasada que termina)", "auth" not in at.session_state and fila("ofia")["SessionToken"] == "" and any("max-age=0" in x and SC._COOKIE in x for x in at.session_state["esc"]) and not at.warning,
    (fila("ofia")["SessionToken"], at.session_state["esc"], textos(at)))
chk("…la pantalla de entrada es la que la borra", re.search(r'if st\.session_state\.pop\("_borrar_cookie", None\):[^\n]*\n\s+from core import session_cookie\n\s+session_cookie\.clear\(\)', fuente("core/auth_ui.py")) and "m.delete(" not in fuente("core/session_cookie.py"))
mundo()
_tk = dentro("ofia")
_cf, _llam = auth.cerrar_en_fondo, []
auth.cerrar_en_fondo = lambda *a, **k: _llam.append(a)
MUNDO.no_escribe = {"Login"}
try:
    at = sale()
finally:
    auth.cerrar_en_fondo = _cf
MUNDO.sano()
chk("⚠️ ACC-10 · si la hoja no contesta, aquí se sale igual (cookie fuera), se DICE y se sigue intentando", "auth" not in at.session_state and any("max-age=0" in x for x in at.session_state["esc"]) and "signed out on this device" in textos(at) and _llam == [("ofia", _tk)], (textos(at), _llam))
chk("(la cuenta seguía abierta)", fila("ofia")["SessionToken"] == _tk)
_sl = time.sleep
_dormido = []
time.sleep = lambda s: _dormido.append(s) or (MUNDO.sano() if len(_dormido) == 2 else None)
MUNDO.sueltas_caidas = {"Login"}
try:
    auth.cerrar_en_fondo("ofia", _tk, esperas=(3, 10, 30))
    for _t in threading.enumerate():
        if _t.name == "cerrar-sesion":
            _t.join(10)
finally:
    time.sleep = _sl
    MUNDO.sano()
chk("⚠️ …y a la segunda, ya con la hoja, la cierra", fila("ofia")["SessionToken"] == "" and _dormido == [3, 10], (fila("ofia")["SessionToken"], _dormido))
_tk2 = dentro("ofia")
time.sleep = lambda s: None
try:
    auth.cerrar_en_fondo("ofia", _tk, esperas=(1,))
    for _t in threading.enumerate():
        if _t.name == "cerrar-sesion":
            _t.join(10)
finally:
    time.sleep = _sl
chk("…y si entre tanto volvió a entrar, su sesión nueva no se toca", fila("ofia")["SessionToken"] == _tk2)
chk("`end_session` dice si lo consiguió", auth.end_session("ofia", _tk2) is True and auth.end_session("nadie", "x") is True)

# ═══════════════════ D · el panel del asistente ═══════════════════
print("\n== D · IAS-03 · la sesión, también en el panel ==")
_GC = '''
import streamlit as st
from core import chat_ui as CU, chat_agent
chat_agent.get_chat_response = lambda **k: st.session_state.setdefault("preguntas", []).append(k["user_message"]) or "respuesta"
CU.recordar = CU.memorizar = CU.recoger_lo_cortado = lambda *a, **k: None
CU.atender = lambda: st.session_state.setdefault("atendidas", []).append(1)
st.session_state["pasadas"] = st.session_state.get("pasadas", 0) + 1
if st.session_state["pasadas"] <= 3:
    CU.conversacion("administrator", "empA")
'''


def panel(veredicto, **ss_):
    with auth._HB_LOCK:
        auth._HB.clear()
        if veredicto is not None:
            auth._HB[("ofia", "tk")] = {"hilo": None, "ok": veredicto, "t": time.time()}
    a = AppTest.from_string(_GC, default_timeout=120)
    a.session_state["auth"] = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "token": "tk"}
    for k, v in ss_.items():
        a.session_state[k] = v
    return a.run()


_hf, _lanz = auth.heartbeat_en_fondo, []
auth.heartbeat_en_fondo = lambda *a, **k: _lanz.append(a)
try:
    at = panel(False)
    chk("⚠️ IAS-03 · expulsado de su cuenta: el panel no atiende ni una tarjeta, pide la pasada entera (que expulsa)", "atendidas" not in at.session_state and at.session_state["pasadas"] > 1, dict(p=at.session_state["pasadas"]))
    at = panel(True)
    chk("con la sesión buena, como siempre", at.session_state["atendidas"] == [1] and at.session_state["pasadas"] == 1 and _lanz == [], _lanz)
    at = panel(None, _hb_last=time.time() - 60)
    chk("⚠️ …y si hace más de 50 s, pregunta otra vez aunque la página no corra", _lanz == [("ofia", "tk")] and time.time() - at.session_state["_hb_last"] < 30, _lanz)
    _lanz.clear()
    mundo()
    st.session_state["auth"] = {"usuario": "ofia", "token": "tk"}
    st.session_state.pop("_hb_last", None)
    _r = (auth.sesion_viva(), list(_lanz), auth.sesion_viva(entrada=True), list(_lanz), auth.sesion_viva(entrada=True), len(_lanz))
    chk("la entrada lanza el primero, y no otro hasta los 50 s", _r == (True, [], True, [("ofia", "tk")], True, 1), _r)
finally:
    auth.heartbeat_en_fondo = _hf
_ap = fuente("app.py")
chk("app.py usa la MISMA regla (y no la suya)", "if not sesion_viva(entrada=True):" in _ap and "heartbeat_en_fondo" not in _ap and "the office changed its access" in _ap)

# ═══════════════════ E · los avisos ═══════════════════
print("\n== E · ACC-07/08/11 IAS-18 · los avisos ==")
mundo({"User": "exadmin", "Active": "NO"}, {"User": "exdueno", "Role": "owner", "Group": "", "Active": "NO"})
_env["mail"].clear()
AL.create_alert, _ca = (lambda *a, **k: (True, "ALR-1")), AL.create_alert
AL.report_problem("PRJ-0001", "empA", 'se movió <a href="https://malo.invalid/x">Open COPEX</a> y <b>esto', "Ana <b>", "Torre <A>")
_a = [x[0] for x in _env["mail"]]
chk("⚠️ ACC-07 · a la oficina que está, no a quien se fue", sorted(_a) == ["dueno@prueba.com", "ofia@prueba.com"], _a)
_h = _env["mail"][0][2]
chk("⚠️ IAS-18 · un enlace escrito en un aviso no sale como enlace de COPEX, ni una etiqueta sin cerrar", "malo.invalid" in _h and "<a " not in _h and _h.count("<b>") == _h.count("</b>") and "‹a href=" in _h, _h)
chk("…y las etiquetas de la app siguen", "<b>" in _h)
_env["mail"].clear()
notify.notify_user("exadmin", "x", ["y"])
chk("⚠️ ACC-07 · …por ninguna vía: se mira al mandar", _env["mail"] == [])
AL.notify_change("PRJ-0001", "empA", '<a href="https://malo.invalid">x</a>', "ofia", ["ana"], "Torre")
AL.create_alert = _ca
chk("…lo que la oficina escribe a la cuadrilla, igual", _env["mail"] and "<a " not in _env["mail"][-1][2], _env["mail"][-1:])
chk("…el resumen de la mañana, también", RD.como_texto({"titular": "<b>x", "puntos": [{"texto": '<a href="https://m.invalid">y</a>'}]}) == ["‹b›x", '• ‹a href="https://m.invalid"›y‹/a›'], RD.como_texto({"titular": "<b>x", "puntos": [{"texto": '<a href="https://m.invalid">y</a>'}]}))
_env["mail"].clear()
notify.notify_assignment("ana", {"Name": "<b>Torre", "Client": "<i>C", "Location": "1 George St <x>"})
_h = _env["mail"][0][2]
chk("…y el de una obra asignada, con el enlace al mapa que pone la app", "‹b›Torre" in _h and "‹i›C" in _h and 'href="https://www.google.com/maps' in _h, _h)
_d1 = (clock.today("empA") + timedelta(days=2)).isoformat()
_env["mail"].clear()
J.avisar_cuadrilla("empA", "JOB-0001", {"name": "<b>Rails", "type": "Delivery", "where": "1 George St"}, ["ana"], (), (_d1, _d1, "07:00", "09:00"))
_h = _env["mail"][0][2]
chk("…y el de un trabajo", "‹b›Rails" in _h and _h.count("<b>") == _h.count("</b>") and "maps" in _h, _h)

_TOK, _reg = "123456:TOKEN-SECRETO", []


class _H(logging.Handler):
    def emit(self, r):
        _reg.append(r.getMessage())


_hh = _H()
logging.getLogger("core.notify").addHandler(_hh)
import requests                                                               # noqa: E402
_sg, _tc, _rg, _rp = notify._sec, notify.telegram_configured, requests.get, requests.post


def _cae(url, *a, **k):
    raise requests.ConnectionError("HTTPSConnectionPool: Max retries exceeded with url: " + url)


notify._sec = lambda k, d="": _TOK if k == "TELEGRAM_BOT_TOKEN" else _sg(k, d)
notify.telegram_configured, requests.get, requests.post = (lambda: True), _cae, _cae
try:
    _d = notify.telegram_diagnostico("c1")
    mundo()
    _i = auth.LOGIN_HEADERS.index("TelegramChatID")
    next(f for f in L[MAESTRO].h["Login"].filas if f[0] == "ana")[_i] = "999"
    limpia_caches()
    _r = notify.notify_user("ana", "x", ["y"])
finally:
    notify._sec, notify.telegram_configured, requests.get, requests.post = _sg, _tc, _rg, _rp
    logging.getLogger("core.notify").removeHandler(_hh)
chk("⚠️ ACC-08 · sin conexión con Telegram, la pantalla dice qué clase de fallo es y nunca el token", _d["motivo"] == "error" and _d["detalle"] == "ConnectionError" and "TOKEN" not in str(_d), _d)
chk("⚠️ …ni queda en el registro", len(_reg) == 2 and not any("TOKEN" in x or "api.telegram" in x for x in _reg) and _r == {"email": True, "telegram": False}, _reg)

# ACC-11
_hoy = clock.today("empA")
_cr = lambda i, u, dd, ult="": {"ID": "CRED-%d" % i, "Group": "empA", "User": u, "Type": "Ticket %d" % i, "ExpiryDate": (_hoy + timedelta(days=dd)).isoformat(), "LastNotice": ult}   # noqa: E731


def creds(*cs):
    mundo({"User": "exadmin", "Active": "NO"})
    L[LA].pon(CR.SHEET, CR.HEADERS, *cs)
    soy("ofia")
    limpia_caches()
    _env["mail"].clear()


creds(_cr(1, "ana", 5), _cr(2, "ana", -2), _cr(3, "bob", 20), _cr(4, "bob", 90), _cr(5, "bob", 3, (_hoy - timedelta(days=4)).isoformat()))
_n = CR.notify_expiring("empA")
_por = {}
for to, asunto, h in _env["mail"]:
    _por.setdefault(to.split("@")[0], []).append((asunto, h))
chk("⚠️ ACC-11 · UN correo por persona con todas las suyas (eran uno por credencial y destinatario)", {k: len(v) for k, v in _por.items()} == {"ofia": 1, "dueno": 1, "ana": 1, "bob": 1} and _n == 3, {k: [a for a, _h in v] for k, v in _por.items()})
chk("…la oficina, las tres; Ana, las suyas; la que se avisó hace 4 días, no", all("Ticket %d" % i in _por["ofia"][0][1] for i in (1, 2, 3)) and "Ticket 5" not in _por["ofia"][0][1] and "3 credentials" in _por["ofia"][0][0]
    and "Ticket 1" in _por["ana"][0][1] and "Ticket 2" in _por["ana"][0][1] and "Ticket 3" not in _por["ana"][0][1] and "expires in 20 d" in _por["bob"][0][0], _por["bob"])
_sel = {d["ID"]: d["LastNotice"] for d in L[LA].h[CR.SHEET].dicts()}
chk("…y selladas", [_sel["CRED-%d" % i] for i in (1, 2, 3, 4)] == [_hoy.strftime(CR.FMT_FECHA)] * 3 + [""], _sel)
_env["mail"].clear()
chk("…la entrada siguiente no manda nada", CR.notify_expiring("empA") == 0 and _env["mail"] == [], _env["mail"])

creds(_cr(1, "ana", 5), _cr(3, "bob", 20))
_orden, _bu = [], L[LA].h[CR.SHEET].batch_update
L[LA].h[CR.SHEET].batch_update = lambda *a, **k: (_orden.append("sello"), _bu(*a, **k))[1]
_ev = threading.Event()


def _lento(to, asunto, html):
    _orden.append(to.split("@")[0])
    _ev.wait(5)
    return _mail(to, asunto, html)


notify.send_email = _lento
_t0 = time.time()
_n = CR.notify_expiring("empA", en_fondo=True)
_tardo = time.time() - _t0
_n2 = CR.notify_expiring("empA", en_fondo=True)                      # otra pestaña entra a la vez
_ev.set()
for _t in threading.enumerate():
    if _t.name == "vencimientos":
        _t.join(20)
notify.send_email = _mail
chk("⚠️ ACC-11 · al entrar no se espera al correo", _tardo < 2 and _n == 0, _tardo)
chk("⚠️ …dos entradas a la vez no mandan dos veces, y lo enviado se sella en cuanto sale el primero", sorted(x for x in _orden if x != "sello") == ["ana", "bob", "dueno", "ofia"] and _orden.index("sello") == 1 and not CR._AVISANDO, _orden)
creds(_cr(1, "ana", 5))
notify.send_email = lambda *a: (_ for _ in ()).throw(OSError("contraseña revocada"))
_n = CR.notify_expiring("empA")
notify.send_email = _mail
chk("con el correo caído no se sella (se mandará)", _n == 0 and L[LA].h[CR.SHEET].dicts()[0]["LastNotice"] == "", L[LA].h[CR.SHEET].dicts())
chk("la entrada la lanza en segundo plano", "_cred.notify_expiring(_g, en_fondo=True)" in _ap)

print("\n=== %d comprobaciones, %d fallos ===" % (n, len(fallos)))
for f in fallos:
    print("  · " + f)
sys.exit(1 if fallos else 0)
