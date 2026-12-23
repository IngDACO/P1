# -*- coding: utf-8 -*-
"""Trabajos que NO son obra: entregas, jaulas, andamios… (v726).

## Lo que pidió el usuario (02/12/2026)
- D1 «deliveries, cages, scaffolding, entre otros… pueden ser más» → un CATÁLOGO DE TIPOS por empresa (hoja
  `JobTypes`): nombre, color, si suele ir aislado o dentro de una obra, la credencial que pide, su checklist, el
  servicio del catálogo de precios que lo valora y si pide Pre-Start.
- D2 «que se gestionen de una manera completa, casi como un proyecto» → un trabajo ES una fila de `Projects` con ID
  `JOB-####` (`projects.es_trabajo`): reutiliza el fichaje, los documentos, el tablero, la ruta y las credenciales sin
  copiar nada. `projects.list_projects` los OCULTA por defecto (`incluir_trabajos`), como las localizaciones internas
  (v422): la cartera, el avance, «behind schedule», la curva S y el SPI siguen siendo de obras (T5).
- D3 unos son AISLADOS («su propia trazabilidad desde que se crea hasta que se cierra, como cualquier servicio») y
  otros se ANEXAN a una obra («como parte de sus costos») → `ParentID` (vacío = aislado).
- D4 la constancia del campo, «algo sencillo» → una foto y una línea al marcarlo hecho.
- T2 en el tablero se elige un trabajo CONCRETO o se crea ahí mismo en una línea; el catálogo viejo (TRB, solo un
  nombre y un color, vacío en cliente1) se retira. T4 el campo lo marca hecho y la OFICINA lo cierra.

## El ciclo (columna `Status`)
To schedule → Scheduled (con día y cuadrilla) → In progress (alguien fichó en él) → Done (el campo, con su constancia)
→ Closed (la oficina). Aparte, como en las obras, `ManualStatus`: On hold · Cancelled · Archived; mientras manda,
`Status` dice lo mismo (así `list_projects` oculta los archivados) y `JobJSON.antes` guarda dónde estaba.
"""
import json
import logging
from datetime import date, datetime, timedelta

import streamlit as st

from core import clock, timeclock
from core import projects as P
from core.i18n import d as _d, t
from core.fallos import LecturaFallida

logger = logging.getLogger(__name__)

# ── El catálogo de TIPOS (por empresa) ───────────────────────────────────────
TIPOS_SHEET = "JobTypes"
TIPOS_HEADERS = ["ID", "Group", "Name", "Color", "Mode", "Certs", "Checklist", "ServiceID", "PreStart",
                 "Active", "CreatedBy", "Created"]
MODO_OBRA, MODO_AISLADO = "project", "standalone"

# Los tres que nombró el usuario, para empezar (se crean con «Add the usual ones»; cada empresa añade los suyos).
# ⚠️ El color sale de la paleta del tablero (`roster.PALETA`): un tipo se ve con él en el tablero y en las listas.
# Las credenciales, del catálogo de `credentials` (las mismas que pide una obra).
DEFECTO = (
    {"Name": "Delivery", "Color": "#e67e22", "Mode": MODO_OBRA, "Certs": "",
     "Checklist": "Load list checked\nSite contact called\nUnload area agreed\nDocket signed",
     "Service": "Delivery & transport", "PreStart": "NO"},
    {"Name": "Cages", "Color": "#9b59b6", "Mode": MODO_AISLADO, "Certs": "Working at Heights",
     "Checklist": "Measure the opening\nFix the cage to the structure\nLock and tag\nPhoto of the finished cage",
     "Service": "", "PreStart": "SI"},
    {"Name": "Scaffolding", "Color": "#16a085", "Mode": MODO_OBRA, "Certs": "Working at Heights",
     "Checklist": "Base plates level\nHandrails and toe boards\nScaff tag filled in\nPhoto of the tag",
     "Service": "", "PreStart": "SI"},
)

# ── Los estados de un trabajo ────────────────────────────────────────────────
POR_PROGRAMAR, PROGRAMADO, EN_CURSO, HECHO, CERRADO = "To schedule", "Scheduled", "In progress", "Done", "Closed"
CICLO = (POR_PROGRAMAR, PROGRAMADO, EN_CURSO, HECHO, CERRADO)
EN_PAUSA, CANCELADO, ARCHIVADO = "On hold", "Cancelled", "Archived"
# v727 · «abierto» (la cifra «Open jobs» del Home): aún espera algo, del campo o de la oficina (cerrarlo)
ABIERTOS = (POR_PROGRAMAR, PROGRAMADO, EN_CURSO, HECHO)
MANUALES = (EN_PAUSA, CANCELADO, ARCHIVADO)
# Ya no se planifica ni se ficha en él (el tablero no lo ofrece; el fichaje tampoco).
FUERA = (CERRADO, CANCELADO, ARCHIVADO)
# Cómo se dice cada uno en pantalla (el dato es el de arriba).
ETIQUETA_ESTADO = {POR_PROGRAMAR: "To schedule", PROGRAMADO: "Scheduled", EN_CURSO: "In progress",
                   HECHO: "Done — to close", CERRADO: "Closed", EN_PAUSA: "On hold", CANCELADO: "Cancelled",
                   ARCHIVADO: "Archived"}
