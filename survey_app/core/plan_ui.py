"""
Selector de proyecto para las herramientas, según el rol.

De aquí sale el plano con el que trabaja cada herramienta, sin volver a subir
el PDF:

- **admin / propietario**: elige el proyecto dentro de la herramienta (trabaja
  sobre varias obras desde el escritorio).
- **campo**: el proyecto sale del **clock-in**, que ya lo pide
  desde v67. Cero fricción: ficha y las herramientas ya saben dónde está.

Devuelve `(proyecto|None, datos_del_plano)` para que la herramienta prellene
sus campos y sepa a dónde guardar.
"""
import streamlit as st

from core.i18n import t

from core import ascensores as _ASC
from core import projects as P
from core import estado_vivo
from core import plan_data
from core import timeclock


# v535 · Aviso de `selector_proyecto` a `aplicar`: la obra acaba de cambiar.
_FORZAR = "_pl_forzar"
# La opción «sin proyecto» del selector del admin (v542: el Survey la ASIGNA al duplicar y
# al guardarse en un proyecto, para que el siguiente se elija a propósito).
SIN_PROYECTO = "— no project (load the drawing by hand) —"


def obra_del_fichaje(abierta: dict, proys: list):
    """v625 · La obra de un fichaje abierto, entre `proys`: por su ID (el nombre PUEDE
    repetirse). Un fichaje sin ID va por el nombre, y solo si ese nombre es de UNA obra.

    ⚠️ Iba por el nombre y se quedaba con la primera que casara: con dos obras «Torre Norte —
    Lift 1», fichado en PRJ-2, la herramienta usaba el plano de PRJ-1 (demostrado) y lo
    guardaba allí."""
    pid = str((abierta or {}).get("proyecto_id", "")).strip()
    if pid:
        return next((p for p in proys if str(p.get("ID", "")).strip() == pid), None)
    nombre = str((abierta or {}).get("proyecto", "")).strip().casefold()
    if not nombre:
        return None
    casan = [p for p in proys if str(p.get("Name", "")).strip().casefold() == nombre]
    return casan[0] if len(casan) == 1 else None


def _proyecto_fichado(auth: dict):
    """Proyecto del clock-in abierto del usuario de campo."""
    try:
        ses = timeclock.open_sessions(auth.get("nombre", ""), auth.get("grupo", ""),
                                      auth.get("usuario", ""))
    except Exception:
        return None
    abierta = ses.get(timeclock.TIPO_PROYECTO) or ses.get(timeclock.TIPO_GENERAL)
    if not abierta:
        return None
    # Resolucion del proyecto del clock-in: si esta archivado, que se encuentre
    # igual en vez de dejar la herramienta sin datos del plano y sin explicacion.
    return obra_del_fichaje(abierta, P.list_projects(grupo=auth.get("grupo", "") or None,
                                                     incluir_archivados=True))


def selector_proyecto(key: str, ayuda: str = "", usa=None) -> tuple:
    """(proyecto, datos_del_plano). Ambos pueden ser None/{}.

    ⚠️ v752 · `usa`: lo que ESTA herramienta usa del plano (como en `aplicar`: «params.BKS», «hkp»…). La cabecera
    solo dice que falta lo de esa lista: Rails y Buffers decían «The drawing did not give: TKSW, BKF1…», cotas que no
    usan (visto al medir v751). `None` = todo lo que falte.

    ⚠️ v534 · Aquí se sabe con qué OBRA se pinta la herramienta, y por eso aquí se decide si
    lo que quedó tecleado sigue valiendo: si la herramienta VUELVE a pintarse y la obra es
    otra, sus entradas se olvidan (`estado_vivo.al_pintar`) para que el plano de la obra
    nueva las rellene. Va antes de que la herramienta cree sus widgets — las cinco llaman a
    esta función lo primero.
    """
    prj, datos = _selector_proyecto(key, ayuda, usa)
    # v535 · Si lo que tenía la herramienta era de OTRA obra, el plano de esta tiene que
    # MANDAR en el `aplicar` que viene justo después (si no, solo rellena lo vacío y se
    # quedaría el dato de la obra anterior). Se escribe SIEMPRE, para que un aviso viejo
    # no lo herede otra herramienta.
    st.session_state[_FORZAR] = bool(estado_vivo.al_pintar(key, (prj or {}).get("ID", "")))
    return prj, datos


