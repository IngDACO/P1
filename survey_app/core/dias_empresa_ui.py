# -*- coding: utf-8 -*-
"""Los días de la empresa y la ventana «Add time off» (v785).

- `tarjeta`: la lista de los días en que la empresa no trabaja (festivos, cierres, RDO), con lo que cada uno hace y «Remove».
- `ventana`: una sola ventana para dar días: a una persona, a varias o a toda la empresa, una vez o repetido. Antes de confirmar dice
  lo que va a pasar (`cierres.vista`): a quién le falta saldo, qué obras se mueven, qué se libera en el tablero.
- `aplicar_apuntado`: lo que apuntó un botón, ARRIBA de la pantalla y en la pasada siguiente (acción diferida, trampa 37).

⚠️ La ventana se vuelve a abrir en cada pasada mientras `_aus_alta` esté puesta (como la burbuja del asistente): así un aviso o el
clic de otro botón no la cierran a medias. La cierran la X, Esc, «Cancel» o confirmar.
⚠️ El botón de confirmar solo APUNTA lo que enseña la ventana; las reglas se vuelven a mirar al escribir (`cierres.cerrar`,
`ausencias_ui.registrar_varias`)."""
import html
from datetime import timedelta

import streamlit as st

from core import ausencias as AU
from core import ausencias_equipo_ui as AE
from core import cierres, clock, flash
from core import dias_empresa as DE
from core import ui_common as ui
from core.i18n import t
from core.maps import literal_md
from core.num import dmy, parse_date

MODOS = ("persona", "varias", "empresa")
EMOJI = {DE.CIERRE: "🏢", DE.RDO: "📅", DE.FESTIVO: "🎉"}
_VISTOS = 7                       # los días de empresa de entrada; el resto, con un botón
_FECHAS = 6                       # cuántas fechas se nombran; el resto, contadas
_OBRAS = 3
MAX_VARIAS = 400                  # filas de una vez (13 personas × 26 quincenas son 338)


# ═══════════════════════════════════════════════════════════════════
# La ventana
# ═══════════════════════════════════════════════════════════════════
def abrir(modo="persona", usuario="", tipo="", dia=None) -> None:
    """Pide la ventana para la pasada siguiente. Cada vez nace limpia: sus controles llevan generación (trampa 31).
    v787 · Con el `tipo` y el `dia` puestos cuando se abre desde una celda del tablero."""
    ss = st.session_state
    ss["_aus_alta_gen"] = ss.get("_aus_alta_gen", 0) + 1
    ss["_aus_alta"] = {"modo": modo, "usuario": str(usuario or ""), "tipo": str(tipo or ""), "dia": dia.isoformat() if dia else ""}


def _cerrar() -> None:
    st.session_state.pop("_aus_alta", None)


def ventana(grupo) -> None:
    """Si alguien la pidió, la ventana. Se llama al FINAL de la pantalla."""
    a = st.session_state.get("_aus_alta")
    if not a:
        return
    tit = t("Load the public holidays") if a["modo"] == "festivos" else t("Add time off")
    st.dialog(tit, width="large", on_dismiss=_cerrar)(_cuerpo)(grupo, a["modo"], a["usuario"])


@ui.avisa_si_ocupada
def _cuerpo(grupo, modo, usuario) -> None:
    st.markdown(AE.CSS, unsafe_allow_html=True)
    if modo == "festivos":
        return _de_festivos(grupo)
    g = st.session_state.get("_aus_alta_gen", 0)
    et = {"persona": t("One person"), "varias": t("Several"), "empresa": t("Whole company")}
    _k = f"aus_alta_who_{g}"
    if _k not in st.session_state:
        st.session_state[_k] = modo
    quien = st.segmented_control(t("Who"), MODOS, key=_k, required=True, format_func=et.get)
    if quien == "empresa":
        _de_empresa(grupo, g)
    else:
        _de_personas(grupo, g, quien == "varias", usuario)


def _apuntar(acc) -> None:
    """La acción, para la pasada siguiente; la ventana se cierra."""
    st.session_state["_aus_accion"] = {"empresa": True, **acc}
    _cerrar()
    st.rerun()


def _botones(g, texto, acc, parado) -> None:
    c1, c2 = st.columns(2)
    if c1.button(texto, type="primary", width="stretch", key=f"aus_alta_ok_{g}", disabled=parado):
        _apuntar(acc)
    if c2.button(t("Cancel"), width="stretch", key=f"aus_alta_no_{g}"):
        _cerrar()
        st.rerun()


def _fechas_txt(rangos) -> str:
    """«Mon 11/01, Mon 25/01 … and 4 more»."""
    v = [AE.rango(a, b) for a, b in rangos[:_FECHAS]]
    return ", ".join(v) + (" " + t("and {n} more, until {d}", n=len(rangos) - _FECHAS, d=dmy(rangos[-1][1])) if len(rangos) > _FECHAS
                           else "")


