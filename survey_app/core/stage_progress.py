# -*- coding: utf-8 -*-
"""Avance por ACTIVIDAD: el nivel de abajo del catálogo de etapas (v514).

## Qué cambia

Hasta v513 el avance de cada etapa se **tecleaba**: el campo movía un porcentaje en una
rejilla. Con el catálogo de v512 eso deja de tener sentido — una etapa no es una cosa,
son entre 3 y 24 actividades concretas, y «¿cuánto va de Car Assembly?» no se contesta
con una intuición sino diciendo **qué se hizo**.

Aquí se guarda eso: qué actividades se han acreditado, y cuánto de cada una.

    avance de la etapa = Σ(peso de la actividad × su %) / Σ(peso de sus actividades)

## ⚠️ La hoja es DISPERSA, y es lo que hace esto viable

Solo hay fila para lo que se ha acreditado. Una obra de instalación tiene **143
actividades**: crearlas todas al dar de alta serían 143 escrituras por obra, un libro
con miles de filas vacías y una pantalla imposible de mirar. La lista completa ya vive
en el catálogo (`stages.plan_de`), que no cuesta nada; la hoja solo lleva lo que pasó.

## ⚠️ El número sigue viviendo en `Activities.Progress`

Lo tentador era calcular el avance de la etapa al vuelo y no guardarlo. Sería un
segundo número diciendo lo mismo que la rejilla, y de los dos saldría una cifra distinta
en cuanto alguien tocara una (regla v361). Peor: **todo lo de abajo lee
`Activities.Progress`** — `compute_avance`, la curva S real, el SPI, la cadena de v500,
la línea base de v501 y, al final del todo, la reclamación que se cobra (v507/v510).

Así que al acreditar una actividad se **recalcula su etapa y se escribe ahí**. Lo que
cambia no es dónde está el dato: es **quién lo escribe**. Las reglas de esa escritura
—las fechas reales de inicio y fin que se ponen solas (v162)— son las de
`projects._lote_avance`, las mismas de la rejilla vieja: no se duplican. ⚠️ v528 · Lo que
ya no se reusa es el camino de `save_field_progress`, que leía y escribía cada hoja por
separado; ver `acreditar`.

## ⚠️ Solo para obras con plan sellado

Una obra anterior a v512 no tiene `StagePlanJSON`, así que no hay contra qué catálogo
acreditar. Se dice y no se hace, en vez de inventar un plan por su tipo: adivinarlo
reescribiría el cronograma de una obra en curso sin que nadie lo pidiera.
"""
import logging

import streamlit as st

from core import clock, timeclock
from core.num import col_letter as _col_letter
from core.num import num as _num

from core.i18n import t
logger = logging.getLogger(__name__)

SHEET = "StageProgress"
# ⚠️ v525 · `WorkDate` AL FINAL (v363): el DÍA en que se hizo el trabajo, que no es el día
# en que se registró (`Updated`). Un parte del lunes confirmado el jueves se hizo el lunes,
# y de aquí salen las fechas reales de la etapa — la curva S real y el historial.
HEADERS = ["ID", "Group", "ProjectID", "StageOrder", "Activity", "Pct",
           "Note", "Source", "UpdatedBy", "Updated", "WorkDate",
           # ⚠️ v695 · D2 del ciclo 6: las PLANTAS hechas de una actividad por plantas a medias («3,4»). Al final.
           "Levels"]

# De dónde salió el crédito. Por ahora solo a mano; el parte diario en texto añadirá
# el suyo, y entonces poder distinguirlos es lo que permite medir si acierta.
MANUAL = "manual"
# v523 · Confirmado por el usuario desde las propuestas de un parte (la nota lleva el ID
# del parte). ⚠️ El mismo texto que `parte_propuestas.ORIGEN`: lo vigila `verif_v523`.
PARTE = "log"


def _fecha_trabajo(fecha, grupo) -> str:
    """El DÍA en que se hizo el trabajo, `YYYY-MM-DD` (v525): el del parte, o hoy.

    ⚠️ Una fecha que no se entiende cae en HOY, y una del FUTURO también: una fecha real
    posterior a hoy dibujaría en la curva avance que todavía no ha pasado.
    ⚠️ «Hoy» sale del MISMO `clock.now(grupo).strftime` que el sello `Updated` de
    `acreditar`: dos relojes distintos podrían discrepar justo a medianoche.
    """
    # ⚠️ v767 · A15: la fecha por `num.parse_date` (día primero). Un «03/12/2026» no casaba con el patrón ISO y caía
    # en HOY: el avance se apuntaba al día equivocado. (Hoy, del `strftime` de `clock.now`, como antes.)
    from core.num import parse_date as _pdt
    hoy = _pdt(clock.now(grupo).strftime("%Y-%m-%d"))
    _d = _pdt(fecha)
    if _d is None:
        return hoy.isoformat()
    return min(_d, hoy).isoformat()


