"""
Registro de cálculos de las herramientas, atado al proyecto.

Hasta v128 las cuatro herramientas de cálculo (Plomadas, Corte de rieles, Corte
de buffers, Belting) eran islas: calculabas, mirabas el resultado en pantalla y
ahí moría. Ni PDF, ni descarga, ni rastro en el proyecto. Al día siguiente o lo
tenías en un papel o lo recalculabas.

Ahora cada ejecución alimenta la base del proyecto:
  - fila en la hoja **`Calculos`** (qué herramienta, quién, cuándo, resumen y
    los datos completos en JSON para poder reabrirlo)
  - PDF archivado en Drive y registrado como documento del proyecto

Sigue el mismo patrón que `prestart.submit`: PDF → Drive + documento → hoja,
con el archivado en best-effort (si Drive no está, el registro igual se guarda).
Lecturas cacheadas + invalidación al escribir (regla de v69/v108).
"""
import json
import logging

import streamlit as st

from core import timeclock
from core import clock

from core.i18n import t
logger = logging.getLogger(__name__)

SHEET = "ToolRuns"
HEADERS = ["ID", "ProjectID", "Group", "Tool", "Date", "User",
           "Summary", "DataJSON", "File", "DriveID"]

# Etiqueta visible por herramienta (la clave se guarda en la hoja)
HERRAMIENTAS = {
    "survey":   "Lift survey",
    "plomada":  "Plumb lines",
    "rieles":   "Rail cutting",
    "buffers":  "Buffer cutting",
    "belting":  "Belting",
}