_SI = ("SI", "SÍ", "YES", "TRUE", "1")


def _ahora() -> str:
    return clock.now().strftime("%Y-%m-%d %H:%M")


def _libro_de(_hoja) -> str:
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza


def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws_tipos():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(TIPOS_SHEET, tuple(TIPOS_HEADERS))
    except Exception as e:
        logger.warning("jobs: no se pudo abrir %s: %s", TIPOS_SHEET, e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _tipos_cached(libro: str) -> list:
    """⚠️ SIN cabeceras (regla v145): con ellas `get_sheet` CREA la hoja, y un lector no escribe. La crea el primer
    alta. `JobTypes` va en `hojas.HOJAS_LECTURA`: fuera del lote leería vacío para siempre (v461/v507)."""
    from core import hojas
    return hojas.registros(TIPOS_SHEET) or []


def _tipos() -> list:
    return _tipos_cached(_libro_de(TIPOS_SHEET))


def _inval_tipos():
    from core import hojas
    hojas.invalidar(TIPOS_SHEET)
    try:
        _tipos_cached.clear()
    except Exception as e:
        logger.warning("jobs._inval_tipos: %s", e)


def list_tipos(grupo, incluir_inactivos: bool = False) -> list:
    out = [r for r in _tipos() if str(r.get("Group", "")) == str(grupo)]
    if not incluir_inactivos:
        out = [r for r in out if str(r.get("Active", "SI")).strip().upper() in _SI]
    return sorted(out, key=lambda r: str(r.get("Name", "")).casefold())


def get_tipo(tid) -> dict:
    return next((r for r in _tipos() if str(r.get("ID", "")) == str(tid)), {})


def tipo_de(job) -> dict:
    """El tipo de un trabajo: por su ID (JobJSON) y, si no, por el nombre de `Type` en su empresa."""
    d = datos(job)
    tp = get_tipo(d.get("tipo_id", "")) if d.get("tipo_id") else {}
    if tp:
        return tp
    nom = str((job or {}).get("Type", "")).strip().casefold()
    return next((r for r in _tipos() if str(r.get("Group", "")) == str((job or {}).get("Group", ""))
                 and str(r.get("Name", "")).strip().casefold() == nom), {})


def color_tipo(tp, defecto: str = "#2e6da4") -> str:
    from core import roster as R
    return R.color_seguro((tp or {}).get("Color", ""), defecto)


def checklist_de_tipo(tp) -> list:
    return [x.strip() for x in str((tp or {}).get("Checklist", "")).replace("\r", "").split("\n") if x.strip()]


def pide_prestart(tp) -> bool:
    """¿Este tipo pide el Pre-Start para salir del sitio (la regla de v717)? Un tipo que no se encuentra, SÍ: ante la
    duda, la regla del usuario («no se sale de una obra sin su Pre-Start»)."""
    if not tp:
        return True
    return str(tp.get("PreStart", "SI")).strip().upper() in _SI


def _next_tipo_id(ws) -> str:
    from core import hojas
    mx = 0
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    for r in hojas.valores_para_id(ws)[1:]:
        _id = str(r[0] if r else "")
        if _id.startswith("JT-"):
            try:
                mx = max(mx, int(_id.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("JT-", mx, propia=TIPOS_SHEET)


def _valida_tipo(grupo, nombre, modo, excluir="") -> str:
    if not str(nombre or "").strip():
        return t("The type needs a name.")
    if modo not in (MODO_OBRA, MODO_AISLADO):
        return t("Choose whether it is usually part of a project or a standalone service.")
    _n = str(nombre).strip().casefold()
    if any(str(r.get("Name", "")).strip().casefold() == _n and str(r.get("ID", "")) != str(excluir)
           for r in list_tipos(grupo, incluir_inactivos=True)):
        return t("There is already a type called «{n}».", n=str(nombre).strip())
    return ""


def crear_tipo(grupo, nombre, color="#2e6da4", modo=MODO_OBRA, certs="", checklist="", servicio_id="",
               prestart=True, creado_por="") -> tuple:
    err = _valida_tipo(grupo, nombre, modo)
    if err:
        return False, err
    ws = _ws_tipos()
    if ws is None:
        return False, t("Google Sheets is not configured.")
    from core import roster as R
    from core import hojas
    try:
        tid = _next_tipo_id(ws)
    except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
        return False, hojas.aviso_sin_ids()
    fila = [tid, str(grupo), str(nombre).strip(), R.color_seguro(color), modo,
            ";".join(c for c in (certs if isinstance(certs, (list, tuple)) else str(certs or "").split(";"))
                     if str(c).strip()),
            str(checklist or "").strip(), str(servicio_id or ""), "SI" if prestart else "NO", "SI",
            str(creado_por or ""), _ahora()]
    try:
        ws.append_row(fila, value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _inval_tipos()
    return True, tid


def actualizar_tipo(tid, cambios: dict) -> tuple:
    tp = get_tipo(tid)
    if not tp:
        return False, t("Job type not found.")
    if "Name" in cambios or "Mode" in cambios:
        err = _valida_tipo(tp.get("Group"), cambios.get("Name", tp.get("Name")), cambios.get("Mode", tp.get("Mode")),
                           excluir=tid)
        if err:
            return False, err
    ws = _ws_tipos()
    if ws is None:
        return False, t("Google Sheets is not configured.")
    from core.num import col_letter
    try:
        vals = ws.get_all_values()
        fila = next((i + 1 for i, r in enumerate(vals) if r and str(r[0]) == str(tid)), None)
        if fila is None:
            return False, t("Job type not found.")
        col = {h: i + 1 for i, h in enumerate(TIPOS_HEADERS)}
        lote = [{"range": f"{col_letter(col[k])}{fila}", "values": [[str(v)]]}
                for k, v in cambios.items() if k in col and k not in ("ID", "Group")]
        if lote:
            ws.batch_update(lote, value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _inval_tipos()
    return True, t("Job type saved.")


def sembrar(grupo, creado_por="") -> int:
    """Crea los tipos de `DEFECTO` que la empresa aún no tiene (por nombre). Devuelve cuántos creó. El servicio del
    catálogo de precios se busca por su nombre en el catálogo de ESA empresa (si no está, el tipo va sin él)."""
    try:
        from core import catalogo as CAT
        _serv = {str(i.get("Name", "")).strip().casefold(): str(i.get("ID", ""))
                 for i in CAT.list_items(grupo, tipo=CAT.SERVICIO)}
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        _serv = {}
    ya = {str(r.get("Name", "")).strip().casefold() for r in list_tipos(grupo, incluir_inactivos=True)}
    n = 0
    for d in DEFECTO:
        if d["Name"].casefold() in ya:
            continue
        ok, _ = crear_tipo(grupo, d["Name"], d["Color"], d["Mode"], d["Certs"], d["Checklist"],
                           _serv.get(d["Service"].casefold(), "") if d["Service"] else "", d["PreStart"] == "SI",
                           creado_por)
        n += 1 if ok else 0
    return n


# ── Los TRABAJOS ─────────────────────────────────────────────────────────────
def datos(job) -> dict:
    """Lo propio de un trabajo (`JobJSON`), siempre un dict."""
    try:
        d = json.loads(str((job or {}).get("JobJSON", "") or "{}"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def list_jobs(grupo, incluir_archivados: bool = False) -> list:
    out = [p for p in P.list_projects(grupo=grupo, incluir_archivados=incluir_archivados, incluir_trabajos=True)
           if P.es_trabajo(p)]
    return sorted(out, key=lambda p: str(p.get("ID", "")), reverse=True)


def get(jid) -> dict:
    p = P.get_project(jid) if P.es_trabajo(jid) else {}
    return p or {}


def de_obra(grupo, pid) -> list:
    """Los trabajos que forman parte de la obra `pid` (los archivados también: sus horas y costes son de ella)."""
    return [j for j in list_jobs(grupo, incluir_archivados=True) if str(j.get("ParentID", "")) == str(pid)]


def por_alias(pid) -> str:
    """El trabajo que salió de convertir la obra `pid` (T1), o "": un enlace viejo a esa obra abre el trabajo."""
    pid = str(pid or "").strip()
    if not pid:
        return ""
    for j in list_jobs(None, incluir_archivados=True):
        if datos(j).get("desde") == pid:
            return str(j.get("ID", ""))
    return ""


def estado(job) -> str:
    m = str((job or {}).get("ManualStatus", "")).strip()
    return m if m in MANUALES else (str((job or {}).get("Status", "")) or POR_PROGRAMAR)


def es_aislado(job) -> bool:
    return not str((job or {}).get("ParentID", "")).strip()


def cuadrilla(job) -> list:
    return [x.strip() for x in str((job or {}).get("FieldAssigned", "")).split(";") if x.strip()]


def franja(job) -> tuple:
    f = datos(job).get("franja") or ["", ""]
    return (str(f[0] or ""), str(f[1] or "")) if isinstance(f, (list, tuple)) and len(f) == 2 else ("", "")


def concepto_factura(job) -> str:
    """La línea de su factura (v727): «Lift delivery — Manly Pacific Hotel (quote 0002)»; del catálogo, el servicio."""
    pr = datos(job).get("precio") or {}
    nom = str((job or {}).get("Name", "")).strip()
    if pr.get("origen") == "quote" and pr.get("numero"):
        return f"{nom} (quote {pr.get('numero')})"          # texto de la FACTURA, no de la pantalla
    if pr.get("origen") == "catalogue" and pr.get("concepto") and str(pr.get("concepto")).strip() != nom:
        return f"{pr.get('concepto')} — {nom}"
    return nom or str((job or {}).get("ID", ""))


def etiqueta(job, corta: bool = False) -> str:
    """«JOB-0001 · Delivery · Deliver rails and brackets» (corta: sin el ID)."""
    tp = str((job or {}).get("Type", "")).strip()
    base = " · ".join(x for x in (tp, str((job or {}).get("Name", "")).strip()) if x)
    return base if corta else f"{(job or {}).get('ID', '')} · {base}"


def _hist(d, evento, usuario, nota="") -> dict:
    d.setdefault("historia", []).append({"e": evento, "f": _ahora(), "u": str(usuario or ""), "n": str(nota or "")})
    return d


def _guardar(jid, d, campos=None) -> tuple:
    c = dict(campos or {})
    c["JobJSON"] = json.dumps(d, ensure_ascii=False, default=str)
    return P.update_project(jid, c)


def _iso(x) -> str:
    if isinstance(x, datetime):
        return x.date().isoformat()
    if isinstance(x, date):
        return x.isoformat()
    return str(x or "").strip()[:10]


def _hhmm(x) -> str:
    """«HH:MM» (también un `time`) → «HH:MM»; lo que no sea una hora válida («25:00», «6am»), ""."""
    if hasattr(x, "hour") and hasattr(x, "minute"):
        return "%02d:%02d" % (x.hour, x.minute)
    try:
        h, m = (int(p) for p in str(x or "").strip().split(":")[:2])
        return "%02d:%02d" % (h, m) if 0 <= h <= 23 and 0 <= m <= 59 else ""
    except Exception:
        return ""


def valida(grupo, tipo_id, titulo, parent_id="", desde="", hasta="", h_ini="", h_fin="") -> str:
    """El motivo por el que no se puede guardar, o "" (una definición para el alta, la edición y el tablero)."""
    tp = get_tipo(tipo_id)
    if not tp or str(tp.get("Group", "")) != str(grupo):
        return t("Choose the type of job.")
    if not str(titulo or "").strip():
        return t("Say what the job is (one line).")
    if parent_id:
        _o = P.get_project(parent_id) or {}
        if not _o or P.es_trabajo(_o) or P.es_interno(_o) or str(_o.get("Group", "")) != str(grupo):
            return t("The project it belongs to was not found.")
    d1, d2 = _iso(desde), _iso(hasta)
    if d1 and d2 and d2 < d1:
        return t("The end date is before the start date.")
    a, b = _hhmm(h_ini), _hhmm(h_fin)
    if (str(h_ini or "").strip() and not a) or (str(h_fin or "").strip() and not b):
        return t("The time window is not a time (use HH:MM).")
    if a and b and b <= a:
        return t("The time window ends before it starts.")
    return ""


def crear(grupo, tipo_id, titulo, parent_id="", cliente="", cliente_id="", desde="", hasta="", h_ini="", h_fin="",
          direccion="", lat="", lng="", crew=(), checklist=None, instrucciones="", precio=None, creado_por="",
          al_tablero: bool = True, desde_obra: str = "", estado_inicial: str = "", avisos: list = None) -> tuple:
    """Da de alta un trabajo. (ok, JOB-#### | motivo). Con día y cuadrilla nace «Scheduled» y, si `al_tablero`, se
    pone en el tablero de esas personas esos días, con su franja (sin pisar lo que ya tengan: se AÑADE).

    v777 · `avisos` = una lista donde deja lo que NO salió aunque el trabajo sí esté creado (PLA-08: no llegó al tablero); y a la
    cuadrilla se le avisa (PLA-14, `avisar_cuadrilla`)."""
    err = valida(grupo, tipo_id, titulo, parent_id, desde, hasta, h_ini, h_fin)
    if err:
        return False, err
    tp = get_tipo(tipo_id)
    crew = [str(u) for u in (crew or []) if str(u).strip()]
    d1 = _iso(desde)
    d2 = _iso(hasta) or d1
    a, b = _hhmm(h_ini), _hhmm(h_fin)
    obra = P.get_project(parent_id) if parent_id else {}
    if obra:
        cliente = cliente or str(obra.get("Client", ""))
        cliente_id = cliente_id or str(obra.get("ClientID", ""))
        if not str(direccion or "").strip():
            direccion, lat, lng = obra.get("Location", ""), obra.get("Lat", ""), obra.get("Lng", "")
    est = estado_inicial or (PROGRAMADO if (d1 and crew) else POR_PROGRAMAR)
    d = {"tipo_id": str(tp.get("ID", "")), "franja": [a, b],
         "checklist": list(checklist) if checklist is not None else checklist_de_tipo(tp)}
    if precio:
        d["precio"] = dict(precio)
    if desde_obra:
        d["desde"] = str(desde_obra)
    _hist(d, "Created", creado_por)
    if est == PROGRAMADO:
        _hist(d, PROGRAMADO, creado_por)
    ok, jid = P.create_project(
        grupo, str(titulo).strip(), cliente=str(cliente or ""), ubicacion=str(direccion or ""),
        campo_asignados=crew, fecha_inicio=d1, fecha_fin_est=d2, creado_por=creado_por,
        instrucciones=str(instrucciones or ""), lat=lat, lng=lng, certs_req=str(tp.get("Certs", "")),
        cliente_id=str(cliente_id or ""), tipo=str(tp.get("Name", "")), parent_id=str(parent_id or ""),
        job_json=json.dumps(d, ensure_ascii=False, default=str), prefijo_id=P.PREFIJO_TRABAJO, estado=est)
    if not ok:
        return False, jid
    if al_tablero and crew and d1 and est in (PROGRAMADO, EN_CURSO):
        _al_tablero(grupo, jid, crew, d1, d2, a, b, avisos)
    if crew and d1 and est in (PROGRAMADO, EN_CURSO):
        avisar_cuadrilla(grupo, jid, {"name": titulo, "type": tp.get("Name", ""), "where": direccion}, crew, (), (d1, d2, a, b))
    return True, jid


SIN_TABLERO = "It is saved, but it is NOT on the board (the board could not be written): open its Schedule and save the plan again."


def _al_tablero(grupo, jid, crew, d1, d2, a, b, avisos=None, quitar=False) -> None:
    """Pone el trabajo en el tablero (con `quitar`, en vez de lo que tuviera desde hoy, en la MISMA escritura) y, si no se pudo, lo
    deja en `avisos`.

    ⚠️ v777 · PLA-08: nadie miraba lo que devolvía el tablero. Con un 429 salía «created and on the board» sin estarlo, y al
    reprogramar, que quitaba primero los días viejos, el trabajo desaparecía del tablero con «Job scheduled.»."""
    mal = True
    try:
        from core import roster as R
        hoy = clock.today(grupo)
        if crew and d1:
            r = R.anadir_trabajo(grupo, jid, crew, d1, d2, a, b, quitar_desde=hoy if quitar else None)
            mal = bool(r.get("error"))
        else:
            mal = R.limpiar_proyecto(grupo, jid, desde=hoy) is None
    except Exception as e:
        logger.warning("jobs: el tablero de %s: %s", jid, e)
    if mal and avisos is not None:
        avisos.append(t(SIN_TABLERO) if crew and d1 else
                      t("The board could not be changed: take it off by hand in Planning → Panel."))


def _cuando(d1, d2, a, b) -> str:
    from core.num import dmy
    s = dmy(d1) if not d2 or d2 == d1 else f"{dmy(d1)} – {dmy(d2)}"
    return s + (f" · {a}–{b}" if a and b else "")


def avisar_cuadrilla(grupo, jid, info, nuevos, fuera, cuando, cambiados=(), motivo="") -> int:
    """v777 · PLA-14, decidido por el usuario (D9): a la cuadrilla se le avisa UNA vez de un trabajo nuevo, cambiado o cancelado.
    `nuevos` = quien entra; `cambiados` = quien ya estaba y ve otro día u hora; `fuera` = quien sale (o todos, si se cancela).
    De un trabajo cuyos días ya pasaron, nada. Un aviso que falla no deshace lo guardado. → a cuántos les llegó.

    ⚠️ La oficina creaba la entrega de mañana a las 07:00 y a quien iba no le llegaba nada: lo veía si abría la app."""
    d1, d2, a, b = cuando
    if not d1 or (d2 or d1) < clock.today(grupo).isoformat():
        return 0
    from core import maps, notify
    from core.notify import ajeno                                           # v778 · IAS-18
    nom = ajeno(" · ".join(x for x in (str(info.get("type") or ""), str(info.get("name") or "")) if x) or jid)
    donde = ajeno(str(info.get("where") or "").strip())
    _lin = [f"{_d('When')}: {_cuando(d1, d2, a, b)}"]
    if donde:
        _u = maps.maps_url(str(info.get("where")).strip())
        _lin.append(f'{_d("Where")}: ' + (f'<a href="{_u}">{donde}</a>' if _u else donde))
    n = 0
    for quien, asunto, cab in ((nuevos, _d("New job"), _d("You have a new job:")),
                               (cambiados, _d("Job changed"), _d("The plan of this job changed:")),
                               (fuera, _d("Job cancelled") if info.get("cancelado") else _d("Job no longer yours"),
                                _d("This job was cancelled:") if info.get("cancelado") else _d("You are no longer on this job:"))):
        for u in dict.fromkeys(str(x) for x in quien or ()):
            try:
                r = notify.notify_user(u, f"🧰 {asunto}: {nom}",
                                       [f"{cab} <b>{nom}</b> ({jid})."] + ([f"{_d('Reason')}: {ajeno(motivo)}"] if motivo else []) + _lin,
                                       notify.app_url())
                n += 1 if r.get("email") or r.get("telegram") else 0
            except Exception as e:
                logger.warning("jobs: el aviso de %s a %s: %s", jid, u, e)
    return n


def _info(job) -> dict:
    return {"name": job.get("Name", ""), "type": tipo_de(job).get("Name", "") or job.get("Type", ""), "where": job.get("Location", "")}


def editar(jid, usuario, titulo=None, parent_id=None, cliente=None, cliente_id=None, direccion=None, lat=None,
           lng=None, instrucciones=None, checklist=None, precio=None, tipo_id=None) -> tuple:
    """Cambia lo que no es el plan (el plan es `programar`). Lo que llega como None no se toca."""
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    d = datos(job)
    campos = {}
    if tipo_id is not None and tipo_id != d.get("tipo_id"):
        tp = get_tipo(tipo_id)
        if not tp or str(tp.get("Group", "")) != str(job.get("Group", "")):
            return False, t("Choose the type of job.")
        d["tipo_id"] = tipo_id
        campos["Type"] = str(tp.get("Name", ""))
        campos["RequiredCerts"] = str(tp.get("Certs", ""))
    if titulo is not None:
        if not str(titulo).strip():
            return False, t("Say what the job is (one line).")
        campos["Name"] = str(titulo).strip()
    if parent_id is not None:
        err = valida(job.get("Group"), d.get("tipo_id") or tipo_de(job).get("ID"), campos.get("Name", job.get("Name")),
                     parent_id)
        if err:
            return False, err
        campos["ParentID"] = str(parent_id or "")
    for k, v in (("Client", cliente), ("ClientID", cliente_id), ("Location", direccion), ("Lat", lat),
                 ("Lng", lng), ("Instructions", instrucciones)):
        if v is not None:
            campos[k] = str(v)
    if checklist is not None:
        d["checklist"] = [str(x).strip() for x in checklist if str(x).strip()]
    if precio is not None:
        d["precio"] = dict(precio)
    return _guardar(jid, d, campos)


def programar(jid, usuario, desde, hasta="", h_ini="", h_fin="", crew=(), al_tablero: bool = True, avisos: list = None) -> tuple:
    """Pone (o cambia) día, franja y cuadrilla. Lo que ya estaba en el tablero de este trabajo desde hoy se quita y
    se vuelve a poner con lo nuevo (el pasado queda como se planificó, regla v670). `avisos`, como en `crear`."""
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    d = datos(job)
    err = valida(job.get("Group"), d.get("tipo_id") or tipo_de(job).get("ID"), job.get("Name"),
                 str(job.get("ParentID", "")), desde, hasta, h_ini, h_fin)
    if err:
        return False, err
    crew = [str(u) for u in (crew or []) if str(u).strip()]
    d1 = _iso(desde)
    d2 = _iso(hasta) or d1
    a, b = _hhmm(h_ini), _hhmm(h_fin)
    _antes = (_iso(job.get("StartDate")), _iso(job.get("EndDateEst")) or _iso(job.get("StartDate")), *franja(job))
    _crew0 = cuadrilla(job)
    d["franja"] = [a, b]
    est = estado(job)
    nuevo = est
    if est == POR_PROGRAMAR and d1 and crew:
        nuevo = PROGRAMADO
        _hist(d, PROGRAMADO, usuario)
    elif est == PROGRAMADO and not (d1 and crew):
        nuevo = POR_PROGRAMAR
    campos = {"StartDate": d1, "EndDateEst": d2, "FieldAssigned": ";".join(crew)}
    if nuevo != est and est not in MANUALES:
        campos["Status"] = nuevo
    ok, msg = _guardar(jid, d, campos)
    if not ok:
        return ok, msg
    _pone = bool(al_tablero and crew and d1 and nuevo in (PROGRAMADO, EN_CURSO))
    _al_tablero(job.get("Group"), jid, crew if _pone else (), d1 if _pone else "", d2, a, b, avisos, quitar=True)
    # v777 · PLA-14: a quien entra, a quien sale y, si cambió el día o la hora, a quien sigue. Sin cambios, a nadie
    if est in (POR_PROGRAMAR, PROGRAMADO, EN_CURSO):
        g, _ahora_ = job.get("Group"), (d1, d2, a, b)
        _sale = [u for u in _crew0 if u not in crew]
        if d1:
            avisar_cuadrilla(g, jid, _info(job), [u for u in crew if u not in _crew0 or not _antes[0]], (), _ahora_,
                             cambiados=[u for u in crew if u in _crew0] if _antes[0] and _antes != _ahora_ else ())
        avisar_cuadrilla(g, jid, _info(job), (), _sale if d1 else _crew0, _antes)
    return True, t("Job scheduled.") if nuevo == PROGRAMADO else t("Job saved.")


def desde_tablero(jid, usuario_campo, fechas, quien="") -> None:
    """Se asignó el trabajo en el tablero (T2: es como se planifica): la persona entra en su cuadrilla, sus días
    cubren los asignados y, si estaba «To schedule», pasa a «Scheduled». Una sola escritura, y nada si no cambia."""
    job = get(jid)
    if not job or estado(job) in FUERA:
        return
    fs = sorted(x for x in (_iso(f) for f in (fechas or ())) if x)
    a = _iso(job.get("StartDate"))
    b = _iso(job.get("EndDateEst")) or a
    na = min([x for x in [a] + fs if x] or [""])
    nb = max([x for x in [b] + fs if x] or [""])
    crew = cuadrilla(job)
    if usuario_campo and str(usuario_campo) not in crew:
        crew.append(str(usuario_campo))
    campos = {}
    if na != a:
        campos["StartDate"] = na
    if nb != b:
        campos["EndDateEst"] = nb
    if ";".join(crew) != str(job.get("FieldAssigned", "")):
        campos["FieldAssigned"] = ";".join(crew)
    d = datos(job)
    if estado(job) == POR_PROGRAMAR and na and crew:
        campos["Status"] = PROGRAMADO
        _hist(d, PROGRAMADO, quien, "on the board")
    if campos:
        _ok = _guardar(jid, d, campos)[0]
        # v777 · PLA-14: a quien se acaba de poner (o a quien ya estaba y ahora va otro día)
        _entra = str(usuario_campo) not in cuadrilla(job) or not a
        if _ok and usuario_campo and na:
            avisar_cuadrilla(job.get("Group"), jid, _info(job), [usuario_campo] if _entra else (), (),
                             ((fs[0], fs[-1]) if _entra and fs else (na, nb)) + franja(job), cambiados=() if _entra else [usuario_campo])


def _cambiar(jid, usuario, nuevo, nota="", campos=None, permitido=None) -> tuple:
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    est = estado(job)
    if permitido is not None and est not in permitido:
        return False, t("This job is «{e}»: that can't be done now.", e=t(ETIQUETA_ESTADO.get(est, est)))
    d = datos(job)
    _hist(d, nuevo, usuario, nota)
    c = dict(campos or {})
    c["Status"] = nuevo
    return _guardar(jid, d, c)


def al_fichar(jid, usuario) -> None:
    """Alguien fichó en el trabajo: «In progress» si aún no lo estaba (best-effort: un fallo aquí no puede impedir
    fichar). Lo llama `timeclock.clock_in`."""
    try:
        job = get(jid)
        if job and estado(job) in (POR_PROGRAMAR, PROGRAMADO):
            _okc, _mc = _cambiar(jid, usuario, EN_CURSO, "clocked in")
            if not _okc:            # v742 · el fichaje vale igual; el trabajo sigue en su estado: se apunta
                logger.warning("jobs.al_fichar %s: no pasó a «In progress»: %s", jid, _mc)
    except Exception as e:
        logger.warning("jobs.al_fichar %s: %s", jid, e)


def marcar_hecho(jid, usuario, nota, fotos=(), marcados=None) -> tuple:
    """El campo (o la oficina) lo da por HECHO con su constancia: una línea y, si se puede, fotos (D4). Las fotos van
    a los documentos del trabajo en Drive, como las de una obra. `fotos` = [(nombre, bytes, mime)]."""
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    if estado(job) in FUERA + (EN_PAUSA,):
        return False, t("This job is «{e}»: that can't be done now.", e=t(ETIQUETA_ESTADO.get(estado(job), "")))
    if not str(nota or "").strip():
        return False, t("Write one line about how it went (what was done, who signed).")
    ids, sin_files = [], 0
    if fotos:
        try:
            from core import drive_store
            # ⚠️ v767 · Codex ALL04: sin Drive las fotos se tiraban sin decirlo y el trabajo quedaba hecho. No se marca:
            # la pantalla pregunta antes (`jobs_ui._enviar_hecho`) y ofrece mandarlo sin la foto.
            if not drive_store.is_configured():
                return False, t("Drive is not connected, so the photo could not be saved: nothing was marked. "
                                "Send it without the photo, or try again later.")
            for nom, data, mime in fotos:
                _n = P.nombre_libre(jid, f"{clock.now().strftime('%Y-%m-%d %H-%M')} {nom}")
                fid = drive_store.upload(jid, _n, data, mime or "image/jpeg")
                # v742 · subida y SIN su línea en Files: va con el trabajo igual (no se vuelve a subir) y se dice
                _okd, _md = P.add_document(jid, _n, "foto", fid, usuario)
                if not _okd:
                    logger.warning("jobs.marcar_hecho: la foto %s de %s no entró en Files: %s", fid, jid, _md)
                    sin_files += 1
                ids.append(fid)
        except Exception as e:
            logger.warning("jobs.marcar_hecho: fotos de %s: %s", jid, e)
            return False, t("The photo could not be uploaded. Try again, or send it without the photo.")
    d = datos(job)
    d["hecho"] = {"u": str(usuario or ""), "f": _ahora(), "nota": str(nota).strip(), "fotos": ids}
    if marcados is not None:
        d["hecho"]["checklist"] = [str(x) for x in marcados]
    _hist(d, HECHO, usuario, str(nota).strip())
    ok, msg = _guardar(jid, d, {"Status": HECHO})
    if ok and sin_files:
        msg = str(msg) + " " + t("{n} photo(s) are saved with the job, but did not reach its Files.", n=sin_files)
    return ok, msg


def reabrir(jid, usuario) -> tuple:
    """v777 · PLA-21: también uno CERRADO por error (no tenía vuelta: había que crear otro, con las horas y el dinero partidos)."""
    return _cambiar(jid, usuario, EN_CURSO, "reopened", permitido=(HECHO, CERRADO))


def cerrar(jid, usuario) -> tuple:
    """La OFICINA lo cierra (T4). Solo un trabajo hecho: si el campo no lo marcó, la oficina lo marca antes."""
    return _cambiar(jid, usuario, CERRADO, permitido=(HECHO,))


def pausar(jid, usuario) -> tuple:
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    est = estado(job)
    if est in FUERA or est == EN_PAUSA:
        return False, t("This job is «{e}»: that can't be done now.", e=t(ETIQUETA_ESTADO.get(est, est)))
    d = datos(job)
    d["antes"] = est
    _hist(d, EN_PAUSA, usuario)
    return _guardar(jid, d, {"Status": EN_PAUSA, "ManualStatus": EN_PAUSA})


def reanudar(jid, usuario) -> tuple:
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    if estado(job) != EN_PAUSA:
        return False, t("This job is not on hold.")
    d = datos(job)
    volver = d.pop("antes", "") or (PROGRAMADO if job.get("StartDate") and cuadrilla(job) else POR_PROGRAMAR)
    _hist(d, volver, usuario, "resumed")
    return _guardar(jid, d, {"Status": volver, "ManualStatus": ""})


def cancelar(jid, usuario, motivo="", avisos: list = None) -> tuple:
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    if estado(job) in FUERA:
        return False, t("This job is «{e}»: that can't be done now.", e=t(ETIQUETA_ESTADO.get(estado(job), "")))
    d = datos(job)
    d["antes"] = estado(job)
    _hist(d, CANCELADO, usuario, motivo)
    ok, msg = _guardar(jid, d, {"Status": CANCELADO, "ManualStatus": CANCELADO})
    if ok:
        g = job.get("Group")
        _al_tablero(g, jid, (), "", "", "", "", avisos)
        _i = _iso(job.get("StartDate"))
        avisar_cuadrilla(g, jid, dict(_info(job), cancelado=True), (), cuadrilla(job),
                         (_i, _iso(job.get("EndDateEst")) or _i, *franja(job)), motivo=str(motivo or "").strip())
    return ok, msg


def archivar(jid, usuario) -> tuple:
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    if estado(job) not in (CERRADO, CANCELADO):
        return False, t("Only a closed or cancelled job can be archived.")
    d = datos(job)
    d["antes"] = estado(job)
    _hist(d, ARCHIVADO, usuario)
    return _guardar(jid, d, {"Status": ARCHIVADO, "ManualStatus": ARCHIVADO})


def restaurar(jid, usuario) -> tuple:
    """Lo archivado o cancelado VUELVE (regla v340: lo que se archiva tiene camino de vuelta). Un archivado vuelve a
    como estaba (Closed o Cancelled); uno cancelado, a «To schedule»: sus días y su gente se quedan, y programarlo lo
    vuelve a poner en el tablero (al cancelarlo salió de él)."""
    job = get(jid)
    if not job:
        return False, t("Job not found.")
    est = estado(job)
    if est not in (ARCHIVADO, CANCELADO):
        return False, t("Only an archived or cancelled job can be restored.")
    d = datos(job)
    if est == ARCHIVADO:
        volver = d.pop("antes", "")
        volver = volver if volver in (CERRADO, CANCELADO) else CERRADO
    else:
        d.pop("antes", None)
        volver = POR_PROGRAMAR
    _hist(d, volver, usuario, "restored")
    return _guardar(jid, d, {"Status": volver, "ManualStatus": volver if volver in MANUALES else ""})


def sin_cargo(job) -> bool:
    """v782 · B18 (AL10 de Codex): un trabajo que NO se cobra, dicho a propósito. Un 0 a secas es «todavía sin precio»."""
    return bool((datos(job).get("precio") or {}).get("gratis"))


def necesita_prestart(job) -> bool:
    return pide_prestart(tipo_de(job))


def del_dia(job, dia) -> bool:
    """¿El trabajo está planificado ese día (entre su inicio y su fin)?"""
    d = _iso(dia)
    a, b = _iso(job.get("StartDate")), _iso(job.get("EndDateEst")) or _iso(job.get("StartDate"))
    return bool(a) and a <= d <= (b or a)


def de_persona(grupo, usuario, desde=None, dias: int = 7) -> list:
    """Los trabajos de esa persona (cuadrilla) que siguen abiertos y caen de `desde` (hoy) a `dias` días más, o no
    tienen fecha; los de hoy primero. Para su pantalla del campo."""
    hoy = desde or clock.today(grupo)
    hasta = (hoy + timedelta(days=dias)).isoformat()
    out = []
    for j in list_jobs(grupo):
        if str(usuario) not in cuadrilla(j) or estado(j) in FUERA:
            continue
        a = _iso(j.get("StartDate"))
        b = _iso(j.get("EndDateEst")) or a
        if a and (a > hasta or (b and b < hoy.isoformat() and estado(j) != EN_CURSO)):
            continue
        out.append(j)
    return sorted(out, key=lambda j: (not del_dia(j, hoy), _iso(j.get("StartDate")) or "9999", str(j.get("ID"))))
