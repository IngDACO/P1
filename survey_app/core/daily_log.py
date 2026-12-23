# -*- coding: utf-8 -*-
"""El parte diario: el campo escribe lo que hizo, en sus palabras (v516).

## Qué es y qué NO es todavía

Es **texto libre con obra, fecha y autor**. Nada más. No interpreta, no mueve el avance,
no toca ninguna actividad. Eso es lo siguiente (F2), y llega cuando haya con qué medirlo.

## ⚠️ Por qué el texto va ANTES que la IA

Lo que el usuario pidió es que un agente lea el parte y lo cargue en el cronograma. Eso
son dos cosas distintas puestas en fila:

  1. que exista el texto, escrito por quien hizo el trabajo;
  2. que algo lo entienda.

Empezar por (2) obliga a probar la interpretación con frases que me invente yo, y una
frase inventada por quien escribe el intérprete acierta siempre. Es la trampa nº1 en su
forma más cara: un corpus de mentira da una precisión de mentira. Con (1) desplegado,
cada día que pasa el corpus crece **con el vocabulario real de los instaladores**, que
es justo lo que no se puede inventar: las abreviaturas, el orden en que cuentan las
cosas, qué dan por supuesto.

⚠️ Y (1) vale por sí solo aunque (2) no llegara nunca: hoy ese parte se da por WhatsApp o
no se da, y no queda en la obra. Aquí queda pegado al proyecto, con fecha y firma.

## ⚠️ El borrador no se pierde si falla el guardado

Un instalador escribe doscientas palabras en un sótano con mala cobertura. Si el guardado
falla y la caja se vacía, no vuelve a escribirlas — deja de usar la pantalla, y con razón.
Así que el texto **se conserva** y el error dice la verdad: `timeclock.motivo_sin_hoja()`
distingue «no hay configuración» de «la cuota mordió, prueba en un minuto» (v511), que
son dos cosas muy distintas para quien está delante.

Esto NO es trabajar sin conexión —eso sigue pendiente de decidir— pero es lo que impide
que el fallo de hoy cueste el texto de hoy.

## ⚠️ Se AÑADE, no se edita

Cada guardado es una entrada nueva. Si el campo se acuerda de algo más, lo añade; si se
equivocó, borra la suya **del día** y la reescribe. Editar en sitio parece más cómodo y
es peor para lo único que hace especial a estos datos: son **lo que alguien dijo que hizo
ese día**. Un texto reescrito tres semanas después ya no es eso.
"""
import logging

import streamlit as st

from core import clock, columnas, timeclock
from core.num import num as _num, parse_date as _parse_date

from core.i18n import t

logger = logging.getLogger(__name__)

SHEET = "DailyLogs"
# ⚠️ Regla v363: columnas NUEVAS siempre al FINAL. Lo que traiga F2 —la propuesta del
# intérprete, si se aceptó, contra qué actividades— se añade detrás de `Created`, nunca
# en medio, o toda fila escrita hasta entonces se desplaza una posición.
# ⚠️ v523 · `Reviewed`/`ReviewedBy` AL FINAL (v363): cuándo y quién revisó las PROPUESTAS
# que la app sacó del parte — confirmando lo que era, o diciendo que nada. Sin esta marca
# la pantalla volvería a preguntar lo mismo cada vez que se abre; y qué se acreditó NO se
# guarda aquí: vive en StageProgress con el ID del parte en la nota (una sola verdad).
# ⚠️ v524 · `Proposals` AL FINAL: lo que la pantalla OFRECIÓ y lo que se MARCÓ al revisar
# (`parte_propuestas.registro`, JSON). Lo aceptado ya estaba en StageProgress; lo que se
# dejó sin marcar no estaba en ningún sitio, y sin eso no se puede medir el acierto.
# ⚠️ v607 · `Reading` AL FINAL: lo que LEYÓ el agente en el parte (`parte_agente`, JSON). Se
# guarda para no volver a llamar al modelo en cada recarga —cada lectura cuesta— y para que
# quede lo que vio el autor; distinto de `Proposals`, que es lo que REVISÓ.
HEADERS = ["ID", "Group", "ProjectID", "Date", "Author", "Text", "Source", "Created",
           "Reviewed", "ReviewedBy", "Proposals", "Reading"]

