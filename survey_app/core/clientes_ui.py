"""👥 Contactos — gestión de clientes (CRM básico).

Lista de clientes → seleccionar uno abre su detalle: ficha de contacto editable,
resumen (proyectos/avance/horas/costo/alarmas) y sus proyectos (clickeables →
abren el proyecto en la sección Proyectos). El enlace cliente↔proyecto usa
`ClienteID` (ID-primero) con respaldo por el texto `Cliente` — ver `core/clientes.py`.
"""
import pandas as pd

from core.i18n import t, etiqueta as _etq
import streamlit as st

from core import edicion
from core import flash
from core import busqueda

from core import alerts, expenses, maps
from core import clientes as C
from core import projects as P
from core.num import num as _num, pct as _pct, pct_tabla as _pct_tabla   # v731 · la columna, sin «0%» con algo hecho
from core import tabla


def _norm(s) -> str:
    return C._norm(s)


def _creado_por() -> str:
    a = st.session_state.get("auth") or {}
    return str(a.get("usuario", "") or a.get("nombre", ""))


def _agregados(proys, horas, alarmas, costos):
    """(activos, avance_prom, horas, costo, alarmas) de una lista de proyectos."""
    # v673 · la MISMA definición de activa que Home (`projects.es_activa`: planificada o en curso). H4 del ciclo 2:
    # aquí contaban también las de pausa y las canceladas
    activos = [x for x in proys if P.es_activa(x)]
    # ⚠️ v602 · el avance medio SIN las canceladas: una obra cancelada no avanza, y contaba como
    # un 0 % que hundía la media (Penrith, cancelada, a 0 % en producción)
    _cuentan = [x for x in proys if str(x.get("Status", "")) not in ("Cancelled", "Archived")]
    av = (sum(_num(x.get("Progress")) for x in _cuentan) / len(_cuentan)) if _cuentan else 0.0
    hrs = sum(horas.get(str(x.get("ID", "")), 0.0) for x in proys)
    cost = sum(costos.get(str(x.get("ID", "")), 0.0) for x in proys)
    al = sum(int(_num(alarmas.get(str(x.get("ID", "")), 0))) for x in proys)
    return len(activos), av, hrs, cost, al


# Filtro de la lista de clientes (v575): ID interno → rótulo. ⚠️ Sin `t()` aquí: se
# construye al IMPORTAR (quedaría congelado, v445); se traduce al pintar.
_FILTROS_CLI = {"Todos": "All", "ConFicha": "With record", "SinFicha": "No record",
                "ConObras": "With projects"}


def _plural(n, uno, varios) -> str:
    return t(uno, n=n) if n == 1 else t(varios, n=n)


def _ver_archivados():
    st.session_state["cli_ver_arch"] = True


def _ver_todos():
    """v602 · «Show all»: sin búsqueda ni filtro (con los dos recordados, «nada coincide»
    necesita su salida, como v558)."""
    st.session_state["cli_q"] = ""
    st.session_state["cpxseg_clis_filt"] = "Todos"


def _horas(h) -> str:
    """«0 h» y no «0.0» (como las tarjetas de Locations, v565)."""
    return "0 h" if round(h, 1) == 0 else f"{h:,.1f} h"


def _vista_cli(key) -> str:
    """La cifra abierta en la ficha de ESTE cliente (otra ficha nace cerrada)."""
    return st.session_state.get(f"_cls_vista::{key}", "")


def _cifras_cliente(key, n, activos, av, hrs, cost, al, con_coste, con_alertas):
    """El resumen del cliente, ACTIVO (v571: eran `st.metric` que no se podían tocar):
    cada cifra abre debajo el desglose por obra con su filtro u orden (`_desglose_obras`);
    la misma otra vez lo cierra. Las alertas, que eran una línea suelta, son una cifra más."""
    from core import theme as _T
    # ⚠️ Pies CORTOS (el kit los recorta con «…» para que la fila mida igual): medido en
    # producción, a 800 px con el menú cada tarjeta deja 87 px de pie y «linked to this
    # client» (97) salía «linked to this c…». Todos ≤ 80 px con la fuente real.
    _K = [("prj", t("Projects"), str(n), t("of this client")),
          ("act", t("Active"), str(activos), t("planned/ongoing")),     # v673 · H4 (≤ 15 caracteres: verif_v572)
          ("av", t("Avg. progress"), f"{_pct(av)}%", t("of its projects")),      # v730 · B2
          ("hrs", t("Hours"), _horas(hrs), t("clocked on them"))]
    if con_coste:
        _K.append(("cost", t("Total cost"), _T.dinero(cost, 0), t("charged to them")))
    if con_alertas:
        _K.append(("al", t("Open alerts"), str(al), t("on its projects")))
    if al:
        st.markdown("<style>.st-key-cpxkpi_cls_al button{border-left-color:#c0392b!important}"
                    ".st-key-cpxkpi_cls_al button p:nth-child(2):not(:last-child)"
                    "{color:#c0392b!important}</style>", unsafe_allow_html=True)
    _cur = _vista_cli(key)
    # v576 · 2 por fila también en estrecho (a ≤640 px Streamlit apilaba las columnas)
    st.markdown(_T.dos_por_fila("cpx_cls_kpis"), unsafe_allow_html=True)
    _box = st.container(key="cpx_cls_kpis")
    for _i in range(0, len(_K), 2):
        for _col, (_s, _l, _v, _pie) in zip(_box.columns(2), _K[_i:_i + 2]):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_cls_{_s}", width="stretch"):
                st.session_state[f"_cls_vista::{key}"] = "" if _cur == _s else _s
                st.session_state["_cls_bajar"] = _cur != _s
                st.rerun()


