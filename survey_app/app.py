"""
Survey Analyzer — UI Streamlit.
Solo presentación: toda la lógica de cálculo vive en core/.
"""
import streamlit as st
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

# ⚠️ v536 · Un despliegue nuevo SIN los módulos viejos en memoria. El Cloud vuelve a
# ejecutar este `app.py` en cada pasada, pero los `core.*` ya importados se quedan como
# estaban: al desplegar v535, este archivo llamó a `estado_vivo.de_la_cuenta` —nueva— sobre
# el `estado_vivo` de v534 que seguía en memoria, y la app entera dio `AttributeError` hasta
# que se reinició a mano (CLAUDE.md lo avisaba como «Settings → Reboot app»; esta vez la
# dejó caída). Ahora: si la versión del disco no es con la que se importaron los módulos,
# se descartan TODOS los de la app y se vuelven a importar en esta misma pasada.
try:
    _V_DISCO = open(os.path.join(os.path.dirname(__file__), "VERSION"),
                    encoding="utf-8-sig").read().strip()
except Exception:
    _V_DISCO = "v?"
if "core" in sys.modules and getattr(sys.modules["core"], "_VERSION_CARGADA", None) != _V_DISCO:
    for _m in [m for m in list(sys.modules)
               if m in ("core", "extractors") or m.startswith(("core.", "extractors."))]:
        sys.modules.pop(_m, None)
import core as _core_pkg                                  # noqa: E402
_core_pkg._VERSION_CARGADA = _V_DISCO

from core import incrustar                                # noqa: E402
# v655 · Pillow solo ABRE JPEG, PNG y WEBP (lo que acepta la app): ver `core/imagenes`
from core import imagenes as _imagenes                   # noqa: E402
_imagenes.limitar_pillow()

# v549 · Los botones parten su texto en vez de recortarlo con «…» (trampa nº33): `wrap=True`
# por defecto en TODA la app. Antes de cualquier botón (el login incluido).
from core import botones as _botones                      # noqa: E402
_botones.instalar()
# v770 · un guardado que empieza, termina (aunque se vuelva a tocar o el móvil pierda la conexión), y no se repite
from core import sin_cortes as _sin_cortes                # noqa: E402
_sin_cortes.instalar()

from core.i18n import t                                   # noqa: E402

from core                 import notify
from core.survey_ui import init_state

try:
    # utf-8-sig elimina el BOM que agrega PowerShell al escribir VERSION
    APP_VERSION = open(os.path.join(os.path.dirname(__file__), "VERSION"),
                       encoding="utf-8-sig").read().strip()
except Exception:
    APP_VERSION = "v?"

# Favicon = ícono COPEX (lado servidor, reemplaza el ícono de Streamlit)
try:
    from PIL import Image
    _PAGE_ICON = Image.open(os.path.join(os.path.dirname(__file__), "static", "icon-192.png"))
except Exception:
    _PAGE_ICON = "📐"

# v707 · era «COPEX Survey Analyzer vNNN»: la app ya es mucho más que el Survey (decisión del usuario, 24/11)
st.set_page_config(page_title=f"COPEX {APP_VERSION}",
                   layout="wide", page_icon=_PAGE_ICON)

# ══════════════════════════════════════════════════════
# SISTEMA DE DISEÑO COPEX (v283) — antes que nada, para que TODA la app
# (incluido el login, la primera impresión) salga con la misma estética.
# ══════════════════════════════════════════════════════
from core import theme as _cpx_theme
_cpx_theme.inject()

# ══════════════════════════════════════════════════════
# OPTIMIZACIÓN MÓVIL (CSS responsive)
# ══════════════════════════════════════════════════════
st.markdown("""
<style>
/* En móvil: apilar columnas verticalmente (Streamlit no lo hace solo) */
@media (max-width: 640px) {
  div[data-testid="stHorizontalBlock"] {
    flex-wrap: wrap !important;
    gap: 0.35rem !important;
  }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
    min-width: 100% !important;
    flex: 1 1 100% !important;
  }
  /* Menos padding en pantalla pequeña → más espacio útil */
  .block-container {
    padding-top: 1rem !important;
    padding-left: 0.7rem !important;
    padding-right: 0.7rem !important;
  }
  /* Pestañas más compactas y con scroll horizontal si no caben */
  div[data-testid="stTabs"] button[data-baseweb="tab"] {
    padding: 0 10px !important;
    font-size:14px !important;
  }
  h1 { font-size:21px !important; }
  h2 { font-size:18px !important; }
  h3 { font-size:16px !important; }
  /* Botones más altos = más fáciles de tocar */
  div[data-testid="stButton"] button { min-height: 44px; }
}
/* Inputs con altura táctil cómoda en cualquier pantalla */
div[data-testid="stNumberInput"] input,
div[data-testid="stTextInput"] input { min-height: 40px; }
</style>
""", unsafe_allow_html=True)

