"""
Tablero semanal de asignación de cuadrilla (roster / dispatch) — v159.

Dos entidades nuevas, ambas por grupo (multi-tenant):
- **Trabajos** (catálogo): número + nombre + color + enlace OPCIONAL a un proyecto
  PRJ. Cubre lo que NO es un elevador (entregas, cursos, policía) sin ensuciar
  los proyectos; cuando enlaza a un PRJ, conecta con fichaje/costos.
- **Roster**: una fila por persona×semana con la asignación de Lun–Vie en JSON.
  Cada día es un trabajo (TRB-####) O un estado (OFF/LEAVE/FORMACION) + una nota
  libre (vehículo, equipo, horario, instrucción).

El diseño se acordó con el usuario antes de construir (una asignación por día,
semana Lun–Vie con "copiar la semana anterior", el campo ve todo el tablero).
"""
import json
import logging
import re
from datetime import date, datetime, timedelta

import streamlit as st

from core import timeclock
from core import clock
from core import dias_empresa        # v785 · festivos y cierres: nadie se planifica solo esos días

from core.i18n import t
logger = logging.getLogger(__name__)

TRAB_SHEET   = "Jobs"
TRAB_HEADERS = ["ID", "Group", "Number", "Name", "Color", "ProjectID", "Active"]

ROSTER_SHEET   = "Roster"
ROSTER_HEADERS = ["ID", "Group", "Week", "User", "DataJSON"]

# Días de la semana laboral (claves internas) + etiqueta visible.
DIAS = ["lun", "mar", "mie", "jue", "vie"]          # la semana normal de la cuadrilla
DIAS_EXTRA = ["sab", "dom"]                        # se añaden a una semana concreta (v390)
DIAS_TODOS = DIAS + DIAS_EXTRA                     # ⚠️ el ORDEN es el de weekday()
DIAS_LABEL = {"lun": "Mon", "mar": "Tue", "mie": "Wed", "jue": "Thu", "vie": "Fri",
              "sab": "Sat", "dom": "Sun"}


def dias_con_datos(datos, extra_pedidos=()) -> list:
    """Los días que hay que PINTAR en una semana: los cinco de siempre, más los
    extra que o bien tienen algo asignado o bien se han pedido a mano (v390).

    ⚠️ Un día extra CON datos se muestra siempre, se haya pedido o no: si dependiera
    solo del botón, planificar un sábado y recargar lo escondería — y un dato que la
    app guarda pero no puede enseñar es el fallo de v340 (archivar sin poder volver).
    """
    con_datos = set()
    for _sem in (datos or {}).values():
        for _d, _c in (_sem or {}).items():
            # ⚠️ v676 · un fin de semana con solo una AUSENCIA (Leave/OFF) no abre la columna a todos: no hay trabajo que
            # enseñar ese día (H15 del ciclo 3: una baja sin fines de semana sacaba el sábado y el domingo en el tablero)
            if _d in DIAS_EXTRA and celda_con_trabajo(_c):
                con_datos.add(_d)
    pedidos = set(extra_pedidos or ())
    return DIAS + [d for d in DIAS_EXTRA if d in con_datos or d in pedidos]


def celda_con_trabajo(c) -> bool:
    """¿Esta celda tiene algo que enseñar? Una obra o un trabajo, o una nota escrita en un día SIN estado (v677).

    ⚠️ Una ausencia (Leave/OFF) no cuenta, ni su NOTA: `ausencias.aplicar_al_roster` deja «Sick leave · AUS-0009» en la
    celda, y v676 abría por esa nota el sábado y el domingo de la baja a todos (visto en producción en la semana del
    30/11; el guardián probaba una celda sin nota). La usan `dias_con_datos` y `dia_tiene_datos`: una regla."""
    n = _norm_cell(c or {})
    if any(i["asig"] not in ESTADOS for i in n["items"]):
        return True
    return bool(str(n["nota"]).strip()) and not n["items"]


def dia_tiene_datos(datos, dia) -> list:
    """Usuarios con algo asignado ese día — para no dejar quitar una columna con
    trabajo dentro (y poder DECIR de quién es). v677 · con la regla de `celda_con_trabajo`."""
    return [u for u, _sem in (datos or {}).items() if celda_con_trabajo((_sem or {}).get(dia, {}))]

# Estados (NO-trabajo). Claves reservadas (no colisionan con TRB-####). El usuario
# eligió: OFF, Leave, Formación + nota libre.
ESTADOS = {
    "OFF":       {"nombre": "OFF",       "color": "#9aa7b8"},   # gris
    "LEAVE":     {"nombre": "Leave",     "color": "#c0392b"},   # rojo
    "FORMACION": {"nombre": "Training", "color": "#8e44ad"},   # morado
}

# Paleta para los trabajos (el color es clave para leer el tablero de un vistazo).
PALETA = [
    ("Magenta",  "#e84393"), ("Orange",  "#e67e22"), ("Yellow",   "#f1c40f"),
    ("Green",    "#27ae60"), ("Cyan",    "#00b5cc"), ("Blue",     "#2e6da4"),
    ("Pink",     "#f5a6c3"), ("Lilac",   "#9b59b6"), ("Teal",     "#16a085"),
    ("Peach",    "#f6b189"), ("Olive",   "#7f8c8d"), ("Indigo",   "#34495e"),
]
_COLOR_DEFECTO = "#2e6da4"
# v653 · un color va DENTRO de un `style=`: solo «#hex» o un nombre de color, nunca otra cosa
# (un valor con comillas cerraba el atributo y metía marcado en la página).
_RE_COLOR = re.compile(r"^(#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20})$")


def color_seguro(c, defecto: str = _COLOR_DEFECTO) -> str:
    """`c` si es un color CSS de verdad («#2e6da4», «teal»); si no, `defecto`."""
    c = str(c or "").strip()
    return c if _RE_COLOR.match(c) else defecto



