"""
Pre-Start diario (Daily Pre-Start) — registro de la charla de seguridad antes de
empezar en obra, por proyecto. Basado en el formato de CI Liftworx.

Flujo al enviar: genera el PDF (marca = nombre del grupo) → lo archiva en la carpeta
del proyecto en Drive + lo registra como documento → guarda una fila en la hoja
`PreStarts` → si hay Near Miss/Hazard, abre una alarma del proyecto.

Nombre de archivo: `ddmmyyyy AB CD EF.pdf` (fecha + iniciales de los asistentes).
"""
import io
import json
import logging

import streamlit as st

from core import timeclock
from core import clock
from core import columnas
from core.num import parse_date as _parse_date, col_letter as _col_letter

from core.i18n import t
logger = logging.getLogger(__name__)

SHEET   = "PreStarts"
HEADERS = ["ID", "ProjectID", "Group", "Date", "Time", "Location", "FacilitatedBy",
           "ActivityNotes", "NearMiss", "NearMissDesc", "S1JSON", "S3JSON",
           "GeneralNotes", "Attendees", "File", "DriveID", "CreatedBy", "Created"]
# El mensaje de la alarma que abre un near miss (`submit`); inglés fijo: es el DATO (y empieza por uno de
# `alerts.PREFIJOS_SEGURIDAD`, así que es de seguridad: no se cierra sin nota). v733 · también con él se encuentra.
MSG_NEAR_MISS = "Near Miss/Hazard reported in the Pre-Start"

# Sección 1 — YES/NO
# ⚠️ La CLAVE es el dato y el TEXTO es lo que se lee. En la hoja se guarda
# `{"permisos": "YES", …}` — la clave, nunca el texto—, así que traducir la segunda
# columna no toca ni un registro histórico. El texto vuelve al INGLÉS (v436), que es
# además la lengua del formulario original de CI Liftworx que esto calca (v172 los
# había pasado al español para que coincidieran con la pantalla; ahora coinciden en
# inglés, porque la pantalla también se traduce).
CHECKS_S1 = [
    ("permisos",        "Permits obtained and reviewed for changes since issue"),
    ("toolbox",         "Builder's toolbox notes reviewed and discussed"),
    ("subcontratistas", "Coordination with subcontractors and other trades on site"),
    ("preop",           "Daily pre-operational checks/inspections completed or allocated"),
]
# Sección 3 — Shaft Protection: NO/YES/N/A
CHECKS_S3 = [
    ("cages",        "Landing cages intact (fixed, secure, no unacceptable gaps)"),
    ("landings",     "Landings clear of debris and tools that could fall into the shaft"),
    ("penetrations", "Shaft penetrations adequately covered"),
]
OPTS_YN  = ["YES", "NO"]
OPTS_YNA = ["YES", "NO", "N/A"]



def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378).

    Va como primer argumento del lector cacheado para que la clave distinga
    inquilinos. No se usa dentro: `hojas.registros` resuelve el libro por su
    cuenta; aquí solo hace falta que el VALOR entre en la clave.
    """
    from core import timeclock
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza

def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("prestart: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """Registros de SHEET (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(SHEET, HEADERS) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(SHEET))
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


_LABELS = {k: v for k, v in CHECKS_S1} | {k: v for k, v in CHECKS_S3}


def leer(r) -> dict:
    """Descompone una fila de pre-start en algo legible (v158).

    ⚠️ S1JSON/S3JSON/Asistentes se escribían desde v97 y **nadie los leía**: el
    historial solo mostraba fecha/facilitador/near-miss. Un check en **NO** es
    una alerta de seguridad y quedaba invisible sin abrir el PDF.

    Devuelve {checks:[{label,estado}], n_no, asistentes:[...], near_miss, ...}.
    """
    import json as _json

    def _parse(col):
        try:
            return _json.loads(r.get(col, "") or "{}")
        except Exception:
            return {}

    s1, s3 = _parse("S1JSON"), _parse("S3JSON")
    checks = []
    for k, v in list(s1.items()) + list(s3.items()):
        checks.append({"label": _LABELS.get(k, k), "estado": str(v).upper()})
    n_no = sum(1 for c in checks if c["estado"] == "NO")

    try:
        asist = _json.loads(r.get("Attendees", "") or "[]")
    except Exception:
        asist = []

    return {
        "id": r.get("ID", ""), "fecha": r.get("Date", ""), "hora": r.get("Time", ""),
        "facilitador": r.get("FacilitatedBy", ""), "location": r.get("Location", ""),
        "near_miss": str(r.get("NearMiss", "")).upper() == "YES",
        "near_miss_desc": r.get("NearMissDesc", ""),
        "checks": checks, "n_no": n_no,
        "act_notes": r.get("ActivityNotes", ""), "gen_notes": r.get("GeneralNotes", ""),
        "asistentes": [str(a.get("name", "")).strip() for a in asist if a.get("name")],
        # ⚠️ v418: los LOGINS de quienes constan y se eligieron de la lista. Es lo que
        # permite a `pendiente_de_firma` casar exacto en vez de por nombre —que puede
        # repetirse—. Los tecleados a mano no traen login y siguen casando por nombre.
        "asistentes_usuarios": [str(a.get("usuario", "")).strip() for a in asist
                                if str(a.get("usuario", "") or "").strip()],
        # ⚠️ Los que NO traen login: son los únicos con los que vale casar por NOMBRE
        # cuando quien pregunta sí tiene login. Si se comparara contra todos, el
        # respaldo por nombre anularía el desempate y firmar una «Mei Chen» apagaría
        # el aviso de la otra — que es justo lo que este dato viene a evitar.
        "asistentes_crudos": asist,             # v770 · para saber a quién le falta su hoja (`firma_sin_hoja`)
        "asistentes_sin_login": [str(a.get("name", "")).strip() for a in asist
                                 if a.get("name")
                                 and not str(a.get("usuario", "") or "").strip()],
        "archivo": r.get("File", ""), "drive_id": r.get("DriveID", ""),
    }