# ── PWA: manifest + íconos + meta-tags (instalable con ícono COPEX) ──
# ⚠️ v600 · en el MISMO recuadro, el marcador de fantasmas (`theme.script_fantasmas`): un
# recuadro nuevo sería un elemento más arriba de todo, y cambiaría la posición de lo de debajo.
incrustar.script(_cpx_theme.script_fantasmas() + """
<script>
try {
  var d = window.parent.document, h = d.head;
  var base = window.parent.location.origin + '/app/static/';
  function add(tag, attrs){ var e=d.createElement(tag); for(var k in attrs) e.setAttribute(k, attrs[k]); h.appendChild(e); }
  if(!d.querySelector('link[rel="manifest"]')){
    add('link', {rel:'manifest', href: base + 'manifest.webmanifest'});
    add('link', {rel:'apple-touch-icon', href: base + 'icon-192.png'});
    add('link', {rel:'icon', type:'image/png', sizes:'512x512', href: base + 'icon-512.png'});
    add('meta', {name:'apple-mobile-web-app-capable', content:'yes'});
    add('meta', {name:'mobile-web-app-capable', content:'yes'});
    add('meta', {name:'apple-mobile-web-app-status-bar-style', content:'black-translucent'});
    add('meta', {name:'apple-mobile-web-app-title', content:'COPEX'});
    add('meta', {name:'theme-color', content:'#1a3a5c'});
  }
} catch(e) {}
</script>
""")




# Agrupación de los parámetros del plano por significado (en vez de una grilla plana
# de 17 números iguales). Lo que no esté aquí se muestra igual, bajo "Otros".

# ══════════════════════════════════════════════════════
# INICIALIZACIÓN DE STATE
# ══════════════════════════════════════════════════════

init_state()
# v769 · lo que no se pudo leer (`fallos`) y la empresa que eligió el propietario (`tenant`) son de UNA pasada
from core import fallos as _fallos, tenant as _tenant
_fallos.empezar_pasada()
_tenant.empezar_pasada()

# ══════════════════════════════════════════════════════
# LOGIN — barrera de acceso
# ══════════════════════════════════════════════════════
from core.auth_ui import render_login, render_user_info, render_sign_out
from core.auth import heartbeat_olvidar, sesion_viva, get_user

# ⚠️ v764 · trampa 63: la entrada para la app (`st.stop()`), y una pasada parada no limpia el estado de los controles.
# Al volver a ella tras trabajar (salir, o la expulsión de abajo) se SUELTAN, para que al entrar otra vez cada pantalla
# los siembre de nuevo y el navegador y el servidor digan lo mismo (Codex W12/W15: «Tax 0» con el 7,5 % guardado).
if "auth" not in st.session_state:
    from core import estado_vivo as _ev_entrada
    _ev_entrada.al_parar(_ev_entrada.ENTRADA)
if not render_login():
    st.stop()

_ROL   = st.session_state.auth["rol"]
_GRUPO = st.session_state.auth.get("grupo", "")

# v534 · Lo tecleado en las herramientas sobrevive a cambiar de sección. Va en CADA pasada
# y antes de pintar nada: Streamlit borra el valor de un widget en cuanto una pasada no lo
# pinta (visto en producción: salir del Survey y volver dejaba los 23 parámetros a cero).
# ⚠️ Después del login, a propósito: en la pantalla de entrada no se conserva nada.
# ⚠️ Lo conservado es de UNA obra: si la herramienta vuelve con otra, se olvida (lo decide
# `plan_ui.selector_proyecto`, que es donde se sabe la obra).
from core import estado_vivo as _estado_vivo
# v535 · Los datos de trabajo son de UNA cuenta: si en esta pestaña entra otra, empieza
# limpia (antes, cerrar sesión solo quitaba la identidad y la siguiente cuenta veía los
# resultados y el historial del asistente de la anterior).
if _estado_vivo.de_la_cuenta(st.session_state.auth.get("usuario", "")):
    init_state()
