# -*- coding: utf-8 -*-
"""Cada control es de LO SUYO, no de su puesto en la lista (v771, auditoría del 22/12/2026). Módulo HOJA.

Streamlit 1.67 reconoce un control con clave SOLO por la clave: conserva lo que la persona puso aunque cambien los datos, las
opciones o el valor por defecto. Con la clave hecha de una POSICIÓN («fila 2», «caso 0», «celda 5») eso se vuelve en contra:
la lista cambia y lo tecleado, o el propio clic, cae en lo que ahora ocupa ese puesto. La auditoría lo encontró en doce
sitios: resolver una alarma con la nota de otra, cobrar la factura de otro cliente, borrar el lunes al planificar el sábado.

Cuatro piezas, una por forma del fallo:
- `clave(*trozos)`: el nombre de un control o de una lista de casos, por su ID.
- `de_filas(base, ids)`: la clave de una tabla que se TOCA (`on_select`): con otras filas nace sin selección.
- `tabla(df, clave, ids, …)`: un `st.data_editor` de filas fijas. Se edita sobre lo que había cuando NACIÓ, y al guardar
  salen solo las celdas que la persona cambió, por su ID (`cambios()`).
- `seguir(clave, ahora, mezclar)`: un control suelto con clave (cuadrilla, cliente…): sin tocarlo sigue a lo guardado;
  tocado, lo suyo se aplica SOBRE lo de ahora.
"""
import hashlib
import json
import math
import re

import streamlit as st

_TABLA, _BASE = "_edt_", "_edb_"