def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378).

    Va como primer argumento del lector cacheado para que la clave distinga
    inquilinos. No se usa dentro: `hojas.registros` resuelve el libro por su
    cuenta; aquí solo hace falta que el VALOR entre en la clave.
    """
    from core import timeclock
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza

def is_configured() -> bool:
    return timeclock.is_configured()


def _ws():
    try:
        return timeclock.get_sheet(SHEET, HEADERS)
    except Exception as e:
        logger.warning("toolruns: no se pudo abrir la hoja: %s", e)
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


def entradas_de(fila) -> dict:
    """Entradas con las que se hizo un calculo guardado ({} si no las trae).

    ⚠️ Hasta v148 `DatosJSON` solo guardaba los RESULTADOS, asi que un calculo
    no se podia reabrir: faltaba justo lo que hacia falta. Desde v148 la columna
    es {"entradas": {...}, "resultados": {...}}. Las filas con el formato viejo
    devuelven {} y simplemente no ofrecen "reabrir".
    """
    try:
        d = json.loads(str(fila.get("DataJSON", "")) or "{}")
    except Exception:
        return {}
    return d.get("entradas") or {} if isinstance(d, dict) else {}


def ultimos_por_herramienta(grupo, pids=None) -> dict:
    """v588 · El cálculo MÁS RECIENTE de cada herramienta en el grupo: `{clave: fila}`
    (la clave es la de `HERRAMIENTAS`). Para que la portada de Tools diga cuándo y en qué
    obra se usó cada una, en vez de solo describirla.

    v625 · `pids` = solo esas obras (el campo: las suyas). Sin él, todo el grupo."""
    g = str(grupo or "").strip().lower()
    out = {}
    for r in sorted(_records(), key=lambda r: str(r.get("Date", ""))):
        if str(r.get("Group", "")).strip().lower() != g:
            continue
        if pids is None or str(r.get("ProjectID", "")) in pids:
            out[str(r.get("Tool", ""))] = r
    return out


def datos_de(fila) -> dict:
    """Lo que guarda `DataJSON`, como dict ({} si no se puede leer)."""
    try:
        d = json.loads(str(fila.get("DataJSON", "")) or "{}")
    except Exception:
        return {}
    return d if isinstance(d, dict) else {}


def es_survey_a_decidir(fila) -> bool:
    """v625 · ¿Es un survey del campo guardado en una obra que YA tenía uno? Lo sigue siendo
    después de decidirlo (`por_decidir` pasa a False): el archivo se queda y se puede cargar."""
    return str(fila.get("Tool", "")) == "survey" and "por_decidir" in datos_de(fila)


def survey_por_decidir(grupo) -> list:
    """v625 · Los surveys del campo que la oficina aún no ha resuelto (la campana los cuenta)."""
    g = str(grupo or "").strip().lower()
    return [r for r in _records()
            if str(r.get("Group", "")).strip().lower() == g and es_survey_a_decidir(r)
            and str(r.get("DriveID", "")).strip() and datos_de(r).get("por_decidir")]


def decidir_survey(fila, como: str, usuario: str = "") -> bool:
    """v625 · Cierra la decisión de la oficina: `como` = loaded | kept | deleted."""
    w = _ws()
    if w is None:
        return False
    try:
        cel = w.find(str(fila.get("ID", "")), in_column=1)
        if cel is None:
            return False
        d = datos_de(fila)
        d.update(por_decidir=False, decidido={
            "como": str(como), "por": str(usuario),
            "fecha": clock.now().strftime("%Y-%m-%d %H:%M")})
        w.update_cell(cel.row, HEADERS.index("DataJSON") + 1,
                      json.dumps(d, ensure_ascii=False, default=str)[:4800])
        _invalidate()
        return True
    except Exception as e:
        logger.warning("toolruns.decidir_survey: %s", e)
        return False


def decidir_por_drive(did, usuario: str = "") -> None:
    """v625 · Se borró el archivo de un survey por decidir: la campana no puede seguir
    pidiendo que se decida algo que ya no está."""
    for r in _records():
        if str(r.get("DriveID", "")).strip() == str(did) and datos_de(r).get("por_decidir"):
            decidir_survey(r, "deleted", usuario)


def list_for(pid: str) -> list:
    """Historial de cálculos de un proyecto, del más reciente al más antiguo."""
    out = [r for r in _records() if str(r.get("ProjectID", "")) == str(pid)]
    return sorted(out, key=lambda r: str(r.get("Date", "")), reverse=True)


def _next_id() -> str:
    """Lee FRESCO a propósito: es ruta de escritura (regla de v108).

    ⚠️ v428 — antes contaba FILAS, no el máximo. Nada borra cálculos desde la app, así
    que hoy no colisionaba; pero borrar una fila del medio (a mano, o si algún día se
    añade un «eliminar cálculo») habría emitido un ID **ya existente** — el fallo que
    en `roster` sí estaba vivo. El mismo patrón frágil, arreglado igual: máximo real,
    y saltando los que otra hoja referencie (v427). Un cálculo se enlaza a su PDF por
    `DriveID` y a su proyecto, así que reutilizar el número mezclaría dos registros.
    """
    from core import hojas
    mx = 0
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    for fila in hojas.valores_para_id(_ws())[1:]:
        cid = str(fila[0] if fila else "")
        if cid.startswith("CAL-"):
            try:
                mx = max(mx, int(cid.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("CAL-", mx, propia=SHEET)


def registrar(pid: str, grupo: str, herramienta: str, resumen: str,
              datos: dict, usuario: str = "", pdf: bytes = None,
              filename: str = "", mime: str = "application/pdf") -> dict:
    """Guarda el cálculo contra el proyecto. Devuelve {ok, id, drive_id, error}.

    v625 · `pdf` es el archivo que se archiva y `mime` su tipo: el survey que espera a la
    oficina va en JSON (no cabe en `DataJSON`, que se corta a 4800 caracteres)."""
    res = {"ok": False, "id": "", "drive_id": "", "error": ""}
    if not pid:
        res["error"] = t("The project is missing.")
        return res

    # ⚠️ v768 · A16: la hoja y el ID ANTES de archivar el PDF: sin leer la hoja no hay ID, y un PDF en Drive
    # sin su fila no lo encuentra nadie (como el Pre-Start desde v623).
    from core import hojas
    w = _ws()
    if w is None:
        res["error"] = t("Could not open the calculations sheet.")
        return res
    try:
        cid = _next_id()
    except hojas.SinIDs:
        res["error"] = hojas.aviso_sin_ids()
        return res

    # 1) Archivar el PDF (best-effort: si Drive falla, el registro igual se guarda)
    drive_id = ""
    if pdf and filename:
        try:
            from core import drive_store, projects
            if drive_store.is_available():
                drive_id = drive_store.upload(pid, filename, pdf, mime)
                # v742 · sin su fila en Files, el PDF no se encuentra: se apunta y se dice (`sin_files`)
                _okd, _md = projects.add_document(pid, filename, "calculo", drive_id, usuario)
                if not _okd:
                    logger.warning("toolruns: el PDF %s está en Drive pero no en Files: %s", drive_id, _md)
                    res["sin_files"] = True
        except Exception as e:
            logger.warning("toolruns: archivado en Drive falló: %s", e)
    res["drive_id"] = drive_id

    # 2) Fila en la hoja
    try:
        w.append_row(
            [cid, str(pid), str(grupo), str(herramienta),
             clock.now().strftime("%Y-%m-%d %H:%M"), str(usuario),
             str(resumen)[:480], json.dumps(datos, ensure_ascii=False,
                                            default=str)[:4800],
             str(filename), drive_id],
            value_input_option="RAW")
        _invalidate()
        res["ok"] = True
        res["id"] = cid
    except Exception as e:
        res["error"] = str(e)
    return res
