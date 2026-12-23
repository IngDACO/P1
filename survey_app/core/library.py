"""Biblioteca técnica: fotos, manuales y fichas por MARCA · MODELO · SECCIÓN.

Hasta v472 el material técnico vivía en dos sitios y ninguno servía para buscar «cómo
es el cuadro de maniobra de un Monospace»:

  · `manuals.py` indexa el TEXTO de los manuales (BM25) pero solo los identifica por un
    nombre libre — sin marca, sin modelo, sin sección.
  · `Documents` guarda fotos y archivos **pegados a un PROYECTO**, así que la foto de
    un operador de puerta vive dentro de la obra donde se sacó y no la encuentra quien
    la necesita tres meses después en otra obra.

Esto es la capa que faltaba. NO sustituye a `manuals`: aquel sigue dando la búsqueda
dentro del PDF (que es lo que alimenta al asistente); esta le pone encima la taxonomía
y añade el material que no es un manual.

## Decisiones del usuario, que explican la forma del módulo

| | |
|---|---|
| **Biblioteca aparte**, con su propia subida | no se alimenta etiquetando lo de las obras: es material de REFERENCIA, curado, no el archivo de una obra |
| **Vocabulario propio** de secciones | pensado para buscar documentación, no para planificar obra — por eso no reusa `schedule.PHASES` |
| **Catálogo mantenido por el propietario** | como `Rails`: se elige de una lista, no se teclea |
| **GLOBAL**, como los manuales | una sola biblioteca en el maestro; un manual de fábrica sirve a todos |
| **Solo el propietario sube** | control de calidad del material; todos consultan |

⚠️ Las dos hojas son GLOBALES, así que van en `timeclock.SHEETS_GLOBALES`. Sin eso,
cada cliente acabaría con su propia biblioteca VACÍA en su libro — lo contrario de
«global», y sin dar ningún error.

⚠️ Y se abren con `timeclock.get_sheet`, nunca con `_get_worksheet`: es el fallo real
de v404, donde el catálogo de rieles **escribía en el libro del cliente y leía del
maestro** porque el lector resuelve con `sheet_id_para` y el escritor no.
"""
import logging

import streamlit as st

from core import columnas, hojas, timeclock
from core.i18n import t

logger = logging.getLogger(__name__)

SHEET = "Library"
HEADERS = ["ID", "Brand", "Model", "Section", "Type", "Title", "Notes",
           "DriveID", "FileName", "MimeType", "UploadedBy", "Date"]

MODELOS_SHEET = "LibraryModels"
MODELOS_HEADERS = ["Brand", "Model", "Active"]

FOLDER_NAME = "COPEX Library"

# ⚠️ Vocabulario PROPIO de biblioteca (decisión del usuario), no las fases del
# cronograma: aquí se busca documentación, no se planifica obra. Y nace en INGLÉS
# porque se GUARDA en la hoja — traducirlo después obliga a migrar el histórico, que
# es lo que costó v453.
# ⚠️ Solo se AÑADE, nunca se renombra: la sección vive como texto en cada fila, así que
# cambiar una dejaría sus piezas fuera de todo filtro sin dar ningún error. El orden sí
# es libre (solo decide cómo sale el desplegable).
# v520: «Setting out» e «Installation equipment», decisión del usuario al cargar su
# biblioteca de obra: la plomada y el equipo de montaje (false car, tirak, Blocstop,
# eslingas) no son piezas del ascensor y no cabían en ninguna de las catorce.
SECCIONES = [
    "Machine & traction",
    "Controller",
    "Shaft",
    "Setting out",
    "Pit",
    "Car",
    "Car door",
    "Landing doors",
    "Guide rails & brackets",
    "Counterweight",
    "Ropes & governor",
    "Safety gear",
    "Electrical & wiring",
    "Signalling",
    "Installation equipment",
    "Documentation",
]

TIPOS = ["photo", "manual", "datasheet", "diagram", "other"]
# v604 · filtro «todo lo que no es una foto» (la cifra «Documents»). ⚠️ NO es un tipo: no se
# guarda nunca en la hoja, solo filtra — por eso no está en TIPOS.
DOCUMENTOS = "documents"

# ⚠️ Sin marca y sin modelo es un estado LEGÍTIMO, no un hueco: hay material de una
# marca sin modelo concreto (un catálogo general) y material que no es de ninguna
# (normativa, fichas genéricas). Exigirlos dejaría ese material fuera de la biblioteca,
# que es justo donde tiene que estar.
SIN_MARCA = "— any brand —"
SIN_MODELO = "— any model —"


def is_configured() -> bool:
    return timeclock._secrets_present()