def huella(*que) -> str:
    return hashlib.md5(json.dumps(que, default=str, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:8]


def clave(*trozos) -> str:
    """Los trozos como parte de una clave. Lo que no vale en una clase CSS se cambia por su huella, para que dos IDs distintos
    no queden iguales («ana b» y «ana-b»)."""
    x = "_".join(str(t) for t in trozos)
    limpio = re.sub(r"[^A-Za-z0-9_-]", "-", x)
    return limpio if limpio == x else f"{limpio}-{huella(x)[:4]}"


def de_filas(base, ids) -> str:
    """La clave de una tabla que se toca. La selección es un NÚMERO de fila: con otras filas (un filtro, una obra nueva) la 2
    es otra, y las acciones de debajo pasaban a ella."""
    return f"{base}_{huella([str(i) for i in ids])}"


# ── Tablas editables ─────────────────────────────────────────────
def _nada(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or type(v).__name__ in ("NAType", "NaTType")


def _igual(a, b) -> bool:
    if _nada(a) or _nada(b):
        return _nada(a) and _nada(b)
    return bool(a == b)


class Editada:
    """Lo que devuelve `tabla`: `ed` (la tabla como la ve la persona), `base` (como nació), `ids` y si lo guardado ha
    cambiado por otro lado mientras se editaba (`otro`)."""

    def __init__(self, clave_, ed, base, ids, otro):
        self.clave, self.ed, self.base, self.ids, self.otro = clave_, ed, base, ids, otro

    def cambios(self) -> dict:
        """`{id: {columna: valor}}` de las celdas que la persona cambió. Una celda vaciada llega como `None`."""
        return {id_: c for id_, _antes, c in self.por_fila() if c}

    def por_fila(self) -> list:
        """`[(id, fila como nació, {columna: valor cambiado})]`, todas y en su orden."""
        out = []
        for i, id_ in enumerate(self.ids):
            antes, c = self.base.iloc[i], {}
            for col in self.base.columns:
                b = self.ed.iloc[i][col]
                if not _igual(antes[col], b):
                    c[col] = None if _nada(b) else (b.item() if hasattr(b, "item") else b)
            out.append((id_, antes, c))
        return out

    def soltar(self) -> None:
        soltar(self.clave)


def _con_ediciones(k) -> bool:
    v = st.session_state.get(k)
    try:
        return bool(v.get("edited_rows"))
    except AttributeError:
        return False


def clave_tabla(clave_) -> str:
    return f"{clave_}_{(st.session_state.get(_TABLA + clave_) or {}).get('gen', 0)}"


def tabla(df, clave_, ids, **kw) -> Editada:
    """`st.data_editor(df, …)` de filas FIJAS cuyas ediciones son de las filas que la persona VIO.

    Streamlit guarda lo tecleado como «fila 0, columna Peso → 3» y lo vuelve a poner encima de los datos de AHORA mientras no
    cambien las columnas ni el número de filas: también después de guardar, y también si otra persona los cambió o los ordenó.
    Aquí la tabla se queda con las filas con que nació mientras haya algo tecleado; sin nada tecleado, sigue a lo guardado. Tras
    guardar, `soltar()`: otra clave, porque borrar su estado no llega al navegador (trampa 31)."""
    ids = [str(i) for i in ids]
    firma = huella(list(map(str, df.columns)), df.astype(str).values.tolist(), ids)
    e = st.session_state.get(_TABLA + clave_) or {"gen": 0}
    k = f"{clave_}_{e['gen']}"
    otro = "firma" in e and e["firma"] != firma
    if "firma" not in e or (otro and not _con_ediciones(k)):
        e = {"gen": e["gen"], "firma": firma, "base": df.copy(), "ids": ids}
        otro = False
    st.session_state[_TABLA + clave_] = e
    kw.setdefault("num_rows", "fixed")
    ed = st.data_editor(e["base"], key=k, **kw)
    if otro:
        from core.i18n import t
        st.caption(t(":material/sync_problem: Someone changed this table while you were typing. What you typed is kept, and "
                     "only that is saved."))
    return Editada(clave_, ed, e["base"], e["ids"], otro)


def soltar(clave_) -> None:
    """La tabla nace otra vez, con lo guardado y sin nada tecleado."""
    st.session_state[_TABLA + clave_] = {"gen": int((st.session_state.get(_TABLA + clave_) or {}).get("gen", 0)) + 1}


# ── Controles sueltos ────────────────────────────────────────────
def mezclar_lista(antes, suyo, ahora) -> list:
    """Lo que la persona añadió y quitó respecto a lo que VIO (`antes`), aplicado sobre lo de `ahora`."""
    a, s = [str(x) for x in antes or []], [str(x) for x in suyo or []]
    out = [str(x) for x in ahora or [] if str(x) in s or str(x) not in a]
    return out + [x for x in s if x not in a and x not in out]


def seguir(clave_, ahora, mezclar=None, opciones=None):
    """Justo ANTES de pintar un control con clave (y sin `default`/`index`/`value`: el valor lo pone esto). Nace con lo guardado;
    si lo guardado cambia y la persona no lo había tocado, lo sigue; si lo tocó, se queda lo suyo o, con `mezclar(antes, suyo,
    ahora)`, lo suyo sobre lo de ahora. `opciones`, las de un selector: lo que ya no está entre ellas vuelve a lo guardado.
    Devuelve lo que se va a ver.
    ⚠️ Se ASIGNA (trampa 31): es lo único que llega al navegador."""
    ss, b = st.session_state, _BASE + clave_
    if clave_ not in ss or b not in ss:
        if clave_ not in ss:
            ss[clave_] = _copia(ahora)
        ss[b] = _copia(ahora)
    elif ss[b] != ahora:
        suyo = ss[clave_]
        if _mismo(suyo, ss[b]):
            ss[clave_] = _copia(ahora)
        elif mezclar:
            ss[clave_] = mezclar(ss[b], suyo, ahora)
        ss[b] = _copia(ahora)
    if opciones is not None:
        v = ss[clave_]
        if any(x not in opciones for x in (v if isinstance(v, (list, tuple)) else [v])):
            ss[clave_] = [x for x in v if x in opciones] if isinstance(v, (list, tuple)) else _copia(ahora)
    return ss[clave_]


def _copia(x):
    return list(x) if isinstance(x, (list, tuple)) else x


def _mismo(a, b) -> bool:
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return sorted(map(str, a)) == sorted(map(str, b))
    return a == b


def cambiado(antes, ahora) -> dict:
    """Los campos de `ahora` que no son iguales a los de `antes` (una fila de la hoja, todo texto): `1000.0` y «1000» son lo
    mismo. Lo que nadie tocó no se escribe: escribiría encima de lo que otra persona puso mientras tanto."""
    from core.num import num

    def _t(v):
        return "" if _nada(v) else str(v).strip()

    def _n(v):
        return re.fullmatch(r"-?\d+(\.\d+)?", v) is not None
    out = {}
    for k, v in ahora.items():
        a, b = _t(antes.get(k)), _t(v)
        if a == b or ((_n(a) or not a) and _n(b) and num(a) == num(b)):           # una celda vacía es un 0
            continue
        out[k] = v
    return out
