"""
Tablero semanal de asignación de cuadrilla — UI del admin (v159).

Sección 📅 Planificación en 🛠 Mi grupo: la rejilla persona×día coloreada (como
el board del usuario), edición de la semana persona a persona, "copiar la semana
anterior" y el catálogo de trabajos.
"""
from datetime import date, datetime, timedelta, time as _time  # `date`: lo que devuelve `_semana_activa` (v666); `datetime`: v671

from core.i18n import t

import time

import streamlit as st

from core import edicion
from core import flash

from core import roster as R
from core import dias_empresa
from core import presencia
from core import theme
from core import auth
from core import projects as P
from core import clock

import logging
logger = logging.getLogger(__name__)


def _to_time(hhmm, default="07:00") -> _time:
    """'HH:MM' → datetime.time (para st.time_input); cae al default si viene vacío/inválido."""
    for cand in (hhmm, default):
        try:
            hh, mm = str(cand).split(":")
            return _time(int(hh), int(mm))
        except Exception:
            continue
    return _time(7, 0)


def _staff(grupo, datos=None):
    """Personal de campo del grupo que va al tablero: el ACTIVO y, si se da la semana (`datos`), quien ya no lo está pero tiene algo
    puesto en ella, para poder reasignarlo (su etiqueta lo dice, `_etq`).

    ⚠️ v777 · PLA-11: salían todos. A quien dejó la empresa «Assign» lo sugería en verde («Suggested (free)»), contaba en «Free
    today: 3 of 9» y la ruta del día, que sí mira si está activo, decía 8."""
    try:
        return [u for u in auth.list_users(grupo=grupo)
                if str(u.get("Role", "")).lower() == "field"
                and (auth.activo(u) or any(R.celda_items(datos or {}, str(u.get("User", "")), d) for d in R.DIAS_TODOS))]
    except Exception:
        return []


def _activos(staff) -> list:
    return [u for u in staff or [] if auth.activo(u)]


def _etq(staff=None, grupo=""):
    """`{usuario: etiqueta}` — el nombre de cada persona, con el LOGIN detrás **solo si
    ese nombre se repite**. Delega en `auth.etiqueta_usuarios` (v319).

    ⚠️ v413. `auth.etiqueta_usuarios` existe desde v319 y **solo la usaba Nóminas**: la
    Planificación seguía pintando `Nombre or Usuario` en sus 8 vistas. En el grupo real
    hay DOS personas llamadas «Mei Chen», así que en el tablero salían dos filas
    idénticas y no había forma de saber a cuál se le estaba asignando la obra — en la
    pantalla donde precisamente se reparte el trabajo. Sexta aparición del patrón
    (v151 Horas · v306 Proyectos · v319 Nóminas · v348 avisos).

    ⚠️ El desempate se hace sobre TODO el grupo, no sobre la lista visible: si se hiciera
    sobre `staff`, la misma persona saldría «Mei Chen» en una pantalla donde está sola y
    «Mei Chen (mchen)» en otra donde están las dos, y una identidad que cambia de nombre
    según la pantalla no es una identidad. `list_users` está cacheada (v92) → 0 lecturas
    nuevas. Si no hay grupo o falla la lectura, se cae a la lista visible: peor desempate,
    pero nunca un nombre vacío.
    """
    _g = str(grupo or "") or str((st.session_state.get("auth") or {}).get("grupo", "") or "")
    base = []
    if _g:
        try:
            base = auth.list_users(grupo=_g) or []
        except Exception:
            base = []
    base = base or (staff or [])
    out = auth.etiqueta_usuarios(base)
    for u in base:                                    # v777 · PLA-11: está aquí por lo que ya tiene puesto
        if not auth.activo(u):
            out[str(u.get("User") or "")] += " " + t("(inactive)")
    return out


def _corta(asig, tidx) -> str:
    """v725 · El nombre CORTO de una obra en la celda («Bondi Junction Tower — Lift 2» → «Bondi Junction L2», el de
    las píldoras del Home); el completo va al pasar el ratón y en el editor. Un trabajo que no es obra y un estado
    (OFF, Leave), tal cual."""
    et = R.etiqueta_de(asig, tidx)
    if asig in R.ESTADOS or not R.proyecto_de(asig, tidx):
        return et
    if P.es_trabajo(R.proyecto_de(asig, tidx)):     # v726 · «Delivery · Deliver rails…», tal cual
        return et
    from core.operaciones_ui import corto
    return corto(et) or et


def _texto_sobre(hex_color) -> str:
    """Negro o blanco según la luminancia del fondo, para que el texto se lea."""
    try:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
        return "#1f2937" if lum > 0.6 else "#ffffff"
    except Exception:
        return "#1f2937"


def _semana_activa() -> date:
    """Lunes de la semana que se está viendo (en session_state)."""
    k = "ros_lunes"
    if k not in st.session_state:
        # v676 · en sábado o domingo, la semana SIGUIENTE (H3 del ciclo 3): el fin de semana se planifica el lunes
        st.session_state[k] = R.semana_de_trabajo().isoformat()
    from datetime import date as _d
    y, m, dd = str(st.session_state[k]).split("-")
    return _d(int(y), int(m), int(dd))


def _min(hhmm):
    try:
        hh, mm = str(hhmm).split(":")
        return int(hh) * 60 + int(mm)
    except Exception:
        return None


def _solapa(i1, f1, i2, f2) -> bool:
    """¿Se solapan dos franjas? Una franja vacía (día completo) ocupa todo → siempre choca.

    ⚠️ v777 · PLA-16: una guardada con el fin antes del inicio (22:00–06:00) llega hasta el día siguiente: no chocaba con nada, ni
    con otra igual. Las nuevas no se guardan (`_franja_mal`)."""
    a1, a2, b1, b2 = _min(i1), _min(f1), _min(i2), _min(f2)
    if None in (a1, a2, b1, b2):
        return True
    a2, b2 = a2 + (1440 if a2 <= a1 else 0), b2 + (1440 if b2 <= b1 else 0)
    return a1 < b2 and b1 < a2


def _franja_mal(ini, fin) -> bool:
    """La regla de los trabajos (`jobs.valida`): una franja no acaba antes de empezar."""
    a, b = _min(ini), _min(fin)
    return a is not None and b is not None and b <= a


def _dar_acceso(pid, usuario) -> bool:
    """La obra, en la cuenta de quien se acaba de poner en ella desde el tablero, y se le AVISA si es nueva para él.

    ⚠️ v777 · PLA-14 (decidido por el usuario): entrar en una obra desde «Save» de la celda o «Assign» no avisaba a nadie; hacerlo
    desde los datos de la obra, sí. Si no se pudo dar el acceso → False (v742: se dice)."""
    try:
        ok, nuevo = P.add_field_user(pid, usuario)
    except Exception:
        logger.warning("roster_ui: acceso de %s a %s", usuario, pid, exc_info=True)
        return False
    if ok and nuevo:
        try:
            from core import notify
            notify.notify_assignment(usuario, P.get_project(pid) or {})
        except Exception:
            logger.warning("roster_ui: el aviso de %s a %s", pid, usuario, exc_info=True)
    return bool(ok)


_EJE_MIN = 240   # 4 h: por debajo, un día de una hora daría un eje sin contexto


def _clase_franja(it) -> str:
    """`hora` (franja utilizable) · `dia` (ini/fin vacíos = día completo, v277) ·
    `rara` (trae hora pero no forma un intervalo positivo: fin ≤ inicio, o falta uno).
    ⚠️ Las `rara` NO se descartan en silencio — se listan y se dicen: una franja mal
    tecleada dibujada como bloque saldría con ancho 0 o negativo y no se vería."""
    a, b = _min(it.get("ini")), _min(it.get("fin"))
    if a is None and b is None:
        return "dia"
    return "hora" if (a is not None and b is not None and b > a) else "rara"


def _carriles(items):
    """Reparte las franjas en carriles paralelos: dos que se solapan NUNCA comparten
    carril, así el choque se VE en vez de quedar un bloque tapando al otro (que es
    justo lo que la celda del tablero esconde tras el «+N» de v295)."""
    carriles = []
    for it in sorted(items, key=lambda x: (_min(x["ini"]), _min(x["fin"]))):
        for c in carriles:
            if not any(_solapa(it["ini"], it["fin"], o["ini"], o["fin"]) for o in c):
                c.append(it)
                break
        else:
            carriles.append([it])
    return carriles


def _ocupado(items) -> int:
    """Minutos del día REALMENTE ocupados = unión de las franjas, no su suma.

    ⚠️ Sumar duraciones cuenta dos veces el rato que dos asignaciones comparten:
    dos obras de 8,5 h a la misma hora darían «17 h» de una persona que trabajó 8,5.
    Es la misma clase de cifra que mentía en el «sin asignar» de v320."""
    tramos = sorted((_min(i["ini"]), _min(i["fin"])) for i in items)
    total, fin_prev = 0, None
    for a, b in tramos:
        if fin_prev is None or a > fin_prev:
            total += b - a
            fin_prev = b
        elif b > fin_prev:                 # solapa: solo cuenta lo que asoma
            total += b - fin_prev
            fin_prev = b
    return total


def _hm(m) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _vista_dia(grupo, lunes, usuario, nom, dia, datos, tidx):
    """El día de UNA persona, desglosado y a escala, a ancho completo (v387).

    La celda del tablero solo cabe «primero +N» (v295), así que un día con varias
    obras esconde precisamente lo que hay que decidir: a qué hora va cada una y si
    se pisan. Aquí se ve el día entero.

    ⚠️ El EJE HORARIO solo se dibuja para las asignaciones que TRAEN hora. Medido
    sobre los datos reales antes de diseñarlo: 32 de 35 asignaciones no la tienen
    (el roster nació sin franja; `ini`/`fin` vacíos significan «día completo»,
    v277). Colocarlas en un eje sería inventarse una precisión que el dato no
    tiene, y dejaría un gráfico casi vacío con pinta de roto → van como banda
    aparte, declaradas como lo que son.
    """
    f = R.fecha_de_dia(lunes, dia)
    items = R.celda_items(datos, usuario, dia)
    nota = R.celda(datos, usuario, dia).get("nota", "")
    con_hora = [it for it in items if _clase_franja(it) == "hora"]

    with st.container(border=True):
        c1, c2 = st.columns([4, 2])
        c1.markdown(f"<div style='font-size:18px;font-weight:600'>{_esc(nom)} · "
                    f"{R.DIAS_LABEL[dia]} {f.strftime('%d/%m')}</div>",
                    unsafe_allow_html=True)
        # ⚠️ Las horas del día son la UNIÓN de las franjas, NO su suma. Con dos obras
        # solapadas de 8,5 h la suma da 17 h y esa persona no trabajó 17 h: es el
        # mismo rato contado dos veces — el error que este mismo panel denuncia dos
        # líneas más abajo. La suma solo se muestra junto al aviso, como síntoma.
        _suma = sum(_min(it["fin"]) - _min(it["ini"]) for it in con_hora)
        _ocup = _ocupado(con_hora)
        # (el plural PIERDE la tilde: «una asignación» pero «dos asignaciones»,
        #  así que no vale pegarle un sufijo al singular)
        _res = f"{len(items)} " + (t("assignment") if len(items) == 1 else t("assignments"))
        if _ocup:
            _res += f" · {_ocup / 60:.1f} h of the day taken"
        c2.markdown(f"<div style='font-size:13px;color:#5b6472;text-align:right;"
                    f"padding-top:8px'>{_res}</div>", unsafe_allow_html=True)

        if not items:
            st.info(t("Nothing is assigned on this day."))
        # ── El aviso que la celda no puede dar: dos obras en la misma franja ──
        _pares = [(a, b) for i, a in enumerate(con_hora) for b in con_hora[i + 1:]
                  if _solapa(a["ini"], a["fin"], b["ini"], b["fin"])]
        if _pares:
            _txt = " · ".join(f"{R.etiqueta_de(a['asig'], tidx)} ↔ "
                              f"{R.etiqueta_de(b['asig'], tidx)}" for a, b in _pares)
            st.warning(f":material/warning: **They overlap in the same slot:** {_txt}. "
                       f"They add up to **{_suma / 60:.1f} h assigned** over "
                       f"**{_ocup / 60:.1f} h of day**, so that time is being "
                       f"charged to two sites: either it is a split day that "
                       f"needs detailing, or someone is counted twice.")

        # ── Línea de tiempo (solo lo que tiene horario) ──
        if con_hora:
            lo, hi = _eje_de(con_hora)       # MISMA escala que la vista de cuadrilla
            span = hi - lo
            filas = []
            for c in _carriles(con_hora):
                bl = []
                for it in c:
                    a, b = _min(it["ini"]), _min(it["fin"])
                    bg = R.color_de(it["asig"], tidx)
                    bl.append(
                        f'<div style="position:absolute;left:{(a - lo) / span * 100:.2f}%;'
                        f'width:{(b - a) / span * 100:.2f}%;top:0;bottom:0;background:{bg};'
                        f'color:{_texto_sobre(bg)};border-left:3px solid rgba(0,0,0,.28);'
                        f'border-radius:0 5px 5px 0;display:flex;align-items:center;'
                        f'padding:0 8px;font-size:12px;font-weight:600;overflow:hidden;'
                        f'white-space:nowrap;text-overflow:ellipsis">'
                        f'{_esc(R.etiqueta_de(it["asig"], tidx))} · '
                        f'{_esc(it["ini"])}–{_esc(it["fin"])}</div>')
                filas.append('<div style="position:relative;height:28px;background:#f1f5f9;'
                             'border-radius:6px;margin-bottom:5px">' + "".join(bl) + "</div>")
            paso = 60 if span <= 480 else 120
            marcas, m = [], lo
            while m <= hi:
                # ⚠️ Los ticks de los extremos NO se centran: con translateX(-50%) la
                # mitad del primero se sale del contenedor y se recorta.
                _tr = ("none" if m == lo else
                       "translateX(-100%)" if m + paso > hi else "translateX(-50%)")
                marcas.append(f'<span style="position:absolute;'
                              f'left:{(m - lo) / span * 100:.2f}%;transform:{_tr}">'
                              f'{_hm(m)}</span>')
                m += paso
            st.markdown("".join(filas) +
                        '<div style="position:relative;height:18px;font-size:11px;'
                        'color:#8a929e">' + "".join(marcas) + "</div>",
                        unsafe_allow_html=True)

        # ── Detalle por asignación (activo: cada obra se abre desde aquí) ──
        _ETQ = {"dia": t("all day"), "rara": t("check the times")}          # v777 · PLA-23 (salía «franja incompleta»)
        for i, it in enumerate(items):
            k = _clase_franja(it)
            cl = st.columns([4, 2, 1, 2])
            bg = R.color_de(it["asig"], tidx)
            cl[0].markdown(
                f"<div style='padding-top:6px'><span style='display:inline-block;"
                f"width:11px;height:11px;border-radius:3px;background:{bg};"
                f"margin-right:8px'></span><span style='font-size:14px'>"
                f"{_esc(R.etiqueta_de(it['asig'], tidx))}</span></div>",
                unsafe_allow_html=True)
            _fr = (f"{it['ini']}–{it['fin']}" if k == "hora"
                   else _ETQ[k] + (f" ({it['ini'] or '—'}→{it['fin'] or '—'})"
                                   if k == "rara" else ""))
            cl[1].markdown(f"<div style='font-size:13px;color:#5b6472;padding-top:7px'>"
                           f"{_esc(_fr)}</div>", unsafe_allow_html=True)
            _du = (f"{(_min(it['fin']) - _min(it['ini'])) / 60:.1f} h"
                   if k == "hora" else "—")
            cl[2].markdown(f"<div style='font-size:13px;color:#5b6472;padding-top:7px'>"
                           f"{_du}</div>", unsafe_allow_html=True)
            _pv = R.proyecto_de(it["asig"], tidx)
            if _pv and cl[3].button(f"→ {R.etiqueta_de(it['asig'], tidx)}",
                                    key=f"vdop_{lunes:%Y%m%d}_{usuario}_{dia}_{i}",
                                    width="stretch"):
                st.session_state["_prjsel_pending"] = _pv
                st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")
                st.rerun()

        if nota:
            st.caption(f":material/sticky_note_2: {nota}")
        # La key lleva la MISMA tripleta que las de arriba (semana, persona, día):
        # solo con la semana, dos vistas en la misma pasada chocarían y cortarían el
        # render a partir de ahí.
        if st.button(t(":material/close: Close"),
                     key=f"vdcl_{lunes:%Y%m%d}_{usuario}_{dia}"):
            st.session_state.pop("_dia_abierto", None)
            st.rerun()


def _idx_hoy(lunes, dias) -> int:
    """Índice de HOY entre los días visibles (0 si hoy no está en la semana vista).

    v551 · «Day» ya abría en hoy, pero «Free» y el día de «Asignar» abrían en el lunes —
    un día pasado, visto en producción un viernes. Una sola regla para los tres.
    """
    _off = (clock.today() - lunes).days
    _hk = R.DIAS_TODOS[_off] if 0 <= _off < len(R.DIAS_TODOS) else None
    return dias.index(_hk) if _hk in dias else 0


def _extra_pedidos(lunes) -> list:
    """Días extra que se han añadido A MANO a esta semana (v390).

    ⚠️ Vive en la SESIÓN, no en una hoja: un día extra con algo asignado reaparece
    solo (`dias_con_datos` lo detecta), así que lo único efímero es la columna vacía
    recién abierta — y eso no merece ni una columna nueva ni una migración. La contra,
    dicha: una empresa que trabaje sábado todas las semanas tendrá que pulsarlo en
    cada semana nueva hasta asignar algo (copiar la semana anterior ya lo arrastra).
    """
    return list(st.session_state.get("_ros_extra", {}).get(lunes.isoformat(), []))


def _control_dias(lunes, datos, dias, cols=None):
    """Añadir o quitar sábado/domingo en la semana que se está viendo. `cols`: las columnas donde van (v732, las de
    la barra); sin ellas, las suyas."""
    pedidos = _extra_pedidos(lunes)
    cols = cols or st.columns(len(R.DIAS_EXTRA))
    for i, d in enumerate(R.DIAS_EXTRA):
        lbl = R.DIAS_LABEL[d]
        if d not in dias:
            if cols[i].button(f":material/add: {lbl}", key=f"rosadd_{lunes:%Y%m%d}_{d}",
                              width="stretch",
                              # v551 · el domingo decía «Add suningo» (resto de «Dom»+«ingo»)
                              help=t("Add {d} to this week").replace("{d}", lbl)):
                st.session_state.setdefault("_ros_extra", {})[lunes.isoformat()] = \
                    pedidos + [d]
                st.rerun()
        else:
            # ⚠️ No se deja quitar una columna CON trabajo dentro: sería esconder
            # datos que la app guarda (el fallo de v340). Se dice de quién es.
            con = R.dia_tiene_datos(datos, d)
            if cols[i].button(f":material/close: {lbl}", key=f"rosdel_{lunes:%Y%m%d}_{d}",
                              width="stretch", disabled=bool(con),
                              help=(t("It cannot be removed: {n} person(s) have work that day "
                                      "({who})").replace("{n}", str(len(con)))
                                    .replace("{who}", ", ".join(con[:3]))
                                    if con else t("Remove {d} from this week").replace("{d}", lbl))):
                st.session_state.setdefault("_ros_extra", {})[lunes.isoformat()] = \
                    [x for x in pedidos if x != d]
                st.rerun()


