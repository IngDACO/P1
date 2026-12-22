# -*- coding: utf-8 -*-
"""La lista de pendientes de una obra (v615): el campo apunta tareas y las marca como hechas.

Decisión del usuario (28/10/2026): «una herramienta que le permite al usuario de campo crear una
lista de tareas pendientes en el proyecto. Es una sencilla lista de check en donde puede ir
agregando tareas y también ir marcando como hechas algunas de estas». Y, preguntado:
  1. UNA lista por obra, compartida por toda la cuadrilla (cada tarea dice quién la apuntó);
  2. la marca y desmarca cualquiera de la obra; la BORRA solo quien la escribió (o la oficina);
  3. la oficina también añade (le sirve para dejarle encargos a la cuadrilla);
  4. nada más por ahora: ni fechas, ni asignar a alguien, ni prioridad.

## Para quién y para cuándo (v747)
D1 de la validación de los informes de Codex del 13/12 (R02–R05), con el «dale» del usuario: al apuntar, dos campos
OPCIONALES, «For» (Everyone, por defecto; Office; o una persona de la cuadrilla de la obra) y «By» (una fecha). Una
tarea sin ellos sigue siendo de todos, como antes. La marca cualquiera de la obra, y no avisa a nadie (como siempre):
la de la oficina sale en «Needs you today» del Home, y la de una persona, en su obra de «My projects».

## ⚠️ No acredita nada
Es una lista, no el avance: marcar una tarea no toca ninguna actividad ni el % de la obra. El
avance sigue siendo lo que el campo marca en «Progress» (v514) o confirma de su parte (v523).

## ⚠️ Borrar OCULTA, no elimina
`Active=NO` con quién y cuándo: una tarea que alguien apuntó no desaparece del libro porque otro
la quite de la vista. Solo `borrar_de_obra` (al borrar la OBRA, como los partes) quita filas.

## Comentarios (v635)
Decisión del usuario: cualquiera que vea la lista comenta (también en las hechas); borra su autor o
la oficina, sin editar; y no avisan a nadie: se ve el número en la tarea, como marcar tampoco avisa.
⚠️ En su PROPIA hoja, no en una celda de la tarea: dos personas comentando a la vez se pisarían, y
`append_row` no pisa nada. Comentar tampoco acredita nada.
"""
import logging
import re

import streamlit as st

from core import clock, columnas, timeclock
from core.i18n import t
from core.num import num as _num

logger = logging.getLogger(__name__)

SHEET = "Tasks"
# ⚠️ Regla v363: columnas NUEVAS siempre al FINAL.
HEADERS = ["ID", "Group", "ProjectID", "Text", "CreatedBy", "Created",
           "Done", "DoneBy", "DoneAt", "Active", "DeletedBy", "DeletedAt",
           # v747 · D1: para quién (vacío = todos; `OFICINA`; o un login) y para cuándo (ISO), los dos opcionales
           "AssignedTo", "Due"]
_COL = {h: i + 1 for i, h in enumerate(HEADERS)}
HECHA = "YES"
OFICINA = "#office"    # v747 · «For Office» en `AssignedTo` (un login no lleva «#»)
MAX_TEXTO = 200        # una tarea es una línea («Pick up the landing door keys»), no un parte
# v635 · Los comentarios de las tareas, en su hoja (ver el módulo)
SHEET_COM = "TaskComments"
HEADERS_COM = ["ID", "Group", "ProjectID", "TaskID", "Text", "CreatedBy", "Created",
               "Active", "DeletedBy", "DeletedAt"]
_COL_COM = {h: i + 1 for i, h in enumerate(HEADERS_COM)}
MAX_COMENTARIO = 500


