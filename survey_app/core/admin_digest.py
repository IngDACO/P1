"""
Radar del grupo para el agente/administrador: reúne los hechos relevantes del
cliente (grupo) al que pertenece el admin — sin IA. Dos salidas:

- `group_digest(grupo)`  → dict con lo PENDIENTE/novedades (retrasos, alarmas,
  vencimientos, near miss, sin asignar, contacto de campo faltante, panorama).
- `group_snapshot_text(grupo)` → listado compacto del portafolio, como contexto
  en vivo para que el agente responda preguntas, recomiende y redacte.
"""
import logging

import streamlit as st

from core import projects as P
from core import alerts
from core import auth
from core import prestart
from core import clock
from core.num import parse_date as _parse_date, pct as _pct     # v730 · B2: «<1 %», no «0 %»
from core.num import pct_tabla as _pct_tabla     # v731 · la tabla del propietario por empresa

from core.i18n import t
from core.fallos import LecturaFallida
logger = logging.getLogger(__name__)

_DONE = ("Completed", "Cancelled")


def _base(grupo) -> dict:
    proys = P.list_projects(grupo=grupo)
    return {
        "proys":   proys,
        "activos": [p for p in proys if str(p.get("Status", "")) not in _DONE],
        "delays":  P.delays_for(proys),
        "horas":   P.project_hours_bulk(grupo),
        "alarmas": alerts.open_counts_all() if alerts.is_configured() else {},
    }