def _repetir(g, desde, col) -> tuple:
    """El control «Repeat» y, si se repite, hasta cuándo. `(cada cuántas semanas, hasta)`."""
    et = {0: t("Does not repeat"), 1: t("Every week"), 2: t("Every 2 weeks"), 4: t("Every 4 weeks")}
    c1, c2 = col.columns(2)
    cada = c1.selectbox(t("Repeat"), list(cierres.CADA), format_func=et.get, key=f"aus_alta_rep_{g}")
    if not cada:
        return 0, None
    # la clave lleva la fecha de inicio: al moverla, «Until» nace otra vez tres meses después y no queda antes
    return cada, c2.date_input(t("Until"), value=desde + timedelta(weeks=12), min_value=desde, format="DD/MM/YYYY",
                               key=f"aus_alta_until_{g}_{desde:%Y%m%d}")


def _rango_fechas(g, grupo, uno_solo=False, etq_uno="") -> tuple:
    """«From» y «To» (o un día solo). «To» no se queda antes que «From» (v687)."""
    from core.ausencias_ui import _hasta_no_antes
    hoy = parse_date((st.session_state.get("_aus_alta") or {}).get("dia")) or clock.today(grupo)
    if uno_solo:
        d = st.date_input(etq_uno or t("Day"), value=hoy, key=f"aus_alta_d_{g}", format="DD/MM/YYYY")
        return d, d
    c1, c2 = st.columns(2)
    d = c1.date_input(t("From"), value=hoy, key=f"aus_alta_d_{g}", format="DD/MM/YYYY", on_change=_hasta_no_antes,
                      args=(f"aus_alta_d_{g}", f"aus_alta_h_{g}"))
    h = c2.date_input(t("To"), value=hoy, key=f"aus_alta_h_{g}", format="DD/MM/YYYY")
    return d, h


# ── Una persona, o varias ────────────────────────────────────────
def _nombre_tipo(k) -> str:
    c = AU.cfg_tipo(k)
    _x = {AU.LIBRE: t("unpaid"), AU.EMPRESA: t("paid by the company")}.get(k, "")
    return f"{c['emoji']} {AU.nombre_tipo(k)}" + (f" ({_x})" if _x else "")


def _de_personas(grupo, g, varias, pre) -> None:
    todos = AE.gente(grupo)
    nom = {x["usuario"]: x["nombre"] for x in todos}
    if varias:
        sel = st.multiselect(t("People"), list(nom), format_func=lambda u: nom.get(u, u), key=f"aus_alta_people_{g}",
                             placeholder=t("Pick the people"))
    else:
        _k = f"aus_alta_u_{g}"
        opc = {v: k for k, v in nom.items()}
        if pre in nom and _k not in st.session_state:
            st.session_state[_k] = nom[pre]                    # antes de crear el control (v111)
        u = ui.elegir(t("Person"), opc, key=_k, vacio=t("— pick the person —"))
        sel = [u] if u else []
    _tp = (st.session_state.get("_aus_alta") or {}).get("tipo")
    if _tp and f"aus_alta_type_{g}" not in st.session_state:
        st.session_state[f"aus_alta_type_{g}"] = _tp           # antes de crear el control, como la persona
    tipo = st.selectbox(t("Type"), [*AU.TIPOS, AU.EMPRESA], format_func=_nombre_tipo, key=f"aus_alta_type_{g}")
    desde, hasta = _rango_fechas(g, grupo)
    cada, tope = _repetir(g, desde, st)
    c1, c2 = st.columns([1.6, 1], vertical_alignment="bottom")
    motivo = c1.text_input(t("Reason (optional)"), key=f"aus_alta_why_{g}", placeholder=t("Called in sick this morning"))
    findes = c2.checkbox(t("Include weekends"), key=f"aus_alta_we_{g}",
                         help=t("Tick this only if those days are worked. Otherwise they are not taken off the balance."))
    if not sel:
        st.caption(t("Pick the person to see what it takes.") if not varias else t("Pick the people to see what it takes."))
        _botones(g, t(":material/check_circle: Add the days off"), {}, True)
        return
    if hasta < desde:
        st.warning(t("The end date cannot be earlier than the start date."))
        _botones(g, t(":material/check_circle: Add the days off"), {}, True)
        return
    rangos = cierres.repetidas(desde, hasta, cada, tope)
    filas = [{"usuario": u, "nombre": nom[u], "tipo": tipo, "desde": a, "hasta": b, "motivo": motivo.strip(), "findes": findes}
             for u in sel for a, b in rangos]
    if len(filas) > MAX_VARIAS:
        st.error(t("That is {n} absences at once: do it in two goes (up to {m}).", n=len(filas), m=MAX_VARIAS))
        _botones(g, t(":material/check_circle: Add the days off"), {}, True)
        return
    malas = AU.problemas_varias(grupo, filas)
    _no = {(f["usuario"], f["desde"]) for f, _w in malas}
    buenas = [f for f in filas if (f["usuario"], f["desde"]) not in _no]
    n = _vista_personas(grupo, buenas, malas, tipo, findes, nom)
    _tx = t(":material/check_circle: Add 1 day off") if n == 1 else t(":material/check_circle: Add {n} days off", n=n)
    _botones(g, _tx if n else t(":material/check_circle: Add the days off"), {"varias": buenas}, not buenas)


