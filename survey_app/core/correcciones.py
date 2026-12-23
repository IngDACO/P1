"""Correcciones de fichaje: el campo arregla su hora, el admin la revisa (v461).

## El problema

El técnico llega a la obra a las 7:00 y se acuerda de fichar a las 9:00. Hasta ahora
la app registraba las 9:00 y no había forma de arreglarlo: esas dos horas se perdían,
o se «arreglaban» pidiéndole al administrador que tocara la hoja a mano.

## Las tres decisiones del usuario

| | |
|---|---|
| **Cuándo cuenta** | la hora nueva **se aplica YA**; el admin la revisa después y puede revertirla |
| **Si el periodo ya se pagó** | se permite, pero al admin **se le avisa** de qué nómina lo cubre |
| **Plazo** | **el mismo día**, salvo cerrar una sesión que sigue ABIERTA (ver abajo) |

⚠️ **Por qué el cierre de una sesión abierta es la excepción, y no un capricho.** Una
fila con `Estado == "ABIERTO"` **acumula contra el reloj**: `_row_segmentos` la cuenta
hasta AHORA. Medido con la función real, una entrada a las 7:00 sin salida da 34,56 h
al día siguiente y **130,56 h** a los cinco — a 40/h son más de 5.000 USD de mano de
obra que nadie trabajó, y esas horas entran en la nómina y en el costo de la obra.
Cerrarla no es corregir el pasado: es parar una hemorragia. Por eso se puede hacer
aunque la sesión sea de otro día, y por eso también pasa por la bandeja del admin.

## Qué se guarda, y por qué el valor ANTERIOR

Cada corrección anota el valor viejo y el nuevo. Sin el viejo, «revertir» no
significaría nada: el admin podría rechazar la corrección y la app no sabría a qué
hora volver. Es la misma razón por la que `orders` guarda el enlace al gasto (v343).

⚠️ El fichaje se localiza por **usuario + hora de entrada original + tipo**, NO por el
número de fila: las filas se desplazan y una referencia posicional envejece mal.
"""
import logging

import streamlit as st

from core import clock, timeclock
from core.i18n import t

logger = logging.getLogger(__name__)

SHEET = "TimeCorrections"
HEADERS = ["ID", "Group", "User", "Name", "Type", "Project",
           "Field", "OldValue", "NewValue", "Reason",
           "Status", "Created", "ReviewedBy", "ReviewedDate", "AdminNote",
           # ⚠️ Se guarda el ID de la nómina que YA cubría ese día, si la había. No
           # es decorativo: es lo que convierte «esto ya se pagó» en algo que el
           # admin puede ir a mirar, en vez de un aviso genérico que no lleva a nada.
           "PayslipCovers"]
_COL = {h: i + 1 for i, h in enumerate(HEADERS)}

# ── Estados ──────────────────────────────────────────────────────
# ⚠️ Se reusa el vocabulario de `ausencias` (v430) en vez de inventar otro: la app ya
# tiene un flujo de aprobación y dos vocabularios distintos para lo mismo divergen.
PENDIENTE, APROBADA, REVERTIDA = "pending", "approved", "reverted"
# v556 · una corrección que OTRA posterior cambió de nuevo (mismo fichaje): ni se puede
# revertir (la hora que dejó ya no está) ni aprobar sin mentir. Se cierra como tal.
SUSTITUIDA = "superseded"
ESTADOS = (PENDIENTE, APROBADA, REVERTIDA, SUSTITUIDA)

# Qué campo del fichaje se corrigió.
CAMPO_IN, CAMPO_OUT = "Clock In", "Clock Out"
# v677 · un día que no se fichó, AÑADIDO por la oficina (H9 del ciclo 3). No corrige una hora: crea la jornada (y su
# entrada de obra), así que no hay valor anterior. `NewValue` = «entrada → salida» (`ventana`); nace aprobado.
CAMPO_DIA = "Added day"
_SEP_DIA = " → "


def _libro_de(_hoja) -> str:
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza


