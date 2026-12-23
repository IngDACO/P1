"""📦 Inventario — control de activos de la empresa vía QR (v263).

Cada activo tiene un registro (hoja `Activos`) y un QR que codifica un deep-link
a la app (`?activo=ACT-####`): al escanearlo se abre su ficha. Lleva ciclo de
vida (estado), ubicación/custodia, valor + depreciación (línea recta) y —en fases
siguientes— movimientos (entradas/salidas) y mantenimiento.

Hojas: `Activos` (registro) + `InvCategorias` (catálogo editable por grupo).
Multi-tenant, migran solas (`timeclock.get_sheet`). QR con `segno` (pure-python).
"""
import io
import logging

import streamlit as st

from core import clock, timeclock
from core import columnas
from core import valores
from core.num import col_letter as _col_letter, num as _num, parse_date as _parse_date

from core.i18n import t, etiqueta
logger = logging.getLogger(__name__)

ACTIVOS_SHEET = "Assets"
ACTIVOS_HEADERS = [
    "ID", "Group", "Name", "Category", "Brand", "Model", "Serial",
    "PhotoDriveID", "PurchaseDate", "PurchaseValue", "UsefulLifeYears",
    "Status", "Condition", "LocationType", "LocationRef", "AssignedTo",
    "ReturnDate", "NextService", "Note", "Active", "CreatedBy", "Created",
]
_ACOL = {h: i + 1 for i, h in enumerate(ACTIVOS_HEADERS)}

CAT_SHEET = "AssetCategories"
CAT_HEADERS = ["Group", "Name"]

MOV_SHEET = "AssetMovements"
MOV_HEADERS = ["ID", "Group", "AssetID", "Type", "Date", "FromLocation", "ToLocation",
               "User", "Cost", "Note", "CreatedBy", "Created"]
MOV_TIPOS = ["check-out", "check-in", "transfer", "maintenance", "written off", "reactivated"]

# ⚠️ v487: con NOMBRE, para que nadie vuelva a escribir el estado a mano. Las KPIs
# de la lista buscaban "disponible"/"en_uso" y, como v469 canoniza el estado al
# LEER, marcaban 0 SIEMPRE; y el alta y el mantenimiento seguian ESCRIBIENDO en
# español, dejando la hoja mezclada.
DISPONIBLE, EN_USO, MANTENIMIENTO, DANADO, BAJA = (
    "available", "in use", "maintenance", "damaged", "written off")
ESTADOS = [DISPONIBLE, EN_USO, MANTENIMIENTO, DANADO, BAJA]
CONDICIONES = ["good", "fair", "poor"]
UBIC_TIPOS = ["warehouse", "project", "user", "under repair"]
REPARACION = "under repair"
# ⚠️ v599 · Lo que se EDITA a mano. «in use» lo pone la salida y «written off» la baja: desde
# la edición, «written off» dejaba el activo en la lista (Active seguía en SI, la ficha decía
# que estaba oculto) y sin movimiento en el historial (visto en producción).
ESTADOS_EDITABLES = [DISPONIBLE, MANTENIMIENTO, DANADO]
# v599 · un activo NACE en el almacén o en reparación: a una obra o a una persona se va con
# la SALIDA, que elige la obra por su ID y deja el movimiento (en el alta era texto libre).
UBIC_TIPOS_ALTA = ["warehouse", REPARACION]
CAT_DEFAULT = ["Tool", "Equipment", "Vehicle", "PPE", "Consumable", "Other"]

_HEADERS = {ACTIVOS_SHEET: ACTIVOS_HEADERS, CAT_SHEET: CAT_HEADERS, MOV_SHEET: MOV_HEADERS}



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


def app_url() -> str:
    """URL base de la app (secret APP_URL), para el deep-link del QR."""
    try:
        return str(st.secrets.get("APP_URL", "")).rstrip("/")
    except Exception:
        return ""