def _eje_de(con_hora):
    """(lo, hi) del eje horario en minutos, con una hora de aire a cada lado.
    Compartido por la vista de UNA persona y la de toda la cuadrilla, para que las
    dos usen exactamente la misma escala y no haya dos aritméticas que mantener."""
    lo = max(0, (min(_min(it["ini"]) for it in con_hora) // 60 - 1) * 60)
    hi = min(1440, (-(-max(_min(it["fin"]) for it in con_hora) // 60) + 1) * 60)
    if hi - lo < _EJE_MIN:
        # ⚠️ Ampliar por ARRIBA no basta: `hi` está topado en las 24:00, así que un
        # turno que acaba cerca de medianoche se quedaba con un eje más corto que el
        # mínimo. Si no cabe hacia arriba, se baja `lo`.
        hi = min(1440, lo + _EJE_MIN)
        lo = max(0, hi - _EJE_MIN)
    return lo, hi


def _ticks_html(lo, hi):
    """Regla de horas del eje. ⚠️ Los ticks de los extremos NO se centran: con
    translateX(-50%) la mitad del primero se sale del contenedor y se recorta."""
    span, paso = hi - lo, (60 if (hi - lo) <= 480 else 120)
    out, m = [], lo
    while m <= hi:
        _tr = ("none" if m == lo else
               "translateX(-100%)" if m + paso > hi else "translateX(-50%)")
        out.append(f'<span style="position:absolute;left:{(m - lo) / span * 100:.2f}%;'
                   f'transform:{_tr}">{_hm(m)}</span>')
        m += paso
    return ('<div style="position:relative;height:18px;font-size:11px;color:#8a929e">'
            + "".join(out) + "</div>")


def _aus_txt(a) -> str:
    """«Annual leave · Mon 28/12 – Fri 08/01»."""
    from core import ausencias as AU, ausencias_equipo_ui as AE
    return f"{AU.nombre_tipo(a.get('Type'))} · {AE.rango(a.get('From'), a.get('To'))}"


def _por_que_no(x, tidx) -> str:
    """Por qué esa persona no trabaja ese día (`presencia.Foto.de`): «Boxing Day», «Annual leave · Mon 28/12 – Fri 08/01», «Leave»."""
    return (str(x["empresa"].get("Name", "")) if x["que"] == presencia.CERRADO
            else _aus_txt(x["aus"]) if x["aus"] else R.etiqueta_de(x["estado"], tidx))


def _cuentan(partes) -> str:
    """«3 with an assignment · 5 free · 2 away · 1 off»: los dos primeros siempre; los otros, si los hay."""
    n = {k: sum(1 for x in partes if x == k) for k in (presencia.OBRA, presencia.LIBRE, presencia.FUERA, presencia.CERRADO)}
    return " · ".join([t("{n} with an assignment", n=n[presencia.OBRA]), t("{n} free", n=n[presencia.LIBRE])]
                      + ([t("{n} away", n=n[presencia.FUERA])] if n[presencia.FUERA] else [])
                      + ([t("{n} off", n=n[presencia.CERRADO])] if n[presencia.CERRADO] else []))


def _vista_dia_cuadrilla(grupo, lunes, staff, datos, tidx, dia, foto=None):
    """El día de TODA la cuadrilla sobre un eje de horas: una fila por persona (v390).

    Es lo único que ninguna pantalla daba. «Cumplimiento» compara plan contra fichaje,
    «Ruta del día» ordena las obras en el mapa y «Disponibilidad» dice quién está
    libre — pero ninguna responde *a qué hora* está cada uno, que es lo que hace falta
    para meter una entrega a las 14:00 o ver que tres personas se van a las 15:30.

    ⚠️ Las asignaciones SIN hora no se colocan en el eje: ocupan la fila entera con
    trama, etiquetadas «todo el día». Hoy son la mayoría (el roster nació sin franja),
    así que esta vista se afina sola según se planifique con horario — fingir una
    franja para que el dibujo quedara bonito sería inventarse el dato.
    """
    f = R.fecha_de_dia(lunes, dia)
    foto = foto or presencia.Foto(grupo)
    filas, con_hora_todo = [], []
    for u in staff:
        # v787 · con la regla de Absences: el festivo del 28/12 decía «11 free», y una persona de vacaciones contaba «with an assignment»
        x = foto.de(u["User"], f, _cruda(datos, u["User"], dia))
        items = [it for it in R.celda_items(datos, u["User"], dia) if it["asig"] not in presencia.MARCAS]
        ch = [it for it in items if _clase_franja(it) == "hora"]
        con_hora_todo.extend(ch)
        filas.append((u, items, ch, x))
    _cer = str(dias_empresa.de_dia(grupo, f).get("Name", ""))

    c1, c2 = st.columns([3, 2])
    c1.markdown(f"<div style='font-size:18px;font-weight:600;padding-bottom:12px'>{R.DIAS_LABEL[dia]} "
                f"{f.strftime('%d/%m')}</div>", unsafe_allow_html=True)
    c2.markdown(f"<div style='font-size:13px;color:#5b6472;text-align:right;"
                f"padding:8px 0 12px'>{_esc(_cuentan([x['que'] for *_r, x in filas]))}</div>",
                unsafe_allow_html=True)

    if _cer:
        st.info(t(":material/event_busy: The company does not work: {l}.", l=_esc(_cer)))
    elif not con_hora_todo:
        st.info(t("Nobody has a time slot on this day, so there is nothing to place on the clock. Assignments with no time are listed below as «all day»."))

    lo, hi = _eje_de(con_hora_todo) if con_hora_todo else (0, 0)
    span = (hi - lo) or 1
    _NOM = ("font-size:13px;color:#1f2937;font-weight:600;white-space:nowrap;"
            "overflow:hidden;text-overflow:ellipsis;padding-top:6px")
    html = []
    _et = _etq(staff, grupo)
    for u, items, ch, x in filas:
        nom = _et.get(u["User"]) or u.get("Name") or u["User"]
        pista = []
        # (a) lo que NO tiene hora ocupa el fondo de la fila, con trama: se ve que
        #     está asignado sin afirmar a qué hora.
        for it in [x for x in items if _clase_franja(x) != "hora"]:
            bg = R.color_de(it["asig"], tidx)
            # ⚠️ El texto va en una píldora de color SÓLIDO, no directamente sobre la
            # trama: medido en pantalla, las rayas claras por detrás lo dejaban
            # ilegible (el mismo problema de contraste que la auditoría de v326-v329).
            pista.append(
                f'<div style="position:absolute;left:0;right:0;top:0;bottom:0;'
                f'background:repeating-linear-gradient(45deg,{bg},{bg} 7px,'
                f'rgba(255,255,255,.35) 7px,rgba(255,255,255,.35) 14px);'
                f'display:flex;align-items:center;padding:0 6px;overflow:hidden">'
                f'<span style="background:{bg};color:{_texto_sobre(bg)};'
                f'border-radius:4px;padding:1px 7px;font-size:11px;font-weight:600;'
                f'white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'
                f'{_esc(R.etiqueta_de(it["asig"], tidx))} · all day</span></div>')
        # (b) las que sí la tienen, a su hora. Si una persona se pisa a sí misma, sus
        #     bloques se reparten en SUB-carriles dentro de su propia fila, para que
        #     la rejilla siga siendo una fila por persona.
        if ch:
            carr = _carriles(ch)
            alto = 100 / len(carr)
            for ci, c in enumerate(carr):
                for it in c:
                    a, b = _min(it["ini"]), _min(it["fin"])
                    bg = R.color_de(it["asig"], tidx)
                    _fl = R.franja_label(it["ini"], it["fin"])
                    pista.append(
                        f'<div style="position:absolute;left:{(a - lo) / span * 100:.2f}%;'
                        f'width:{(b - a) / span * 100:.2f}%;top:{ci * alto:.1f}%;'
                        f'height:{alto:.1f}%;background:{bg};color:{_texto_sobre(bg)};'
                        f'border-left:3px solid rgba(0,0,0,.28);border-radius:0 5px 5px 0;'
                        f'display:flex;align-items:center;padding:0 7px;font-size:11px;'
                        f'font-weight:600;overflow:hidden;white-space:nowrap;'
                        f'text-overflow:ellipsis" title="{_esc(_fl)}">'
                        f'{_esc(R.etiqueta_de(it["asig"], tidx))}'
                        f'{" · " + _esc(_fl) if _fl else ""}</div>')
        if not items:
            _q = (t("off · {n}", n=_por_que_no(x, tidx)) if x["que"] == presencia.CERRADO
                  else t("away · {x}", x=_por_que_no(x, tidx)) if x["que"] == presencia.FUERA
                  else t("free · has asked for {x}", x=_aus_txt(x["pedida"])) if x["pedida"] else t("free"))   # v551: decía «libre»
            pista.append(f'<div title="{_esc(_q).replace(chr(34), "&quot;")}" style="position:absolute;left:0;right:0;top:0;line-height:26px;padding:0 8px;'
                         'font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'
                         f'color:{theme.AMBAR_TXT if x["pedida"] and x["que"] == presencia.LIBRE else theme.GRIS_TXT}">'
                         + _esc(_q) + '</div>')
        html.append(
            f'<div style="display:grid;grid-template-columns:130px 1fr;gap:8px;'
            f'margin-bottom:4px"><div style="{_NOM}">{_esc(nom)}</div>'
            f'<div style="position:relative;height:26px;background:#f1f5f9;'
            f'border-radius:6px">' + "".join(pista) + "</div></div>")
    # La regla de horas se alinea con las pistas dejando la misma columna del nombre.
    if con_hora_todo:
        html.append('<div style="display:grid;grid-template-columns:130px 1fr;gap:8px">'
                    '<div></div>' + _ticks_html(lo, hi) + "</div>")
    st.markdown('<div style="padding-bottom:12px">' + "".join(html) + "</div>", unsafe_allow_html=True)
    st.caption(t("Hatched = assigned with no time slot («all day»)  ·  a person with two blocks at the same time overlaps themselves"))


def _asignar_dias(grupo, lunes, usuario, sem_persona, dias_sel, pid, ini, fin):
    """v678 · Asignar VARIOS días de la semana (H6 del ciclo 3), en UNA escritura: sin pisar sus otras
    asignaciones ni las ausencias (una celda con Leave/OFF se salta)."""
    def _cambia(sem):                       # v769 · HOR-04, como arriba
        for dia in dias_sel:
            cur = R._norm_cell(sem.get(dia, {}))
            if any(it["asig"] in R.ESTADOS for it in cur["items"]):
                continue
            if str(pid) not in [it["asig"] for it in cur["items"]]:
                cur["items"].append({"asig": str(pid), "ini": ini, "fin": fin})
            sem[dia] = {"items": [{"a": it["asig"], "i": it["ini"], "f": it["fin"]} for it in cur["items"]],
                        "nota": cur["nota"]}
        return sem
    return R.cambiar_persona(grupo, lunes, usuario, _cambia)


def _asignacion_inteligente(grupo, lunes, staff, tidx, dias=None, foto=None):
    """Sugiere a quién asignar a un proyecto en un día/franja = libre esa franja + cumple los
    certificados que exige + sin choque de turno (v279). Asigna a los elegidos con un clic."""
    dias = dias or R.DIAS
    from core import credentials
    with st.container():   # v287: el título lo da el botón de la fila de herramientas
        try:
            # v422: incluye las localizaciones internas (ver `_opciones`).
            proys = [p for p in P.list_projects(grupo, incluir_internos=True)
                     if str(p.get("Status", "")) not in ("Completed", "Cancelled",
                                                         "Archived", P.INTERNO_CERRADA)]
        except Exception:
            proys = []
        if not proys:
            st.caption(t("There are no active projects to assign."))
            return
        # ⚠️ v306: la clave es el **ID**, no el nombre. Con `{Nombre: ID}` dos proyectos
        # homónimos colapsaban y uno quedaba IMPOSIBLE de elegir aquí, en silencio (el
        # mismo fallo de v147/v150, que se arregló en el fichaje y no aquí). El nombre
        # es solo la etiqueta que se muestra, y lleva el ID detrás para desempatar.
        _opts = [str(p.get("ID")) for p in proys]
        _lbl = {str(p.get("ID")): f"{p.get('Name') or "(no name)"} ({p.get('ID')})"
                for p in proys}
        _psel = st.selectbox(t("Project"), ["—"] + _opts, key="ai_prj",
                             format_func=lambda i: "— choose the project —" if i == "—"
                             else _lbl.get(i, i))
        if _psel == "—":
            return
        pid = _psel
        prj = P.get_project(pid)
        certs = [c.strip() for c in str((prj or {}).get("RequiredCerts", "")).split(";") if c.strip()]

        cda, cdb = st.columns([2, 3])
        # v678 · VARIOS días (H6 del ciclo 3: para poner a alguien la semana entera, cinco veces), y «Whole week»
        _fmt_d = lambda d: f"{R.DIAS_LABEL[d]} {R.fecha_de_dia(lunes, d).strftime('%d/%m')}"     # noqa: E731
        _toda = cda.checkbox(t("Whole week (the days in view)"), key="ai_semana")
        # v785 · «la semana entera» son sus días de trabajo: un festivo o un cierre se ponen aparte, a propósito
        _dsel_l = ([d for d in dias if not dias_empresa.de_dia(grupo, R.fecha_de_dia(lunes, d))] if _toda else
                   cda.multiselect(t("Days"), dias, default=[dias[_idx_hoy(lunes, dias)]], key="ai_dias",
                                   format_func=_fmt_d, select_all=False))
        _dsel_l = [d for d in dias if d in _dsel_l]          # en el orden de la semana
        c1, c2 = cdb.columns(2)
        _ti = c1.time_input(t("Start"), value=_to_time(R.TURNO_DEFAULT[0]), key="ai_ini", step=900)
        _tf = c2.time_input(t("End"), value=_to_time(R.TURNO_DEFAULT[1]), key="ai_fin", step=900)
        ini, fin = _ti.strftime("%H:%M"), _tf.strftime("%H:%M")
        if certs:
            st.caption(t(":material/badge: Requires: ") + " · ".join(certs))   # v551: «Exige»

        if _franja_mal(ini, fin):                    # v777 · PLA-16: «15:30–07:00» no chocaba con nadie y salían todos libres
            st.warning(t("The time window ends before it starts."))
            return
        staff = _activos(staff)                      # PLA-11
        if not _dsel_l:
            st.caption(t("Pick at least one day."))
            return
        _cerr = [f"{_fmt_d(d)} ({n})" for d in _dsel_l
                 for n in [str(dias_empresa.de_dia(grupo, R.fecha_de_dia(lunes, d)).get("Name", ""))] if n]
        if _cerr:                                    # v785
            st.info(t(":material/event_busy: The company does not work: {l}.", l=_esc(", ".join(_cerr))))
        datos = R.get_semana(grupo, lunes)
        libres, ocupados = [], []
        foto = foto or presencia.Foto(grupo)
        _et = _etq(staff, grupo)
        for u in staff:
            usr = u["User"]
            nom = _et.get(usr) or u.get("Name") or usr
            _px = {d: foto.de(usr, R.fecha_de_dia(lunes, d), _cruda(datos, usr, d)) for d in _dsel_l}       # v787
            # v678 · libre = libre en esa franja TODOS los días elegidos; si choca en alguno, se dice cuál
            _dias_choque = [d for d in _dsel_l if _px[d]["que"] == presencia.FUERA or _px[d]["choque"]
                            or any(_solapa(ini, fin, it["ini"], it["fin"]) for it in R.celda_items(datos, usr, d))]
            choca = bool(_dias_choque)
            comp = credentials.compliance(usr, certs) if certs else {"cumple": True, "por_tipo": {}}
            todo_vigente = all(e == "vigente" for e in comp["por_tipo"].values())
            estado = "🟢" if (comp["cumple"] and todo_vigente) else ("🟡" if comp["cumple"] else "🔴")
            (ocupados if choca else libres).append(
                {"usr": usr, "nom": nom, "cumple": comp["cumple"], "estado": estado,
                 "pide": next((x["pedida"] for x in _px.values() if x["pedida"]), {}),
                 "fuera": all(_px[d]["que"] == presencia.FUERA for d in _dias_choque),
                 "dias": ", ".join(R.DIAS_LABEL[d] for d in _dias_choque)})
        # v697 · H3 del ciclo 6: la CUADRILLA de la obra primero (marcada), luego quien cumple
        _crew = {x.strip() for x in str((prj or {}).get("FieldAssigned", "")).split(";") if x.strip()}
        libres.sort(key=lambda f: (bool(f["pide"]), 0 if f["usr"] in _crew else 1, 0 if f["cumple"] else 1, f["nom"]))
        # …y si NADIE de la empresa tiene en vigor lo que exige, se dice antes de elegir
        _nadie = [c for c in certs if not any(credentials.compliance(u["User"], [c])["cumple"] for u in staff)]
        if _nadie:
            st.warning(t(":material/badge: Nobody in the company holds a valid {c}: whoever you assign will not meet "
                         "what this project requires.", c=" · ".join(_nadie)))
        _cuando = ", ".join(_fmt_d(d) for d in _dsel_l)

        if not libres:
            st.warning(t(":material/warning: Nobody free on {d} at {a}–{b}.", d=_cuando, a=ini, b=fin))
        else:
            _opts = {f"{f['estado']} {f['nom']}" + ("" if f["cumple"] else " — " + t("not compliant"))
                     + ("  · " + t("crew") if f["usr"] in _crew else "")
                     + ("  · " + t("has asked for time off") if f["pide"] else ""): f["usr"]
                     for f in libres}                  # v564 · «not compliant» con `t()` · v697 · «crew»
            # v564 · sin «Select all»: asignaría a TODA la gente libre de un clic
            _pick = st.multiselect(t("Suggested (free) — choose who to assign:"),
                                   list(_opts), key="ai_pick", select_all=False)
            _piden = [f for f in libres if f["pide"] and f["usr"] in {_opts[x] for x in _pick}]
            if _piden:                               # v787 · Absences lo enseñaba en naranja y aquí se asignaba sin saberlo
                st.warning(t(":material/pending_actions: Waiting for a decision in Planning → Absences: {l}.",
                             l=_esc("; ".join(f"{f['nom']} ({_aus_txt(f['pide'])})" for f in _piden))))
            # v551 · decía «Assign N a «PRJ-0015»»: «a» en español y el ID en vez del nombre
            _nom_prj = str((prj or {}).get("Name") or pid)
            if st.button(t(":material/check: Assign {n} to «{p}»").replace("{n}", str(len(_pick)))
                         .replace("{p}", _nom_prj), key="ai_go",
                         type="primary", width="stretch", disabled=not _pick):
                _hechos, _mal, _sin_acceso = [], [], []
                for _lbl in _pick:
                    _u = _opts[_lbl]
                    ok, _ = _asignar_dias(grupo, lunes, _u, datos.get(_u, {}), _dsel_l, pid, ini, fin)
                    if ok:
                        # ⚠️ v742 · en el tablero y SIN la obra en su cuenta (no la ve en My projects): se dice
                        if not _dar_acceso(pid, _u):
                            _sin_acceso.append(_et.get(_u) or _u)
                        _hechos.append(_et.get(_u) or _u)
                    else:
                        _mal.append(_et.get(_u) or _u)
                # v678 · A QUIÉN y CUÁNDO (H6: decía «Assigned 1 to «C3 —…» on Tue 07:00–15:30.», sin nombre ni fecha)
                if _hechos:
                    flash.exito(t("{who} → «{p}» on {d}, {a}–{b}.", who=", ".join(_hechos), p=_nom_prj, d=_cuando,
                                  a=ini, b=fin))
                # v697 · H3: asignar a quien NO cumple se dice (antes, sin más aviso)
                _sin = [_et.get(_opts[x]) or _opts[x] for x in _pick
                        if not next((f["cumple"] for f in libres if f["usr"] == _opts[x]), True)]
                if _sin and certs:
                    flash.aviso(t("Assigned without {c}: {who}.", c=" · ".join(certs), who=", ".join(_sin)))
                if _mal:
                    flash.error(t("Could not save the board of: {who}.", who=", ".join(_mal)))
                if _sin_acceso:
                    flash.aviso(t("On the board, but the project was not added to their account (they will not see it "
                                  "in My projects): {who}. Assign them in the project's Data.",
                                  who=", ".join(_sin_acceso)))
                st.rerun()
        # v787 · quien está de vacaciones salía como «Busy in that slot»
        _lista = lambda fuera: _esc(", ".join(f["nom"] + (f" ({f['dias']})" if len(_dsel_l) > 1 else "")      # noqa: E731
                                              for f in ocupados if f["fuera"] == fuera))
        if _lista(False):
            st.caption(":material/block: " + t("Busy in that slot") + ": " + _lista(False))
        if _lista(True):
            st.caption(":material/beach_access: " + t("Away") + ": " + _lista(True))


def _radar_scan(grupo, lunes, staff, tidx):
    """Escanea la semana vista y devuelve (choques, sin_cumplir, marcas).

    `marcas` = {(usuario, dia): {"choque", "cert"}} → para que el TABLERO pinte
    DÓNDE está el problema (v292). Antes la KPI decía "Choques de turno: 1" en rojo
    y el tablero no señalaba la celda: había que abrir el Radar para enterarse.
    El dato ya se calculaba aquí y se tiraba.

    ⚠️ El valor es un CONJUNTO, no una etiqueta (v294). En v292 el choque "ganaba"
    al cert en la misma celda y eso ESCONDÍA un problema. Ahora la celda lleva los
    dos anillos y no se pierde nada. (El contador del Radar sigue sin coincidir con
    el nº de anillos, y es correcto: un cert vencido en un proyecto asignado dos
    días es 1 problema y 2 celdas. Son unidades distintas, no una incoherencia.)

    Reusado por el radar, por los KPIs y por el tablero (un solo escaneo, v280/v282).
    """
    from core import credentials
    datos = R.get_semana(grupo, lunes)
    choques, sin_cumplir, _seen = [], [], set()
    try:
        _cerradas = P.ids_cerradas(grupo)    # v676 · H4: una obra cerrada no «bloquea» certificados (sale aparte)
    except Exception:
        _cerradas = set()
    marcas, _comp = {}, {}          # _comp: cachea compliance por (usuario, proyecto)
    # v551 · de QUIÉN es cada línea, para que el Radar las abra (nada pasivo)
    quien = {"choques": [], "certs": []}
    _et = _etq(staff, grupo)
    for u in staff:
        usr = u["User"]
        nom = _et.get(usr) or u.get("Name") or usr
        # ⚠️ DIAS_TODOS, no DIAS: un choque de turno o un certificado que bloquea el
        # sábado es igual de real que el del martes, y el radar es lo que lo caza.
        for d in R.DIAS_TODOS:
            # v788 · unas vacaciones con trabajo puesto encima son un desacuerdo con Absences, no un choque de turnos: salían en las dos
            items = [it for it in R.celda_items(datos, usr, d) if it["asig"] not in presencia.MARCAS]
            ov = False
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    if _solapa(items[i]["ini"], items[i]["fin"], items[j]["ini"], items[j]["fin"]):
                        ov = True
                        break
                if ov:
                    break
            if ov:
                marcas.setdefault((usr, d), set()).add("choque")
                # v551 · « y » y «se solapan» salían en español en la pantalla inglesa
                _lbls = " and ".join(R.etiqueta_de(it["asig"], tidx) for it in items)
                choques.append(f"{nom} · {R.DIAS_LABEL[d]} "
                               f"{R.fecha_de_dia(lunes, d).strftime('%d/%m')}: {_lbls} overlap")
                quien["choques"].append(usr)
            for it in items:
                if it["asig"] in R.ESTADOS:
                    continue
                pid = R.proyecto_de(it["asig"], tidx)
                if not pid or pid in _cerradas:
                    continue
                _k = (usr, pid)
                if _k not in _comp:              # una sola consulta por persona×proyecto
                    prj = P.get_project(pid)
                    certs = [c.strip() for c in str((prj or {}).get("RequiredCerts", "")).split(";")
                             if c.strip()]
                    _comp[_k] = credentials.compliance(usr, certs) if certs else None
                comp = _comp[_k]
                if comp is None or comp["cumple"]:
                    continue
                # ⚠️ La marca va SIEMPRE, aunque el aviso ya se haya listado: `_seen`
                # evita repetir la MISMA línea en el radar, pero cada día afectado
                # tiene su propia celda que señalar.
                marcas.setdefault((usr, d), set()).add("cert")
                if _k in _seen:
                    continue
                _seen.add(_k)
                faltan = [t for t, e in comp["por_tipo"].items() if e in ("vencido", "falta")]
                sin_cumplir.append(f"{nom} → {R.etiqueta_de(it['asig'], tidx)}: "
                                   + ", ".join(faltan))
                quien["certs"].append(usr)
    return choques, sin_cumplir, marcas, quien


def _ir_a_asignar(pid) -> None:
    """v666 · Abre «Assign» con esa obra ya elegida (la clave del selector, antes de pintarlo)."""
    st.session_state["ai_prj"] = str(pid)
    st.session_state["_panel_tool"] = "asignar"


def _radar_sin_gente(grupo, sp):
    """v666 · Las obras en marcha sin nadie esta semana y los jefes sin un día en la suya. Cada línea abre
    «Assign» con la obra elegida (nada pasivo)."""
    if not (sp.get("obras") or sp.get("jefes")):
        return
    _nprj = {str(p.get("ID", "")): str(p.get("Name", "") or p.get("ID", "")) for p in P.list_projects(grupo=grupo)}
    _nom = _etq(grupo=grupo)                # v777 · PLA-20: con dos «Mei Chen», cuál
    _jefes_de, _van = {}, sp.get("fuera", ())
    _nj = lambda u: _nom.get(u, u) + (" · " + t("away all week") if u in _van else "")     # noqa: E731 · v787
    for u, pid in sp.get("jefes", []):
        _jefes_de.setdefault(pid, []).append(_nj(u))
    if sp.get("obras"):
        st.markdown(t("**:blue[:material/event_busy:] Running projects with nobody planned this week:**"))
        for _i, pid in enumerate(sp["obras"]):
            _txt = f"{_nprj.get(pid, pid)} ({pid})"
            if _jefes_de.get(pid):
                _txt += " · " + t("head installer: {x}", x=", ".join(_jefes_de[pid]))
            st.button(_esc(_txt), key=f"radar_sp_{_i}", width="stretch", help=t("Open Assign with this project"),
                      on_click=_ir_a_asignar, args=(pid,))
    _solo = [(u, pid) for u, pid in sp.get("jefes", []) if pid not in set(sp.get("obras", []))]
    if _solo:
        st.markdown(t("**:blue[:material/engineering:] Head installers with no day on their project this week:**"))
        for _i, (u, pid) in enumerate(_solo):
            st.button(_esc(f"{_nj(u)} → {_nprj.get(pid, pid)} ({pid})"), key=f"radar_jf_{_i}",
                      width="stretch", help=t("Open Assign with this project"), on_click=_ir_a_asignar, args=(pid,))


def _ver_en_absences(a, key) -> None:
    """v787 · El botón que lleva a esa ausencia en Absences, abierta en su semana."""
    from core import ausencias_equipo_ui as AE
    if st.button(t(":material/beach_access: Open it in Absences"), key=key, width="stretch"):
        AE.abrir_en(a)
        st.rerun()


def _a_anotar(usuario, marca, f) -> None:
    """v787 · «Leave» u «OFF» elegidos en el tablero abren «Add time off» con esa persona y ese día. Quien llama relanza.

    ⚠️ Escribían una marca que solo conocía el tablero: ni saldo, ni nómina, ni «crew available», y la persona no se enteraba."""
    from core import ausencias as AU, dias_empresa_ui as DU
    DU.abrir("persona", usuario, AU.LIBRE if marca == "OFF" else AU.VACACIONES, f)


def _radar_desacuerdos(grupo, dd):
    """v787 · Donde el tablero y Absences no dicen lo mismo: trabajo puesto un día de ausencia aprobada, y marcas de ausencia que Absences
    no tiene (puestas a mano antes de la v787, o de una cancelada cuyo tablero no se pudo escribir)."""
    if not dd:
        return
    from core import ausencias_equipo_ui as AE
    _nom = _etq(grupo=grupo)
    st.markdown(t("**:orange[:material/sync_problem:] The board and Absences disagree:**"))
    for _i, x in enumerate(dd):
        _q = f"{_nom.get(x['usuario'], x['usuario'])} · {R.DIAS_LABEL[x['dia']]} {x['fecha']:%d/%m} · "
        if x["clase"] == "choque":
            _q += t("has work on the board and is away: {x}", x=_aus_txt(x["aus"]))
        elif x["clase"] == "suelta":
            _q += t("marked off by hand, and Absences does not have it: record it")
        else:
            _q += t("still marked off for {i}, which is no longer in force: free the day", i=x["id"])
        if x["clase"] == "caducada":
            st.button(_esc(_q), key=f"radar_dq_{_i}", width="stretch", on_click=_quitar_marca,
                      args=(grupo, x["fecha"], x["usuario"], x["id"]))
        elif st.button(_esc(_q), key=f"radar_ds_{_i}", width="stretch"):
            if x["clase"] == "choque":
                AE.abrir_en(x["aus"])
            else:
                _a_anotar(x["usuario"], x["marca"], x["fecha"])
            st.rerun()


def _quitar_marca(grupo, f, usuario, aid) -> None:
    """Callback (v787): la marca de una ausencia que ya no está en vigor, fuera de ese día; lo demás que tenga se queda."""
    from core import ausencias as AU

    def _cambia(celdas):
        AU.marca_dia(celdas, f, {"ID": aid}, quitar=True)
        return celdas
    ok, msg = R.cambiar_persona(grupo, R.lunes_de(f), usuario, _cambia)
    (flash.exito if ok else flash.error)(t("That day is free again on the board.") if ok else msg)


def _en_cerradas(grupo, lunes, tidx) -> list:
    """v676 · Quién está en el tablero de la semana en una obra CERRADA (H4 del ciclo 3: installer CI 1 seguía en
    PRJ-0039, terminada el 09/11, esta semana y la siguiente). `[(usuario, pid, [días])]`."""
    try:
        return R.en_obras_cerradas(R.get_semana(grupo, lunes), P.ids_cerradas(grupo), tidx)
    except Exception:
        logger.warning("roster_ui.en_cerradas", exc_info=True)
        return []


def _liberar_cerrada(grupo, pid) -> None:
    """Callback (v676): quita una obra cerrada del tablero desde MAÑANA; lo que ya pasó se queda como se planificó."""
    _man = clock.today(grupo) + timedelta(days=1)
    n = R.limpiar_proyecto(grupo, pid, desde=_man)
    from core.num import dmy as _dmy
    # v677 · con el NOMBRE de la obra (decía «PRJ-0039: 40 day(s) freed…», visto verificando v676)
    _nom = str((P.get_project(pid) or {}).get("Name", "") or "").strip()
    if n is None:                           # v777 · PRA-09: decía «0 day(s) freed», con su tic, y todos seguían en él
        flash.error(t("The board could not be changed just now: {p} is still on it. Try again.", p=_nom or pid))
        return
    flash.exito(t("{p}: {n} day(s) freed on the board from {f}.", p=f"{_nom} ({pid})" if _nom else pid, n=n,
                  f=_dmy(_man.isoformat())))


def _radar_cerradas(grupo, lst):
    """En el Radar, las obras cerradas que siguen en el tablero, con el botón para liberarlas desde mañana (v676)."""
    if not lst:
        return
    _prj = {str(p.get("ID", "")): p for p in P.list_projects(grupo=grupo, incluir_archivados=True)}
    _nom = _etq(grupo=grupo)
    st.markdown(t("**:red[:material/event_busy:] Planned on a closed project or job (completed, cancelled or archived):**"))
    for pid in dict.fromkeys(pid for _u, pid, _d in lst):
        p = _prj.get(pid, {})
        _est = (t("completed") if P.es_completada(p) else t("cancelled") if P.es_cancelada(p) else t("archived"))
        _gente = ", ".join(f"{_nom.get(u, u)} ({len(d)} d)" for u, q, d in lst if q == pid)
        st.markdown(f"{_esc(str(p.get('Name', '') or pid))} ({pid}) · {_esc(_est)} — {_esc(_gente)}")
        st.button(t(":material/event_busy: Free it on the board from tomorrow"), key=f"radar_cerr_{pid}",
                  on_click=_liberar_cerrada, args=(grupo, pid))


def _jornadas_largas(grupo) -> list:
    """Las jornadas cerradas imposibles (`timeclock.jornadas_largas`, v671): también al Radar (H27 del ciclo 2)."""
    try:
        from core import timeclock as _TC
        return _TC.jornadas_largas(grupo)
    except Exception:
        logger.warning("roster_ui.jornadas_largas", exc_info=True)
        return []


def _radar_largas(grupo, lg):
    """En el Radar, las jornadas de más de 16 h: cada línea lleva a Hours, donde se arreglan (v671)."""
    if not lg:
        return
    st.markdown(t("**:red[:material/error:] Workdays of more than 16 h (fix them in Hours):**"))
    for _i, j in enumerate(lg[:6]):
        try:
            from core import timeclock as _TC
            _f = datetime.strptime(j["entrada"], _TC.FMT).strftime("%d/%m/%Y")
        except ValueError:
            _f = j["entrada"][:10]
        if st.button(_esc(f"{j['nombre']} · {_f} · {j['horas']:.2f} h"), key=f"radar_lg_{_i}", width="stretch"):
            st.session_state["_admin_nav_pending"] = ("finanzas", "⏱ Horas")
            st.rerun()


def _radar_personal(grupo, lunes, staff, tidx, scan=None, sp=None, dd=()):
    """Radar de personal: choques de turno + certificados que bloquean (v280).
    v287: se abre desde la fila de herramientas del Panel (ya no es un expander).
    v666: y lo que a la semana le falta (`sp`, de `roster.sin_planificar`)."""
    # ⚠️ `_radar_scan` devuelve 3 elementos desde v292 (el 3º son las marcas del
    # tablero). Se indexa en vez de desempaquetar para no romper al añadir más.
    _sc = scan if scan is not None else _radar_scan(grupo, lunes, staff, tidx)
    choques, sin_cumplir = _sc[0], _sc[1]
    if sp is None:
        try:
            sp = R.sin_planificar(grupo, lunes)
        except Exception:
            logger.warning("roster_ui.sin_planificar", exc_info=True)
            sp = {"obras": [], "jefes": []}
    _lg = _jornadas_largas(grupo)                          # v671 · H27
    _ce = _en_cerradas(grupo, lunes, tidx)                 # v676 · H4 del ciclo 3
    n = (len(choques) + len(sin_cumplir) + len(sp.get("obras", [])) + len(sp.get("jefes", []))
         + len(_lg) + len({pid for _u, pid, _d in _ce}) + len(dd))
    # ⚠️ v552 · La ficha que se abrió desde una línea se pinta DEBAJO de esa línea, no
    # arriba del Panel: desde la altura del Radar quedaba 373 px por encima de la vista y
    # el clic parecía no hacer nada (medido en producción). `_panel_ficha_en` = la key
    # de la línea; `render_planificacion` no la pinta arriba mientras el Radar está abierto.
    _fic = st.session_state.get("_panel_ficha")
    _en = str(st.session_state.get("_panel_ficha_en") or "")
    _pintada = False
    with st.container():   # v287: vive en la fila de herramientas del Panel
        if not n:
            # v725 · desde el Panel ya no se llega aquí con nada que avisar: «Needs attention» vacía no se abre y la
            # ficha que venía de una de sus líneas sale ARRIBA (`render_planificacion`, `_atn`)
            st.success(t("No shift clashes and no blocking certificates this week."))
            return
        # ⚠️ v551 · Cada línea es un BOTÓN que abre la ficha rápida de esa persona (nada
        # pasivo): ahí están sus certificados y «See full record». El 4º elemento del
        # escaneo dice de quién es cada línea (se indexa, como pedía v292).
        _q = _sc[3] if len(_sc) > 3 else {"choques": [], "certs": []}
        # ⚠️ v553 · En 1.64 el texto lo centran el `div` y el `span` INTERIORES del botón
        # (`justify-content:center`), no el botón: con solo la regla del botón salía
        # centrado (84-99 px del borde). Probado en vivo: con los dos, a 13 px.
        st.markdown('<style>[class*="st-key-radar_"] button,'
                    '[class*="st-key-radar_"] button > div,'
                    '[class*="st-key-radar_"] button > div > span{'
                    'justify-content:flex-start!important;text-align:left!important;}'
                    '</style>', unsafe_allow_html=True)
        for _tit, _lst, _usrs, _pre in (
                (t("**:orange[:material/warning:] Shift clashes:**"), choques, _q["choques"], "ch"),
                (t("**:red[:material/block:] Blocking certificates:**"), sin_cumplir,
                 _q["certs"], "ce")):
            if not _lst:
                continue
            st.markdown(_tit)
            for _i, c in enumerate(_lst):
                _u = _usrs[_i] if _i < len(_usrs) else ""
                _kl = f"radar_{_pre}_{_i}"
                if st.button(_esc(c), key=_kl, width="stretch", disabled=not _u):
                    if _en == _kl and _fic == _u:          # la misma línea otra vez: cerrar
                        st.session_state.pop("_panel_ficha", None)
                        st.session_state.pop("_panel_ficha_en", None)
                    else:
                        st.session_state["_panel_ficha"] = _u
                        st.session_state["_panel_ficha_en"] = _kl
                        st.session_state["_fp_ir"] = True          # v553 · llevar la vista
                    st.rerun()
                # ⚠️ La línea Y la persona: si la lista cambió entre pasadas (se editó el
                # tablero), la misma key puede ser ya de otra persona.
                if _fic and _en == _kl and _fic == _u and not _pintada:
                    _ficha_rapida(grupo, _fic)
                    _pintada = True
        if _fic and _en.startswith("radar_") and not _pintada:
            _ficha_rapida(grupo, _fic)         # su línea se movió o desapareció: al final
        _radar_desacuerdos(grupo, dd)          # v787
        _radar_cerradas(grupo, _ce)            # v676
        _radar_sin_gente(grupo, sp)            # v666
        _radar_largas(grupo, _lg)              # v671


def _ficha_rapida(grupo, usuario):
    """Tarjeta compacta de una persona (al clic en su nombre, v282): contacto, asignación
    de hoy (con franja), certificados y un botón a su ficha 360° completa."""
    from core import credentials
    u = auth.get_user(usuario) or {}
    nom = u.get("Name") or usuario          # ⚠️ CRUDO: lo consume el deep-link de abajo
    _nom_v = _etq([u], grupo).get(usuario) or nom      # el que se pinta
    # v553 · con clave: el script de abajo la busca por `.st-key-fp_card`
    with st.container(border=True, key="fp_card"):
        # ⚠️ v553 · Recién abierta, la página baja LO JUSTO para que se vea entera
        # (`block: nearest`: si ya se ve, no se mueve). Desde el fondo del Radar quedaba
        # cortada 114 px por debajo (medido en producción, v552). UNA sola vez por
        # apertura (`_fp_ir`): si fuera en cada pasada, cualquier clic devolvería la
        # vista a la ficha. El recuadro del script va FUERA del flujo (`position:
        # absolute`): uno de 1 px en el flujo deja 1 px + el hueco entre elementos.
        if st.session_state.pop("_fp_ir", False):
            # ⚠️ En 1.64 el contenedor va dentro de un `stLayoutWrapper` de 0 px que SIGUE
            # en el flujo: el hueco de la ficha (9,6 px) se le aplicaba igual (223 px con
            # el script, 213 sin él; medido en una mini-app 1.64). Se saca también a él.
            with st.container(key="fp_ir"):        # el estilo va DENTRO: tampoco ocupa
                st.markdown("<style>.st-key-fp_ir,[data-testid=\"stLayoutWrapper\"]:has(> "
                            ".st-key-fp_ir){position:absolute!important;width:1px;"
                            "height:1px;overflow:hidden;opacity:0;pointer-events:none;}"
                            "</style>", unsafe_allow_html=True)
                from core import incrustar
                # Espera a que la pasada TERMINE (`data-test-script-state`): el script
                # puede arrancar con la ficha aún a medio pintar, y «nearest» se mediría
                # con una altura que no es la final. Tope: 4 s.
                incrustar.script(
                    "<script>(function(){try{var D=window.parent.document,n=0;"
                    "function ir(){var c=D.querySelector('.st-key-fp_card'),"
                    "a=D.querySelector('[data-testid=\"stApp\"]'),"
                    "s=a?a.getAttribute('data-test-script-state'):'notRunning';"
                    "if(c&&s!=='running'){c.scrollIntoView({behavior:'smooth',"
                    "block:'nearest'});return;}"
                    "if(++n<40)setTimeout(ir,100);}setTimeout(ir,150);}catch(e){}})();"
                    "</script>")
        cA, cB = st.columns([5, 1])
        cA.markdown(f"**{_esc(_nom_v)}**"
                    + (f" · {_esc(u.get('Role', ''))}" if u.get("Role") else ""))
        if cB.button("✕", key="fp_close"):
            st.session_state.pop("_panel_ficha", None)
            st.session_state.pop("_panel_ficha_en", None)      # v552
            st.rerun()
        _cont = []
        if str(u.get("Email", "")).strip():
            _cont.append(f":material/mail: {_esc(u.get('Email'))}")
        if str(u.get("TelegramChatID", "")).strip():
            _cont.append(":material/send: Telegram")
        st.caption(" · ".join(_cont) if _cont else t(":material/warning: No contact details on record"))

        aa = R.asignaciones_dia(grupo, usuario)
        if aa:
            _h = " · ".join(
                a["etiqueta"] + (f" {R.franja_label(a['ini'], a['fin'])}"
                                 if R.franja_label(a["ini"], a["fin"]) else "")
                for a in aa if a.get("etiqueta"))
            st.markdown(f":material/today: **Today:** {_esc(_h)}")
        else:
            _x = presencia.Foto(grupo).de(usuario, clock.today(grupo))          # v787
            st.caption(t(":material/today: Today: off, {n}", n=_esc(str(_x["empresa"].get("Name", "")))) if _x["que"] == presencia.CERRADO
                       else t(":material/today: Today: away, {x}", x=_esc(_aus_txt(_x["aus"]))) if _x["aus"]
                       else t(":material/today: Today: no assignment"))

        try:
            creds = credentials.list_for(usuario)
            _ic = {"vigente": "🟢", "por_vencer": "🟡", "vencido": "🔴"}
            bits = [f"{_ic.get(credentials.status(c.get('ExpiryDate')) or 'vigente', '🟢')} "
                    f"{c.get('Type')}" for c in creds]
            st.caption(":material/badge: " + (" · ".join(bits) if bits else "No certificates"))
        except Exception:
            pass

        if st.button(t("→ See full record"), key="fp_full", width="stretch"):
            st.session_state["gp_fichasel"] = f"{nom} ({usuario})"
            st.session_state["_admin_nav_pending"] = ("planificacion", "👷 Usuarios")
            st.rerun()


def _panel_kpis(grupo, lunes, staff, datos, choques, sin_cumplir, dias=None, sp=None, quien=None, foto=None):
    """Fila de KPIs del Panel, con el kit de diseño COPEX (v282/v283).
    `dias` = los visibles: «Libres hoy» solo dice «—» si hoy NO está en pantalla
    (antes decía «fin de semana» aunque el sábado estuviera planificado, v390).
    v725 (diseño visual 5, decisión D3 del usuario): lo que se mira por la mañana — en obra hoy, libres, choques,
    obras sin nadie y fichados —; «Blocking certs» pasa a «Needs attention» (sale cuando hay alguno). En el móvil,
    de dos en dos (como «Today» de Timeclock, v718)."""
    dias = dias or R.DIAS
    sp = sp or {"obras": [], "jefes": []}
    from core import timeclock
    ab = timeclock.open_now(grupo) if timeclock.is_configured() else []
    fich = len({(s["usuario"] or s["nombre"]) for s in ab})
    en_prj = len({(s["usuario"] or s["nombre"]) for s in ab
                  if s["tipo"] == timeclock.TIPO_PROYECTO})
    off = (clock.today() - lunes).days
    d = (R.DIAS_TODOS[off] if (0 <= off < len(R.DIAS_TODOS)
                               and R.DIAS_TODOS[off] in dias) else None)
    # v676 · en fin de semana, con la semana SIGUIENTE a la vista (H3 del ciclo 3), los libres del LUNES: decía
    # «Free today: — today is not in this view» justo cuando se planifica el lunes
    _lbl_libres, _lbl_obra = t("Free today"), t("Assigned today")
    if d is None and clock.today().weekday() >= 5 and lunes == R.semana_de_trabajo():
        d, _lbl_libres, _lbl_obra = "lun", t("Free on Monday"), t("Assigned on Monday")
    staff = _activos(staff)                 # v777 · PLA-11: quien ya no entra no es «libre» ni es de los N
    # v785 · en un festivo o un cierre nadie está «libre»: está librando
    _cer = dias_empresa.de_dia(grupo, R.fecha_de_dia(lunes, d)) if d else {}
    foto = foto or presencia.Foto(grupo)                   # v787 · la regla de todas las pantallas
    _hoy = {u["User"]: foto.de(u["User"], R.fecha_de_dia(lunes, d), _cruda(datos, u["User"], d))["que"] for u in staff} if d else {}
    libres = [u for u in staff if _hoy.get(u["User"]) == presencia.LIBRE]
    en_obra = [u for u in staff if _hoy.get(u["User"]) == presencia.OBRA]
    _van = sum(1 for q in _hoy.values() if q == presencia.FUERA)
    _et = _etq(staff, grupo)
    _con_choque = sorted({_et.get(u) or u for u in (quien or {}).get("choques", [])})
    _antes = bool(d) and clock.now().strftime("%H:%M") < R.TURNO_DEFAULT[0]
    # ⚠️ v551 · Tarjetas ACTIVAS (regla del usuario: nada pasivo), mismo kit que las del Home (`cpxkpi_`). v725 · en
    # obra → la vista Día; libres → Assign; choques y obras sin nadie → «Needs attention»; fichados → Compliance.
    _kp = [("pnl_obra", ":material/engineering:", _lbl_obra, (len(en_obra) if d else "—"),
            t("of {n} people · {m} away", n=len(staff), m=_van) if _van else t("of {n} people · see the day", n=len(staff)),
            theme.AZUL, {"vista": "🕐 Día"}),
           ("pnl_libres", ":material/event_available:", _lbl_libres,
            (len(libres) if d else "—"),
            (", ".join((_et.get(u["User"]) or u["User"]) for u in libres[:2]) +
             ("…" if len(libres) > 2 else "")) if libres else
            str(_cer.get("Name", "")) if _cer else (t("no gaps") if d else t("today is not in this view")),
            theme.VERDE if libres else theme.GRIS_TXT, {"tool": "asignar"}),
           ("pnl_choques", ":material/error:", t("Shift clashes"), len(choques),
            (", ".join(_con_choque[:2]) + ("…" if len(_con_choque) > 2 else "")) if choques
            else t("overlapping time slots"), theme.ROJO if choques else theme.GRIS_TXT, {"atencion": True}),
           ("pnl_sinnadie", ":material/person_off:", t("Projects with nobody"), len(sp.get("obras", [])),
            t("running, this week"), theme.AMBAR if sp.get("obras") else theme.GRIS_TXT, {"atencion": True}),
           ("pnl_fich", ":material/sensors:", t("Clocked in now"), fich,
            (t("the shift starts at {h}", h=R.TURNO_DEFAULT[0]) if _antes and not fich
             else t("{n} on a project", n=en_prj)), theme.VERDE if fich else theme.GRIS_TXT,
            {"tool": "cumpl"})]
    st.markdown("<style>" + "".join(
        f".st-key-cpxkpi_{k} button{{border-left-color:{col}!important;}}"
        # v555 · la CIFRA es texto: el ámbar, en su versión legible (v328)
        f".st-key-cpxkpi_{k} button p:nth-child(2)"
        f"{{color:{ {theme.AMBAR: theme.AMBAR_TXT}.get(col, col)}!important;}}"
        for k, _i, _l, _v, _p, col, _a in _kp)
        # ⚠️ v729 · las cinco en una fila piden ~985 px: «PROJECTS WITH NOBODY» mide 152 px (184 con el relleno) —
        # medido en producción (v728): a 1024 px tenía 146 y salía «…», y a 800 también «Assigned today» y «Clocked
        # in now». Por el SITIO que hay (`@container`), no por la pantalla: el menú abierto también lo quita.
        # Bajo 1000, de tres en tres (3 + 2, la última sin estirar: como el Home y `theme.por_fila`); bajo 600, de
        # dos en dos y «Projects with nobody» la ÚLTIMA, que va a lo ancho (en una de 172 px no cabe).
        + ".st-key-pnl_kpis{container-type:inline-size}"
          "@container (max-width:1000px){.st-key-pnl_kpis [data-testid='stHorizontalBlock']{flex-wrap:wrap!important}"
          ".st-key-pnl_kpis [data-testid='stColumn']{flex:0 1 calc((100% - 2rem) / 3)!important;"
          "min-width:calc((100% - 2rem) / 3)!important}}"
          "@container (max-width:600px){.st-key-pnl_kpis [data-testid='stColumn']{flex:1 1 calc(50% - 0.5rem)!important;"
          "min-width:calc(50% - 0.5rem)!important}"
          ".st-key-pnl_kpis [data-testid='stColumn']:has(.st-key-cpxkpi_pnl_sinnadie){order:9}}"
        # v725 · en el MÓVIL, de dos en dos (de una en una ocupaban ~500 px antes de la semana). ⚠️ Va DETRÁS de lo
        # de v729: misma especificidad, gana (su hueco de 8 px)
        + "@media (max-width: 640px){.st-key-pnl_kpis [data-testid='stHorizontalBlock']{flex-wrap:wrap!important;"
          "gap:8px!important}.st-key-pnl_kpis [data-testid='stColumn']{min-width:calc(50% - 4px)!important;"
          "flex:1 1 calc(50% - 4px)!important}}</style>", unsafe_allow_html=True)
    with st.container(key="pnl_kpis"):
        for _col, (k, ico, lbl, val, pie, _c, accion) in zip(st.columns(len(_kp)), _kp):
            if _col.button(f"{ico} {lbl}\n\n{val}\n\n{pie}", key=f"cpxkpi_{k}", width="stretch"):
                st.session_state["_pnl_ir"] = accion
                st.rerun()

def _confirmar_copia(grupo, lunes, staff, datos):
    """Confirmación de «Copy previous week» (v551): quién recibe la semana anterior y a
    quién se le PISA lo que ya tiene en esta. `datos` = la semana destino (la que se ve)."""
    origen = R.get_semana(grupo, lunes - timedelta(days=7)) or {}
    _nom = _etq(staff, grupo)
    # ⚠️ v676 · lo de obras CERRADAS no se copia, y se dice (H4 del ciclo 3: arrastraba una obra terminada semana a semana)
    try:
        _cerradas = P.ids_cerradas(grupo)
    except Exception:
        _cerradas = set()
    _tidx = R.trabajos_idx(grupo)
    _no_copia = R.en_obras_cerradas(origen, _cerradas, _tidx)
    # «Tiene algo» = un trabajo O una nota en cualquier día: una semana con solo notas
    # («vehicle, equipment…») también se pierde entera al copiar encima.
    def _con_algo(sem):
        return any(R._norm_cell((sem or {}).get(d, {}))["items"]
                   or str(R._norm_cell((sem or {}).get(d, {}))["nota"]).strip()
                   for d in R.DIAS_TODOS)
    # ⚠️ v777 · PLA-06: con la MISMA cuenta que escribe (`mezcla_copia`): a quién se le pierde algo de esta semana, y a quién se le
    # respetan su ausencia y sus trabajos (decía «replace» y se llevaba unas vacaciones aprobadas)
    def _pierde(hoy, tras):
        for d in R.DIAS_TODOS:
            a, b = R._norm_cell((hoy or {}).get(d)), R._norm_cell(tras.get(d))
            if [i for i in a["items"] if i not in b["items"]] or (a["nota"].strip() and a["nota"] != b["nota"]):
                return True
        return False
    # v785 · y sin los días en que la empresa no trabaja en ESTA semana, como al escribir
    _tras = {u: R.mezcla_copia(R._sin_cierres(grupo, lunes, u, sem), datos.get(u, {}), _cerradas, _tidx) for u, sem in origen.items()}
    pisa = [u for u in origen if _con_algo(datos.get(u, {})) and _pierde(datos.get(u), _tras[u])]
    _fuera = [u for u in origen if any(R.con_estado(c) for c in (datos.get(u) or {}).values())]
    _bajas = [u for u, sem in origen.items() if any(R.es_ausencia(c) for c in (sem or {}).values())]
    with st.container(border=True, key="ros_copiar_conf"):
        if not origen:
            st.info(t("The previous week is empty: there is nothing to copy."))
        else:
            st.markdown(t("**Copy the previous week into this one?** {n} person(s) will get "
                          "the previous week's plan.").replace("{n}", str(len(origen))))
            if pisa:
                st.warning(t(":material/warning: This will **replace** what this week already "
                             "has for: {who}.").replace(
                    "{who}", _esc(", ".join(_nom.get(u, u) for u in pisa))))
            else:
                st.caption(t("Nobody's plan for this week will be replaced."))
            if _fuera:
                st.caption(t(":material/beach_access: Their leave, days off and training of this week stay as they are: {l}.",
                             l=_esc(", ".join(_nom.get(u, u) for u in _fuera))))
            if _bajas:
                st.caption(t(":material/event_busy: Leave of the previous week is not copied: {l}.",
                             l=_esc(", ".join(_nom.get(u, u) for u in _bajas))))
            _cerr = [f"{R.DIAS_LABEL[d]} {R.fecha_de_dia(lunes, d):%d/%m} ({n})" for d in R.DIAS_TODOS
                     for n in [str(dias_empresa.de_dia(grupo, R.fecha_de_dia(lunes, d)).get("Name", ""))] if n]
            if _cerr:                                # v785
                st.caption(t(":material/event_busy: Not copied, the company does not work: {l}.", l=_esc(", ".join(_cerr))))
            if _no_copia:
                # v677 · con el NOMBRE de la obra (decía «installer CI 1 → PRJ-0039», visto verificando v676)
                _np = {str(p.get("ID", "")): str(p.get("Name", "") or "")
                       for p in P.list_projects(grupo=grupo, incluir_archivados=True)}
                st.info(t(":material/event_busy: Not copied (the project is closed): {x}.", x=_esc(", ".join(
                    f"{_nom.get(u, u)} → {_np.get(pid) or pid} ({pid})" for u, pid, _d in _no_copia))))
        c1, c2 = st.columns(2)
        if origen and c1.button(t(":material/content_copy: Yes, copy it"), key="ros_copy_si",
                                type="primary", width="stretch"):
            st.session_state.pop("_ros_copiar", None)
            ok, msg = R.copiar_semana(grupo, lunes - timedelta(days=7), lunes, cerradas=_cerradas)
            (flash.exito if ok else flash.error)(msg)
            st.rerun()
        if c2.button(t("Cancel"), key="ros_copy_no", width="stretch"):
            st.session_state.pop("_ros_copiar", None)
            st.rerun()


def render_planificacion(grupo):
    # ⚠️ SIN cabecera propia: `home_ui._sub_header` ya pinta "## Planificación · Panel"
    # justo encima. Un "#### Panel de personal" aquí repetía el título en la misma
    # pantalla (mismo caso que el % de avance duplicado de v212).
    if not R.is_configured():
        st.warning(t("Planning needs Google Sheets configured."))
        return

    # v787 · «Leave» desde una celda abre la ventana de Absences AQUÍ; lo que apunta se escribe antes de pintar (acción diferida)
    from core import ausencias_ui, dias_empresa_ui
    ausencias_ui._accion_pendiente(grupo, str((st.session_state.get("auth") or {}).get("usuario", "")))
    if not st.session_state.get("_admin_nav_pending"):
        st.session_state.pop("_aus_ver", None)             # la que se abrió en Absences desde aquí: al volver, ya se vio
    lunes = _semana_activa()
    tidx  = R.trabajos_idx(grupo)
    datos = R.get_semana(grupo, lunes)
    staff = _staff(grupo, datos)
    if not staff:
        st.info(t("You have no workers yet. Add them in Planning → Workers."))
        return

    # Días VISIBLES de esta semana: los cinco de siempre + los extra que tengan algo
    # asignado o se hayan añadido a mano (v390).
    dias = R.dias_con_datos(datos, _extra_pedidos(lunes))

    # ── v551 · Lo que pidió una tarjeta KPI (se aplica ANTES de crear los widgets
    #    cuyas claves toca: regla v111) ──
    _ir = st.session_state.pop("_pnl_ir", None)
    if _ir:
        # v725 · el Radar ya no es una herramienta de abajo: es «Needs attention», arriba (un enlace viejo con
        # «radar» también la abre)
        if _ir.get("tool") == "radar" or _ir.get("atencion"):
            st.session_state["_pnl_atencion"] = True
        elif _ir.get("tool"):
            st.session_state["_panel_tool"] = _ir["tool"]
        if _ir.get("vista"):
            st.session_state["cpxseg_vista"] = _ir["vista"]
    if st.session_state.get("_panel_tool") == "radar":          # v725 · una sesión de antes
        st.session_state["_panel_tool"] = ""
        st.session_state["_pnl_atencion"] = True

    # ── KPIs + estado en vivo (un solo escaneo del radar, reusado en los KPIs) ──
    _scan = _radar_scan(grupo, lunes, staff, tidx)
    # v666 · obras en marcha sin nadie y jefes sin días en la suya (aparte: `_radar_scan` no cambia)
    try:
        _sp = R.sin_planificar(grupo, lunes)
    except Exception:
        logger.warning("roster_ui.sin_planificar", exc_info=True)
        _sp = {"obras": [], "jefes": []}
    foto = presencia.Foto(grupo)                           # v787 · quién viene cada día: la misma regla que Absences
    _dd = presencia.desacuerdos(foto, lunes, datos, dias, staff)
    _panel_kpis(grupo, lunes, staff, datos, _scan[0], _scan[1], dias=dias, sp=_sp, quien=_scan[3], foto=foto)
    # v725 · lo que cuenta «Needs attention» (antes «Radar (N)»), ANTES de la ficha: «abierta» es abierta Y con algo
    # dentro; abierta y vacía no se pinta, y la ficha que se abrió desde una de sus líneas tiene que salir arriba
    _lg = _jornadas_largas(grupo)                          # v671 · H27
    _ce = {pid for _u, pid, _d in _en_cerradas(grupo, lunes, tidx)}   # v676 · H4 del ciclo 3
    _n_rad = len(_scan[0]) + len(_scan[1]) + len(_sp["obras"]) + len(_sp["jefes"]) + len(_lg) + len(_ce) + len(_dd)
    _atn = bool(st.session_state.get("_pnl_atencion")) and _n_rad > 0

    # ── Ficha rápida (aparece al tocar un nombre en el tablero) ──
    # ⚠️ v552 · La abierta desde una línea del Radar se pinta DENTRO del Radar, bajo su
    # línea; aquí solo si el Radar ya no está abierto (si no, no se vería en ningún sitio).
    # v725 · el Radar abierto = «Needs attention» abierta y con algo dentro (`_atn`)
    if st.session_state.get("_panel_ficha") and not (
            st.session_state.get("_panel_ficha_en") and _atn):
        _ficha_rapida(grupo, st.session_state["_panel_ficha"])

    # ── BARRA: semana + vista + «⋯», en UNA fila (v291; v725, diseño visual 5) ───────────
    # Antes eran CUATRO bandas apiladas entre los KPIs y el tablero (v291 las juntó). v725: «Today», el rango con los
    # DOS meses («30/11 – 04/12»; decía «30 – 04/12») y lo de poco uso —sábado, domingo, copiar la semana— en «⋯» (v732: a la vista otra vez)
    # (era una fila entera). La línea «Wed 02/12 · 4 on site · 6 unassigned» se fue: lo dicen las cifras. Y la vista
    # «Free» también (D1 del usuario): los huecos se ven en la semana y «Free today» los nombra.
    # ⚠️ v394: el reparto sale de MEDIR la fila; en el móvil, tres filas (◀ rango ▶ · Week | Day · Sat Sun Copy, v732).
    st.markdown("""
<style>
/* Acotado a ESTE segmentado: los de otras pantallas conservan el aire del kit. */
[class*="st-key-cpxseg_vista"] div[role="radiogroup"] > label {
  padding: 6px 8px !important;
}
.st-key-ros_barra [data-testid="stHorizontalBlock"] { align-items: center; max-width: 1000px; }
.st-key-ros_barra { container-type: inline-size; }
@container (max-width: 840px) {
  .st-key-ros_barra [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; row-gap: 8px !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(6),
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(7) { flex: 0 0 100px !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(8) { flex: 0 0 220px !important; }
}
@media (max-width: 640px) {
  .st-key-ros_barra [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; row-gap: 8px !important; }
  .st-key-ros_barra [data-testid="stColumn"] { min-width: 0 !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(1),
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(3) { flex: 0 0 48px !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(2) { flex: 1 1 calc(100% - 120px) !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(4) { display: none !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(5) { flex: 1 1 100% !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(6),
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(7) { flex: 1 1 calc(25% - 6px) !important; }
  .st-key-ros_barra [data-testid="stColumn"]:nth-child(8) { flex: 1 1 calc(50% - 6px) !important; }
}
</style>""", unsafe_allow_html=True)
    _sem_hoy = R.semana_de_trabajo()
    # Una sesión abierta en «Free» (la vista se fue): en v369 un radio con un valor que ya no está entre sus opciones
    # reventaba; en 1.67 Streamlit vuelve solo a la primera (medido con AppTest). Se corrige aquí igual, para que el
    # estado de la sesión diga la vista que se ve.
    _VISTAS = ["📋 Tablero", "🕐 Día"]
    if st.session_state.get("cpxseg_vista") not in _VISTAS:
        st.session_state["cpxseg_vista"] = "📋 Tablero"
    with st.container(key="ros_barra"):
        b1, b2, b3, b4, b5, b6, b7, b8 = st.columns([0.4, 1.1, 0.4, 0.7, 1.7, 0.75, 0.75, 1.7], gap="xxsmall")
        if b1.button("◀", key="ros_prev", width="stretch"):
            st.session_state["ros_lunes"] = (lunes - timedelta(days=7)).isoformat()
            st.rerun()
        b2.markdown(f"<div style='text-align:center;font-weight:700;font-size:14px;white-space:nowrap'>"
                    f"{R.fecha_de_dia(lunes, dias[0]).strftime('%d/%m')} – "
                    f"{R.fecha_de_dia(lunes, dias[-1]).strftime('%d/%m')}</div>", unsafe_allow_html=True)
        if b3.button("▶", key="ros_next", width="stretch"):
            st.session_state["ros_lunes"] = (lunes + timedelta(days=7)).isoformat()
            st.rerun()
        if b4.button(t("Today"), key="ros_hoy", width="stretch", disabled=(lunes == _sem_hoy),
                     help=t("Back to this week")):
            st.session_state["ros_lunes"] = _sem_hoy.isoformat()
            st.rerun()
        _vista = b5.radio(
            t("view"), _VISTAS, horizontal=True,
            key="cpxseg_vista", label_visibility="collapsed",   # cpxseg_ = segmentado del kit
            help=t("**Week**: assign by tapping a day (each day is edited on its own).  ·  **Day**: the crew on a "
                   "clock, to see what time each person is on and where the gaps are."),
            format_func=lambda o: {
                "📋 Tablero": t(":material/calendar_view_week: Week"),
                "🕐 Día": t(":material/schedule: Day")}.get(o, o))
        # v732 · A LA VISTA otra vez (decisión del usuario, 07/12/2026: «es mejor mantener los botones de sábado,
        # domingo y copiar semana»); v725 los había metido en un «⋯». En el móvil bajan a una fila suya.
        _control_dias(lunes, datos, dias, cols=(b6, b7))
        if b8.button(t(':material/assignment: Copy previous week'), key='ros_copy', width='stretch',
                     help=t("Copies last week's board for everyone; it asks before overwriting anything")):
            st.session_state["_ros_copiar"] = lunes.isoformat()
            st.rerun()
    # ⚠️ v551 · Copiar PIDE CONFIRMACIÓN (decisión del usuario). `copiar_semana` reescribe
    # la semana ENTERA de cada persona que tenía algo la semana anterior: lo que se haya
    # cambiado esta semana para esa persona se perdía con un clic, sin aviso. Se dice a
    # quién se le pisa algo antes de hacerlo.
    if st.session_state.get("_ros_copiar") == lunes.isoformat():
        _confirmar_copia(grupo, lunes, staff, datos)

    # ── v725 · «Needs attention» ARRIBA: era «Radar (N)», abajo del todo y cerrado (lo que cuenta, arriba) ───
    with st.container(border=True, key="ros_atn"):
        a1, a2 = st.columns([5, 1.3], vertical_alignment="center")
        _et_a = _etq(staff, grupo)
        _quien = sorted({_et_a.get(u) or u for u in _scan[3].get("choques", [])})
        _partes = []
        if _scan[0]:
            _partes.append((t(":red[:material/error: **{n} shift clashes**]", n=len(_scan[0])) if len(_scan[0]) > 1
                            else t(":red[:material/error: **1 shift clash**]")) + " · " + _esc(", ".join(_quien)))
        if _sp["obras"]:
            _partes.append(t(":orange[:material/person_off: **{n} running projects with nobody this week**]",
                             n=len(_sp["obras"])) if len(_sp["obras"]) > 1
                           else t(":orange[:material/person_off: **1 running project with nobody this week**]"))
        # v787 · el que está de vacaciones toda la semana no es un olvido: se dice aparte
        _van = {u for u, _p in _sp["jefes"]} & set(_sp.get("fuera", ()))
        _olv = [u for u, _p in _sp["jefes"] if u not in _van]
        if _olv:
            _partes.append(t(":orange[:material/supervisor_account: **{n} head installers with no day on their project**]",
                             n=len(_olv)) if len(_olv) > 1
                           else t(":orange[:material/supervisor_account: **1 head installer with no day on their project**]"))
        if _van:
            _partes.append(t(":orange[:material/beach_access: **{n} head installers away all week**]", n=len(_van)) if len(_van) > 1
                           else t(":orange[:material/beach_access: **1 head installer away all week**]"))
        if _dd:
            _partes.append(t(":orange[:material/sync_problem: **{n} days that do not match Absences**]", n=len(_dd)) if len(_dd) > 1
                           else t(":orange[:material/sync_problem: **1 day that does not match Absences**]"))
        if _scan[1]:
            _partes.append(t(":orange[:material/shield: **{n} blocking certificates**]", n=len(_scan[1])) if len(_scan[1]) > 1
                           else t(":orange[:material/shield: **1 blocking certificate**]"))
        if _lg:
            _partes.append(t(":orange[:material/more_time: **{n} long workdays**]", n=len(_lg)) if len(_lg) > 1
                           else t(":orange[:material/more_time: **1 long workday**]"))
        if _ce:
            _partes.append(t(":orange[:material/lock: **{n} closed projects or jobs still planned**]", n=len(_ce)) if len(_ce) > 1
                           else t(":orange[:material/lock: **1 closed project or job still planned**]"))
        a1.markdown(t("**Needs attention**") + " — " + ("  ·  ".join(_partes) if _partes
                                                         else t(":green[:material/check_circle: all clear this week]")))
        if _n_rad and a2.button(t("Hide") if _atn else t("See all {n}", n=_n_rad), key="ros_atn_btn",
                                width="stretch"):
            st.session_state["_pnl_atencion"] = not _atn
            st.rerun()
        if _atn:
            _radar_personal(grupo, lunes, staff, tidx, scan=_scan, sp=_sp, dd=_dd)

    if _vista == "🕐 Día":
        # El día por defecto: hoy si está en la semana visible, si no el primero.
        _dsel = st.radio(t("Day"), dias, index=_idx_hoy(lunes, dias), horizontal=True,
                         key="cpxseg_diavista", label_visibility="collapsed",
                         format_func=lambda d: f"{R.DIAS_LABEL[d]} "
                         f"{R.fecha_de_dia(lunes, d).strftime('%d/%m')}")
        _vista_dia_cuadrilla(grupo, lunes, staff, datos, tidx, _dsel, foto)
    else:
        _tablero_editable(grupo, lunes, staff, datos, tidx, marcas=_scan[2], dias=dias, foto=foto)
        # ── El día abierto desde una celda (v387), a ancho completo bajo el tablero ──
        # ⚠️ Se guarda la SEMANA junto a la persona y el día: al navegar de semana,
        # el mismo (usuario, día) sería otra fecha con otros datos — se cierra sola
        # en vez de enseñar el día equivocado. Igual si esa persona ya no está.
        _da = st.session_state.get("_dia_abierto") or {}
        _u = next((x for x in staff if x["User"] == _da.get("u")), None)
        if _u and _da.get("wk") == lunes.isoformat() and _da.get("d") in dias:
            # v710 · con clave, para que la agenda del Home (que abre aquí el día de una persona) baje hasta él
            from core import projects_ui as _PU
            with st.container(key="ros_dia_abierto"):
                _PU._bajar_a("ros_dia_abierto", "_ros_dia_bajar")
                _vista_dia(grupo, lunes, _u["User"], _etq(staff, grupo).get(_u["User"]) or _u["User"],
                           _da["d"], datos, tidx)
        elif _da:
            st.session_state.pop("_dia_abierto", None)

    # ── HERRAMIENTAS: una fila, un panel (v287) ─────────────────────────────
    # Antes eran 5 bloques APILADOS y el Panel se leía como una lista. Ahora es una fila de accesos y solo se abre
    # el elegido. v293: «En vivo» y «Plan vs real» = «Compliance». v725: el Radar ya está ARRIBA («Needs
    # attention»), y la abierta se RESALTA (no se distinguía de las cerradas).
    _TOOLS = [("asignar", t(":material/bolt: Assign")),
              ("cumpl", t(":material/fact_check: Compliance")),
              ("cat", t(":material/handyman: Jobs"))]
    st.markdown("")
    _tc = st.columns(len(_TOOLS))
    if st.session_state.get("_panel_tool") == "cat":        # v726 · una sesión de antes (el catálogo viejo)
        st.session_state["_panel_tool"] = ""
    _cur = st.session_state.get("_panel_tool", "")
    for _i, (_k, _lbl) in enumerate(_TOOLS):
        if _tc[_i].button(_lbl, key=f"ptool_{_k}", width="stretch",
                          type="primary" if _cur == _k else "secondary"):
            if _k == "cat":          # v726 · los trabajos viven en Projects → Jobs
                st.session_state["_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")
            else:
                st.session_state["_panel_tool"] = "" if _cur == _k else _k
            st.rerun()
    if _cur:
        with st.container(border=True):
            if _cur == "asignar":
                _asignacion_inteligente(grupo, lunes, staff, tidx, dias=dias, foto=foto)
            elif _cur == "cumpl":
                _cumplimiento(grupo, lunes, staff, tidx, dias=dias)
    dias_empresa_ui.ventana(grupo)                         # v787 · «Add time off», si la pidió una celda (al final, como en Absences)


def _cumplimiento(grupo, lunes, staff, tidx, dias=None):
    """Plan vs real + estado EN VIVO en UNA sola vista (v293).

    Antes eran dos herramientas que respondían la MISMA pregunta —¿se está
    cumpliendo lo planificado?— a distinta resolución de tiempo: «En vivo»
    (¿quién trabaja ahora mismo?) y «Plan vs real» (¿se cumplió el día?). El
    solape era grande: «En vivo» ya calculaba «asignados hoy y sin fichar», que
    es una de las ramas de «Plan vs real», y repetía la métrica «Fichados ahora»
    que YA es la primera tarjeta KPI del Panel.

    Lo vivo NO es un bloque aparte: es una columna más de cada fila cuando el día
    elegido es HOY. Así una sola línea dice plan + real + cuánto lleva fichado,
    en vez de obligar a mirar en dos sitios para saber lo mismo de una persona.

    ⚠️ `proyectos_por_usuario_dia` DESCARTA los fichajes sin proyecto, así que de
    ahí no se puede deducir «está en jornada pero no ha imputado obra» — que era
    la única señal que vivía SOLO en «En vivo» y se habría perdido en la fusión.
    Para HOY se rescata con `open_now` (sesiones abiertas). Para días PASADOS no
    se puede distinguir: ahí «sin fichar» puede ser «fichó sin imputar», y el
    texto NO afirma lo contrario.
    """
    from core import timeclock
    with st.container():   # v287: vive en la fila de herramientas del Panel
        if not timeclock.is_configured():
            st.caption(t("This needs the time clock configured."))
            return
        # Día a comparar: hoy si cae en la semana vista, si no el lunes.
        hoy = clock.today()
        dias = dias or R.DIAS
        _hk = (R.DIAS_TODOS[(hoy - lunes).days]
               if 0 <= (hoy - lunes).days < len(R.DIAS_TODOS) else None)
        _idx_def = dias.index(_hk) if _hk in dias else 0
        _dsel = st.radio(t("Day"), dias, index=_idx_def, horizontal=True,
                         format_func=lambda d: f"{R.DIAS_LABEL[d]} "
                         f"{R.fecha_de_dia(lunes, d).strftime('%d/%m')}",
                         key="cpxseg_cumpl_dia", label_visibility="collapsed")
        fecha = R.fecha_de_dia(lunes, _dsel)
        es_hoy = (fecha == hoy)
        datos = R.get_semana(grupo, lunes)
        # ⚠️ v676 · un día que AÚN NO HA LLEGADO no se compara con el fichaje (H11 del ciclo 3: el domingo, el lunes
        # salía con «7 not clocked in» y siete avisos amarillos): se dice lo planificado, sin avisos
        # v725 · y HOY antes de la hora del turno (a las 3 de la mañana decía «4 not clocked in»): lo planificado
        _antes_turno = es_hoy and clock.now().strftime("%H:%M") < R.TURNO_DEFAULT[0]
        if fecha > hoy or _antes_turno:
            _et0 = _etq(staff, grupo)
            _plan = []
            for u in staff:
                _lb = ", ".join(R.etiqueta_de(a, tidx) for a in R.celda_asigs(datos, u["User"], _dsel)
                                if R.proyecto_de(a, tidx))
                if _lb:
                    _plan.append((_et0.get(u["User"]) or u.get("Name") or u["User"], _lb))
            if _antes_turno:
                st.info(t(":material/schedule: The shift starts at {h}: {n} assigned today. Compliance "
                          "compares the plan with the time clock once the shift starts.",
                          h=R.TURNO_DEFAULT[0], n=len(_plan)))
            else:
                st.info(t(":material/event_upcoming: {d} hasn't started yet: {n} assigned. Compliance compares "
                          "the plan with the time clock once the day comes.",
                          d=f"{R.DIAS_LABEL[_dsel]} {fecha.strftime('%d/%m')}", n=len(_plan)))
            for _nm, _lb in _plan:
                st.markdown(f":gray[:material/event:]  **{_esc(_nm)}** — {_esc(_lb)}")
            return
        real  = timeclock.proyectos_por_usuario_dia(grupo, fecha)

        # ── Capa EN VIVO (solo si el día elegido es HOY: ayer no hay nadie fichado) ──
        vivo = {}
        if es_hoy:
            for s in timeclock.open_now(grupo):
                _k = s["usuario"] or s["nombre"]
                _v = vivo.setdefault(_k, {"prj": None, "gen": None})
                _v["prj" if s["tipo"] == timeclock.TIPO_PROYECTO else "gen"] = s

        def _hm(seg):
            h, m = seg // 3600, (seg % 3600) // 60
            return f"{h}h{m:02d}" if h else f"{m}min"

        def _ahora(usr):
            """Sufijo en vivo: cuánto lleva fichado. '' si no está fichado o no es hoy."""
            _v = vivo.get(usr)
            if not _v:
                return ""
            _s = _v["prj"] or _v["gen"]
            return f" · :green[in progress {_hm(_s['segundos'])}]"

        if es_hoy:
            _n_prj = sum(1 for v in vivo.values() if v["prj"])
            if vivo:
                st.markdown(f":green[:material/sensors:] **{len(vivo)}** clocked in right now "
                            f"· {_n_prj} on a project")
            else:
                st.caption(t(":material/sensors: Nobody is clocked in right now."))

        n_ok = n_desvio = n_sin = 0
        filas = []
        _et = _etq(staff, grupo)
        for u in staff:
            usr = u["User"]
            nom = _et.get(usr) or u.get("Name") or usr
            plan_asigs = R.celda_asigs(datos, usr, _dsel)          # v274: varias por día
            plan_pids = {R.proyecto_de(a, tidx) for a in plan_asigs if R.proyecto_de(a, tidx)}
            plan_lbl = ", ".join(R.etiqueta_de(a, tidx) for a in plan_asigs
                                 if R.proyecto_de(a, tidx)) or "—"
            solo_estados = bool(plan_asigs) and all(a in R.ESTADOS for a in plan_asigs)
            trabajos_sin_prj = [a for a in plan_asigs
                                if a not in R.ESTADOS and not R.proyecto_de(a, tidx)]
            reales = real.get(usr, [])
            real_pids = {e["pid"] for e in reales if e["pid"]}
            real_txt = ", ".join(e["nombre"] for e in reales) or "—"

            _v = vivo.get(usr)
            _solo_jornada = bool(_v and _v["gen"] and not _v["prj"])   # fichado sin imputar

            if plan_pids:
                falta = plan_pids - real_pids
                extra = real_pids - plan_pids
                if not real_pids:
                    n_sin += 1
                    if _solo_jornada:
                        # ⚠️ La señal que solo existía en «En vivo»: está trabajando,
                        # pero sus horas no van a ninguna obra. Es el olvido típico.
                        filas.append((":orange[:material/timer:]", nom,
                                      f"assigned to {plan_lbl} · clocked in for the workday but "
                                      f"with NO project or job charged{_ahora(usr)}"))
                    elif fecha < hoy:
                        # v551 · «yet» en un día PASADO no tiene sentido. Y en un día pasado
                        # no se distingue «no fichó» de «fichó sin imputar» (docstring): el
                        # texto dice solo lo que se sabe, que la obra no recibió horas.
                        filas.append((":orange[:material/warning:]", nom,
                                      f"assigned to {plan_lbl} · no time charged to it"))
                    else:
                        filas.append((":orange[:material/warning:]", nom,
                                      f"assigned to {plan_lbl} · not clocked in yet"))
                elif not falta:
                    n_ok += 1
                    _ex = f" (+ also {real_txt})" if extra else ""
                    filas.append((":green[:material/check_circle:]", nom,
                                  f"{plan_lbl} — clocked in where they should{_ex}{_ahora(usr)}"))
                elif plan_pids & real_pids:
                    n_desvio += 1
                    filas.append((":orange[:material/warning:]", nom,
                                  f"assigned to {plan_lbl} · clocked in at {real_txt} "
                                  f"(some are missing){_ahora(usr)}"))
                else:
                    n_desvio += 1
                    filas.append((":red[:material/cancel:]", nom,
                                  f"assigned to {plan_lbl} · clocked in at {real_txt}{_ahora(usr)}"))
            elif solo_estados:
                if reales or _solo_jornada:
                    _est = ", ".join(R.etiqueta_de(a, tidx) for a in plan_asigs)
                    _d = real_txt if reales else "workday (no project or job)"
                    filas.append((":blue[:material/info:]", nom,
                                  t("marked {e} but clocked in at {d}", e=_est, d=_d) + _ahora(usr)))
                # OFF/Leave sin fichar: correcto, no se lista
            elif trabajos_sin_prj:                          # trabajo(s) sin enlace a PRJ
                _tr = ", ".join(R.etiqueta_de(a, tidx) for a in trabajos_sin_prj)
                filas.append(("—", nom, f"{_tr} (no project to compare against)"
                              + (f" · clocked in at {real_txt}" if reales else "")
                              + _ahora(usr)))
            elif reales:                                    # sin plan pero fichó
                filas.append((":material/help:", nom,
                              f"no assignment · clocked in at {real_txt}{_ahora(usr)}"))
            elif _solo_jornada:                             # sin plan y sin imputar
                filas.append((":orange[:material/timer:]", nom,
                              f"no assignment · clocked in for the workday, with no project or job charged"
                              f"{_ahora(usr)}"))

        st.markdown(f":green[:material/check_circle:] {n_ok} where they were due  ·  :red[:material/cancel:] {n_desvio} somewhere else  ·  "
                    f":orange[:material/warning:] {n_sin} not clocked in")
        if not filas:
            st.caption(t("Nothing to compare on this day (no project assignments and no time entries)."))
        for ic, nom, txt in filas:
            st.markdown(f"{ic}  **{_esc(nom)}** — {_esc(txt)}")


def render_board_readonly(grupo, resaltar_usuario=""):
    """Tablero de la semana en SOLO LECTURA (para el campo: ve toda la cuadrilla).

    Decisión del usuario: el campo ve el board completo para saber con quién va a
    cada obra. Resalta su propia fila.
    """
    if not R.is_configured():
        return
    lunes = _semana_activa()
    tidx  = R.trabajos_idx(grupo)
    datos = R.get_semana(grupo, lunes)
    staff = _staff(grupo, datos)
    if not staff:
        return

    c1, c2, c3 = st.columns([1, 3, 1])
    if c1.button("◀", key="rosf_prev", width="stretch"):
        st.session_state["ros_lunes"] = (lunes - timedelta(days=7)).isoformat()
        st.rerun()
    # El campo no añade días: ve el fin de semana solo si HAY algo planificado —
    # que es justo cuando necesita verlo (v390).
    _dias = R.dias_con_datos(datos)
    c2.markdown(f"<div style='text-align:center;font-weight:700;padding-top:6px'>"
                f"{R.rango_label(lunes, _dias)}</div>", unsafe_allow_html=True)
    if c3.button("▶", key="rosf_next", width="stretch"):
        st.session_state["ros_lunes"] = (lunes + timedelta(days=7)).isoformat()
        st.rerun()
    st.markdown(_grid_html(staff, lunes, datos, tidx, resaltar_usuario, dias=_dias, grupo=grupo,
                           cerrados={d: str(dias_empresa.de_dia(grupo, R.fecha_de_dia(lunes, d)).get("Name", "")) for d in _dias}),
                unsafe_allow_html=True)


def _guardar_celda(grupo, lunes, usuario, datos, dias_destino, items, nota, visto=None, saltados=None, marca=""):
    """Escribe la MISMA asignación en UNO O VARIOS días de la semana (v301).

    `dias_destino` = lista de claves de `R.DIAS`. Antes era `dia` + un booleano
    `toda_semana`: o un día o los cinco, sin término medio — así que planificar a
    alguien tres días obligaba a abrir tres celdas. Ahora se eligen los días que sean.

    `items` = [{'asig','ini','fin'}] (varias asignaciones por día, cada una con su
    franja, v277). Se escribe la semana COMPLETA en 1 sola llamada, así que N días
    cuestan lo mismo que uno. `guardar_persona` omite las vacías → items vacío +
    nota vacía = limpiar esos días.
    v787 · `marca` = la de la ausencia de ese día («Annual leave · AUS-0010»): se queda SOLO en el día abierto (`visto`).
    """
    sem = dict(datos.get(usuario, {}) or {})
    cell = {"items": [{"a": it["asig"], "i": it.get("ini", ""), "f": it.get("fin", "")}
                      for it in (items or []) if it.get("asig")],
            "nota": nota}
    for d in (dias_destino or []):
        sem[d] = {**cell, "nota": " · ".join(x for x in (marca, nota) if x)} if d == visto and marca else dict(cell)
    return R.guardar_persona(grupo, lunes, usuario, sem, solo=list(dias_destino or []),      # v769 · HOR-04
                             visto={visto: _cruda(datos, usuario, visto)} if visto else None,       # v771 · PLA-02
                             saltados=saltados)                                                    # v777 · PLA-05


def _cruda(datos, usuario, d) -> dict:
    """La celda como está guardada, entera (`R.celda` solo da la primera asignación)."""
    return (datos.get(usuario) or {}).get(d) or {}


def _huella_celda(datos, usuario, d) -> str:
    return edicion.huella(R._norm_cell(_cruda(datos, usuario, d)))


def _cumplimiento_celda(usuario, pid):
    """Dentro del popover: avisa si el usuario cumple los certificados que EXIGE el
    proyecto (CertsReq). Reusa `credentials.compliance` (v219). Silencioso si el
    proyecto no exige certificados."""
    try:
        prj = P.get_project(pid)
        certs = [c.strip() for c in str((prj or {}).get("RequiredCerts", "")).split(";")
                 if c.strip()]
        if not certs:
            return
        from core import credentials
        comp = credentials.compliance(usuario, certs)
        _ic = {"vigente": "🟢", "por_vencer": "🟡", "vencido": "🔴", "falta": "⚪"}
        bits = " · ".join(f"{_ic.get(e, '⚪')} {t}" for t, e in comp["por_tipo"].items())
        if comp["cumple"]:
            st.success(f"Meets the certificates required by the project: {bits}")
        else:
            st.warning(f":material/warning: Does not meet all the certificates: {bits}")
    except Exception:
        pass


def _editor_celda(grupo, lunes, dias, datos, tidx, usuario, nom, d, _wk, _gp, etq, val_by_etq, etq_by_val, pref="", foto=None):
    """El editor de UNA celda (persona × día): el mismo en el tablero del escritorio y en la lista del móvil
    (v725). `pref` separa las claves de los dos (los dos se pintan; el CSS enseña el que toca).

    ⚠️ v771 · PLA-01/02: las claves son de la PERSONA, el DÍA y lo que hay guardado en él. Llevaban el puesto de la celda en la
    rejilla: con «+ Sat» el puesto 5 dejaba de ser el lunes de la segunda persona y pasaba a ser el sábado de la primera, con
    los días de antes puestos («Mon»), y guardar el sábado de Ana le pisaba el lunes. Y lo tecleado se quedaba con lo que había al
    abrir el Panel: tras «Copy previous week», añadir una nota dejaba a la persona sin obra."""
    _h = _huella_celda(datos, usuario, d)
    _q = edicion.clave(_wk, usuario, d)
    _k = f"{_q}_{_h}"
    st.session_state["_ros_abierta"] = (_gp, _wk, usuario, d, _h)        # lo que enseña: `_tablero_editable` dice si cambia
    items_cur = R.celda_items(datos, usuario, d)              # v277: con franja
    asigs = [it["asig"] for it in items_cur]
    fr_cur = {it["asig"]: (it["ini"], it["fin"]) for it in items_cur}
    # v787 · la marca de la ausencia no se teclea: va aparte y se queda en su día
    marca, nota = R.separa_marca(_cruda(datos, usuario, d).get("nota", ""))
    f = R.fecha_de_dia(lunes, d)
    foto = foto or presencia.Foto(grupo)
    x_p = foto.de(usuario, f, _cruda(datos, usuario, d))
    st.caption(f"**{_esc(nom)}** · {R.DIAS_LABEL[d]} {f.strftime('%d/%m')}")
    _cer = dias_empresa.libra(grupo, usuario, f)
    if _cer:                                                          # v785 · se puede planificar, sabiéndolo
        st.info(t(":material/event_busy: {n}: the company does not work that day.", n=_esc(str(_cer.get("Name", "")))))
    # «Ver el día» → el detalle se pinta DEBAJO del tablero, a ancho
    # completo. Aquí dentro no: el popover mide ~300 px y una línea de
    # tiempo con sus horas no se lee (se midieron las tres opciones).
    # ⚠️ El popover NO se cierra con el rerun (medido en producción: el
    # estado de apertura vive en el frontend y Streamlit no lo toca).
    # Hasta v550 quedaba abierto a propósito, tapando el tablero. En el
    # recorrido del Panel (v551) el usuario decidió cerrarlo: tras «Save»
    # o «View the day» lo siguiente es MIRAR el tablero o el día, no
    # seguir en el editor. Se remonta con la generación `_gp` (como la
    # campana de v545); el CSS del color usa la misma key, así que la
    # celda no pierde su color al cambiar de generación.
    # Se ofrece con UNA asignación además de con varias: el motivo del
    # botón es el día doble, pero esconderlo en las celdas simples haría
    # que la función solo se descubra por accidente, y con una sola
    # también dice su horario, su duración y la nota.
    if items_cur and st.button(t(":material/timeline: View the day"),
                               key=f"pvd{pref}_{_k}",
                               width="stretch"):
        st.session_state["_dia_abierto"] = {"u": usuario, "d": d,
                                            "wk": lunes.isoformat()}
        st.session_state["_ros_pop_gen"] = _gp + 1     # v551 · se cierra
        st.rerun()
    # ⚠️ v777 · PLA-04: lo que la celda YA tiene se ofrece siempre, aunque para asignar ya no salga (un trabajo hecho, una obra
    # terminada): se descartaba al armar el valor inicial y guardar una nota lo borraba del tablero
    for _a in dict.fromkeys(asigs):
        if _a not in etq_by_val:
            _e = f"{R.etiqueta_de(_a, tidx)} ({_a})"
            etq, val_by_etq, etq_by_val = [_e] + list(etq), {**val_by_etq, _e: _a}, {**etq_by_val, _a: _e}
    _aus = bool(x_p["aus"])
    if _aus:
        st.warning(t(":material/beach_access: Approved leave: {x}. Changing it here does not cancel it (they would still be on "
                     "leave, and paid as such): cancel it in Planning → Absences.", x=_esc(marca or _aus_txt(x_p["aus"]))))
        _ver_en_absences(x_p["aus"], f"pvab{pref}_{_k}")
        _seguro = st.checkbox(t("Plan this day anyway"), key=f"pvau{pref}_{_k}")
    elif x_p["pedida"]:
        st.warning(t(":material/pending_actions: Has asked for time off: {x}. It is waiting for a decision.", x=_esc(_aus_txt(x_p["pedida"]))))
        _ver_en_absences(x_p["pedida"], f"pvab{pref}_{_k}")
    if x_p["suelta"] and marca:
        st.warning(t(":material/sync_problem: {x} is no longer in force in Absences. Take the mark off and save.", x=_esc(marca)))
        marca = ""
    elif x_p["suelta"]:
        st.warning(t(":material/sync_problem: Marked off by hand: Absences does not have it, so it is not taken off the balance or paid."))
        if st.button(t(":material/beach_access: Record it in Absences"), key=f"pvrec{pref}_{_k}", width="stretch"):
            _a_anotar(usuario, next(a for a in asigs if a in presencia.MARCAS), f)
            st.session_state["_ros_pop_gen"] = _gp + 1
            st.rerun()
    _def = [etq_by_val[a] for a in dict.fromkeys(asigs)]
    # v551 · `select_all=False`: el «Select all» de 1.64 aquí asignaba a la
    # persona TODAS las obras, trabajos y estados del día a la vez
    _sel = st.multiselect(t("Assignments for the day (you can pick several)"),
                          etq, default=_def, key=f"pva{pref}_{_k}",
                          select_all=False)
    _selvals = [val_by_etq[e] for e in _sel]
    _falta = next((v for v in _selvals if v in presencia.MARCAS and v not in asigs), "")
    if _falta:                                   # v787 · una ausencia se anota en Absences, y ella marca el tablero
        _a_anotar(usuario, _falta, f)
        st.session_state["_ros_pop_gen"] = _gp + 1
        st.rerun()
    # Por cada asignación: si es PROYECTO/TRABAJO → franja horaria (default 7:00–15:30)
    # + aviso de cumplimiento de certificados. Los estados (OFF/Leave) no llevan franja.
    _items, _al_reves = [], []
    for _v in _selvals:
        if _v in R.ESTADOS:
            _items.append({"asig": _v, "ini": "", "fin": ""})
            continue
        _pv = R.proyecto_de(_v, tidx)
        if _pv:
            _cumplimiento_celda(usuario, _pv)
        _fr_def = R.TURNO_DEFAULT
        if P.es_trabajo(_pv):                     # v726 · un trabajo propone SU franja
            from core import jobs as _J
            _fj = _J.franja(_J.get(_pv))
            if _fj[0] and _fj[1]:
                _fr_def = _fj
        _ci, _cf = fr_cur.get(_v, _fr_def)
        _c1, _c2 = st.columns(2)
        _ti = _c1.time_input(f"{R.etiqueta_de(_v, tidx)} · start",
                             value=_to_time(_ci, R.TURNO_DEFAULT[0]),
                             key=f"pvi{pref}_{_k}_{_v}", step=900)
        _tf = _c2.time_input(f"{R.etiqueta_de(_v, tidx)} · end",
                             value=_to_time(_cf, R.TURNO_DEFAULT[1]),
                             key=f"pvf{pref}_{_k}_{_v}", step=900)
        _items.append({"asig": _v, "ini": _ti.strftime("%H:%M"),
                       "fin": _tf.strftime("%H:%M")})
        # v777 · PLA-16: lo que YA estaba así se puede guardar (con una nota nueva); una franja nueva al revés, no
        if _franja_mal(_items[-1]["ini"], _items[-1]["fin"]) and fr_cur.get(_v) != (_items[-1]["ini"], _items[-1]["fin"]):
            _al_reves.append(R.etiqueta_de(_v, tidx))
            st.warning(t("The time window ends before it starts."))
    _nota = st.text_input(t("Note (for the whole day)"), value=nota, key=f"pvn{pref}_{_k}",
                          placeholder=t("vehicle, equipment…"))
    # v301: planificar VARIOS días de una. Antes era un check "toda la
    # semana" (o uno, o los cinco), así que asignar a alguien 2-3 días
    # obligaba a abrir una celda por día. Arranca con el día tocado.
    # v302: el atajo de la semana completa VUELVE como check, no como
    # botón que rellene el selector: eso exigiría `st.rerun()` para poder
    # escribir la clave de un widget ya instanciado (regla v111) y el
    # rerun CIERRA el popover — habría que reabrirlo para guardar. El
    # check va ANTES para poder deshabilitar el selector cuando manda él.
    # La etiqueta sigue a los días VISIBLES: con el sábado en pantalla
    # decir «Lun–Vie» y luego escribir seis días sería mentir.
    _all = st.checkbox(f"The whole week ({R.DIAS_LABEL[dias[0]]}–"
                       f"{R.DIAS_LABEL[dias[-1]]})", key=f"pvwa{pref}_{_k}")
    _dd = st.multiselect(
        t("Apply to these days"), dias, default=[d], key=f"pvw{pref}_{_k}",
        disabled=_all,
        format_func=lambda x: f"{R.DIAS_LABEL[x]} "
                              f"{R.fecha_de_dia(lunes, x).strftime('%d/%m')}")
    # v787 · «la semana entera» son los días en que esa persona trabaja, como en «Assign»: ponía la obra también en el festivo
    # ⚠️ v788 · y el que ya tiene un estado (Training, OFF…) tampoco, elegido como sea: el motor no lo pisa (PLA-05), pero aquí se
    # prometía «on 3 days» y al vaciar la semana quedaba uno sin vaciar
    _px = {x: foto.de(usuario, R.fecha_de_dia(lunes, x), _cruda(datos, usuario, x)) for x in (dias if _all else _dd) if x != d}
    _no = [x for x in _px if _px[x]["que"] == presencia.FUERA or R.con_estado(_cruda(datos, usuario, x))
           or (_all and _px[x]["que"] == presencia.CERRADO)]
    if _no:
        st.caption(t(":material/event_busy: Not on {l}.", l=_esc(", ".join(
            f"{R.DIAS_LABEL[x]} {R.fecha_de_dia(lunes, x):%d/%m} ("
            + (_por_que_no(_px[x], tidx) if _px[x]["que"] != presencia.OBRA
               else ", ".join(R.etiqueta_de(a, tidx) for a in R.celda_asigs(datos, usuario, x))) + ")" for x in _no))))
    _destino = [x for x in (dias if _all else _dd) if x not in _no]
    if len(_destino) > 1:
        st.caption(f":material/content_copy: It will be saved the same on "
                   f"**{len(_destino)} days**.")
    if st.button(t(":material/save: Save"), key=f"pvs{pref}_{_q}", type="primary",
                 width="stretch", disabled=not _destino or bool(_al_reves) or (_aus and not _seguro)):
        _salt = []
        ok, msg = _guardar_celda(grupo, lunes, usuario, datos, _destino, _items, _nota, visto=d, saltados=_salt, marca=marca)
        if ok and (_salt or _no):            # v777 · PLA-05 (v787 · y los festivos)
            _destino = [x for x in _destino if x not in _salt]
            flash.aviso(t("{who}: these days were left as they were: {l}.", who=nom, l=", ".join(
                f"{R.DIAS_LABEL[x]} {R.fecha_de_dia(lunes, x).strftime('%d/%m')} ("
                + (R.celda(datos, usuario, x).get("nota") or ", ".join(R.etiqueta_de(a, tidx) for a in R.celda_asigs(datos, usuario, x))
                   or _por_que_no(foto.de(usuario, R.fecha_de_dia(lunes, x)), tidx))
                + ")" for x in dias if x in _salt or x in _no)))
        if ok:
            # cada PROYECTO agendado mete al usuario como asignado del proyecto
            # → acceso desde su cuenta (no quita a nadie de otros).
            for _it in (_items if _destino else ()):
                _pv = R.proyecto_de(_it["asig"], tidx)
                if _pv and P.es_trabajo(_pv):
                    # v726 · un TRABAJO: la persona entra en su cuadrilla, sus días cubren este y, si estaba «To
                    # schedule», pasa a «Scheduled» (en el tablero es como se planifica)
                    try:
                        from core import jobs as _J
                        _J.desde_tablero(_pv, usuario, [R.fecha_de_dia(lunes, _dk) for _dk in _destino],
                                         (st.session_state.get("auth") or {}).get("usuario", ""))
                    except Exception:
                        pass
                elif _pv:
                    # ⚠️ v742 · sin la obra en su cuenta no la ve en My projects: se dice
                    if not _dar_acceso(_pv, usuario):
                        flash.aviso(t("Saved on the board, but {p} was not added to their account (they will not "
                                      "see it in My projects). Assign them in the project's Data.", p=_pv))
            st.session_state["_ros_pop_gen"] = _gp + 1     # v551 · se cierra
            st.rerun()
        elif msg == R.texto_otro_cambio():
            flash.error(f"{nom} · {R.DIAS_LABEL[d]} {f.strftime('%d/%m')}: {msg}")
            st.rerun()
        else:
            st.error(msg)
    # Abrir cada proyecto elegido (un botón por proyecto).
    for _v in _selvals:
        _pv = R.proyecto_de(_v, tidx)
        if _pv and st.button(f"→ {R.etiqueta_de(_v, tidx)}",
                             key=f"pvo{pref}_{_k}_{_v}", width="stretch"):
            if P.es_trabajo(_pv):                 # v726 · un trabajo se abre en Projects → Jobs
                st.session_state["_job_open"] = _pv
                st.session_state["_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")
            else:
                st.session_state["_prjsel_pending"] = _pv
                st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")
            st.rerun()
    _nuevo_trabajo_aqui(grupo, usuario, f, pref, _k, _gp)


def _nuevo_trabajo_aqui(grupo, usuario, dia, pref, _k, _gp):
    """v726 · T2 del usuario: «si no existe, se crea AHÍ MISMO en una línea» (tipo + qué) y queda «Scheduled» para
    esta persona y este día, con su franja; la oficina completa lo demás en Projects → Jobs."""
    from core import jobs as J
    with st.expander(t(":material/add: New job here"), key=f"exp_pvj{pref}_{_k}"):
        tipos = J.list_tipos(grupo)
        if not tipos:
            st.caption(t("No job types yet (Delivery, Cages, Scaffolding…)."))
            if st.button(t(":material/playlist_add: Add the usual ones"), key=f"pvjs{pref}_{_k}",
                         width="stretch"):
                J.sembrar(grupo, (st.session_state.get("auth") or {}).get("usuario", ""))
                st.rerun()
            return
        _tid = {str(tp.get("ID")): str(tp.get("Name")) for tp in tipos}
        c1, c2 = st.columns([1, 2])
        tid = c1.selectbox(t("Type"), list(_tid), format_func=lambda k: _tid.get(k, k),
                           key=f"pvjt{pref}_{_k}")
        que = c2.text_input(t("What"), key=f"pvjq{pref}_{_k}", placeholder=t("Old motor to the warehouse"))
        h1, h2 = st.columns(2)
        a = h1.time_input(t("From"), value=_to_time(R.TURNO_DEFAULT[0], R.TURNO_DEFAULT[0]),
                          key=f"pvjh1{pref}_{_k}", step=900)
        b = h2.time_input(t("To"), value=_to_time(R.TURNO_DEFAULT[1], R.TURNO_DEFAULT[1]),
                          key=f"pvjh2{pref}_{_k}", step=900)
        if st.button(t(":material/add_task: Create and put it on this day"), key=f"pvjc{pref}_{_k}",
                     width="stretch", type="primary"):
            if dia < clock.today(grupo):
                st.error(t("That day is already past: plan the job from today on."))
                return
            ok, res = J.crear(grupo, tid, que, desde=dia, hasta=dia, h_ini=a.strftime("%H:%M"),
                              h_fin=b.strftime("%H:%M"), crew=[usuario],
                              creado_por=(st.session_state.get("auth") or {}).get("usuario", ""), avisos=(_mal := []))
            if not ok:
                st.error(res)
                return
            if _mal:
                flash.aviso(t("Job {j} created.", j=res) + " " + " ".join(_mal))
            else:
                flash.exito(t("Job {j} created and on the board. Fill in the rest in Projects → Jobs.", j=res))
            st.session_state["_ros_pop_gen"] = _gp + 1     # se cierra, como «Save»
            st.rerun()


def _clave_celda(wk, gp, usuario, dia) -> str:
    """v771 · La celda de esa persona y ese día (su popover y su color): por quién y cuándo, no por su puesto."""
    return f"roscel_{wk}_{gp}_{edicion.clave(usuario, dia)}"


def _vista_celda(foto, usuario, f, cel, tidx) -> dict:
    """v787 · Lo que se lee en una celda: `{que, asigs, txt, nota, pide}`, la misma en el escritorio, en el móvil y en el tablero del campo.

    `asigs` = lo que se pinta: un festivo dentro de unas vacaciones es «off», como en Absences (que no lo descuenta), aunque la celda guarde
    «Leave»; y una ausencia aprobada se ve aunque su marca no llegara a escribirse."""
    x, c = foto.de(usuario, f, cel), R._norm_cell(cel)
    asigs = [] if x["que"] == presencia.CERRADO else [x["estado"]] if x["que"] == presencia.FUERA else c["asigs"]
    _fest = x["que"] == presencia.CERRADO and str(x["empresa"].get("Kind", "")) == dias_empresa.FESTIVO
    marca, libre = R.separa_marca(c["nota"])
    return {**x, "asigs": asigs, "nota": libre if _fest else c["nota"] or (_aus_txt(x["aus"]) if x["aus"] else ""),
            "txt": t("off") if x["que"] == presencia.CERRADO else t("Requested") if x["que"] == presencia.LIBRE and x["pedida"] else "＋"}


def _pie_persona(vistas, dias, tidx) -> str:
    """Bajo el nombre: sus días y TODAS sus obras de la semana (v725), y lo que falta de ella (v787: un «Leave» contaba como día de obra,
    y en una semana con festivo se leía «free all week»)."""
    que = [vistas[d]["que"] for d in dias]
    _nd, _fu, _ce = que.count(presencia.OBRA), que.count(presencia.FUERA), que.count(presencia.CERRADO)
    _fin = (" · " + t("{n} away", n=_fu) if _fu else "") + (" · " + t("{n} off", n=_ce) if _ce else "")
    if _nd:
        _o = list(dict.fromkeys(a for d in dias if vistas[d]["que"] == presencia.OBRA for a in vistas[d]["asigs"]))
        return t("{n} day(s) · {j}", n=_nd, j=", ".join(_corta(a, tidx) for a in _o[:3]) + (f" +{len(_o) - 3}" if len(_o) > 3 else "")) + _fin
    if not _fin:
        return t(":green[free all week]")
    _li = len(dias) - _fu - _ce
    if _li:
        return t(":green[free {n} day(s)]", n=_li) + _fin
    return t("away all week") if _fu else t("off all week")


def _tablero_editable(grupo, lunes, staff, datos, tidx, marcas=None, dias=None, foto=None):
    """Board del admin EDITABLE EN SITIO (v217): cada celda es un `st.popover`
    coloreado con el color de su trabajo (clase `st-key-<key>` sobre el trigger —
    verificado en vivo antes de construir). Al tocar la celda se edita AHÍ MISMO
    (asignación + nota, con «aplicar a toda la semana») y, si el trabajo enlaza a un
    proyecto, se salta a su detalle — sin salir del tablero ni un formulario aparte.
    Una celda vacía (＋) también asigna en sitio. Reemplaza el editor por-persona de
    abajo (v159). El board del campo sigue siendo el HTML de `_grid_html`.
    """
    # ⚠️ `dias` puede traer sábado/domingo (v390). Los DOS bucles de abajo (el que
    # genera el CSS de color y el que pinta las celdas) tienen que recorrer LA MISMA
    # lista: la clave de la celda (`_clave_celda`) es la key del widget y la clase CSS a la vez, así que si
    # divergieran, cada celda se pintaría del color de otra.
    dias = dias or R.DIAS
    foto = foto or presencia.Foto(grupo)
    _vis = {(u["User"], x): _vista_celda(foto, u["User"], R.fecha_de_dia(lunes, x), _cruda(datos, u["User"], x), tidx)
            for u in staff for x in dias}                                       # v787
    _wk = lunes.strftime("%Y%m%d")   # las keys llevan la SEMANA: al navegar semanas, una
                                     # celda no hereda la selección de otra (evita pisar datos).
    # v551 · GENERACIÓN del editor de celda: «Save» y «View the day» la suben y el popover
    # nace de nuevo, CERRADO (su estado de apertura vive en el navegador, como la campana
    # de v545). Va en la clave del popover Y en la de su CSS de color: tienen que casar.
    _gp = st.session_state.get("_ros_pop_gen", 0)
    # v771 · PLA-02: el día que estaba abierto cambió por otro lado. Se dice AQUÍ: con otro texto en la celda, su editor se cierra
    _ab = st.session_state.pop("_ros_abierta", None)
    if _ab and _ab[:2] == (_gp, _wk) and _ab[4] != _huella_celda(datos, _ab[2], _ab[3]):
        _na = next((u.get("Name") or u["User"] for u in staff if u["User"] == _ab[2]), _ab[2])
        st.session_state["_ros_aviso"] = (time.monotonic(), _wk, f"**{_esc(_na)}** · {R.DIAS_LABEL[_ab[3]]} "
                                          f"{R.fecha_de_dia(lunes, _ab[3]).strftime('%d/%m')}: " + R.texto_otro_cambio())
    # unos segundos: al soltar la caja y pulsar «Save» llegan dos pasadas seguidas, y la segunda se lo llevaba
    _av = st.session_state.get("_ros_aviso")
    if _av and _av[1] == _wk and time.monotonic() - _av[0] < 10:
        st.warning(_av[2])
    op = _opciones(grupo, tidx)
    op_real = [(e, v) for e, v in op if v != ""]        # sin el neutro (para el multiselect)
    etq = [e for e, _ in op_real]
    val_by_etq = {e: v for e, v in op_real}
    etq_by_val = {v: e for e, v in op_real}

    # 0) DENSIDAD del tablero (v287): el board se veía aireado porque cada celda es un
    # botón/popover con el padding por defecto de Streamlit. Se compacta el trigger para
    # que la rejilla se lea como una tabla (como el diseño), sin perder la edición en sitio.
    st.markdown("""
<style>
[class*="st-key-roscel_"] button {
  padding: 4px 7px !important; min-height: 0 !important; border-radius: 7px !important;
  line-height: 1.2 !important;
  /* v725 · 3 px a cada lado: dos días seguidos de la MISMA obra se unen (se quita el de en medio) */
  margin: 0 3px; width: calc(100% - 6px) !important; justify-content: flex-start !important;
}
[class*="st-key-roscel_"] button [data-testid="stIconMaterial"] { display: none !important; }
[class*="st-key-roscel_"] button p {
  font-size:12px !important; font-weight: 600 !important;
  text-align: left !important; width: 100%; white-space: normal !important;
  /* ── Tope de altura de la celda (v412) ──────────────────────────────────
     Medido en producción a 1440: las filas iban de 36 a 116 px y el tablero
     entero a 546. Una sola celda con dos asignaciones y franja horaria
     («prueba2 7:00–11:00 · prueba 3 11:30–15:30») estiraba SU fila al triple,
     y con ella la rejilla dejaba de servir para comparar días de un vistazo.
     Se acota a 2 líneas; el contenido entero sigue estando a un clic, en el
     editor de la celda.
     ⚠️ `-webkit-line-clamp` necesita las TRES propiedades (display, box-orient
     y overflow); con una sola no recorta y no da ningún error.
     ⚠️ Y aun con las tres, el navegador BLOCKIFICA el `display:-webkit-box` a
     `flow-root` porque el `<p>` vive dentro de un contenedor flex — medido: la
     única regla que toca `display` es esta y el computed sale `flow-root`. En
     Chrome el clamp sigue recortando, pero la altura del tablero no puede
     depender de un comportamiento que no controlo: el `max-height` (2 líneas ×
     1.2 × 12px = 28.8) lo garantiza en cualquier navegador.
     ⚠️ Este selector NO alcanza a los botones del editor: el popover ABIERTO se
     portalea FUERA de `.st-key-roscel_` (verificado en vivo: su `max-height`
     sale `none` y su texto no se corta). */
  display: -webkit-box !important;
  -webkit-line-clamp: 2 !important;
  -webkit-box-orient: vertical !important;
  overflow: hidden !important;
  max-height: 29px !important;
}
[class*="st-key-pnm_"] button {
  padding: 4px 8px !important; min-height: 0 !important;
  background: transparent !important; border: none !important;
  border-left: 3px solid #2e6da4 !important; border-radius: 0 !important;
  justify-content: flex-start !important;
}
/* v725 · medido: el botón ya iba a la izquierda, pero su `div` y su `span` CENTRAN el nombre */
[class*="st-key-pnm_"] button > div, [class*="st-key-pnm_"] button > div > span {
  justify-content: flex-start !important;
}
/* v725 · la línea de sus días y obras, PEGADA al nombre (con el hueco de Streamlit la fila crecía ~25 px) */
.st-key-rosgrid [data-testid="stColumn"]:first-child [data-testid="stVerticalBlock"] { gap: 0 !important; }
.st-key-rosgrid [data-testid="stColumn"]:first-child [data-testid="stCaptionContainer"] {
  padding-left: 11px; margin-top: -2px;
}
[class*="st-key-pnm_"] button p {
  font-size:13px !important; font-weight: 700 !important;
  text-align: left !important; width: 100%; color: #1e4e79;
}
[class*="st-key-pnm_"] button:hover { background: #f4f7fb !important; }

/* ── REJILLA del tablero (v410) ─────────────────────────────────────────────
   El board eran celdas flotando sobre blanco: con 9 personas × 5-7 días, seguir
   una fila hasta el viernes o una columna hacia abajo obligaba a ir contando.
   Ahora las filas y los días llevan línea, y la cabecera se ancla con una más
   marcada.
   ⚠️ El `!important` del borde inferior NO es decorativo: medido, sin él salía
   `0px rgb(250,250,250)` — o sea que ganaba una regla de Streamlit. La vertical
   sí entraba sin él; que una de las dos aplique no significa que apliquen las dos.
   ⚠️ Mecanismo medido en vivo antes de escribirlo (v304/v332: un selector que no
   casa NO da error, la app se ve «casi bien» y nadie lo nota). Estructura real:
   `.st-key-rosgrid` (stVerticalBlock) > stLayoutWrapper > stHorizontalBlock (fila)
   > stColumn (día).
   v786: el margen de -1rem que Streamlit le pone al texto metía la segunda línea de un día (hoy, el festivo o el cierre)
   debajo de la raya de la cabecera: medido, 32 px de alto para 47 de texto. */
.st-key-rosgrid [data-testid="stHorizontalBlock"],
.st-key-roshead [data-testid="stHorizontalBlock"] {
  padding: 3px 0 !important; margin: 0 !important; gap: 0 !important;
}
.st-key-rosgrid [data-testid="stHorizontalBlock"] {
  border-bottom: 1px solid #e6eaf0 !important;
}
.st-key-roshead [data-testid="stHorizontalBlock"] {
  border-bottom: 2px solid #cfd8e3 !important; padding-bottom: 4px !important;
}
.st-key-roshead [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
.st-key-rosgrid [data-testid="stColumn"],
.st-key-roshead [data-testid="stColumn"] {
  border-right: 1px solid #dfe5ec; padding: 0 !important;
}
.st-key-rosgrid [data-testid="stColumn"]:last-child,
.st-key-roshead [data-testid="stColumn"]:last-child { border-right: none; }
/* ⚠️ Lo de DENTRO de una celda NO es rejilla. Un popover CERRADO ya lleva su
   `st.columns` (el de la franja horaria) en el DOM dentro de `.st-key-roscel_*`,
   así que sin esta exclusión el editor saldría cuadriculado. Se excluye por el
   contenedor de la celda y no con una cadena de hijos directos: el
   `stLayoutWrapper` intermedio es reciente y esa cadena se rompe en silencio si
   Streamlit mete otro nivel (es el fallo de v327). */
.st-key-rosgrid [class*="st-key-roscel_"] [data-testid="stHorizontalBlock"],
.st-key-rosgrid [class*="st-key-roscel_"] [data-testid="stColumn"] {
  border: none !important; padding: revert !important; gap: revert !important;
}
</style>""", unsafe_allow_html=True)

    # 1) CSS de color por celda (color de la 1ª asignación; las vacías, tenues) +
    #    ANILLO de conflicto (v292): rojo = choque de turno, ámbar = certificado que
    #    bloquea. Va como `box-shadow` y NO como `border` a propósito: el borde ya lo
    #    usa el color del trabajo, y un box-shadow no desplaza la rejilla.
    #    ⚠️ Mecanismo medido en vivo antes de escribirlo (el anillo convive con el
    #    background del trabajo; la celda sin marca queda con `box-shadow: none`).
    marcas = marcas or {}
    css = []
    for pi, u in enumerate(staff):
        _prim = [(_vis[u["User"], x]["asigs"] or [""])[0] for x in dias]
        _nn = [len(_vis[u["User"], x]["asigs"]) for x in dias]
        for di, d in enumerate(dias):
            _asigs = _vis[u["User"], d]["asigs"]
            asig = _asigs[0] if _asigs else ""
            _pide, _cerr = bool(_vis[u["User"], d]["pedida"]), _vis[u["User"], d]["que"] == presencia.CERRADO
            key = _clave_celda(_wk, _gp, u["User"], d)      # ⚠️ = la key del popover (v551)
            # Anillos: rojo DENTRO (choque) y ámbar FUERA (cert). `box-shadow` admite
            # varias capas, así que una celda con los dos problemas los enseña LOS DOS.
            # v292 daba prioridad al rojo y eso escondía el cert (verificado en vivo).
            _m = marcas.get((u["User"], d)) or set()
            _capas = []
            if "choque" in _m:
                _capas.append(f"0 0 0 2px {theme.ROJO}")
            if "cert" in _m:
                _capas.append(f"0 0 0 {'4px' if 'choque' in _m else '2px'} {theme.AMBAR}")
            _sombra = f"box-shadow:{','.join(_capas)}!important;" if _capas else ""
            if len(_asigs) > 1:
                # v725 · un día PARTIDO entre dos trabajos: los dos colores, en mitades
                c1, c2 = R.color_de(_asigs[0], tidx), R.color_de(_asigs[1], tidx)
                css.append(f".st-key-{key} button{{background:linear-gradient(90deg,{c1} 0 50%,{c2} 50% 100%)"
                           f"!important;color:{_texto_sobre(c1)}!important;border-color:{c1}!important;{_sombra}}}")
            elif asig:
                bg = R.color_de(asig, tidx)
                # v725 · la MISMA obra en días seguidos se lee como una BARRA (sin la esquina ni el hueco de en medio);
                # el nombre va en CADA día (D2 del usuario) y cada día sigue editándose por su cuenta
                _izq = di > 0 and _prim[di - 1] == asig and _nn[di - 1] == 1
                _der = di < len(dias) - 1 and _prim[di + 1] == asig and _nn[di + 1] == 1
                css.append(f".st-key-{key} button{{background:{bg}!important;"
                           f"color:{_texto_sobre(bg)}!important;border-color:{bg}!important;"
                           f"{_sombra}"
                           + ("border-top-left-radius:0!important;border-bottom-left-radius:0!important;"
                              "margin-left:0!important;" if _izq else "")
                           + ("border-top-right-radius:0!important;border-bottom-right-radius:0!important;"
                              "margin-right:0!important;" if _der else "")
                           + (f"width:calc(100% - {3 * (2 - _izq - _der)}px)!important;" if (_izq or _der) else "")
                           + "}")
            else:
                # Celda vacía: fuera el chevron del popover — con solo el ＋ se lee
                # como un hueco donde asignar, no como un desplegable.
                # ⚠️ v411: el fondo pasa de `#f8fafc` a TRANSPARENTE. Con un fondo
                # propio tapaba la franja alterna y la columna de hoy justo en las
                # celdas vacías, que son la mayoría del tablero — o sea, en el sitio
                # donde esas dos señales tienen que verse.
                # ⚠️ El chevron NO es un <svg>: es un Material Symbol de FUENTE
                # (span[data-testid=stIconMaterial]). Se usa el data-testid, que es
                # contrato de Streamlit; las clases `st-emotion-cache-*` cambian de
                # versión a versión. Verificado en vivo.
                # v787 · «off» no es un hueco donde asignar (sin la raya de puntos), y «Requested» se lee en ámbar, como en Absences
                css.append(f".st-key-{key} button{{background:transparent!important;"
                           f"color:{theme.GRIS_TXT if _cerr else theme.AMBAR_TXT if _pide else '#b6c0cd'}!important;"
                           f"border:1px {'solid transparent' if _cerr else f'dashed {theme.AMBAR}' if _pide else 'dashed #e2e8f0'}!important;"
                           f"{_sombra}}}"
                           f".st-key-{key} button [data-testid='stIconMaterial']"
                           f"{{display:none!important;}}")
    # 1b) FRANJAS ALTERNAS + COLUMNA DE HOY (v411). Las dos existen para lo mismo: no
    #     perder el renglón. La rejilla de v410 dio las líneas; con 8-20 personas y
    #     hasta 7 días, además hace falta poder anclar la vista.
    #     ⚠️ La zebra va por CONTENEDOR-POR-FILA con su propia key, no con
    #     `nth-child` sobre el `stLayoutWrapper` que Streamlit intercala: ese wrapper
    #     es reciente y una regla atada a él se rompe EN SILENCIO si mañana mete otro
    #     nivel (v327). Las keys son el mecanismo que este módulo ya usa para el color
    #     de cada celda, y no depende de la estructura interna.
    _zebra = []
    for pi in range(len(staff)):
        if pi % 2 == 1:
            _zebra.append(f".st-key-rosrow_{_wk}_{pi}{{background:#f6f8fa;}}")
    # ⚠️ «Hoy» solo si CAE en la semana que se está viendo: al navegar a otra semana no
    # se resalta nada (si no, se marcaría un día cualquiera como si fuera hoy).
    _hoy = clock.today(grupo)
    _hoy_idx = next((i for i, d in enumerate(dias)
                     if R.fecha_de_dia(lunes, d) == _hoy), None)
    if _hoy_idx is not None:
        # ⚠️ `nth-child(N+2)`: la 1ª columna es «Persona», así que el día `i` es la
        # `i+2`. Medido en producción que los hijos de una fila son TODOS `stColumn`
        # (sin divs de separación), que es lo que hace fiable el `nth-child`.
        _n = _hoy_idx + 2
        _zebra.append(
            f".st-key-rosgrid [data-testid='stHorizontalBlock']>"
            f"[data-testid='stColumn']:nth-child({_n}),"
            f".st-key-roshead [data-testid='stHorizontalBlock']>"
            f"[data-testid='stColumn']:nth-child({_n})"
            f"{{background:rgba(46,109,164,.10);}}")
        _zebra.append(
            f".st-key-roshead [data-testid='stHorizontalBlock']>"
            f"[data-testid='stColumn']:nth-child({_n})"
            f"{{box-shadow:inset 0 -3px 0 0 #2e6da4;}}")
    css.extend(_zebra)

    if css:
        st.markdown("<style>" + "".join(css) + "</style>", unsafe_allow_html=True)
    _leyenda = [f":material/schedule: the time only shows when it differs from the shift "
                f"({R.TURNO_DEFAULT[0]}–{R.TURNO_DEFAULT[1]})"]
    if marcas:
        _leyenda.insert(0, ":red[:material/error:] red border = shift clash  ·  :orange[:material/shield:] amber border = a certificate that blocks (a cell can carry **both**)")
    # v725 · el escritorio en SU bloque: en el móvil se esconde y va un día cada vez (al final de esta función)
    _escr = st.container(key="ros_escritorio")
    _escr.caption("  ·  ".join(_leyenda))

    # 2) Cabecera (persona + días)
    anchos = [1.4] + [1] * len(dias)
    # ⚠️ Los contenedores de la rejilla se usan como OBJETO (`_head.columns(...)`), NO
    # con `with`: así el bucle de filas no hay que reindentarlo, que es exactamente la
    # clase de cambio que rompió v120 (un error de indentación sacó un bloque de su
    # fase y el fichero seguía compilando) y v148. Verificado en vivo que esta forma
    # produce el mismo DOM que el `with`.
    _head = _escr.container(key="roshead")
    h = _head.columns(anchos)
    # Cabecera de la rejilla (v301): 13.5px + seminegrita y TODO centrado — a 12px
    # gris claro apenas se leía, y "Persona" iba alineada a la izquierda mientras los
    # días ya estaban centrados, así que la fila no cuadraba.
    _CAB = ("font-size:13px;font-weight:600;color:#5b6472;"
            "text-align:center;margin-bottom:6px")
    _CAB_HOY = ("font-size:13px;font-weight:700;color:#1e4e79;"
                "text-align:center;margin-bottom:6px")
    h[0].markdown(f"<div style='{_CAB}'>Person</div>", unsafe_allow_html=True)
    for i, d in enumerate(dias):
        f = R.fecha_de_dia(lunes, d)
        _es_hoy = (i == _hoy_idx)
        # ⚠️ «hoy» va en una SEGUNDA LÍNEA, no pegado a la fecha. Medido: a 1440 la
        # columna deja 136 px útiles y «Mié 26/08 · hoy» mide 85 —cabría—, pero con la
        # ventana estrecha la columna baja a 55 px y ahí ni la fecha sola (53) va
        # holgada. En una segunda línea no compite por ancho a ningún tamaño.
        _extra = ("<div style='font-size:11px;font-weight:700;color:#2e6da4;"
                  "line-height:1.1'>" + t("today") + "</div>") if _es_hoy else ""
        # v785 · el festivo o el cierre se dice en SU columna: el tablero invitaba a planificar el día de Navidad
        _cer = str(dias_empresa.de_dia(grupo, f).get("Name", ""))
        if _cer:
            _extra += (f"<div title='{_esc(_cer).replace(chr(39), '&#39;')}' style='font-size:11px;font-weight:600;color:{theme.GRIS_TXT};"
                       f"line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis'>{_esc(_cer)}</div>")
        h[i + 1].markdown(f"<div style='{_CAB_HOY if _es_hoy else _CAB}'>"
                          f"{R.DIAS_LABEL[d]} {f.strftime('%d/%m')}{_extra}</div>",
                          unsafe_allow_html=True)

    # 3) Filas: nombre + una celda-popover por día
    _grid = _escr.container(key="rosgrid")
    _et = _etq(staff, grupo)
    for pi, u in enumerate(staff):
        usuario = u["User"]
        nom = _et.get(usuario) or u.get("Name") or usuario
        # Un contenedor POR FILA para poder pintarle la franja alterna por su key.
        _row = _grid.container(key=f"rosrow_{_wk}_{pi}")
        cols = _row.columns(anchos)
        if cols[0].button(nom, key=f"pnm_{_wk}_{edicion.clave(usuario)}", width="stretch",
                          help=t("Quick view of this person")):
            st.session_state["_panel_ficha"] = usuario
            st.session_state.pop("_panel_ficha_en", None)   # v552 · del tablero: arriba
            st.session_state["_fp_ir"] = True               # v553 · llevar la vista
            st.rerun()
        # v725 · bajo el nombre, sus días y TODAS sus obras de la semana («5 day(s) · Bondi Junction L2, Ryde…»)
        cols[0].caption(_pie_persona({x: _vis[usuario, x] for x in dias}, dias, tidx))
        for di, d in enumerate(dias):
            col = cols[di + 1]
            _v = _vis[usuario, d]
            asigs, nota = _v["asigs"], _v["nota"]
            items_cur = ([it for it in R.celda_items(datos, usuario, d) if it["asig"] in asigs]          # v277: con franja
                         or [{"asig": a, "ini": "", "fin": ""} for a in asigs])
            # Etiqueta del trigger (v295). Antes se pegaban todas las etiquetas CON su
            # franja y la celda desbordaba a 2 líneas ilegibles:
            #     "prueba2 7:00–15:30 · prueba 3 7:00–15:30"
            # Dos arreglos:
            #  (a) la franja SOLO si difiere del turno estándar — repetir "7:00–15:30"
            #      en cada chip gastaba medio ancho diciendo «lo normal», y de paso
            #      escondía las que SÍ son excepción, que es lo único que hay que ver.
            #  (b) con 3+ trabajos no entra ni así → el primero y un contador; el
            #      resto se ve (y se edita) al abrir la celda.
            _trig = []
            for it in items_cur:
                _fl = R.franja_label(it["ini"], it["fin"])
                if (it["ini"], it["fin"]) == R.TURNO_DEFAULT:
                    _fl = ""
                _trig.append(_corta(it["asig"], tidx) + (f" {_fl}" if _fl else ""))
            # v725 · el nombre CORTO en cada día (el completo, al pasar el ratón y en el editor); dos en un día,
            # «A + B» (en dos líneas si no caben); con 3+, el primero y un contador (v295)
            et = f"{_trig[0]} +{len(_trig) - 1}" if len(_trig) > 2 else " + ".join(_trig)
            _todo = " · ".join(R.etiqueta_de(a, tidx) for a in asigs)
            # ⚠️ v771 · PLA-18: el editor se monta al ABRIR la celda (`on_change="rerun"` + `.open`). Se montaban todos, dos
            # veces (escritorio y móvil): con 15 personas, 930 controles y 2 s en cada clic del Panel.
            _pop = col.popover(et or _v["txt"], key=_clave_celda(_wk, _gp, usuario, d), width="stretch",
                               help=_todo or (_aus_txt(_v["pedida"]) if _v["pedida"] else str(_v["empresa"].get("Name", ""))) or None,
                               on_change="rerun")
            if _pop.open:
                with _pop:
                    _editor_celda(grupo, lunes, dias, datos, tidx, usuario, nom, d, _wk, _gp, etq, val_by_etq, etq_by_val, foto=foto)
            if asigs and _v["pedida"]:                   # v787 · tiene obra y ha pedido ese día
                col.markdown(f'<div style="font-size:11px;font-weight:600;color:{theme.AMBAR_TXT};line-height:1.3;padding:0 2px">'
                             + _esc(t("Requested")) + "</div>", unsafe_allow_html=True)
            if nota:
                # ⚠️ v412: la nota era un `st.caption` y en producción medía **61 px**
                # frente a los 53 de la propia celda — ocupaba MÁS que el trabajo que
                # anota, y era el mayor responsable de que su fila triplicara a las
                # demás. Pasa a UNA línea con elipsis y el texto completo en el `title`
                # nativo: se acota lo que OCUPA, no lo que se puede saber (además sigue
                # entero en el editor de la celda).
                # ⚠️ Se escapan las comillas ADEMÁS del HTML: `_esc` no las toca, y una
                # comilla en la nota rompería el atributo `title` — que aquí no es solo
                # un fallo de pintado, es una vía para inyectar atributos.
                # ⚠️ v415: de UNA línea a HASTA DOS. La de v412 (`nowrap` + elipsis)
                # cortaba **2 de las 3 notas reales** del grupo, y a la peor
                # —«⚠️ se pisa: dos obras a la vez», que es justo un aviso— le faltaban
                # **3 px** de 135. Las notas de este tablero son avisos: cortarlas es
                # cortar lo que hay que leer de un vistazo.
                # ⚠️ «HASTA» dos, no «dos»: con `-webkit-line-clamp` la nota corta sigue
                # ocupando UNA línea (14 px, medido) y solo la larga paga el alto, así
                # que no se deshace lo que ganó v412 — lo pagan las 2 filas que lo
                # necesitan, no las 8.
                # ⚠️ `max-height` de respaldo: el navegador blockifica el
                # `display:-webkit-box` (sale `flow-root`, medido), así que el tope real
                # lo pone él — misma lección que el label de la celda en v412.
                _nt = _esc(nota)
                col.markdown(
                    f'<div title="{_nt.replace(chr(34), "&quot;")}" '
                    f'style="font-size:11px;color:#6b7280;line-height:1.3;'
                    f'overflow:hidden;padding:0 2px;display:-webkit-box;'
                    f'-webkit-line-clamp:2;-webkit-box-orient:vertical;'
                    f'max-height:29px">{_nt}</div>', unsafe_allow_html=True)

    # ── v725 · en el MÓVIL, UN día cada vez ─────────────────────────────────────
    # La rejilla de 5 columnas se apilaba en el teléfono sin decir qué día era cada celda (la página medía 3882 px).
    # Se pintan los dos bloques y el CSS enseña el que toca; cada persona abre el MISMO editor (`_editor_celda`).
    st.markdown("<style>@media (max-width: 640px){.st-key-ros_escritorio{display:none!important}}"
                "@media (min-width: 641px){.st-key-ros_movil{display:none!important}}"
                "[class*='st-key-rosmov_'] button{justify-content:flex-start!important;min-height:0!important}"
                "[class*='st-key-rosmov_'] button p{text-align:left!important}</style>", unsafe_allow_html=True)
    from core.maps import literal_md
    with st.container(key="ros_movil"):
        _dm = st.radio(t("Day"), dias, index=_idx_hoy(lunes, dias), horizontal=True, key="cpxseg_rosdia_movil",
                       label_visibility="collapsed",
                       format_func=lambda x: f"{R.DIAS_LABEL[x]} {R.fecha_de_dia(lunes, x).strftime('%d')}")
        _cssm = []
        _cer = dias_empresa.de_dia(grupo, R.fecha_de_dia(lunes, _dm))
        if _cer:                                                      # v785
            st.caption(":material/event_busy: " + t("{n}: the company does not work that day.", n=literal_md(_cer.get("Name", ""))))
        for pi, u in enumerate(staff):
            usuario = u["User"]
            nom = _et.get(usuario) or u.get("Name") or usuario
            _v = _vis[usuario, _dm]
            _a = _v["asigs"]
            _k = f"rosmov_{_wk}_{_gp}_{edicion.clave(usuario, _dm)}"
            _sh = (f"box-shadow:0 0 0 2px {theme.ROJO} inset!important;"
                   if "choque" in (marcas.get((usuario, _dm)) or set()) else "")
            if _a:
                _bg = R.color_de(_a[0], tidx)
                _cssm.append(f".st-key-{_k} button{{background:{_bg}!important;color:{_texto_sobre(_bg)}!important;"
                             f"border-color:{_bg}!important;{_sh}}}")
            _lbl = f"**{literal_md(nom)}** · " + (" + ".join(_corta(a, tidx) for a in _a) if _a else
                                                  t(":gray[off]") if _v["que"] == presencia.CERRADO
                                                  else "" if _v["pedida"] else t(":green[free]"))
            if _v["pedida"]:
                _lbl += " · " + t("requested off") if _a else t(":orange[requested off]")       # sobre el color de la obra, en su tinta
            _pop = st.popover(_lbl, key=_k, width="stretch", on_change="rerun")
            if _pop.open:
                with _pop:
                    _editor_celda(grupo, lunes, dias, datos, tidx, usuario, nom, _dm, _wk, _gp, etq, val_by_etq, etq_by_val,
                                  pref="m", foto=foto)
        if _cssm:
            st.markdown("<style>" + "".join(_cssm) + "</style>", unsafe_allow_html=True)


def _grid_html(staff, lunes, datos, tidx, resaltar="", dias=None, cerrados=None, grupo="") -> str:
    """`cerrados` (v785): `{día: nombre}` de los días en que la empresa no trabaja; van bajo su fecha."""
    dias = dias or R.DIAS
    ths = ['<th style="text-align:left;padding:6px 8px;font-size:12px;color:#6b7280;'
           'position:sticky;left:0;background:#fff;">' + t('Person') + '</th>']
    for d in dias:
        f = R.fecha_de_dia(lunes, d)
        ths.append(f'<th style="padding:6px 8px;font-size:12px;color:#6b7280;'
                   f'min-width:120px;">{R.DIAS_LABEL[d]} {f.strftime("%d/%m")}'
                   + (f'<div style="font-size:11px;font-weight:600">{_esc((cerrados or {})[d])}</div>' if (cerrados or {}).get(d) else "")
                   + '</th>')
    # ⚠️ v777 · PLA-15, decidido por el usuario: los demás ven «Leave», no «Sick leave · AUS-0009» (es un dato de salud). La nota de
    # una ausencia la lee entera solo la persona; las demás notas del tablero siguen a la vista
    filas = []
    foto = presencia.Foto(grupo) if grupo else None
    _et = _etq(staff)
    for u in staff:
        usr = u["User"]
        nom = _et.get(usr) or u.get("Name") or usr
        _mio = (str(usr) == str(resaltar))
        _nbg = "#fff7e6" if _mio else "#fff"
        celdas = [f'<td style="padding:5px 8px;font-size:13px;font-weight:{"800" if _mio else "600"};'
                  f'color:#1f2937;white-space:nowrap;position:sticky;left:0;background:{_nbg};'
                  f'border-right:1px solid #eef1f5;">{"<span style=\"font-family:&#39;Material Symbols Rounded&#39;;vertical-align:-2px\">arrow_forward</span> " if _mio else ""}{_esc(nom)}</td>']
        for d in dias:
            items = R.celda_items(datos, usr, d)              # v277: con franja horaria
            nota = R.celda(datos, usr, d).get("nota", "")
            if not _mio:        # v787 · también el día planificado a pesar de su baja: sin «Leave» en la celda, se leía «Sick leave» bajo la obra
                nota = "" if R.es_ausencia(_cruda(datos, usr, d)) else R.separa_marca(nota)[1]
            _v = _vista_celda(foto, usr, R.fecha_de_dia(lunes, d), _cruda(datos, usr, d), tidx) if foto else None      # v787
            if _v and _v["que"] == presencia.CERRADO:
                cont = f'<div style="color:{theme.GRIS_TXT};padding:2px 5px">{_esc(t("off"))}</div>'
            elif _v and _mio and _v["que"] == presencia.LIBRE and _v["pedida"]:
                cont = f'<div style="color:{theme.AMBAR_TXT};font-weight:600;padding:2px 5px">{_esc(t("Requested"))}</div>'
            elif items or (_v and _v["que"] == presencia.FUERA):
                items = items or [{"asig": _v["estado"], "ini": "", "fin": ""}]
                _chips = []
                for it in items:
                    _bg = R.color_de(it["asig"], tidx)
                    _fl = R.franja_label(it["ini"], it["fin"])
                    _fh = (f'<span style="opacity:.85;font-weight:400;"> · {_esc(_fl)}</span>'
                           if _fl else "")
                    _chips.append(
                        f'<div style="background:{_bg};color:{_texto_sobre(_bg)};'
                        f'border-radius:5px;padding:2px 5px;margin-bottom:2px;font-weight:600;">'
                        f'{_esc(R.etiqueta_de(it["asig"], tidx))}{_fh}</div>')
                cont = "".join(_chips)
                if nota:
                    cont += (f'<div style="font-size:11px;opacity:0.8;color:#4b5563;">'
                             f'{_esc(nota)}</div>')
            else:
                cont = "&nbsp;"
            celdas.append(f'<td style="padding:4px 5px;background:#fff;'
                          f'font-size:11px;line-height:1.25;vertical-align:top;">'
                          f'{cont}</td>')
        filas.append("<tr>" + "".join(celdas) + "</tr>")
    return ('<div style="overflow-x:auto;margin:10px 0;">'
            '<table style="border-collapse:separate;border-spacing:3px;width:100%;">'
            "<thead><tr>" + "".join(ths) + "</tr></thead>"
            "<tbody>" + "".join(filas) + "</tbody></table></div>")


def _opciones(grupo, tidx):
    """[(etiqueta, valor)] para el selector: neutro + PROYECTOS (directo) + trabajos
    (no-proyecto) + estados. Un proyecto ya es asignable por sí mismo (v218): no hay que
    crear un 'trabajo' que lo enlace. Los proyectos completados/cancelados no se ofrecen."""
    op = [("— unassigned —", "")]
    try:
        # v422: **con las localizaciones internas**. Asignar el almacén desde el tablero
        # es la vía por la que alguien de obra puede fichar ahí un día suelto, sin darle
        # acceso permanente — es lo que el usuario pidió como «asignados en momentos
        # particulares mediante la planificación».
        # ⚠️ v777 · PLA-03: por el ID, con la etiqueta única (v306). Con el nombre a secas, dos «Harbour Tower» eran la misma opción:
        # una imposible de elegir, y una celda que YA la tenía pasaba a la OTRA al guardar una nota (y se le daba acceso a ella)
        _todas = P.list_projects(grupo=grupo, incluir_internos=True)
        _ep = P.etiqueta_proyectos(_todas)
        for p in _todas:
            if str(p.get("Status", "")) in ("Completed", "Cancelled", P.INTERNO_CERRADA):
                continue
            op.append((_ep[str(p.get("ID", ""))], str(p.get("ID", ""))))
    except Exception:
        pass
    # v726 · los TRABAJOS que se pueden planificar (T2 del usuario: en el tablero se elige un trabajo CONCRETO,
    # «JOB-0001 · Delivery · Deliver rails…»; el catálogo viejo —un nombre y un color— se retiró).
    try:
        from core import jobs as J
        for j in J.list_jobs(grupo):
            if J.estado(j) in (J.POR_PROGRAMAR, J.PROGRAMADO, J.EN_CURSO):
                op.append((J.etiqueta(j), str(j.get("ID", ""))))
    except Exception:
        pass
    for k, v in R.ESTADOS.items():
        op.append((str(v["nombre"]), k))
    return op


def _esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
