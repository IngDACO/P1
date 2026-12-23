# -*- coding: utf-8 -*-
"""v783 · Lo visto al reconectar Xero el 24/12/2026 en producción.

1. El botón PRINCIPAL con el ratón encima: la regla del tema ponía la letra en AZUL y su fondo ya es azul (1,9:1).
2. Al (re)conectar, se dice que la organización tiene que estar abierta en Xero ANTES: con la demo reiniciada, Xero no
   ofrece ninguna y «Allow access» sale en gris.
3. Tras reconectar, no se manda a quitar en Xero la organización que Xero ya había dicho que no existe.
4. La cuenta del banco guardada sin decir de qué organización es (antes de v773) no vale para la conectada.

Sin red ni escrituras: Xero y la hoja, sustituidos; lo real se guarda al principio y se devuelve (trampa 48).
"""
import contextlib
import os
import re
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
FALLOS, N_OK = [], [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


import streamlit as st                                                         # noqa: E402
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import contable, theme, xero as X                                    # noqa: E402

_REAL = {(m, n): getattr(m, n) for m, n in (
    (X, "estado"), (X, "_http"), (X, "_ws"), (X, "_leer"), (X, "_escribe"), (X, "_cifra"), (X, "_pide_token"),
    (X, "verifica_state"), (X, "_invalida"), (X, "configuracion"), (X, "url_autorizacion"), (contable, "mapa"))}


def devuelve():
    for (m, n), f in _REAL.items():
        setattr(m, n, f)


print("\n1. El botón principal, con el ratón encima, se lee")


def css_del_tema() -> str:
    """El estilo tal como llega al navegador (no el fuente: es una f-string)."""
    dicho, md = [], st.markdown
    st.markdown = lambda x, *a, **k: dicho.append(str(x))
    try:
        theme.inject()
    finally:
        st.markdown = md
    return "\n".join(dicho)


def reglas(css: str) -> list:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(s.strip(), d) for s, d in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def partido(sel: str) -> list:
    """Los selectores de una regla: por comas, menos las que van entre paréntesis."""
    out, prof = [""], 0
    for c in sel:
        prof += (c == "(") - (c == ")")
        if c == "," and not prof:
            out.append("")
        else:
            out[-1] += c
    return [x.strip() for x in out]


EXCLUYE = re.compile(r":not\((?::where\()?\[data-testid=\"stBaseButton-primary\"\]\)?\)")


LETRA = re.compile(r"(?:^|[;\s])color\s*:\s*(#[0-9a-fA-F]{6})")         # la LETRA: `border-color` no cuenta


def azules_encima(css: str) -> list:
    """Los selectores que, con el ratón encima, ponen la LETRA de cualquier botón en un azul de la marca, el principal
    incluido. Los de un sitio concreto (`st-key-…`) dicen su propio color y no cuentan."""
    malos = []
    for sel, dec in reglas(css):
        m = LETRA.search(dec)
        if not m or m.group(1).lower() not in (theme.AZUL.lower(), theme.AZUL_OSC.lower()):
            continue
        malos += [s for s in partido(sel) if ":hover" in s and "button" in s and "st-key-" not in s and not EXCLUYE.search(s)]
    return malos


_css = css_del_tema()
_hov = [(s, d) for s, d in reglas(_css) if '[data-testid="stButton"] button' in s and ":hover" in s]
chk("la sonda lee el estilo de verdad, y la regla de los botones está", len(_css) > 5000 and len(_hov) == 1, (len(_css), _hov))
_viejo = '[data-testid="stButton"] button:hover { border-color: %s; color: %s; }' % (theme.AZUL, theme.AZUL)
chk("…y ve el fallo cuando está (la regla de antes)", len(azules_encima(_css + _viejo)) == 1, azules_encima(_css + _viejo))
chk("⚠️ ninguna regla pone azul la letra del botón principal", azules_encima(_css) == [], azules_encima(_css))
chk("los demás siguen encendiéndose en azul", _hov and (m := LETRA.search(_hov[0][1])) and m.group(1) == theme.AZUL, _hov)
chk("la excepción no pesa: las reglas de los indicadores siguen ganando a esta", _hov and ":not(:where(" in _hov[0][0], _hov)

print("\n2. Al (re)conectar: antes, la organización abierta en Xero")
PANT = r'''
import streamlit as st
from core import xero_ui as XU, xero as X
X.configuracion = lambda: {"ok": True, "faltan": [], "problemas": [], "redirect": "https://x/"}
X.estado = lambda g: {"conectada": False, "estado": st.session_state["_EST"], "tenant": "Demo", "tenant_id": "",
                      "short_code": "", "por": "", "desde": ""}
X.url_autorizacion = lambda g, u: "https://login.xero.com/x"
st.session_state.setdefault("auth", {"usuario": "admin2", "rol": "administrator", "grupo": "G"})
XU.render_conexion("G")
'''
for _e in (X.RECONECTAR, X.CADUCADA, ""):
    a = AppTest.from_string(PANT, default_timeout=60)
    a.session_state["_EST"] = _e
    a.run()
    _pies = [str(c.value) for c in a.caption]
    _p = next((c for c in _pies if "open the organisation in Xero first" in c), "")
    chk("⚠️ con la conexión «%s»: qué hacer si «Allow access» sale en gris, y con la demo" % (_e or "sin hacer"),
        not a.exception and "You have no organisation setup" in _p and "Try the Demo Company" in _p and len(a.get("link_button")) == 1,
        (_pies, [e.value for e in a.exception][:1]))
devuelve()

print("\n3. Tras reconectar, qué se dice de la organización de antes")


class R:
    status_code, headers = 200, {}

    def __init__(self, js):
        self._js = js

    def json(self):
        return self._js


def conecta(previa: dict, nueva="TEN-2") -> tuple:
    """`completar_conexion` de verdad, con esa fila en la hoja. (ok, avisos, lo escrito)."""
    escrito = []
    X.verifica_state = lambda s: ({"g": "G", "u": "ana"}, "")
    X._pide_token = lambda d: (True, {"access_token": "a.b.c", "refresh_token": "r"})
    X._cifra = lambda p: "enc"
    X._http = lambda m, u, **k: (R([{"id": "c-2", "tenantId": nueva, "tenantName": "Demo Company (AU)", "tenantType": "ORGANISATION"}])
                                 if u == X.CONNECTIONS_URL else R({"Organisations": [{"ShortCode": "!z"}]}))
    X._ws = lambda crear=True: contextlib.nullcontext()
    X._leer = lambda ws: (list(X.HEADERS), [(2, dict(previa, Group="G"))])
    X._escribe = lambda ws, n, cab, campos: escrito.append((n, dict(campos)))
    X._invalida = lambda: None
    try:
        ok, _m, avisos = X.completar_conexion("G", "ana", "code", "state")
    finally:
        devuelve()
    return ok, avisos, escrito


ANTES = {"TenantID": "TEN-1", "TenantName": "Demo Company (AU)", "ConnectionID": "c-1"}
_r = {e: conecta(dict(ANTES, Status=e)) for e in (X.RECONECTAR, X.CONECTADA, X.CADUCADA)}
chk("las tres conexiones se guardan, en la fila de la empresa y con la organización nueva",
    all(ok and [(n, c["TenantID"], c["Status"]) for n, c in es] == [(2, "TEN-2", X.CONECTADA)] for ok, _a, es in _r.values()), _r)
_dice = {e: any("may still list COPEX" in x for x in av) for e, (_o, av, _s) in _r.items()}
chk("⚠️ si Xero ya había dicho que no existe, no se manda a quitarla", _dice[X.RECONECTAR] is False, _r[X.RECONECTAR][1])
chk("…y si seguía viva (o caducada), sí", _dice[X.CONECTADA] and _dice[X.CADUCADA], _r)
chk("la misma organización otra vez: nada que decir", not any("may still list" in x for x in conecta(dict(ANTES, Status=X.CONECTADA), "TEN-1")[1]))

print("\n4. La cuenta del banco es de UNA organización")


def cuenta(suya, hoy):
    v = {"id": "B-1", "codigo": "090", "nombre": "Bank"}
    if suya is not None:
        v["tenant"] = suya
    contable.mapa = lambda g: {"xero_cuenta_banco": v}
    X.estado = lambda g: {"tenant_id": hoy}
    try:
        return X.cuenta_banco("G").get("id", "")
    finally:
        devuelve()


chk("la de la organización conectada vale", cuenta("TEN-2", "TEN-2") == "B-1")
chk("la de otra, no", cuenta("TEN-1", "TEN-2") == "")
chk("⚠️ una guardada sin decir de cuál, tampoco: se vuelve a pedir", (cuenta(None, "TEN-2"), cuenta("", "TEN-2")) == ("", ""),
    (cuenta(None, "TEN-2"), cuenta("", "TEN-2")))
chk("sin conexión, lo guardado se conserva", cuenta("TEN-1", "") == "B-1")

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
for _f in FALLOS:
    print("  FALLO:", _f)
sys.exit(1 if FALLOS else 0)