def _obra_delante(rol, auth, opciones) -> str:
    """v782 · B8 (V01 de Codex): la opción de la obra que se tenía delante: la abierta en Projects (oficina) o la del tablero de hoy
    (campo). "" si ninguna está entre las que ofrece la herramienta."""
    if rol == "field":
        try:
            from core import roster
            ids = [str(a.get("proyecto_id") or "") for a in roster.asignaciones_dia(auth.get("grupo", ""), auth.get("usuario", ""))
                   if not a.get("es_estado")]
        except Exception:
            ids = []
    else:
        ids = [str(st.session_state.get("_admin_open_proj") or "")]
    return next((o for i in ids if i for o in opciones if o.endswith(f"({i})")), "")


def _selector_proyecto(key: str, ayuda: str = "", usa=None) -> tuple:
    if not P.is_configured():
        return None, {}
    auth = st.session_state.get("auth", {}) or {}
    rol = auth.get("rol", "")

    # ── Campo: manda el fichaje; sin fichar, sus obras ──
    # ⚠️ v625 · Sin fichar no se le cerraba nada, pero la herramienta salía sin obra y sin plano
    # («Clock in first»): quien mide en una visita, sin jornada abierta, tecleaba el plano a
    # mano. Con UNA obra asignada se usa sola; con varias elige entre las SUYAS.
    if rol == "field":
        prj = _proyecto_fichado(auth)
        if prj:
            datos = plan_data.del_proyecto(str(prj.get("ID", "")))
            _cabecera(prj, datos, fichado=True, usa=usa)
            return prj, datos
        suyas = [p for p in P.list_projects_for_field(auth.get("usuario", ""),
                                                      grupo=auth.get("grupo", "") or None)
                 if es_de_herramientas(p)]
        if not suyas:
            st.info(t(":material/info: You have no open installation assigned, so there is no "
                      "drawing to start from. Enter the data by hand, or clock in at "
                      ":material/schedule: Time clock."))
            return None, {}
        if len(suyas) == 1:
            prj = suyas[0]
        else:
            idmap = {f"{p.get('Name')} ({p.get('ID')})": p for p in suyas}
            opciones = [SIN_PROYECTO] + list(idmap)
            if f"pl_prj_{key}" not in st.session_state:
                st.session_state[f"pl_prj_{key}"] = _obra_delante(rol, auth, opciones) or SIN_PROYECTO
            prj = idmap.get(st.selectbox(t("Project"), opciones, key=f"pl_prj_{key}",
                                         help=ayuda or t("Your open installation projects. The tool "
                                                         "uses the drawing data stored on the "
                                                         "project.")))
            if prj is None:
                return None, {}
        datos = plan_data.del_proyecto(str(prj.get("ID", "")))
        _cabecera(prj, datos, fichado=False, usa=usa)
        return prj, datos

    # ── Admin y propietario: eligen el proyecto aquí ──
    proys = (P.list_projects() if rol == "owner"
             else P.list_projects(grupo=auth.get("grupo", "")))
    if not proys:
        return None, {}
    idmap = {f"{p.get('Name')} ({p.get('ID')})": p for p in proys}
    # ⚠️ v589 · solo las obras donde estas herramientas tienen sentido (un hueco que medir):
    # el selector ofrecía Deliveries, una reparación, una cancelada y un desmontaje ya
    # completado. La que ya estuviera elegida se queda, aunque hoy no entre.
    _ya = st.session_state.get(f"pl_prj_{key}")
    opciones = [SIN_PROYECTO] + [k for k, p in idmap.items() if es_de_herramientas(p) or k == _ya]
    if _ya is None:
        st.session_state[f"pl_prj_{key}"] = _obra_delante(rol, auth, opciones) or SIN_PROYECTO
    sel = st.selectbox(t("Project"), opciones, key=f"pl_prj_{key}",
                       help=ayuda or t("Installation projects still open. The tool uses the drawing "
                                       "data stored on the project."))
    if sel == opciones[0]:
        return None, {}
    prj = idmap[sel]
    from core import tenant
    tenant.quedarse_en(prj.get("Group"))          # v769 · ACC-05: el propietario, en el libro de esa empresa
    datos = plan_data.del_proyecto(str(prj.get("ID", "")))
    _cabecera(prj, datos, fichado=False, usa=usa)
    return prj, datos