def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378).

    Va como primer argumento del lector cacheado para que la clave distinga
    inquilinos. No se usa dentro: `hojas.registros` resuelve el libro por su
    cuenta; aquí solo hace falta que el VALOR entre en la clave.
    """
    from core import timeclock
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza

def _color_proyecto(pid) -> str:
    """Color estable y distinto para un proyecto (no tiene color propio): derivado de
    su ID sobre la misma PALETA. Usa hashlib (NO hash(), que va salteado por proceso y
    cambiaría el color en cada arranque)."""
    import hashlib
    h = int(hashlib.md5(str(pid).encode("utf-8")).hexdigest(), 16)
    return PALETA[h % len(PALETA)][1]


# ── Utilidades de fecha ──────────────────────────────────────────
def lunes_de(d=None) -> date:
    """Lunes de la semana de `d` (hoy si None)."""
    d = d or clock.today()
    if isinstance(d, datetime):
        d = d.date()
    return d - timedelta(days=d.weekday())


def semana_de_trabajo(d=None) -> date:
    """El lunes de la semana que toca PLANIFICAR: la de `d`, salvo en sábado o domingo, que es la siguiente (v676, H3
    del ciclo 3: el domingo el Panel abría en la semana que acababa y el Radar hablaba de días ya pasados)."""
    d = d or clock.today()
    if isinstance(d, datetime):
        d = d.date()
    return lunes_de(d) + timedelta(days=7) if d.weekday() >= 5 else lunes_de(d)


def fecha_de_dia(lunes, dia_key) -> date:
    """Fecha real de un día ('lun'..'dom') de la semana que empieza en `lunes`.
    ⚠️ Índice sobre DIAS_TODOS, que va en el orden de `weekday()`: así 'sab' cae en
    lunes+5 sin tocar la aritmética que ya había."""
    return lunes + timedelta(days=DIAS_TODOS.index(dia_key))


def rango_label(lunes, dias=None, corto=False) -> str:
    """Etiqueta del rango visible. Con sábado en pantalla el rango es hasta el
    sábado — decir «– vie» mientras se ve una columna del sábado sería mentir.

    `corto` quita el año («17 – 21/08»): medido en producción, la versión larga
    necesita ~140 px y en una ventana de 780 su columna tiene 56 → se partía en
    TRES líneas. Al navegar semana a semana el año no aporta (y sigue completo en
    el selector de día), así que se sacrifica antes que la legibilidad."""
    fin = lunes + timedelta(days=DIAS_TODOS.index((dias or DIAS)[-1]))
    if corto:
        return f"{lunes.strftime('%d')} – {fin.strftime('%d/%m')}"
    return f"{lunes.strftime('%d/%m')} – {fin.strftime('%d/%m/%Y')}"


def is_configured() -> bool:
    return timeclock.is_configured()


def _ws_roster():
    try:
        return timeclock.get_sheet(ROSTER_SHEET, ROSTER_HEADERS)
    except Exception as e:
        logger.warning("roster: no se pudo abrir la hoja: %s", e)
        return None


# ── Hojas ────────────────────────────────────────────────────────
@st.cache_data(ttl=120, show_spinner=False)
def _trab_records_cached(libro: str) -> list:
    """Registros de TRABAJOS_SHEET (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(TRAB_SHEET, TRAB_HEADERS) or []




def _trab_records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _trab_records_cached(_libro_de(TRAB_SHEET))
@st.cache_data(ttl=120, show_spinner=False)
def _roster_records_cached(libro: str) -> list:
    """Registros de ROSTER_SHEET (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(ROSTER_SHEET, ROSTER_HEADERS) or []




def _roster_records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _roster_records_cached(_libro_de(ROSTER_SHEET))
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    # ⚠️ v344 — misma regresión que en `projects` (ver allí): al quitar el bucle en
    # v339 quedó `f.clear()`, un nombre inexistente, y el `except` se tragaba el
    # NameError → el tablero podía seguir enseñando la asignación vieja hasta 120 s.
    from core import hojas
    hojas.invalidar(ROSTER_SHEET)
    # ⚠️ v378: las CACHEADAS (`*_cached`), no los envoltorios (ver `projects`).
    for fn in (_trab_records_cached, _roster_records_cached):
        try:
            fn.clear()
        except Exception as e:
            logger.warning("roster._invalidate: no se pudo limpiar %s: %s", fn, e)


def _next_id(ws, prefijo) -> str:
    """FRESCO a propósito (ruta de escritura, regla v108).

    ⚠️ v428 — ANTES CONTABA FILAS, y eso producía **colisiones**, no un simple
    reciclaje: `delete_trabajo` borra la fila de verdad cuando el trabajo no está
    asignado en ningún roster, así que al borrar uno del medio el conteo baja y el
    siguiente alta emite un ID **que ya existe**.

    Estaba pasando de verdad. Medido en la hoja real: 4 filas con IDs
    `TRB-0002..TRB-0005`, así que `len-1+1` daba **TRB-0005**, ya usado. Y como
    `trabajos_idx` indexa por ID, uno de los dos habría desaparecido del índice y las
    celdas del tablero que lo tienen asignado resolverían al trabajo equivocado —
    nombre y color de otro— sin ningún error.

    Ahora: **máximo real + 1**, y además saltando los que otra hoja siga referenciando
    (v427). Un trabajo se referencia en `Roster.DatosJSON`, así que reutilizar su ID
    reasignaría solo las celdas del histórico.
    """
    from core import hojas
    mx = 0
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    for fila in hojas.valores_para_id(ws)[1:]:
        tid = str(fila[0] if fila else "")
        if tid.startswith(f"{prefijo}-"):
            try:
                mx = max(mx, int(tid.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre(f"{prefijo}-", mx,
                                    propia=(TRAB_SHEET if prefijo == "TRB"
                                            else ROSTER_SHEET))


# ── Catálogo de trabajos ─────────────────────────────────────────
# Estado "borrado" de un trabajo (v301). NO es lo mismo que inactivo:
#   SI/SÍ/TRUE/1 → activo: se ofrece al asignar y sale en el catálogo.
#   NO           → desactivado: NO se ofrece, pero sigue EN el catálogo (se reactiva).
#   ELIMINADO    → fuera del catálogo y del desplegable, pero la FILA SE CONSERVA para
#                  que `trabajos_idx` siga resolviendo nombre y color de las
#                  asignaciones históricas. Borrar la fila las dejaría mostrando el ID
#                  crudo (TRB-0003) sin color — perder historia sin avisar.
ELIMINADO = "ELIMINADO"
_ACTIVO_OK = ("SI", "SÍ", "TRUE", "1")


def list_trabajos(grupo, incluir_inactivos=False, incluir_eliminados=False) -> list:
    out = []
    for r in _trab_records():
        if str(r.get("Group", "")) != str(grupo):
            continue
        _act = str(r.get("Active", "SI")).strip().upper()
        if _act == ELIMINADO and not incluir_eliminados:
            continue
        if not incluir_inactivos and _act not in _ACTIVO_OK:
            continue
        out.append(r)
    out.sort(key=lambda r: _num_orden(r.get("Number", "")))
    return out


def _num_orden(v):
    """Ordena por número si es numérico, si no alfabético al final."""
    try:
        return (0, float(str(v).strip()))
    except Exception:
        return (1, str(v))


def trabajos_idx(grupo) -> dict:
    """{id: fila} de TODO lo asignable del grupo, para resolver color/etiqueta/proyecto:
    los trabajos del catálogo (TRB-####, activos e inactivos) MÁS los proyectos del grupo
    (PRJ-####) como entradas sintéticas — un proyecto ya es un trabajo en sí mismo (v218),
    así se asigna directo sin duplicarlo en el catálogo. Incluye archivados para que una
    asignación/fichaje histórico a un proyecto archivado siga resolviendo su nombre.
    (TRB-#### y PRJ-#### nunca colisionan; `setdefault` no pisa un trabajo real.)"""
    idx = {str(r.get("ID", "")): r for r in _trab_records()
           if str(r.get("Group", "")) == str(grupo)}
    try:
        from core import projects as P
        # ⚠️ v422: **con las localizaciones internas**. Este índice es lo que resuelve
        # nombre y color de un `asig`; sin ellas, asignar el almacén en el tablero
        # pintaría una celda muda — y asignar ahí puntualmente es justo la vía por la
        # que alguien de obra puede fichar en una localización.
        # ⚠️ v726 · y con los TRABAJOS (JOB-####): asignar uno en el tablero es como se planifica, y su nombre y su
        # color (el de su TIPO) se resuelven aquí, también los de semanas pasadas de un trabajo ya cerrado o archivado.
        for p in P.list_projects(grupo=grupo, incluir_archivados=True, incluir_internos=True,
                                 incluir_trabajos=True):
            pid = str(p.get("ID", ""))
            if not pid:
                continue
            if P.es_trabajo(p):
                from core import jobs as J
                _tp = J.tipo_de(p)
                idx.setdefault(pid, {"ID": pid, "Number": "", "Name": J.etiqueta(p, corta=True),
                                     "Color": J.color_tipo(_tp, _color_proyecto(pid)), "ProjectID": pid})
                continue
            idx.setdefault(pid, {"ID": pid, "Number": "",
                                 "Name": str(p.get("Name", "")),
                                 "Color": _color_proyecto(pid), "ProjectID": pid})
    except Exception:
        pass
    return idx


def _a1(fila, col) -> str:
    """(fila, col) 1-indexado → 'A1'. col máx 26 nos sobra (7 columnas)."""
    return f"{chr(64 + col)}{fila}"


# ── Resolución de una celda (trabajo o estado) ───────────────────
def color_de(asig, tidx) -> str:
    asig = str(asig or "")
    if asig in ESTADOS:
        return ESTADOS[asig]["color"]
    r = tidx.get(asig)
    if r:
        return color_seguro(r.get("Color", ""))
    return "#eef1f5"          # sin asignar


def etiqueta_de(asig, tidx) -> str:
    asig = str(asig or "")
    if not asig:
        return ""
    if asig in ESTADOS:
        return ESTADOS[asig]["nombre"]
    r = tidx.get(asig)
    if r:
        num = str(r.get("Number", "")).strip()
        return (f"{num}. {r.get('Name','')}" if num else str(r.get("Name", "")))
    return "?"


def proyecto_de(asig, tidx) -> str:
    """PRJ enlazado a la asignación (o '' si es estado / trabajo sin enlace)."""
    r = tidx.get(str(asig or ""))
    return str(r.get("ProjectID", "")).strip() if r else ""


# ── Roster semanal ───────────────────────────────────────────────
def get_semana(grupo, lunes) -> dict:
    """{usuario: {'lun': {'asig','nota'}, ...}} de la semana. Días ausentes = {}."""
    sem = lunes.isoformat() if hasattr(lunes, "isoformat") else str(lunes)
    out = {}
    for r in _roster_records():
        if str(r.get("Group", "")) != str(grupo) or str(r.get("Week", "")) != sem:
            continue
        try:
            datos = json.loads(r.get("DataJSON", "") or "{}")
        except Exception:
            datos = {}
        out[str(r.get("User", ""))] = datos
    return out


def _norm_cell(c) -> dict:
    """Normaliza una celda a {'items':[{'asig','ini','fin'}], 'asigs':[...], 'nota':str}.

    Compat con TODOS los formatos:
    - viejo `{'asig','nota'}` → 1 item (día completo, sin franja).
    - v274 `{'asigs':[str],'nota'}` → items día completo.
    - v277 `{'items':[{'a','i','f'}],'nota'}` → tal cual (a=asig, i=inicio 'HH:MM', f=fin).
    `ini`/`fin` vacíos = **día completo** (sin franja horaria). `asigs` se deriva de `items`
    para no romper a los consumidores que solo miran la lista de proyectos. Una nota por día."""
    c = c or {}
    items = []
    if "items" in c:
        for it in (c.get("items") or []):
            a = str((it or {}).get("a", "")).strip()
            if a:
                items.append({"asig": a, "ini": str((it or {}).get("i", "") or ""),
                              "fin": str((it or {}).get("f", "") or "")})
    elif "asigs" in c:
        for a in (c.get("asigs") or []):
            a = str(a).strip()
            if a:
                items.append({"asig": a, "ini": "", "fin": ""})
    else:
        a = str(c.get("asig", "")).strip()
        if a:
            items.append({"asig": a, "ini": "", "fin": ""})
    return {"items": items, "asigs": [it["asig"] for it in items],
            "nota": str(c.get("nota", "") or "")}


def _compact(datos) -> dict:
    """Deja solo las celdas no vacías, normalizadas al formato nuevo {'items','nota'}."""
    out = {}
    for k, v in (datos or {}).items():
        n = _norm_cell(v)
        if n["items"] or n["nota"].strip():
            out[k] = {"items": [{"a": it["asig"], "i": it["ini"], "f": it["fin"]}
                               for it in n["items"]],
                      "nota": n["nota"]}
    return out


def celda(semana_datos, usuario, dia) -> dict:
    """Celda como {'asig','nota'} — `asig` = la PRIMERA asignación del día (compat con los
    consumidores de una sola). Para TODAS: `celda_asigs` / `celda_items`. {} si vacía."""
    n = _norm_cell((semana_datos.get(usuario, {}) or {}).get(dia, {}))
    if not n["asigs"] and not n["nota"].strip():
        return {}
    return {"asig": n["asigs"][0] if n["asigs"] else "", "nota": n["nota"]}


def celda_asigs(semana_datos, usuario, dia) -> list:
    """Lista de asignaciones (valores) de una celda; [] si no hay. Varios por día (v274)."""
    return _norm_cell((semana_datos.get(usuario, {}) or {}).get(dia, {}))["asigs"]


def celda_items(semana_datos, usuario, dia) -> list:
    """Asignaciones con franja horaria: [{'asig','ini','fin'}]; [] si no hay (v277).
    `ini`/`fin` vacíos = día completo."""
    return _norm_cell((semana_datos.get(usuario, {}) or {}).get(dia, {}))["items"]


TURNO_DEFAULT = ("07:00", "15:30")   # turno estándar de la cuadrilla (v277)


def franja_label(ini, fin) -> str:
    """'7:00–15:30' desde ('07:00','15:30'); '' si es día completo (sin franja)."""
    ini, fin = str(ini or "").strip(), str(fin or "").strip()
    if not ini and not fin:
        return ""

    def _h(_v):
        try:
            hh, mm = _v.split(":")
            return f"{int(hh)}:{mm}"
        except Exception:
            return _v

    return f"{_h(ini)}–{_h(fin)}" if (ini and fin) else (_h(ini) or _h(fin))


class OtroCambio(Exception):
    """v771 · El día ya no es el que la persona estaba viendo: otra persona (o unas vacaciones aprobadas) lo cambió."""


def texto_otro_cambio() -> str:
    return t("This day changed while you had it open (someone else, or approved leave). Nothing was saved: it now shows what is on "
             "the board. Make your change again.")


class SinTablero(Exception):
    """El tablero no se pudo leer o escribir: quien llama lo dice (v777 · PRA-09)."""


def con_estado(celda) -> bool:
    """¿Ese día tiene OFF, Leave…? (un estado, no una obra)."""
    return any(it["asig"] in ESTADOS for it in _norm_cell(celda)["items"])


def es_ausencia(celda) -> bool:
    """¿Lo puso una ausencia APROBADA? (su nota lleva el ID: «Annual leave · AUS-0010»). Ni se copia ni se pisa (v777)."""
    return con_estado(celda) and "AUS-" in _norm_cell(celda)["nota"]


def separa_marca(nota) -> tuple:
    """`(la marca de la ausencia, el resto de la nota)`: «Annual leave · AUS-0010 · bring the keys» → (…AUS-0010, «bring the keys»).

    ⚠️ v787 · Iban juntas en el campo «Note»: planificar a pesar de las vacaciones para varios días copiaba «Annual leave · AUS-0010» en los
    que no eran de vacaciones, y cancelarlas los vaciaba."""
    from core import ausencias as AU
    _tipos = "|".join(re.escape(c["nombre"]) for c in {**AU.TIPOS, **AU.TIPOS_EMPRESA}.values())
    m = re.search(rf"(?:(?:{_tipos})\s*·\s*)?AUS-\d+", str(nota or ""))
    if not m:
        return "", str(nota or "").strip()
    return m.group(0), " ".join(x for x in (nota[:m.start()].strip(" ·"), nota[m.end():].strip(" ·")) if x)


def guardar_persona(grupo, lunes, usuario, dias: dict, solo=None, visto: dict = None, saltados: list = None) -> tuple:
    """Escribe la semana de una persona en UNA fila (1 escritura).

    `dias` = {'lun': {'asig','nota'}, ...}. Las celdas vacías se omiten para no
    engordar el JSON.
    ⚠️ v769 · HOR-04: `solo` = los días que CAMBIAN; los demás se quedan como están AHORA en la hoja. Sin él se escribe la
    semana entera (copiar una semana sobre otra).
    v771 · PLA-02: `visto` = {día: celda} como la enseñaba la pantalla; si en la hoja ya es otra, no se escribe nada.
    ⚠️ v777 · PLA-05: con `saltados` (una lista), un día que NO es el abierto y tiene un estado se queda como está y se apunta ahí:
    «The whole week» ponía la obra encima de unas vacaciones aprobadas, sin decirlo.
    """
    if solo is None:
        return cambiar_persona(grupo, lunes, usuario, lambda _hoy: dias)

    def _cambia(celdas):
        for d, c in (visto or {}).items():
            if _norm_cell(celdas.get(d)) != _norm_cell(c):
                raise OtroCambio()
        if saltados is not None:
            saltados[:] = [d for d in solo if d not in (visto or {}) and con_estado(celdas.get(d))]
        for d in solo:
            if d in (saltados or ()):
                continue
            if d in dias:
                celdas[d] = dias[d]
            else:
                celdas.pop(d, None)
        return celdas
    return cambiar_persona(grupo, lunes, usuario, _cambia)


def cambiar_persona(grupo, lunes, usuario, cambia) -> tuple:
    """Aplica `cambia(celdas) → celdas` a la semana de una persona TAL COMO ESTÁ en la hoja, bajo su cerrojo (v769).

    ⚠️ HOR-04 (auditoría del 22/12): quien llamaba partía de `get_semana`, que es la caché. Con la caché vacía por un fallo de
    lectura —o vieja, por otra persona planificando a la vez— se escribía la semana entera encima: aprobar una ausencia
    del miércoles borraba el lunes, el martes, el jueves y el viernes."""
    w = _ws_roster()
    if w is None:
        return False, t("Google Sheets is not configured.")
    sem = lunes.isoformat() if hasattr(lunes, "isoformat") else str(lunes)
    try:
        from core import hojas
        with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
            recs = w.get_all_values()
            fila = next((i for i, r in enumerate(recs)
                         if r and str(r[1]) == str(grupo) and str(r[2]) == sem
                         and str(r[3]) == str(usuario)), None)
            try:
                _celdas = json.loads((recs[fila][4] if fila is not None and len(recs[fila]) > 4 else "") or "{}")
            except ValueError:                     # una celda estropeada a mano: como `get_semana`, vacía
                _celdas = {}
            payload = json.dumps(_compact(cambia(_celdas if isinstance(_celdas, dict) else {})), ensure_ascii=False)
            if fila is None:
                try:
                    rid = _next_id(w, "ROS")
                except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
                    return False, hojas.aviso_sin_ids()
                w.append_row([rid, str(grupo), sem, str(usuario), payload],
                             value_input_option="RAW")
            else:
                w.batch_update([{"range": _a1(fila + 1, 5), "values": [[payload]]}],
                               value_input_option="RAW")
    except OtroCambio:
        _invalidate()
        return False, texto_otro_cambio()
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, t("Saved.")


ACTIVAS_PLAN = ("In progress", "Planned")


def sin_planificar(grupo, lunes) -> dict:
    """v666 · Lo que a la semana le FALTA: obras en marcha sin nadie en el tablero y jefes de obra sin
    un solo día en la suya. `{"obras": [pid], "jefes": [(usuario, pid)], "fuera": {usuario}}` (`fuera`, v787 = de esos jefes, los
    que no vienen en toda la semana: están de vacaciones o de baja, no olvidados).

    Ciclo 1: campo000 era jefe de PRJ-0039 y PRJ-0040 sin un día en ninguna, y PRJ-0040 nació sin
    nadie («nothing was overwritten»); el Radar solo miraba choques y certificados. Una obra cuenta si
    está «In progress» o «Planned», empezó (o empieza) esta semana y no acabó antes del lunes.
    """
    from core import projects as P
    lunes = _a_date(lunes)
    if not lunes:
        return {"obras": [], "jefes": [], "fuera": set()}
    lunes = lunes_de(lunes)                       # cualquier día → el lunes de su semana (la clave del tablero)
    dom = lunes + timedelta(days=6)
    if not any(dias_empresa.es_laborable(grupo, lunes + timedelta(days=i)) for i in range(5)):
        return {"obras": [], "jefes": [], "fuera": set()}         # v785 · la semana entera cerrada: a ninguna obra le falta gente
    datos = get_semana(grupo, lunes) or {}
    tidx = trabajos_idx(grupo)
    hay = set()                                   # (usuario, pid) con algún día esta semana
    for usr in datos:
        for d in DIAS_TODOS:
            for it in celda_items(datos, usr, d):
                if it["asig"] in ESTADOS:
                    continue
                pid = proyecto_de(it["asig"], tidx)
                if pid:
                    hay.add((str(usr), pid))
    con_gente = {p for _, p in hay}
    obras, jefes = [], []
    for p in P.list_projects(grupo=grupo):
        pid = str(p.get("ID", "")).strip()
        if not pid or str(p.get("Status", "")) not in ACTIVAS_PLAN:
            continue
        ini, fin = _a_date(p.get("StartDate")), _a_date(p.get("EndDateEst"))
        if not ini or ini > dom or (fin and fin < lunes):
            continue
        if pid not in con_gente:
            obras.append(pid)
        for u in P.head_installers(p):
            if (u, pid) not in hay:
                jefes.append((u, pid))
    from core import presencia
    _foto = presencia.Foto(grupo) if jefes else None
    return {"obras": obras, "jefes": jefes,
            "fuera": {u for u in {j for j, _p in jefes} if presencia.fuera_toda(_foto, u, lunes, datos.get(u))}}


def asignaciones_dia(grupo, usuario, fecha=None) -> list:
    """TODAS las asignaciones de una persona un día (varias posibles, v274). Cada una:
    {asig, nota, proyecto_id, etiqueta, color, es_estado}. [] si no hay nada ese día.
    La `nota` es una sola por día (se repite en cada asignación).

    ⚠️ v390: el sábado y el domingo YA NO se descartan de entrada. Antes se cortaba
    por `weekday() > 4` porque la rejilla era Lun–Vie; ahora se puede planificar un
    fin de semana, y devolver [] escondería lo que alguien acaba de asignar (lo vería
    en el tablero y no en su móvil). Si no hay nada guardado, sale [] igual."""
    fecha = fecha or clock.today()
    if isinstance(fecha, datetime):
        fecha = fecha.date()
    dia = DIAS_TODOS[fecha.weekday()]
    lunes = lunes_de(fecha)
    sem = get_semana(grupo, lunes)
    raw = _norm_cell((sem.get(str(usuario), {}) or {}).get(dia, {}))
    if not raw["items"]:
        return []
    tidx = trabajos_idx(grupo)
    return [{"asig": it["asig"], "nota": raw["nota"],
             "ini": it["ini"], "fin": it["fin"],
             "proyecto_id": proyecto_de(it["asig"], tidx),
             "etiqueta": etiqueta_de(it["asig"], tidx),
             "color": color_de(it["asig"], tidx),
             "es_estado": it["asig"] in ESTADOS} for it in raw["items"]]


MAX_DIAS_CAMBIO = 31     # v678 · lo que se mueve o se quita de una vez (un mes): un error no vacía un trimestre


def cambiar_dias(grupo, usuario, desde, hasta, pid="", a_pid="", aplicar=False, hoy=None) -> tuple:
    """Quita del tablero de UNA persona sus días en una obra (o en todas), o los pasa a otra obra con las mismas horas
    (v678, H10 del ciclo 3: el Management assistant veía a installer CI 1 en una obra terminada y no podía ofrecer
    arreglarlo). `(ok, cambios | mensaje)`; `cambios` = `[{fecha, antes, despues, ausente}]`, solo los días que cambian
    (y los que se saltan por una ausencia, con `ausente`). Sin `aplicar` no escribe nada: es lo que enseña la tarjeta.

    La regla de la pantalla: solo desde HOY (lo pasado se queda como se planificó, v670), una ausencia del tablero no
    se toca nunca (su celda tampoco se puede editar en el Panel) y una escritura por semana (`guardar_persona`)."""
    from core.num import parse_date
    d0, d1 = parse_date(desde), parse_date(hasta or desde)
    if not d0 or not d1:
        return False, t("The dates could not be read.")
    if d1 < d0:
        d0, d1 = d1, d0
    hoy = hoy or clock.today(grupo)
    if d0 < hoy:
        return False, t("Only from today on: what already happened stays as it was planned.")
    if (d1 - d0).days >= MAX_DIAS_CAMBIO:
        return False, t("That is more than {n} days: change it in parts.", n=MAX_DIAS_CAMBIO)
    pid, a_pid = str(pid or "").strip(), str(a_pid or "").strip()
    if a_pid and a_pid == pid:
        return False, t("That is the same job.")
    tidx = trabajos_idx(grupo)

    def _de(asig):
        return proyecto_de(asig, tidx) or asig

    cambios, semanas = [], {}
    d = d0
    while d <= d1:
        lunes = lunes_de(d)
        if lunes not in semanas:
            semanas[lunes] = dict((get_semana(grupo, lunes).get(str(usuario), {}) or {}))
        celdas, dk = semanas[lunes], DIAS_TODOS[d.weekday()]
        c = _norm_cell(celdas.get(dk, {}))
        if any(i["asig"] in ESTADOS for i in c["items"]):
            if any(i["asig"] not in ESTADOS and (not pid or _de(i["asig"]) == pid) for i in c["items"]):
                cambios.append({"fecha": d, "antes": [], "despues": [], "ausente": True})
            d += timedelta(days=1)
            continue
        tocar = [i for i in c["items"] if (not pid or _de(i["asig"]) == pid)]
        if not tocar:
            d += timedelta(days=1)
            continue
        resto = [i for i in c["items"] if i not in tocar]
        nuevos = list(resto)
        if a_pid and a_pid not in [_de(i["asig"]) for i in resto]:
            nuevos += [{"asig": a_pid, "ini": i["ini"], "fin": i["fin"]} for i in tocar[:1]]
        cambios.append({"fecha": d, "antes": [dict(i) for i in c["items"]], "despues": [dict(i) for i in nuevos],
                        "ausente": False})
        celdas[dk] = {"items": [{"a": i["asig"], "i": i["ini"], "f": i["fin"]} for i in nuevos], "nota": c["nota"]}
        d += timedelta(days=1)
    if aplicar:
        for lunes, celdas in semanas.items():
            if not any(x["fecha"] >= lunes and x["fecha"] < lunes + timedelta(days=7) and not x["ausente"] for x in cambios):
                continue
            _suyos = [DIAS_TODOS[x["fecha"].weekday()] for x in cambios if lunes_de(x["fecha"]) == lunes and not x["ausente"]]
            ok, msg = guardar_persona(grupo, lunes, usuario, celdas, solo=_suyos)      # v769 · solo los que cambian
            if not ok:
                return False, msg
    return True, cambios


def en_obras_cerradas(datos, cerradas, tidx) -> list:
    """`[(usuario, pid, [días])]` de una semana en obras CERRADAS (`projects.ids_cerradas`), por persona y obra
    (v676, H4 del ciclo 3: installer CI 1 seguía en una obra terminada el 09/11 toda la semana y la siguiente)."""
    out = {}
    for usuario, sem in (datos or {}).items():
        for dk in DIAS_TODOS:
            for it in _norm_cell((sem or {}).get(dk, {}))["items"]:
                pid = proyecto_de(it["asig"], tidx) or (it["asig"] if str(it["asig"]) in cerradas else "")
                if pid and pid in cerradas:
                    out.setdefault((str(usuario), pid), []).append(dk)
    return [(u, pid, dias) for (u, pid), dias in out.items()]


def _sin_cerradas(celdas, cerradas, tidx) -> dict:
    """Las celdas de una persona SIN lo que es de una obra cerrada (las notas y los estados se quedan).
    v726 · ni los TRABAJOS (JOB-####): un trabajo va en SUS días; copiarlo a la semana siguiente repetiría una entrega
    que ya se hizo."""
    out = {}
    for dk, cel in (celdas or {}).items():
        c = _norm_cell(cel)
        if es_ausencia(cel):                # v777 · PLA-06: la baja de la semana pasada no es de esta
            continue
        items = [it for it in c["items"]
                 if not ((proyecto_de(it["asig"], tidx) or it["asig"]) in cerradas)
                 and not str(proyecto_de(it["asig"], tidx) or it["asig"]).startswith("JOB-")]
        if items or separa_marca(c["nota"])[1]:
            out[dk] = {"items": [{"a": it["asig"], "i": it["ini"], "f": it["fin"]} for it in items],
                       "nota": separa_marca(c["nota"])[1]}      # v787 · un día planificado a pesar de las vacaciones lleva su marca
    return out


def _es_trabajo(asig, tidx) -> bool:
    return str(proyecto_de(asig, tidx) or asig).startswith("JOB-")


def _sin_cierres(grupo, lunes, usuario, dias) -> dict:
    """Lo que se copia a esa semana, sin los días que la empresa no trabaja en ELLA (v785): copiar la del 14/12 sobre la del 21/12
    ponía a todos en obra el día de Navidad. A quien trabaja ese cierre, se le copia."""
    out = {}
    for dk, cel in (dias or {}).items():
        f = _a_date(lunes) + timedelta(days=DIAS_TODOS.index(dk)) if dk in DIAS_TODOS else None
        if not f or not dias_empresa.libra(grupo, usuario, f):
            out[dk] = cel
    return out


def mezcla_copia(origen, destino, cerradas, tidx) -> dict:
    """La semana de una persona tras copiarle encima la anterior: lo que se copia (`_sin_cerradas`), menos los días en que ya está
    de ausencia u OFF, y con los TRABAJOS que ya tenía puestos (van en sus días). La misma cuenta para escribir y para decir a
    quién se le pisa algo.

    ⚠️ v777 · PLA-06: la copia ponía a Ana de baja también esta semana (cancelar su ausencia no lo quitaba) y a Beto le cambiaba las
    vacaciones APROBADAS por la obra; los trabajos ya programados se iban del tablero y seguían «Scheduled»."""
    out = _sin_cerradas(origen, cerradas, tidx)
    for dk, cel in (destino or {}).items():
        c = _norm_cell(cel)
        if con_estado(cel) or separa_marca(c["nota"])[0]:          # v787 · también el que se planificó a pesar de sus vacaciones
            out[dk] = cel
            continue
        suyos = [it for it in c["items"] if _es_trabajo(it["asig"], tidx)]
        if suyos:
            nuevo = _norm_cell(out.get(dk))
            out[dk] = {"items": [{"a": it["asig"], "i": it["ini"], "f": it["fin"]} for it in nuevo["items"] + suyos],
                       "nota": nuevo["nota"] or c["nota"]}
    return out


def copiar_semana(grupo, lunes_origen, lunes_destino, cerradas=None) -> tuple:
    """Clona todas las asignaciones de una semana a otra (1 fila por persona).
    v676 · sin los días de obras CERRADAS (`cerradas`, de `projects.ids_cerradas`): copiar arrastraba una obra
    terminada semana a semana (H4 del ciclo 3). v777 · y sin tocar las ausencias ni los trabajos de esta (`mezcla_copia`), sobre
    lo que hay AHORA en la hoja; a quién no se le pudo guardar, se dice."""
    datos = get_semana(grupo, lunes_origen)
    if not datos:
        return False, t("The source week is empty.")
    cerradas = set(cerradas or ())
    tidx = trabajos_idx(grupo)
    n, mal = 0, []
    for usuario, dias in datos.items():
        if not _sin_cerradas(dias, cerradas, tidx):       # v726 · siempre: también quita los trabajos
            continue
        ok, _ = cambiar_persona(grupo, lunes_destino, usuario,
                                lambda hoy, _d=_sin_cierres(grupo, lunes_destino, usuario, dias): mezcla_copia(_d, hoy, cerradas, tidx))
        n += 1 if ok else 0
        mal += [] if ok else [str(usuario)]
    if mal:
        return False, t("{n} person(s) copied. The week of {l} could not be saved: copy it again.", n=n, l=", ".join(mal))
    return True, f"{n} " + t("person(s) copied.")


def _a_date(x):
    """ISO 'YYYY-MM-DD' o date/datetime → date; None si no se puede."""
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    try:
        y, m, d = str(x)[:10].split("-")
        return date(int(y), int(m), int(d))
    except Exception:
        return None


_MAX_SEMANAS = 104   # tope de seguridad (~2 años) para no auto-poblar rangos absurdos


def autopoblar_proyecto(grupo, pid, usuarios, fecha_ini, fecha_fin) -> dict:
    """Rellena el planificador con un PROYECTO (asig=PRJ-####) entre sus fechas, Lun–Vie,
    para los usuarios dados y SOLO en celdas vacías (no pisa OFF ni otro proyecto). v219.

    Eficiente: lee la hoja UNA vez y escribe en 1 `batch_update` (filas existentes) + 1
    `append_rows` (semanas nuevas), así el rango no dispara el rate limit. Devuelve
    {llenadas, ocupadas, actualizadas, nuevas, semanas}, `pasado` si la obra ya debía haber acabado, y `error` si el tablero no se
    pudo leer o escribir (v777 · PRA-09: con un 429 devolvía ceros, igual que «no había nada que hacer», y nadie lo decía).

    ⚠️ v644 · Desde HOY: lo que ya pasó es historia. Asignar a alguien a una obra empezada llenaba sus
    semanas pasadas (con PRJ-0034, del 14/09 al 29/10 en un 03/11), y el tablero decía que estuvo
    planificado días en que nadie lo planificó; Compliance lo compara con lo fichado."""
    vacio = {"llenadas": 0, "ocupadas": 0, "actualizadas": 0, "nuevas": 0, "semanas": 0}
    if not usuarios or not pid:
        return vacio
    w = _ws_roster()
    if w is None:
        return {**vacio, "error": True}
    ini, fin = _a_date(fecha_ini), _a_date(fecha_fin)
    if not ini or not fin or fin < ini:
        return vacio
    _hoy = clock.today(grupo)
    if fin < _hoy:
        return {**vacio, "pasado": True}
    ini = max(ini, _hoy)
    usuarios = [str(u) for u in usuarios]

    semanas = []
    lun = lunes_de(ini)
    while lun <= fin and len(semanas) < _MAX_SEMANAS:
        semanas.append(lun)
        lun = lun + timedelta(days=7)

    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = w.get_all_values()
        except Exception as e:
            logger.warning("autopoblar_proyecto: el tablero no se pudo leer: %s", e)
            return {**vacio, "error": True}
        existentes = {}                       # (semana, usuario) -> (row_idx0, datos)
        for i, r in enumerate(vals):
            if i == 0:                        # cabecera
                continue
            r = list(r) + [""] * (5 - len(r))
            if str(r[1]) != str(grupo):
                continue
            try:
                d = json.loads(r[4] or "{}")
            except Exception:
                d = {}
            existentes[(str(r[2]), str(r[3]))] = (i, d)

        llenadas = ocupadas = 0
        updates, nuevas = [], []
        # ⚠️ v581 · el MAYOR ID en uso, no el número de filas: con `len(vals)`, dos filas
        # borradas (o dos IDs saltados por `_next_id`) hacían que el siguiente ROS- cayera
        # sobre uno que EXISTE. Los IDs se ponen abajo, todos de una vez.
        next_n = 0
        for _r in vals[1:]:
            _rid = str(_r[0] if _r else "")
            if _rid.startswith("ROS-"):
                try:
                    next_n = max(next_n, int(_rid.split("-")[1]))
                except Exception:
                    pass
        for lu in semanas:
            sem = lu.isoformat()
            # ⚠️ Los días extra (sáb/dom) NO se rellenan por defecto: la semana normal es
            # de cinco días y auto-poblar el fin de semana convertiría la excepción en
            # norma, llenando los sábados de todo el mundo (v390). Pero si en ESA semana
            # ya hay alguien trabajando ese día, la cuadrilla sí trabaja ese día y dejar
            # al recién asignado fuera obligaría a añadirlo a mano, persona por persona.
            # La condición sale del DATO, no de una preferencia que haya que mantener.
            _dias_sem = list(DIAS) + [
                d for d in DIAS_EXTRA
                if any(_norm_cell((dat or {}).get(d))["items"]
                       for (s, _u), (_i, dat) in existentes.items() if s == sem)]
            for u in usuarios:
                idx0, datos = existentes.get((sem, u), (None, {}))
                datos = dict(datos)
                cambiado = False
                for dk in _dias_sem:
                    fdia = lu + timedelta(days=DIAS_TODOS.index(dk))
                    if fdia < ini or fdia > fin:
                        continue
                    # v785 · ni el día que la empresa no trabaja (salvo a quien sí trabaja en él): el 25/12 salía en la obra
                    if dias_empresa.libra(grupo, u, fdia):
                        continue
                    cell = _norm_cell(datos.get(dk))
                    if cell["asigs"]:
                        if str(pid) not in cell["asigs"]:
                            ocupadas += 1     # ya tiene asignación(es): no se pisa (solo vacías)
                        continue
                    # ⚠️ v777 · PLA-10: con SU nota («doctor 10:00»): un día que solo tenía nota la perdía
                    datos[dk] = {"items": [{"a": str(pid), "i": "", "f": ""}], "nota": cell["nota"]}
                    llenadas += 1
                    cambiado = True
                if not cambiado:
                    continue
                payload = json.dumps(_compact(datos), ensure_ascii=False)
                if idx0 is not None:
                    updates.append({"range": _a1(idx0 + 1, 5), "values": [[payload]]})
                else:
                    nuevas.append(["", str(grupo), sem, str(u), payload])

        if nuevas:
            from core import hojas
            # ⚠️ v768 · A16: sin el `except` de los `max + k` (sin la reserva de v654): `siguientes_ids_libres` tiene su red
            _ids = hojas.siguientes_ids_libres("ROS-", next_n, len(nuevas), propia=ROSTER_SHEET)
            for _f, _rid in zip(nuevas, _ids):
                _f[0] = _rid
        try:
            if updates:
                w.batch_update(updates, value_input_option="RAW")
            if nuevas:
                w.append_rows(nuevas, value_input_option="RAW")
        except Exception as e:
            logger.warning("autopoblar_proyecto: %s", e)
            return {**vacio, "error": True}
    _invalidate()
    return {"llenadas": llenadas, "ocupadas": ocupadas,
            "actualizadas": len(updates), "nuevas": len(nuevas), "semanas": len(semanas)}


def anadir_trabajo(grupo, jid, usuarios, fecha_ini, fecha_fin, h_ini="", h_fin="", quitar_desde=None) -> dict:
    """v726 · Pone un TRABAJO en el tablero de esas personas esos días, con su franja, AÑADIÉNDOLO a lo que ya tengan
    (una entrega de 13:00 a 16:00 cabe en un día de obra: el día pasa a tener dos asignaciones, como un día doble de
    v274). Lunes a viernes, y el sábado o el domingo solo si el trabajo empieza o acaba en él. Desde HOY (v644).
    Lee la hoja UNA vez y escribe en 1 `batch_update` + 1 `append_rows`. → {añadidas, ya, actualizadas, nuevas}, y `error` si no se
    pudo leer o escribir.

    ⚠️ v777 · PLA-08: `quitar_desde` (reprogramar) quita ANTES lo que ese trabajo tuviera desde esa fecha, a quien sea, en la MISMA
    escritura. Eran dos: se quitaban los días viejos, la segunda lectura daba un 429 y el trabajo se quedaba fuera del tablero con
    «Job scheduled.» en pantalla."""
    vacio = {"anadidas": 0, "ya": 0, "actualizadas": 0, "nuevas": 0}
    ini, fin = _a_date(fecha_ini), _a_date(fecha_fin) or _a_date(fecha_ini)
    if not usuarios or not jid or not ini or not fin or fin < ini:
        return vacio
    w = _ws_roster()
    if w is None:
        return {**vacio, "error": True}
    _hoy = clock.today(grupo)
    if fin < _hoy and quitar_desde is None:
        return vacio
    ini0, ini = ini, max(ini, _hoy)
    usuarios = [str(u) for u in usuarios]
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = w.get_all_values()
        except Exception as e:
            logger.warning("anadir_trabajo: el tablero no se pudo leer: %s", e)
            return {**vacio, "error": True}
        existentes, next_n = {}, 0
        for i, r in enumerate(vals):
            if i == 0:
                continue
            r = list(r) + [""] * (5 - len(r))
            if str(r[0]).startswith("ROS-"):
                try:
                    next_n = max(next_n, int(str(r[0]).split("-")[1]))
                except Exception:
                    pass
            if str(r[1]) != str(grupo):
                continue
            try:
                d = json.loads(r[4] or "{}")
            except Exception:
                d = {}
            existentes[(str(r[2]), str(r[3]))] = (i, d)
        dias = []
        f = ini
        while f <= fin and len(dias) < MAX_DIAS_CAMBIO:
            if dias_empresa.es_laborable(grupo, f) or f in (ini0, fin):      # v785 · un festivo, como el fin de semana
                dias.append(f)
            f += timedelta(days=1)
        anadidas = ya = 0
        updates, nuevas, tocadas = [], [], {}
        if quitar_desde is not None:
            for (sem, u), (idx0, datos) in existentes.items():
                _sin, _tq = _sin_asignacion(datos, jid, sem, quitar_desde)
                if _tq:
                    tocadas[(sem, u)] = [idx0, _sin, True]
        for u in usuarios:
            for f in dias:
                sem = lunes_de(f).isoformat()
                dk = DIAS_TODOS[f.weekday()]
                if (sem, u) not in tocadas:
                    idx0, datos = existentes.get((sem, u), (None, {}))
                    tocadas[(sem, u)] = [idx0, dict(datos), False]
                ent = tocadas[(sem, u)]
                cell = _norm_cell(ent[1].get(dk))
                if str(jid) in cell["asigs"]:
                    ya += 1
                    continue
                items = [{"a": it["asig"], "i": it["ini"], "f": it["fin"]} for it in cell["items"]]
                items.append({"a": str(jid), "i": str(h_ini or ""), "f": str(h_fin or "")})
                ent[1][dk] = {"items": items, "nota": cell["nota"]}
                ent[2] = True
                anadidas += 1
        for (sem, u), (idx0, datos, cambiado) in tocadas.items():
            if not cambiado:
                continue
            payload = json.dumps(_compact(datos), ensure_ascii=False)
            if idx0 is not None:
                updates.append({"range": _a1(idx0 + 1, 5), "values": [[payload]]})
            else:
                nuevas.append(["", str(grupo), sem, u, payload])
        if nuevas:
            from core import hojas
            # ⚠️ v768 · A16: sin el `except` de los `max + k` (sin la reserva de v654): `siguientes_ids_libres` tiene su red
            _ids = hojas.siguientes_ids_libres("ROS-", next_n, len(nuevas), propia=ROSTER_SHEET)
            for _f, _rid in zip(nuevas, _ids):
                _f[0] = _rid
        try:
            if updates:
                w.batch_update(updates, value_input_option="RAW")
            if nuevas:
                w.append_rows(nuevas, value_input_option="RAW")
        except Exception as e:
            logger.warning("anadir_trabajo: %s", e)
            return {**vacio, "error": True}
    _invalidate()
    return {"anadidas": anadidas, "ya": ya, "actualizadas": len(updates), "nuevas": len(nuevas)}


def _dia_de_fila(semana, dk):
    """La fecha de la celda `dk` de la fila de la semana `semana` (ISO), o None si no se puede leer."""
    lun = _a_date(semana)
    if lun is None or dk not in DIAS_TODOS:
        return None
    return fecha_de_dia(lun, dk)


def dias_desde(grupo, pid, desde) -> dict:
    """{usuario: nº de días} que el tablero tiene a la obra desde `desde` (incluido) (v670: lo que se libera al
    cancelar o pausar una obra, H18 del ciclo 2). Lee de la caché: es para enseñar, no para escribir."""
    out = {}
    for r in _roster_records():
        if str(r.get("Group", "")) != str(grupo):
            continue
        try:
            datos = json.loads(r.get("DataJSON") or "{}")
        except Exception:
            continue
        for dk, cel in (datos or {}).items():
            _f = _dia_de_fila(r.get("Week"), dk)
            if _f is not None and _f >= desde and str(pid) in _norm_cell(cel)["asigs"]:
                u = str(r.get("User", ""))
                out[u] = out.get(u, 0) + 1
    return out


def _sin_asignacion(datos, pid, semana, desde=None) -> tuple:
    """(las celdas de una fila sin esa obra o trabajo, cuántos días se quitaron). Desde `desde`, si se da: el pasado se queda."""
    out, n = dict(datos or {}), 0
    for dk in list(out):
        if desde is not None:
            _f = _dia_de_fila(semana, dk)
            if _f is None or _f < desde:
                continue
        c = _norm_cell(out.get(dk))
        if str(pid) in c["asigs"]:
            rest = [it for it in c["items"] if it["asig"] != str(pid)]
            if rest or c["nota"].strip():
                out[dk] = {"items": [{"a": it["asig"], "i": it["ini"], "f": it["fin"]} for it in rest], "nota": c["nota"]}
            else:
                out.pop(dk)
            n += 1
    return out, n


def limpiar_proyecto(grupo, pid, usuarios=None, desde=None):
    """Quita del planificador TODAS las celdas asignadas a un proyecto (para cuando se
    desasigna a alguien). Si `usuarios` se da, solo esas personas. 1 `batch_update`. v219.
    v670 · con `desde` (una fecha), solo los días a partir de ella: al cancelar o pausar una obra el pasado se queda
    como estaba planificado (H18 del ciclo 2).
    ⚠️ v777 · PRA-09: → cuántos días quitó, o **None** si el tablero no se pudo leer o escribir. Devolvía 0: «0 day(s) freed», con su
    tic verde, y todos seguían planificados. Quien llama lo DICE."""
    if not pid:
        return 0
    w = _ws_roster()
    if w is None:
        return None
    us = set(str(u) for u in usuarios) if usuarios else None
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = w.get_all_values()
        except Exception as e:
            logger.warning("limpiar_proyecto: el tablero no se pudo leer: %s", e)
            return None
        updates, quitadas = [], 0
        for i, r in enumerate(vals):
            if i == 0:
                continue
            r = list(r) + [""] * (5 - len(r))
            if str(r[1]) != str(grupo):
                continue
            if us is not None and str(r[3]) not in us:
                continue
            try:
                datos = json.loads(r[4] or "{}")
            except Exception:
                continue
            datos, _nq = _sin_asignacion(datos, pid, r[2], desde)
            quitadas += _nq
            if _nq:
                updates.append({"range": _a1(i + 1, 5),
                                "values": [[json.dumps(_compact(datos), ensure_ascii=False)]]})
        try:
            if updates:
                w.batch_update(updates, value_input_option="RAW")
        except Exception as e:
            logger.warning("limpiar_proyecto: %s", e)
            return None
    _invalidate()
    return quitadas


def poner_ausencias(grupo, ausencias, quitar=False) -> tuple:
    """Pone (o retira) MUCHAS ausencias en el tablero: una lectura y una escritura (v785). (ok, días tocados | mensaje).

    Un cierre de dos semanas de 13 personas eran 26 lecturas y 26 escrituras con `cambiar_persona` (una por persona y semana), y el
    techo de Google es de 60 por minuto para TODOS. La regla de cada celda es la de siempre, `ausencias.marca_dia`."""
    from core import ausencias as AU
    if not ausencias:
        return True, 0
    w = _ws_roster()
    if w is None:
        return False, t("Google Sheets is not configured.")
    from core import hojas
    with hojas.cerrojo(w):
        try:
            existentes, mx = _filas_del_grupo(w, grupo)
        except Exception as e:
            logger.warning("poner_ausencias: el tablero no se pudo leer: %s", e)
            return False, str(e)
        tocadas, n = {}, 0
        for a in ausencias:
            u = str(a.get("User", ""))
            for d in AU.dias_del_rango(a.get("From"), a.get("To"), incluir_findes=True):
                k = (lunes_de(d).isoformat(), u)
                idx0, datos = tocadas.get(k) or existentes.get(k) or (None, {})
                datos = dict(datos)
                if AU.marca_dia(datos, d, a, quitar):
                    tocadas[k] = (idx0, datos)
                    n += 1
        try:
            _guardar_filas(w, grupo, tocadas, mx)
        except Exception as e:
            logger.warning("poner_ausencias: %s", e)
            return False, str(e)
    _invalidate()
    return True, n


def liberar_dias(grupo, fechas, excepto=()) -> tuple:
    """Quita el TRABAJO asignado en esas fechas a todos (un festivo), en una lectura y una escritura (v785). (ok, asignaciones que
    quitó | mensaje). Lo que no es trabajo (una ausencia, una formación) y las notas se quedan; quien esté en `excepto`, igual."""
    fechas = sorted(set(fechas or ()))
    if not fechas:
        return True, 0
    w = _ws_roster()
    if w is None:
        return False, t("Google Sheets is not configured.")
    from core import hojas
    with hojas.cerrojo(w):
        try:
            existentes, mx = _filas_del_grupo(w, grupo)
        except Exception as e:
            logger.warning("liberar_dias: el tablero no se pudo leer: %s", e)
            return False, str(e)
        tocadas, n = {}, 0
        for (sem, u), (idx0, datos) in existentes.items():
            if u in excepto:
                continue
            _nuevos, _suyas = dict(datos), 0
            for f in fechas:
                if lunes_de(f).isoformat() != sem:
                    continue
                dk = DIAS_TODOS[f.weekday()]
                c = _norm_cell(_nuevos.get(dk))
                trabajo = [it for it in c["items"] if it["asig"] not in ESTADOS]
                if trabajo:
                    _suyas += len(trabajo)
                    _nuevos[dk] = {"items": [{"a": it["asig"], "i": it["ini"], "f": it["fin"]} for it in c["items"]
                                             if it["asig"] in ESTADOS], "nota": c["nota"]}
            if _suyas:
                tocadas[(sem, u)] = (idx0, _nuevos)
                n += _suyas
        try:
            _guardar_filas(w, grupo, tocadas, mx)
        except Exception as e:
            logger.warning("liberar_dias: %s", e)
            return False, str(e)
    _invalidate()
    return True, n


def _filas_del_grupo(w, grupo) -> tuple:
    """`({(semana, usuario): (posición, celdas)}, el mayor ROS-)` leyendo la hoja de AHORA. LANZA si no se puede leer."""
    existentes, mx = {}, 0
    for i, r in enumerate(w.get_all_values()):
        if i == 0:
            continue
        r = list(r) + [""] * (5 - len(r))
        if str(r[0]).startswith("ROS-") and str(r[0])[4:].isdigit():
            mx = max(mx, int(str(r[0])[4:]))
        if str(r[1]) != str(grupo):
            continue
        try:
            d = json.loads(r[4] or "{}")
        except Exception:
            d = {}
        existentes[(str(r[2]), str(r[3]))] = (i, d)
    return existentes, mx


def _guardar_filas(w, grupo, tocadas, mx) -> None:
    """Escribe las filas tocadas, `{(semana, usuario): (posición | None, celdas)}`, en una escritura (dos si hay filas nuevas)."""
    from core import hojas
    updates, nuevas = [], []
    for (sem, u), (idx0, datos) in tocadas.items():
        payload = json.dumps(_compact(datos), ensure_ascii=False)
        if idx0 is not None:
            updates.append({"range": _a1(idx0 + 1, 5), "values": [[payload]]})
        else:
            nuevas.append(["", str(grupo), sem, u, payload])
    if nuevas:
        for f, rid in zip(nuevas, hojas.siguientes_ids_libres("ROS-", mx, len(nuevas), propia=ROSTER_SHEET)):
            f[0] = rid
    if updates:
        w.batch_update(updates, value_input_option="RAW")
    if nuevas:
        w.append_rows(nuevas, value_input_option="RAW")