def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378): va en la CLAVE de caché."""
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza


def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws():
    """⚠️ `get_sheet` CREA la hoja si falta: solo lo usan las escrituras."""
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("tareas: no se pudo abrir %s: %s", SHEET, e)
        return None


def _ws_com():
    """⚠️ Como `_ws`: `get_sheet` CREA la hoja si falta, y solo lo usan las escrituras."""
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET_COM, tuple(HEADERS_COM))
    except Exception as e:
        logger.warning("tareas: no se pudo abrir %s: %s", SHEET_COM, e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _comentarios_cached(libro: str) -> list:
    """⚠️ SIN cabeceras, y por eso va en `hojas.HOJAS_LECTURA` (ver `_records_cached`)."""
    from core import hojas
    return hojas.registros(SHEET_COM) or []


def _registros_com():
    return _comentarios_cached(_libro_de(SHEET_COM))


def _invalidate_com():
    from core import hojas
    hojas.invalidar(SHEET_COM)
    try:
        _comentarios_cached.clear()
    except Exception as e:
        logger.warning("tareas._invalidate_com: %s", e)


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: con ellas cae a `get_sheet`, que CREA la hoja — un lector que
    escribe (regla v145). La crea la primera tarea que se apunte. Y por eso la hoja va en
    `hojas.HOJAS_LECTURA`: fuera del lote se leería VACÍA para siempre (v461/v507/v514/v610)."""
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
        logger.warning("tareas._invalidate: %s", e)


def normaliza(s) -> str:
    """Para comparar dos tareas: sin mayúsculas ni espacios de más."""
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def hecha(r) -> bool:
    return str((r or {}).get("Done", "")).strip().upper() == HECHA


def _activa(r) -> bool:
    return str((r or {}).get("Active", "")).strip().upper() != "NO"


# ── v747 · D1: para quién y para cuándo ──
def para_de(r) -> str:
    """Para quién es: '' (todos), `OFICINA` o el login de una persona."""
    return str((r or {}).get("AssignedTo", "") or "").strip()


def vence_de(r):
    """La fecha «By» de la tarea (`date`), o None."""
    from core.num import parse_date
    return parse_date((r or {}).get("Due", ""))


def dias_tarde(r, hoy) -> int:
    """Días que lleva pasada su fecha una PENDIENTE (0 si no tiene, si aún no ha llegado o si está hecha)."""
    d = vence_de(r)
    return (hoy - d).days if (d and not hecha(r) and d < hoy) else 0


def es_mia(r, usuario, gestor=False) -> bool:
    """«Mine»: la que es PARA esta persona; para la oficina (`gestor`), también la de «For Office». Una de todos no."""
    p = para_de(r)
    return bool(p) and (p == str(usuario or "") or (bool(gestor) and p == OFICINA))


def cuadrilla(prj) -> list:
    """Los logins de la cuadrilla de la obra (`FieldAssigned`): a quién se le puede dejar una tarea."""
    return [x.strip() for x in str((prj or {}).get("FieldAssigned", "")).split(";") if x.strip()]


def _por_fecha(r):
    """La que vence antes, primero; sin fecha, al final; y entre iguales, la más antigua."""
    d = vence_de(r)
    return (d is None, d.isoformat() if d else "", str(r.get("Created", "")), str(r.get("ID", "")))


# ═════════════════════════════════════════════════════════════════
# Lecturas
# ═════════════════════════════════════════════════════════════════
def de_obra(pid) -> list:
    """Las tareas VIVAS de una obra (las borradas no), sin ordenar."""
    return [r for r in _records()
            if str(r.get("ProjectID", "")) == str(pid) and _activa(r)
            and str(r.get("Text", "")).strip()]


def pendientes(pid) -> list:
    """Las pendientes, la ÚLTIMA apuntada primero: queda justo debajo de la caja donde se
    escribió, y quien la acaba de añadir la ve sin bajar (con una lista larga, al final no)."""
    return sorted([r for r in de_obra(pid) if not hecha(r)],
                  key=lambda r: (str(r.get("Created", "")), str(r.get("ID", ""))), reverse=True)


def hechas(pid) -> list:
    """Las hechas, la ÚLTIMA marcada primero."""
    return sorted([r for r in de_obra(pid) if hecha(r)],
                  key=lambda r: (str(r.get("DoneAt", "")), str(r.get("ID", ""))), reverse=True)