def es_de_herramientas(prj: dict) -> bool:
    """v589 · ¿Tiene sentido medir esta obra con las herramientas técnicas (survey, plomada,
    rieles, buffers, belting)? Una instalación —sola o tras un desmontaje— que no esté
    terminada ni cancelada. Sin tipo (obras viejas) sí: no se sabe, y esconderla sería peor."""
    from core import valores
    tipo = valores.canon(str((prj or {}).get("Type", "") or ""))
    if tipo and tipo not in (P.TIPO_INSTALACION, P.TIPO_RIPOUT_INST):
        return False
    return str((prj or {}).get("Status", "")) not in ("Completed", "Cancelled")


def falta_del_plano(datos: dict, claves) -> list:
    """v751 · #38 del tracker: lo que una herramienta necesita del plano y el plano de la obra NO trae.
    `claves` como en `aplicar`: «params.BKS» (una cota) o «hkp» (un dato suelto). Devuelve sus siglas («BKS», «HKP»)."""
    d = datos or {}
    p = d.get("params") or {}
    falta = []
    for c in claves:
        v = p.get(c.split(".", 1)[1]) if c.startswith("params.") else d.get(c)
        if v in (None, ""):
            falta.append(c.split(".")[-1].upper())
    return falta


def usa_survey() -> tuple:
    """v752 · Lo que usa del plano el Survey: sus cotas, las paradas y el riel (para la cabecera,
    `selector_proyecto(usa=)`). Perezoso: el extractor trae pypdf."""
    from extractors.schindler import PARAMS
    return tuple(f"params.{p}" for p in PARAMS) + ("ns", "rail")


def faltan_para(datos: dict, usa=None) -> list:
    """v752 · Lo que falta del plano (`datos["faltan"]`, con su texto: «RAIL (code … is not in the rail catalogue)»)
    que ESTA herramienta usa. `usa` como en `aplicar`; `None` = todo."""
    f = list((datos or {}).get("faltan") or [])
    if usa is None:
        return f
    siglas = {str(c).split(".")[-1].upper().replace("_ALTURA", "") for c in usa}
    return [x for x in f if str(x).split(" ")[0].upper() in siglas]


def etiqueta_otro_plano(prj: dict, datos: dict, claves):
    """v751 · #38 del tracker: el título del desplegable «subir un plano» de Plumb, Rails, Buffers y Belting, o
    `None` si NO hace falta (la obra tiene plano y trae todo lo que esta herramienta usa: «Does the project have no
    drawing?» salía aunque lo tuviera). Sin obra o sin plano, el de siempre; con un plano del que no se leyó nada,
    pide uno legible; con uno a medias, dice qué le falta."""
    if not prj or not datos:
        return t("Does the project have no drawing? Upload it here")
    if plan_data.calidad(datos) == "nada":
        return t("Upload a readable drawing here")
    falta = falta_del_plano(datos, claves)
    if not falta:
        return None
    return t("The project's drawing does not give {x}: upload another drawing here", x=", ".join(falta))