# De dónde salió el parte. Hoy solo escrito a mano; cuando el intérprete proponga y
# alguien acepte, poder distinguirlos es lo que permitirá medir si acierta.
MANUAL = "manual"
# v722 · el parte que alguien mandó por WhatsApp y la oficina confirmó (`whatsapp_ui`).
WHATSAPP = "whatsapp"

# ⚠️ Tope de caracteres. No es paranoia de tamaño de celda (Sheets aguanta 50.000): es
# que un parte diario de veinte mil caracteres no es un parte, es un documento pegado, y
# ensuciaría el corpus que este módulo existe para juntar. Se avisa ANTES de guardar en
# vez de recortar por detrás, que perdería texto sin decirlo.
MAX_TEXTO = 4000

_COL = {h: i + 1 for i, h in enumerate(HEADERS)}


def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378): va en la CLAVE de caché."""
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza


def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("daily_log: no se pudo abrir %s: %s", SHEET, e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: con ellas cae a `get_sheet`, que CREA la hoja — un lector que
    escribe (regla v145). La crea el primer parte que se guarde."""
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
        logger.warning("daily_log._invalidate: %s", e)


# ═════════════════════════════════════════════════════════════════
# Lecturas
# ═════════════════════════════════════════════════════════════════
def partes(pid, autor=None, dia=None) -> list:
    """Los partes de una obra, del más reciente al más viejo.

    `autor` y `dia` filtran; `dia` es una fecha o su texto `YYYY-MM-DD`.
    """
    out = [r for r in _records() if str(r.get("ProjectID", "")) == str(pid)]
    if autor is not None:
        out = [r for r in out if str(r.get("Author", "")) == str(autor)]
    if dia is not None:
        # ⚠️ v767 · A15 (Codex): por FECHA, no por texto: un «03/12/2026» escrito en la hoja no casaba con el ISO
        _d = _parse_date(dia)
        out = [r for r in out if _d is not None and _parse_date(r.get("Date")) == _d]
    # ⚠️ Por `Created`, no por `Date`: dos partes del mismo día tienen la misma fecha de
    # trabajo y lo que los ordena es cuándo se escribieron. Y descendente, porque lo que
    # se quiere ver al abrir es lo último.
    #
    # ⚠️ Y el ID desempata. Lo encontró la hoja REAL, no el guardián: dos partes escritos
    # en el MISMO MINUTO tienen el mismo `Created`, y `sorted` es estable, así que el
    # empate los dejaba en el orden en que estuvieran en la hoja — o sea el más VIEJO
    # arriba, justo al revés. Con `%H:%M` no había resolución para distinguirlos; ahora
    # `Created` lleva segundos, y el ID cubre el empate que quede.
    return sorted(out, key=lambda r: (str(r.get("Created", "")), str(r.get("ID", ""))),
                  reverse=True)


def igual(pid, autor, dia, texto) -> dict:
    """v767 · Codex AC10/ACL03 · El parte IDÉNTICO (el mismo texto, sin contar espacios ni mayúsculas) de esa persona,
    en esa obra y ese día, o `{}`. Reenviar el mismo parte creaba dos iguales sin decir nada: la pantalla pregunta antes
    y el asistente no lo repite."""
    _n = " ".join(str(texto or "").split()).casefold()
    _d = _parse_date(dia)
    if not _n or not str(autor or "").strip() or _d is None:
        return {}
    for r in partes(pid):
        if (str(r.get("Author", "")) == str(autor) and _parse_date(r.get("Date")) == _d
                and " ".join(str(r.get("Text", "") or "").split()).casefold() == _n):
            return r
    return {}


def ultimo(pid, autor=None) -> dict:
    """El parte más reciente de esa obra, o `{}`."""
    _p = partes(pid, autor=autor)
    return _p[0] if _p else {}


def cuenta(pid) -> int:
    """Cuántos partes lleva la obra. Para el badge, sin traerse los textos."""
    return len(partes(pid))