def de_hoy(grupo) -> list:
    """v588 · Los pre-start de HOY del grupo (el día local del grupo, `clock`): la portada
    de Tools los cuenta en su tarjeta."""
    from core import clock
    hoy = clock.today(grupo)
    g = str(grupo or "").strip().lower()
    # ⚠️ v767 · A15 (Codex BCL03): por FECHA; comparar el texto con el ISO dejaba fuera un «03/12/2026»
    return [r for r in _records() if str(r.get("Group", "")).strip().lower() == g
            and _parse_date(r.get("Date")) == hoy]


def _orden(r) -> tuple:
    """v767 · Codex BCL02 · La clave para ordenar actas: su DÍA (leído con `parse_date`), su hora y cuándo se
    registró. Una sin fecha legible, al final."""
    _d = _parse_date(r.get("Date"))
    return (_d.isoformat() if _d else "", str(r.get("Time", "") or ""), str(r.get("Created", "") or ""))


def list_prestarts(pid) -> list:
    """Pre-starts de un proyecto, más recientes primero.
    ⚠️ v767 · Codex BCL02: por su FECHA, no por el orden de carga al revés: una puesta al día de un día pasado,
    cargada hoy, salía «Latest» por delante de la de hoy."""
    out = [r for r in _records() if str(r.get("ProjectID", "")) == str(pid)]
    return sorted(out, key=_orden, reverse=True)


def _llano(x) -> str:
    return " ".join(str(x or "").split())


def alarmas_de_near_miss(filas, alarmas) -> dict:
    """v733 · D1 (decisión del usuario, 07/12/2026): `{ID del Pre-Start: la alarma que abrió su near miss}`.

    Un near miss contaba 7 días en «Needs you today» y en el resumen aunque ya se hubiera revisado; ahora deja de
    contar cuando se resuelve SU alarma. No hay un ID que los una: `submit` abre la alarma justo después de guardar
    el Pre-Start, así que se casan por lo que `submit` escribe en los dos sitios — la misma obra, el mismo autor, el
    mensaje `MSG_NEAR_MISS` con su descripción (`alerts.ampliar` añade al FINAL: se mira el principio) y de ese momento
    en adelante. Uno a uno y por orden: dos near miss iguales el mismo día no se quedan con la misma alarma.
    ⚠️ Sin alarma encontrada (no se pudo abrir, o es anterior), el near miss no se da por revisado: sigue contando."""
    out, usadas = {}, set()
    for r in sorted(filas, key=lambda x: str(x.get("Created", "") or x.get("Date", ""))):
        pid = str(r.get("ProjectID", ""))
        autor = str(r.get("CreatedBy", "")).strip().lower()
        desc = _llano(r.get("NearMissDesc"))
        msg = MSG_NEAR_MISS + (": " + desc if desc else "")
        desde = str(r.get("Created", "") or r.get("Date", ""))[:16]
        cands = sorted((a for a in alarmas
                        if str(a.get("ID", "")) not in usadas
                        and str(a.get("ProjectID", "")) == pid and str(a.get("Type", "")) == "problema"
                        and str(a.get("CreatedBy", "")).strip().lower() == autor
                        and _llano(a.get("Message")).startswith(msg)
                        and str(a.get("Date", ""))[:16] >= desde),
                       key=lambda a: str(a.get("Date", "")))
        if cands:
            usadas.add(str(cands[0].get("ID", "")))
            out[str(r.get("ID", ""))] = cands[0]
    return out


def hecho_hoy(pid, grupo: str = "", dia=None) -> bool:
    """¿La obra tiene ya el Pre-Start de HOY? (v374) · `dia`: el de otro día (v717, R3: el cierre de un olvido).

    ⚠️ Por OBRA y DÍA, **no por persona**: el Pre-Start es la charla de seguridad del
    SITIO —una por obra y día, con sus asistentes—, así que si el facilitador ya la
    hizo, al resto de la cuadrilla no hay nada que recordarle. Decisión del usuario.

    Sale de `_records()`, que ya está cacheado y viaja en el lote de v339:
    **0 llamadas nuevas** a Sheets aunque se consulte en cada pasada.
    """
    pid = str(pid or "").strip()
    if not pid:
        return False
    hoy = dia or clock.today(grupo)
    for r in _records():
        if str(r.get("ProjectID", "")).strip() != pid:
            continue
        # ⚠️ Se PARSEA la fecha en vez de comparar el texto: `submit` la escribe en
        # ISO, pero una fila vieja o tocada a mano puede traer `20/08/2026` y una
        # comparación de cadenas diría «no hecho» con el Pre-Start delante — el
        # mismo fallo que v323 destapó en las facturas que se caían del P&L.
        if _parse_date(r.get("Date")) == hoy:
            return True
    return False


def hoy_de_obra(pid, grupo: str = "", persona: str = "", usuario: str = "") -> dict:
    """El Pre-Start de HOY de esa obra (el último, si hay varios), leído; o {} si no hay.
    ⚠️ v767 · Codex BCL04: con `persona`/`usuario`, el último en el que CONSTA. Con dos del día, la tarjeta decía «you
    are already on it» y enseñaba la otra, donde no estaba."""
    pid = str(pid or "").strip()
    hoy = clock.today(grupo)
    filas = sorted((r for r in _records() if str(r.get("ProjectID", "")).strip() == pid
                    and _parse_date(r.get("Date")) == hoy), key=_orden)
    if not filas:
        return {}
    if str(persona or "").strip() or str(usuario or "").strip():
        for r in reversed(filas):
            try:
                _a = json.loads(r.get("Attendees", "") or "[]") or []
            except Exception:
                _a = []
            if ya_firmo(_a, persona, usuario):
                return leer(r)
    return leer(filas[-1])


