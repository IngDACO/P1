"""
Login persistente con cookie: la sesión sobrevive al refresco del navegador.

Guarda `usuario|token` (el mismo token de la sesión única) en una cookie del
navegador. Al abrir la app se valida contra la hoja Login: si el token sigue
siendo el de la sesión viva, se restaura la sesión sin volver a escribir la clave.

Usa `extra-streamlit-components` con **import perezoso**: si la librería no está
disponible, la app funciona igual, solo que sin persistencia (comportamiento previo).

v188 — el CookieManager se crea UNA sola vez por sesión y se guarda en
`session_state`. Antes se instanciaba en cada llamada/rerun; combinado con los
`sleep`+rerun forzados del login, el componente nunca llegaba a entregar la cookie
tras un refresco (ver core/auth_ui.render_login). Ahora `load()` solo renderiza el
componente y devuelve lo que haya; el propio componente dispara el rerun cuando el
navegador entrega la cookie.
"""
import json
import streamlit as st
from core import incrustar

_COOKIE  = "copex_session"
_DIAS    = 7
_MGR_KEY = "_cookie_mgr"


def _manager():
    """CookieManager ÚNICO por sesión (o None si la librería no está disponible).
    Guardarlo en session_state evita re-montar el componente en cada rerun, que era
    lo que impedía que el navegador entregara la cookie tras un refresco (v188)."""
    if _MGR_KEY not in st.session_state:
        try:
            import extra_streamlit_components as stx
            st.session_state[_MGR_KEY] = stx.CookieManager(key="copex_cookie_mgr")
        except Exception:
            st.session_state[_MGR_KEY] = None
    return st.session_state[_MGR_KEY]


_RESPONDIO = "_ck_respondio"


def respondio() -> bool:
    """¿El navegador ya contestó con sus cookies (haya o no la nuestra)? (v667)"""
    return bool(st.session_state.get(_RESPONDIO))


def load() -> tuple:
    """(usuario, token) de la cookie, o (None, None).

    Renderiza el componente (necesario para que el navegador entregue las cookies).
    Devuelve (None, None) hasta que llegan; el componente dispara un rerun cuando
    ya las tiene, así que basta con llamarlo en cada run mientras no haya sesión."""
    m = _manager()
    if m is None:
        return None, None
    try:
        # ⚠️ v667 · con `default=None`: el componente devuelve el default HASTA que el navegador contesta, y
        # con `{}` no se distinguía «aún no contestó» de «contestó y no hay cookie». `respondio()` lo dice
        # (ciclo 1, H19: el formulario de entrada se veía unos segundos antes de restaurar la sesión). Su
        # clave en la sesión no sirve: está desde la primera pasada (medido en producción).
        m._remove_extra_spacing()
        _todas = m.cookie_manager(method="getAll", key="copex_cookie_get", default=None)
        st.session_state[_RESPONDIO] = _todas is not None
        cookies = _todas or {}
        raw = cookies.get(_COOKIE)
        if raw and "|" in str(raw):
            u, t = str(raw).split("|", 1)
            return u.strip(), t.strip()
    except Exception:
        pass
    return None, None


def save(usuario: str, token: str):
    """Escribe la cookie como PERSISTENTE (`max-age`) directamente en el documento de la
    app vía `window.parent.document.cookie`, NO con el `set` de extra-streamlit-components.

    v222 — motivo: el `set` de la librería dejaba la cookie como **de sesión** (sin
    expiración efectiva) → sobrevivía al refresco pero moría al **cerrar/reabrir** el
    navegador o la PWA instalada, y había que volver a loguear. `max-age` es inequívoco.
    La cookie va sobre el MISMO origen que lee `load()` (el componente de la librería se
    sirve desde el host de la app), así que la lectura la sigue viendo.

    ⚠️ Debe llamarse en un run que TERMINA (p.ej. `render_user_bar`), NUNCA justo antes de
    un `st.rerun()`: el rerun descarta los componentes del run en curso y no se escribiría.
    Es idempotente y 'rolling' (refresca los 7 días en cada visita)."""
    if not usuario or not token:
        return
    try:
        secs = _DIAS * 24 * 3600
        # v653 · `Secure`: el navegador no la manda nunca por http (localhost cuenta como seguro)
        cookie_str = f"{_COOKIE}={usuario}|{token}; max-age={secs}; path=/; SameSite=Lax; Secure"
        # v532 · `incrustar.script` en vez de `components.html` (que Streamlit va a quitar):
        # el mismo recuadro, así que `window.parent` sigue siendo la página de la app.
        incrustar.script("<script>try{window.parent.document.cookie="
                         + json.dumps(cookie_str) + ";}catch(e){}</script>")
    except Exception:
        pass


def clear():
    """Borra la cookie, como `save` la escribe: en una pasada que TERMINA. ⚠️ v778 · ACC-10: el `delete` de la librería se emitía
    justo antes de un `st.rerun()` y no llegaba al navegador (lo que `save` avisa desde v222)."""
    try:
        incrustar.script("<script>try{window.parent.document.cookie="
                         + json.dumps(f"{_COOKIE}=; max-age=0; path=/; SameSite=Lax; Secure") + ";}catch(e){}</script>")
    except Exception:
        pass