def _desglose_obras(key, proys, horas, costos, alarmas, con_coste, con_alertas):
    """Las obras del cliente con lo que suman en el resumen (v571), con el filtro u orden
    de la cifra tocada. Un toque en una obra la abre (en Costs si se vino por el coste)."""
    _v = _vista_cli(key)
    if not _v:
        return
    from core import projects_ui as PU
    filas = [{"id": str(p.get("ID", "")), "nombre": str(p.get("Name", "")),
              "estado": str(p.get("Status", "")), "av": _num(p.get("Progress")),
              "hrs": float(horas.get(str(p.get("ID", "")), 0.0)),
              "cost": float(costos.get(str(p.get("ID", "")), 0.0)),
              "al": int(_num(alarmas.get(str(p.get("ID", "")), 0)))} for p in proys]
    filas.sort(key=lambda f: f["nombre"].lower())
    if _v == "act":
        filas = [f for f in filas if P.es_activa({"Status": f["estado"]})]           # v673 · H4
    elif _v == "av":
        filas.sort(key=lambda f: f["av"])
    elif _v == "hrs":
        filas.sort(key=lambda f: -f["hrs"])
    elif _v == "cost":
        filas.sort(key=lambda f: -f["cost"])
    elif _v == "al":
        filas = sorted([f for f in filas if f["al"]], key=lambda f: -f["al"])
    _tit = {"prj": t("All its projects"), "act": t("Its active projects (planned or in progress)"),
            "av": t("Progress by project, least advanced first"), "hrs": t("Hours by project"),
            "cost": t("Cost by project"), "al": t("Projects with open alerts")}
    with st.container(border=True, key="cpx_cls_desglose"):
        PU._bajar_a("cpx_cls_desglose", "_cls_bajar")
        st.markdown(f"**{_tit.get(_v, '')}**")
        if not filas:
            st.caption(t("No project in this view."))
            return
        st.caption(t("Tap a project to open it."))
        df = pd.DataFrame([{
            "Proyecto": f["nombre"],
            "Estado":   _etq(f["estado"]),
            "Avance":   _pct_tabla(f["av"]),
            "Horas":    round(f["hrs"], 1),
            **({"Costo": round(f["cost"], 2)} if con_coste else {}),
            **({"Alarms": f["al"]} if con_alertas else {}),
        } for f in filas])
        _gk = "_cls_tbl_gen"
        _ev = st.dataframe(
            df, width="stretch", hide_index=True,
            on_select="rerun", selection_mode="single-cell",
            key=edicion.de_filas(f"cls_tbl_{st.session_state.get(_gk, 0)}", [f["id"] for f in filas]),
            column_config=tabla.cfg(None, {
                "Proyecto": st.column_config.TextColumn(t("Project"), pinned=True),
                "Avance": st.column_config.ProgressColumn(t("Progress"), min_value=0,
                                                          max_value=100, format="%d%%"),
                "Horas": st.column_config.NumberColumn(t("Hours"), format="%.1f h"),
                "Costo": st.column_config.NumberColumn(t("Cost"), format="$%,.2f"),
                "Alarms": st.column_config.NumberColumn(t("Open alerts"), format="%d"),
            }))
        PU._tabla_abre_obra(_ev, filas, _gk, "💰 Costos" if _v == "cost" else "📊 Estado")