def dias_cubiertos(pid) -> int:
    """Cuántos días DISTINTOS tienen parte. Es la medida del corpus, no el número de
    entradas: tres partes del mismo día son un día contado."""
    return len({str(r.get("Date", "")) for r in partes(pid) if r.get("Date")})


# ═════════════════════════════════════════════════════════════════
# Escrituras
# ═════════════════════════════════════════════════════════════════
def _next_id(recs) -> str:
    n = 0
    for r in recs:
        _v = str(r.get("ID", ""))
        if _v.startswith("LOG-"):
            n = max(n, int(_num(_v[4:]) or 0))
    from core import hojas
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    return hojas.siguiente_id_libre("LOG-", n, propia=SHEET)


def crear(pid, grupo, texto, autor, dia=None, origen=MANUAL) -> tuple:
    """Guarda un parte. Devuelve `(ok, mensaje_o_id)`.

    ⚠️ El texto se valida ANTES de tocar la hoja: un parte vacío no es un parte, y uno
    de veinte mil caracteres no cabe en la idea de parte (ver `MAX_TEXTO`). Decirlo
    antes es lo que permite a quien escribe arreglarlo sin perder lo escrito.
    """
    _txt = str(texto or "").strip()
    if not _txt:
        return False, t("Write what you did before saving.")
    if len(_txt) > MAX_TEXTO:
        return False, t("That is too long for a daily log ({n} of {max} characters). "
                        "Split it or shorten it.", n=len(_txt), max=MAX_TEXTO)
    if not str(pid or "").strip():
        return False, t("The daily log has to belong to a project.")

    w = _ws()
    if w is None:
        # ⚠️ El motivo REAL, no «no está configurado»: con la cuota agotada eso es
        # falso y manda a tocar los secretos en vez de esperar un minuto (v511).
        return False, timeclock.motivo_sin_hoja()

    try:
        _hoy = clock.now(grupo)
        _dia = (dia.strftime("%Y-%m-%d") if dia is not None and not isinstance(dia, str)
                else (dia or _hoy.strftime("%Y-%m-%d")))
        lid = _next_id(columnas.canonizar(
            w.get_all_records(numericise_ignore=["all"])))
        # ⚠️ Con SEGUNDOS, y no con el `%Y-%m-%d %H:%M` del resto de la app: dos partes
        # escritos en el mismo minuto empataban y salían en el orden equivocado. Es una
        # hoja nueva, así que no hay histórico que migrar por cambiar el formato — en
        # cualquier otra columna de fecha esto no sería gratis.
        # ⚠️ La fila es POSICIONAL y va ENTERA: `Reviewed`, `ReviewedBy`, `Proposals` y
        # `Reading` nacen vacías. (Una fila corta no desplazaría nada —`append_row` deja la
        # cola vacía—, pero entera se comprueba contra la cabecera igual que las demás, v363.)
        w.append_row([lid, str(grupo), str(pid), _dia, str(autor), _txt, str(origen or MANUAL),
                      _hoy.strftime("%Y-%m-%d %H:%M:%S"), "", "", "", ""],
                     value_input_option="RAW")
    except Exception as e:
        logger.warning("daily_log.crear(%s): %s", pid, e)
        return False, timeclock.motivo_sin_hoja()
    _invalidate()
    return True, lid