def para_oficina(grupo) -> list:
    """v747 · D1 · Las PENDIENTES «For Office» de todas las obras de la empresa (las pide el Home), la que vence antes
    primero."""
    return sorted([r for r in _records()
                   if str(r.get("Group", "")) == str(grupo) and _activa(r) and not hecha(r)
                   and str(r.get("Text", "")).strip() and para_de(r) == OFICINA], key=_por_fecha)


def para_persona(pid, usuario) -> list:
    """v747 · D1 · Las PENDIENTES de una obra que son para esta persona (su obra de «My projects» las cuenta)."""
    return sorted([r for r in pendientes(pid) if para_de(r) and para_de(r) == str(usuario or "")], key=_por_fecha)


def comentarios(pid) -> dict:
    """v635 · {tarea: [sus comentarios vivos]} de una obra, el más ANTIGUO primero: se lee como una
    conversación."""
    out = {}
    for c in _registros_com():
        if (str(c.get("ProjectID", "")) == str(pid) and _activa(c)
                and str(c.get("Text", "")).strip()):
            out.setdefault(str(c.get("TaskID", "")), []).append(c)
    for lista in out.values():
        lista.sort(key=lambda c: (str(c.get("Created", "")), str(c.get("ID", ""))))
    return out


# ═════════════════════════════════════════════════════════════════
# Escrituras — ⚠️ todas leen FRESCO para decidir dónde escribir (v323)
# ═════════════════════════════════════════════════════════════════
def _next_id(recs) -> str:
    n = 0
    for r in recs:
        _v = str(r.get("ID", ""))
        if _v.startswith("TSK-"):
            n = max(n, int(_num(_v[4:]) or 0))
    from core import hojas
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    return hojas.siguiente_id_libre("TSK-", n, propia=SHEET)


def _frescos(w) -> list:
    return columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))


def crear(pid, grupo, texto, autor, para="", vence="") -> tuple:
    """Apunta una tarea. `(ok, id_o_mensaje)`. v747 · `para` ('' todos, `OFICINA` o un login de la cuadrilla de la
    obra) y `vence` (una fecha: hoy o después), los dos opcionales.

    ⚠️ Una tarea igual que otra PENDIENTE de la misma obra no se repite: dos personas apuntando
    lo mismo, o un doble toque en el móvil, la duplicarían (lo que pasó con el alta de Inventory
    en v599). Si ya está hecha, sí se puede volver a apuntar: es otra vez trabajo."""
    _txt = re.sub(r"\s+", " ", str(texto or "")).strip()
    if not _txt:
        return False, t("Write the task first.")
    if len(_txt) > MAX_TEXTO:
        return False, t("That is too long for a task ({n} of {max} characters). Keep it to one line.",
                        n=len(_txt), max=MAX_TEXTO)
    if not str(pid or "").strip():
        return False, t("The task has to belong to a project.")
    # v747 · D1 · Para quién y para cuándo, mirados ANTES de abrir la hoja (trampa 59)
    _para = str(para or "").strip()
    if _para and _para != OFICINA:
        from core import projects as P
        try:
            _crew = cuadrilla(P.get_project(pid))
        except Exception as e:
            logger.warning("tareas.crear(%s): la cuadrilla: %s", pid, e)
            return False, timeclock.motivo_sin_hoja()
        if _para not in _crew:
            return False, t("That person is not on this project's crew.")
    _vence = ""
    if vence:
        from core.num import parse_date
        _d = parse_date(vence)
        if _d is None:
            return False, t("That date is not valid.")
        if _d < clock.today(grupo):
            return False, t("That date has already passed.")
        _vence = _d.isoformat()
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    try:
        from core import hojas
        with hojas.cerrojo(w):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
            recs = _frescos(w)
            if any(str(r.get("ProjectID", "")) == str(pid) and _activa(r) and not hecha(r)
                   and normaliza(r.get("Text")) == normaliza(_txt) for r in recs):
                return False, t("That task is already on the list.")
            tid = _next_id(recs)
            _ahora = clock.now(grupo).strftime("%Y-%m-%d %H:%M:%S")
            # ⚠️ La fila ENTERA, posicional (v363): lo de «hecha» y «borrada» nace vacío.
            w.append_row([tid, str(grupo or ""), str(pid), _txt, str(autor or ""), _ahora,
                          "", "", "", "", "", "", _para, _vence], value_input_option="RAW")
    except Exception as e:
        logger.warning("tareas.crear(%s): %s", pid, e)
        return False, timeclock.motivo_sin_hoja()
    _invalidate()
    return True, tid