def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("correcciones: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: con ellas cae a `get_sheet`, que CREA la hoja — un lector
    que escribe (regla v145). La crea la primera ESCRITURA."""
    from core import hojas
    return hojas.registros(SHEET) or []


def _records():
    """⚠️ El libro va en la CLAVE de caché (v378): `st.cache_data` se comparte por
    proceso, así que sin él el segundo cliente recibiría lo del primero."""
    return _records_cached(_libro_de(SHEET))


def _invalidate():
    from core import hojas                      # v339: tirar también el LOTE
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception as e:
        logger.warning("correcciones: no se pudo limpiar la caché: %s", e)


def _next_id() -> str:
    """⚠️ Lee FRESCO y salta los IDs ya referenciados (v323/v427): decidir qué ID se
    emite con una caché es como se corrompe la identidad."""
    from core import hojas
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    usados = {str(r[0]).strip() for r in hojas.valores_para_id(_ws())[1:] if r and r[0]}
    n = 0
    for u in usados:
        try:
            n = max(n, int(str(u).split("-")[-1]))
        except Exception:
            pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    return hojas.siguiente_id_libre("COR-", n, propia=SHEET)


# ── Lectura ──────────────────────────────────────────────────────
def list_group(grupo, estado=None, usuario=None) -> list:
    _g = str(grupo or "").strip().lower()
    out = []
    for r in _records():
        if str(r.get("Group", "")).strip().lower() != _g:
            continue
        if estado and str(r.get("Status", "")).strip().lower() != estado:
            continue
        if usuario and str(r.get("User", "")).strip() != str(usuario):
            continue
        out.append(r)
    return sorted(out, key=lambda r: str(r.get("Created", "")), reverse=True)


def pendientes(grupo) -> list:
    """Lo que el administrador tiene que mirar."""
    return list_group(grupo, estado=PENDIENTE)


def get(cid: str) -> dict:
    for r in _records():
        if str(r.get("ID", "")).strip() == str(cid).strip():
            return r
    return {}


# ── El aviso de «esto ya se pagó» ────────────────────────────────
def nomina_que_cubre(grupo, usuario, fecha) -> str:
    """ID de la nómina VIVA cuyo periodo cubre ese día, o "".

    ⚠️ Solo las vivas: una nómina anulada no pagó nada, así que avisar por ella sería
    un falso positivo (misma lógica que v426 con las facturas anuladas en el P&L).
    ⚠️ Degrada a "" si no se puede leer: no poder comprobarlo NO es lo mismo que
    «no está pagado», pero un aviso que no se puede dar no debe bloquear la
    corrección — el admin sigue viendo la fecha en la bandeja.
    """
    try:
        from core import payroll
        from core.num import parse_date
        d = parse_date(fecha)
        if not d:
            return ""
        for n in payroll.list_nominas(grupo):
            if str(n.get("User", "")).strip() != str(usuario).strip():
                continue
            d0, d1 = parse_date(n.get("PeriodFrom")), parse_date(n.get("PeriodTo"))
            if d0 and d1 and d0 <= d <= d1:
                return str(n.get("ID", ""))
    except Exception as e:
        logger.warning("nomina_que_cubre: no se pudo comprobar: %s", e)
    return ""


def nomina_de(r, grupo) -> str:
    """La nómina que cubre el día de esa corrección, AHORA (v666): la anotada al crearla o, si no había
    ninguna entonces, la que lo cubra hoy. ⚠️ `PayslipCovers` solo se calcula al registrar: una nómina
    generada DESPUÉS no constaba, y el Management assistant concluyó «that week doesn't look paid» con la
    nómina pagada (ciclo 1). La pantalla y el asistente preguntan aquí."""
    _x = str((r or {}).get("PayslipCovers", "") or "").strip()
    if _x:
        return _x
    return nomina_que_cubre(grupo, str((r or {}).get("User", "")), str((r or {}).get("NewValue", "")))


# ── Escritura ────────────────────────────────────────────────────
def registrar(grupo, usuario, nombre, tipo, proyecto, campo,
              valor_anterior, valor_nuevo, motivo="") -> tuple:
    """Anota una corrección YA APLICADA al fichaje. Devuelve (ok, id|mensaje).

    ⚠️ Se llama DESPUÉS de tocar el fichaje y su fallo no revierte el cambio del
    usuario: el arreglo del campo ya se hizo y no puede deshacerse porque falle el
    apunte (mismo criterio que la auditoría de v342). Si esto falla, queda en el log.
    """
    ws = _ws()
    if ws is None:
        return False, t("The timeclock is not configured.")
    from core import hojas
    try:
        cid = _next_id()
    except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
        return False, hojas.aviso_sin_ids()
    fila = [cid, str(grupo or ""), str(usuario or ""), str(nombre or ""),
            str(tipo or ""), str(proyecto or ""), str(campo or ""),
            str(valor_anterior or ""), str(valor_nuevo or ""), str(motivo or ""),
            PENDIENTE, clock.now(grupo).strftime(timeclock.FMT), "", "", "",
            nomina_que_cubre(grupo, usuario, valor_nuevo)]
    # ⚠️ La fila es POSICIONAL: si no casa con HEADERS, cada dato cae en la columna
    # de al lado y en silencio. Es lo que mató a `create_project` 3 versiones (v363).
    if len(fila) != len(HEADERS):
        return False, f"internal: {len(fila)} values for {len(HEADERS)} columns"
    try:
        ws.append_row(fila, value_input_option="RAW")
    except Exception as e:
        logger.error("correcciones.registrar: no se pudo anotar: %s", e)
        return False, f"{t('Error writing')}: {e}"
    _invalidate()
    return True, cid


def _set(cid, campos: dict) -> tuple:
    ws = _ws()
    if ws is None:
        return False, t("The timeclock is not configured.")
    try:
        valores = ws.get_all_values()
    except Exception as e:
        return False, f"{t('Error reading the sheet')}: {e}"
    fila = next((i for i, r in enumerate(valores[1:], start=2)
                 if r and str(r[0]).strip() == str(cid).strip()), None)
    if fila is None:
        return False, t("Correction not found.")
    try:
        ws.batch_update([{"range": f"{chr(64 + _COL[k])}{fila}", "values": [[v]]}
                         for k, v in campos.items() if k in _COL],
                        value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error writing')}: {e}"
    _invalidate()
    return True, cid


def sustituida_por(r, todas=None) -> str:
    """ID de una corrección POSTERIOR que volvió a cambiar el mismo fichaje (v556).

    ⚠️ Visto en producción: COR-0001 pasó una entrada de 18:27 a 18:00 y COR-0002 la
    devolvió a 18:27. «Revert» en COR-0001 buscaba un fichaje a las 18:00 que ya no
    existía («no longer exists»), y «Approve» habría confirmado un «now 18:00» falso.
    Mismo fichaje = misma persona, tipo y campo, y la posterior PARTE de la hora que
    dejó esta (`OldValue` de la otra == `NewValue` de esta). '' si no hay ninguna.
    """
    todas = todas if todas is not None else list_group(r.get("Group"))
    _clave = (str(r.get("User", "")).strip(), str(r.get("Type", "")).strip(),
              str(r.get("Field", "")).strip())
    for o in sorted(todas, key=lambda x: str(x.get("Created", ""))):
        if (str(o.get("ID", "")) != str(r.get("ID", ""))
                and str(o.get("Created", "")) > str(r.get("Created", ""))
                # ⚠️ v774 · HOR-10: una posterior REVERTIDA no sustituye nada: la hora de esta vuelve a ser la que vale, y
                # se pagaba sin que nadie la hubiera aprobado (su tarjeta solo dejaba cerrarla)
                and str(o.get("Status", "")).strip().lower() != REVERTIDA
                and (str(o.get("User", "")).strip(), str(o.get("Type", "")).strip(),
                     str(o.get("Field", "")).strip()) == _clave
                and str(o.get("OldValue", "")).strip() == str(r.get("NewValue", "")).strip()):
            return str(o.get("ID", ""))
    return ""


def cerrar_sustituida(cid, revisor, por) -> tuple:
    """Cierra una corrección que otra posterior sustituyó (v556). El fichaje NO se toca:
    la hora buena es la de la posterior, que se revisa en su propia tarjeta."""
    r = get(cid)
    if not r:
        return False, t("Correction not found.")
    if str(r.get("Status", "")).strip().lower() != PENDIENTE:
        return False, t("This correction was already reviewed.")
    ok, msg = _set(cid, {"Status": SUSTITUIDA, "ReviewedBy": str(revisor or ""),
                         "ReviewedDate": clock.now(r.get("Group")).strftime(timeclock.FMT),
                         "AdminNote": f"superseded by {por}"})
    return (True, t("Closed: superseded by {x}.", x=por)) if ok else (False, msg)


def aprobar(cid, revisor, nota="") -> tuple:
    """El admin confirma la hora que puso el usuario. El fichaje NO se toca: ya
    llevaba esa hora desde que se pidió (decisión del usuario: se aplica ya)."""
    r = get(cid)
    if not r:
        return False, t("Correction not found.")
    if str(r.get("Status", "")).strip().lower() != PENDIENTE:
        return False, t("This correction was already reviewed.")
    ok, msg = _set(cid, {"Status": APROBADA, "ReviewedBy": str(revisor or ""),
                         "ReviewedDate": clock.now(r.get("Group")).strftime(timeclock.FMT),
                         "AdminNote": str(nota or "")})
    return (True, t("Correction approved.")) if ok else (False, msg)


def recortar_jornada_oficina(grupo, usuario, nombre, entrada, salida_actual, salida_nueva, revisor,
                             motivo="") -> tuple:
    """La oficina pone la salida REAL a una jornada cerrada imposible (v671, H27): la jornada y sus entradas de obra
    (`timeclock.recortar_jornada`), y cada cambio queda como corrección APROBADA por quien la hizo, con la hora vieja
    y la nueva (el rastro de v461). `(ok, mensaje)`."""
    ok, res = timeclock.recortar_jornada(grupo, usuario, nombre, entrada, salida_actual, salida_nueva)
    if not ok:
        return False, res
    _nota = str(motivo or "").strip() or "Workday closed late, fixed by the office"
    for tipo, proy, vieja, nueva in ([(timeclock.TIPO_PROYECTO, p, v, n) for p, v, n in res["obras"]]
                                     + [(timeclock.TIPO_GENERAL, "", res["jornada"][0], res["jornada"][1])]):
        okr, cid = registrar(grupo, usuario, nombre, tipo, proy, CAMPO_OUT, vieja, nueva, motivo=_nota)
        if okr:
            _oka, _ma = aprobar(cid, revisor, nota=_nota)
            if not _oka:            # v742 · el fichaje YA está corregido: queda «pending» en la bandeja, se apunta
                logger.warning("recortar_jornada_oficina: %s apuntada y sin aprobar: %s", cid, _ma)
        else:
            logger.warning("recortar_jornada_oficina: el fichaje se corrigió pero no se apuntó: %s", cid)
    from datetime import datetime
    try:
        _h = datetime.strptime(str(res["jornada"][1]), timeclock.FMT).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        _h = str(res["jornada"][1])
    return True, t("Workday fixed: it now ends at {h} ({n} entry/entries on projects or jobs corrected too).",
                   h=_h, n=len(res["obras"]))


def cerrar_olvidada_oficina(grupo, usuario, nombre, salida, revisor, motivo) -> tuple:
    """La oficina cierra lo que otra persona dejó abierto otro día (v774 · HOR-07), con el rastro de siempre: una corrección
    aprobada por entrada, con el motivo. `(ok, mensaje)`."""
    _mot = str(motivo or "").strip()
    if not _mot:
        return False, t("Say why you are closing it: it stays in the record.")
    ok, res = timeclock.cerrar_olvidada(grupo, usuario, nombre, salida)
    if not ok:
        return False, res
    for tipo, proy, nueva in res:
        okr, cid = registrar(grupo, usuario, nombre, tipo, proy, CAMPO_OUT, "", nueva, motivo=_mot)
        if okr:
            _oka, _ma = aprobar(cid, revisor, nota=_mot)
            if not _oka:
                logger.warning("cerrar_olvidada_oficina: %s apuntada y sin aprobar: %s", cid, _ma)
        else:
            logger.warning("cerrar_olvidada_oficina: el fichaje se cerró pero no se apuntó: %s", cid)
    return True, t("Closed at {h} for {who} ({n} entry/entries).", h=salida.strftime("%d/%m/%Y %H:%M"), who=nombre, n=len(res))


def propia(r) -> bool:
    """¿La revisó la misma persona a la que cambia las horas? (v774 · HOR-14, D10 del usuario: se puede, pero queda dicho.)"""
    _u, _q = str((r or {}).get("User", "")).strip().lower(), str((r or {}).get("ReviewedBy", "")).strip().lower()
    return bool(_u) and _u == _q


def ventana(r) -> tuple:
    """`(entrada, salida)` de una corrección «Added day» (v677), o `("", "")` si es de otra clase."""
    if str((r or {}).get("Field", "")) != CAMPO_DIA:
        return "", ""
    a, _, b = str(r.get("NewValue", "")).partition(_SEP_DIA)
    return a.strip(), b.strip()


def anadir_dia_oficina(grupo, usuario, nombre, entrada, salida, proyecto, proyecto_id, revisor, motivo) -> tuple:
    """La oficina añade un día que no se fichó (v677, H9 del ciclo 3): la jornada y su entrada de obra, CERRADAS
    (`timeclock.anadir_jornada`), y la corrección APROBADA por quien lo hizo, con el motivo (el rastro de v461, como
    `recortar_jornada_oficina`). `(ok, mensaje, nómina)`: la nómina viva que ya cubre ese día, o "" — esas horas
    salen en Payroll como fichadas después de su colilla (`payroll.horas_sin_pagar`) y se saldan allí."""
    _mot = str(motivo or "").strip()
    if not _mot:
        return False, t("Say why the day is added: it stays in the record."), ""
    ok, res = timeclock.anadir_jornada(grupo, usuario, nombre, entrada, salida, proyecto, proyecto_id)
    if not ok:
        return False, res, ""
    _v = entrada.strftime(timeclock.FMT) + _SEP_DIA + salida.strftime(timeclock.FMT)
    okr, cid = registrar(grupo, usuario, nombre, timeclock.TIPO_GENERAL, proyecto, CAMPO_DIA, "", _v, motivo=_mot)
    if okr:
        _oka, _ma = aprobar(cid, revisor, nota=_mot)
        if not _oka:                # v742 · el día YA está añadido: queda «pending» en la bandeja, se apunta
            logger.warning("anadir_dia_oficina: %s apuntada y sin aprobar: %s", cid, _ma)
    else:
        logger.warning("anadir_dia_oficina: el día se añadió pero no se apuntó: %s", cid)
    from core.num import dmy as _dmy
    _d, _a, _b, _h = _dmy(entrada), entrada.strftime("%H:%M"), salida.strftime("%H:%M"), f"{res:.2f}"
    # ⚠️ Cada marcador con su argumento A LA VISTA (verif_v470: un `**kw` no lo ve nadie)
    _txt = (t("Day added for {who}: {d}, {a} → {b} · {h} h on {p}.", who=nombre, d=_d, a=_a, b=_b, h=_h, p=proyecto)
            if str(proyecto or "").strip() else
            t("Day added for {who}: {d}, {a} → {b} · {h} h.", who=nombre, d=_d, a=_a, b=_b, h=_h))
    return True, _txt, nomina_que_cubre(grupo, usuario, entrada)


def ajustar(cid, revisor, hora, nota="") -> tuple:
    """El admin FIJA la hora buena, en vez de revertir. Devuelve (ok, mensaje).

    Existe por un caso que revertir no puede resolver: cerrar una sesión OLVIDADA
    no tiene «hora anterior» —estaba abierta—, así que devolverla la pondría otra
    vez a acumular horas contra el reloj (34 h al día siguiente, 130 a los cinco).
    Lo que el admin necesita ahí no es deshacer: es poner la hora correcta.

    ⚠️ Se corrige el fichaje PRIMERO y solo después se marca (orden de v343), y se
    reescribe `ValorNuevo`: si no, el histórico diría una hora y la hoja tendría
    otra — un rastro que miente es peor que no tenerlo.
    """
    r = get(cid)
    if not r:
        return False, t("Correction not found.")
    if str(r.get("Status", "")).strip().lower() != PENDIENTE:
        return False, t("This correction was already reviewed.")
    actual = str(r.get("NewValue", "")).strip()
    from datetime import datetime
    try:
        base = datetime.strptime(actual, timeclock.FMT)
    except Exception:
        return False, t("That entry has an unreadable time.")
    # ⚠️ Solo se cambia la HORA: el DÍA es el del fichaje y moverlo lo pasaría a
    # otra jornada — y con ello a otra nómina y a otro día de costo de obra.
    nuevo = base.replace(hour=getattr(hora, "hour", 0),
                         minute=getattr(hora, "minute", 0),
                         second=0, microsecond=0)
    ok, msg = timeclock.corregir_fichaje(
        grupo=r.get("Group"), usuario=r.get("User"), nombre=r.get("Name"),
        tipo=r.get("Type"), campo=r.get("Field"),
        valor_actual=actual, valor_nuevo=nuevo)
    if not ok:
        return False, f"{t('The time entry could not be updated')}: {msg}"
    ok2, msg2 = _set(cid, {"NewValue": nuevo.strftime(timeclock.FMT),
                           "Status": APROBADA, "ReviewedBy": str(revisor or ""),
                           "ReviewedDate": clock.now(r.get("Group")).strftime(timeclock.FMT),
                           "AdminNote": str(nota or "")})
    if not ok2:
        return False, (t("The time entry was updated, but the correction could not "
                         "be marked as reviewed: ") + str(msg2))
    return True, t("Time set to {x}.", x=nuevo.strftime("%H:%M"))


def revertir(cid, revisor, nota="") -> tuple:
    """El admin rechaza: el fichaje vuelve a la hora que tenía ANTES.

    ⚠️ Se restaura PRIMERO el fichaje y solo después se marca la corrección. Al revés,
    un fallo a mitad dejaría la corrección marcada como revertida con el fichaje aún
    cambiado — o sea, la app diciendo que deshizo algo que sigue hecho. Es el orden
    de v343: primero lo que no se puede quedar a medias.
    """
    r = get(cid)
    if not r:
        return False, t("Correction not found.")
    if str(r.get("Status", "")).strip().lower() != PENDIENTE:
        return False, t("This correction was already reviewed.")
    ok, msg = timeclock.corregir_fichaje(
        grupo=r.get("Group"), usuario=r.get("User"), nombre=r.get("Name"),
        tipo=r.get("Type"), campo=r.get("Field"),
        valor_actual=r.get("NewValue"), valor_nuevo=r.get("OldValue"))
    if not ok:
        return False, f"{t('The time entry could not be restored')}: {msg}"
    ok2, msg2 = _set(cid, {"Status": REVERTIDA, "ReviewedBy": str(revisor or ""),
                           "ReviewedDate": clock.now(r.get("Group")).strftime(timeclock.FMT),
                           "AdminNote": str(nota or "")})
    if not ok2:
        # El fichaje YA se restauró: se dice, en vez de fingir que no pasó nada.
        return False, (t("The time entry was restored, but the correction could not "
                         "be marked as reviewed: ") + str(msg2))
    return True, t("Correction reverted: the original time is back.")