def _norm_nombre(s) -> str:
    """Nombre comparable: sin acentos, sin dobles espacios y sin may/min.

    ⚠️ Los asistentes se TECLEAN, así que comparar en crudo dejaría fuera a
    «José Pérez» frente a «jose perez». Vive aquí y no en `num.py` porque es una
    regla de este dominio, no de números; si algún día hace falta en otro sitio, se
    sube a un módulo común en vez de copiarse (la lección de los cinco `_num`, v323).
    """
    import unicodedata
    _s = unicodedata.normalize("NFKD", str(s or ""))
    _s = "".join(c for c in _s if not unicodedata.combining(c))
    return " ".join(_s.lower().split())


def ya_firmo(asistentes, nombre: str = "", usuario: str = "") -> bool:
    """¿Esta persona ya consta entre `asistentes`? El mismo criterio que `pendiente_de_firma`: el
    login manda, y el nombre solo cuenta entre quienes no lo tienen (v418). v637 · Lo usan los dos
    `firmar`: la pantalla oculta el botón al firmar, pero un doble toque llega antes que eso, y
    añadiría otra fila y otra hoja de anexo al documento de seguridad."""
    _a = [x for x in (asistentes or []) if isinstance(x, dict)]
    quien, quien_u = _norm_nombre(nombre), str(usuario or "").strip().lower()
    if quien_u and any(str(x.get("usuario", "") or "").strip().lower() == quien_u for x in _a):
        return True
    _sin = [x for x in _a if not str(x.get("usuario", "") or "").strip()] if quien_u else _a
    return bool(quien) and any(_norm_nombre(x.get("name")) == quien for x in _sin)


def firma_sin_hoja(asistentes, nombre: str = "", usuario: str = "") -> bool:
    """v770 · CAM-05: ¿esta persona consta, pero su hoja de firma NO llegó al PDF? (falló Drive al firmar tarde). Puede volver a
    firmar para reponerla; hasta v769 se daba por puesta y no había forma de añadirla."""
    quien, quien_u = _norm_nombre(nombre), str(usuario or "").strip().lower()
    for x in asistentes or []:
        if isinstance(x, dict) and x.get("archivado") is False:
            _u = str(x.get("usuario", "") or "").strip().lower()
            if (quien_u and _u == quien_u) or (not _u and quien and _norm_nombre(x.get("name")) == quien):
                return True
    return False


def con_mi_firma(asistentes, nuevo: dict, archivado: bool) -> list:
    """Los asistentes con la firma de `nuevo`: añadida al final o, si ya constaba sin su hoja, la SUYA puesta al día (v770)."""
    out, puesto = [], False
    for x in asistentes or []:
        if not puesto and firma_sin_hoja([x], nuevo.get("name", ""), nuevo.get("usuario", "")):
            x = {k: v for k, v in dict(x, **nuevo).items() if k != "archivado"}
            puesto = True
            if not archivado:
                x["archivado"] = False
        out.append(x)
    if not puesto:
        out.append(dict(nuevo) if archivado else dict(nuevo, archivado=False))
    return out


def pendiente_de_firma(pid, grupo: str = "", persona: str = "", usuario: str = "", dia=None) -> dict:
    """El Pre-Start de HOY de esa obra que a `persona` le falta por firmar, o {}. `dia`: otro día (v717, R3).

    ⚠️ Complementa a `hecho_hoy`, no lo sustituye: aquel responde «¿hay que HACER la
    charla?» (por obra y día) y este «¿tengo que FIRMARLA yo?». Son dos preguntas
    distintas y confundirlas fue el hueco de v374: en cuanto el facilitador emitía el
    Pre-Start, quien fichaba después no recibía ningún aviso y **acababa trabajando en
    esa obra sin constar en el documento de seguridad**.

    Devuelve {} si no hay Pre-Start hoy (entonces manda `hecho_hoy`: hay que hacerlo)
    o si la persona ya está entre los asistentes.
    """
    pid = str(pid or "").strip()
    quien = _norm_nombre(persona)
    # ⚠️ v418: el LOGIN, cuando se conoce, manda sobre el nombre. El nombre puede
    # repetirse (dos «Mei Chen» en el grupo real, v413) y desde que los asistentes se
    # eligen de una lista las dos generan entradas idénticas: sin el login, firmar una
    # apagaría el aviso de la otra. Es opcional a propósito — los asistentes tecleados
    # a mano (un subcontratista) no tienen login y siguen casando por nombre.
    quien_u = str(usuario or "").strip().lower()
    if not pid or not (quien or quien_u):
        return {}
    hoy = dia or clock.today(grupo)
    # ⚠️ v406: se miran TODAS las charlas del día, no la primera. Nada impide dos
    # Pre-Starts de la misma obra el mismo día (dos turnos, dos cuadrillas… o un
    # duplicado), y mirando solo la primera fila pasaba esto: quien firmaba la
    # SEGUNDA seguía viendo «te falta firmar» por la primera, para siempre. Salió al
    # sembrar sin querer un segundo Pre-Start en una obra que ya tenía el suyo.
    candidatos = [r for r in _records()
                  if str(r.get("ProjectID", "")).strip() == pid
                  and _parse_date(r.get("Date")) == hoy]
    if not candidatos:
        return {}
    for r in candidatos:
        d = leer(r)
        # ⚠️ `leer` devuelve los asistentes ya como texto legible; se comparan
        # normalizados. Si el nombre no casa se pedirá firmar otra vez, que es el
        # fallo tolerable: el intolerable es no pedirlo nunca.
        _us = {str(u).strip().lower() for u in d.get("asistentes_usuarios", [])}
        if quien_u and quien_u in _us:
            return {}                      # consta por LOGIN: match exacto
        # ⚠️ Respaldo por NOMBRE, acotado: si quien pregunta tiene login, solo puede
        # casar con asistentes que NO lo tengan (registros anteriores a v418 o invitados
        # tecleados a mano). Comparar contra todos haría que firmar una «Mei Chen»
        # apagase el aviso de la otra, que es el caso que el login viene a resolver.
        _nombres = d.get("asistentes_sin_login", []) if quien_u else d.get("asistentes", [])
        if quien and quien in {_norm_nombre(a) for a in _nombres}:
            return {}                      # firmó ALGUNA de las de hoy: no se insiste
    # ⚠️ Si hay varias y no firmó ninguna, se ofrece la ÚLTIMA: las filas se añaden al
    # final, así que es la charla más reciente — la que con más probabilidad es la suya.
    # No se puede saber cuál le tocaba, así que se dice cuántas hay (`otras`) en vez de
    # elegir en silencio.
    r = candidatos[-1]
    d = leer(r)
    return {"id": str(r.get("ID", "")), "fecha": str(r.get("Date", "")),
            "facilitador": str(r.get("FacilitatedBy", "")),
            "location": str(r.get("Location", "")),
            "drive_id": str(r.get("DriveID", "")),
            "archivo": str(r.get("File", "")),
            "asistentes": d.get("asistentes", []),
            "otras": len(candidatos) - 1,
            # ⚠️ v665 · lo que se RESPONDIÓ, para leerlo antes de firmar (ciclo 1: se firmaba un
            # Pre-Start ajeno viendo solo la cabecera y el lienzo, sin el near miss ni los NO)
            "hora": str(d.get("hora", "") or ""), "checks": d.get("checks", []),
            "near_miss": bool(d.get("near_miss")), "near_miss_desc": str(d.get("near_miss_desc", "") or ""),
            "act_notes": str(d.get("act_notes", "") or ""), "gen_notes": str(d.get("gen_notes", "") or "")}