def _vista_personas(grupo, buenas, malas, tipo, findes, nom) -> int:
    """El recuadro «Before you confirm» de una persona o de varias. Devuelve cuántos días se van a dar."""
    dias = {}
    for f in buenas:
        dias.setdefault(f["usuario"], []).extend(AU.dias_del_rango(f["desde"], f["hasta"], findes, grupo=grupo))
    total = sum(len(v) for v in dias.values())
    with st.container(border=True, key="aus_alta_box"):
        st.markdown(t("**Before you confirm**"))
        tx = []
        if buenas:
            rangos = sorted({(f["desde"], f["hasta"]) for f in buenas})
            _cada_uno = {len(v) for v in dias.values()}
            _nd = _n_dias(max(_cada_uno))
            _q = (literal_md(nom[buenas[0]["usuario"]]) if len(dias) == 1 else t("{n} people", n=len(dias)))
            tx.append(f"**{_q}** · " + (_nd if len(_cada_uno) == 1 else t("up to {d}", d=_nd))
                      + (" " + t("each") if len(dias) > 1 else "") + ": " + _fechas_txt(rangos) + ".")
            tx.append(_sin_cargar(grupo, rangos))
            tx += _saldo_txt(grupo, dias, tipo, nom)
            _fs = sorted({d for v in dias.values() for d in v})
            _lab = [d for d in _fs if DE.es_laborable(grupo, d)]
            _campo = {x["usuario"] for x in AE.gente(grupo) if x["campo"]}
            if _lab and _campo & set(dias):
                k, m = min((AE.disponibles(grupo, d, {u for u, v in dias.items() if d in v}) for d in _lab), key=lambda x: x[0])
                tx.append(t("**Crew left:** {n} of {m} on the tightest day.", n=k, m=m) if len(_lab) > 1
                          else t("**Crew left** that day: {n} of {m}.", n=k, m=m))
            _tab = cierres.en_tablero(grupo, [d for d in _fs if d >= clock.today(grupo)], solo=set(dias))
            tx.append(t("**Board:** nothing assigned on those days.") if not _tab
                      else t("**Board:** 1 assignment on those days is freed.") if _tab == 1
                      else t("**Board:** {n} assignments on those days are freed.", n=_tab))
            tx.append(t("They are told once, with all their dates.") if len(dias) == 1
                      else t("Each person is told once, with all their dates."))
        if tx:
            st.markdown("\n".join("- " + x for x in tx if x))
        for f, w in malas[:_FECHAS]:
            st.markdown(f":red[:material/block: **{literal_md(nom[f['usuario']])}** · {AE.rango(f['desde'], f['hasta'])}:] {w}")
        if len(malas) > _FECHAS:
            st.caption(t("…and {n} more that cannot be added.", n=len(malas) - _FECHAS))
        if malas and buenas:
            st.caption(t("Those are left out; the rest is added."))
    return total


def _n_dias(n) -> str:
    """«1 day» · «3 days»."""
    from core.ausencias_ui import _dias
    return _dias(n)


def _saldo_txt(grupo, dias, tipo, nom) -> list:
    """Cómo queda el saldo de cada uno (vacaciones y baja: lo demás no tiene tope)."""
    if tipo not in (AU.VACACIONES, AU.ENFERMEDAD):
        return []
    v, sobre = [], []
    for u, ds in dias.items():
        for p in AU.por_periodo(grupo, u, tipo, ds):
            _q = max(p["disponibles"], 0)
            v.append(f"{literal_md(nom[u])} {_q:g} → {max(_q - p['dias'], 0):g}" + AU.anio_txt(p["periodo"], grupo))
            if p["exceso"]:
                sobre.append(f"{literal_md(nom[u])} ({p['exceso']})")
    out = [t("**Days left after this:** ") + ", ".join(v[:_FECHAS]) + ("…" if len(v) > _FECHAS else ".")]
    if sobre:
        out.append(t(":red[**Over their sick leave balance:**] {l}. It is recorded anyway: decide below how those days are paid.",
                     l=", ".join(sobre)))
    return out