def _fila(recs, tid, pid):
    for i, r in enumerate(recs):
        if str(r.get("ID", "")) == str(tid) and str(r.get("ProjectID", "")) == str(pid):
            return i + 2, r
    return None, None


def marcar(tid, pid, hecho, quien) -> tuple:
    """Marca (o desmarca) una tarea. `(ok, mensaje)`. Cualquiera de la obra (decisión del
    usuario): la pantalla solo se la enseña a quien está en ella.
    ⚠️ Si ya está como se pide (dos personas, o un doble toque), no escribe nada y dice que sí:
    lo que se quería ya es verdad."""
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = _frescos(w)
        except Exception as e:
            logger.warning("tareas.marcar(%s): %s", tid, e)
            return False, timeclock.motivo_sin_hoja()
        fila, r = _fila(recs, tid, pid)
        if fila is None or not _activa(r):
            return False, t("That task is no longer on the list.")
        if hecha(r) == bool(hecho):
            return True, ""
        from core.num import col_letter
        _ahora = clock.now(r.get("Group")).strftime("%Y-%m-%d %H:%M:%S") if hecho else ""
        try:
            w.batch_update([
                {"range": "%s%d" % (col_letter(_COL["Done"]), fila), "values": [[HECHA if hecho else ""]]},
                {"range": "%s%d" % (col_letter(_COL["DoneBy"]), fila), "values": [[str(quien) if hecho else ""]]},
                {"range": "%s%d" % (col_letter(_COL["DoneAt"]), fila), "values": [[_ahora]]},
            ], value_input_option="RAW")
        except Exception as e:
            logger.warning("tareas.marcar(%s): %s", tid, e)
            return False, timeclock.motivo_sin_hoja()
    _invalidate()
    if not hecho:
        # ⚠️ v744 · B1 (R07 de Codex): reabrir borraba quién la hizo y cuándo, y nadie sabía quién la había reabierto.
        # Un comentario en su hilo, con su autor (quien la reabre) y su hora: la hoja de comentarios que ya existe, sin
        # columna nueva. Si no se escribe, la tarea ya está reabierta (lo pedido es verdad) y se dice lo que falta.
        okc, _c = comentar(tid, pid, r.get("Group"), texto_reabierta(r), quien, unico=False)   # v767 · AA08
        if not okc:
            return True, t("Reopened, but the note saying who reopened it was not saved: {e}", e=_c)
    return True, ""


def texto_reabierta(r) -> str:
    """v744 · B1 · El comentario al reabrir: quién la había hecho y cuándo (lo que `marcar` borra). Quién la reabre y a
    qué hora los dice el propio comentario (su autor y su fecha). En el idioma base: es un DATO, como lo que escribe
    una persona. El nombre, no el login (v559)."""
    _por = str((r or {}).get("DoneBy", "") or "").strip()
    if not _por:
        return "Reopened."
    try:
        from core import auth
        _n = auth.etiqueta_usuarios(auth.list_users()).get(_por, _por)
    except Exception:
        _n = _por
    _cu = str((r or {}).get("DoneAt", "") or "")
    _f = (_cu[8:10] + "/" + _cu[5:7] + "/" + _cu[:4] + (" " + _cu[11:16] if len(_cu) >= 16 else "")) \
        if len(_cu) >= 10 else ""
    return "Reopened (it was done by %s%s)." % (_n, (" on " + _f) if _f else "")


def puede_borrar(r, quien, gestor) -> bool:
    """Quien la escribió, o la oficina (admin/propietario) — decisión del usuario."""
    return bool(gestor) or str((r or {}).get("CreatedBy", "")) == str(quien)