def texto_rehecho() -> str:
    """Lo que dice de sí mismo un documento rehecho desde la hoja (v779 · CAM-04)."""
    from core.i18n import d
    return d("This document was rebuilt from the record on {f}: the original PDF could not be filed that day. The answers, the "
             "times and the names are the ones recorded; the drawn signatures were only in the original.", f=clock.now().strftime("%d/%m/%Y %H:%M"))


def _lista(txt, vacio):
    try:
        v = json.loads(txt or "")
        return v if isinstance(v, type(vacio)) else vacio
    except Exception:
        return vacio


def firmas_de_hoja(asist) -> list:
    """Los que constan en la hoja, para un documento rehecho: quien dibujó su firma lleva «signed», no un hueco."""
    from core.i18n import d
    return [{"name": str(a.get("name", "")), "usuario": str(a.get("usuario", "")), "hora": str(a.get("hora", "") or ""),
             "initial": " · ".join(x for x in (str(a.get("initial", "") or ""), d("signed") if a.get("firmado") else "") if x)}
            for a in asist or [] if isinstance(a, dict)]


def _pdf_de_la_fila(fila, grupo) -> bytes:
    """El documento de un Pre-Start desde su fila (v779 · CAM-04)."""
    from core import prestart_pdf, projects
    pid = str(fila.get("ProjectID", ""))
    return prestart_pdf.generate_prestart_pdf({
        "id": str(fila.get("ID", "")), "grupo": str(fila.get("Group", "") or grupo), "proyecto_id": pid,
        "proyecto_nombre": str((projects.get_project(pid) or {}).get("Name", "") or pid),
        "fecha": _parse_date(fila.get("Date")) or str(fila.get("Date", "")), "hora": str(fila.get("Time", "")),
        "location": str(fila.get("Location", "")), "facilitador": str(fila.get("FacilitatedBy", "")),
        "activities_notes": str(fila.get("ActivityNotes", "")), "near_miss": str(fila.get("NearMiss", "")),
        "near_miss_desc": str(fila.get("NearMissDesc", "")), "s1": _lista(fila.get("S1JSON"), {}), "s3": _lista(fila.get("S3JSON"), {}),
        "general_notes": str(fila.get("GeneralNotes", "")), "attendees": firmas_de_hoja(_lista(fila.get("Attendees"), [])),
        "rehecho": texto_rehecho()})


def archivar_fila(w, cabeceras, doc_id, tipo, usuario, rehacer, pdf=None) -> dict:
    """Archiva el PDF de un registro de seguridad que se quedó SIN archivar, y lo apunta en su fila. `{ok, error, drive_id, sin_files, rehecho}`.
    `pdf` = el original, si todavía se tiene (la sesión de quien lo hizo); sin él, `rehacer(fila)` lo hace con los datos de la hoja.

    ⚠️ v779 · CAM-04: con Drive caído a las 7:00 el Pre-Start quedaba registrado y su documento no existía en ningún sitio, para
    siempre: no había forma de volver a archivarlo, y el expediente lo contaba («3 pre-starts on file»). Lo usa también el false car."""
    from core import drive_store, hojas, projects
    res = {"ok": False, "error": "", "drive_id": "", "sin_files": False, "rehecho": pdf is None}
    try:
        if not drive_store.is_available():
            res["error"] = t("Drive is not connected right now: try again later.")
            return res
        with hojas.turno(w, ("firma", str(doc_id))):
            fila = next((r for r in columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
                         if str(r.get("ID", "")).strip() == str(doc_id)), None)
            if fila is None:
                res["error"] = t("That record was not found.")
                return res
            if str(fila.get("DriveID", "") or "").strip():
                return dict(res, ok=True, drive_id=str(fila["DriveID"]), rehecho=False)
            pid = str(fila.get("ProjectID", ""))
            fname = str(fila.get("File", "")) or f"{doc_id}.pdf"
            did = drive_store.upload(pid, fname, pdf or rehacer(fila), "application/pdf")
            _ok, _m = projects.add_document(pid, fname, tipo, did, usuario)
            if not _ok:
                logger.warning("prestart.archivar_fila: %s está en Drive pero no en Files: %s", did, _m)
            with hojas.cerrojo(w):
                idx = next(i for i, r in enumerate(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])))
                           if str(r.get("ID", "")).strip() == str(doc_id))
                w.batch_update([{"range": f"{_col_letter(cabeceras.index('DriveID') + 1)}{idx + 2}", "values": [[did]]}],
                               value_input_option="RAW")
        return dict(res, ok=True, drive_id=did, sin_files=not _ok)
    except Exception as e:                                        # noqa: BLE001
        logger.warning("prestart.archivar_fila(%s): %s", doc_id, e)
        res["error"] = t("The PDF could not be filed: try again in a moment.")
        return res