# ── Toda la empresa ──────────────────────────────────────────────
def _de_empresa(grupo, g) -> None:
    c1, c2 = st.columns(2)
    clase = c1.selectbox(t("What"), [DE.CIERRE, DE.RDO, DE.FESTIVO], key=f"aus_alta_kind_{g}",
                         format_func=lambda k: f"{EMOJI[k]} " + (t("Shutdown (the company closes)") if k == DE.CIERRE
                                                                else DE.nombre_clase(k)))
    # el nombre y la paga son de ESA clase: su clave la lleva, para que el de un RDO no se quede puesto en un festivo
    nombre = c2.text_input(t("Name"), value={DE.CIERRE: t("Company shutdown"), DE.RDO: t("Rostered day off")}.get(clase, ""),
                           key=f"aus_alta_name_{clase}_{g}", placeholder=t("e.g. Christmas shutdown"),
                           help=t("It is what everybody reads on the calendar and in their notice."))
    desde, hasta = _rango_fechas(f"{g}_{clase}", grupo, clase != DE.CIERRE)
    rangos = [(desde, hasta)]
    paga, excepto = "", []
    if clase == DE.RDO:
        cada, tope = _repetir(g, desde, st)
        rangos = cierres.repetidas(desde, hasta, cada, tope)
    if clase != DE.FESTIVO:
        # D2 del usuario: se elige cada vez. De entrada, lo normal en cada caso
        paga = st.radio(t("How are those days paid?"), DE.PAGAS, format_func=DE.nombre_paga, horizontal=True,
                        index=DE.PAGAS.index(DE.PAGA_SALDO if clase == DE.CIERRE else DE.PAGA_EMPRESA), key=f"aus_alta_pay_{clase}_{g}")
    nom = {x["usuario"]: x["nombre"] for x in AE.gente(grupo)}
    excepto = st.multiselect(t("Except (they work those days)"), list(nom), format_func=lambda u: nom.get(u, u),
                             placeholder=t("Nobody: everyone is off"), key=f"aus_alta_exc_{g}", select_all=False)
    _tx = {DE.CIERRE: t(":material/check_circle: Close the company those days"),
           DE.RDO: (t(":material/check_circle: Give everyone that day off") if len(rangos) == 1
                    else t(":material/check_circle: Give everyone those {n} days off", n=len(rangos))),
           DE.FESTIVO: t(":material/check_circle: Add the public holiday")}[clase]
    acc = {"cerrar": {"clase": clase, "nombre": nombre.strip(), "rangos": rangos, "paga": paga, "excepto": list(excepto)}}
    _mal = next((x for x in (DE.problema(grupo, clase, nombre, a, b, paga) for a, b in rangos) if x), "")
    if _mal:
        st.warning(":material/block: " + literal_md(_mal))
        _botones(g, _tx, acc, True)
        return
    if cierres.nadie_libra(grupo, excepto):
        st.warning(t(":material/block: Everyone is on the list of who works, so nobody would be off. Leave at least one person out of it."))
        _botones(g, _tx, acc, True)
        return
    v = cierres.vista(grupo, clase, rangos, paga, excepto)
    if not v["laborables"]:
        st.warning(t(":material/block: Nobody works on those dates anyway (weekend or public holiday): there is nothing to close."))
        _botones(g, _tx, acc, True)
        return
    _vista_empresa(grupo, clase, rangos, paga, v)
    _botones(g, _tx, acc, False)


def _sin_cargar(grupo, rangos) -> str:
    """Los festivos OFICIALES que caen ahí y la empresa no ha cargado, o "". Cerrar por Navidad sin ellos le quitaba a cada uno el 25/12
    de sus vacaciones, y la ventana decía «Back on Fri 25/12»."""
    l = [d for d, _n in DE.por_cargar(grupo) if d.weekday() < 5 and any(a <= d <= b for a, b in rangos)]
    if not l:
        return ""
    _q = ", ".join(AE.dia(d) for d in l[:_FECHAS])
    return (t(":orange[**Public holiday not loaded:**] {l} is an official public holiday, but it counts as a working day here. Load it first, "
              "in «Company days».", l=_q) if len(l) == 1
            else t(":orange[**Public holidays not loaded:**] {l} are official public holidays, but they count as working days here. Load them "
                   "first, in «Company days».", l=_q))


def _cortos(personas) -> str:
    return ", ".join(t("{x} ({n} short)", x=literal_md(p["nombre"]), n=p["faltan"]) for p in personas)


def _vista_empresa(grupo, clase, rangos, paga, v) -> None:
    lab, tx = v["laborables"], []
    con = [p for p in v["personas"] if p["dias"]]
    if clase == DE.FESTIVO:
        tx.append(t("**{d}** is not worked. It is paid 8 h to everyone, except whoever is marked casual, and it is not taken off "
                    "anybody's leave.", d=_fechas_txt(rangos)))
    else:
        fest = [d for a, b in rangos for d in AU.dias_del_rango(a, b) if d in DE.festivos(grupo)]
        tx.append((t("**1 person** off for **{d}** ({r}).", d=_dias_trabajo(len(lab)), r=_fechas_txt(rangos)) if len(con) == 1
                   else t("**{n} people** off for **{d}** ({r}).", n=len(con), d=_dias_trabajo(len(lab)), r=_fechas_txt(rangos)))
                  + (" " + (t("1 public holiday in between is paid and is not taken from leave.") if len(fest) == 1
                            else t("{n} public holidays in between are paid and are not taken from leave.", n=len(fest))) if fest else "")
                  + (" " + t("Back on **{d}**.", d=AE.dia(_vuelta(grupo, rangos[0][1]))) if len(rangos) == 1 else ""))
        tx.append(_sin_cargar(grupo, rangos))
        ya = [p for p in v["personas"] if p["ya"]]
        if ya:
            tx.append(t("{l}: already off on some of those days. What they have stays as it is.",
                        l=_lista([p["nombre"] for p in ya])))
        if not con:
            pass                                # nadie nuevo que librar: ni saldos que mirar ni nada que pagar
        elif paga == DE.PAGA_SALDO:
            falta = [p for p in con if p["faltan"]]
            tx.append(t("**Annual leave:** those days come off each balance.") + " "
                      + ((t(":red[**1 does not have enough**]: {l}. The days they lack go unpaid.", l=_cortos(falta)) if len(falta) == 1
                          else t(":red[**{n} do not have enough**]: {l}. The days they lack go unpaid.", n=len(falta), l=_cortos(falta)))
                         if falta else t("Everyone has enough.")))
        elif paga == DE.PAGA_EMPRESA:
            tx.append(t("**Paid by the company:** 8 h a day each, without touching their leave."))
        else:
            tx.append(t("**Unpaid:** nobody is paid for those days, and their leave stays as it is."))
        cas = [p["nombre"] for p in con if p["casual"]]
        if cas and paga != DE.SIN_PAGA:
            tx.append(t("Casual, so not paid for them: {l}.", l=_lista(cas)))
    tx.append(_obras_txt(v["obras"]))
    tx.append(t("**Board:** nothing assigned on those days.") if not v["tablero"]
              else t("**Board:** 1 assignment on those days is freed.") if v["tablero"] == 1
              else t("**Board:** {n} assignments on those days are freed.", n=v["tablero"]))
    if con:
        tx.append(t("Each person is told once, with all their dates."))
    if v["aviso"]:
        _q = (rangos[0][0] - clock.today(grupo)).days
        tx.append(t(":orange[**Notice:**] {q} Most awards ask for {n} days in writing before sending people on leave for a shutdown, or "
                    "less if most of them agree. Check yours.", n=v["aviso"],
                    q=t("it starts tomorrow.") if _q == 1 else t("it starts today.") if _q == 0
                    else t("it starts in {n} days.", n=_q) if _q > 0 else t("it has already started.")))
    with st.container(border=True, key="aus_alta_box"):
        st.markdown(t("**Before you confirm**"))
        st.markdown("\n".join("- " + x for x in tx if x))