def lado_de_pdf(pdf) -> dict:
    """v751 · D1: el lado del contrapeso de un PDF subido A MANO, con la forma del plano de la obra
    ({'cw_lado', 'cw_lados'}), para `lado_contrapeso`. Lee del texto ya leído (`page_texts` lo guarda): no tarda."""
    try:
        from extractors.schindler import extract_counterweight_side
        r = extract_counterweight_side(pdf)
        return {"cw_lado": r.get("lado"), "cw_lados": list(r.get("lados") or [])}
    except Exception:
        return {"cw_lado": None, "cw_lados": []}


def riel_de_pdf(pdf) -> tuple:
    """v755 · (lo visto al medir v754) el riel de un PDF subido A MANO: (código, altura del diente del catálogo).
    (código, None) si el catálogo no lo tiene; (None, None) si el plano no lo trae. La regla del Survey (v84)."""
    try:
        from extractors.schindler import extract_car_guide_rail
        from core import rails
        code = extract_car_guide_rail(pdf)
        if not code:
            return (None, None)
        info = rails.get_rail(code) if rails.is_configured() else None
        alt = float((info or {}).get("altura") or 0)
        return (code, alt if alt > 0 else None)
    except Exception:
        return (None, None)


def lado_contrapeso(col, plano: dict, clave: str):
    """v751 · D1 del tracker: bajo «Omega side», si salió del plano (el lado del contrapeso); y si el plano trae los dos
    lados (un DUPLEX: una página por ascensor), que se elija para este. Lo comparten el Survey y Plumb."""
    p = plano or {}
    if p.get("cw_lado") in ("R", "L") and st.session_state.get(clave) == p["cw_lado"]:
        col.caption(t(":material/description: From the drawing (counterweight side)"))
    elif len(p.get("cw_lados") or []) > 1:
        col.caption(t(":material/info: The drawing has the counterweight on the left for one lift and on the right "
                      "for another: set it for this lift."))


TOPE_ASCENSORES = 12        # el máximo de los controles «How many lifts» de Plumb, Rails y Belting


def ascensores(prj: dict, plano: dict, clave_n: str, reabierto=False) -> list:
    """v753 · #36/#40 del tracker: los ascensores que nombra el plano en «LIFT NUMBER (S)» (`extract_lift_numbers`:
    ['Lift 2'], o ['Lift 1B.1', 'Lift 1B.2'] en un DUPLEX), o [] si no los nombra (un plano leído antes de v753 no
    los trae). Pone su número en el control `clave_n` («How many lifts…») UNA vez por obra, como el lado del
    contrapeso (v751): después manda lo que se teclee, y un cálculo reabierto trae el suyo. Lo comparten Plumb,
    Rails y Belting; cada uno rotula sus filas con `nombre_ascensor`."""
    nombres = []
    for x in ((plano or {}).get("lifts") or []):
        x = str(x).strip()
        if x and x not in nombres:
            nombres.append(x)
    nombres = nombres[:TOPE_ASCENSORES]
    pid = str((prj or {}).get("ID", ""))
    marca = f"_{clave_n}_lifts_obra"
    if prj and nombres and st.session_state.get(marca) != pid:
        if not reabierto:
            st.session_state[clave_n] = len(nombres)
        st.session_state[marca] = pid
    return nombres


def ascensores_pdf(pdf, clave_n: str, nombres_obra=(), reabierto=False) -> list:
    """v754 · lo visto al medir v753: un plano SUBIDO A MANO en Plumb, Rails o Belting no nombraba los ascensores
    (solo el de la obra), aunque el lado del contrapeso sí se toma así desde v751. Con los nombres de la obra
    (`nombres_obra`) mandan ellos; si no, los de ese PDF (`extract_lift_numbers`, leído UNA vez por archivo), y su
    número va al control `clave_n` una vez por archivo, como `ascensores`. Sin PDF, los de la obra."""
    if nombres_obra or pdf is None:
        return list(nombres_obra or [])
    try:
        from core import plan_store
        ident = plan_store.huella(pdf)          # v761 · A2: por el CONTENIDO (era nombre:tamaño)
    except Exception:
        return []
    leidos = st.session_state.get("_lifts_pdf_leidos") or {}
    if ident not in leidos:
        nombres = []
        try:
            from extractors.schindler import extract_lift_numbers
            pdf.seek(0)
            for x in extract_lift_numbers(pdf) or []:
                x = str(x).strip()
                if x and x not in nombres:
                    nombres.append(x)
        except Exception:
            nombres = []
        finally:
            try:
                pdf.seek(0)        # la herramienta lo vuelve a leer para sus cotas
            except Exception:
                pass
        leidos = {ident: nombres[:TOPE_ASCENSORES]}         # solo el último: el plano de la sesión es uno
        st.session_state["_lifts_pdf_leidos"] = leidos
    nombres = list(leidos.get(ident) or [])
    marca = f"_{clave_n}_lifts_pdf"
    if nombres and st.session_state.get(marca) != ident:
        if not reabierto:
            st.session_state[clave_n] = len(nombres)
        st.session_state[marca] = ident
    return nombres