# ── Vista principal ──────────────────────────────────────────────
def render_contactos(grupo):
    st.markdown(t("## :material/contacts: Contacts"))     # v744 · B3 (Q01): el menú dice «Contacts»
    if not C.is_configured():
        st.info(t(":material/info: Configure Google Sheets to manage clients."))
        return

    # Detalle abierto (clave = nombre normalizado del cliente)
    _open = st.session_state.get("_cli_open")
    if _open:
        _detalle_cliente(grupo, _open)
        return

    # ⚠️ v340: archivar un cliente era un VIAJE SIN VUELTA. `set_activo(cid, False)`
    # lo marca `Activo=NO` y las 5 llamadas a `list_clientes` usaban el default, que
    # los oculta — sin casilla para verlos ni botón para restaurar. Desaparecía y no
    # había forma de recuperarlo desde la app. Es exactamente lo que v149 arregló
    # para los proyectos y a los clientes nunca se les aplicó.
    # ⚠️ v602 · los filtros se RECUERDAN (`persist_state`): al abrir una ficha y volver se
    # perdían la búsqueda y esta casilla (visto en producción: «meridian» → la lista entera)
    _ver_arch = st.checkbox(t(":material/archive: Show archived ones too"),
                            key="cli_ver_arch", persist_state="session",
                            help=t("Archived ones stop being listed, but are not deleted: their projects, hours and invoices stay intact."))
    fichas  = C.list_clientes(grupo, incluir_inactivos=_ver_arch)
    _n_arch = len([f for f in C.list_clientes(grupo, incluir_inactivos=True)
                   if str(f.get("Active", "SI")).upper() in ("NO", "FALSE", "0")])
    if _n_arch and not _ver_arch:
        # v602 · ACTIVO: enseña los archivados (era un texto mudo junto a la casilla que lo hace)
        st.button(":material/inventory_2: " + _plural(_n_arch, "{n} archived client hidden — show it",
                                                       "{n} archived clients hidden — show them"),
                  key="cli_ver_arch_btn", type="tertiary", on_click=_ver_archivados)
    proys   = P.list_projects(grupo=grupo)
    horas   = P.project_hours_bulk(grupo)
    alarmas = alerts.open_counts_all() if alerts.is_configured() else {}
    costos  = ({str(r["id"]): _num(r.get("total")) for r in expenses.group_expenses(grupo)["proyectos"]}
               if expenses.is_configured() else {})

    # ⚠️ v773 · XER-12: el nombre de una obra, por su ID, con TODAS las fichas (también las archivadas): sin ellas, la obra
    # de un cliente renombrado y archivado salía con el nombre viejo, «No record», y «Save record» creaba otro cliente
    fichas_by_id   = {str(f.get("ID", "")): f for f in C.list_clientes(grupo, incluir_inactivos=True)}
    fichas_by_norm = {_norm(f.get("Name")): f for f in fichas}

    # Proyectos agrupados por cliente (ID-primero, respaldo por nombre)
    by_client = {}
    for p in proys:
        k, disp = C.client_key(p, fichas_by_id)
        if not k:
            continue
        _bc = by_client.setdefault(k, {"nombre": disp, "proys": [], "cid": ""})
        _bc["proys"].append(p)
        _bc["cid"] = _bc["cid"] or str((fichas_by_id.get(str(p.get("ClientID", "")).strip()) or {}).get("ID", ""))

    all_keys = set(by_client) | set(fichas_by_norm)
    if not all_keys:
        st.caption(t("No clients yet. Create the first one, or create projects with a client."))
        _nuevo_cliente_form(grupo)
        return

    rows = []
    for k in all_keys:
        f  = fichas_by_norm.get(k, {})
        pr = by_client.get(k, {}).get("proys", [])
        disp = f.get("Name") or by_client.get(k, {}).get("nombre") or "—"
        activos, av, hrs, cost, al = _agregados(pr, horas, alarmas, costos)
        f = f or fichas_by_id.get(by_client.get(k, {}).get("cid", ""), {})       # v773 · la archivada tiene ficha
        rows.append({"key": k, "disp": disp, "ficha": bool(f), "cid": str(f.get("ID", "")),
                     "archivado": str(f.get("Active", "SI")).upper() in ("NO", "FALSE", "0"),
                     "ContactName": f.get("ContactName", ""), "Phone": f.get("Phone", ""),
                     "Email": f.get("Email", ""), "Address": f.get("Address", ""), "total": len(pr), "activos": activos,
                     "av": av, "hrs": hrs, "cost": cost, "al": al})
    rows.sort(key=lambda r: (-r["activos"], -r["total"], r["disp"].lower()))

    # Fila de salud · ⚠️ v575 · ACTIVA (eran `st.metric` que no se podían tocar): cada cifra
    # aplica su filtro a la lista, con el mismo selector recordado que Invoices y Payroll.
    _con_ficha = sum(1 for r in rows if r["ficha"])
    _K = [("tot", t("Clients"), len(rows), t("in the list"), "Todos"),
          ("con", t("With record"), _con_ficha, t("contact details saved"), "ConFicha"),
          ("sin", t("No record"), len(rows) - _con_ficha, t("only from their projects"), "SinFicha"),
          ("prj", t("Projects"), sum(r["total"] for r in rows), t("linked to clients"), "ConObras")]
    from core import theme as _T
    st.markdown(_T.dos_por_fila("cpx_clis_kpis"), unsafe_allow_html=True)   # v576 · 2 por fila en estrecho
    with st.container(key="cpx_clis_kpis"):
        for _col, (_s, _l, _v, _pie, _fl) in zip(st.columns(4), _K):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_clis_{_s}", width="stretch"):
                st.session_state["_clis_filt_pending"] = _fl
                st.session_state["cli_q"] = ""       # v602 · la cifra cuenta la lista ENTERA
                st.session_state["_bajar_cpx_clis_tabla"] = True   # v602 · y baja a ella
                st.rerun()
    _pp = st.session_state.pop("_clis_filt_pending", None)
    if _pp in _FILTROS_CLI:
        st.session_state["cpxseg_clis_filt"] = _pp
    _filt = st.radio(t("Filter"), list(_FILTROS_CLI), format_func=lambda o: t(_FILTROS_CLI[o]),
                     horizontal=True, key="cpxseg_clis_filt", label_visibility="collapsed",
                     persist_state="session")
    if _filt == "ConFicha":
        rows = [r for r in rows if r["ficha"]]
    elif _filt == "SinFicha":
        rows = [r for r in rows if not r["ficha"]]
    elif _filt == "ConObras":
        rows = [r for r in rows if r["total"]]

    # Buscador
    _q = st.text_input(t(":material/search: Search client, contact, phone or email"),
                       key="cli_q", persist_state="session",
                       placeholder=t("type to filter…")).strip()
    if _q:
        # ⚠️ v602 · el teléfono, con o sin espacios: «0290001003» no encontraba «02 9000 1003»
        _qd = C.solo_digitos(_q)
        # v743 · sin acentos ni mayúsculas (A7: «alamo» no encontraba «Álamo»), la regla de `busqueda`
        rows = [r for r in rows if busqueda.contiene(_q, r["disp"], r["ContactName"], r["Phone"], r["Email"])
                or (len(_qd) >= 3 and _qd in C.solo_digitos(r["Phone"]))]

    from core import projects_ui as _PU
    with st.container(key="cpx_clis_tabla"):           # v602 · destino de las cifras
        _PU._bajar_a("cpx_clis_tabla", "_bajar_cpx_clis_tabla", bloque="start")
        _sel = None
        if not rows:
            st.info(t(":material/search_off: No client matches the search or the filter."))
            st.button(t(":material/filter_alt_off: Show all"), key="cli_ver_todos", on_click=_ver_todos)
        else:
            st.caption(t("Tap a client to see its record, summary and projects.") + " "
                       + _plural(len(rows), "({n} client)", "({n} clients)"))
            _sel = _tabla_clientes(rows)
            # v745 · D3 (Q08 de Codex): en una caja estrecha (el móvil), tarjetas con Call · Email · Map
            _selt = _tarjetas_clientes(rows)
            if _sel is None:
                _sel = _selt
    if _sel is not None:
        st.session_state["_cli_open"] = rows[_sel]["cid"] or rows[_sel]["key"]
        st.rerun()

    _nuevo_cliente_form(grupo)


