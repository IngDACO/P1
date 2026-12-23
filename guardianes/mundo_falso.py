# -*- coding: utf-8 -*-
"""Un maestro y dos empresas EN MEMORIA, y una sesión de Streamlit de verdad, para los guardianes (desde v770).

No es un guardián (no lo corre la suite). Lo que da:

- `monta()`: los tres libros con lo justo, puestos en `timeclock._abrir` (el único sitio donde la app abre uno). Los fallos se
  piden en `MUNDO`: `caido` (nada se lee), `lote_caido`, `sueltas_caidas` ({hoja}), `respuesta_perdida` ({hoja}: escribe y luego
  LANZA, como un corte en la respuesta), `no_escribe` ({hoja}: lanza sin escribir), `pausa` (s que tarda cada escritura).
- `Sesion(guion)`: `AppSession.request_rerun` de Streamlit 1.67 con `ScriptRunner` REALES: un clic para la pasada que corre y
  arranca otra enseguida, en paralelo (lo que hace un doble toque), y `corta()` es el móvil que pierde la conexión. AppTest no
  sirve para esto: corre las pasadas de una en una.

⚠️ Cada escritura llama a `sin_cortes.marcar()`, como la capa de verdad (`timeclock._ConReintento`), que aquí no pasa.
"""
import asyncio
import os
import re
import threading
import time
import uuid
from datetime import date, timedelta
from unittest.mock import MagicMock

import streamlit as st

HOY = date.today()
LUN = HOY - timedelta(days=HOY.weekday())
MAESTRO, LA, LB = "MAESTRO", "LIBRO-A", "LIBRO-B"
_A1 = re.compile(r"^([A-Z]+)(\d+)")


class Caida(Exception):
    pass


def _col(letras):
    n = 0
    for ch in letras:
        n = n * 26 + ord(ch) - 64
    return n


class Mundo:
    def __init__(self):
        self.libros = {}
        self.sano()
        self.escrito, self.creadas, self.lecturas = [], [], 0

    def sano(self):
        self.caido, self.lote_caido, self.sueltas_caidas = False, False, set()
        self.respuesta_perdida, self.no_escribe, self.pausa = set(), set(), 0.0


MUNDO = Mundo()


class Hoja:
    def __init__(self, libro, title, cab, filas=()):
        self.spreadsheet, self.title, self.cab = libro, title, list(cab)
        self.filas = [[str(x) for x in f] for f in filas]
        self.id, self.mu = 1000 + len(libro.h), threading.RLock()        # v779 · uno por pestaña (`deleteDimension` va por él)

    col_count = 200

    def _todo(self):
        MUNDO.lecturas += 1
        if MUNDO.caido or self.title in MUNDO.sueltas_caidas:
            raise Caida("APIError: [429] Quota exceeded (simulado)")
        with self.mu:
            return [list(self.cab)] + [list(f) for f in self.filas]

    def get_all_values(self, *a, **k):
        return self._todo()

    def get_all_records(self, *a, **k):
        v = self._todo()
        return [{c: (f[i] if i < len(f) else "") for i, c in enumerate(v[0])} for f in v[1:]]

    def row_values(self, n, *a, **k):
        v = self._todo()
        return v[n - 1] if 0 < n <= len(v) else []

    def col_values(self, c, *a, **k):
        return [f[c - 1] if len(f) >= c else "" for f in self._todo()]

    def _escribe(self, que, fn):
        from core import sin_cortes
        sin_cortes.marcar()
        if self.title in MUNDO.no_escribe:
            raise Caida("APIError: [429] (simulado, no llegó)")
        if MUNDO.pausa:
            time.sleep(MUNDO.pausa)
        with self.mu:
            fn()
            MUNDO.escrito.append((self.title, que))
        if self.title in MUNDO.respuesta_perdida:
            MUNDO.respuesta_perdida.discard(self.title)
            raise Caida("read timed out (simulado: la fila SÍ llegó)")

    def _celda(self, r, c, v):
        if r == 1:
            dest = self.cab
        else:
            while len(self.filas) < r - 1:
                self.filas.append([""] * len(self.cab))
            dest = self.filas[r - 2]
        while len(dest) < c:
            dest.append("")
        dest[c - 1] = str(v)

    def _pon(self, a1, valores):
        m = _A1.match(str(a1).split("!")[-1].replace("$", ""))
        for i, fila in enumerate(valores):
            for j, v in enumerate(fila):
                self._celda(int(m.group(2)) + i, _col(m.group(1)) + j, v)

    def update_cell(self, r, c, v, *a, **k):
        self._escribe("cell", lambda: self._celda(r, c, v))

    def batch_update(self, datos, *a, **k):
        self._escribe("batch", lambda: [self._pon(d["range"], d["values"]) for d in datos])

    def update(self, *a, **k):
        rg = k.get("range_name") or next(x for x in a if isinstance(x, str))
        vs = k.get("values") or next(x for x in a if isinstance(x, list))
        self._escribe("update", lambda: self._pon(rg, vs))

    def append_row(self, f, *a, **k):
        self.append_rows([f])

    def append_rows(self, fs, *a, **k):
        def _f():
            for f in fs:
                if not self.cab:                   # la 1ª fila de una pestaña recién creada es su cabecera
                    self.cab = [str(x) for x in f]
                else:
                    self.filas.append([str(x) for x in f])
        self._escribe("append", _f)

    def quita(self, tramos):
        """v779 · `spreadsheet.batch_update` con `deleteDimension`: varios tramos en UNA escritura, en el orden dado."""
        self._escribe("delete", lambda: [self.filas.__delitem__(slice(a - 1, b - 1)) for a, b in tramos])

    def delete_rows(self, i, j=None, *a, **k):
        def _f():
            del self.filas[i - 2:(j or i) - 1]
        self._escribe("delete", _f)

    def dicts(self):
        with self.mu:
            return [dict(zip(self.cab, f + [""] * (len(self.cab) - len(f)))) for f in self.filas]