def nombre_ascensor(nombres, i: int, tr=t) -> str:
    """El rótulo del ascensor `i` (desde 0): el que da el plano, o «Lift i+1» (`tr` = `t` en pantalla, `d` en un
    documento). El nombre del plano es un DATO: no se traduce."""
    return _ASC.rotulo(nombres, i, tr)


def por_nombre(prefijo, claves, nombres_antes, nombres, vacios, confirma) -> None:
    """v771 · HER-01: lo tecleado en controles SUELTOS por ascensor (`belt_hgpr_0`, `belt_hgpr_1`…) pasa al sitio de su
    ascensor cuando el plano los nombra en otro orden. `claves` = los prefijos y `vacios` su valor sin medir. Va ANTES de
    pintarlos. `confirma` = la marca que pide confirmar si no casa ningún nombre."""
    if not nombres_antes or list(nombres_antes) == list(nombres):
        return
    ss, pide = st.session_state, False
    for p, v0 in zip(claves, vacios):
        antes = [ss.get(f"{prefijo}{p}{i}", v0) for i in range(len(nombres_antes))]
        nuevos, c = _ASC.por_ascensor(nombres_antes, antes, nombres, v0)
        pide = pide or c
        for i, v in enumerate(nuevos):
            ss[f"{prefijo}{p}{i}"] = v
    ss[confirma] = pide


def sin_confirmar(marca, clave_boton) -> bool:
    """v771 · Los ascensores cambiaron y nada de lo medido se pudo emparejar por el nombre: se dice, con su botón, y hasta que
    la persona confirme quien llama no calcula (v761 en Plumb, con su propio texto)."""
    if not st.session_state.get(marca):
        return False
    st.warning(t(":material/warning: The lifts changed and what was measured on each one could not be matched by name: it is "
                 "kept in the same place. Check that each value is on its lift, then confirm."))
    if st.button(t(":material/check: The values are on the right lifts"), key=clave_boton):
        st.session_state[marca] = False
        st.rerun()
    return True


def fila_ascensor(nombres, i: int, tr=t):
    """La celda «Lift» de una tabla de resultados: el NÚMERO (1, 2…), como siempre, si el plano no nombra los
    ascensores; con nombres, el texto de TODOS (`nombre_ascensor`, «Lift N» para los que no nombra): una columna con
    números y textos mezclados no la pinta Arrow."""
    return nombre_ascensor(nombres, i, tr) if nombres else i + 1


def pie_ascensores(col, nombres, n: int):
    """Bajo «How many lifts…»: de dónde salen los nombres; y si se teclea otro número, que los demás son «Lift N»."""
    if not nombres:
        return
    from core.maps import literal_md         # texto del PDF: tal cual, sin que un * o un _ lo deformen (v625)
    x = " · ".join(literal_md(n) for n in nombres)
    if n == len(nombres):
        col.caption(t(":material/description: From the drawing (LIFT NUMBER (S)): {x}", x=x))
    elif n > len(nombres):
        col.caption(t(":material/description: From the drawing (LIFT NUMBER (S)): {x} — the others are numbered.",
                      x=x))
    else:
        col.caption(t(":material/info: The drawing names {k} lifts: {x}.", k=len(nombres), x=x))