def borrar(tid, pid, quien, gestor) -> tuple:
    """La quita de la lista (`Active=NO`, con quién y cuándo: no se elimina la fila).
    ⚠️ Los permisos se miran AQUÍ otra vez, sobre la fila fresca: la pantalla solo ofrece
    las que cada uno puede quitar, pero quien decide es esto."""
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = _frescos(w)
        except Exception as e:
            logger.warning("tareas.borrar(%s): %s", tid, e)
            return False, timeclock.motivo_sin_hoja()
        fila, r = _fila(recs, tid, pid)
        if fila is None or not _activa(r):
            return False, t("That task is no longer on the list.")
        if not puede_borrar(r, quien, gestor):
            return False, t("Only the person who wrote it (or the office) can delete it.")
        from core.num import col_letter
        _ahora = clock.now(r.get("Group")).strftime("%Y-%m-%d %H:%M:%S")
        try:
            w.batch_update([
                {"range": "%s%d" % (col_letter(_COL["Active"]), fila), "values": [["NO"]]},
                {"range": "%s%d" % (col_letter(_COL["DeletedBy"]), fila), "values": [[str(quien)]]},
                {"range": "%s%d" % (col_letter(_COL["DeletedAt"]), fila), "values": [[_ahora]]},
            ], value_input_option="RAW")
        except Exception as e:
            logger.warning("tareas.borrar(%s): %s", tid, e)
            return False, timeclock.motivo_sin_hoja()
    _invalidate()
    return True, t("Task deleted.")


def _next_id_com(recs) -> str:
    n = 0
    for r in recs:
        _v = str(r.get("ID", ""))
        if _v.startswith("TKC-"):
            n = max(n, int(_num(_v[4:]) or 0))
    from core import hojas
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    return hojas.siguiente_id_libre("TKC-", n, propia=SHEET_COM)


def comentar(tid, pid, grupo, texto, autor, unico=True) -> tuple:
    """v635 · Añade un comentario a una tarea. `(ok, id_o_mensaje)`.

    ⚠️ La tarea se mira FRESCA: otro pudo borrarla mientras se escribía, y el comentario quedaría
    colgando de nada. Y un doble toque en el móvil no duplica: el mismo texto del mismo autor en esa
    tarea ya está, así que lo que se quería ya es verdad (como `marcar`).
    ⚠️ v767 · Codex AA08/AAL03: `unico=False` para la nota que escribe la APP al reabrir. Reabrir dos veces la misma
    tarea da el mismo texto y el freno se comía la segunda: quedaba una reapertura sin su nota."""
    _txt = re.sub(r"\n{3,}", "\n\n", str(texto or "").replace("\r\n", "\n")).strip()
    if not _txt:
        return False, t("Write the comment first.")
    if len(_txt) > MAX_COMENTARIO:
        return False, t("That comment is too long ({n} of {max} characters).",
                        n=len(_txt), max=MAX_COMENTARIO)
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    try:
        _f, r = _fila(_frescos(w), tid, pid)
        if _f is None or not _activa(r):
            return False, t("That task is no longer on the list.")
        wc = _ws_com()
        if wc is None:
            return False, timeclock.motivo_sin_hoja()
        from core import hojas
        with hojas.cerrojo(wc):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
            recs = _frescos(wc)
            _ya = next((c for c in recs if str(c.get("TaskID", "")) == str(tid) and _activa(c)
                        and str(c.get("CreatedBy", "")) == str(autor)
                        and normaliza(c.get("Text")) == normaliza(_txt)), None) if unico else None
            if _ya is not None:
                return True, str(_ya.get("ID", ""))
            cid = _next_id_com(recs)
            _ahora = clock.now(grupo).strftime("%Y-%m-%d %H:%M:%S")
            # ⚠️ La fila ENTERA, posicional (v363): lo de «borrado» nace vacío.
            wc.append_row([cid, str(grupo or ""), str(pid), str(tid), _txt, str(autor or ""), _ahora,
                           "", "", ""], value_input_option="RAW")
    except Exception as e:
        logger.warning("tareas.comentar(%s): %s", tid, e)
        return False, timeclock.motivo_sin_hoja()
    _invalidate_com()
    return True, cid


