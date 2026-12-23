"""
Piezas de UI compartidas.

⚠️ `st.selectbox` **siempre devuelve su primer elemento**: no existe el estado
"todavía no he elegido". Eso convertía en trampa a dos tipos de desplegable:

- los que **borran** (grupo, actividad, manual, agrupación): venían con un
  destino ya elegido y el botón de eliminar justo al lado, sin confirmación;
- los que **escriben en un proyecto** (fichaje, pre-start, recibos, guardar un
  cálculo): un descuido mandaba horas o costos al elevador equivocado, en
  silencio.

`elegir()` antepone una opción neutra para que "no he elegido" sea un estado
real. NO se usa en los desplegables de CONFIGURACIÓN (Marca, Tipo, Categoría,
Rol…), donde el valor por defecto sí ayuda y no dispara ninguna acción.
"""
import functools

import streamlit as st

from core.i18n import t

# ⚠️ NO se envuelve en `t()`: es una CONSTANTE de módulo, evaluada al importar, y el
# idioma se resuelve por sesión. `elegir()` la traduce al pintarla.
SIN_SELECCION = "— choose an option —"


def elegir(label: str, opciones, key: str, vacio: str = None, **kw):
    """Selectbox con opción neutra al principio. Devuelve la elección o None.

    `opciones` puede ser una lista o un dict {etiqueta: valor}; con dict se
    devuelve el VALOR, no la etiqueta.
    """
    vacio = vacio or SIN_SELECCION
    es_dict = isinstance(opciones, dict)
    etiquetas = list(opciones.keys()) if es_dict else list(opciones)
    sel = st.selectbox(label, [vacio] + etiquetas, key=key, **kw)
    if not sel or sel == vacio:
        return None
    return opciones[sel] if es_dict else sel


def cifras_del_total(filtrado) -> None:
    """v782 · B20 (AT15, BA12 de Codex): con la lista filtrada, las cifras de arriba siguen siendo las de todo. Se dice."""
    if filtrado:
        st.caption(t("The figures above count everything; only the list is filtered."))


def confirmar_borrado(key: str, texto: str = "I confirm I want to delete it") -> bool:
    """Casilla de confirmación para acciones irreversibles.

    El desplegable neutro evita apuntar al destino equivocado, pero no el clic
    accidental: esto es lo segundo. Mismo criterio que ya usaba "Eliminar
    proyecto", que sí avisaba.
    """
    return st.checkbox(texto, key=key, value=False)

def etiquetas_al_dia(clave: str, opciones, etiqueta) -> None:
    """v749 · Llamar JUSTO ANTES de un `st.selectbox(…, format_func=etiqueta, key=clave)` cuya ETIQUETA cambia con los
    datos sin cambiar la opción: un recuento («All (18)»), el número de una credencial, «Lift 2 of 3».

    ⚠️ Streamlit 1.67 (medido en una mini-app, y en Files de producción): con la clave fija, la caja CERRADA conserva la
    etiqueta de antes tras la pasada que la cambia («All (18)» con 19 archivos), y en el clic SIGUIENTE el navegador no
    encuentra esa etiqueta entre las nuevas y vuelve a la PRIMERA opción: el filtro, la credencial o el ascensor elegido
    se pierde sin avisar. Cuando cambian las etiquetas se ASIGNA el valor que ya tenía (el navegador solo recibe un valor
    asignado, trampa 31) y la caja se pinta con la nueva. Si la opción elegida ya no está, Streamlit vuelve a la primera
    y la pinta bien, asignada o no (medido)."""
    ss = st.session_state
    firma = "\x1f".join(str(etiqueta(o)) for o in opciones)
    marca = f"_etq_{clave}"
    if ss.get(marca) != firma:
        if clave in ss:
            ss[clave] = ss[clave]
        ss[marca] = firma