def borrar(log_id, quien) -> tuple:
    """Borra un parte. Solo puede borrarlo **su autor**, y solo el MISMO día.

    ⚠️ El límite no es burocracia: lo que hace valioso a esto es que sea lo que alguien
    dijo que hizo ese día. Borrar el parte de la semana pasada es reescribir el registro
    de la obra, que es justo lo que un parte firmado no debe permitir. El mismo día sí:
    ahí todavía se está escribiendo.
    """
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = columnas.canonizar(
                w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            logger.warning("daily_log.borrar(%s): %s", log_id, e)
            return False, timeclock.motivo_sin_hoja()

        for i, r in enumerate(recs):
            if str(r.get("ID", "")) != str(log_id):
                continue
            if str(r.get("Author", "")) != str(quien):
                return False, t("Only the person who wrote it can delete it.")
            if _parse_date(r.get("Date")) != clock.today(r.get("Group")):               # v772 · como la pantalla (v767), no por el texto
                return False, t("A log from another day can no longer be deleted. "
                                "Add a new one correcting it instead.")
            # ⚠️ v772 · CAM-07: un parte que ya acreditó avance no se borra: los rieles se quedaban al 100 % con la nota de un parte que
            # no existe, y nadie se enteraba
            if revisado(r):
                try:
                    from core import stage_progress as SP
                    _cr = SP.de_parte(r.get("ProjectID"), log_id, r.get("Proposals"))
                except Exception as e:
                    logger.warning("daily_log.borrar(%s): lo acreditado: %s", log_id, e)
                    return False, t("It could not be checked what this log credited, so it was not deleted. Try again in a minute.")
                if _cr:
                    return False, t("This log was already confirmed and credited: {l}. Untick that in Progress first, or add a new "
                                    "log correcting it.", l=", ".join(str(c.get("Activity", "")) for c in _cr[:5])
                                    + (f" +{len(_cr) - 5}" if len(_cr) > 5 else ""))
            try:
                w.delete_rows(i + 2)
            except Exception as e:
                logger.warning("daily_log.borrar(%s): %s", log_id, e)
                return False, timeclock.motivo_sin_hoja()
            _invalidate()
            return True, t("Daily log deleted.")
    return False, t("Daily log not found.")


def revisado(r) -> bool:
    """¿Ya revisó su autor las propuestas de este parte?"""
    return bool(str((r or {}).get("Reviewed", "") or "").strip())


# v646 · Decisión del usuario: el parte que su autor no revisa en tantos días pasa a la OFICINA, que lo puede
# confirmar en su nombre (queda apuntado quién). Antes no se acreditaba nada, y nadie se enteraba.
DIAS_OFICINA = 2


def dias_sin_revisar(r, hoy) -> int:
    """Días desde que se GUARDÓ (no desde el día que cuenta): lo que lleva esperando a su autor."""
    from core.num import parse_date
    d = parse_date(str((r or {}).get("Created", "") or "")[:10]) or parse_date((r or {}).get("Date"))
    return (hoy - d).days if d else 0


def para_la_oficina(r, hoy) -> bool:
    """¿Lleva `DIAS_OFICINA` días o más sin revisar, con texto? Entonces la oficina lo ve y puede confirmarlo."""
    return (not revisado(r) and bool(str((r or {}).get("Text", "") or "").strip())
            and dias_sin_revisar(r, hoy) >= DIAS_OFICINA)


def esperan_a_la_oficina(grupo) -> list:
    """Los partes de ESTE grupo que ya esperan a la oficina, del más viejo al más nuevo."""
    hoy = clock.today(grupo)
    out = [r for r in _records() if str(r.get("Group", "")) == str(grupo) and para_la_oficina(r, hoy)]
    return sorted(out, key=lambda r: (str(r.get("Created", "")), str(r.get("ID", ""))))


def sin_revisar_aun(log_id) -> bool:
    """¿Sigue sin revisar, leído FRESCO? Antes de acreditar desde otro sitio que la tarjeta del autor (la oficina, el
    chat): otro pudo revisarlo hace un momento, y acreditar dos veces no se deshace solo. Sin poder leer, no."""
    w = _ws()
    if w is None:
        return False
    try:
        recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
    except Exception as e:
        logger.warning("daily_log.sin_revisar_aun(%s): %s", log_id, e)
        return False
    r = next((x for x in recs if str(x.get("ID", "")) == str(log_id)), None)
    return bool(r) and not revisado(r)


def marcar_revisado(log_id, quien, propuestas="", oficina="") -> tuple:
    """El autor revisó las propuestas de su parte (confirmó lo que era, o que nada).

    `propuestas` (v524) = el registro de lo ofrecido y lo marcado
    (`parte_propuestas.registro`). Va en la MISMA escritura que la revisión: ni una
    llamada más contra la cuota, y no puede quedar un parte revisado sin su registro.
    ⚠️ Solo el AUTOR: el parte es de quien lo escribió (v516), y las propuestas salen de
    SUS palabras — quien no estuvo no sabe si «installed headers» fue en este ascensor.
    v646 · O la OFICINA de su grupo (`oficina` = ese grupo), solo cuando el parte ya espera a la oficina
    (`para_la_oficina`, decisión del usuario): entonces `ReviewedBy` dice quién lo confirmó.
    ⚠️ La fila se busca leyendo FRESCO: decidir dónde escribir con una caché es como se
    corrompen los datos (v323).
    """
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            logger.warning("daily_log.marcar_revisado(%s): %s", log_id, e)
            return False, timeclock.motivo_sin_hoja()
        for i, r in enumerate(recs):
            if str(r.get("ID", "")) != str(log_id):
                continue
            if revisado(r):
                # v646 · ya lo revisó otro (su autor o la oficina): no se pisa quién ni lo acreditado
                return False, t("This log was already reviewed.")
            if str(r.get("Author", "")) != str(quien) and not (
                    oficina and str(r.get("Group", "")) == str(oficina)
                    and para_la_oficina(r, clock.today(r.get("Group")))):
                return False, t("Only the person who wrote it can review its proposals.")
            from core.num import col_letter
            _ahora = clock.now(r.get("Group")).strftime("%Y-%m-%d %H:%M:%S")
            try:
                w.batch_update([
                    {"range": "%s%d" % (col_letter(_COL["Reviewed"]), i + 2), "values": [[_ahora]]},
                    {"range": "%s%d" % (col_letter(_COL["ReviewedBy"]), i + 2),
                     "values": [[str(quien)]]},
                    {"range": "%s%d" % (col_letter(_COL["Proposals"]), i + 2),
                     "values": [[str(propuestas or "")]]},
                ], value_input_option="RAW")
            except Exception as e:
                logger.warning("daily_log.marcar_revisado(%s): %s", log_id, e)
                return False, timeclock.motivo_sin_hoja()
            _invalidate()
            return True, t("Reviewed.")
    return False, t("Daily log not found.")


def guardar_lecturas(lecturas) -> tuple:
    """v607 · Guarda lo que leyó el agente: `{log_id: json}` → columna `Reading`, en UNA
    escritura. Devuelve `(ok, cuántas)`.

    ⚠️ No mira el autor: la lectura no cambia nada del parte (no lo revisa, no acredita), es
    una caché que se puede rehacer. ⚠️ La fila se busca leyendo FRESCO (v323).
    """
    if not lecturas:
        return True, 0
    w = _ws()
    if w is None:
        return False, 0
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            logger.warning("daily_log.guardar_lecturas: %s", e)
            return False, 0
        from core.num import col_letter
        _c = col_letter(_COL["Reading"])
        lote = [{"range": "%s%d" % (_c, i + 2), "values": [[str(lecturas[str(r.get("ID", ""))])]]}
                for i, r in enumerate(recs) if str(r.get("ID", "")) in lecturas]
        if not lote:
            return False, 0
        try:
            w.batch_update(lote, value_input_option="RAW")
        except Exception as e:
            logger.warning("daily_log.guardar_lecturas: %s", e)
            return False, 0
    _invalidate()
    return True, len(lote)


def borrar_de_obra(pid) -> int:
    """Todos los partes de una obra, de una vez. Devuelve cuántos se fueron.

    ⚠️ Existe para `projects.delete_project`: los partes viven en OTRA hoja, así que
    borrar la obra sin esto los dejaría apuntando a algo inexistente — no da error y
    ensucia el libro para siempre. Es literalmente el fallo que v514 encontró con los
    créditos de etapa, y se escribe aquí para no volver a encontrarlo.
    """
    w = _ws()
    if w is None:
        return 0
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = columnas.canonizar(
                w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            logger.warning("daily_log.borrar_de_obra(%s): %s", pid, e)
            return 0
        # ⚠️ De abajo arriba: borrar por índice desplaza todo lo que va debajo.
        filas = [i + 2 for i, r in enumerate(recs)
                 if str(r.get("ProjectID", "")) == str(pid)]
        n = 0
        for fila in sorted(filas, reverse=True):
            try:
                w.delete_rows(fila)
                n += 1
            except Exception as e:
                logger.warning("daily_log.borrar_de_obra(%s) fila %s: %s", pid, fila, e)
    if n:
        _invalidate()
    return n