def _boton_archivos(prj: dict):
    """El botón «Open the project's Files» (solo el administrador: el campo no sube planos a la obra)."""
    rol = (st.session_state.get("auth") or {}).get("rol", "")
    if rol == "administrator" and st.button(t(":material/attach_file: Open the project's Files"),
                                            key=f"pl_ir_archivos_{prj.get('ID')}", type="tertiary"):
        st.session_state["_prjsel_pending"] = str(prj.get("ID", ""))
        st.session_state["_prj_sec_pending"] = "📎 Archivos"
        st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")
        st.rerun()


def _cabecera(prj: dict, datos: dict, fichado: bool, usa=None):
    # v625 · El nombre lo teclea la oficina: tal cual, sin que un * o un _ lo deformen. Y la
    # frase entera por `t()` (el literal concatenado es la forma que las redes no ven).
    from core.maps import literal_md
    _n = literal_md(prj.get("Name"))
    rol = (st.session_state.get("auth") or {}).get("rol", "")
    if datos and plan_data.calidad(datos) == "nada":
        # ⚠️ v751 · #35 del tracker: decía «PRJ · 0/17 parameters» y una lista larga de lo que faltaba. La regla de
        # v710 (`plan_data.calidad`) es la misma que al subirlo: no se leyó NADA, y eso se dice con el camino.
        if fichado:
            st.caption(t(":material/schedule: Clocked in at **{x}**", x=_n))
        if rol == "field":
            st.warning(t("Nothing could be read from **{n}**'s drawing (it may be a scan). Ask the office to "
                         "upload a readable PDF in the project's Files, or upload one below.", n=_n))
            return
        st.warning(t("Nothing could be read from **{n}**'s drawing (it may be a scan): upload a readable PDF in "
                     "the project's :material/attach_file: Files — or upload one below.", n=_n))
        _boton_archivos(prj)
        return
    if datos:
        st.caption(t(":material/schedule: Clocked in at **{x}** · {y}", x=_n,
                     y=plan_data.resumen(datos)) if fichado else
                   t(":material/description: **{x}** · {y}", x=_n, y=plan_data.resumen(datos)))
        _faltan = faltan_para(datos, usa)                # v752 · solo lo que usa ESTA herramienta
        if _faltan:
            # v753 · con UNA cota, «enter it» (Buffers: «… HGP — enter them by hand», visto al medir v752)
            st.caption((t(":orange[:material/warning:] The drawing did not give: {x} — enter "
                          "them by hand.") if len(_faltan) > 1 else
                        t(":orange[:material/warning:] The drawing did not give: {x} — enter it by hand."))
                       .replace("{x}", ", ".join(_faltan[:8])
                                + ("…" if len(_faltan) > 8 else "")))
        _us = None if usa is None else {str(c).split(".")[-1] for c in usa}
        avisar_dudas(datos, _us)                         # v775
    else:
        # ⚠️ v589 · mandaba a «My company → open the project → Files», un menú que ya no
        # existe. El plano se carga en la obra → Files; el administrador, con un botón.
        if rol == "field":
            st.warning(t("**{n}** has no drawing data loaded. Ask the office to load it on the "
                         "project, or upload the PDF below.", n=_n))
            return
        st.warning(t("**{n}** has no drawing data loaded. Load it once in the project's "
                     ":material/attach_file: Files and every tool will use it — or upload the PDF "
                     "below.", n=_n))
        _boton_archivos(prj)


_PUSO = "_plano_puso"        # v776 · {campo: (obra, valor)} de lo que puso el plano de la obra