def opciones_con_actual(opciones, actual):
    """(opciones, indice) para un desplegable que EDITA un valor ya guardado (v487).

    ⚠️ El patron `L.index(v) if v in L else 0` SOBRESCRIBE EN SILENCIO: si el valor
    guardado no esta entre las opciones —una categoria que se borro, un rol mal
    tecleado en la hoja, un color que no es de la paleta— el desplegable muestra la
    PRIMERA opcion y al pulsar «Guardar» esa primera opcion se escribe encima del dato
    de verdad, sin que nadie lo haya elegido. En Usuarios era peor: un usuario sin rol
    salia con **owner** preseleccionado.

    Aqui el valor actual se ANTEPONE a las opciones y queda seleccionado, asi que
    guardar sin tocar ese campo conserva lo que habia. Un valor vacio no se antepone:
    no hay dato que proteger y la primera opcion es un defecto legitimo.
    """
    ops = list(opciones)
    act = "" if actual is None else str(actual)
    if act in ops:
        return ops, ops.index(act)
    if act.strip():
        return [act] + ops, 0
    return ops, 0


def fecha_opcional(label: str, valor, key: str, **kw):
    """Un `date_input` OPCIONAL que trae una fecha ya guardada y se puede VACIAR (v600).

    ⚠️ Streamlit 1.64 solo deja borrar un `date_input` creado con `value=None` (sale el ⊗):
    creado con la fecha guardada, el usuario vacía el campo con el teclado, lo VE vacío, y lo
    que se envía es la fecha de antes (medido en una mini-app: «dd/mm/yyyy» en pantalla y
    `2026-10-01` enviado; en producción, la revisión de un activo no se podía quitar).
    → Se crea con `value=None` y la fecha se PRECARGA por la clave antes de pintarlo (trampa
    31: vaciar es asignar). ⚠️ La clave debe llevar LO GUARDADO (`f"…_{valor}"`): con una
    clave fija, la precarga no se repetiría al cambiar el dato (la trampa de v599).
    """
    if key not in st.session_state:
        st.session_state[key] = valor or None
    kw.pop("format", None)                      # v584: en la app, TODA fecha va en DD/MM/YYYY
    # ⚠️ v667 · sin icono en la etiqueta de una fecha: Streamlit lo mete en el aria-label de cada
    # segmento y el lector de pantalla lo lee como texto (ciclo 1, H3)
    import re as _re
    label = _re.sub(r":material/[a-z0-9_]+:\s*", "", str(label or "")).strip()
    return st.date_input(label, value=None, key=key, format="DD/MM/YYYY", **kw)


# ── v751 · #31 del tracker: los selectores de lado y de sí/no se leían «R/L» y «N/Y» ─────────────────────────────
# El VALOR guardado no cambia (R/L/N/Y: lo usan el cálculo, los guardados y el informe); solo cómo se LEE.
def lado(v) -> str:
    """«R» → Right, «L» → Left (para `format_func` de un `st.radio`)."""
    from core.i18n import t
    return {"R": t("Right"), "L": t("Left")}.get(str(v), str(v))


def si_no(v) -> str:
    """«N» → No, «Y» → Yes (para `format_func` de un `st.radio`)."""
    from core.i18n import t
    return {"N": t("No"), "Y": t("Yes")}.get(str(v), str(v))


# ── v768 · D3: una hoja OCUPADA no enseña una traza ───────────────────────────────────────────────────────────────
# Un cambio de UNA fila espera el cerrojo de su hoja (`hojas.cerrojo`) como mucho `hojas.CERROJO_S` (30 s); si otra
# escritura no la suelta, `hojas.HojaOcupada` y no se escribe a ciegas. Muchas funciones toman el cerrojo FUERA de su
# `try`, y entonces la excepción subía hasta Streamlit, que pinta una traza roja. Esta red va en las ENTRADAS de
# pantalla (el contenido de cada sección, el fichaje del menú lateral, los diálogos, el asistente, la entrada y la
# salida): ahí se dice que se reintente en un minuto, donde se cortó, y el resto de la pasada sigue. Solo
# `HojaOcupada`: cualquier otro error sube como siempre. `functools.wraps` conserva el `__qualname__`, que es lo que
# identifica a un diálogo (un fragmento) entre pasadas.
def avisa_si_ocupada(fn):
    """Decorador: si `fn` choca con una hoja ocupada (`hojas.HojaOcupada`), un aviso en vez de la traza; devuelve None."""
    @functools.wraps(fn)
    def envuelta(*a, **k):
        from core import hojas
        try:
            return fn(*a, **k)
        except hojas.HojaOcupada as e:
            st.warning(str(e))
            return None
    return envuelta
