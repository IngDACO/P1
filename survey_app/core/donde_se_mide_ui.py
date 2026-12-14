"""v753 · #29 del tracker (D11, maqueta M1 aprobada el 14/12/2026): Survey → «Where is it measured?».

Bajo «Parameters measured on site», BSR, FS y LengthTemplate; la elegida sale dibujada con los valores de la obra
(`core/donde_se_mide`) y con su texto del glosario, el mismo del (?). Dos columnas (el texto | el dibujo); en el móvil se
apilan y el dibujo queda debajo de los campos.
"""
import streamlit as st

from core import glosario
from core import incrustar
from core.donde_se_mide import MEDIDAS, nota, svg_de
from core.i18n import t

_CLAVE = "sv_where"


def render(obra: str = ""):
    """«Where is it measured?» bajo los campos de obra del Survey. Lee lo tecleado (`inp_*`) en esta pasada.
    Dos columnas (el texto | el dibujo); en el móvil se apilan y el dibujo queda debajo (D11)."""
    st.markdown(t("**:material/help: Where is it measured?**"))
    foco = st.segmented_control(t("Where is it measured?"), list(MEDIDAS), key=_CLAVE, label_visibility="collapsed")
    if foco not in MEDIDAS:
        st.caption(t("Tap a measurement to see where it is taken. The drawing uses this project's own values."))
        return
    v = {k: st.session_state.get(f"inp_{k}", 0.0) for k in ("BSR", "BS", "FS", "TSW", "TKSW", "LengthTemplate")}
    with st.container(border=True, key="cpx_sv_where"):
        izq, der = st.columns([2, 3], gap="medium")
        with izq:
            st.markdown(f"**{foco}**")
            st.markdown(glosario.ayuda(foco))           # el MISMO texto del (?) y del asistente
            st.caption(nota(foco, v))
        with der:
            incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
                             + svg_de(foco, v, obra) + '</body></html>', 420)