class Libro:
    def __init__(self, id_):
        self.id, self.title, self.h = id_, id_, {}

    def pon(self, titulo, cab, *dicts):
        self.h[titulo] = Hoja(self, titulo, cab, [[str(d.get(c, "")) for c in cab] for d in dicts])
        return self.h[titulo]

    @property
    def sheet1(self):
        return self.h["Sheet1"]

    def worksheets(self, *a, **k):
        MUNDO.lecturas += 1
        if MUNDO.caido:
            raise Caida("APIError: [429] (simulado)")
        return list(self.h.values())

    def add_worksheet(self, title, rows=0, cols=0):
        MUNDO.creadas.append((self.id, title))
        return self.pon(title, [])

    def values_batch_get(self, rangos, *a, **k):
        MUNDO.lecturas += 1
        if MUNDO.caido or (MUNDO.lote_caido and not all(str(r).endswith("!1:1") for r in rangos)):
            raise Caida("APIError: [503] (simulado)")
        out = []
        for r in rangos:
            tit, _, a1 = str(r).partition("!")
            h = self.h[tit.strip("'")]
            with h.mu:
                v = [list(h.cab)] + [list(f) for f in h.filas]
            out.append({"range": "'%s'!A1:ZZ9" % h.title, "values": v[:1] if a1 == "1:1" else v})
        return {"valueRanges": out}

    def batch_update(self, body, *a, **k):
        por = {}
        for r in body["requests"]:
            d = r["deleteDimension"]["range"]
            por.setdefault(d["sheetId"], []).append((d["startIndex"], d["endIndex"]))
        for sid, tramos in por.items():
            next(h for h in self.h.values() if h.id == sid).quita(tramos)

    def values_batch_update(self, body=None, *a, **k):
        for d in (body or {}).get("data", []):
            tit, _, a1 = str(d["range"]).partition("!")
            h = self.h[tit.strip("'")]
            h._escribe("batch", lambda h=h, a1=a1, d=d: h._pon(a1, d["values"]))


def limpia_caches():
    from core import auth, hojas, timeclock
    st.cache_data.clear()
    for f in (timeclock._cached_ws, timeclock._libro, timeclock._hoja_del_libro):
        f.clear()
    for d in (hojas._FALLO_LOTE, hojas._FALLO_SUELTA, hojas._refrescado, hojas._RESERVADOS):
        d.clear()
    auth._GRUPOS_BUENOS.clear()