def plano_a_mano(clave: str, prj) -> bool:
    """¿Esta herramienta está usando un PDF subido a mano para ESTA obra? (`clave` guarda su huella; `marcar_a_mano`, la obra.)

    ⚠️ v775 · SUR-04: con la obra elegida, se subía la rev. B, lo que B no traía se ponía a 0 a propósito (v761)… y en la pasada
    siguiente `aplicar` lo rellenaba con el plano VIEJO de la obra, con la pantalla diciendo «Fill in by hand: BT»."""
    return bool(st.session_state.get(clave)) and st.session_state.get(clave + "_obra") == str((prj or {}).get("ID", ""))


def marcar_a_mano(clave: str, prj) -> None:
    st.session_state[clave + "_obra"] = str((prj or {}).get("ID", ""))


def avisar_dudas(datos: dict, usa=None) -> None:
    """Lo que hay que mirar de lo leído (`plan_data.dudas`), en la herramienta que lo usa (v775)."""
    _d = plan_data.dudas(datos, usa)
    if _d:
        st.warning(t(":material/warning: Check this from the drawing before using it:") + "".join("\n\n- " + x for x in _d))


def cual_ascensor(datos: dict, clave: str, destino: dict) -> None:
    """Un plano con dos ascensores que NO son iguales: cuál es el de este cálculo (v775 · SUR-13). Pone sus cotas en los campos
    (`destino` = {sigla: clave del control}); va ANTES de crearlos. Si la oficina ya lo dijo en la obra, no se pregunta."""
    cs = (datos or {}).get("cabinas") or []
    if not cs or (datos or {}).get("cabina") is not None:
        return
    # la clave lleva los ascensores: con otro plano, la elección no se hereda (v771)
    from core import edicion
    k = edicion.clave(clave, str(cs))
    i = st.radio(t(":material/swap_horiz: Which lift of the drawing is this one?"), list(range(len(cs))), index=None,
                 format_func=lambda j: plan_data.nombre_cabina(cs[j], j, len(cs)), key=k)
    if i is not None and st.session_state.get(k + "_puesto") != i:
        st.session_state[k + "_puesto"] = i
        for s, v in cs[i].items():
            if s in destino:
                st.session_state[destino[s]] = float(v)


def aplicar(datos: dict, mapa: dict, neutros: dict = None, a_mano=None, prj=None) -> int:
    """Vuelca valores del plano en session_state. `mapa` = {clave_plano: clave_widget}.

    Solo escribe si el widget está vacío/en cero, para no pisar algo que el
    usuario ya ajustó a mano. Devuelve cuántos aplicó.

    ⚠️ v535 · Salvo justo después de un cambio de OBRA (lo avisa `selector_proyecto`):
    entonces lo que hay es de la obra anterior y el plano de esta lo pisa — solo en lo que
    el plano trae; lo que no trae se queda como está.

    `neutros` = {clave_widget: valor} que cuenta como VACÍO: el nº de paradas del Survey
    nace en 2 («mínimo neutro; el NS real sale del plano») y el 2 no es cero, así que el
    NS del plano no se aplicaba nunca — solo funcionaba por accidente cuando Streamlit
    había borrado el campo al salir de la herramienta, que v534 dejó de hacer.
    """
    forzar = bool(st.session_state.pop(_FORZAR, False))
    _pid = str((prj or (a_mano[1] if a_mano else None) or {}).get("ID", ""))
    _puso, _cambiados = st.session_state.setdefault(_PUSO, {}), []
    if a_mano and not forzar and plano_a_mano(*a_mano):        # v775 · SUR-04: manda el PDF subido para esta obra
        return 0
    n = 0
    for origen, destino in (mapa or {}).items():
        val = (datos or {}).get(origen)
        if origen.startswith("params."):
            val = ((datos or {}).get("params") or {}).get(origen.split(".", 1)[1])
        if val in (None, ""):
            continue
        actual = st.session_state.get(destino)
        try:
            vacio = actual in (None, "", 0, 0.0) or float(actual) == 0.0
        except Exception:
            vacio = not actual
        if destino in (neutros or {}) and actual == (neutros or {})[destino]:
            vacio = True
        # ⚠️ v776 · HER-03: el plano de la obra CAMBIÓ y este campo seguía siendo el del anterior: se actualiza (y se dice). Lo
        # tecleado o reabierto (no lo puso el plano) se queda; `procedencia` dice que no es el del plano.
        _era = _puso.get(destino)
        _otro = bool(_pid) and _era is not None and _era[0] == _pid and _igual(actual, _era[1]) and not _igual(val, _era[1])
        if _otro:
            _cambiados.append((destino, _era[1], val))
        if vacio or forzar or _otro:
            try:
                # Un entero se queda entero (el nº de paradas): con `forzar` se escribe
                # también donde ya había un valor, y ese valor dice el tipo del widget.
                st.session_state[destino] = (int(round(float(val))) if isinstance(actual, int)
                                             and not isinstance(actual, bool) else float(val))
            except (TypeError, ValueError):
                st.session_state[destino] = val
            if _pid:
                _puso[destino] = (_pid, val)
            n += 1
    if _cambiados:
        from core.num import cota
        st.info(t(":material/update: The project's drawing now says something else: {l}. The fields were updated.",
                  l=" · ".join("%s %s → %s" % (_sigla(k), cota(a), cota(b)) for k, a, b in _cambiados)))
    return n