def _dias_trabajo(n) -> str:
    return t("1 working day") if n == 1 else t("{n} working days", n=n)


def _vuelta(grupo, fin):
    """El primer día que se vuelve a trabajar tras ese cierre (que todavía no está puesto)."""
    d = fin + timedelta(days=1)
    libres = DE.no_laborables(grupo) | {x for x, _n in DE.por_cargar(grupo)}
    while d.weekday() > 4 or d in libres:
        d += timedelta(days=1)
    return d


def _lista(xs) -> str:
    return ", ".join(literal_md(x) for x in xs[:_FECHAS]) + (" " + t("and {n} more", n=len(xs) - _FECHAS) if len(xs) > _FECHAS else "")


def _obras_txt(obras) -> str:
    if not obras:
        return t("**Projects:** no planned finish date moves.")
    n = sorted((b - a).days for _i, _n, a, b in obras)
    _d = _n_dias(n[0]) if n[0] == n[-1] else t("{a}–{b} days", a=n[0], b=n[-1])
    ej = "; ".join(f"{literal_md(x)} {a:%d/%m} → {b:%d/%m}" for _i, x, a, b in obras[:_OBRAS])
    return ((t("**Projects:** 1 planned finish date moves ({d}): {l}.", d=_d, l=ej) if len(obras) == 1 else
             t("**Projects:** {n} planned finish dates move ({d}): {l}{m}", n=len(obras), d=_d, l=ej,
               m="…" if len(obras) > _OBRAS else "."))
            + " " + t("A finish date typed by hand on a project stays as it is."))


# ── Los festivos oficiales ───────────────────────────────────────
def _de_festivos(grupo) -> None:
    faltan = DE.por_cargar(grupo)
    if not faltan:
        st.success(t(":material/check_circle: The official public holidays are already loaded."))
        return
    g = st.session_state.get("_aus_alta_gen", 0)
    st.markdown(t("The official **{r}** public holidays, from nsw.gov.au. If your company works one of them, remove it afterwards.",
                  r=DE.region(grupo)))
    st.markdown("<div class='abs-l'>" + "".join(f"<div class='abs-d'><span class='f'>{html.escape(AE.dia(d))}/{d.year % 100:02d}</span>"
                                                f"<span class='n'>{html.escape(n)}</span></div>" for d, n in faltan) + "</div>",
                unsafe_allow_html=True)
    rangos = [(d, d) for d, _n in faltan]
    v = cierres.vista(grupo, DE.FESTIVO, rangos, "", ())
    tx = [t("Nobody works on them. They are paid 8 h to everyone, except whoever is marked casual, and they are not taken off anybody's "
            "leave."), _obras_txt(v["obras"]),
          t("**Board:** nothing assigned on those days.") if not v["tablero"]
          else t("**Board:** 1 assignment on those days is freed.") if v["tablero"] == 1
          else t("**Board:** {n} assignments on those days are freed.", n=v["tablero"])]
    with st.container(border=True, key="aus_alta_box"):
        st.markdown(t("**Before you confirm**"))
        st.markdown("\n".join("- " + x for x in tx))
    _botones(g, t(":material/check_circle: Load the public holiday") if len(faltan) == 1
             else t(":material/check_circle: Load the {n} public holidays", n=len(faltan)), {"festivos": True}, False)


# ═══════════════════════════════════════════════════════════════════
# La tarjeta «Company days»
# ═══════════════════════════════════════════════════════════════════
def series(grupo, hoy) -> list:
    """Los días de empresa de hoy en adelante, `[[fila, …]]`: un RDO que se repite va en UNA línea (la próxima fecha y las demás
    detrás), no en veintiséis."""
    out, donde = [], {}
    for r in DE.list_group(grupo, desde=hoy):
        k = (str(r.get("Name", "")), str(r.get("Created", "")), str(r.get("CreatedBy", ""))) if str(r.get("Kind")) == DE.RDO else r["ID"]
        if k in donde:
            out[donde[k]].append(r)
        else:
            donde[k] = len(out)
            out.append([r])
    return out