@st.cache_data(ttl=120, show_spinner=False)
def group_digest(grupo) -> dict:
    b = _base(grupo)
    proys, activos, delays, horas, alarmas = (b["proys"], b["activos"], b["delays"],
                                              b["horas"], b["alarmas"])
    # v708 · las fechas, la gente y la cuenta de activas, con la MISMA definición que la lista de Jobs del Home
    # (`P.es_activa`: planificada o en curso, v667): una obra EN PAUSA no avisa de que venció (decisión del usuario
    # sobre la maqueta del Home: PRJ-0029, «On hold», salía en «Past due date» y no en Jobs; «14 active» frente a 13).
    # ⚠️ `activos` (sin cerrar) sigue para las alarmas: pausar una obra no contesta a quien pidió algo. Y `_base` no
    # cambia: la lista de obras del Management assistant (`chat_tools`) sigue viendo las que están en pausa.
    en_marcha = [p for p in activos if P.es_activa(p)]
    name = {str(p.get("ID", "")): p.get("Name", "") for p in proys}
    hoy = clock.today()

    retrasos = sorted(
        [{"id": pid, "nombre": name.get(pid, pid), "dias": round(d)} for pid, d in delays.items()],
        key=lambda x: -x["dias"])

    al = [{"id": str(p.get("ID", "")), "nombre": p.get("Name", ""),
           "n": alarmas.get(str(p.get("ID", "")), 0)}
          for p in activos if alarmas.get(str(p.get("ID", "")), 0)]
    # v694 · H26 del ciclo 6: una alarma de SEGURIDAD abierta no sale de la campana porque su obra se archive, se
    # complete o se cancele: «Do not use the false car…» desaparecía al archivar C6 a medias. `estado` lo dice.
    try:
        _seg = alerts.seguridad_abiertas_por_obra() if alerts.is_configured() else {}
        if _seg:
            _vistos = {a["id"] for a in al}
            for p in P.list_projects(grupo=grupo, incluir_archivados=True):
                _pid = str(p.get("ID", ""))
                if _pid in _vistos or not _seg.get(_pid):
                    continue
                al.append({"id": _pid, "nombre": p.get("Name", ""),
                           "n": max(_seg[_pid], alarmas.get(_pid, 0)), "estado": str(p.get("Status", ""))})
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("digest: alarmas de seguridad de obras cerradas: %s", e)

    por_vencer, vencidos = [], []
    for p in en_marcha:
        ff = _parse_date(p.get("EndDateEst"))
        if not ff:
            continue
        dd = (ff - hoy).days
        item = {"id": str(p.get("ID", "")), "nombre": p.get("Name", ""),
                "fin": ff.strftime("%Y-%m-%d"), "dias": dd}
        if dd < 0:
            vencidos.append(item)
        elif dd <= 7:
            por_vencer.append(item)

    # ⚠️ v733 · D1 (decisión del usuario, 07/12/2026): un near miss deja de contar cuando se resuelve SU alarma
    # (`prestart.alarmas_de_near_miss`); antes seguía 7 días aunque ya se hubiera revisado. Sin alarma encontrada,
    # sigue contando. Y lleva lo que «Needs you today» enseña al desplegarlo: la obra, quién, su PDF y su alarma.
    # Las alarmas se leen SOLO si hay algún near miss (sin ninguno, las mismas lecturas que antes).
    _cand = []
    for p in proys:
        try:
            _cand += [(p, ps) for ps in prestart.list_prestarts(p.get("ID"))
                      if str(ps.get("NearMiss", "")).upper() == "YES" and _parse_date(ps.get("Date"))
                      and (hoy - _parse_date(ps.get("Date"))).days <= 7]
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            pass
    _suyas = {}
    if _cand:
        try:
            _suyas = prestart.alarmas_de_near_miss([ps for _p, ps in _cand],
                                                   alerts._alarmas_visibles() if alerts.is_configured() else [])
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("digest: las alarmas de los near miss: %s", e)
    near = []
    for p, ps in _cand:
        _al = _suyas.get(str(ps.get("ID", "")))
        if _al and str(_al.get("Status", "")) != "abierta":
            continue
        near.append({"proyecto": p.get("Name", ""), "fecha": ps.get("Date", ""),
                     "desc": ps.get("NearMissDesc", ""), "id": str(p.get("ID", "")),
                     "ps": str(ps.get("ID", "")), "autor": str(ps.get("CreatedBy", "")),
                     "drive_id": str(ps.get("DriveID", "")), "archivo": str(ps.get("File", "")),
                     "alarma": str((_al or {}).get("ID", ""))})

    campo_sin = []
    from core import notify as _nt
    for u in auth.list_users(grupo):
        if str(u.get("Role", "")).lower() != "field":
            continue
        # v613 · la MISMA regla que la puerta de `app.py` (el Telegram, solo si se exige)
        if not _nt.contacto_campo_ok(u):
            campo_sin.append(u.get("User", ""))

    # ── Quién RECIBE las alarmas de este grupo y no tiene por dónde recibirlas ──
    # ⚠️ Criterio distinto al del campo a propósito (la lección de v325: dos cosas
    # distintas no van en el mismo aviso). Al campo se le exige lo que pida la
    # puerta de entrada (`notify.contacto_campo_ok`, v79/v613); a un admin o propietario le basta UNO
    # para enterarse. Sin ninguno, la alarma se escribe en la hoja y no sale de ahí:
    # solo la ve quien entre a mirar. Importa desde que un check en NO abre alarma
    # (v373). Sale de `list_users()`, ya cacheado → 0 lecturas nuevas.
    avisos_sin_canal = []
    try:
        from core import alerts as _al
        _dest = set(_al._admins_and_owners(grupo))
        for u in auth.list_users():
            if str(u.get("User", "")) not in _dest:
                continue
            if str(u.get("Active", "SI")).strip().upper() not in auth._ACTIVE_OK:
                continue                       # una cuenta inactiva no es un pendiente
            if not (str(u.get("Email", "")).strip()
                    or str(u.get("TelegramChatID", "")).strip()):
                avisos_sin_canal.append({"usuario": str(u.get("User", "")),
                                         "rol": str(u.get("Role", ""))})
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("digest: no se pudo revisar los canales de aviso: %s", e)

    sin_asig = [{"id": str(p.get("ID", "")), "nombre": p.get("Name", "")}
                for p in en_marcha
                if not [x for x in str(p.get("FieldAssigned", "")).split(";") if x.strip()]]

    # Credenciales por vencer/vencidas del grupo. v756 · #16: `cred_venc` = nivel «Important» (vencida o ≤ 30 d, lo de
    # siempre: cuenta como pendiente); `cred_pronto` = «Low» (de 31 d a 2 meses: se ve en el Home, no cuenta)
    cred_venc, cred_pronto = [], []
    try:
        from core import credentials
        if credentials.is_configured():
            for _c in credentials.expiring(grupo, days=credentials.DIAS_AVISO_BAJO):
                (cred_venc if _c.get("nivel") == credentials.NIVEL_IMPORTANTE else cred_pronto).append(_c)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        pass

    # Proyectos sobre presupuesto
    sobre_pres = []
    try:
        from core import expenses
        if expenses.is_configured():
            sobre_pres = expenses.over_budget(grupo)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        pass

    # v646 · Los partes que su autor no revisó en 2 días: la oficina los puede confirmar por él (decisión del usuario)
    partes = []
    try:
        from core import daily_log as _DL, daily_log_ui as _DLU
        _nm = nombres_usuarios()
        for r in _DLU.partes_para_la_oficina(grupo):
            _pid = str(r.get("ProjectID", ""))
            partes.append({"id": _pid, "nombre": name.get(_pid, _pid), "log": str(r.get("ID", "")),
                           "autor": _nm.get(str(r.get("Author", "")), str(r.get("Author", ""))),
                           "desde": str(r.get("Created", ""))[:10], "dias": _DL.dias_sin_revisar(r, hoy)})
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("digest: no se pudieron mirar los partes sin revisar: %s", e)

    avances = [P._num(p.get("Progress")) for p in proys]
    return {
        "grupo": grupo,
        "n_total": len(proys), "n_activos": len(en_marcha),
        "avance_prom": round(sum(avances) / len(avances)) if avances else 0,
        "avance_prom_x": (sum(avances) / len(avances)) if avances else 0.0,   # v731 · sin redondear, para `_pct`
        "horas": round(sum(horas.get(str(p.get("ID", "")), 0.0) for p in proys)),
        "retrasos": retrasos, "alarmas": al,
        "por_vencer": sorted(por_vencer, key=lambda x: x["dias"]),
        "vencidos": sorted(vencidos, key=lambda x: x["dias"]),
        "near_miss": near, "campo_sin_contacto": campo_sin, "sin_asignar": sin_asig,
        "cred_venc": cred_venc, "cred_pronto": cred_pronto, "sobre_presupuesto": sobre_pres,
        "avisos_sin_canal": avisos_sin_canal, "partes_por_revisar": partes,
    }