_estado_vivo.pasada()


# Deep-link del QR del inventario: escanear `…?activo=ACT-####` abre esa ficha.
# Debe correr ANTES del sidebar (sidebar_menu aplica `_admin_nav_pending`). Guard para no re-disparar.
# v691 · D3 del usuario (ciclo 5, H15): el CAMPO también — abre la ficha de solo lectura en «My equipment»
# (Self-service), con «I have it / I returned it» (antes, escanear la etiqueta no hacía nada).
if _ROL in ("administrator", "field"):
    try:
        _scan = st.query_params.get("activo")
    except Exception:
        _scan = None
    if _scan and st.session_state.get("_scan_handled") != _scan:
        st.session_state["_scan_handled"] = _scan
        if _ROL == "administrator":
            st.session_state["_admin_nav_pending"] = ("inventario", None)
            st.session_state["_inv_open"] = str(_scan)
        else:
            st.session_state["_admin_nav_pending"] = ("autogestion", "🧰 Equipo")
            st.session_state["_equipo_open"] = str(_scan).strip().upper()
        try:
            st.query_params.clear()
        except Exception:
            pass
        st.rerun()

# v488 · Vuelta desde Xero (`?code=&state=`): llega en una pestaña NUEVA, así que se
# procesa aquí, después del login y antes del sidebar, como el deep-link del QR. Solo
# importa `xero_ui` si la URL trae esos parámetros: el resto de pasadas no paga nada.
try:
    _xq = st.query_params
    _xero_vuelta = bool(_xq.get("state")) and bool(_xq.get("code") or _xq.get("error"))
except Exception:
    _xero_vuelta = False
if _xero_vuelta:
    from core import xero_ui as _xui
    _xui.procesar_retorno(_ROL, _GRUPO)

# ── Sesión única: heartbeat (throttled) + expulsión si otro toma la cuenta ──
# ⚠️ v528 · En SEGUNDO PLANO: la página ya no espera a que Google conteste (~1,9 s de clic
# parado cada 50 s, medido en producción). Se expulsa con lo que dijo el ÚLTIMO heartbeat
# que terminó, mirado en CADA pasada (cuesta un dict, 0 llamadas): así el aviso llega en
# la primera pasada después de que el hilo lo descubra, no 50 s más tarde.
# v778 · la regla vive en `auth.sesion_viva`: el panel del asistente (un fragmento, aquí no llega) usa la misma.
_a = st.session_state.auth
if not sesion_viva(entrada=True):
    # v533 · El veredicto se usa UNA vez: si se quedara guardado, una sesión restaurada
    # después con la misma cookie saldría expulsada sin volver a preguntar a la hoja.
    heartbeat_olvidar(_a.get("usuario", ""), _a.get("token", ""))
    st.session_state.pop("auth", None)
    st.session_state.pop("_chat_abierto", None)
    st.warning(t(":material/lock: Your session was closed: this account was opened on another device, the office changed its access, "
                 "or it expired through inactivity. Sign in again."))
    st.stop()

# ── Avisos de vencimiento de credenciales (v187): al entrar, 1×/día/grupo ──
# Antes solo se disparaba al abrir el panel de usuarios de campo (frágil: si nadie
# lo abría, o el grupo no tenía admin, no se avisaba). Ahora corre al login de
# cualquier admin/propietario; el admin sobre su grupo, el propietario sobre todos.
# Deduplicado por día (session_state) y por 25 días en la hoja (UltimoAviso), y
# envuelto en try para no bloquear nunca la entrada.
if _ROL in ("administrator", "owner"):
    try:
        from core import credentials as _cred, clock as _clk, auth as _auth
        if _cred.is_configured():
            _hoy = _clk.today()
            _grps = ([_GRUPO] if _ROL == "administrator"
                     else [g["Group"] for g in _auth.list_groups()])
            for _g in _grps:
                _kav = f"_credaviso_{_g}_{_hoy}"
                if _g and not st.session_state.get(_kav):
                    st.session_state[_kav] = True
                    # ⚠️ v379: el propietario recorre TODOS los grupos y cada uno vive
                    # en su libro (v359); su sesión no tiene grupo, así que sin este
                    # ámbito las N vueltas leían las credenciales del maestro y no
                    # avisaba de ninguna. Para el admin resuelve a su mismo libro.
                    from core import tenant as _tnt
                    with _tnt.como_grupo(_g):
                        _cred.notify_expiring(_g, en_fondo=True)      # v778 · ACC-11: la entrada no espera al correo
    except Exception:
        pass