def _detalle(grupo, s) -> str:
    """Lo que se lee a la derecha de cada línea."""
    r = s[0]
    clase = str(r.get("Kind", ""))
    if clase == DE.FESTIVO:
        return t("Public holiday")
    if len(s) > 1:
        return t("{n} dates, until {d}", n=len(s), d=dmy(s[-1].get("From")))
    a, b = DE._rango(r)
    n = len(AU.dias_del_rango(a, b, grupo=grupo))
    return _n_dias(n) + " · " + {DE.PAGA_SALDO: t("annual leave"), DE.PAGA_EMPRESA: t("paid"), DE.SIN_PAGA: t("unpaid")}.get(
        str(r.get("Pay", "")), "")


def tarjeta(grupo) -> None:
    from core import projects_ui as _PU
    ss = st.session_state
    hoy = clock.today(grupo)
    faltan, anio, reg = DE.por_cargar(grupo), DE.falta_anio(grupo), DE.region(grupo)
    with st.container(border=True, key="cpx_aus_company"):
        _PU._bajar_a("cpx_aus_company", "_bajar_cpx_aus_company", bloque="center")
        AE.titulo(t("Company days"), "" if faltan or not reg else t("{r} public holidays loaded", r=reg))
        if faltan:
            st.info(t(":material/event: {n} official public holidays are not loaded yet: until they are, the plans and the balances count "
                      "them as working days.", n=len(faltan)) if len(faltan) > 1 else
                    t(":material/event: 1 official public holiday is not loaded yet: until it is, the plans and the balances count it as "
                      "a working day."))
            if st.button(t(":material/download: Load the {r} public holidays", r=reg), key="cpd_load", width="stretch"):
                abrir("festivos")
                st.rerun()
        elif anio:
            st.caption(t(":material/info: The public holidays of {y} are not published yet, or your state is not in the list: add them by "
                         "hand with «Add time off» → Whole company → Public holiday.", y=anio))
        ss_ = series(grupo, hoy)
        if not ss_ and not faltan:
            st.caption(t("No company days ahead."))
        todas = bool(ss.get("_cpd_todos"))
        with st.container(key="cpd_list", gap=None):
            for s in ss_ if todas else ss_[:_VISTOS]:
                _linea_dia(grupo, s)
        if len(ss_) > _VISTOS and st.button(t("Show fewer") if todas else t("See all {n}", n=len(ss_)), key="cpd_all", type="tertiary"):
            ss["_cpd_todos"] = not todas
            st.rerun()
        if st.button(t(":material/event_busy: Close the company some days"), width="stretch", key="cpd_close"):
            abrir("empresa")
            st.rerun()


def _linea_dia(grupo, s) -> None:
    """Una línea: la fecha, el nombre y qué es. El botón abre debajo lo que hace y cómo quitarlo."""
    ss, r = st.session_state, s[0]
    cid = str(r.get("ID", ""))
    a, b = DE._rango(r)
    abierta = ss.get("_cpd_sel") == cid
    with st.container(key=f"cpd_row_{cid}"):
        # la línea, en su contenedor: su estilo (la última columna, de 34 px) alcanzaba a los botones de la ficha de debajo
        with st.container(key=f"cpd_line_{cid}"):
            c1, c2 = st.columns([8, 1], vertical_alignment="center")
        c1.markdown(f"<div class='abs-d'><span class='f'>{html.escape(AE.corto(a, b))}</span>"
                    f"<span class='n'>{html.escape(str(r.get('Name', '')))}</span>"
                    f"<span class='p'>{html.escape(_detalle(grupo, s))}</span></div>", unsafe_allow_html=True)
        if c2.button(AE.flecha(abierta), key=f"cpd_see_{cid}", type="tertiary",
                     help=t("See it or remove it")):
            ss["_cpd_sel"] = "" if abierta else cid
            ss.pop("_cpd_quitar", None)
            st.rerun()
        if abierta:
            with st.container(border=True):
                _ficha_dia(grupo, s)