# ⚠️ `avisos_sin_canal` NO entra aquí: `has_pending` decide si el resumen del día
# tiene algo que decir, y su rejilla es de DIEZ indicadores fijos en 2 filas de 5 (v305; el décimo, los partes
# sin revisar, en v646). Meter un undécimo rompería ese reparto y su guardián. El dato se muestra donde se
# arregla —Planificación · Usuarios— y el agente lo conoce por `digest_text`.
_PENDING_KEYS = ("retrasos", "alarmas", "por_vencer", "vencidos",
                 "near_miss", "campo_sin_contacto", "sin_asignar", "cred_venc",
                 "sobre_presupuesto", "partes_por_revisar")


def has_pending(d) -> bool:
    return any(d.get(k) for k in _PENDING_KEYS)


def _dmy(iso) -> str:
    """«2026-10-02» → «02/10/2026» para lo que se LEE (v561). Los datos del radar guardan
    ISO (se ordenan y comparan así); lo ilegible se deja tal cual, no vacío."""
    try:
        y, m, dd = str(iso)[:10].split("-")
        return f"{int(dd):02d}/{int(m):02d}/{y}"
    except Exception:
        return str(iso or "")


def nombres_usuarios() -> dict:
    """Login → nombre (v561), para MOSTRAR. El radar guarda el login porque es la
    identidad; la IA y el texto de respaldo escribían «appretince» donde la ficha dice
    «apprentice 1». `list_users` ya está cacheado: 0 lecturas nuevas."""
    try:
        return {str(u.get("User", "")): str(u.get("Name") or u.get("User", ""))
                for u in auth.list_users()}
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return {}


