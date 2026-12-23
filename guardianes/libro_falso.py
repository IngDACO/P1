# -*- coding: utf-8 -*-
"""v779 · El libro de una hoja de mentira de los guardianes (una lista de filas en `.filas`): `hojas.borrar_filas` borra por tramos con
UNA llamada a `spreadsheet.batch_update` (DAT-09), no fila a fila con `delete_rows`. Apunta lo que borra en `.borradas`, si la hoja la tiene."""


class LibroFalso:
    id = ""

    def __init__(self, hoja):
        self.hoja = hoja

    def batch_update(self, body, *a, **k):
        for r in body["requests"]:
            d = r["deleteDimension"]["range"]
            if getattr(self.hoja, "borradas", None) is not None:
                self.hoja.borradas += list(range(d["endIndex"], d["startIndex"], -1))
            del self.hoja.filas[d["startIndex"] - 1:d["endIndex"] - 1]