# ── hojas ────────────────────────────────────────────────────────────────────
def _ws():
    """⚠️ `get_sheet`, no `_get_worksheet`: resuelve el libro con el MISMO
    `sheet_id_para` que usa el lector. Con el otro se escribiría en el libro del
    cliente y se leería del maestro — el fallo real de v404 con el catálogo de rieles,
    que hacía que un riel nuevo no se encontrara nunca."""
    if not is_configured():
        return None, t("The library is not connected: credentials are missing from Secrets.")
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS)), None
    except Exception as e:
        return None, "%s %s: %s" % (t("Could not open sheet"), SHEET, e)


def _ws_modelos():
    if not is_configured():
        return None, t("The library is not connected: credentials are missing from Secrets.")
    try:
        return timeclock.get_sheet(MODELOS_SHEET, tuple(MODELOS_HEADERS)), None
    except Exception as e:
        return None, "%s %s: %s" % (t("Could not open sheet"), MODELOS_SHEET, e)


def _invalidate():
    """⚠️ Tira su caché Y la del LOTE de v339: `_records` lee por `hojas.registros`,
    así que limpiar solo la de aquí dejaría saliendo el valor viejo hasta 120 s — el
    «lo guardé y no sale» que v344 encontró vivo durante cuatro versiones."""
    hojas.invalidar(SHEET)
    for fn in (_records, _modelos_records):
        try:
            fn.clear()
        except Exception:
            logger.warning("library: no se pudo limpiar la cache de %s", fn)


@st.cache_data(ttl=120, show_spinner=False)
def _records():
    return hojas.registros(SHEET, HEADERS) or []


@st.cache_data(ttl=120, show_spinner=False)
def _modelos_records():
    return hojas.registros(MODELOS_SHEET, MODELOS_HEADERS) or []


# ── catálogo de marcas y modelos (lo mantiene el propietario) ────────────────
def list_modelos(incluir_inactivos: bool = False) -> list:
    """⚠️ El default OCULTA los desactivados, así que la pantalla tiene que ofrecer
    verlos Y una vuelta — si no, desactivar un modelo lo haría inalcanzable (v340)."""
    out = []
    for r in _modelos_records():
        if not incluir_inactivos and str(r.get("Active", "")).strip().upper() == "NO":
            continue
        if not str(r.get("Model", "")).strip() and not str(r.get("Brand", "")).strip():
            continue
        out.append(r)
    return sorted(out, key=lambda r: (str(r.get("Brand", "")).lower(),
                                      str(r.get("Model", "")).lower()))


def marcas(incluir_inactivos: bool = False) -> list:
    vistas = []
    for r in list_modelos(incluir_inactivos):
        b = str(r.get("Brand", "")).strip()
        if b and b not in vistas:
            vistas.append(b)
    return sorted(vistas, key=str.lower)


def modelos_de(marca, incluir_inactivos: bool = False) -> list:
    m = str(marca or "").strip().lower()
    out = []
    for r in list_modelos(incluir_inactivos):
        if str(r.get("Brand", "")).strip().lower() != m:
            continue
        mod = str(r.get("Model", "")).strip()
        if mod and mod not in out:
            out.append(mod)
    return sorted(out, key=str.lower)


