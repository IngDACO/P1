# -*- coding: utf-8 -*-
"""Qué llamada pinta una tabla, para las redes que miran el código (v774). Módulo auxiliar: no es un guardián.

⚠️ v771 mudó las ocho tablas que se guardan de `st.data_editor` a `edicion.tabla` (misma tabla, por su identidad), y tres redes
(verif_v444, verif_v471, check_colcfg) dejaron de verlas sin ponerse rojas: miraban solo el nombre viejo. Lo destapó romper_v471."""
import ast


def es_edicion(n) -> bool:
    return (isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "tabla"
            and getattr(getattr(n.func, "value", None), "id", "") == "edicion")


def es_tabla(n) -> bool:
    return es_edicion(n) or (isinstance(n, ast.Call) and getattr(n.func, "attr", "") in ("dataframe", "data_editor"))