# ── Worksheet + lecturas cacheadas ───────────────────────────────
def _ws(title):
    if not timeclock._secrets_present():
        return None, t("Google Sheets is not configured.")
    try:
        return timeclock.get_sheet(title, tuple(_HEADERS[title])), None
    except Exception as e:
        logger.warning("inventory: no se pudo abrir %s: %s", title, e)
        return None, f"{t('Could not open sheet')} {title}: {e}"


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str, title):
    """Registros de la hoja (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(title, _HEADERS[title]) or []




def _records(title):
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(title), title)
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar("Assets")
    try:
        _records_cached.clear()
    except Exception:
        pass


# ── Categorías (catálogo editable) ───────────────────────────────
def categorias(grupo: str) -> list:
    """Categorías del grupo: los defaults + las añadidas (dedup, ordenadas)."""
    extra = [str(r.get("Name", "")).strip() for r in _records(CAT_SHEET)
             if str(r.get("Group", "")) == str(grupo) and str(r.get("Name", "")).strip()]
    return sorted(set(CAT_DEFAULT) | set(extra), key=str.lower)


def categorias_propias(grupo: str) -> list:
    """v599 · Solo las AÑADIDAS por el grupo: las de fábrica no se pueden quitar, y el
    desplegable de «Remove» las ofrecía para responder luego «Not found…»."""
    _fab = {c.casefold() for c in CAT_DEFAULT}
    return [c for c in categorias(grupo) if c.casefold() not in _fab]


def add_categoria(grupo: str, nombre: str) -> tuple:
    nombre = " ".join(str(nombre or "").split())
    if not nombre:
        return False, t("Empty name.")
    # ⚠️ v599 · sin distinguir mayúsculas: «tool» entraba junto a «Tool» (visto en producción)
    if nombre.casefold() in {c.casefold() for c in categorias(grupo)}:
        return False, t("That category already exists.")
    w, err = _ws(CAT_SHEET)
    if err:
        return False, err
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05): otra vez contra la hoja FRESCA y bajo su cerrojo, con el alta (la de arriba es la
    # de la caché: dos altas iguales a la vez pasaban las dos)
    with hojas.cerrojo(w):
        try:
            # (con sus VALORES canonizados, como toda lectura cruda de una hoja con valores: v469)
            _fr = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), CAT_SHEET)
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        if any(str(r.get("Group", "")) == str(grupo)
               and " ".join(str(r.get("Name", "")).split()).casefold() == nombre.casefold() for r in _fr):
            return False, t("That category already exists.")
        w.append_row([grupo, nombre], value_input_option="RAW")
    _invalidate()
    return True, t("Category added.")


def en_uso_categoria(grupo: str, nombre: str) -> list:
    """Los activos (de baja incluidos) con esa categoría (v691, ciclo 5 H14)."""
    return [a for a in list_activos(grupo, incluir_baja=True)
            if str(a.get("Category", "")).strip() == str(nombre).strip()]


def del_categoria(grupo: str, nombre: str, mover_a: str = "") -> tuple:
    """Quita una categoría PROPIA. ⚠️ v691 · si algún activo la tiene, primero se pasan a `mover_a` (otra que
    exista); sin ella, se niega. Ciclo 5 (H14): «Category deleted.» y ACT-0006 se quedaba con una categoría que el
    filtro ya no ofrecía."""
    _uso = en_uso_categoria(grupo, nombre)
    if _uso:
        if not mover_a or mover_a == nombre or mover_a not in categorias(grupo):
            return False, t("{n} asset(s) use it: choose the category to move them to.", n=len(_uso))
        _hechos = []
        for a in _uso:
            ok, msg = update_activo(str(a.get("ID", "")), {"Category": mover_a})
            if not ok:
                # ⚠️ v742 · cuántos y cuáles (PL07 de Codex: solo salía el error). Reintentar REANUDA solo: `en_uso`
                # se recalcula y quedan los que faltan.
                _faltan = [str(x.get("ID", "")) for x in _uso if str(x.get("ID", "")) not in _hechos]
                return False, (t("{a} of {b} moved to {c}{h}. Still in {d}: {f}. Try again.",
                                 a=len(_hechos), b=len(_uso), c=mover_a,
                                 h=(" (" + ", ".join(_hechos) + ")") if _hechos else "", d=nombre,
                                 f=", ".join(_faltan)) + " (" + str(msg) + ")")
            _hechos.append(str(a.get("ID", "")))
    w, err = _ws(CAT_SHEET)
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        for i, r in enumerate(valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), CAT_SHEET)):
            if str(r.get("Group", "")) == str(grupo) and str(r.get("Name", "")).strip() == str(nombre).strip():
                w.delete_rows(i + 2)
                _invalidate()
                return True, t("Category deleted.")
    return False, t("Not found (is it a default one? those cannot be removed).")


# ── Activos ──────────────────────────────────────────────────────
def list_activos(grupo: str = None, incluir_baja: bool = False) -> list:
    out = []
    for r in _records(ACTIVOS_SHEET):
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        if not incluir_baja and str(r.get("Active", "SI")).upper() in ("NO", "FALSE", "0"):
            continue
        out.append(r)
    return out


def get_activo(aid: str) -> dict:
    for r in _records(ACTIVOS_SHEET):
        if str(r.get("ID", "")) == str(aid):
            return r
    return {}


def homonimos(grupo: str, nombre: str = "", serie: str = "", excluir: str = "") -> list:
    """Los activos del grupo (también los de baja) con el MISMO nombre o el mismo nº de serie
    (v599). Se AVISA, no se prohíbe —el nombre puede repetirse a propósito, la identidad es el
    ID—, pero no sin enterarse: dos envíos del alta crearon ACT-0001 y ACT-0002 en un segundo,
    con el mismo nombre y la misma serie (visto en producción), como Catalogue antes de v582."""
    _n = " ".join(str(nombre or "").casefold().split())
    _s = " ".join(str(serie or "").casefold().split())
    out = []
    for a in list_activos(grupo, incluir_baja=True):
        if str(a.get("ID", "")) == str(excluir or ""):
            continue
        if (_n and " ".join(str(a.get("Name", "")).casefold().split()) == _n) or \
                (_s and " ".join(str(a.get("Serial", "")).casefold().split()) == _s):
            out.append(a)
    return out


def _ids_frescos(title: str, col: str = "ID") -> list:
    """Los IDs LEÍDOS DE LA HOJA, saltándose la caché (ver `invoices._ids_frescos`).

    ⚠️ v323: `_next_id` leía de `_records()` (cacheado 120 s desde v290) y podía
    devolver un ID **ya usado**. Con el inventario duele el doble: el QR pegado en
    el activo apunta al ID, así que dos activos con el mismo ACT-#### comparten
    etiqueta física y su historial de movimientos se mezcla.
    """
    from core import hojas
    w, err = _ws(title)
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    vals = hojas.valores_para_id(None if err else w)
    if not vals:
        return []
    try:
        i = vals[0].index(col)
    except ValueError:
        # v768 · A16: una hoja SIN la columna del ID no dice qué IDs hay (no es «ninguno»): nada se da de alta
        raise hojas.SinIDs(col) from None
    return [f[i] for f in vals[1:] if len(f) > i]


def _next_id() -> str:
    mx = 0
    for aid in _ids_frescos(ACTIVOS_SHEET):
        aid = str(aid)
        if aid.startswith("ACT-"):
            try:
                mx = max(mx, int(aid.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v581 · saltando los IDs que otra hoja aún referencia (la auditoría incluida),
    # igual que los otros generadores desde v427: borrar la fila del ID más alto lo
    # liberaba y el alta siguiente heredaba el historial ajeno.
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("ACT-", mx, propia=ACTIVOS_SHEET)


def create_activo(grupo, nombre, categoria="", marca="", modelo="", serie="",
                  foto_id="", fecha_compra="", valor_compra="", vida_util="",
                  condicion="good", ubicacion_tipo="warehouse", ubicacion_ref="",
                  proximo_mant="", nota="", creado_por="") -> tuple:
    """Registra un activo (estado inicial 'disponible'; en reparación, 'maintenance'). Devuelve (ok, id|error)."""
    if not str(nombre or "").strip():
        return False, t("The asset name is required.")
    _p = problema_compra(fecha_compra)                 # v767 · Codex BA10/BAL03 (antes de abrir la hoja)
    if _p:
        return False, _p
    w, err = _ws(ACTIVOS_SHEET)
    if err:
        return False, err
    from core import hojas
    try:
        aid = _next_id()
    except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
        return False, hojas.aviso_sin_ids()
    row = [aid, grupo, str(nombre).strip(), str(categoria or ""), str(marca or ""),
           str(modelo or ""), str(serie or ""), str(foto_id or ""),
           str(fecha_compra or ""), str(_num(valor_compra)), str(_num(vida_util)),
           # ⚠️ v767 · Codex AHL03: un alta «en reparación» nacía DISPONIBLE y se podía prestar. Manda donde nace.
           MANTENIMIENTO if str(ubicacion_tipo or "") == REPARACION else DISPONIBLE,
           str(condicion or CONDICIONES[0]), str(ubicacion_tipo or UBIC_TIPOS[0]),
           str(ubicacion_ref or ""), "", "", str(proximo_mant or ""),
           str(nota or ""), "SI", str(creado_por or ""),
           clock.now().strftime("%Y-%m-%d %H:%M:%S")]
    w.append_row(row, value_input_option="RAW")
    _invalidate()
    return True, aid


def problema_compra(fecha_compra) -> str:
    """v767 · Codex BA10/BAL03 · Una fecha de compra en el FUTURO no se acepta: con ella la depreciación daba años
    negativos y el activo valía más de lo que costó (1,491 de uno de 1,461). "" si vale (o si está vacía)."""
    _d = _parse_date(fecha_compra)
    if str(fecha_compra or "").strip() and _d and _d > clock.today():
        return t("The purchase date cannot be in the future.")
    return ""


_DONDE_ESTA = ("Status", "LocationType", "LocationRef", "AssignedTo")


FUERA = ("project", "user")          # donde está un equipo que alguien sacó


def por_devolver(a) -> bool:
    """¿Tiene vuelta que registrar? Lo que no está disponible, y lo que dice «Available» estando en manos de alguien (v781 · INI-05)."""
    _st = str((a or {}).get("Status", ""))
    if _st == BAJA:
        return False
    return _st != DISPONIBLE or bool(str(a.get("AssignedTo", "") or "").strip()) or str(a.get("LocationType", "")) == "user"


def update_activo(aid: str, fields: dict, si: dict = None) -> tuple:
    # ⚠️ v599 · el nombre es obligatorio también al EDITAR: se guardaba un activo sin nombre
    # («Asset updated.» y la ficha sin título, visto en producción)
    if "Name" in fields and not str(fields.get("Name") or "").strip():
        return False, t("The asset name is required.")
    if "PurchaseDate" in fields and problema_compra(fields.get("PurchaseDate")):      # v767 · BA10/BAL03
        return False, problema_compra(fields.get("PurchaseDate"))
    w, err = _ws(ACTIVOS_SHEET)
    if err:
        return False, err
    row, actual = None, {}
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        for i, r in enumerate(valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), ACTIVOS_SHEET)):
            if str(r.get("ID", "")) == str(aid):
                row, actual = i + 2, r
                break
        if row is None:
            return False, t("Asset not found.")
        # ⚠️ v770 · INI-11: quien decide mira la CACHÉ (hasta 120 s): dos salidas a la vez del mismo equipo decían las dos
        # «Check-out recorded.» y constaba en manos de la segunda. `si` = cómo estaba al decidirlo; si cambió, no se escribe.
        if si and any(str(actual.get(k, "") or "").strip() != str(si.get(k, "") or "").strip() for k in _DONDE_ESTA):
            _invalidate()
            return False, t("This asset just changed (now {e}, {u}): look at it again before you move it.",
                            e=etiqueta(str(actual.get("Status", ""))), u=ubic_str(actual))
        # ⚠️ v600 · «written off» ⇔ Active=NO, SIEMPRE. El formulario de edición de un activo de
        # baja ofrecía «available» y lo dejaba oculto pero «available», sin movimiento de vuelta
        # (visto verificando v599). Solo la baja y la reactivación cambian las dos cosas a la vez.
        if "Status" in fields or "Active" in fields:
            _act = str(fields.get("Active", actual.get("Active", "SI")) or "SI").upper()
            _est = str(fields.get("Status", actual.get("Status", "")) or "")
            if (_est == BAJA) != (_act in ("NO", "FALSE", "0")):
                return False, t("A written-off asset only comes back with «Reactivate», and an asset is "
                                "only written off with «Write off».")
        # ⚠️ v781 · INI-05: «Available» y en manos de alguien a la vez no puede ser. Prestado → reparación → «Available» lo dejaba así: a Ana
        # le seguía saliendo como suyo y atrasado, y su «I returned it» no se podía confirmar («There is nothing to return»).
        if str(fields.get("Status", "")) == DISPONIBLE and str(actual.get("Status", "")) != DISPONIBLE:
            if str(fields.get("LocationType", actual.get("LocationType", ""))) in FUERA:
                return False, t("It is still out ({u}): record its return with «Check in / return».", u=ubic_str(actual))
            fields = {"AssignedTo": "", "ReturnDate": "", **fields}
        batch = [{"range": f"{_col_letter(_ACOL[k])}{row}", "values": [[str(v)]]}
                 for k, v in fields.items() if k in _ACOL]
        if batch:
            try:
                w.batch_update(batch, value_input_option="RAW")
            except Exception as e:
                return False, str(e)
    _invalidate()
    return True, t("Asset updated.")


# v691 · por qué se da de baja (D4 del usuario, ciclo 5 H11): la CLAVE se guarda y la pantalla la traduce
MOTIVOS_BAJA = ("lost", "broken beyond repair", "stolen", "sold", "other")


def dar_de_baja(aid: str, grupo: str = "", motivo: str = "", creado_por: str = "") -> tuple:
    """La baja. ⚠️ v691 · D4 del usuario (ciclo 5, H11): con MOTIVO obligatorio (salía sin él) y, si estaba fuera,
    suelta al responsable y la fecha de vuelta: ACT-0006, prestado a campo000, quedaba de baja con «Assigned to …
    due back 25/11» y, reactivado, «disponible» y en manos de alguien a la vez. Lo perdido en obra no se puede
    devolver, así que se permite dar de baja lo que está fuera, diciendo quién lo tenía (el movimiento lo guarda)."""
    if not str(motivo or "").strip():
        return False, t("Give the reason for the write-off.")
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    if str(a.get("Status", "")) == BAJA:
        # ⚠️ v768 · A17 (Codex AHL05): si la baja se hizo pero su historial NO se guardó, el reintento apunta el motivo
        # (antes se rechazaba, y la ficha enseñaba el de una baja ANTERIOR)
        if not motivo_baja(grupo or str(a.get("Group", "")), aid):
            return anotar_motivo_baja(aid, grupo, motivo, creado_por)
        return False, t("This asset is already written off.")       # v600 · un 2º toque
    # ⚠️ v599 · SIN tocar la nota: el motivo la pisaba («Prueba de inventario…» pasó a ser el
    # motivo, visto en producción) y ya queda en el historial, de donde lo lee la ficha.
    ok, msg = update_activo(aid, {"Active": "NO", "Status": BAJA, "AssignedTo": "", "ReturnDate": ""}, si=a)
    if ok:
        # ⚠️ v600 · el destino en INGLÉS, el dato canónico (escribía «baja»)
        _m = _log_mov(grupo or str(a.get("Group", "")), aid, "written off", ubic_str(a), BAJA,
                      str(a.get("AssignedTo", "") or ""), "", motivo, creado_por=creado_por)
        return True, _historial(_m, t("Asset written off."))
    return ok, msg


def reactivar(aid: str, grupo: str = "", creado_por: str = "", bodega: str = "") -> tuple:
    """v599 · La vuelta de la baja, con su movimiento (decía «Asset updated.» y el historial
    no contaba que el activo volvió).
    ⚠️ v691 · vuelve DISPONIBLE al ALMACÉN (el sitio de donde salió, o el que se diga) y sin responsable: volvía
    «available» con «Location: User: campo000» y «Assigned to …» (ciclo 5, H11)."""
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    if str(a.get("Status", "")) != BAJA:
        return False, t("This asset is not written off.")             # v600 · un 2º toque
    _g = grupo or str(a.get("Group", ""))
    _bod = str(bodega or "").strip() or ultima_bodega(_g, aid) or "Store"
    ok, msg = update_activo(aid, {"Active": "SI", "Status": DISPONIBLE, "LocationType": "warehouse",
                                  "LocationRef": _bod, "AssignedTo": "", "ReturnDate": ""})
    if ok:
        _m = _log_mov(_g, aid, "reactivated", BAJA, f"warehouse: {_bod}", "", "", "", creado_por=creado_por)
        return True, _historial(_m, t("Asset reactivated: back in the store ({b}).", b=_bod))
    return ok, msg


def _motivo_de(movs) -> str:
    """El motivo de la baja de AHORA en unos movimientos: el de una baja DESPUÉS de la última reactivación, o ""."""
    _m = sorted(movs, key=lambda m: str(m.get("Created", "")))
    _ult = max((i for i, m in enumerate(_m) if str(m.get("Type", "")) == "reactivated"), default=-1)
    _b = [m for m in _m[_ult + 1:] if str(m.get("Type", "")) == "written off"]
    return str(_b[-1].get("Note", "") or "").strip() if _b else ""


def motivo_baja(grupo: str, aid: str) -> str:
    """v599 · El motivo de la ÚLTIMA baja (la nota de su movimiento), para la ficha.

    ⚠️ v768 · A17 (Codex AHL05): solo una baja DESPUÉS de la última reactivación. Perdido → reactivado → vendido, con el
    historial de la venta caído, la ficha decía «Lost»: la causa de una baja anterior. Ahora queda vacío y la ficha
    deja apuntarlo (`anotar_motivo_baja`)."""
    return _motivo_de(list_movimientos(grupo, aid))


def anotar_motivo_baja(aid: str, grupo: str = "", motivo: str = "", creado_por: str = "") -> tuple:
    """v768 · A17 (Codex AHL05): apunta el motivo de una baja YA hecha cuyo historial no se guardó (el movimiento
    «written off» que falta), sin tocar el activo. Si ya tiene motivo, no se cambia: es el de esa baja."""
    if not str(motivo or "").strip():
        return False, t("Give the reason for the write-off.")
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    if str(a.get("Status", "")) != BAJA:
        return False, t("This asset is not written off.")
    _g = grupo or str(a.get("Group", ""))
    w, err = _ws(MOV_SHEET)
    if err:
        return False, err
    from core import hojas
    # el «ya tiene motivo», contra la hoja FRESCA y bajo su cerrojo, con el alta: un doble toque no lo apunta dos veces
    with hojas.cerrojo(w):
        try:
            # ⚠️ con los VALORES canonizados (v469): un «baja» de las filas viejas ES un «written off», y sin esto
            # `_motivo_de` no lo veía y el motivo se apuntaba otra vez (lo cazó verif_v469 en la suite de v768)
            _fr = [m for m in valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])),
                                                MOV_SHEET)
                   if str(m.get("Group", "")) == str(_g) and str(m.get("AssetID", "")) == str(aid)]
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        if _motivo_de(_fr):
            return False, t("This write-off already has its reason.")
        _m = _log_mov(_g, aid, "written off", ubic_str(a), BAJA, "", "", motivo, creado_por=creado_por)
    if not _m[0]:
        return False, _m[1]
    return True, t("The write-off was already done: its reason is recorded now.")


# ── Valor / depreciación (línea recta) ───────────────────────────
def valor_actual(a: dict) -> float:
    """Valor depreciado (línea recta): compra × (1 − años/vida útil), ≥ 0."""
    vc = _num(a.get("PurchaseValue"))
    vida = _num(a.get("UsefulLifeYears"))
    fc = _parse_date(a.get("PurchaseDate"))
    if vc <= 0 or vida <= 0 or not fc:
        return round(vc, 2)
    # ⚠️ v767 · Codex BA10/BAL03: nunca más que su compra (una fecha futura daba años negativos: 1,491 de 1,461)
    anios = max(0.0, (clock.today() - fc).days / 365.25)
    return round(min(vc, max(0.0, vc * (1 - anios / vida))), 2)


def resumen(grupo: str) -> dict:
    acts = list_activos(grupo)
    hoy = clock.today()
    por_estado = {}
    v_compra = v_actual = 0.0
    mant_venc = 0
    for a in acts:
        por_estado[a.get("Status", "")] = por_estado.get(a.get("Status", ""), 0) + 1
        v_compra += _num(a.get("PurchaseValue"))
        v_actual += valor_actual(a)
        pm = _parse_date(a.get("NextService"))
        if pm and pm < hoy:
            mant_venc += 1
    return {"n": len(acts), "por_estado": por_estado,
            "valor_compra": round(v_compra, 2), "valor_actual": round(v_actual, 2),
            "mant_vencido": mant_venc}


def alertas(grupo: str) -> list:
    """Alertas del inventario para la campana: mantenimiento vencido y activos no
    devueltos (salida con ReturnDate pasada y el activo aún en `in use`)."""
    out = []
    hoy = clock.today()
    for a in list_activos(grupo):
        pm = _parse_date(a.get("NextService"))
        if pm and pm < hoy:
            out.append({"tipo": "mantenimiento", "activo": str(a.get("Name", "")),
                        "id": str(a.get("ID", "")), "dias": (hoy - pm).days})
        fd = _parse_date(a.get("ReturnDate"))
        if fd and fd < hoy and str(a.get("Status", "")).lower() == "in use":
            out.append({"tipo": "no_devuelto", "activo": str(a.get("Name", "")),
                        "id": str(a.get("ID", "")), "dias": (hoy - fd).days,
                        "usuario": str(a.get("AssignedTo", ""))})
    return out


def reporte_valor(grupo: str) -> dict:
    """Valor (compra y actual) agrupado por categoría y por ubicación (tipo)."""
    cat, ubi = {}, {}
    for a in list_activos(grupo):
        va = valor_actual(a)
        vc = _num(a.get("PurchaseValue"))
        k = str(a.get("Category", "")) or "—"
        d = cat.setdefault(k, {"n": 0, "compra": 0.0, "actual": 0.0})
        d["n"] += 1
        d["compra"] += vc
        d["actual"] += va
        u = str(a.get("LocationType", "")) or "—"
        e = ubi.setdefault(u, {"n": 0, "actual": 0.0})
        e["n"] += 1
        e["actual"] += va
    return {"por_categoria": cat, "por_ubicacion": ubi}


# ── Movimientos (entradas/salidas/traslado/mantenimiento) — Fase 2 ─
def ubic_ref_label(ref: str) -> str:
    """Texto legible de una `UbicacionRef`.

    ⚠️ v306: cuando el destino es un proyecto se guarda su **ID** (`PRJ-####`), no el
    nombre — el nombre puede repetirse y además cambia al renombrar, y entonces el
    histórico del activo quedaría colgando de un texto que ya no existe (el mismo fallo
    que tenían las horas antes de v145). Aquí se resuelve al nombre ACTUAL. Las filas
    anteriores a v306 guardan el nombre: no casan con ningún ID y se muestran tal cual.
    """
    ref = str(ref or "")
    if not ref.startswith("PRJ-"):
        return ref
    try:
        from core import projects as P
        p = P.get_project(ref)
        return f"{p.get('Name') or ref}" if p else ref
    except Exception:
        return ref


def ubic_texto(txt, etq=None, nombres=None) -> str:
    """Traduce un texto de ubicacion YA COMPUESTO (`"warehouse: Store"`).

    ⚠️ Es SOLO para pantalla. El historial de movimientos guarda ese texto ya
    formado, asi que la unica forma de que la tabla diga lo mismo que la ficha es
    traducir el PREFIJO al pintarlo. ⚠️ v600 · el dato es INGLÉS (el canónico desde
    v453); la devolución y la baja seguían escribiendo «bodega»/«baja» y se migraron.
    Una fila vieja en español se sigue leyendo bien: `etiqueta` conoce las dos.
    ⚠️ Se parte por el PRIMER ": " y solo se traduce el prefijo: la referencia puede
    ser un nombre de obra con dos puntos dentro.
    """
    _t = str(txt or "")
    if not etq or ": " not in _t:
        return etq(_t) if (etq and _t) else _t
    _pre, _resto = _t.split(": ", 1)
    # v691 · una PERSONA por su nombre (`nombres`: {cuenta: «Nombre (cuenta)»}), no la cuenta (ciclo 5, H10)
    if nombres and _pre.strip() == "user":
        _resto = nombres.get(_resto.strip(), _resto)
    return "%s: %s" % (etq(_pre), _resto)


def ubic_str(a: dict, etq=None, nombres=None) -> str:
    """Ubicación legible.

    ⚠️ `etq` (un traductor) es SOLO para pantalla y va por parámetro a propósito: las
    5 llamadas de `_log_mov` NO lo pasan, porque ese texto se ESCRIBE en el historial
    y traducirlo metería inglés en el dato — el fallo que casi se cuela en v452. Así
    la composición sigue teniendo UNA definición (v306) sin arriesgar la escritura.
    """
    _tp0 = str(a.get("LocationType", "") or "")
    _tp = etq(_tp0) if etq else _tp0
    ref = ubic_ref_label(a.get("LocationRef", ""))
    # v691 · una PERSONA por su nombre, solo para pantalla (`nombres` no lo pasa nadie que escriba: v452)
    if nombres and _tp0 == "user" and ref:
        ref = nombres.get(ref, ref)
    return f"{_tp}: {ref}" if ref else (_tp or "—")


def list_movimientos(grupo: str = None, activo_id: str = None) -> list:
    out = []
    for r in _records(MOV_SHEET):
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        if activo_id is not None and str(r.get("AssetID", "")) != str(activo_id):
            continue
        out.append(r)
    return out


def _next_mov_id() -> str:
    # ⚠️ v581 · FRESCO, como `_next_id`: leía de `_records` (la caché de 120 s), y una
    # salida y su entrada se registran seguidas — el ID es la identidad (v323).
    mx = 0
    for mid in _ids_frescos(MOV_SHEET):
        mid = str(mid)
        if mid.startswith("MOV-"):
            try:
                mx = max(mx, int(mid.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v581 · saltando los IDs que otra hoja aún referencia (la auditoría incluida),
    # igual que los otros generadores desde v427: borrar la fila del ID más alto lo
    # liberaba y el alta siguiente heredaba el historial ajeno.
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("MOV-", mx, propia=MOV_SHEET)


def _log_mov(grupo, aid, tipo, desde="", hacia="", usuario="", costo="", nota="",
             fecha="", creado_por="") -> tuple:
    w, err = _ws(MOV_SHEET)
    if err:
        return False, err
    # ⚠️ v742 · NO lanza (una caída llegaba como traza roja), y quien llama MIRA el `ok` (verif_v742): el aviso del
    # campo decía «Sent: the office has your note» con la hoja caída y la nota se perdía (PL12 de Codex).
    from core import hojas
    try:
        row = [_next_mov_id(), grupo, aid, tipo, str(fecha or clock.today().isoformat()),
               str(desde or ""), str(hacia or ""), str(usuario or ""),
               (str(_num(costo)) if str(costo).strip() != "" else ""), str(nota or ""),
               str(creado_por or ""), clock.now().strftime("%Y-%m-%d %H:%M:%S")]
        w.append_row(row, value_input_option="RAW")
    except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
        return False, hojas.aviso_sin_ids()
    except Exception as e:
        logger.warning("inventory._log_mov(%s, %s): %s", aid, tipo, e)
        return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, "ok"


def _historial(res, msg) -> str:
    """v742 · El activo YA cambió (no se deshace por esto): si su línea del historial no se escribió, se dice."""
    return msg if res[0] else msg + " " + t("(Its line in the history could not be written.)")


def salida(aid, grupo, usuario="", hacia_tipo="user", hacia_ref="",
           fecha_devolucion="", nota="", creado_por="") -> tuple:
    """Check-out: el activo sale a un proyecto/usuario. Estado→en_uso."""
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    # ⚠️ v600 · solo sale lo que está disponible (un 2º toque repetía la salida)
    if str(a.get("Status", "")) != DISPONIBLE:
        return False, t("Only an available asset can be checked out (this one is {e}).",
                        e=etiqueta(str(a.get("Status", ""))))
    # ⚠️ v599 · una devolución prevista que ya pasó no es una fecha: se aceptaba y el activo
    # nacía «no devuelto» (visto en producción, «not returned for 5 d» recién sacado)
    _fd = _parse_date(fecha_devolucion)
    if str(fecha_devolucion or "").strip() and _fd and _fd < clock.today():
        return False, t("The expected return date has already passed: pick today or a later day.")
    desde = ubic_str(a)
    # ⚠️ El ACTIVO guarda el ID (`UbicacionRef`), que es la relación viva y sobrevive a
    # renombrar el proyecto. El MOVIMIENTO es un registro histórico, así que guarda el
    # nombre ya resuelto: debe seguir leyéndose años después aunque el proyecto se
    # archive o cambie de nombre — un log cuenta lo que pasó, no lo que hay ahora.
    hacia = (f"{hacia_tipo}: {ubic_ref_label(hacia_ref)}" if hacia_ref else hacia_tipo)
    ok, msg = update_activo(aid, {"Status": "in use", "LocationType": hacia_tipo,
                                  "LocationRef": hacia_ref, "AssignedTo": usuario,
                                  "ReturnDate": fecha_devolucion}, si=a)
    if not ok:
        return ok, msg
    _m = _log_mov(grupo, aid, "check-out", desde, hacia, usuario, "", nota, creado_por=creado_por)
    return True, _historial(_m, t("Check-out recorded."))


def ultima_bodega(grupo, aid) -> str:
    """El sitio del almacén de donde SALIÓ el activo la última vez (v667), o "".

    Ciclo 1 (H42): al devolver ACT-0005 la caja nacía con «Store» y la balda donde vivía se perdía.
    Sale del historial: el movimiento más reciente que partió de «warehouse: …» (las filas viejas en
    español se migraron en v600, así que no se buscan)."""
    try:
        movs = list_movimientos(grupo, activo_id=aid)
    except Exception as e:
        logger.warning("inventory.ultima_bodega %s: %s", aid, e)
        return ""
    for m in sorted(movs, key=lambda m: (str(m.get("Date", "")), str(m.get("ID", ""))), reverse=True):
        de = str(m.get("FromLocation", "") or "").strip()
        if de.startswith("warehouse: ") and de[len("warehouse: "):].strip():
            return de[len("warehouse: "):].strip()
    return ""


def entrada(aid, grupo, bodega="", nota="", creado_por="") -> tuple:
    """Check-in: el activo vuelve a bodega. Estado→disponible."""
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    # ⚠️ v600 · nada que devolver si ya está disponible (un 2º toque repetía la entrada)
    if not por_devolver(a):
        return False, t("There is nothing to return: the asset is {e}.",
                        e=etiqueta(str(a.get("Status", ""))))
    desde = ubic_str(a)
    ok, msg = update_activo(aid, {"Status": DISPONIBLE, "LocationType": "warehouse",
                                  "LocationRef": bodega, "AssignedTo": "", "ReturnDate": ""}, si=a)
    if not ok:
        return ok, msg
    # ⚠️ v600 · el destino en INGLÉS, el dato canónico (escribía «bodega: Store»)
    _m = _log_mov(grupo, aid, "check-in", desde, (f"warehouse: {bodega}" if bodega else "warehouse"),
                  a.get("AssignedTo", ""), "", nota, creado_por=creado_por)
    return True, _historial(_m, t("Return recorded."))


def traslado(aid, grupo, hacia_tipo, hacia_ref, nota="", creado_por="") -> tuple:
    """Cambia la ubicación de lo que está fuera o en el almacén (sin cambiar la custodia); darlo a una obra o a una persona es una SALIDA."""
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    if str(hacia_tipo) in FUERA and not por_devolver(a):        # v781 · INI-05: quedaba «Available» en manos de alguien
        return False, t("It is available: hand it over with «Check out», so it has someone responsible and a return date.")
    # ⚠️ v600 · a donde ya está no es un traslado (un 2º toque lo repetía)
    if (str(hacia_tipo) == str(a.get("LocationType", ""))
            and str(hacia_ref or "").strip() == str(a.get("LocationRef", "") or "").strip()):
        return False, t("The asset is already there.")
    desde = ubic_str(a)
    # ⚠️ v350: el historial guarda el nombre YA RESUELTO (regla v306: un histórico
    # cuenta lo que pasó, no lo que hay ahora). `salida` sí lo hacía y aquí se quedó el
    # ID crudo, así que el mismo sitio aparecía como «proyecto: PRJ-0005» al llegar y
    # como «proyecto: prueba2» al salir — dos grafías para el mismo evento.
    hacia = f"{hacia_tipo}: {ubic_ref_label(hacia_ref)}" if hacia_ref else hacia_tipo
    cambios = {"LocationType": hacia_tipo, "LocationRef": hacia_ref}
    # ⚠️ v599 · llevarlo a reparar lo pone EN MANTENIMIENTO (seguía «available» en el taller y
    # el filtro de disponibles lo contaba, visto en producción); y sacarlo de reparación con el
    # mantenimiento puesto lo devuelve a disponible.
    if hacia_tipo == REPARACION:
        cambios["Status"] = MANTENIMIENTO
    elif str(a.get("LocationType", "")) == REPARACION and str(a.get("Status", "")) == MANTENIMIENTO:
        # v781 · INI-05: al almacén vuelve disponible y sin nadie a cargo; a una obra o a una persona, EN USO (y suyo, si no era de nadie)
        if str(hacia_tipo) in FUERA:
            cambios["Status"] = EN_USO
            if hacia_tipo == "user" and not str(a.get("AssignedTo", "") or "").strip():
                cambios["AssignedTo"] = hacia_ref
        else:
            cambios.update({"Status": DISPONIBLE, "AssignedTo": "", "ReturnDate": ""})
    ok, msg = update_activo(aid, cambios, si=a)
    if not ok:
        return ok, msg
    _m = _log_mov(grupo, aid, "transfer", desde, hacia, "", "", nota, creado_por=creado_por)
    return True, _historial(_m, t("Transfer recorded."))


def servicio_con_datos(a: dict, costo="", proximo="", nota="", en_mant=False) -> bool:
    """v600 · ¿Hay algo que anotar? Un costo, una próxima fecha DISTINTA de la guardada, una
    nota o pasarlo a mantenimiento. La ficha desactiva el botón con esta misma regla."""
    try:
        _c = float(costo or 0)
    except (TypeError, ValueError):
        _c = 0.0
    _p = str(proximo or "").strip()[:10]
    _nueva_fecha = bool(_p) and _p != str(a.get("NextService", "") or "").strip()[:10]
    _a_mant = bool(en_mant) and str(a.get("Status", "")) != MANTENIMIENTO
    return _c > 0 or _nueva_fecha or bool(str(nota or "").strip()) or _a_mant


def mantenimiento(aid, grupo, costo="", proximo="", nota="", en_mant=False, creado_por="") -> tuple:
    """Registra un mantenimiento (costo + próxima fecha); opcional deja el activo en mantenimiento."""
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    # ⚠️ v600 · sin nada que anotar no es un servicio: un 2º toque lo repetía con el mismo costo
    if not servicio_con_datos(a, costo, proximo, nota, en_mant):
        return False, t("Nothing to record: enter the cost, a new next date or a note, or mark it as "
                        "under maintenance.")
    campos = {}
    if proximo:
        campos["NextService"] = proximo
    if en_mant:
        campos["Status"] = MANTENIMIENTO
    if campos:
        ok, msg = update_activo(aid, campos)
        if not ok:
            return ok, msg
    _m = _log_mov(grupo, aid, "maintenance", ubic_str(a), ubic_str(a), "", costo, nota, creado_por=creado_por)
    return True, _historial(_m, t("Maintenance recorded."))


# ── v691 · Lo que el CAMPO dice de un equipo (D3 del usuario, ciclo 5 H15) ──────────────────
# El campo, al escanear el QR, dice «lo tengo yo», «lo devolví» o «tiene un problema»; la OFICINA lo confirma
# (hace el movimiento de verdad) o lo da por visto. Van al historial como movimientos (sin hoja nueva): un aviso
# queda PENDIENTE hasta que un movimiento real lo cierra (`CIERRAN`) o la oficina lo da por visto (`VISTO`, con el
# ID del aviso en la nota).
AVISOS_CAMPO = ("has it", "returned", "problem")
VISTO = "office: seen"
CIERRAN = {"has it": ("check-out", "check-in", "transfer", "written off"),
           "returned": ("check-out", "check-in", "transfer", "written off"),
           "problem": ("maintenance", "written off")}


def _movs_orden(movs) -> list:
    return sorted(movs, key=lambda m: (str(m.get("Created", "")), str(m.get("ID", ""))))


def avisos_pendientes(grupo: str, aid: str = None) -> list:
    """[{id (del movimiento), aid, activo, usuario, tipo, nota, fecha}] de los avisos del campo sin cerrar."""
    _act = {str(a.get("ID", "")): a for a in list_activos(grupo, incluir_baja=True)}
    _por = {}
    for m in list_movimientos(grupo, aid):
        _por.setdefault(str(m.get("AssetID", "")), []).append(m)
    out = []
    for _aid, movs in _por.items():
        movs = _movs_orden(movs)
        _vistos = {str(m.get("Note", "")).strip() for m in movs if str(m.get("Type", "")) == VISTO}
        for i, m in enumerate(movs):
            _tp = str(m.get("Type", ""))
            if not _tp.startswith("field: "):
                continue
            _k = _tp[len("field: "):]
            if str(m.get("ID", "")) in _vistos:
                continue
            if any(str(x.get("Type", "")) in CIERRAN.get(_k, ()) for x in movs[i + 1:]):
                continue
            out.append({"id": str(m.get("ID", "")), "aid": _aid,
                        "activo": str((_act.get(_aid) or {}).get("Name", "") or _aid),
                        "usuario": str(m.get("User", "")), "tipo": _k, "nota": str(m.get("Note", "") or ""),
                        "fecha": str(m.get("Created", "") or m.get("Date", ""))})
    return sorted(out, key=lambda x: x["fecha"])


def avisar_desde_campo(aid, grupo, usuario, tipo, nota="") -> tuple:
    """El campo dice algo de un equipo (D3). Solo apunta: la oficina decide. «problem» necesita la nota."""
    if tipo not in AVISOS_CAMPO:
        return False, f"{t('Invalid notice')}: {tipo}."
    a = get_activo(aid)
    if not a or str(a.get("Group", "")) != str(grupo):
        return False, t("Asset not found.")
    if tipo == "problem" and not str(nota or "").strip():
        return False, t("Say what the problem is.")
    if any(x["usuario"] == str(usuario) and x["tipo"] == tipo for x in avisos_pendientes(grupo, aid)):
        return False, t("You already told the office: it is waiting for them to confirm.")
    _m = _log_mov(grupo, aid, f"field: {tipo}", ubic_str(a), "", usuario, "", str(nota or "").strip(), creado_por=usuario)
    if not _m[0]:
        return False, (t("Not sent: your note is still in the box. Try again.") if tipo == "problem"
                       else t("Not sent. Try again."))
    return True, {"has it": t("Sent: the office will confirm that you have it."),
                  "returned": t("Sent: the office will confirm that it is back."),
                  "problem": t("Sent: the office has your note about the problem.")}[tipo]


def dar_por_visto(aid, grupo, aviso_id, creado_por="") -> tuple:
    """La oficina da un aviso del campo por visto sin hacer el movimiento (v691)."""
    if not any(x["id"] == str(aviso_id) for x in avisos_pendientes(grupo, aid)):
        return False, t("That notice is no longer pending.")
    _a = get_activo(aid) or {}
    _m = _log_mov(grupo, aid, VISTO, ubic_str(_a), "", "", "", str(aviso_id), creado_por=creado_por)
    if not _m[0]:                   # v742 · sin la línea, el aviso sigue pendiente: no se dice «dismissed»
        return False, _m[1]
    return True, t("Notice dismissed.")


def pasar_a(aid, grupo, usuario, creado_por="") -> tuple:
    """La oficina confirma que `usuario` tiene el equipo (D3, «lo tengo yo»): disponible → sale a su nombre; en uso →
    pasa a su CUSTODIA (en una obra, sigue en la obra; con otra persona, pasa a la suya)."""
    a = get_activo(aid)
    if not a:
        return False, t("Asset not found.")
    _st = str(a.get("Status", ""))
    if _st == DISPONIBLE:
        return salida(aid, grupo, usuario=usuario, hacia_tipo="user", hacia_ref=usuario, creado_por=creado_por)
    if _st != "in use":
        return False, t("It is {e}: check it in or reactivate it first.", e=etiqueta(_st))
    if str(a.get("AssignedTo", "")) == str(usuario):
        return False, t("It is already with that person.")
    desde = ubic_str(a)
    _c = {"AssignedTo": usuario}
    if str(a.get("LocationType", "")) == "user":
        _c.update({"LocationRef": usuario})
    ok, msg = update_activo(aid, _c, si=a)
    if not ok:
        return ok, msg
    _hacia = f"user: {usuario}" if "LocationRef" in _c else desde
    _m = _log_mov(grupo, aid, "transfer", desde, _hacia, usuario, "", "custody", creado_por=creado_por)   # dato: sin t()
    return True, _historial(_m, t("Recorded: the asset is now with that person."))


def de_la_persona(grupo, usuario) -> list:
    """Los equipos que tiene una persona (responsable o a su nombre), activos (v691)."""
    u = str(usuario or "").strip()
    return [a for a in list_activos(grupo) if u and (str(a.get("AssignedTo", "")).strip() == u or
            (str(a.get("LocationType", "")) == "user" and str(a.get("LocationRef", "")).strip() == u))]


def en_obra(grupo, pid) -> list:
    """Los equipos que están en una obra (v691, ciclo 5 H12)."""
    return [a for a in list_activos(grupo) if str(a.get("LocationType", "")).strip().lower() == "project"
            and str(a.get("LocationRef", "")).strip() == str(pid)]


def vuelta_de(a, hoy=None) -> tuple:
    """`(fecha de vuelta | None, días que faltan; negativo = vencida)` (v691)."""
    fd = _parse_date((a or {}).get("ReturnDate"))
    if not fd:
        return None, None
    return fd, (fd - (hoy or clock.today())).days


# ── QR ───────────────────────────────────────────────────────────
def qr_data(aid: str) -> str:
    base = app_url()
    return f"{base}/?activo={aid}" if base else str(aid)


def qr_png(aid: str, scale: int = 6) -> bytes:
    """PNG del QR (deep-link a la app). `segno` es pure-python (sin pillow)."""
    import segno
    buf = io.BytesIO()
    segno.make(qr_data(aid), error="m").save(buf, kind="png", scale=scale, border=2)
    return buf.getvalue()