def _fecha_de(r) -> str:
    """El día de trabajo de un crédito GUARDADO: su `WorkDate`; si es anterior a v525 y no
    lo tiene, el día en que se registró (`Updated`) — que es lo que valía entonces."""
    from core.num import parse_date as _pdt       # v767 · A15: día primero, como toda fecha de la hoja
    for k in ("WorkDate", "Updated"):
        _d = _pdt((r or {}).get(k))
        if _d:
            return _d.isoformat()
    return ""


def acreditado(pid) -> dict:
    """`{(orden, actividad): pct}` de lo acreditado en la obra — para quien tenga que
    cruzar propuestas con lo ya hecho (`parte_propuestas`) sin volver a pedirlo."""
    return _mapa(pid)


def de_parte(pid, log_id, propuestas=None) -> list:
    """Lo que se acreditó desde ESE parte (y sigue acreditado). ⚠️ v772 · CAM-13: con las `propuestas` que guarda el propio parte
    (lo marcado al confirmarlo), y no solo por la nota del crédito: una actividad por plantas tiene UNA fila, y el parte del día
    siguiente ponía la suya: el primero pasaba a decir «0 activities credited from this log»."""
    vivos = [r for r in creditos(pid) if _num(r.get("Pct")) > 0]
    suyos = [r for r in vivos if str(r.get("Source", "")) == PARTE and str(r.get("Note", "")) == str(log_id)]
    try:
        import json
        _m = ((json.loads(propuestas or "{}").get("destinos") or {}).get(str(pid)) or {}).get("marcadas")
        marcadas = {(int(o), str(a)) for o, a in _m} if isinstance(_m, list) else set()
    except Exception:
        marcadas = set()
    _ya = {id(r) for r in suyos}
    return suyos + [r for r in vivos if id(r) not in _ya and (int(_num(r.get("StageOrder"))), str(r.get("Activity", ""))) in marcadas]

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
        logger.warning("stage_progress: no se pudo abrir %s: %s", SHEET, e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: con ellas cae a `get_sheet`, que CREA la hoja — un lector que
    escribe (regla v145). La crea la primera acreditación."""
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
        logger.warning("stage_progress._invalidate: %s", e)


# ═════════════════════════════════════════════════════════════════
# Lecturas
# ═════════════════════════════════════════════════════════════════
def creditos(pid, etapa=None) -> list:
    """Lo acreditado en esa obra (o solo en esa etapa)."""
    out = [r for r in _records() if str(r.get("ProjectID", "")) == str(pid)]
    if etapa is not None:
        out = [r for r in out if int(_num(r.get("StageOrder"))) == int(_num(etapa))]
    return out


def _mapa(pid) -> dict:
    """`{(orden, actividad): pct}` de lo acreditado. Un índice para no recorrer N veces."""
    return {(int(_num(r.get("StageOrder"))), str(r.get("Activity", ""))):
            max(0.0, min(100.0, _num(r.get("Pct")))) for r in creditos(pid)}


def plan_de_obra(prj) -> list:
    """El menú de etapas y actividades de ESTA obra, según su plan sellado.

    ⚠️ Lista vacía si la obra no tiene plan (anterior a v512). No se deduce del tipo:
    inventarlo reescribiría el cronograma de una obra en curso.
    """
    from core import projects as P
    from core import stages as S
    pl = P.plan_etapas(prj)
    if not pl:
        return []
    return S.plan_de(pl.get("tipo") or str((prj or {}).get("Type", "")),
                     pl.get("condicionales") or (),
                     pl.get("pct_ripout"))


def _ver_actual() -> str:
    """La versión del catálogo de hoy. Import perezoso: `stages` es hoja y no hay
    ninguna razón para atarlo al import de este módulo."""
    from core import stages as S
    return S.VERSION


def version_desfasada(prj) -> str:
    """La versión del plan de la obra si NO es la del catálogo de hoy, o `""`.

    ⚠️ Esto tapa un hueco real de v512. El plan sella la **versión** del juego de pesos,
    pero hoy el catálogo vive en el código y solo hay UNA versión: nada impide añadir
    una etapa mañana y que `plan_de_obra` devuelva, para una obra creada ayer, un menú
    distinto del que tenía. Los créditos se colgarían de la etapa equivocada —los
    órdenes se desplazan— y el avance saldría mal **sin un solo error**.

    Hasta que existan juegos de pesos guardados de verdad, lo honesto es **detectarlo y
    negarse a escribir**, no calcular sobre un menú que no es el suyo. Leer y mostrar sí
    se permite: esconder la obra sería peor que enseñarla con un aviso.
    """
    from core import projects as P
    from core import stages as S
    _v = str(P.plan_etapas(prj).get("version", "") or "")
    return _v if (_v and _v != S.VERSION) else ""


def _sobre(plan, mapa) -> list:
    """El plan con lo acreditado superpuesto. **La única forma de cruzarlos.**

    ⚠️ Existe para que la pantalla y el recálculo de `acreditar` usen exactamente el
    mismo cruce. Dos maneras de mezclar catálogo y créditos acabarían enseñando un
    porcentaje y guardando otro (regla v361).
    """
    from core import stages as S
    out = []
    for i, e in enumerate(plan or [], start=1):
        _acts = [{**a, "pct": (mapa or {}).get((i, a["nombre"]), 0.0)}
                 for a in e["actividades"]]
        # ⚠️ v519 · Las INFORMATIVAS van en su PROPIA clave, nunca dentro de
        # `actividades`. Esa es toda la garantía de que no mueven el avance: `avance_de`
        # recibe `_acts` y nada más, así que aunque estén marcadas no llegan a la fórmula
        # — ni a la curva S, ni al SPI, ni a la reclamación, que leen lo que de aquí sale.
        _info = [{"nombre": n, "pct": (mapa or {}).get((i, n), 0.0)}
                 for n in S.informativas(e.get("pista"), e.get("numero"))]
        out.append({**e, "orden": i, "actividades": _acts, "informativas": _info,
                    "pct": avance_de(_acts)})
    return out


def detalle(pid, prj) -> list:
    """Las etapas de la obra con sus actividades y lo acreditado en cada una.

    Es lo que pinta la pantalla: la lista COMPLETA sale del catálogo (no cuesta nada) y
    encima se superpone lo poco que hay en la hoja.
    """
    return _sobre(plan_de_obra(prj), _mapa(pid))


def avance_de(actividades) -> float:
    """El % de una etapa a partir de sus actividades. **La única fórmula.**

    ⚠️ Pondera por el peso de cada actividad, no por cuántas hay: terminar «Install
    motor bedplate» (17% de su etapa) no vale lo mismo que «Seal penetrations» (12%).
    Y divide por la suma de los pesos PRESENTES, así que es escala-invariante igual que
    `projects.compute_avance` — si un día se añade una actividad, el % se recalcula solo
    en vez de bajar de golpe.
    """
    tot = sum(_num(a.get("peso_en_etapa")) for a in (actividades or []))
    if tot <= 0:
        return 0.0
    acc = sum(_num(a.get("peso_en_etapa")) * _num(a.get("pct")) for a in actividades)
    return round(acc / tot, 1)


# ═════════════════════════════════════════════════════════════════
# Escritura
# ═════════════════════════════════════════════════════════════════
def _indice(recs, pid) -> tuple:
    """De la hoja leída FRESCA: `({clave: fila}, {clave: pct}, {clave: día de trabajo})`
    de lo acreditado en la obra, con `clave = (orden, actividad)`.

    ⚠️ Decidir DÓNDE escribir con una caché es como se corrompen los datos (v323). Y el
    avance que se recalcula sale de aquí también, no de la caché de la pantalla: con dos
    personas acreditando la misma obra en menos de 120 s, la caché no vería lo del otro y
    la etapa se reescribiría con un % MENOR del que tiene.
    ⚠️ Con filas repetidas —no debería haberlas—, la fila es la PRIMERA (donde escribía
    `_fila` hasta v527) y el % y el día, la ÚLTIMA (lo que enseña `_mapa`).
    """
    filas, pct, dias = {}, {}, {}
    for i, r in enumerate(recs or []):
        if str(r.get("ProjectID", "")) != str(pid):
            continue
        k = (int(_num(r.get("StageOrder"))), str(r.get("Activity", "")))
        filas.setdefault(k, i + 2)
        pct[k] = max(0.0, min(100.0, _num(r.get("Pct"))))
        dias[k] = _fecha_de(r)
    return filas, pct, dias


def actividad_de(plan, acts, alias=None) -> dict:
    """v772 · PRA-01: `{nº de la etapa en el plan: su posición en acts}` · Qué actividad del cronograma es cada etapa.

    ⚠️ Por su NOMBRE. El crédito va por el número de la etapa en el catálogo (3 = Plumbing & Survey) y se escribía en la actividad que
    tuviera ese Orden: al renumerar la tabla («Change the number to reorder»), «Plumbing & Survey» entera subía «Car Assembly», el doble
    de peso, y eso es lo que se certifica y se cobra. Una actividad RENOMBRADA se reconoce por su número si nadie más la reclama: su
    nombre no es el de otra etapa y su peso sigue siendo el de esta (sin mirar el peso, una añadida después heredaba el 14 de la
    borrada y se llevaba su avance). Si no hay ninguna, la etapa no sale: quien escribe lo dice y no escribe.
    `alias` = {nombre de hoy: nombre de antes}, para una obra que aún lleva el de un catálogo anterior."""
    def _n(x):
        return " ".join(str(x or "").split()).casefold()
    libres = {}
    for i, a in enumerate(acts or []):
        libres.setdefault(_n(a.get("Name")), []).append(i)
    alias = {_n(k): _n(v) for k, v in (alias or {}).items()}
    nombres = {_n(e.get("nombre")) for e in plan or []} | set(alias.values())
    out = {}
    for o, e in enumerate(plan or [], start=1):
        k = _n(e.get("nombre"))
        hay = libres.get(k) or libres.get(alias.get(k, "")) or []
        if hay:
            out[o] = hay.pop(0)
    usadas = set(out.values())
    for o, e in enumerate(plan or [], start=1):
        if o in out:
            continue
        for i, a in enumerate(acts or []):
            if (i not in usadas and int(_num(a.get("Order"))) == o and _n(a.get("Name")) not in nombres
                    and abs(_num(a.get("Weight")) - _num(e.get("peso"))) < 0.051):
                out[o] = i
                usadas.add(i)
                break
    return out


def _sin_actividad(plan, etapas) -> str:
    return t("The schedule of this project has no activity for: {l}. It was deleted, or renamed with another weight. Nothing was "
             "saved: the office can add it back (or give it its name) in the project's Data.",
             l=", ".join("«%s»" % plan[o - 1]["nombre"] for o in etapas))


def desfasadas(pid, prj) -> list:
    """v770 · DAT-06: `[(orden, % de sus actividades, % guardado en la obra)]` de las etapas que NO coinciden. Pasa si falló la
    segunda escritura de un guardado: el crédito está, la etapa sale al 100 % en la lista y la obra sigue en 0 %; y «Save
    stage» decía «Nothing changed», porque las casillas ya estaban marcadas."""
    from core import projects as P
    _acts = P.list_activities(pid)
    _guardado = {o: _num(_acts[i].get("Progress")) for o, i in actividad_de(plan_de_obra(prj), _acts).items()}     # v772 · por su nombre
    return [(e["orden"], _num(e["pct"]), _guardado[e["orden"]]) for e in detalle(pid, prj)
            if e["orden"] in _guardado and abs(_num(e["pct"]) - _guardado[e["orden"]]) > 0.11]


def acreditar(pid, grupo, prj, creditos_nuevos, quien="", origen=MANUAL, fecha=None, recalcular=()) -> tuple:
    """Acredita actividades y **recalcula las etapas que tocan**.

    `creditos_nuevos` = `[{'etapa': orden, 'actividad': nombre, 'pct': 0-100, 'nota': ''}]`
    `fecha` (v525) = el día en que se HIZO el trabajo (el del parte); sin ella, hoy.
    `recalcular` (v770) = etapas que se vuelven a calcular aunque no cambie ningún crédito (`desfasadas`).

    ⚠️ Solo toca las etapas mencionadas. Recalcular todas escribiría de nuevo filas que
    nadie movió, y cada reescritura es una oportunidad de pisar algo (el criterio del
    guardado parcial de v499/v502).

    ## ⚠️ v528 · Tres hojas, una lectura y una escritura
    Guardar tocaba `StageProgress`, `Activities` y `Projects` por separado: ~9 llamadas a
    Google y 7-8 s en producción (~1 s cada una desde el Cloud). Las tres viven en el
    mismo libro, así que se leen FRESCAS en UNA llamada y se escribe todo en OTRA; solo
    las filas NUEVAS van aparte, con `append_rows`, porque es lo único que hace sitio al
    final de la hoja sin pisar a nadie. Las reglas de fechas de `Activities` siguen
    siendo UNA sola (`projects._lote_avance`, la misma que usa la rejilla vieja).
    """
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    _plan = plan_de_obra(prj)
    if not _plan:
        return False, t("This project has no stage plan, so there is nothing to credit "
                        "against. It was created before the stage catalogue existed.")
    # ⚠️ Si el catálogo cambió desde que nació la obra, su menú de hoy NO es el suyo:
    # los órdenes se desplazan y el crédito se colgaría de otra etapa, sin error.
    _vieja = version_desfasada(prj)
    if _vieja:
        return False, t("This project was planned with stage catalogue {a}, and the current "
                        "one is {b}. Crediting against a different catalogue would put "
                        "the work on the wrong stage.", a=_vieja, b=_ver_actual())
    # ⚠️ Lo que no está en el catálogo de ESTA obra no se acredita: sería avance que no
    # cuenta para ningún denominador, o sea un número que no se puede explicar.
    _validas = {(i, a["nombre"]) for i, e in enumerate(_plan, start=1)
                for a in e["actividades"]}
    # ⚠️ v519 · Las INFORMATIVAS de esta obra también se pueden marcar —«entran», decidió
    # el usuario—, pero van en su propio conjunto: ver abajo por qué importa separarlas.
    from core import stages as S
    _info = {(i, n) for i, e in enumerate(_plan, start=1)
             for n in S.informativas(e.get("pista"), e.get("numero"))}
    _malos = [c for c in (creditos_nuevos or [])
              if (int(_num(c.get("etapa"))), str(c.get("actividad", "")))
              not in (_validas | _info)]
    if _malos:
        return False, t("Not in this project's plan: {x}",
                        x=", ".join(str(c.get("actividad", "?")) for c in _malos[:3]))

    from core import hojas
    from core import projects as P
    aws, _e_act = P._activities_ws()
    pws, _e_prj = P._projects_ws()
    if _e_act or _e_prj:
        return False, _e_act or _e_prj
    # v768 · D3: las tres hojas, leídas FRESCAS y escritas bajo sus cerrojos (`hojas.cerrojos`):
    # nada de la app mueve sus filas en medio.
    with hojas.cerrojos(w, aws, pws):
        try:
            _leido = hojas.frescas({SHEET: w, P.ACTIVITIES_SHEET: aws, P.PROJECTS_SHEET: pws})
        except Exception as e:
            # Sin lectura no se sabe dónde escribir: no se escribe NADA.
            return False, "%s: %s" % (t("Error saving"), e)

        _ahora = clock.now(grupo).strftime("%Y-%m-%d %H:%M")
        _hoy = clock.now(grupo).strftime("%Y-%m-%d")[:10]
        _dia = _fecha_trabajo(fecha, grupo)
        # ⚠️ El mapa NUEVO se arma en memoria, no releyendo la hoja después de escribir.
        # Releer costaba una lectura extra por acreditación —con el techo de 60/min que ya
        # nos mordió en v511— y ataba la corrección a que la invalidación de caché hubiera
        # funcionado. Lo que se acaba de escribir ya se sabe: no hay que preguntárselo a
        # Google. Lo destapó el guardián, que con la hoja sustituida veía el 0 que la
        # relectura tapaba.
        # ⚠️ v525 · Y por lo mismo las fechas de trabajo de lo YA acreditado se toman de la
        # lectura de ANTES de escribir. v528 · Esa lectura es la fresca, no la caché.
        _filas, _despues, _fechas = _indice(_leido.get(SHEET), pid)
        _tocadas, _nuevas, _lote_sp = {int(_num(o)) for o in recalcular or ()}, [], []
        # v695 · H14 del ciclo 6: la ÚLTIMA fila de cada actividad, para saber si lo que se deshace vino de un parte
        _ult = {(int(_num(r.get("StageOrder"))), str(r.get("Activity", ""))): r
                for r in (_leido.get(SHEET) or []) if str(r.get("ProjectID", "")) == str(pid)}
        _deshechos = []
        # ⚠️ v581 · el sufijo del ID sigue al MAYOR de la obra. Era la posición dentro de ESTE
        # lote, así que dos confirmaciones de la misma etapa en días distintos emitían las
        # dos `SP-<obra>-<etapa>-0`: el ID es la identidad, aunque hoy nadie lo lea.
        _sp_n = 0
        for _r in (_leido.get(SHEET) or []):
            _sid = str(_r.get("ID", ""))
            if _sid.startswith("SP-%s-" % pid):
                try:
                    _sp_n = max(_sp_n, int(_sid.rsplit("-", 1)[1]) + 1)
                except Exception:
                    pass
        for c in (creditos_nuevos or []):
            _et = int(_num(c.get("etapa")))
            _ac = str(c.get("actividad", ""))
            _pc = max(0.0, min(100.0, _num(c.get("pct"))))
            # ⚠️ Solo una actividad CON PESO toca su etapa. Marcar una informativa guarda el
            # hecho y nada más: sin esto, su etapa se recalculaba y se reescribía en
            # `Activities.Progress` con el MISMO número — una escritura inútil contra la
            # cuota y, peor, una que haría creer que la informativa movió algo.
            if (_et, _ac) in _validas:
                _tocadas.add(_et)
            _despues[(_et, _ac)] = _pc
            _fechas[(_et, _ac)] = _dia
            # v695 · D2: las plantas de una actividad por plantas A MEDIAS; entera o a 0, ninguna
            _nv = (",".join(str(x) for x in sorted({int(_num(x)) for x in c.get("niveles") or []}))
                   if c.get("niveles") and 0 < _pc < 100 else "")
            # v695 · H14 del ciclo 6: deshacer A MANO lo que vino de un parte corrige la memoria del agente (aprendió
            # «did the doors on levels 3 and 4» → «Install door panels» de un toque equivocado, y desmarcarlo no lo quitaba)
            _pr = _ult.get((_et, _ac))
            if (origen == MANUAL and _pc <= 0 and _pr and str(_pr.get("Source", "")) == PARTE
                    and _num(_pr.get("Pct")) > 0 and str(_pr.get("Note", "")).strip()):
                _deshechos.append((str(_pr.get("Note", "")).strip(), _ac))
            row = _filas.get((_et, _ac))
            if row is None:
                _nuevas.append(["SP-%s-%d-%d" % (pid, _et, _sp_n + len(_nuevas)), str(grupo),
                                str(pid), str(_et), _ac, str(_pc),
                                str(c.get("nota", "")), str(origen), str(quien), _ahora, _dia, _nv])
            else:
                _lote_sp += [{"range": "%s%d" % (_col_letter(_COL[k]), row), "values": [[str(v)]]}
                             for k, v in (("Pct", _pc), ("Note", c.get("nota", "")),
                                          ("Source", origen), ("UpdatedBy", quien),
                                          ("Updated", _ahora), ("WorkDate", _dia), ("Levels", _nv))]

        # ── y ahora el número que lee todo lo demás ──────────────────────────────
        _det = {e["orden"]: e for e in _sobre(_plan, _despues)}
        _cambios = []
        # ⚠️ v772 · PRA-01: cada etapa, en SU actividad (por el nombre), y si no la tiene no se escribe nada: decía «Stages updated: #1
        # 100 %» y la obra seguía igual
        _recs_a = _leido.get(P.ACTIVITIES_SHEET) or []
        _suyas = [i for i, r in enumerate(_recs_a) if str(r.get("ProjectID", "")) == str(pid)]
        _fila_de = {o: _suyas[j] for o, j in actividad_de(_plan, [_recs_a[i] for i in _suyas]).items()}
        _falta = [o for o in sorted(_tocadas) if o in _det and o not in _fila_de]
        if _falta:
            return False, _sin_actividad(_plan, _falta)
        for o in sorted(_tocadas):
            if o not in _det:
                continue
            # ⚠️ v525 · Las fechas REALES de la etapa salen de TODOS sus créditos con peso, no
            # del de ahora: el inicio es el primer día en que se hizo algo de ella y el fin el
            # último. Un parte del lunes confirmado el jueves no fecha la etapa el jueves.
            _ds = sorted(f for f in (_fechas.get((o, a["nombre"])) for a in _det[o]["actividades"]
                                     if _despues.get((o, a["nombre"]), 0) > 0) if f)
            _cambios.append({"orden": o, "fila": _fila_de[o], "avance": _det[o]["pct"],
                             "inicio": _ds[0] if _ds else "",
                             "fin": _ds[-1] if (_ds and _det[o]["pct"] >= 100) else ""})
        _lote_act, _acts = P._lote_avance(_leido.get(P.ACTIVITIES_SHEET), pid, _cambios, _hoy)
        _lote_prj, _antes, _escritos = [], {}, {}
        if _lote_act:
            # ⚠️ Es el `_recompute_project_avance` de siempre, sin sus dos lecturas: la obra se
            # recalcula con las actividades que se van a escribir, no releyéndolas después.
            _lote_prj, _antes, _escritos = P._lote_obra(_leido.get(P.PROJECTS_SHEET), pid, _acts)
            if _lote_prj is None:
                # ⚠️ ANTES de escribir nada: hasta v527 los créditos quedaban guardados y la
                # obra sin recalcular, porque el fallo de `update_project` no se miraba.
                return False, t("Project not found.")

        if _nuevas:
            try:
                w.append_rows(_nuevas, value_input_option="RAW")
            except Exception as e:
                return False, "%s: %s" % (t("Error saving"), e)
        try:
            hojas.escribir([(w, _lote_sp), (aws, _lote_act), (pws, _lote_prj)])
        except Exception as e:
            _invalidate()
            P._invalidate()
            if _nuevas and _cambios:
                # ⚠️ Se dice, no se traga: el crédito nuevo quedó guardado pero la etapa no se
                # movió, y sin aviso el usuario vería su trabajo registrado y el avance quieto.
                return False, "%s (%s)" % (t("The activity was saved but the stage progress "
                                             "could not be updated"), e)
            # Sin filas nuevas, lo que falló era TODO lo que había que escribir.
            return False, "%s: %s" % (t("Error saving"), e)
    _invalidate()
    if _deshechos:                               # v695 · H14: después de escribir, y sin tumbar el guardado
        try:
            from core import agente_memoria
            agente_memoria.desaprender(_deshechos)
        except Exception as e:
            logger.warning("stage_progress: no se pudo corregir la memoria: %s", e)
    if not _cambios:
        return True, t("Saved.")
    P._invalidate()
    if _escritos:
        # ⚠️ El rastro de cambios del avance y el estado, como hacía `update_project`,
        # con el «antes» de la lectura fresca en vez del de la caché. Fuera del guardado:
        # si la anotación falla, el cambio del usuario ya está hecho (v342).
        try:
            from core import auditoria
            auditoria.registrar("proyecto", pid, auditoria.diff(_antes, _escritos),
                                grupo=str(_antes.get("Group", "")))
        except Exception as e:
            logger.warning("stage_progress: no se pudo auditar %s: %s", pid, e)
    # (`recalcular` sin nada que cambiar llega hasta aquí con las etapas ya puestas)
    return True, "%s: %s" % (t("Stages updated"),
                             ", ".join("#%d %.1f%%" % (c["orden"], c["avance"])
                                       for c in _cambios))


def borrar(pid, etapa, actividad, grupo, prj, quien="") -> tuple:
    """Quita un crédito (se marcó por error) y recalcula su etapa.

    ⚠️ Pone el % a CERO en vez de borrar la fila: así queda constancia de que alguien lo
    tocó y de cuándo. Una fila que desaparece no deja rastro de haber existido.
    """
    return acreditar(pid, grupo, prj,
                     [{"etapa": etapa, "actividad": actividad, "pct": 0.0,
                       "nota": t("cleared")}], quien=quien)


# ═════════════════════════════════════════════════════════════════
# v609 · Pasar una obra a la versión de HOY del catálogo, a propósito
# ═════════════════════════════════════════════════════════════════
def migrar_catalogo(pid, grupo, prj, quien="") -> tuple:
    """Pasa una obra de un juego ANTERIOR (`stages.MIGRABLES`) al de hoy. `(ok, mensaje)`.

    Es lo que el aviso de `stages` llama «migrar a propósito»: hasta aquí, cambiar el catálogo
    dejaba toda obra existente en solo lectura (`version_desfasada`). En UNA lectura fresca y
    UNA escritura, como `acreditar`:
      · el `StagePlanJSON` de la obra pasa a la versión de hoy (lo demás del plan, igual);
      · la etapa renombrada se renombra en su cronograma (`Activities.Name`);
      · las etapas cuyos pesos cambiaron se RECALCULAN con lo ya acreditado, y la obra con
        ellas — su avance se mueve, que es el cambio que decidió el usuario — y queda en la
        auditoría.
    ⚠️ Se niega si la obra no es de un juego migrable o si tiene un crédito que el juego de
    hoy no tiene: así un crédito nunca queda colgando de una actividad que ya no existe.
    """
    from core import hojas
    from core import projects as P
    from core import stages as S
    import json as _json
    _pl = P.plan_etapas(prj)
    _v = str(_pl.get("version", "") or "")
    if not _pl:
        return False, t("This project has no stage plan.")
    if _v == S.VERSION:
        return True, t("Already on the current catalogue.")
    _mig = S.MIGRABLES.get(_v)
    if not _mig:
        return False, t("Catalogue {old} cannot be migrated to {new}.", old=_v, new=S.VERSION)
    _plan = S.plan_de(_pl.get("tipo") or str((prj or {}).get("Type", "")),
                      _pl.get("condicionales") or (), _pl.get("pct_ripout"))
    w = _ws()
    aws, _e_act = P._activities_ws()
    pws, _e_prj = P._projects_ws()
    if w is None or _e_act or _e_prj:
        return False, _e_act or _e_prj or timeclock.motivo_sin_hoja()
    # v768 · D3: las tres hojas, leídas FRESCAS y escritas bajo sus cerrojos (`hojas.cerrojos`):
    # nada de la app mueve sus filas en medio.
    with hojas.cerrojos(w, aws, pws):
        try:
            _leido = hojas.frescas({SHEET: w, P.ACTIVITIES_SHEET: aws, P.PROJECTS_SHEET: pws})
        except Exception as e:
            return False, "%s: %s" % (t("Error saving"), e)
        _filas, _mapa, _fechas = _indice(_leido.get(SHEET) or [], pid)
        _validas = {(i, a["nombre"]) for i, e in enumerate(_plan, start=1) for a in e["actividades"]}
        _validas |= {(i, n) for i, e in enumerate(_plan, start=1)
                     for n in S.informativas(e.get("pista"), e.get("numero"))}
        _huerfanos = [k for k, pc in _mapa.items() if pc > 0 and k not in _validas]
        if _huerfanos:
            return False, t("Credits that the current catalogue does not have: {x}",
                            x=", ".join("#%d %s" % k for k in _huerfanos[:3]))
        _orden = {(e.get("pista"), e.get("numero")): i for i, e in enumerate(_plan, start=1)}
        # 1) las etapas que cambian de pesos, recalculadas con lo ya acreditado
        _det = {e["orden"]: e for e in _sobre(_plan, _mapa)}
        _cambios = []
        _recs_a = _leido.get(P.ACTIVITIES_SHEET) or []
        _suyas = [i for i, r in enumerate(_recs_a) if str(r.get("ProjectID", "")) == str(pid)]
        _al = {nuevo: viejo for (viejo, nuevo) in (_mig.get("renombres") or {}).values()}
        _fila_de = {o: _suyas[j] for o, j in actividad_de(_plan, [_recs_a[i] for i in _suyas], _al).items()}        # v772
        _falta = [_orden[k] for k in _mig.get("etapas") or () if _orden.get(k) in _det and _orden[k] not in _fila_de]
        if _falta:
            return False, _sin_actividad(_plan, _falta)
        for k in _mig.get("etapas") or ():
            o = _orden.get(k)
            if o is None or o not in _det:
                continue                         # la obra no lleva esa etapa (un desmontaje solo)
            _dias = sorted(f for f in (_fechas.get((o, a["nombre"])) for a in _det[o]["actividades"]
                                     if _mapa.get((o, a["nombre"]), 0) > 0) if f)
            _cambios.append({"orden": o, "fila": _fila_de[o], "avance": _det[o]["pct"], "inicio": _dias[0] if _dias else "",
                             "fin": _dias[-1] if (_dias and _det[o]["pct"] >= 100) else ""})
        _hoy = clock.now(grupo).strftime("%Y-%m-%d")[:10]
        _lote_act, _filas_obra = P._lote_avance(_leido.get(P.ACTIVITIES_SHEET), pid, _cambios, _hoy)
        # 2) el nombre nuevo de la etapa en SU cronograma
        for (pista, num), (viejo, nuevo) in (_mig.get("renombres") or {}).items():
            o = _orden.get((pista, num))
            i = _fila_de.get(o)
            if i is not None and str(_recs_a[i].get("Name", "")) == viejo:
                _lote_act.append({"range": "%s%d" % (_col_letter(P._ACOL["Name"]), i + 2), "values": [[nuevo]]})
        # 3) la obra: su avance con las etapas de ahora y el plan con la versión de hoy
        _lote_prj, _antes, _nuevos = P._lote_obra(_leido.get(P.PROJECTS_SHEET), pid, _filas_obra)
        if _lote_prj is None:
            return False, t("Project not found.")
        _fila = next(i + 2 for i, r in enumerate(_leido.get(P.PROJECTS_SHEET) or [])
                     if str(r.get("ID", "")) == str(pid))
        _nuevo_plan = _json.dumps(dict(_pl, version=S.VERSION), ensure_ascii=False)
        _lote_prj.append({"range": "%s%d" % (_col_letter(P._PCOL["StagePlanJSON"]), _fila),
                          "values": [[_nuevo_plan]]})
        _nuevos = dict(_nuevos, StagePlanJSON=_nuevo_plan)
        try:
            hojas.escribir([(aws, _lote_act), (pws, _lote_prj)])
        except Exception as e:
            P._invalidate()
            return False, "%s: %s" % (t("Error saving"), e)
    _invalidate()
    P._invalidate()
    # ⚠️ Fuera del guardado, como en `acreditar` (v342): si la anotación falla, la migración
    # ya está hecha. La acción lo dice: el avance no lo movió nadie en terreno.
    try:
        from core import auditoria
        auditoria.registrar("proyecto", pid, auditoria.diff(_antes, _nuevos),
                            grupo=str(_antes.get("Group", "")),
                            accion="catalogue %s -> %s" % (_v, S.VERSION))
    except Exception as e:
        logger.warning("stage_progress.migrar_catalogo: no se pudo auditar %s: %s", pid, e)
    return True, t("Migrated from {old} to {new}: progress {before}% → {after}%.", old=_v,
                   new=S.VERSION, before=_antes.get("Progress", "?"),
                   after=_nuevos.get("Progress", "?"))