def _tabla_clientes(rows):
    """La tabla de la lista; devuelve el índice de la fila tocada (o None).

    ⚠️ v602 · lo que importa de un cliente PRIMERO (activas, obras, avance): a 1024 px y en el
    móvil solo se veían Client · Record · Contact · Phone y sus obras quedaban fuera, a la
    derecha (trampa 22: no achicar, PRIORIZAR). «Record» al final, con «Archived» si lo está.
    """
    _hay_costo = expenses.is_configured()
    df = pd.DataFrame([{
        "Cliente":   r["disp"],
        "Active":   r["activos"],
        "Projects": r["total"],
        "Avance":    _pct_tabla(r["av"]),
        "Contacto":  r["ContactName"] or "—",
        "Phone":  r["Phone"] or "—",
        "Email":     r["Email"] or "—",
        "Horas":     round(r["hrs"], 1),
        **({"Costo": round(r["cost"], 2)} if _hay_costo else {}),
        "Alarms":   str(r["al"]) if r["al"] else "",
        "Ficha":     (t("Archived") if r.get("archivado") else t("Yes")) if r["ficha"] else "—",
    } for r in rows])
    # ⚠️ Las claves tienen que ser las de la FILA ("Avance"/"Costo"), no la etiqueta.
    # v468 las renombro aqui y no arriba, asi que las dos quedaban HUERFANAS: la barra
    # de progreso no se aplicaba y —peor— la columna de dinero perdia su `$%,d`, o sea
    # que v468 reintrodujo ahi el fallo de v399 (el importe sin separador de miles).
    _colcfg = {"Avance": st.column_config.ProgressColumn(
        t("Progress"), min_value=0, max_value=100, format="%d%%"),
        # v602 · con su unidad, como en la ficha (salía «0» y «20.9»); y «Open alerts», el
        # nombre que esa columna tiene en la ficha y en el resto de la app (decía «Alarms»)
        "Horas": st.column_config.NumberColumn(t("Hours"), format="%.1f h"),
        "Alarms": st.column_config.TextColumn(t("Open alerts")),
        "Ficha": st.column_config.TextColumn(t("Record"))}
    if _hay_costo:
        # v571 · con céntimos, como el resto de tablas de dinero (Expenses, Invoices): salía
        # en dólares enteros (`round(…, 0)` + `$%,d`).
        _colcfg["Costo"] = st.column_config.NumberColumn(t("Cost"), format="$%,.2f")
    # ⚠️ v575 · un toque en cualquier celda abre la ficha (era la casilla), y la clave lleva
    # GENERACIÓN: soltar el estado del widget (`pop`) no llega al navegador (trampa 31).
    _colcfg["Cliente"] = st.column_config.TextColumn(t("Client"), pinned=True)
    _gen = st.session_state.get("_cli_tbl_gen", 0)
    with st.container(key="cpx_clis_wide"):           # v745 · D3: oculta en una caja estrecha (las tarjetas)
        _ev = st.dataframe(
            df, width="stretch", hide_index=True,
            on_select="rerun", selection_mode="single-cell",
            key=edicion.de_filas(f"cli_tbl_{_gen}", [f"{r['ficha']}|{r['disp']}" for r in rows]),
            column_config=tabla.cfg(None, _colcfg),
        )
    _s = getattr(_ev, "selection", None)
    _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    if _sr and 0 <= _sr[0] < len(rows):
        st.session_state["_cli_tbl_gen"] = _gen + 1
        return _sr[0]
    return None