def archivar(ps_id, grupo, usuario="", pdf=None) -> dict:
    """«File it again»: ver `archivar_fila`."""
    w = _ws()
    if w is None:
        return {"ok": False, "error": t("Could not open the pre-starts sheet."), "drive_id": "", "sin_files": False, "rehecho": False}
    r = archivar_fila(w, HEADERS, ps_id, "prestart", usuario, lambda fila: _pdf_de_la_fila(fila, grupo), pdf)
    _invalidate()
    return r


def firmar(ps_id: str, grupo: str, nombre: str, iniciales: str = "",
           firma_png=None, usuario: str = "") -> dict:
    """Añade la firma de quien llegó después AL Pre-Start ya emitido (v403).

    Devuelve {ok, error, pdf, drive_id, archivado}. El PDF resultante es el original **más
    una hoja de anexo**: ver `prestart_pdf.generate_anexo_firmas_pdf` para por qué no se
    regenera el documento entero. ⚠️ v623 · `archivado`: la firma consta en la hoja aunque el PDF
    no se haya podido rehacer, y la pantalla decía «añadida como anexo» en los dos casos.
    """
    res = {"ok": False, "error": "", "pdf": None, "drive_id": "", "archivado": False}
    ps_id = str(ps_id or "").strip()
    if not ps_id or not str(nombre or "").strip():
        res["error"] = t("The Pre-Start or the signer name is missing.")
        return res

    w = _ws()
    if w is None:
        res["error"] = t("Could not open the pre-starts sheet.")
        return res
    # ⚠️ FRESCO, no de la caché: esto decide en qué FILA se escribe (regla v323).
    # ⚠️ v770 · CAM-10: el turno es de ESTE documento (`hojas.turno`), no el cerrojo de la hoja: bajar y subir el PDF tarda, y
    # con la hoja cogida nadie de la empresa podía firmar. El cerrojo, solo para releer la fila y escribirla (abajo).
    from core import hojas
    with hojas.turno(w, ("firma", ps_id)):
        filas = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        idx = next((i for i, r in enumerate(filas) if str(r.get("ID", "")).strip() == ps_id), -1)
        if idx < 0:
            res["error"] = f"{t('Pre-Start not found')}: {ps_id}."
            return res
        fila = filas[idx]
        hora = clock.now(grupo).strftime("%H:%M")
        # v637 · Ya consta: es un sí, sin otra fila ni otro anexo (un doble toque).
        try:
            _ya = json.loads(fila.get("Attendees", "") or "[]")
        except Exception:
            _ya = []
        if ya_firmo(_ya, nombre, usuario) and not firma_sin_hoja(_ya, nombre, usuario):
            res.update(ok=True, archivado=True, drive_id=str(fila.get("DriveID", "") or ""))
            return res

        # 1) el anexo, y el PDF final = original + anexo (pypdf, ya es dependencia)
        nuevo_pdf, drive_id = None, str(fila.get("DriveID", "") or "")
        try:
            from core import drive_store
            from core import prestart_pdf
            anexo = prestart_pdf.generate_anexo_firmas_pdf({
                "marca": grupo, "ps_id": ps_id, "fecha": str(fila.get("Date", "")),
                "proyecto": str(fila.get("ProjectID", "")),
                "location": str(fila.get("Location", "")),
                "firmas": [{"name": nombre, "usuario": usuario, "initial": iniciales,
                            "sig": firma_png, "hora": hora}]})
            if drive_store.is_available():
                # ⚠️ v779 · CAM-04: sin original archivado, el documento se rehace con los datos de la fila y la hoja de firma va detrás.
                # Se subía la hoja SOLA, con el nombre del original, y se decía «added as an annex, without touching the original»
                from pypdf import PdfReader, PdfWriter
                orig = drive_store.download(drive_id) if drive_id else _pdf_de_la_fila(fila, grupo)
                res["rehecho"] = not drive_id
                wr = PdfWriter()
                for p in PdfReader(io.BytesIO(orig)).pages:
                    wr.add_page(p)
                for p in PdfReader(io.BytesIO(anexo)).pages:
                    wr.add_page(p)
                out = io.BytesIO()
                wr.write(out)
                nuevo_pdf = out.getvalue()
            else:
                nuevo_pdf = anexo          # sin Drive, al menos queda el anexo suelto
        except Exception as e:                                        # noqa: BLE001
            logger.warning("prestart.firmar: no se pudo componer el PDF: %s", e)
        res["pdf"] = nuevo_pdf

        # 2) subir el PDF nuevo ANTES de tocar la fila, y borrar el viejo DESPUÉS
        #    ⚠️ El orden importa (lección de v343): si se borrara primero y algo fallara,
        #    el Pre-Start se quedaría sin documento. Así, en el peor caso hay un archivo
        #    de más — visible y recuperable — en vez de uno de menos.
        nuevo_id = ""
        _reg = True                     # v742 · ¿el PDF nuevo tiene su línea en Files?
        try:
            from core import drive_store
            from core import projects
            pid = str(fila.get("ProjectID", ""))
            fname = str(fila.get("File", "")) or f"{ps_id}.pdf"
            if nuevo_pdf and pid and drive_store.is_available():
                nuevo_id = drive_store.upload(pid, fname, nuevo_pdf, "application/pdf")
                _reg, _md = projects.add_document(pid, fname, "prestart", nuevo_id, usuario or nombre)
                if not _reg:
                    logger.warning("prestart.firmar: el PDF nuevo %s no entró en Files: %s", nuevo_id, _md)
        except Exception as e:                                        # noqa: BLE001
            logger.warning("prestart.firmar: no se pudo archivar el PDF: %s", e)

        # 3) la fila: el asistente se AÑADE a los que ya estaban
        _nuevo = {"name": str(nombre), "initial": str(iniciales or ""),
                  "firmado": bool(firma_png), "hora": hora, "tarde": True}
        # ⚠️ v623 · Con su LOGIN, como quien firma en la charla (v418). Sin él, `pendiente_de_firma`
        # casa por nombre: con dos «Mei Chen», que firme una apaga el aviso de la otra.
        if str(usuario or "").strip():
            _nuevo["usuario"] = str(usuario).strip()
        try:
            with hojas.cerrojo(w):        # v768 · D3: la lectura que encuentra la fila y la escritura, juntas
                filas = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
                idx = next(i for i, r in enumerate(filas) if str(r.get("ID", "")).strip() == ps_id)
                try:
                    asist = json.loads(filas[idx].get("Attendees", "") or "[]")
                except Exception:
                    asist = []
                asist = con_mi_firma(asist, _nuevo, bool(nuevo_id))
                # ⚠️ v770 · CAM-05: las DOS celdas en una escritura. Con la firma puesta y el PDF sin apuntar, el reintento
                # contestaba «added as an annex» y la fila seguía en el PDF sin ella.
                w.batch_update([{"range": f"{_col_letter(HEADERS.index(k) + 1)}{idx + 2}", "values": [[v]]} for k, v in
                                [("Attendees", json.dumps(asist, ensure_ascii=False))]
                                + ([("DriveID", nuevo_id)] if nuevo_id else [])], value_input_option="RAW")
            _invalidate()
        except Exception as e:                                        # noqa: BLE001
            res["error"] = f"{t('Could not save the signature')}: {e}"
            return res

    # 4) ya con la fila apuntando al nuevo, el viejo sobra (best-effort)
    # ⚠️ v742 · solo si el nuevo ENTRÓ en Files (si no, Files se quedaba sin ninguno: el viejo se queda), y el archivo
    # viejo solo se borra si su línea se fue (si no, Files enseñaría uno que ya no se puede abrir).
    if nuevo_id and drive_id and nuevo_id != drive_id and _reg:
        try:
            # ⚠️ v623 · También su línea en Documents: se borraba el archivo y la línea se quedaba,
            # y en «Files» de la obra salía un documento que ya no se podía abrir.
            from core import drive_store
            from core import projects
            _okr, _mr = projects.delete_document_record(str(fila.get("ProjectID", "")), drive_id)
            if _okr:
                drive_store.delete(drive_id)
            else:
                logger.warning("prestart.firmar: el PDF anterior %s se queda (su línea no se borró: %s)", drive_id, _mr)
        except Exception as e:                                    # noqa: BLE001
            logger.warning("prestart.firmar: no se pudo borrar el PDF anterior: %s", e)

    res["ok"] = True
    res["drive_id"] = nuevo_id or drive_id
    res["archivado"] = bool(nuevo_id)
    res["sin_files"] = bool(nuevo_id) and not _reg
    return res


