# -*- coding: utf-8 -*-
"""El resumen del día, cada mañana por correo o Telegram, a quien lo pida (v648).

## Decisiones del usuario (03/11/2026)

- Cada persona de la oficina lo activa PARA SÍ, en Home («Every morning too»): nadie lo recibe sin haberlo pedido.
- Lo manda `resumen_manana.py`: a cada empresa cuando en SU hora local son entre las 7 y las 11, una vez al día por
  persona. ⚠️ v784 · lo lanzan DOS: el PC de la oficina (tarea «COPEX resumen», `resumen_manana.ps1`, cada 15 min desde
  las 7:02) y, de respaldo, GitHub Actions (`.github/workflows/resumen_manana.yml`), que no garantiza los horarios: del 15
  al 23/12/2026 ningún intento suyo cayó en la franja 5 mañanas de 9, y nadie recibió nada.
- Es el resumen de Home (`resumen_dia.del_dia`), con los mismos datos y las mismas reglas: UNA llamada por empresa e
  idioma, y la reciben todos los suscritos de ese idioma. v649 · Y el MISMO del día: lo que prepara uno lo deja en la
  hoja de la empresa (`DailyBriefs`) y el otro lo reutiliza.

## ⚠️ El repositorio es PÚBLICO

Lo que imprime el trabajo lo puede leer cualquiera. `enviar_todo` devuelve solo cuentas: ni empresas, ni personas,
ni el texto, ni el mensaje de un error.

## ⚠️ A quién

Solo a quien sigue siendo administrador ACTIVO de ESA empresa (`_admins_activos`): darse de baja de la oficina, o
cambiar de rol, corta el envío aunque la fila diga «YES». Cada empresa se recorre dentro de `tenant.como_grupo`, así
que todo lo que se lee sale de SU libro.

## Una vez al día

`LastSent` se apunta tras enviar. Si el apunte falla, la hora siguiente lo vuelve a mandar: dos es mejor que ninguno.
Y como lo lanzan dos, se vuelve a mirar JUSTO antes de mandar (`_ya_lo_tienen`): preparar el texto tarda.
"""
import logging
import time

import streamlit as st

from core import clock, columnas, timeclock
from core.i18n import t
from core.num import col_letter as _col_letter

logger = logging.getLogger(__name__)

SHEET = "DailySummary"
# ⚠️ Regla v363: columnas NUEVAS siempre al FINAL.
HEADERS = ["User", "Group", "Language", "Active", "Since", "LastSent", "Updated"]
_COL = {h: i + 1 for i, h in enumerate(HEADERS)}
SI = "YES"
HORA_DESDE, HORA_HASTA = 7, 11        # hora LOCAL de la empresa, [7, 11): un trabajo que se retrasa aún llega
IDIOMAS = ("en", "es")
CUENTAS = ("empresas", "enviados", "ya_hoy", "fuera_de_hora", "sin_canal", "sin_permiso", "fallos", "errores")


def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378): va en la CLAVE de caché."""
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza


def _ws():
    """⚠️ `get_sheet` CREA la hoja si falta: solo lo usan las escrituras."""
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("resumen_envio: no se pudo abrir %s: %s", SHEET, e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras, y por eso la hoja va en `hojas.HOJAS_LECTURA`: fuera del lote se leería VACÍA para siempre
    (v461/v507/v514/v610). La crea la primera persona que lo active."""
    from core import hojas
    return hojas.registros(SHEET) or []


def _records():
    return _records_cached(_libro_de(SHEET))


def _invalidate():
    from core import hojas
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception as e:
        logger.warning("resumen_envio._invalidate: %s", e)


def _es(r, grupo, usuario) -> bool:
    return (str(r.get("Group", "")).strip().lower() == str(grupo or "").strip().lower()
            and str(r.get("User", "")).strip().lower() == str(usuario or "").strip().lower())


def _activa(r) -> bool:
    return str(r.get("Active", "")).strip().upper() == SI


# ═════════════════════════════════════════════════════════════════
# Pedirlo y dejarlo (Home)
# ═════════════════════════════════════════════════════════════════
def suscrito(grupo, usuario) -> bool:
    """¿Lo recibe cada mañana? (lectura del lote: no cuesta una llamada)."""
    return any(_es(r, grupo, usuario) and _activa(r) for r in _records())