# ── Detalle de un cliente ────────────────────────────────────────
def _detalle_cliente(grupo, key):
    if st.button(t(":material/arrow_back: Back to clients"), key="cli_back"):
        st.session_state.pop("_cli_open", None)
        st.rerun()

    # ⚠️ v602 · por su ID (o por el nombre, lo que llega de Invoices), ARCHIVADAS incluidas: una
    # archivada salía «no record yet», sin «Restore», y no había forma de recuperarla
    f = C.ficha_de(grupo, key)
    cid = str(f.get("ID", ""))
    nkey = _norm(f.get("Name")) if f else key
    proys = [p for p in P.list_projects(grupo=grupo) if C.es_del_cliente(p, cid, nkey)]
    disp = f.get("Name") or (proys[0].get("Client") if proys else key)

    st.markdown(f"## :material/apartment: {disp}")
    _acciones_ficha(f)          # v745 · D3 (y B4): Call · Email · Map bajo el nombre (estaban bajo el formulario)
    if not f:
        st.info(t(":material/info: This client **has no record yet** — it comes from its projects. Fill in the contact below and save to create the record (and be able to link projects)."))

    izq, der = st.columns([3, 2])

    # Ficha de contacto (crea si no existe, edita si existe)
    with izq:
        st.markdown(t("#### :material/contact_page: Contact record"))
        # v602 · Enter NO envía (mandaba la ficha a medias, como el alta)
        with st.form(f"cli_form_{key}", enter_to_submit=False):
            # v690 · el NOMBRE se corrige aquí (ciclo 5, H2: no se podía); sin ficha aún, se crea con el de sus obras
            _nom_f = (st.text_input(t("Client name *"), value=f.get("Name", ""),
                                    help=t("Corrects it on the record, its projects and its draft quotes. Quotes "
                                           "already sent and invoices keep the name they were issued with."))
                      if cid else disp)
            _con = st.text_input(t("Contact person"), value=f.get("ContactName", ""))
            cc = st.columns(2)
            _tel  = cc[0].text_input(t("Phone"), value=f.get("Phone", ""))
            _mail = cc[1].text_input(t("Email"), value=f.get("Email", ""))
            _dir  = st.text_input(t("Address"), value=f.get("Address", ""))
            _notas = st.text_area(t("Notes"), value=f.get("Notes", ""), height=110)
            _save = st.form_submit_button(t(":material/save: Save record"), type="primary")
        if _save:
            campos = {"ContactName": _con, "Phone": _tel, "Email": _mail,
                      "Address": _dir, "Notes": _notas}
            _ren = None
            if cid:
                _cambia_nom = " ".join(str(_nom_f or "").split()) != str(f.get("Name", "") or "")
                # ⚠️ v767 · Codex AK08/AKL03: el nombre se mira ANTES de guardar nada. Con uno vacío o repetido se
                # guardaban el contacto y las notas y solo se decía el error del nombre.
                _pn = C.problema_nombre(cid, _nom_f, grupo) if _cambia_nom else ""
                if _pn:
                    ok, msg = False, _pn
                else:
                    ok, msg = C.update_cliente(cid, campos)
                # v690 · H2: el nombre, DESPUÉS de lo demás (si el resto no se puede guardar, tampoco se renombra)
                if ok and _cambia_nom:
                    ok, msg = C.renombrar(cid, _nom_f, grupo)
                    _ren = msg if ok else None
            else:
                ok, msg = C.create_cliente(grupo, disp, _con, _tel, _mail, _dir,
                                           _notas, creado_por=_creado_por())
            if ok:
                flash.exito(_ren or t("Record saved."))
                if cid:
                    st.session_state["_cli_open"] = cid       # v690 · por su ID: abierta por el nombre viejo se perdía
                st.rerun()
            else:
                st.error(msg)

    # Resumen
    with der:
        st.markdown(t("#### :material/insights: Summary"))
        horas   = P.project_hours_bulk(grupo)
        _con_al = alerts.is_configured()
        alarmas = alerts.open_counts_all() if _con_al else {}
        _con_gx = expenses.is_configured()
        costos  = ({str(r["id"]): _num(r.get("total")) for r in expenses.group_expenses(grupo)["proyectos"]}
                   if _con_gx else {})
        activos, av, hrs, cost, al = _agregados(proys, horas, alarmas, costos)
        _cifras_cliente(key, len(proys), activos, av, hrs, cost, al, _con_gx, _con_al)
        if cid:
            # v340: archivar y RESTAURAR. Antes solo se podía archivar y el cliente
            # desaparecía sin vuelta atrás.
            _ficha = C.get_cliente(cid)
            _archivado = str(_ficha.get("Active", "SI")).upper() in ("NO", "FALSE", "0")
            if _archivado:
                # v690 · H18: decía «it does not show in the list» y un cliente con obras SÍ sale (por ellas)
                st.warning(t(":material/archive: This record is **archived**: it is hidden from the list and from new "
                             "quotes and invoices. A client with projects still shows in the list through them, marked "
                             "«Archived»."))
                if st.button(t(":material/restore: Restore this record"),
                             key=f"cli_rest_{cid}", type="primary"):
                    ok, msg = C.set_activo(cid, True)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()
            else:
                with st.expander(t(":material/archive: Archive client"), key=f"exp_cli_arch_{cid}"):
                    # ⚠️ v690 · ciclo 5, H18: archivaba al primer clic con una obra en curso y una cotización
                    # esperando respuesta, y su texto («It stops being listed») era falso para un cliente con obras
                    st.caption(t("Its record is hidden from the list and from new quotes and invoices. A client with "
                                 "projects still shows in the list through them, marked «Archived». Its projects, quotes "
                                 "and invoices are untouched. To see it again, tick «Show archived ones too»."))
                    _ab = C.abierto(grupo, cid, proys)
                    if _ab:
                        st.warning(t(":material/warning: This client still has: {x}.", x=" · ".join(_ab)))
                    _conf = (st.checkbox(t("I confirm I want to archive this client"), key=f"cli_arch_conf_{cid}")
                             if _ab else True)
                    if st.button(t("Archive this record"), key=f"cli_arch_{cid}", disabled=not _conf):
                        ok, msg = C.set_activo(cid, False)
                        if ok:
                            flash.exito(msg)          # v602 · avisa (volvía a la lista sin decir nada)
                            st.session_state.pop("_cli_open", None)
                            st.rerun()
                        st.error(msg)

    # v571 · lo que abre una cifra del resumen, a TODO el ancho (la columna es estrecha)
    _desglose_obras(key, proys, horas, costos, alarmas, _con_gx, _con_al)

    # Proyectos del cliente (ancho completo, clickeables)
    st.markdown(t("#### :material/folder: Projects for this client"))
    if not proys:
        st.caption(t("No linked projects yet."))
    else:
        cols = st.columns(2)
        for i, p in enumerate(sorted(proys, key=lambda x: str(x.get("Name", "")).lower())):
            pid = str(p.get("ID", ""))
            # v571 · el estado es un DATO de la hoja: se muestra con `etiqueta` (salía crudo)
            # v731 · el % por `_pct`: con `int()` 0,5 salía «0%» (lo vio la red de v731, no la de v730: era `int()`)
            _lbl = f"**{p.get('Name', '')}** · {_etq(p.get('Status', ''))} · {_pct(p.get('Progress'))}%"
            if cols[i % 2].button(_lbl, key=f"cli_prj_{pid}", width="stretch"):
                st.session_state["_prjsel_pending"] = pid
                st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")
                st.rerun()

    # Vincular más proyectos (necesita ficha con ID)
    if cid:
        otros = [p for p in P.list_projects(grupo=grupo) if not C.es_del_cliente(p, cid, nkey)]
        if otros:
            with st.expander(t(":material/link: Link other projects to this client"), key=f"exp_cli_link_{cid}"):
                st.caption(t("Useful if the project has different text in «Client» or was left unlinked."))
                _opts = {f"{p.get('Name', '')} ({p.get('ID', '')})": str(p.get("ID", ""))
                         for p in otros}
                _sel = st.multiselect(t("Projects to link"), list(_opts.keys()),
                                      key=f"cli_link_{cid}")
                if st.button(t(":material/link: Link selected"), key=f"cli_linkbtn_{cid}"):
                    if _sel:
                        # ⚠️ v742 · se cuentan los que de verdad quedaron enlazados (decía «2 projects linked» siempre)
                        _hechos, _fallos = 0, []
                        for _lbl in _sel:
                            _okl, _ml = P.update_project(_opts[_lbl], {"ClientID": cid, "Client": disp})
                            if _okl:
                                _hechos += 1
                            else:
                                _fallos.append(f"{_opts[_lbl]} ({_ml})")
                        if _hechos:
                            flash.exito(_plural(_hechos, "{n} project linked.", "{n} projects linked."))
                        if _fallos:
                            flash.error(t("Not linked: {l}. Try again.", l="; ".join(_fallos)))
                        st.rerun()
                    else:
                        st.warning(t("Choose at least one project."))

    # ── v690 · ciclo 5, H17: sus COTIZACIONES (la ficha enseñaba obras y facturas, nada de la 0008) ──
    if cid:
        _cotizaciones_del_cliente(grupo, f, cid)

    # ── Estado de cuenta: facturas del cliente (v259) ──
    from core import invoices as INV
    if cid and INV.is_configured():
        # ⚠️ v570 · las cifras, el filtro y la tabla son los de Invoices (`invoices_ui`):
        # esta era una COPIA que se quedó atrás — fecha ISO, «Nº» sin traducir, casillas,
        # dólares truncados (`%,d`), sin vencimiento ni saldo, y cifras que no se tocaban.
        from core import invoices_ui as IU
        st.markdown(t("#### :material/receipt: Invoicing"))
        _facs = INV.list_facturas(grupo, cid)
        IU.cifras_cobro(_facs, "clf")
        if _facs:
            _fr = IU.filtrar(_facs, "clf", f"cpxseg_clf_filt_{cid}")
            if not _fr:
                st.caption(t("No invoices in this filter."))
            else:
                _fsel = IU.tabla_facturas(_fr, f"cli_facs_{cid}", con_cliente=False)
                if _fsel:
                    IU.abrir(_fsel.get("ID", ""))
                    st.session_state["_admin_nav_pending"] = ("finanzas", "🧾 Facturas")
                    st.rerun()
        else:
            st.caption(t("No invoices yet."))
        # ⚠️ v765 · A9, AK20/AK22: un archivado no está entre los clientes del alta (solo las fichas activas) y el
        # selector caía al primero: la factura salía con OTRO cliente. Como «New quote for this client» (v690).
        if str(f.get("Active", "SI")).upper() in ("NO", "FALSE", "0"):
            st.caption(t(":material/archive: Archived: restore this client to invoice them."))
        elif st.button(t(":material/add_circle: New invoice for this client"), key=f"cli_newfac_{cid}"):
            st.session_state["_fac_nueva"] = True
            st.session_state.pop("_fac_cli_falta", None)
            st.session_state["fac_cli"] = disp   # preselecciona el cliente en el form de factura
            st.session_state["_admin_nav_pending"] = ("finanzas", "🧾 Facturas")
            st.rerun()