def _msg_checks(no_ok) -> str:
    return f"Pre-Start with {len(no_ok)} control(s) marked NO: " + " · ".join(no_ok)


def alarmas_que_faltan(filas, alarmas, ahora) -> list:
    """v770 · CAM-01: `[(fila, mensaje)]` de los Pre-Start con un near miss o un control en NO cuya alarma NO se abrió (la app se
    reinició entre la fila y la alarma). Los de hace menos de 2 minutos no: se pueden estar guardando ahora mismo."""
    out = []
    _con = alarmas_de_near_miss([r for r in filas if str(r.get("NearMiss", "")).upper() == "YES"], alarmas)
    for r in filas:
        _c = _parse_momento(r.get("Created"))
        if _c is None or (ahora - _c).total_seconds() < 120:
            continue
        if str(r.get("NearMiss", "")).upper() == "YES" and str(r.get("ID", "")) not in _con:
            _d = str(r.get("NearMissDesc", "") or "").strip()
            out.append((r, MSG_NEAR_MISS + (f": {_d}" if _d else "")))
        _no = [c["label"] for c in leer(r)["checks"] if c["estado"] == "NO"]
        if _no and not any(_llano(a.get("Message")).startswith(_llano(_msg_checks(_no)))
                           and str(a.get("Date", ""))[:16] >= str(r.get("Created", ""))[:16] for a in alarmas):
            out.append((r, _msg_checks(_no)))
    return out