def add_modelo(marca, modelo) -> tuple:
    marca, modelo = str(marca or "").strip(), str(modelo or "").strip()
    if not marca:
        return False, t("The brand is required.")
    ws, err = _ws_modelos()
    if err:
        return False, err
    # ⚠️ FRESCO, no de la caché: decidir si ya existe con un dato de hasta 120 s
    # duplicaría el modelo (regla v323).
    from core import hojas
    with hojas.cerrojo(ws):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
        try:
            actuales = columnas.canonizar(
                ws.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            return False, "%s: %s" % (t("Could not read the catalogue"), e)
        for r in actuales:
            if str(r.get("Brand", "")).strip().lower() == marca.lower() \
               and str(r.get("Model", "")).strip().lower() == modelo.lower():
                return False, t("That brand and model are already in the catalogue.")
        try:
            ws.append_row([marca, modelo, "SI"], value_input_option="RAW")
        except Exception as e:
            return False, "%s: %s" % (t("Could not save"), e)
    _invalidate()
    return True, t("Added to the catalogue.")


def set_modelo_activo(marca, modelo, activo: bool) -> tuple:
    ws, err = _ws_modelos()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(ws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = ws.get_all_values()
        except Exception as e:
            return False, "%s: %s" % (t("Could not read the catalogue"), e)
        cab = vals[0] if vals else list(MODELOS_HEADERS)
        i_b = cab.index("Brand") if "Brand" in cab else 0
        i_m = cab.index("Model") if "Model" in cab else 1
        i_a = cab.index("Active") if "Active" in cab else 2
        marca, modelo = str(marca or "").strip().lower(), str(modelo or "").strip().lower()
        for n, r in enumerate(vals[1:], start=2):
            b = (r[i_b] if len(r) > i_b else "").strip().lower()
            m = (r[i_m] if len(r) > i_m else "").strip().lower()
            if b == marca and m == modelo:
                try:
                    ws.update_cell(n, i_a + 1, "SI" if activo else "NO")
                except Exception as e:
                    return False, "%s: %s" % (t("Could not save"), e)
                _invalidate()
                return True, (t("Model reactivated.") if activo else t("Model deactivated."))
    return False, t("That model is not in the catalogue.")


# ── la biblioteca ────────────────────────────────────────────────────────────
def _next_id() -> str:
    """El siguiente ID libre.

    ⚠️ Lee FRESCO, nunca de la caché: decidir qué ID se emite con un dato de hasta
    120 s puede devolver uno YA usado, y el ID es la identidad (v323).
    ⚠️ Y salta los que alguien referencie en otra hoja (v427): borrar la última fila
    liberaría su número y el alta siguiente heredaría lo que colgara de él.
    ⚠️ La firma es `(prefijo, maximo, propia=…)`. Pasarla en otro orden lanza
    `ValueError`, que el `except` se traga — y entonces el salto NO se aplica nunca y
    todo cae al `max+1` de siempre, en silencio. Le pasaba a `correcciones` desde v461.
    """
    ws, err = _ws()
    mx = 0
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    for r in hojas.filas_para_id(None if err else ws):
        u = str(r.get("ID", ""))
        if u.startswith("LIB-"):
            try:
                mx = max(mx, int(u.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    return hojas.siguiente_id_libre("LIB-", mx, propia=SHEET)


def add_item(titulo, seccion, tipo, marca="", modelo="", notas="",
             drive_id="", filename="", mime="", creado_por="") -> tuple:
    titulo = str(titulo or "").strip()
    if not titulo:
        return False, t("The title is required.")
    if str(seccion) not in SECCIONES:
        return False, "%s %s" % (t("Invalid section:"), seccion)
    if str(tipo) not in TIPOS:
        return False, "%s %s" % (t("Invalid type:"), tipo)
    ws, err = _ws()
    if err:
        return False, err
    try:
        lid = _next_id()
    except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
        return False, hojas.aviso_sin_ids()
    # ⚠️ La fila es POSICIONAL: si no casa con HEADERS, cada dato cae en la columna de
    # al lado. Olvidar un valor al añadir una columna dejó `create_project` muerto tres
    # versiones (v363), así que se comprueba antes de escribir.
    fila = [lid, str(marca or "").strip(), str(modelo or "").strip(), str(seccion),
            str(tipo), titulo, str(notas or "").strip(), str(drive_id or ""),
            str(filename or ""), str(mime or ""), str(creado_por or ""),
            timeclock._now()]
    if len(fila) != len(HEADERS):
        return False, "%s (%d != %d)" % (t("Internal error: row does not match header"),
                                         len(fila), len(HEADERS))
    try:
        ws.append_row(fila, value_input_option="RAW")
    except Exception as e:
        return False, "%s: %s" % (t("Could not save"), e)
    _invalidate()
    return True, lid


def delete_item(lid) -> tuple:
    """Borra la fila. ⚠️ El archivo de Drive lo borra el llamador ANTES de perder su
    DriveID: al revés queda un huérfano que ya nadie puede alcanzar (v456)."""
    ws, err = _ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(ws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = ws.get_all_values()
        except Exception as e:
            return False, "%s: %s" % (t("Could not read the library"), e)
        cab = vals[0] if vals else list(HEADERS)
        i = cab.index("ID") if "ID" in cab else 0
        for n, r in enumerate(vals[1:], start=2):
            if (r[i] if len(r) > i else "").strip() == str(lid).strip():
                try:
                    ws.delete_rows(n)
                except Exception as e:
                    return False, "%s: %s" % (t("Could not delete"), e)
                _invalidate()
                return True, t("Removed from the library.")
    return False, t("That item is not in the library.")


def get_item(lid) -> dict:
    for r in _records():
        if str(r.get("ID", "")).strip() == str(lid).strip():
            return r
    return {}


def list_items(marca="", modelo="", seccion="", tipo="") -> list:
    """El material, filtrado por la taxonomía. Un filtro vacío no filtra."""
    out = []
    for r in _records():
        if not str(r.get("ID", "")).strip():
            continue
        if marca and str(r.get("Brand", "")).strip().lower() != str(marca).strip().lower():
            continue
        if modelo and str(r.get("Model", "")).strip().lower() != str(modelo).strip().lower():
            continue
        if seccion and str(r.get("Section", "")).strip() != str(seccion).strip():
            continue
        if tipo == DOCUMENTOS:
            if str(r.get("Type", "")).strip() == "photo":
                continue
        elif tipo and str(r.get("Type", "")).strip() != str(tipo).strip():
            continue
        out.append(r)
    return sorted(out, key=lambda r: str(r.get("Date", "")), reverse=True)


def _orden_id(lid) -> tuple:
    """«LIB-0010» antes que «LIB-0100» también cuando pase de cuatro cifras."""
    _n = str(lid).split("-")[-1]
    return (0, int(_n)) if _n.isdigit() else (1, str(lid))


def paginas() -> dict:
    """v604 · {ID: (n, m)} de las piezas que COMPARTEN título: la página n de m.

    ⚠️ 101 títulos se repiten en la biblioteca (30 páginas se llaman «Landing door Sematic
    2000 B-CMG Low S2RL — manual page») y en la tabla no había forma de saber cuál era cuál.
    Se CALCULA al pintar, por orden de ID (el de la carga: las páginas de un manual van
    seguidas), así que no toca la hoja ni el histórico."""
    grupos = {}
    for r in _records():
        lid = str(r.get("ID", "")).strip()
        if lid:
            # v782 · B34 (AJL03 de Codex): dentro de su sección y su tipo, que es por donde se filtra: «2/3» contaba una foto con el
            # mismo título de otra sección, que no salía en la lista
            grupos.setdefault((_norm(r.get("Title", "")).strip(), _norm(r.get("Section", "")), _norm(r.get("Type", ""))), []).append(lid)
    out = {}
    for ids in grupos.values():
        if len(ids) > 1:
            for n, lid in enumerate(sorted(ids, key=_orden_id), start=1):
                out[lid] = (n, len(ids))
    return out


def _norm(s) -> str:
    """Sin acentos ni mayúsculas: «grua» tiene que encontrar «grúa» (v330).
    v743 · la regla de `busqueda` (aquí solo se conocían siete letras: «à», «ç» o «ö» no se quitaban)."""
    from core import busqueda
    return busqueda.normalizar(s)


def _palabras(qn) -> list:
    """v629 · Las palabras de una búsqueda ya normalizada, en singular: lo que se compara es
    «contiene», así que `buffer` encuentra también «buffers», pero `buffers` no encontraba
    «buffer» (medido: 10 de 25, y «sills» 0 de 17)."""
    out = []
    for w in qn.split():
        if len(w) > 4 and w.endswith(("ches", "shes", "xes", "sses")):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def buscar(q, marca="", modelo="", seccion="", tipo="") -> list:
    """Busca en título, notas, marca, modelo, sección y nombre de archivo.

    ⚠️ v629 · Todas las palabras, en cualquier orden y con singular o plural. Iba por la frase
    EXACTA: «buffer pit» daba 0 de 24, «lock door» 0 de 4 y «rail bracket» 1 de 8 (medido con
    las 750 piezas reales). Nadie busca con el orden de un título que no ha visto.

    ⚠️ NO es un motor nuevo: `manuals.search` sigue siendo el que busca DENTRO del PDF
    (BM25) y alimenta al asistente. Esto solo filtra la ficha. Dos verbos distintos con
    el mismo nombre serían la tercera definición de «buscar» del repo (v323).
    """
    base = list_items(marca, modelo, seccion, tipo)
    qn = _norm(q).strip()
    if len(qn) < 2:                       # con una letra todo coincide y no informa
        return base
    _ws = _palabras(qn)
    out = []
    for r in base:
        heno = _norm(" ".join(str(r.get(c, "")) for c in
                             ("Title", "Notes", "Brand", "Model", "Section", "FileName")))
        if all(w in heno for w in _ws):
            out.append(r)
    return out


def _num_modelos() -> int:
    """Modelos DE VERDAD: pares marca·modelo con el modelo escrito.

    ⚠️ No `len(list_modelos())`: eso cuenta FILAS del catálogo, y una fila con marca y
    sin modelo es un estado legítimo (una marca sin modelo concreto, ver SIN_MODELO).
    Con la biblioteca cargada en v520 el catálogo tenía «Schindler» y «Sematic» sin
    modelo y la tarjeta decía «Models 2» con CERO modelos — mientras el desplegable,
    que usa `modelos_de`, no ofrecía ninguno. Se cuenta con el MISMO criterio que el
    desplegable, para que los dos no se contradigan."""
    return sum(len(modelos_de(b)) for b in marcas())


def resumen() -> dict:
    """Cuántas piezas hay y cómo se reparten (para los KPI de la pantalla)."""
    items = list_items()
    por_tipo, por_seccion = {}, {}
    for r in items:
        por_tipo[str(r.get("Type", ""))] = por_tipo.get(str(r.get("Type", "")), 0) + 1
        s = str(r.get("Section", ""))
        por_seccion[s] = por_seccion.get(s, 0) + 1
    return {"total": len(items), "por_tipo": por_tipo, "por_seccion": por_seccion,
            "marcas": len(marcas()), "modelos": _num_modelos()}