# ── Contacto obligatorio para usuarios de campo (v79) ────────────────
# ⚠️ v368: SOLO se exige un canal que EXISTA. Antes se pedían email **y** Telegram
# siempre, aunque el bot no estuviera en Secrets — y entonces el bloqueo no tenía
# salida por ningún lado: la pantalla no podía mostrar el link de Start (ese bloque
# está condicionado a `telegram_configured()`), y el admin tampoco tenía botón para
# vincular, porque su ficha muestra «Telegram no configurado». Resultado real: 7 de
# los 8 usuarios de campo del grupo encerrados fuera de la app, sin forma de entrar.
# Es el patrón de v325/v340 — un pendiente que NADIE puede cerrar es peor que no
# tenerlo: exigir un canal inexistente no protege nada, solo deja gente fuera.
_rec = None
if _ROL == "field" and not st.session_state.get("_contact_ok"):
    try:
        _rec = get_user(st.session_state.auth.get("usuario", ""))
    except _fallos.LecturaFallida:
        pass                       # v769 · sin poder leer su cuenta no se le cierra la puerta: se mira en la pasada siguiente
if _rec is not None:
    # v614 · un email que NO es un email («driver 1») no cuenta: la misma regla que los paneles
    _has_mail = notify.email_campo_ok(_rec)
    _has_tg   = bool(str(_rec.get("TelegramChatID", "")).strip())
    # ¿se exige el Telegram? Solo si la política lo pide (v613: POR AHORA no, decisión del
    # usuario) Y el canal existe en esta instalación (v368). La regla vive en `notify`.
    try:
        _exige_tg = notify.exige_telegram_campo()
    except Exception:
        _exige_tg = False
    _falta_mail = not _has_mail
    _falta_tg   = _exige_tg and not _has_tg        # sin bot o sin la política, no se exige

    if not _falta_mail and not _falta_tg:
        st.session_state["_contact_ok"] = True
        _estado_vivo.seguir(_estado_vivo.CONTACTO)
    else:
        _estado_vivo.al_parar(_estado_vivo.CONTACTO)   # v764 · trampa 63: esta pantalla también para la app
        st.markdown(t("### :material/lock: Your contact details are missing"))
        # ⚠️ Se dice QUIÉN lo resuelve, no solo qué falta: el email no lo puede poner
        # el propio usuario (lo carga su administrador), así que un «pendiente: email»
        # a secas lo deja mirando una pared sin saber a quién pedírselo.
        if _falta_mail and _falta_tg:
            st.warning(t("Your account needs **email and Telegram**. The **email is entered by your administrator**; you link the Telegram yourself with the step below."))
        elif _falta_mail and str(_rec.get("Email", "")).strip():
            # v614 · tiene algo escrito, pero no es un correo: decirlo, no «te falta el email»
            st.warning(t("The **email** on your account («{x}») is not a valid address, and your administrator corrects it. Let them know and sign in again — you cannot set it from here.",
                         x=str(_rec.get("Email", "")).strip()))
        elif _falta_mail:
            st.warning(t("Your account needs an **email**, and your administrator enters it. Let them know and sign in again — you cannot set it from here."))
        else:
            st.warning(t("All that is left is linking your **Telegram**. That is your step, right below."))

        if _falta_tg:
            import re as _re
            _bot  = notify.bot_username()
            _code = _re.sub(r"[^A-Za-z0-9_-]", "", st.session_state.auth.get("usuario", "")) or "user"
            st.markdown(f"**Your step:** open the bot and press **Start** → "
                        f"[t.me/{_bot}](https://t.me/{_bot}?start={_code})")
            st.caption(t("Your administrator then links you from your record."))
        if st.button(t(":material/sync: It is done — check again"), key="contacto_listo"):
            st.rerun()
        st.stop()