def _cotizaciones_del_cliente(grupo, f, cid):
    """Un botón por TRATO (número de cotización), con la versión que habla por él (v690, H17) y cuántas versiones
    tiene; lleva a esa cotización. Y «New quote for this client», con el cliente ya elegido (si no está archivado)."""
    from core import quotes as Q
    from core import quotes_ui as QU
    from core import theme as _T
    st.markdown(t("#### :material/request_quote: Quotes"))
    try:
        _qs = Q.list_cotizaciones(grupo, cliente_id=cid)
    except Exception as e:
        st.caption(t("The quotes could not be read: {e}", e=e))
        return
    if not _qs:
        st.caption(t("No quotes for this client yet."))
    else:
        _vis = Q.vistas(_qs)
        _tratos = sorted(Q._por_trato(_qs).values(), key=lambda vs: str(Q.representante(vs).get("Number", "")),
                         reverse=True)
        cols = st.columns(2)
        for i, _vs in enumerate(_tratos):
            rep = Q.representante(_vs)
            _rid = str(rep.get("ID", ""))
            _lbl = (f"**{t('No.')} {QU._num_txt(rep)}** · {QU._est_txt(_vis.get(_rid, Q.estado_de(rep)))} · "
                    f"{_T.dinero(rep.get('Total'), 0)}"
                    + (" · " + t("{n} versions", n=len(_vs)) if len(_vs) > 1 else ""))
            if cols[i % 2].button(_lbl, key=f"cli_cot_{_rid}", width="stretch"):
                QU.abrir(_rid)
                st.session_state["_admin_nav_pending"] = ("finanzas", "📄 Cotizaciones")
                st.rerun()
    if str(f.get("Active", "SI")).upper() not in ("NO", "FALSE", "0"):
        if st.button(t(":material/add_circle: New quote for this client"), key=f"cli_newcot_{cid}"):
            st.session_state.pop("_cot_open", None)
            # ⚠️ v773 · XER-06: de cero de verdad. Soltaba el cliente y la nota y dejaba las líneas y el PLANO del alta a
            # medias de otro cliente: la obra de este nacía con las paradas y las cotas del primero.
            QU._limpiar_nueva()
            st.session_state["_cot_nueva"] = True
            st.session_state["cot_new_cli"] = str(f.get("Name", ""))   # el alta la elige por su nombre (único)
            st.session_state["_admin_nav_pending"] = ("finanzas", "📄 Cotizaciones")
            st.rerun()