def _ficha_dia(grupo, s) -> None:
    """Un día de empresa: a quién le toca, quién lo trabaja y quitarlo. Repetido, primero se elige la fecha: todo lo de debajo es de ESA (antes
    era de la primera, sin decirlo, y a las demás no se llegaba)."""
    ss, r = st.session_state, s[0]
    if len(s) > 1:
        fechas = {str(x.get("ID", "")): x for x in s}
        _de = lambda i: AE.dia(DE._rango(fechas[i])[0]) if i in fechas else i
        r = fechas.get(st.selectbox(t("Date"), list(fechas), format_func=_de, key=f"cpd_date_{r.get('ID', '')}"), r)
    cid = str(r.get("ID", ""))
    clase = str(r.get("Kind", ""))
    nom = {x["usuario"]: x["nombre"] for x in AE.gente(grupo)}
    a, b = DE._rango(r)
    st.markdown(f"**{literal_md(r.get('Name'))}** · {DE.nombre_clase(clase)} · {AE.rango(a, b)}"
                + ("" if clase == DE.FESTIVO else f" · {DE.nombre_paga(r.get('Pay'))}"))
    if clase == DE.FESTIVO:
        st.caption(t("Paid 8 h to everyone except casuals; not taken off anybody's leave."))
    else:
        suyas = {str(x.get("User", "")) for x in cierres.de_cierre(grupo, cid)}
        st.caption(t("Off: {l}.", l=_lista(sorted((nom.get(u, u) for u in suyas), key=str.lower))) if suyas else t("Nobody has these days off."))
        falta = cierres.sin_cubrir(grupo, r)
        if falta:
            st.warning(t(":material/person_alert: Not included: {l}. They started later, or their days were cancelled.",
                         l=_lista([p["nombre"] for p in falta])))
            if st.button(t(":material/group_add: Include them"), key=f"cpd_add_{cid}"):
                ss["_aus_accion"] = {"empresa": True, "sumar": cid}
                st.rerun()
    _q = cierres.quedan_en_tablero(grupo, r)
    if _q:
        st.warning(t(":material/calendar_clock: The board still has {n} assignments on those days.", n=_q) if _q > 1 else
                   t(":material/calendar_clock: The board still has 1 assignment on those days."))
        if st.button(t(":material/event_busy: Free the board"), key=f"cpd_free_{cid}"):
            ss["_aus_accion"] = {"empresa": True, "tablero": cid}
            st.rerun()
    _trabajan(cid, r, nom)
    st.caption(t("Added by {q} on {f}.", q=literal_md(nom.get(str(r.get("CreatedBy", "")), str(r.get("CreatedBy", "")))),
                 f=dmy(str(r.get("Created", ""))[:10])))
    if ss.get("_cpd_quitar") != cid:
        if st.button(t(":material/delete: Remove"), key=f"cpd_rm_{cid}"):
            ss["_cpd_quitar"] = cid
            st.rerun()
        return
    st.warning(t("Remove it? It becomes a normal working day again: the plans count it.") if clase == DE.FESTIVO else
               t("Remove it? Everyone's days off from it are cancelled, their balance comes back and they are told. The assignments that "
                 "were freed on the board do not come back by themselves."))
    b1, *_b, b3 = st.columns(3 if len(s) > 1 else 2)
    if b1.button(t(":material/delete: Yes, remove it") if len(s) == 1 else t(":material/delete: Only {d}", d=AE.dia(a)),
                 key=f"cpd_rm_ok_{cid}", type="primary", width="stretch"):
        _quitar([cid])
    if _b and _b[0].button(t(":material/delete: All {n} dates", n=len(s)), key=f"cpd_rm_all_{cid}", width="stretch"):
        _quitar([str(x.get("ID", "")) for x in s])
    if b3.button(t("Keep it"), key=f"cpd_rm_no_{cid}", width="stretch"):
        ss.pop("_cpd_quitar", None)
        st.rerun()


def _trabajan(cid, r, nom) -> None:
    """Quién trabaja ese día, y cambiarlo: el que hace la guardia de Navidad se sabe después de cerrar."""
    ya = sorted(u for u in DE.exceptos(r))
    opc = list(nom) + [u for u in ya if u not in nom]
    # la clave lleva los de ahora: guardado un cambio, nace otra vez con los nuevos
    sel = st.multiselect(t("They work it"), opc, default=ya, format_func=lambda u: nom.get(u, u), placeholder=t("Nobody: everyone is off"),
                         key=f"cpd_exc_{cid}_{'|'.join(ya)}", select_all=False)
    if set(sel) != set(ya) and st.button(t(":material/save: Save who works it"), key=f"cpd_exc_ok_{cid}", type="primary"):
        st.session_state["_aus_accion"] = {"empresa": True, "excepto": (cid, list(sel))}
        st.rerun()


def _quitar(ids) -> None:
    ss = st.session_state
    ss.pop("_cpd_quitar", None)
    ss.pop("_cpd_sel", None)
    ss["_aus_accion"] = {"empresa": True, "quitar": ids}
    st.rerun()


# ═══════════════════════════════════════════════════════════════════
# Lo apuntado, arriba de la pantalla
# ═══════════════════════════════════════════════════════════════════
def _tablero_txt(sin) -> str:
    return " ⚠️ " + t("The board could not be updated ({e}). Open that day in «Company days» to try again.", e=sin) if sin else ""