def _igual(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) < 0.005
    except (TypeError, ValueError):
        return str(a) == str(b)


def _sigla(destino: str) -> str:
    """«rc_lfkk» → «LFKK» (el nombre de la cota en su campo)."""
    return "HGP −" if destino == "belt_hgptol" else destino.rsplit("_", 1)[-1].upper()


def olvidar_puesto(herramienta) -> None:
    """Lo que hay en ESA herramienta ya no lo puso el plano (se reabrió un cálculo guardado): un plano nuevo no lo pisa (HER-03)."""
    puso = st.session_state.get(_PUSO) or {}
    for k in [k for k in puso if estado_vivo.de_herramienta(herramienta, k)]:
        del puso[k]


def procedencia(datos: dict, mapa: dict, prj, clave: str, a_mano: str = "", medidos: bool = False) -> None:
    """El rótulo de dónde salen los campos, MIRÁNDOLOS (v776 · HER-03): verde solo si valen lo que dice el plano de la obra; si no,
    cuál no y cuánto dice el plano, con un botón para ponerlo. Va después de `aplicar` y ANTES de crear los campos. `medidos` = la
    herramienta lleva además cotas que se miden en obra (Survey y plomada): se recuerda.

    ⚠️ Era un texto fijo que solo miraba si el plano TRAE el dato: con LFKK 1200 (del plano viejo, o de un cálculo reabierto) y el
    plano en 1150 decía en verde «LFKK and LFGK come from the project's drawing data»: 50 mm en cada riel."""
    if not datos or (a_mano and plano_a_mano(a_mano, prj)):
        return
    from core.num import cota
    bien, mal = [], []
    for origen, destino in mapa.items():
        val = (((datos.get("params") or {}).get(origen.split(".", 1)[1])) if origen.startswith("params.") else datos.get(origen))
        if val in (None, "", 0, 0.0):
            continue
        (bien if _igual(st.session_state.get(destino), val) else mal).append((destino, st.session_state.get(destino), val))
    if bien and not mal:
        st.caption(t(":green[:material/check_circle:] From the project's drawing: {l}.", l=", ".join(_sigla(k) for k, _a, _v in bien))
                   + (" " + t("Check them and fill in the ones measured on site.") if medidos else ""))
    elif mal:
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.warning(t(":material/difference: Not the drawing's value: {l}.",
                     l=" · ".join(t("**{k}** {a} (the drawing says {b})", k=_sigla(k), a=cota(a or 0), b=cota(v)) for k, a, v in mal)))
        if c2.button(t("Use the drawing's"), key=f"usa_plano_{clave}", width="stretch"):
            for k, _a, v in mal:
                st.session_state[k] = float(v)                        # aún no hay ningún campo pintado en esta pasada
                st.session_state.setdefault(_PUSO, {})[k] = (str((prj or {}).get("ID", "")), v)
            st.rerun()
