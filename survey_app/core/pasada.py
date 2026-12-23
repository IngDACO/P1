# -*- coding: utf-8 -*-
"""Lo que se calcula UNA vez por pasada (v774 · GAS-19, COB-17).

Las cifras de grupo (el Home, Finance → Summary, la cartera) preguntan obra por obra, y cada obra recorría el fichaje ENTERO y
descodificaba TODAS las facturas: 40 obras con un año de datos eran unos 5 s por toque. Dentro de un `with pasada.una():`, lo que
vaya por `memo(clave, fn)` se calcula la primera vez y se comparte; fuera, se calcula siempre (como antes).

⚠️ Lo guardado vive lo que dura el `with`, en el contexto de ESA pasada: ni entre personas ni entre empresas (la clave lleva la
empresa), y nunca alrededor de una escritura. Lo que devuelve es compartido: se lee, no se cambia. Módulo HOJA."""
import contextvars
import functools
from contextlib import contextmanager

_GUARDADO = contextvars.ContextVar("copex_pasada", default=None)


@contextmanager
def una():
    """Una pasada; dentro de otra, es la misma."""
    if _GUARDADO.get() is not None:
        yield
        return
    ficha = _GUARDADO.set({})
    try:
        yield
    finally:
        _GUARDADO.reset(ficha)


def memo(clave, fn):
    d = _GUARDADO.get()
    if d is None:
        return fn()
    if clave not in d:
        d[clave] = fn()
    return d[clave]


def en_una(fn):
    """Decorador: la función entera es una pasada."""
    @functools.wraps(fn)
    def dentro(*a, **k):
        with una():
            return fn(*a, **k)
    return dentro