def monta():
    from core import auth, projects, timeclock
    MUNDO.libros = {k: Libro(k) for k in (MAESTRO, LA, LB)}
    MUNDO.sano()
    MUNDO.escrito, MUNDO.creadas, MUNDO.lecturas = [], [], 0
    m = MUNDO.libros[MAESTRO]
    m.pon("Sheet1", timeclock.HEADERS)
    m.pon("Groups", auth.GROUPS_HEADERS, {"Group": "empA", "Active": "SI", "SheetID": LA}, {"Group": "empB", "Active": "SI", "SheetID": LB})
    m.pon("Login", auth.LOGIN_HEADERS, *[
        {"User": u, "Role": r, "Name": n, "Active": "SI", "Group": g, "Email": u + "@prueba.com", "HourlyRate": "50"}
        for u, r, n, g in (("ofia", "administrator", "Ofi A", "empA"), ("ana", "field", "Ana", "empA"), ("bob", "field", "Bob", "empA"),
                           ("ofib", "administrator", "Ofi B", "empB"), ("dueno", "owner", "Dueño", ""))])
    for lib, g, nom in ((LA, "empA", "Torre de A"), (LB, "empB", "Hospital de B")):
        MUNDO.libros[lib].pon("Sheet1", timeclock.HEADERS)
        MUNDO.libros[lib].pon("Projects", projects.PROJECTS_HEADERS, {
            "ID": "PRJ-0001", "Group": g, "Name": nom, "Status": "In progress", "Client": "Cliente", "ClientID": "CLI-1",
            "FieldAssigned": "ana;bob", "Progress": "50", "Type": "Installation"})
    timeclock._abrir = lambda sid: MUNDO.libros[str(sid)]
    timeclock._sheet_maestro = lambda: MAESTRO
    timeclock._secrets_present = lambda: True
    limpia_caches()
    return MUNDO.libros


def soy(usuario, rol="administrator", grupo="empA", nombre=None):
    a = {"usuario": usuario, "rol": rol, "grupo": grupo, "nombre": nombre or usuario, "token": "t"}
    st.session_state["auth"] = a
    st.session_state["_tenant_grupo_activo"] = ""
    return a


# ═════════════════════════════ Una sesión de verdad ═════════════════════════════
class Sesion:
    """Una pestaña del navegador contra `ScriptRunner` reales. `clic(clave)` no espera; `espera()` junta todas las pasadas."""

    def __init__(self, guion, estado=None):
        from streamlit.runtime import Runtime
        from streamlit.runtime.caching.storage.dummy_cache_storage import MemoryCacheStorageManager
        from streamlit.runtime.fragment import MemoryFragmentStorage
        from streamlit.runtime.media_file_manager import MediaFileManager
        from streamlit.runtime.memory_media_file_storage import MemoryMediaFileStorage
        from streamlit.runtime.memory_uploaded_file_manager import MemoryUploadedFileManager
        from streamlit.runtime.pages_manager import PagesManager
        from streamlit.runtime.scriptrunner.script_cache import ScriptCache
        from streamlit.runtime.state import SessionState
        if not isinstance(Runtime._instance, MagicMock):
            m = MagicMock(spec=Runtime)
            m.media_file_mgr = MediaFileManager(MemoryMediaFileStorage("/m"))
            m.cache_storage_manager = MemoryCacheStorageManager()      # sin él, `st.cache_data` recibe un MagicMock
            Runtime._instance = m
        self.id, self.guion = uuid.uuid4().hex, os.path.abspath(guion)
        self.estado, self.cache = SessionState(), ScriptCache()
        for k, v in (estado or {}).items():
            self.estado[k] = v
        self.pm = PagesManager(self.guion, self.cache, setup_watcher=False)
        self.frag, self.up = MemoryFragmentStorage(), MemoryUploadedFileManager("/u")
        self.r, self.todas = None, []
        self._pide(None)
        self.espera()

    def _pide(self, clave):
        from streamlit.proto.WidgetStates_pb2 import WidgetStates
        from streamlit.runtime.scriptrunner import RerunData, ScriptRunner
        ws = None
        if clave is not None:
            ws = WidgetStates()
            w = ws.widgets.add()
            w.id = next(i for i in self.estado._new_widget_state.widget_metadata if i.endswith("-" + clave))
            w.trigger_value = True
        if self.r is not None:
            self.r.request_stop()
        self.r = ScriptRunner(session_id=self.id, main_script_path=self.guion, session_state=self.estado, uploaded_file_mgr=self.up,
                              script_cache=self.cache, initial_rerun_data=RerunData(widget_states=ws), user_info={},
                              fragment_storage=self.frag, pages_manager=self.pm, event_loop=asyncio.new_event_loop())
        self.r.on_event.connect(lambda *a, **k: None, weak=False)
        self.todas.append(self.r)
        self.r.start()

    def clic(self, clave, luego=0.0):
        self._pide(clave)
        time.sleep(luego)
        return self

    def corta(self):
        self.r.request_stop()
        return self

    def espera(self, tope=40):
        for r in list(self.todas):
            if r._script_thread:
                r._script_thread.join(tope)
        return self