# ══════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════
with st.sidebar:
    # ── Cabecera COPEX ─────────────────────────────────
    # v707 · «Lift installation management» (era «Elevator Survey Analyzer · vNNN») y sin la versión: la dice la barra
    # de arriba (`home_ui._VERSION`, que delata módulos viejos, v536). Decisión del usuario al repasar el marco.
    # ⚠️ v715 · la marca con los tokens del manual (IDENTIDAD_VISUAL.md § 1), igual que el login: la letra de la app (era
    # 'Segoe UI', que no hay en Android ni en Mac: cambiaba según el aparato) y el subtítulo en SOBRE_MARCA (era #b0c8e8,
    # 3.2:1 contra el extremo claro del degradado).
    st.markdown(f"""
    <div style="background:{_cpx_theme.DEGRADADO_MARCA};
                padding:14px 16px;border-radius:8px;margin-bottom:12px;">
        <div style="color:white;font-size:{_cpx_theme.FS_H2}px;font-weight:900;
                    letter-spacing:0.18em;line-height:1.1;">COPEX</div>
        <div style="color:{_cpx_theme.SOBRE_MARCA};font-size:{_cpx_theme.FS_SM}px;margin-top:2px;">
            Lift installation management
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Usuario logueado: arriba (v707, decisión del usuario); «Sign out», al pie ──
    render_user_info()

    # ── Menú de secciones (v299: para TODOS los roles) ──
    # ⚠️ v707 · JUSTO debajo del usuario: iba después del fichaje y en una ventana de 622 px de alto empezaba en el
    # píxel 583 (en el móvil, en el 580 de 777). `sidebar_menu` resuelve las secciones POR ROL (home_ui._secciones).
    from core import home_ui as _home
    st.session_state["_admin_sec"] = _home.sidebar_menu()
    st.markdown("---")

    # ── Fichaje (v202/v374): admin y campo, debajo del menú ──
    if _ROL in ("administrator", "field"):
        from core.timeclock_ui import render_sidebar_chrono
        render_sidebar_chrono()

    # ── Salir, al pie ──
    render_sign_out()

# ══════════════════════════════════════════════════════
# ASISTENTE IA — v707: una burbuja flotante que lo abre en un panel a la derecha (`chat_ui.burbuja`). Hasta v706
# era un desplegable al final del menú lateral, y con un chat largo el menú se iba arriba del todo (2 mensajes:
# el menú lateral pasaba de 1184 a 3159 px). Antes del contenido: es fija, no ocupa sitio en la página.
# ══════════════════════════════════════════════════════
from core import chat_ui as _chat_ui
_chat_ui.burbuja(_ROL, _GRUPO)

# ══════════════════════════════════════════════════════
# CONTENIDO — shell única: top bar + la sección activa
# v190 admin · v297 campo · v298 propietario · v299 se borró la nav vieja
# (cabecera COPEX + radio `main_nav` + su if/elif de enrutado, 132 líneas).
# Ya NO es condicional: los tres roles pasan por aquí y `home_ui` resuelve sus
# secciones. Un rol desconocido cae a las del CAMPO (menor privilegio).
# ══════════════════════════════════════════════════════
from core import home_ui as _home
_home.render_topbar(_GRUPO)
_hueco_sin_leer = st.container()       # v769 · su aviso, si hace falta, se pinta al final de la pasada

# ── Aviso del Pre-Start tras fichar (v374) ────────────────────────
# ⚠️ Va AQUÍ, al top level del script, y NO dentro del `with st.sidebar:` de arriba:
# el modal se pinta en el contenedor activo, y así es como se verificó en vivo.
# Se dispara por bandera en la pasada SIGUIENTE al fichaje, porque el `st.rerun()`
# de la acción descarta los deltas de la suya (v365).
if _ROL in ("administrator", "field"):
    from core.timeclock_ui import aviso_falsecar_pendiente, aviso_prestart_pendiente
    # v636 · Si faltan los dos, primero la charla: Streamlit admite un diálogo por pasada.
    if not aviso_prestart_pendiente(_GRUPO):
        aviso_falsecar_pendiente(_GRUPO)
# El default NO puede ser "home" fijo: campo y propietario no tienen esa sección;
# `render_admin_content` cae a la primera del rol (v297).
_home.render_admin_content(st.session_state.get("_admin_sec", ""), _GRUPO)
_home.aviso_sin_leer(_hueco_sin_leer)
# v755 · la pasada llegó al final: la pantalla (con lo abierto) se apunta para «←» y «→»
_home.anotar_pantalla()
# v603 · otra vista (o un aviso nuevo fuera de la pantalla) → la página empieza arriba
_home.subir_si_cambia_la_vista()
# v562 · la pasada llegó al final: las notas de clic que no usó ningún botón se tiran
# (`core/botones`: un clic nunca dispara un botón más tarde, en otra pantalla).
_botones.fin_de_pasada()

# ══════════════════════════════════════════════════════
