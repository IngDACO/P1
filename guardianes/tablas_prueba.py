# -*- coding: utf-8 -*-
"""Tablas en AppTest como las lleva un navegador (v771). Módulo auxiliar: no es un guardián.

AppTest no sabe editar un `data_editor` ni tocar una fila de `st.dataframe`. En el navegador, lo tecleado y la fila tocada se quedan
en el componente mientras su IDENTIDAD no cambie, y vuelven con CADA pasada: es justo lo que hace que «fila 2» acabe siendo otra.
`Tablas(at)` hace eso: `teclea(clave, fila, columna, valor)`, `toca(clave, fila, columna)`, y desde ahí todas las pasadas de `at`
(las suyas y las de un `.click().run()`) lo llevan, hasta que la tabla cambia de identidad.
"""
import json


class Tablas:
    def __init__(self, at):
        self.at, self.puesto, self._run = at, {}, at._run
        at._run = self._con_lo_puesto

    def _vivas(self):
        return {e.proto.id: e for e in self.at.dataframe if getattr(e.proto, "id", "")}

    def _con_lo_puesto(self, widget_state=None, timeout=None):
        from streamlit.proto.WidgetStates_pb2 import WidgetStates
        ws = widget_state if widget_state is not None else WidgetStates()
        vivas = self._vivas()
        for id_ in list(self.puesto):
            if id_ not in vivas:                  # otra tabla: el navegador monta un componente nuevo, sin nada
                self.puesto.pop(id_)
                continue
            w = ws.widgets.add()
            w.id, w.string_value = id_, json.dumps(self.puesto[id_])
        return self._run(ws, timeout=timeout)

    def de(self, clave):
        """La tabla cuya clave empieza por `clave` (la clave es el final de su identidad)."""
        for id_, e in self._vivas().items():
            if id_.split("-", 2)[-1].startswith(clave):
                return id_, e
        raise LookupError("%s: %s" % (clave, [i.split("-", 2)[-1] for i in self._vivas()]))

    def teclea(self, clave, fila, columna, valor, corre=True):
        id_, _ = self.de(clave)
        d = self.puesto.setdefault(id_, {"edited_rows": {}, "added_rows": [], "deleted_rows": []})
        d["edited_rows"].setdefault(str(fila), {})[columna] = valor
        if corre:
            self.at.run()
        return self

    def toca(self, clave, fila, columna, corre=True):
        id_, _ = self.de(clave)
        self.puesto[id_] = {"selection": {"rows": [], "columns": [], "cells": [[fila, columna]]}}
        if corre:
            self.at.run()
        return self

    def ve(self, clave):
        """Lo que VE la persona: los datos de la tabla con lo tecleado encima, como lo pinta el componente."""
        id_, e = self.de(clave)
        df = e.value.copy()
        for f, cs in (self.puesto.get(id_, {}).get("edited_rows") or {}).items():
            for c, v in cs.items():
                df[c] = df[c].astype(object)
                df.iloc[int(f), list(df.columns).index(c)] = v
        return df


def toca(at, clave, fila, columna):
    """Tocar una celda de la tabla `clave…` en una pantalla ya pintada, y la pasada que sigue."""
    return Tablas(at).toca(clave, fila, columna).at
