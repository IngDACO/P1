"""
Plano de la sesión — un solo PDF para todas las herramientas.

Hasta v127 cada herramienta pedía su PROPIO plano: Survey, Plomadas, Corte de
rieles, Corte de buffers y Belting tenían cinco `file_uploader` distintos, así
que el técnico subía el mismo archivo hasta cinco veces para el mismo elevador.
Y `extractors/schindler.py` ya tenía todos los extractores juntos, o sea que un
único PDF puede alimentarlas todas.

El Survey guarda el plano al cargarlo (`guardar`) y las demás lo ofrecen con
`selector()`, que devuelve un objeto tipo fichero con atributo `.name`.

⚠️ v761 · A2 (Codex X, Z, AE, AQ, AR y BH): la guarda de identidad era `pdf.name != ..._pdf_name` (v112) y una
REVISIÓN con el mismo nombre (a veces con el mismo tamaño) se quedaba con las cotas del plano anterior: Plumb con BS
1800 y RAIL 80 del viejo, Rails 200 mm de menos, Buffers 30 mm por fila. La identidad es ahora `huella(f)`: el nombre
y el sha1 del CONTENIDO (ya está en memoria). Ningún llamador compara `.name` como identidad (lo vigila verif_v761).
"""
import hashlib
import io

import streamlit as st

from core.i18n import t

_K_NOM = "_plano_nombre"
_K_BYT = "_plano_bytes"


def guardar(nombre, datos) -> None:
    """Registra el plano de la sesión. Silencioso si falta algo."""
    if not nombre or not datos:
        return
    st.session_state[_K_NOM] = str(nombre)
    st.session_state[_K_BYT] = datos


def actual() -> tuple:
    """(nombre, bytes) del plano de la sesión, o (None, None)."""
    return st.session_state.get(_K_NOM), st.session_state.get(_K_BYT)


# Lo que cada herramienta recuerda de un PDF subido a mano (su huella y para qué obra): `plan_ui.plano_a_mano`
_IDENTIDADES = ("plb_pdf_name", "rc_pdf_name", "bc_pdf_name", "belt_pdf_name", "_plb_pdf_det")


def limpiar() -> None:
    """v782 · B7 (AE11, AR24 de Codex) · «Forget this drawing». Vaciar el cargador no lo olvidaba (a propósito, v128: una pasada sin el
    archivo no puede perderlo) y no había otra forma. Lo ya tecleado o leído se queda: no es del PDF, es del cálculo. El cargador
    estrena clave: conserva su archivo y lo volvería a guardar en la pasada siguiente."""
    for k in (_K_NOM, _K_BYT) + _IDENTIDADES + tuple(x + "_obra" for x in _IDENTIDADES):
        st.session_state.pop(k, None)
    st.session_state["_plano_gen"] = int(st.session_state.get("_plano_gen", 0) or 0) + 1


def huella(archivo) -> str:
    """v761 · A2 · La IDENTIDAD de un archivo subido (PDF o Excel): su nombre y el sha1 de su contenido. Dos archivos
    con el mismo nombre y tamaño pero otro contenido (una revisión) son DOS. «» sin archivo."""
    if archivo is None:
        return ""
    try:
        datos = archivo.getvalue()
    except Exception:
        try:
            archivo.seek(0)
            datos = archivo.read()
            archivo.seek(0)
        except Exception:
            datos = b""
    return "%s#%s" % (getattr(archivo, "name", ""), hashlib.sha1(datos or b"").hexdigest()[:20])


def soltar(claves, encontrados, habia_plano) -> list:
    """v761 · A3 + D6 · Al leer OTRO plano, lo que este no trae y venía del anterior (leído, o tecleado para él) se
    pone a 0, y el «Fill in» lo pide: Rails conservaba el LFGK de otro plano (Codex AE10/AEL04) y Plumb el RAIL (21 mm
    de más en el PDF, AU18/AU19). Sin plano anterior (`habia_plano` falso), lo tecleado se queda: no era de nadie.
    `claves` = las claves de los campos que da el plano; `encontrados` = las que el nuevo SÍ trae. Devuelve las
    soltadas (las que tenían un valor)."""
    if not habia_plano:
        return []
    out = []
    for k in claves:
        if k in (encontrados or ()):
            continue
        try:
            v = float(st.session_state.get(k) or 0)
        except (TypeError, ValueError):
            v = 0.0
        if v:
            st.session_state[k] = 0.0
            out.append(k)
    return out


class _Plano(io.BytesIO):
    """BytesIO con `.name`, para que sustituya a un UploadedFile sin tocar
    la lógica de los llamadores."""

    def __init__(self, datos, nombre):
        super().__init__(datos)
        self.name = nombre


def selector(label: str, key: str, ayuda: str = "") -> object:
    """Ofrece el plano de la sesión o pide uno nuevo. Devuelve fichero o None.

    Todo lo que se sube por aquí queda registrado como plano de la sesión, así
    que da igual en qué herramienta empieces: las demás lo heredan.
    """
    nom, byt = actual()
    if nom and byt:
        if st.button(t(":material/close: Forget this drawing"), key=f"{key}_olvidar", type="tertiary",
                     help=t("The tools stop offering «{x}». What is already typed or read stays.", x=nom)):
            limpiar()
            st.rerun()
        opc = [f"{t('Use the loaded drawing')} · {nom}", t("Load another drawing")]
        elec = st.radio(label, opc, key=f"{key}_src", horizontal=True,
                        label_visibility="visible", help=ayuda or None)
        if elec == opc[0]:
            return _Plano(byt, nom)

    _g = int(st.session_state.get("_plano_gen", 0) or 0)
    up = st.file_uploader(label if not (nom and byt) else t("New drawing (PDF)"),
                          type=["pdf"], key=key + (f"_{_g}" if _g else ""), help=ayuda or None)
    if up is not None:
        try:
            guardar(up.name, up.getvalue())
            up.seek(0)
        except Exception:
            pass
    return up