def plazo_credencial(dias) -> str:
    """«expired 3 d ago» / «expires today» / «in 5 d» (v561). Salía «VENCIDA» / «en 5 d»
    (español) en el texto de la IA y «(-3d)» en el Home."""
    try:
        n = int(dias)
    except Exception:
        return str(dias)
    if n < 0:
        return t("expired {n} d ago").replace("{n}", str(-n))
    if n == 0:
        return t("expires today")
    return t("in {n} d").replace("{n}", str(n))


def digest_text(d) -> str:
    """Hechos en texto (para el prompt del agente y como fallback sin IA).

    ⚠️ v561 · Lo LEE una persona (la lectura de la IA lo copia, y sin IA sale tal cual):
    fechas DD/MM/YYYY (salía «due 2026-10-02»), nombres en vez de logins y todo en inglés
    (quedaban «VENCIDA», «en N d» y «s/d»)."""
    _nom = nombres_usuarios()
    L = [f"{t('Group')} {d['grupo']}: {d['n_activos']} "
         + t("active project(s) of") + f" {d['n_total']}, "
         + t("average progress") + f" {_pct(d.get('avance_prom_x', d['avance_prom']))}%, {d['horas']} "
         + t("hours recorded.")]
    if d["vencidos"]:
        L.append(t("OVERDUE:") + " " + "; ".join(f"{x['nombre']} ({abs(x['dias'])} d {t('ago')}, {t('end')} {_dmy(x['fin'])})"
                                          for x in d["vencidos"]))
    if d["por_vencer"]:
        L.append(t("Due soon (≤7 d):") + " " + "; ".join(f"{x['nombre']} ({t('in')} {x['dias']} d, {_dmy(x['fin'])})"
                                                    for x in d["por_vencer"]))
    if d["retrasos"]:
        L.append(t("Behind schedule (SPI):") + " " + "; ".join(f"{x['nombre']} ({x['dias']} d)" for x in d["retrasos"]))
    if d["alarmas"]:
        L.append(t("Open alarms:") + " " + "; ".join(f"{x['nombre']} ({x['n']})" for x in d["alarmas"]))
    if d["near_miss"]:
        L.append(t("Recent near misses (≤7 d):") + " "
                 + "; ".join(f"{x['proyecto']} ({_dmy(x['fecha'])}: {x['desc'] or t('no description')})"
                             for x in d["near_miss"]))
    if d["sin_asignar"]:
        L.append(t("No field staff assigned:") + " " + "; ".join(x["nombre"] for x in d["sin_asignar"]))
    if d["campo_sin_contacto"]:
        L.append(t("Field staff without full contact details "
                   "(they cannot be notified):") + " "
                 + ", ".join(_nom.get(str(u), str(u)) for u in d["campo_sin_contacto"]))
    if d.get("avisos_sin_canal"):
        L.append(t("They receive the alarms but have NO email or Telegram (the "
                   "alarm stays in the app and never reaches them):") + " "
                 + ", ".join(f"{_nom.get(x['usuario'], x['usuario'])} ({x['rol']})"
                             for x in d["avisos_sin_canal"]))
    if d.get("cred_venc"):
        L.append(t("Credentials expiring/expired (important):") + " "
                 + "; ".join(f"{_nom.get(str(c['usuario']), str(c['usuario']))} · {c['tipo']} "
                             f"({plazo_credencial(c['dias'])})"
                             for c in d["cred_venc"]))
    if d.get("cred_pronto"):      # v756 · #16: el nivel bajo, dicho como tal
        L.append(t("Credentials expiring within 2 months (low priority):") + " "
                 + "; ".join(f"{_nom.get(str(c['usuario']), str(c['usuario']))} · {c['tipo']} "
                             f"({plazo_credencial(c['dias'])})"
                             for c in d["cred_pronto"]))
    if d.get("sobre_presupuesto"):
        L.append(t("Over budget:") + " "
                 + "; ".join(f"{x['nombre']} ({x['pct']}%)" for x in d["sobre_presupuesto"]))
    if d.get("partes_por_revisar"):
        L.append(t("Daily logs their author has not reviewed for 2 days or more (the office can confirm them):") + " "
                 + "; ".join(f"{x['nombre']} · {x['autor']} ({x['dias']} d)" for x in d["partes_por_revisar"]))
    if len(L) == 1:
        L.append(t("No urgent items."))
    return "\n".join(L)