def _parse_momento(v):
    from datetime import datetime
    try:
        return datetime.strptime(str(v or "")[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def reponer_alarmas(pid, grupo, nombre_obra="") -> int:
    """Abre las que falten de las charlas de HOY de esa obra (`alarmas_que_faltan`). Lo llama la tarjeta de «ya hecho»."""
    from core import alerts
    hoy = clock.today(grupo)
    filas = [r for r in _records() if str(r.get("ProjectID", "")).strip() == str(pid) and _parse_date(r.get("Date")) == hoy]
    n = 0
    for r, msg in alarmas_que_faltan(filas, alerts.list_alerts(pid), clock.now()):
        n += bool(alerts.report_problem(pid, grupo, msg, str(r.get("CreatedBy", "")), nombre_obra)[0])
    return n


def quitar_archivo(pid, drive_id) -> None:
    """v770 · CAM-11: el PDF recién subido cuya fila no se pudo escribir se quita de Files y de Drive (best-effort)."""
    if not drive_id:
        return
    try:
        from core import drive_store, projects
        if projects.delete_document_record(pid, drive_id)[0]:
            drive_store.delete(drive_id)
    except Exception as e:
        logger.warning("prestart.quitar_archivo %s: %s", drive_id, e)


def _next_id(recs) -> str:
    mx = 0
    for r in recs:
        i = str(r.get("ID", ""))
        if i.startswith("PS-"):
            try:
                mx = max(mx, int(i.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v581 · saltando los IDs que otra hoja aún referencia (la auditoría incluida),
    # igual que los otros generadores desde v427: borrar la fila del ID más alto lo
    # liberaba y el alta siguiente heredaba el historial ajeno.
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("PS-", mx, propia=SHEET)


def _asistentes_para_hoja(attendees) -> list:
    """Los asistentes SIN la firma, para guardar en la hoja (v383).

    ⚠️ Decisión del usuario: la firma dibujada va **solo al PDF**, que es el
    documento que vale y ya se archiva en Drive. Aquí se quita a propósito por dos
    razones, y las dos rompen de verdad:
      · `json.dumps` no serializa `bytes` → el registro entero fallaría;
      · una celda de Sheets admite 50.000 caracteres y seis firmas en base64
        rondan los 40.000: se quedaría sin margen y empezaría a fallar en silencio.
    """
    out = []
    for a in (attendees or []):
        fila = {"name": str(a.get("name", "")),
                "initial": str(a.get("initial", "")),
                # rastro de QUE firmó, sin la imagen
                "firmado": bool(a.get("sig"))}
        # ⚠️ v418: el LOGIN del asistente, cuando se eligió de la lista de la cuadrilla.
        # Los asistentes se casaban solo por NOMBRE, y el nombre puede repetirse (en el
        # grupo real hay dos «Mei Chen», v413): con la lista de la cuadrilla las dos
        # producen entradas idénticas y `pendiente_de_firma` no podría distinguir quién
        # firmó. Con el usuario, el match es exacto. Se omite si el asistente se tecleó
        # a mano (un subcontratista no tiene login) → ahí sigue mandando el nombre.
        if str(a.get("usuario", "") or "").strip():
            fila["usuario"] = str(a["usuario"]).strip()
        out.append(fila)
    return out


def filename_for(data) -> str:
    """`ddmmyyyy AB CD EF.pdf` — fecha + iniciales de los asistentes."""
    f = data.get("fecha")
    ddmmyyyy = f.strftime("%d%m%Y") if hasattr(f, "strftime") else clock.now().strftime("%d%m%Y")
    inis = [str(a.get("initial", "")).strip().upper() for a in data.get("attendees", [])
            if str(a.get("initial", "")).strip()]
    tail = (" " + " ".join(inis)) if inis else ""
    return f"{ddmmyyyy}{tail}.pdf"


def submit(data: dict) -> dict:
    """Genera el PDF, lo archiva en Drive + hoja y abre alarma si hay near miss
    o algún check en NO (v373).
    Devuelve {ok, id, pdf, filename, drive_id, alarma, alarma_checks, checks_no, error}."""
    res = {"ok": False, "id": "", "pdf": None, "filename": "", "drive_id": "",
           "alarma": False, "alarma_checks": False, "checks_no": [], "error": "",
           "ya_hay": ""}

    # 0) ⚠️ v407 · ¿ya hay charla hoy en esta obra?
    # Hasta v406 nada lo impedía y era fácil emitir dos documentos para una sola
    # charla — me pasó a mí sembrando datos, y el segundo además dejaba a los del
    # primero sin poder «firmar» (v406). Se BLOQUEA, pero con salida explícita
    # (`forzar`): hay un caso legítimo —otro turno, otra cuadrilla— y negarse en
    # redondo dejaría SIN REGISTRAR una charla que ocurrió, que es peor que el
    # duplicado. Mismo patrón que el aviso de proyectos duplicados de v126.
    _pid0 = str(data.get("proyecto_id", "")).strip()
    _g0 = str(data.get("grupo", "")).strip()
    _hoy = clock.today(_g0)
    _f0 = data.get("fecha")
    _dia = _f0 if hasattr(_f0, "year") else _hoy
    # ⚠️ v623 · Un near miss sin descripción abría una alarma que no decía nada. En el motor, no
    # solo en la pantalla: es la alarma de seguridad.
    if str(data.get("near_miss", "")).upper() == "YES" and not str(data.get("near_miss_desc", "")).strip():
        res["error"] = t("Describe the near miss or hazard: it opens a project alert.")
        return res
    # ⚠️ v623 · El campo registra la charla de HOY (decisión del usuario): la fecha se podía cambiar
    # a un día pasado o futuro, y un registro de seguridad atrasado es lo que no debe existir.
    if not data.get("gestor", True) and _dia != _hoy:
        res["error"] = t("The Pre-Start can only be recorded for today.")
        return res
    def _ya_hay(_ya):
        # el aviso de «ya hay charla» (v407); ⚠️ v768: también con la hoja FRESCA, abajo
        _ids = ", ".join(str(r.get("ID", "")) for r in _ya)
        res["ya_hay"] = _ids
        res["error"] = (
            # v728 · el Pre-Start es de una obra o de un trabajo (Cages, Scaffolding…): cada uno con su nombre
            (t("This job already has today's Pre-Start") if _pid0.startswith("JOB-")
             else t("This project already has today's Pre-Start")) + f" ({_ids}), "
            + t("recorded by") + f" {_ya[-1].get('FacilitatedBy') or '—'}. "
            + t("If you are only missing from the list, sign it instead of "
                "creating another one. If there really was a SECOND briefing "
                "(another shift or crew), tick the box and it is recorded "
                "anyway."))
        return res

    if _pid0 and not data.get("forzar"):
        # v623 · El día del documento, no «hoy»: con otra fecha, la oficina se saltaba el aviso
        _ya = [r for r in _records()
               if str(r.get("ProjectID", "")).strip() == _pid0
               and _parse_date(r.get("Date")) == _dia]
        if _ya:
            return _ya_hay(_ya)

    # 0b) ⚠️ v623 · La hoja y el número ANTES del PDF: el PDF lleva su número (el anexo de firmas ya
    # lo citaba), y si la hoja no abre no queda un archivo en Drive sin registro.
    w = _ws()
    if w is None:
        res["error"] = t("Could not open the pre-starts sheet.")
        return res
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05): la obra y el día quedan APARTADOS mientras se guarda (`hojas.en_curso`: el PDF sube a
    # Drive antes de la fila), y lo de arriba se mira otra vez con la hoja FRESCA: un doble envío, o dos personas a la vez,
    # sacaban dos Pre-Start del mismo día (arriba se mira la caché, y la fila del primero aún no estaba).
    with hojas.en_curso(w, ("prestart", _pid0, str(_dia)) if _pid0 else ("prestart", id(res))) as _libre:
        if not _libre:
            res["error"] = t("This Pre-Start is being recorded right now (it was just sent): wait a moment and look "
                             "at the list.")
            return res
        try:
            _fr = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
            aid = _next_id(_fr)
        except Exception as e:
            res["error"] = f"{t('Could not record the pre-start')}: {e}"
            return res
        if _pid0 and not data.get("forzar"):
            _ya = [r for r in _fr if str(r.get("ProjectID", "")).strip() == _pid0
                   and _parse_date(r.get("Date")) == _dia]
            if _ya:
                return _ya_hay(_ya)
        data = {**data, "id": aid}

        # 1) PDF
        try:
            from core import prestart_pdf
            pdf = prestart_pdf.generate_prestart_pdf(data)
        except Exception as e:
            res["error"] = f"{t('Could not generate the PDF')}: {e}"
            return res
        fname = filename_for(data)
        # v694 · H9 del ciclo 6: otra charla el mismo día con la misma gente daba el MISMO nombre en Files
        try:
            from core import projects as _Pn
            fname = _Pn.nombre_libre(str(data.get("proyecto_id", "")), fname)
        except Exception as e:
            logger.warning("prestart: no se pudo comprobar el nombre: %s", e)
        res["pdf"] = pdf
        res["filename"] = fname

        pid   = str(data.get("proyecto_id", ""))
        grupo = str(data.get("grupo", ""))
        creado_por = str(data.get("creado_por", ""))

        # 2) Archivar en Drive + documento del proyecto (best-effort)
        drive_id = ""
        try:
            from core import drive_store
            from core import projects
            if pid and drive_store.is_available():
                drive_id = drive_store.upload(pid, fname, pdf, "application/pdf")
                # v742 · en Drive y en la fila, pero sin su línea en Files: se dice (`sin_files`), no se calla
                _okd, _md = projects.add_document(pid, fname, "prestart", drive_id, creado_por)
                if not _okd:
                    logger.warning("prestart: %s está en Drive pero no en Files: %s", drive_id, _md)
                    res["sin_files"] = True
        except Exception as e:
            logger.warning("prestart: archivado en Drive falló: %s", e)
        res["drive_id"] = drive_id

        # 3) Registro en la hoja
        try:
            f = data.get("fecha")
            fecha_s = f.strftime("%Y-%m-%d") if hasattr(f, "strftime") else str(f)
            w.append_row([
                aid, pid, grupo, fecha_s, str(data.get("hora", "")),
                str(data.get("location", "")), str(data.get("facilitador", "")),
                str(data.get("activities_notes", "")),
                str(data.get("near_miss", "NO")), str(data.get("near_miss_desc", "")),
                json.dumps(data.get("s1", {}), ensure_ascii=False),
                json.dumps(data.get("s3", {}), ensure_ascii=False),
                str(data.get("general_notes", "")),
                json.dumps(_asistentes_para_hoja(data.get("attendees")), ensure_ascii=False),
                fname, drive_id, creado_por, clock.now().strftime("%Y-%m-%d %H:%M"),
            ], value_input_option="RAW")
        except Exception as e:
            quitar_archivo(pid, drive_id)       # v770 · CAM-11: el PDF subido llevaba un número que no va a existir
            _invalidate()
            res.update(drive_id="", error=f"{t('Could not record the pre-start')}: {e}")
            return res
        _invalidate()
        res["ok"] = True
        res["id"] = aid

    # 4) Alarma si hay near miss / hazard
    if str(data.get("near_miss", "")).upper() == "YES":
        try:
            from core import alerts
            msg = MSG_NEAR_MISS               # v733 · la MISMA constante con la que `alarmas_de_near_miss` la encuentra
            if data.get("near_miss_desc"):
                msg += f": {data['near_miss_desc']}"
            ok, _ = alerts.report_problem(pid, grupo, msg, creado_por,
                                          data.get("proyecto_nombre", ""))
            res["alarma"] = bool(ok)
        except Exception as e:
            logger.warning("prestart: no se pudo crear la alarma: %s", e)

    # 5) Alarma si algún check quedó en NO (v373, decisión del usuario)
    #
    # Hasta v372 SOLO el near miss abría alarma: un check en NO se veía con su
    # semáforo rojo en la ficha del pre-start y no salía de ahí — un control de
    # seguridad sin cumplir que solo conocía quien abriera ese registro. Es un
    # riesgo de obra, y el mecanismo para escalarlo ya existía desde v88.
    #
    # ⚠️ UNA alarma con todos los checks, no una por check: `report_problem`
    #    escribe Y notifica por Telegram/email, así que N checks serían N avisos
    #    por un solo formulario. Y va SEPARADA de la del near miss porque son dos
    #    cosas distintas: un near miss es un suceso, un check en NO es un control
    #    que falta poner — se resuelven por separado.
    # ⚠️ Solo cuenta "NO": el "N/A" de la sección 3 es una respuesta legítima
    #    (no aplica), y un check sin responder no puede llegar (la UI no deja
    #    generar el pre-start hasta que están todos, v158).
    checks = {**(data.get("s1") or {}), **(data.get("s3") or {})}
    no_ok = [_LABELS.get(k, k) for k, v in checks.items()
             if str(v).strip().upper() == "NO"]
    res["checks_no"] = no_ok
    if no_ok:
        try:
            from core import alerts
            msg = _msg_checks(no_ok)
            ok, _ = alerts.report_problem(pid, grupo, msg, creado_por,
                                          data.get("proyecto_nombre", ""))
            res["alarma_checks"] = bool(ok)
        except Exception as e:
            logger.warning("prestart: no se pudo crear la alarma de checks: %s", e)

    return res