# ── Contactar: Call · Email · Map (v745 · D3) ─────────────────────
# La caja de la LISTA (no la pantalla: con el menú abierto, el contenido mide 650 px a 1024 y 394 a 768). Por debajo,
# tarjetas; por encima, la tabla de siempre (v602). Lo de la maqueta (C:\CopeX\diseno\contactos), aprobado el 13/12.
_TARJETAS_PX = 640
_MAX_TARJETAS = 15
_ALTO_TOQUE = 36          # lo que se toca, ≥ 36 px (IDENTIDAD_VISUAL § 8)
_ALTO_ACCION = 40         # Call · Email · Map: con el dedo, en la obra
_ENVOLTURA = '[data-testid="stLayoutWrapper"]'    # v746 · lo que envuelve un bloque con clave (Streamlit 1.67)


def _css_contactos() -> str:
    from core import theme as _T
    return (
        "<style>"
        ".st-key-cpx_clis_tabla{container-type:inline-size;container-name:clis}"
        f"@container clis (max-width:{_TARJETAS_PX}px){{.st-key-cpx_clis_wide{{display:none!important}}}}"
        f"@container clis (min-width:{_TARJETAS_PX + 1}px){{.st-key-cpx_clis_cards{{display:none!important}}}}"
        # v746 · lo visto al medir v745: la vista oculta dejaba su ENVOLTURA (`stLayoutWrapper`) y el bloque del
        # `<style>`, cada uno con el hueco del bloque (~10 px): dos huecos vacíos bajo la tabla o sobre las tarjetas.
        # Se ocultan los dos (un `<style>` dentro de algo oculto sigue aplicando).
        f"@container clis (max-width:{_TARJETAS_PX}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_wide)"
        "{display:none!important}}"
        f"@container clis (min-width:{_TARJETAS_PX + 1}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_cards)"
        "{display:none!important}}"
        '.st-key-cpx_clis_tabla > [data-testid="stElementContainer"]:has(style){display:none!important}'
        ".st-key-cpx_clis_cards{gap:10px!important}"
        '[class*="st-key-cli_card_"][data-testid="stVerticalBlock"]{gap:4px!important;padding:12px 14px!important}'
        # v746 · el markdown de Streamlit lleva −16 px abajo (por el margen del último párrafo): sin párrafos, las
        # píldoras se salían 3 px por debajo de la tarjeta (medido a 768 y a 375)
        '[class*="st-key-cli_card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"]'
        "{margin-bottom:0!important}"
        '[class*="st-key-cli_card_open_"] button,[class*="st-key-cli_card_open_"] button > div'
        "{justify-content:flex-start!important;text-align:left!important;width:100%;padding:0!important;"
        f"min-height:{_ALTO_TOQUE}px!important}}"
        f'[class*="st-key-cli_card_open_"] button p{{font-size:{_T.FS_LG}px!important;font-weight:700!important;'
        f"color:{_T.AZUL_OSC}!important;text-align:left!important}}"
        f".cpx-card-l{{font-size:{_T.FS_BASE}px;color:{_T.TXT};margin:2px 0 0}}"
        f".cpx-card-s{{font-size:{_T.FS_MD}px;color:{_T.GRIS_TXT};margin:2px 0 0}}"
        ".cpx-acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}"
        f".cpx-act{{display:inline-flex;align-items:center;gap:6px;min-height:{_ALTO_ACCION}px;padding:0 14px;"
        f"border:1px solid {_T.BORDE};border-radius:999px;background:#fff;color:{_T.AZUL_OSC}!important;"
        f"text-decoration:none!important;font-weight:600;font-size:{_T.FS_BASE}px;line-height:1}}"
        f".cpx-act.prim{{background:{_T.AZUL};border-color:{_T.AZUL};color:#fff!important}}"
        ".cpx-acts-ficha{margin:-4px 0 14px}"
        "</style>")


def _num_tel(tel) -> str:
    """El número para `tel:`: sus dígitos, con el «+» delante si lo llevaba («02 9000 1001» → «0290001001»)."""
    tel = str(tel or "").strip()
    d = C.solo_digitos(tel)
    return (("+" if tel.startswith("+") else "") + d) if d else ""


def acciones_html(tel="", mail="", direccion="", clase="") -> str:
    """v745 · D3 · Call · Email · Map de un toque, en HTML, cada una solo si hay dato ('' si ninguna). Llamar, en azul
    lleno: es lo que más se hace desde el móvil.

    ⚠️ En HTML porque el markdown de Streamlit no deja pasar `tel:` (v602). Y el texto de cada enlace es una PALABRA
    («Email»), nunca la dirección: un `<a>` cuyo texto es un email lo vuelve a enlazar el markdown y deja un enlace
    VACÍO delante (v603)."""
    import html as _h
    from core import theme as _T
    _i = f"{_T.FS_XL}px"
    a = []
    _n = _num_tel(tel)
    if _n:
        a.append(f'<a class="cpx-act prim" href="tel:{_n}">{_T.icono("call", size=_i)} {_h.escape(t("Call"))}</a>')
    _m = str(mail or "").strip()
    if _m and C.email_valido(_m):
        a.append(f'<a class="cpx-act" href="{_h.escape("mailto:" + _m, quote=True)}">{_T.icono("mail", size=_i)} '
                 f'{_h.escape(t("Email"))}</a>')
    _u = maps.maps_url(direccion)
    if _u:
        a.append(f'<a class="cpx-act" href="{_h.escape(_u, quote=True)}" target="_blank">{_T.icono("map", size=_i)} '
                 f'{_h.escape(t("Map"))}</a>')
    if not a:
        return ""
    return f'<div class="cpx-acts {clase}">' + "".join(a) + "</div>"