def borrar_comentario(cid, pid, quien, gestor) -> tuple:
    """v635 · Lo quita de la tarea (`Active=NO`, con quién y cuándo), como `borrar`. Su autor o la
    oficina: la regla de `puede_borrar`, mirada AQUÍ sobre la fila fresca."""
    wc = _ws_com()
    if wc is None:
        return False, timeclock.motivo_sin_hoja()
    from core import hojas
    with hojas.cerrojo(wc):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = _frescos(wc)
        except Exception as e:
            logger.warning("tareas.borrar_comentario(%s): %s", cid, e)
            return False, timeclock.motivo_sin_hoja()
        fila, r = _fila(recs, cid, pid)
        if fila is None or not _activa(r):
            return False, t("That comment is no longer there.")
        if not puede_borrar(r, quien, gestor):
            return False, t("Only the person who wrote it (or the office) can delete it.")
        from core.num import col_letter
        _ahora = clock.now(r.get("Group")).strftime("%Y-%m-%d %H:%M:%S")
        try:
            wc.batch_update([
                {"range": "%s%d" % (col_letter(_COL_COM["Active"]), fila), "values": [["NO"]]},
                {"range": "%s%d" % (col_letter(_COL_COM["DeletedBy"]), fila), "values": [[str(quien)]]},
                {"range": "%s%d" % (col_letter(_COL_COM["DeletedAt"]), fila), "values": [[_ahora]]},
            ], value_input_option="RAW")
        except Exception as e:
            logger.warning("tareas.borrar_comentario(%s): %s", cid, e)
            return False, timeclock.motivo_sin_hoja()
    _invalidate_com()
    return True, t("Comment deleted.")


def _borrar_comentarios_de_obra(pid) -> int:
    """⚠️ Solo si los hay: `_ws_com` CREA la hoja, y borrar una obra sin comentarios no debe
    escribir nada."""
    try:
        if not any(str(c.get("ProjectID", "")) == str(pid) for c in _registros_com()):
            return 0
        wc = _ws_com()
        if wc is None:
            return 0
    except Exception as e:
        logger.warning("tareas._borrar_comentarios_de_obra(%s): %s", pid, e)
        return 0
    from core import hojas
    with hojas.cerrojo(wc):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            filas = [i + 2 for i, c in enumerate(_frescos(wc)) if str(c.get("ProjectID", "")) == str(pid)]
        except Exception as e:
            logger.warning("tareas._borrar_comentarios_de_obra(%s): %s", pid, e)
            return 0
        n = 0
        for fila in sorted(filas, reverse=True):      # de abajo arriba, como `borrar_de_obra`
            try:
                wc.delete_rows(fila)
                n += 1
            except Exception as e:
                logger.warning("tareas._borrar_comentarios_de_obra(%s): %s", pid, e)
                break
    if n:
        _invalidate_com()
    return n


def borrar_de_obra(pid) -> int:
    """Todas las tareas de una obra, de una vez (al borrar la OBRA, `projects.delete_project`).
    Devuelve cuántas se fueron. ⚠️ Como los partes (v516) y los créditos (v514): viven en OTRA
    hoja, y sin esto quedarían apuntando a una obra que ya no existe — y se pegarían a una obra
    nueva si algún día se reutilizara el ID."""
    w = _ws()
    if w is None:
        return 0
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = _frescos(w)
        except Exception as e:
            logger.warning("tareas.borrar_de_obra(%s): %s", pid, e)
            return 0
        # ⚠️ De abajo arriba: borrar por índice desplaza todo lo que va debajo.
        filas = [i + 2 for i, r in enumerate(recs) if str(r.get("ProjectID", "")) == str(pid)]
        n = 0
        for fila in sorted(filas, reverse=True):
            try:
                w.delete_rows(fila)
                n += 1
            except Exception as e:
                logger.warning("tareas.borrar_de_obra(%s): %s", pid, e)
                break
    if n:
        _invalidate()
    _borrar_comentarios_de_obra(pid)
    return n