def aplicar_apuntado(acc, quien, grupo) -> None:
    """Hace lo apuntado y deja el aviso (`ausencias_ui._accion_pendiente` relanza después)."""
    if "varias" in acc:
        from core import ausencias_ui
        ok, m = ausencias_ui.registrar_varias(grupo, acc["varias"], quien)
        (flash.exito if ok else flash.error)(m)
    elif "cerrar" in acc:
        c = acc["cerrar"]
        ok, x = cierres.cerrar(grupo, c["clase"], c["nombre"], c["rangos"], c["paga"], c["excepto"], quien)
        if not ok:
            flash.error(x)
            return
        n = len({a["User"] for a in x["creadas"]})
        flash.exito((t("«{x}» is on the calendar.", x=literal_md(c["nombre"])) if c["clase"] == DE.FESTIVO else
                     t("«{x}» is on the calendar: {n} people off, and each one is being told.", x=literal_md(c["nombre"]), n=n))
                    + _tablero_txt(x["sin_tablero"]))
        if x["saltadas"]:
            flash.aviso(t("Left out because they already had something on those days: {l}.",
                          l=_lista(sorted({str(f["nombre"]) for f, _w in x["saltadas"]}))))
    elif "festivos" in acc:
        ok, x = cierres.cargar_festivos(grupo, quien)
        if not ok:
            flash.error(x)
            return
        flash.exito(t("{n} public holidays loaded.", n=x["cuantos"]) + _tablero_txt(x["sin_tablero"]))
    elif "sumar" in acc:
        ok, x = cierres.sumar_gente(grupo, acc["sumar"], quien)
        if not ok:
            flash.error(x)
            return
        _n = x["personas"]
        flash.exito((t("{n} more people off, and told.", n=_n) if _n != 1 else t("1 more person off, and told.")) + _tablero_txt(x["sin_tablero"]))
    elif "tablero" in acc:
        ok, m = cierres.vaciar_tablero(grupo, acc["tablero"])
        (flash.exito if ok else flash.error)(m)
    elif "excepto" in acc:
        ok, x = cierres.cambiar_excepto(grupo, acc["excepto"][0], acc["excepto"][1], quien)
        if not ok:
            flash.error(x)
            return
        flash.exito(t("Saved.") + (" " + t("Their days off from it are cancelled and they are told.") if x["trabajan"] else "")
                    + (" " + t("{n} more off, and told.", n=x["libran"]) if x["libran"] else "") + _tablero_txt(x["sin_tablero"]))
    elif "quitar" in acc:
        gente, mal = set(), ""
        for cid in acc["quitar"]:
            ok, x = cierres.reabrir(grupo, cid, quien)
            if not ok:
                mal = x
                break
            gente.add(x["personas"])
            mal = mal or x["sin_tablero"] and _tablero_txt(x["sin_tablero"]) or ""
        if mal and not mal.startswith(" ⚠️"):
            flash.error(mal)
            return
        flash.exito(t("Removed.") + (" " + t("Their days off are cancelled and they are being told.") if max(gente or {0}) else "") + mal)


# ═══════════════════════════════════════════════════════════════════
# El campo: los días de la empresa que le tocan
# ═══════════════════════════════════════════════════════════════════
def lista_campo(grupo, usuario) -> None:
    """Los próximos días en que la empresa no trabaja, en «My absences» (sin lo que esa persona sí trabaja)."""
    hoy = clock.today(grupo)
    v = [s for s in series(grupo, hoy) if str(usuario) not in DE.exceptos(s[0])]
    if not v:
        return
    with st.container(border=True, key="cpx_aus_mine_company"):
        AE.titulo(t("Company days"), t("nobody works on them"))
        todas = bool(st.session_state.get("_cpd_todos"))
        h = ""
        for s in v if todas else v[:4]:
            a, b = DE._rango(s[0])
            _q = {DE.FESTIVO: t("Public holiday")}.get(str(s[0].get("Kind", "")), "") or _suyo(grupo, usuario, s[0])
            h += (f"<div class='abs-d'><span class='f'>{html.escape(AE.corto(a, b))}</span><span class='n'>"
                  f"{html.escape(str(s[0].get('Name', '')))}</span><span class='p'>{html.escape(_q)}"
                  + (f"<br>{html.escape(t('then {l}', l=', '.join(AE.dia(DE._rango(x)[0]) for x in s[1:4])))}" if len(s) > 1 else "")
                  + "</span></div>")
        st.markdown(h, unsafe_allow_html=True)
        if len(v) > 4 and st.button(t("Show fewer") if todas else t("See all {n}", n=len(v)), key="cpd_mine_all", type="tertiary"):
            st.session_state["_cpd_todos"] = not todas
            st.rerun()


def _suyo(grupo, usuario, r) -> str:
    """Cómo se le paga a ESA persona: lo que dicen SUS ausencias de ese cierre, no lo que se eligió para todos."""
    por = {}
    for a in cierres.de_cierre(grupo, r.get("ID")):
        if str(a.get("User", "")) == str(usuario):
            por[str(a.get("Type", ""))] = por.get(str(a.get("Type", "")), 0) + len(AU.dias_de(a))
    _n = {AU.VACACIONES: t("from your annual leave"), AU.EMPRESA: t("paid"), AU.LIBRE: t("unpaid")}
    return " · ".join(f"{_n_dias(n)} {_n.get(k, '')}".strip() for k, n in por.items()) or t("Company closed")


def aviso_rango(grupo, usuario, desde, hasta) -> str:
    """Lo que hay de la empresa dentro de lo que se está pidiendo («25/12 is a public holiday: …»), o ""."""
    d, h = parse_date(desde), parse_date(hasta)
    if not d or not h or h < d:
        return ""
    fest = [x for x in sorted(DE.festivos(grupo)) if d <= x <= h and x.weekday() < 5]
    if not fest:
        return ""
    return t(":material/event: Public holidays in between, not taken off your balance: {l}.", l=", ".join(AE.dia(x) for x in fest))