def invalidar() -> None:
    """v694 · H27 del ciclo 6: la campana sale de `group_digest`, guardado 120 s. Quien escribe algo que la cambia
    (resolver o abrir una alarma, archivar o restaurar una obra) la tira: si no, decía lo de antes hasta 2 min."""
    try:
        group_digest.clear()
    except Exception:
        pass


def owner_digest() -> list:
    """Resumen por grupo para el propietario: [{grupo, activos, avance, retrasos,
    alarmas, vencidos, cred_venc, sobre_presupuesto, pendientes}]."""
    out = []
    try:
        grupos = [g["Group"] for g in auth.list_groups()]
    except Exception:
        grupos = []
    from core import tenant
    for g in grupos:
        try:
            # ⚠️ v379: cada cliente vive en SU libro (v359) y la sesión del propietario
            # no tiene grupo, así que sin este ámbito las N vueltas leían el maestro y
            # el resumen salía idéntico —y vacío— para todos. Dentro del `with`, toda
            # lectura de `group_digest` cae en el libro de ese grupo.
            with tenant.como_grupo(g):
                d = group_digest(g)
        except Exception:
            continue
        out.append({
            "grupo": g,
            "activos": d["n_activos"],
            # v731 · va a la columna «Avance %» del propietario: con la media redondeada, 0,4 salía «0»
            "avance": _pct_tabla(d.get("avance_prom_x", d["avance_prom"])),
            "retrasos": len(d["retrasos"]),
            "alarmas": sum(a["n"] for a in d["alarmas"]),
            "vencidos": len(d["vencidos"]),
            "cred_venc": len(d.get("cred_venc", [])),
            "sobre_presupuesto": len(d.get("sobre_presupuesto", [])),
            "pendientes": has_pending(d),
        })
    out.sort(key=lambda x: -(x["retrasos"] + x["alarmas"] + x["vencidos"]))
    return out


def group_snapshot_text(grupo, max_proys=30) -> str:
    """Listado compacto del portafolio del grupo (contexto en vivo para el agente)."""
    b = _base(grupo)
    proys, delays, horas, alarmas = b["proys"], b["delays"], b["horas"], b["alarmas"]
    if not proys:
        return f"{t('Group')} {grupo} {t('has no projects.')}"
    lines = [f"## LIVE STATUS OF {grupo} ({len(proys)} projects)"]
    for p in proys[:max_proys]:
        pid = str(p.get("ID", ""))
        campo = ", ".join([x for x in str(p.get("FieldAssigned", "")).split(";") if x.strip()]) or t("unassigned")
        extra = []
        d = delays.get(pid)
        if d:
            extra.append(f"retraso {round(d)} d")
        na = alarmas.get(pid, 0)
        if na:
            extra.append(f"{na} alarma(s)")
        lines.append(
            f"- [{pid}] {p.get('Name', '')} | {p.get('Status', '')} | avance {_pct(p.get('Progress'))}% "
            f"| fin est {p.get('EndDateEst', '') or '—'} | campo: {campo} "
            f"| {horas.get(str(p.get('ID', '')), 0.0):.0f} h"
            + (" | " + ", ".join(extra) if extra else ""))
    us = []
    from core import notify as _nt
    for u in auth.list_users(grupo):
        if str(u.get("Role", "")).lower() == "field":
            ok = _nt.contacto_campo_ok(u)          # v613 · la regla de la puerta
            us.append(f"{u.get('User', '')}"
                      + ("" if ok else " " + t("(NO full contact details)")))
    if us:
        lines.append(t("Field staff:") + " " + ", ".join(us))
    return "\n".join(lines)