def _acciones_ficha(f):
    """v745 · D3 (y B4) · Call · Email · Map bajo el nombre de la ficha, a cualquier ancho: estaban DEBAJO del
    formulario, a ~820 px del nombre en el móvil."""
    _a = acciones_html((f or {}).get("Phone"), (f or {}).get("Email"), (f or {}).get("Address"), "cpx-acts-ficha")
    if _a:
        st.markdown(_css_contactos() + _a, unsafe_allow_html=True)


def _tarjetas_clientes(rows):
    """v745 · D3 (Q08 de Codex) · La lista en TARJETAS cuando la caja es estrecha (el móvil): a 390 px la tabla dejaba el
    contacto, el teléfono y el correo fuera, a la derecha, y para llamar había que abrir la ficha. Cada tarjeta: el
    nombre (abre la ficha), la persona de contacto, cómo van sus obras y Call · Email · Map. Se pintan las dos vistas
    y el CSS enseña una por el ancho de la CAJA (`@container`). Devuelve el índice de la fila tocada (o None)."""
    import html as _h
    from core import theme as _T
    st.markdown(_css_contactos(), unsafe_allow_html=True)
    sel = None
    _todas = st.session_state.get("_cli_cards_all")
    with st.container(key="cpx_clis_cards"):
        for i, r in enumerate(rows if _todas else rows[:_MAX_TARJETAS]):
            with st.container(border=True, key=f"cli_card_{i}"):
                if st.button(maps.literal_md(r["disp"]) + "  ›", key=f"cli_card_open_{i}", type="tertiary",
                             width="stretch"):
                    sel = i
                _con = str(r.get("ContactName") or "").strip()
                if _con:
                    _l1 = f'{_T.icono("person", _T.GRIS_TXT, f"{_T.FS_LG}px")} {_h.escape(_con)}'
                else:
                    _l1 = (f'<span style="color:{_T.GRIS_SUAVE}">'
                           + _h.escape(t("No contact person saved") if r["ficha"]
                                       else t("No record yet: it comes from its projects")) + "</span>")
                _s = [_T.chip(t("{n} active", n=r["activos"]), _T.VERDE) if r["activos"]
                      else _T.chip(t("No active projects"), _T.GRIS_SUAVE)]
                _d = []
                if r["total"]:
                    _d = [_h.escape(_plural(r["total"], "{n} project", "{n} projects")),
                          _h.escape(t("{p}% done", p=_pct(r["av"])))]
                _x = ""
                if r["al"]:
                    _x += " " + _T.chip(_plural(r["al"], "{n} open alert", "{n} open alerts"), _T.ROJO)
                if r.get("archivado"):
                    _x += " " + _T.chip(t("Archived"), _T.GRIS_SUAVE)
                st.markdown(f'<div class="cpx-card-l">{_l1}</div>'
                            f'<div class="cpx-card-s">{_s[0]} {" · ".join(_d)}{_x}</div>'
                            + acciones_html(r.get("Phone"), r.get("Email"), r.get("Address")),
                            unsafe_allow_html=True)
        if not _todas and len(rows) > _MAX_TARJETAS:
            if st.button(t("Show all ({n})", n=len(rows)), key="cli_cards_all"):
                st.session_state["_cli_cards_all"] = True
                st.rerun()
    return sel


# ── Alta de cliente ──────────────────────────────────────────────
def _nuevo_cliente_form(grupo):
    # ⚠️ v602 · por GENERACIÓN y SIN enviar con Enter: un Enter en el nombre creaba el cliente
    # a medias (visto en producción: «Client created.» solo con el nombre), y el formulario se
    # quedaba con lo tecleado — un 2º envío respondía «already exists». Como Inventory (v599).
    _g = st.session_state.get("_cli_new_gen", 0)
    with st.expander(t(":material/add_circle: New client"), key="exp_cli_new"):
        with st.form(f"cli_nuevo_{_g}", enter_to_submit=False):
            _nom = st.text_input(t("Client name *"), key=f"cli_new_nom_{_g}")
            cc = st.columns(2)
            _con = cc[0].text_input(t("Contact person"), key=f"cli_new_con_{_g}")
            _tel = cc[1].text_input(t("Phone"), key=f"cli_new_tel_{_g}")
            cc2 = st.columns(2)
            _mail = cc2[0].text_input(t("Email"), key=f"cli_new_mail_{_g}")
            _dir  = cc2[1].text_input(t("Address"), key=f"cli_new_dir_{_g}")
            _notas = st.text_area(t("Notes"), height=80, key=f"cli_new_notas_{_g}")
            _crear = st.form_submit_button(t(":material/add: Create client"), type="primary")
        if _crear:
            ok, msg = C.create_cliente(grupo, _nom, _con, _tel, _mail, _dir, _notas,
                                       creado_por=_creado_por())
            if ok:
                st.session_state["_cli_new_gen"] = _g + 1
                flash.exito(t("Client created."))
                st.session_state["_cli_open"] = msg          # v602 · por su ID
                st.rerun()
            else:
                # v782 · B17 (AK16 de Codex): si el que ya existe está archivado, se dice y se ofrece recuperarlo
                st.session_state["_cli_new_arch"] = (C.archivado_igual(grupo, _nom), str(_nom))
                if not st.session_state["_cli_new_arch"][0]:
                    st.error(msg)
        _ar, _ar_nom = st.session_state.get("_cli_new_arch") or ("", "")
        if _ar:
            st.warning(t("«{x}» already exists, archived. Restore it instead of creating another.", x=maps.literal_md(_ar_nom)))
            if st.button(t(":material/restore: Restore this record"), key="cli_new_restaurar"):
                ok, msg = C.set_activo(_ar, True)
                st.session_state.pop("_cli_new_arch", None)
                if ok:
                    st.session_state["_cli_new_gen"] = _g + 1
                    st.session_state["_cli_open"] = _ar
                (flash.exito if ok else flash.error)(msg)
                st.rerun()