def suscribir(grupo, usuario, idioma, si=True) -> tuple:
    """Lo activa (`si`) o lo quita para `usuario` en `grupo`. `(ok, mensaje)`. Una fila por persona y empresa: quitarlo
    deja la fila con `Active=NO`, que dice desde cuándo y hasta cuándo lo recibió."""
    if not str(usuario or "").strip() or not str(grupo or "").strip():
        return False, t("Sign in again to change this.")
    idioma = idioma if idioma in IDIOMAS else IDIOMAS[0]
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    from core import hojas
    try:
        # ⚠️ v768 · D3: la fila de la persona (leída FRESCA) y la escritura, juntas bajo el cerrojo de la hoja: un doble
        # toque daba de alta dos filas suyas (y dos correos cada mañana).
        with hojas.cerrojo(w):
            # ⚠️ FRESCO: para decidir DÓNDE escribir, nunca la caché (v323)
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
            ahora = clock.now(grupo).strftime("%Y-%m-%d %H:%M")
            fila = next((i + 2 for i, r in enumerate(recs) if _es(r, grupo, usuario)), None)
            if fila is None:
                if si:
                    w.append_row([str(usuario), str(grupo), idioma, SI, ahora, "", ahora], value_input_option="RAW")
            else:
                _c = {"Language": idioma, "Active": SI if si else "NO", "Updated": ahora}
                if si and not _activa(recs[fila - 2]):
                    _c["Since"] = ahora
                w.batch_update([{"range": "%s%d" % (_col_letter(_COL[k]), fila), "values": [[v]]}
                                for k, v in _c.items()], value_input_option="RAW")
    except Exception as e:
        logger.warning("resumen_envio.suscribir: %s", e)
        return False, timeclock.motivo_sin_hoja()
    _invalidate()
    return True, (t("Done: you will get today's summary every morning, around {h}:00 your company's time.", h=HORA_DESDE)
                  if si else t("Done: no more morning summaries."))


# ═════════════════════════════════════════════════════════════════
# Mandarlo (cada intento del trabajo de la mañana)
# ═════════════════════════════════════════════════════════════════
def toca(ahora) -> bool:
    """¿Es la hora de la mañana de ESA empresa?"""
    return HORA_DESDE <= ahora.hour < HORA_HASTA


def _admins_activos(grupo) -> set:
    from core import auth
    return {str(u.get("User", "")).strip().lower() for u in auth.list_users(grupo)
            if str(u.get("Role", "")).strip().lower() == "administrator"
            and str(u.get("Active", "SI")).strip().upper() in auth._ACTIVE_OK}


def lineas(res, idi="") -> list:
    """Lo que se manda: el resumen y cómo dejar de recibirlo, en el idioma en que lo pidió (v780 · IAS-12: en el trabajo de la
    mañana no hay sesión y el pie salía siempre en inglés)."""
    from core import i18n, resumen_dia as RD
    with i18n.en(idi):
        return RD.como_texto(res) + ["", t("Prepared at {h} with the app's data. You get it because you asked for it in "
                                           "Home → Today's summary → «Every morning too»: untick it there to stop.",
                                           h=res.get("hora", ""))]


def enviar_empresa(grupo, ignorar_hora=False) -> dict:
    """Dentro de `tenant.como_grupo(grupo)`. Devuelve SOLO cuentas (ver el módulo)."""
    from core import hojas
    cuenta = dict.fromkeys(CUENTAS, 0)
    # ⚠️ SIN cabeceras: en una empresa donde nadie lo pidió, la hoja no existe y así NO se crea (un lector que escribe,
    # regla v145). Cada intento es un proceso nuevo: el lote se lee ahora, y la fila i es la i + 2 de la hoja.
    recs = hojas.registros(SHEET) or []
    filas = [(i + 2, r) for i, r in enumerate(recs)
             if str(r.get("Group", "")).strip().lower() == str(grupo).strip().lower() and _activa(r)]
    if not filas:
        return cuenta
    ahora = clock.now(grupo)
    if not ignorar_hora and not toca(ahora):
        cuenta["fuera_de_hora"] += len(filas)
        return cuenta
    from core.num import parse_date as _pdt
    hoy = ahora.date()
    adm = _admins_activos(grupo)
    por_idioma = {}
    for n, r in filas:
        if _pdt(r.get("LastSent")) == hoy:            # v767 · A15: por fecha
            cuenta["ya_hoy"] += 1
        elif str(r.get("User", "")).strip().lower() not in adm:
            cuenta["sin_permiso"] += 1
        else:
            _i = str(r.get("Language", "")).strip()
            por_idioma.setdefault(_i if _i in IDIOMAS else IDIOMAS[0], []).append((n, r))
    for idi, gente in por_idioma.items():
        # ⚠️ v780 · IAS-12: cada idioma, lo suyo: se apunta en cuanto se manda y, si uno falla, no se lleva al otro. El apunte iba
        # al final de los dos: si algo saltaba en medio, los correos ya mandados se repetían cada 15 min, hasta 16 veces.
        try:
            _mandar_idioma(grupo, idi, gente, ahora, cuenta)
        except Exception as e:
            logger.warning("resumen_envio(%s, %s): %s", grupo, idi, type(e).__name__)
            cuenta["errores"] += 1
    return cuenta


def _ya_lo_tienen(hoy) -> set:
    """Las filas de la hoja que YA llevan el de hoy, leídas ahora. Sin poder leerlas, ninguna: dos es mejor que ninguno."""
    from core.num import parse_date as _pdt
    try:
        w = _ws()                           # la hoja ya existe (hay filas): abrirla no crea nada
        return {i + 1 for i, v in enumerate(w.col_values(_COL["LastSent"])) if _pdt(v) == hoy} if w is not None else set()
    except Exception as e:
        logger.warning("resumen_envio: LastSent sin releer: %s", type(e).__name__)
        return set()


def _mandar_idioma(grupo, idi, gente, ahora, cuenta) -> None:
    """El resumen en un idioma, a quien lo pidió en él, y su `LastSent` detrás."""
    from core import i18n, notify, resumen_dia as RD
    # UNA vez por idioma; v649 · y si Home ya lo preparó hoy, ese (`del_dia` mira la hoja de la empresa)
    res, _mot = RD.del_dia(grupo, gente[0][1].get("User", ""), idi)
    if not res:
        cuenta["fallos"] += len(gente)
        return
    # ⚠️ v784 · lo lanzan el PC de la oficina y GitHub: mientras este preparaba el texto, el otro pudo mandarlo
    ya = _ya_lo_tienen(ahora.date())
    cuenta["ya_hoy"] += sum(1 for n, _ in gente if n in ya)
    gente = [(n, r) for n, r in gente if n not in ya]
    _lin, lote = lineas(res, idi), []
    with i18n.en(idi):
        asunto = "🔔 " + t("Today's summary") + f" — {grupo}"
    for n, r in gente:
        rr = notify.notify_user(str(r.get("User", "")), asunto, _lin, notify.app_url())
        if rr.get("email") or rr.get("telegram"):
            cuenta["enviados"] += 1
            lote.append({"range": "%s%d" % (_col_letter(_COL["LastSent"]), n), "values": [[ahora.strftime("%Y-%m-%d %H:%M")]]})
        else:
            cuenta["sin_canal"] += 1
    for espera in ((0, 5, 20) if lote else ()):      # lo mandado, mandado está: se insiste en apuntarlo
        time.sleep(espera)
        try:
            w = _ws()                       # la hoja ya existe (hay filas): abrirla no crea nada
            if w is None:
                raise RuntimeError("sin hoja")
            w.batch_update(lote, value_input_option="RAW")
            _invalidate()
            return
        except Exception as e:
            logger.warning("resumen_envio: LastSent sin apuntar: %s", type(e).__name__)
    if lote:
        cuenta["errores"] += 1


def enviar_todo(ignorar_hora=False) -> dict:
    """Todas las empresas activas, cada una en SU libro. Un fallo en una no para las demás. SOLO cuentas."""
    from core import auth, tenant
    total = dict.fromkeys(CUENTAS, 0)
    for g in auth.list_groups(only_active=True):
        grupo = str(g.get("Group", "")).strip()
        if not grupo:
            continue
        total["empresas"] += 1
        with tenant.como_grupo(grupo):
            try:
                c = enviar_empresa(grupo, ignorar_hora)
            except Exception as e:
                logger.warning("resumen_envio.enviar_todo: %s", type(e).__name__)
                c = {"errores": 1}
        for k, v in c.items():
            total[k] = total.get(k, 0) + v
    return total
