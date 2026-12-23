# -*- coding: utf-8 -*-
"""v768 · informes de Codex del 21/12 (8ª de v761–v769): A16 (sin leer la hoja no hay ID), D3 (lo que encuentra una
fila y lo que la escribe, juntos bajo el cerrojo de la hoja; los cobros con su marca) y A17 (los casos de Codex).

A16  `hojas.filas_para_id`/`valores_para_id` lanzan `SinIDs` sin hoja o sin lectura (nunca la lista vacía ni la caché);
     una hoja sin la columna del ID, también; un alta sin la lectura contesta `aviso_sin_ids` y no escribe nada (ni sube
     el PDF a Drive). Dos redes AST: ningún generador de ID devuelve desde un `except`, y toda llamada a uno que lee va
     dentro de un `try` que captura `SinIDs` y sale (las dos validadas con una sonda mala).
D3   el cerrojo (`hojas.cerrojo`: reentrante, `HojaOcupada` al pasar `CERROJO_S`, `cerrojos` sin abrazo mortal) y la
     reserva de una alta larga (`hojas.en_curso`). Redes AST: en las hojas donde la app BORRA filas, toda escritura por
     posición va dentro del cerrojo de esa hoja y con su lectura delante; `hojas.escribir`, con las hojas en sus
     `cerrojos`; ninguna llamada que coja un cerrojo dentro de otro; y las altas que comprueban «ya está» o numeran, dentro
     (cada red, con su sonda mala). Y CON HILOS, sobre una hoja falsa con filas de verdad y una pausa en una lectura
     para provocar el cruce: ACL05 (retirar un parte mientras se revisa otro), AGL05 (dos bajas de agrupación), dos
     cobros a la vez, el cobro repetido con su marca, quitar un cobro con su índice, sellar avisos por ID, AAL05 (dos
     To-do iguales), dos clientes iguales, dos variaciones, dos certificaciones, el Pre-Start y el false car apartados
     mientras se guardan, y dos «Settle» de la misma colilla.
A17  AHL05 (el motivo de la baja de AHORA, y apuntarlo si falta), AHL02 (las etiquetas de TODOS los movidos tras un
     corte), ADL05 (por el ID del cliente, con su nombre de hoy, en Finance y en el asistente) y las altas de categoría y
     de riel contra la hoja fresca.
UI   el formulario del cobro reintenta con la MISMA marca (AppTest) y la cambia al salir bien; la bandeja del Home igual;
     quitar un cobro lleva el que se confirmó; «Settle» manda lo que se vio. Y una hoja OCUPADA (`HojaOcupada`) no
     enseña una traza: `ui_common.avisa_si_ocupada` en las entradas de pantalla (AppTest: el aviso, la pasada sigue y
     otro error sube igual; red AST: las entradas y TODO diálogo la llevan).

Sin red ni escrituras: sustitutos guardados al principio y devueltos al acabar (trampa 48).
"""
import ast
import io
import json
import os
import re
import sys
import threading
import time
import tokenize
import types
from datetime import date, datetime

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS = []
N_OK = [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def sin_comentarios(src):
    """El código sin comentarios ni docstrings (trampa 2: un comentario mío no es uso)."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        # sin saltos ni sangría: una afirmación de varias líneas casa con el código tal cual se escribió
        if tok.type in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
            continue
        out.append(tok.string if tok.type != tokenize.STRING or not tok.string.startswith(('"""', "'''")) else '""')
    return " ".join(out)


def funcion(src, nombre):
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name == nombre), None)


def seg(src, nombre):
    n = funcion(src, nombre)
    return ast.get_source_segment(src, n) if n else ""


import streamlit                                                               # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import hojas, clock, columnas                                       # noqa: E402
from core import daily_log as DL, projects as P, invoices as I, credentials as CR      # noqa: E402
from core import tareas as TA, clientes as CL, claims as CLM, prestart as PS, falsecar as FC  # noqa: E402
from core import payroll as PR, inventory as INV, rails as RA, toolruns as TR          # noqa: E402
from core import finance as FI, chat_tools as CT, drive_store, notify, auth, alerts    # noqa: E402
from core import prestart_pdf, falsecar_pdf, invoice_pdf, contable, xero_ui           # noqa: E402
from core import inventory_ui as IVU                                           # noqa: E402
from core import ausencias as AU, timeclock as TC, resumen_envio as RE, agente_memoria as AM  # noqa: E402
from core import quotes as Q                                                   # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(clock, "today", "now")
guarda(hojas, "CERROJO_S", "_tomar")
guarda(DL, "_ws", "_invalidate")
guarda(P, "_groupings_ws", "list_projects", "_invalidate", "nombre_libre")
guarda(I, "_ws", "_invalidate", "_rastro", "get_factura", "list_facturas", "registrar_cobro")
guarda(CR, "_ws", "_invalidate")
guarda(notify, "notify_user")
guarda(auth, "list_users")
guarda(alerts, "report_problem")
guarda(TA, "_ws", "_invalidate", "_next_id")
guarda(CL, "_ws", "_records", "_invalidate", "_next_id", "list_clientes")
guarda(CLM, "_ws", "_invalidate", "calcular", "no_se_emite", "_emitir_factura", "_nombre_obra", "_leer_fresco")
guarda(PS, "_ws", "_records", "_invalidate", "_next_id")
guarda(FC, "_ws", "_invalidate", "_next_id")
guarda(PR, "_ws", "_records", "_invalidate")
guarda(INV, "_ws", "_invalidate", "get_activo", "list_movimientos", "_next_mov_id", "categorias",
       "categorias_propias", "en_uso_categoria", "del_categoria")
guarda(RA, "_ws", "_invalidate", "get_rail")
guarda(TR, "_ws", "_invalidate")
guarda(drive_store, "upload", "is_available")
guarda(prestart_pdf, "generate_prestart_pdf")
guarda(falsecar_pdf, "generate_pdf")
guarda(invoice_pdf, "generate_invoice_pdf")
guarda(contable, "identidad", "tiene_datos_pago")
guarda(xero_ui, "boton_factura")
guarda(IVU, "_etiquetas_nuevas")
guarda(AU, "_ws", "_records", "_invalidate", "exceso", "_next_id")
guarda(TC, "_get_worksheet", "_invalidate_records")
guarda(P, "_activities_ws", "_recompute_project_avance", "_documents_ws", "list_activities", "add_document")
guarda(RE, "_ws", "_invalidate")
guarda(AM, "_ws", "_invalidate")
guarda(I, "_next_id")
guarda(Q, "_ws", "_invalidate", "_id_libre", "get_cotizacion")
guarda(CL, "get_cliente")

HOY = date(2026, 12, 20)
AHORA = datetime(2026, 12, 20, 9, 30, 0)
clock.today = lambda *a, **k: HOY
clock.now = lambda *a, **k: AHORA


def _nada(*a, **k):
    return None


# ── La hoja falsa: filas de verdad (borrar SUBE las de debajo) y una pausa en una lectura para provocar el cruce ──
_A1 = re.compile(r"^([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?$")


def _col_num(letras):
    n = 0
    for ch in letras:
        n = n * 26 + (ord(ch) - 64)
    return n


def fila(cab, d):
    return [str(d.get(h, "")) for h in cab]


class HojaViva:
    """Una pestaña con la semántica de gspread que usa la app. `pausas` = [(hilo, nº de lectura de ESE hilo, s)]: esa
    lectura devuelve lo que había y luego espera (hasta `s`) a que OTRO escriba; `leyendo` dice que la pausa llegó."""

    def __init__(self, title, cab, filas=(), falla=False, libro="LIBRO-V768"):
        self.title = title
        self.spreadsheet = types.SimpleNamespace(id=libro)
        self.cab = list(cab)
        self.filas = [list(f) for f in filas]
        self.falla = falla
        self.log = []
        self.pausas = []
        self._n = {}
        self._mu = threading.Lock()
        self.leyendo = threading.Event()
        self.cambio = threading.Event()

    def _leer(self):
        if self.falla:
            raise RuntimeError("APIError: [503] The service is currently unavailable (simulado)")
        with self._mu:
            snap = [list(self.cab)] + [list(f) for f in self.filas]
        h = threading.current_thread().name
        self._n[h] = self._n.get(h, 0) + 1
        for hh, k, s in self.pausas:
            if hh == h and k == self._n[h]:
                self.leyendo.set()
                self.cambio.wait(s)
        return snap

    def get_all_values(self, *a, **k):
        return self._leer()

    def get_all_records(self, *a, **k):
        v = self._leer()
        return [{c: (f[i] if i < len(f) else "") for i, c in enumerate(v[0])} for f in v[1:]]

    def col_values(self, c, *a, **k):
        return [f[c - 1] if len(f) >= c else "" for f in self._leer()]

    def row_values(self, r, *a, **k):
        v = self._leer()
        return list(v[r - 1]) if 0 < r <= len(v) else []

    def _escrito(self, que):
        self.log.append(que)
        self.cambio.set()

    def _celda(self, r, c, v):
        if r == 1:
            while len(self.cab) < c:
                self.cab.append("")
            self.cab[c - 1] = str(v)
            return
        while len(self.filas) < r - 1:                 # escribir más abajo del final deja una fila BASURA
            self.filas.append([""] * len(self.cab))
        f = self.filas[r - 2]
        while len(f) < c:
            f.append("")
        f[c - 1] = str(v)

    def _rango(self, rango, valores):
        m = _A1.match(str(rango).split("!")[-1].replace("$", ""))
        if not m:
            raise ValueError("rango raro: %r" % (rango,))
        c0, r0 = _col_num(m.group(1)), int(m.group(2))
        for di, fv in enumerate(valores or []):
            for dj, v in enumerate(fv):
                self._celda(r0 + di, c0 + dj, v)

    def update_cell(self, r, c, v, *a, **k):
        with self._mu:
            self._celda(r, c, v)
        self._escrito(("cell", r, c, str(v)))

    def batch_update(self, datos, *a, **k):
        with self._mu:
            for d in datos:
                self._rango(d["range"], d["values"])
        self._escrito(("batch", [d["range"] for d in datos]))

    def update(self, *a, **k):
        rango, vals = k.get("range_name"), k.get("values")
        for x in a:
            if isinstance(x, str) and rango is None:
                rango = x
            elif isinstance(x, list) and vals is None:
                vals = x
        with self._mu:
            self._rango(rango, vals)
        self._escrito(("update", rango))

    def delete_rows(self, i, j=None, *a, **k):
        with self._mu:
            del self.filas[i - 2:(j or i) - 1]
        self._escrito(("delete", i))

    def append_row(self, f, *a, **k):
        with self._mu:
            self.filas.append([str(x) for x in f])
        self._escrito(("append", str(f[0]) if f else ""))

    def append_rows(self, fs, *a, **k):
        with self._mu:
            for f in fs:
                self.filas.append([str(x) for x in f])
        self._escrito(("append_rows", len(fs)))

    def col(self, nombre):
        i = self.cab.index(nombre)
        return [f[i] if i < len(f) else "" for f in self.filas]

    def de(self, id_, nombre, col_id="ID"):
        i, j = self.cab.index(col_id), self.cab.index(nombre)
        for f in self.filas:
            if len(f) > i and f[i] == id_:
                return f[j] if j < len(f) else ""
        return None


def a_la_vez(f1, f2, hoja, espera=3.0):
    """T1 arranca; cuando llega a su pausa, arranca T2. Devuelve (lo de T1, lo de T2)."""
    res = {}

    def corre(n, f):
        try:
            res[n] = f()
        except Exception as e:
            res[n] = ("EXC", repr(e))
    t1 = threading.Thread(target=corre, args=("T1", f1), name="T1", daemon=True)
    t2 = threading.Thread(target=corre, args=("T2", f2), name="T2", daemon=True)
    t1.start()
    hoja.leyendo.wait(espera)
    t2.start()
    t1.join(25)
    t2.join(25)
    return res.get("T1"), res.get("T2")


CORE = os.path.join(RAIZ, "core")
FUENTES = {f[:-3]: io.open(os.path.join(CORE, f), encoding="utf-8").read()
           for f in sorted(os.listdir(CORE)) if f.endswith(".py")}
ARBOLES = {m: ast.parse(s) for m, s in FUENTES.items()}


def _padres(arbol):
    p = {}
    for n in ast.walk(arbol):
        for c in ast.iter_child_nodes(n):
            p[c] = n
    return p


try:
    # ════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("1. A16 · sin leer la hoja no hay ID")
    _mal = HojaViva("X", ["ID"], falla=True)
    for _f, _nom in ((hojas.filas_para_id, "filas_para_id"), (hojas.valores_para_id, "valores_para_id")):
        for _w, _que in ((None, "sin hoja"), (_mal, "con la lectura que falla")):
            try:
                _f(_w)
                _r = "sin excepción"
            except hojas.SinIDs:
                _r = "SinIDs"
            except Exception as e:
                _r = repr(e)
            chk(f"`hojas.{_nom}` {_que} → `SinIDs` (nunca la lista vacía ni la caché)", _r == "SinIDs", _r)
    _bien = HojaViva("X", ["ID", "Group"], [["A-1", "G"]])
    chk("…y con la lectura bien, las filas de AHORA",
        hojas.filas_para_id(_bien) == [{"ID": "A-1", "Group": "G"}]
        and hojas.valores_para_id(_bien) == [["ID", "Group"], ["A-1", "G"]], hojas.filas_para_id(_bien))
    chk("el aviso: «Could not check the existing IDs, so nothing was saved. Try again in a minute.»",
        hojas.aviso_sin_ids() == "Could not check the existing IDs, so nothing was saved. Try again in a minute.")

    _sin_col = HojaViva("H", ["Name", "Group"], [["a", "G"]])
    CL._ws = lambda: (_sin_col, None)
    INV._ws = lambda title: (_sin_col, None)
    I._ws = lambda: (_sin_col, None)
    for _mod, _llama, _nom in ((CL, lambda: CL._ids_frescos(), "clientes"),
                               (INV, lambda: INV._ids_frescos(INV.ACTIVOS_SHEET), "inventory"),
                               (I, lambda: I._ids_frescos(), "invoices")):
        try:
            _r = _llama()
        except hojas.SinIDs:
            _r = "SinIDs"
        chk(f"`{_nom}._ids_frescos` con una hoja SIN la columna del ID → `SinIDs` (no es «ninguno»)", _r == "SinIDs", _r)
    _con_col = HojaViva("H", ["ID", "Name"], [["CLI-0007", "a"], ["CLI-0002", "b"]])
    CL._ws = lambda: (_con_col, None)
    chk("…y con la columna, los IDs leídos", CL._ids_frescos() == ["CLI-0007", "CLI-0002"], CL._ids_frescos())

    _malc = HojaViva(CL.CLIENTES_SHEET, CL.CLIENTES_HEADERS, falla=True)
    CL._ws = lambda: (_malc, None)
    CL._records = lambda: []
    CL._invalidate = _nada
    _r = CL.create_cliente("G", "Acme Lifts")
    chk("un cliente sin poder leer la hoja: el aviso y nada escrito", _r == (False, hojas.aviso_sin_ids()) and not _malc.log,
        (_r, _malc.log))
    _malv = HojaViva(CLM.VARIACIONES, CLM.V_HEADERS, falla=True)
    CLM._ws = lambda hoja, headers: _malv
    CLM._invalidate = _nada
    _r = CLM.crear_variacion("PRJ-1", "G", "Extra", 100)
    chk("una variación sin poder leer la hoja: el aviso y nada escrito", _r == (False, hojas.aviso_sin_ids())
        and not _malv.log, (_r, _malv.log))
    _malt = HojaViva(TR.SHEET, TR.HEADERS, falla=True)
    _subidas = []
    TR._ws = lambda: _malt
    TR._invalidate = _nada
    drive_store.is_available = lambda *a, **k: True
    drive_store.upload = lambda *a, **k: (_subidas.append(a), "DRV-1")[1]
    # ⚠️ v768 · la 1ª romper_v768 dijo «intentó escribir de verdad 1 vez»: con la rotura que sigue sin ID, `registrar`
    # llegaba a `projects.add_document` REAL (el arnés lo paró). Sustituido: ni con una rotura llega a la hoja.
    _docs = []
    P.add_document = lambda *a, **k: (_docs.append(a), (True, ""))[1]
    _r = TR.registrar("PRJ-1", "G", "plumb", "x", {}, "ana", pdf=b"%PDF-1.4", filename="a.pdf")
    P.add_document = _G[(P, "add_document")]
    chk("un cálculo sin poder leer la hoja: el aviso, nada escrito y el PDF SIN subir a Drive (no queda huérfano)",
        not _r["ok"] and _r["error"] == hojas.aviso_sin_ids() and not _malt.log and not _subidas and not _docs,
        (_r, _subidas, _docs))
    drive_store.is_available = lambda *a, **k: False

    # Red AST 1: ningún generador de ID devuelve desde un `except`
    _PAT_GEN = re.compile(r"^_?(next_|siguiente|ids_frescos|max_num|version_siguiente|ids_nuevos)")
    _DAN_ID = ("siguiente_id_libre", "siguientes_ids_libres")

    def _da_id(f):
        """⚠️ Por lo que HACE, no solo por el nombre (trampa 30): devuelve lo que da `hojas.siguiente(s)_id(s)_libre(s)`.
        La 1ª romper_v768 lo destapó: `quotes._id_libre` no casa con el patrón y su rotura (el ID desde un `except`)
        se escapaba."""
        for r in ast.walk(f):
            if isinstance(r, ast.Return) and r.value is not None:
                for c in ast.walk(r.value):
                    if isinstance(c, ast.Call) and (c.func.attr if isinstance(c.func, ast.Attribute)
                                                    else getattr(c.func, "id", "")) in _DAN_ID:
                        return True
        return False

    def generadores(arboles):
        out = {}
        for m, a in arboles.items():
            if m.endswith("_ui"):          # `operaciones_ui.siguiente` es de pantalla (la próxima parada), no da IDs
                continue
            for f in ast.walk(a):
                if isinstance(f, ast.FunctionDef) and (_PAT_GEN.search(f.name) or _da_id(f)):
                    out[(m, f.name)] = f
        return out

    def devuelven_en_except(arboles):
        malos = []
        for (m, nom), f in generadores(arboles).items():
            for tr in ast.walk(f):
                if isinstance(tr, ast.Try):
                    for h in tr.handlers:
                        if any(isinstance(x, ast.Return) for x in ast.walk(h)):
                            malos.append(f"{m}.{nom}:{h.lineno}")
        return malos

    _gens = generadores(ARBOLES)
    chk(f"A16 · AST: los generadores de ID que mira la red ({len(_gens)}) — al menos 30", len(_gens) >= 30, len(_gens))
    _dev = devuelven_en_except(ARBOLES)
    chk("A16 · AST: ningún generador de ID devuelve desde un `except` (daba el «0001» o el de la caché)", not _dev, _dev)
    _sonda = {"sonda": ast.parse("def _next_id():\n    try:\n        x = leer()\n    except Exception:\n"
                                 "        return 'X-0001'\n    return x\n")}
    chk("…y la red SABE verlo (sonda mala: un `return 'X-0001'` en el except)", devuelven_en_except(_sonda) == ["sonda._next_id:4"],
        devuelven_en_except(_sonda))
    chk("…y reconoce a un generador por lo que HACE (`quotes._id_libre`, con otro nombre)", ("quotes", "_id_libre") in _gens,
        sorted(k for k in _gens if k[0] == "quotes"))
    _sonda = {"sonda": ast.parse("def _id_libre(mx):\n    try:\n        return hojas.siguiente_id_libre('X-', mx)\n"
                                 "    except Exception:\n        return 'X-%04d' % (mx + 1)\n")}
    chk("…y la red lo ve aunque el nombre no case (sonda mala: `_id_libre` con su ID desde el except)",
        devuelven_en_except(_sonda) == ["sonda._id_libre:4"], devuelven_en_except(_sonda))

    # Red AST 2: toda llamada a un generador que LEE va dentro de un `try` que captura `SinIDs` (o Exception) y sale
    def leen(arboles):
        gens = generadores(arboles)
        lee = {k for k, f in gens.items() if any(isinstance(n, ast.Attribute) and n.attr in ("filas_para_id", "valores_para_id")
                                                 for n in ast.walk(f))}
        cambio = True
        while cambio:
            cambio = False
            for k, f in gens.items():
                if k in lee:
                    continue
                if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and (k[0], n.func.id) in lee
                       for n in ast.walk(f)):
                    lee.add(k)
                    cambio = True
        return lee

    def _captura(h):
        if h.type is None:
            return True
        tipos = h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]
        return any((x.attr if isinstance(x, ast.Attribute) else getattr(x, "id", "")) in ("SinIDs", "Exception",
                                                                                           "BaseException") for x in tipos)

    def _sale(h):
        return any(isinstance(n, (ast.Return, ast.Raise)) for s in h.body for n in ast.walk(s))

    def sin_proteger(arboles):
        lee = leen(arboles)
        nombres = {n for _m, n in lee}
        malas = []
        for m, a in arboles.items():
            pp = _padres(a)
            for c in ast.walk(a):
                if not isinstance(c, ast.Call):
                    continue
                fn = c.func
                nom = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
                if nom not in nombres or (isinstance(fn, ast.Name) and (m, nom) not in lee):
                    continue
                x, dentro = c, None
                while x in pp:
                    x = pp[x]
                    if isinstance(x, ast.FunctionDef):
                        dentro = x
                        break
                if dentro is not None and (m, dentro.name) in lee:
                    continue                     # un generador que llama a otro: que lance es lo que se quiere
                x, ok = c, False
                while x in pp:
                    px = pp[x]
                    if isinstance(px, ast.Try) and x in px.body and any(_captura(h) and _sale(h) for h in px.handlers):
                        ok = True
                        break
                    if isinstance(px, ast.FunctionDef):
                        break
                    x = px
                if not ok:
                    malas.append(f"{m}:{c.lineno} {nom}()")
        return malas

    _lee = leen(ARBOLES)
    chk(f"A16 · AST: los generadores que LEEN la hoja ({len(_lee)}) — al menos 18", len(_lee) >= 18, sorted(_lee))
    _sp = sin_proteger(ARBOLES)
    chk("A16 · AST: toda llamada a uno que lee va en un `try` que captura `SinIDs` y sale (el alta no sigue sin ID)",
        not _sp, _sp)
    _sonda = {"sonda": ast.parse("def _next_id():\n    return hojas.valores_para_id(w)\n"
                                 "def crear():\n    n = _next_id()\n    w.append_row([n])\n")}
    chk("…y la red SABE verlo (sonda mala: un alta que llama al generador sin `try`)",
        sin_proteger(_sonda) == ["sonda:4 _next_id()"], sin_proteger(_sonda))

    # ════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("2. D3 · el cerrojo y la reserva")
    _w1, _w1b = HojaViva("Hoja-A", ["ID"]), HojaViva("Hoja-A", ["ID"])
    chk("dos objetos de la MISMA hoja (libro + título) comparten cerrojo",
        hojas._clave_cerrojo(_w1) == hojas._clave_cerrojo(_w1b) == ("LIBRO-V768", "Hoja-A"), hojas._clave_cerrojo(_w1))
    _reent = False
    with hojas.cerrojo(_w1):
        with hojas.cerrojo(_w1b):
            _reent = True
    chk("reentrante: la misma pasada puede volver a entrar", _reent)
    hojas.CERROJO_S = 0.3
    _tomado, _soltar = threading.Event(), threading.Event()

    def _retiene():
        with hojas.cerrojo(_w1):
            _tomado.set()
            _soltar.wait(5)
    _th = threading.Thread(target=_retiene, daemon=True)
    _th.start()
    _tomado.wait(3)
    _t0 = time.time()
    try:
        with hojas.cerrojo(_w1b):
            _r = "entró"
    except hojas.HojaOcupada as e:
        _r = str(e)
    _dt = time.time() - _t0
    _soltar.set()
    _th.join(5)
    chk("otra escritura que no suelta la hoja en `CERROJO_S`: `HojaOcupada` («…still being saved…»), no escribe a ciegas",
        _r == "Another change to the same sheet is still being saved. Try again in a minute." and _dt < 3, (_r, _dt))
    _libre = False
    with hojas.cerrojo(_w1):
        _libre = True
    chk("…y al soltarla, libre otra vez", _libre)

    # `cerrojos` en órdenes opuestos: con un paso que obliga a cruzarse tras el PRIMER cerrojo de cada hilo
    _wa, _wb = HojaViva("H-1", ["ID"]), HojaViva("H-2", ["ID"])
    _loc = threading.local()
    _bar = threading.Barrier(2, timeout=1.0)
    _tomar0 = _G[(hojas, "_tomar")]

    def _tomar_lento(clave):
        lk = _tomar0(clave)
        if threading.current_thread().name in ("O1", "O2") and not getattr(_loc, "hecho", False):
            _loc.hecho = True
            try:
                _bar.wait()
            except threading.BrokenBarrierError:
                pass
        return lk

    def _cruce(a, b, uno_a_uno):
        res = {}

        def corre(n, x, y):
            try:
                if uno_a_uno:
                    with hojas.cerrojo(x):
                        with hojas.cerrojo(y):
                            res[n] = "ok"
                else:
                    with hojas.cerrojos(x, y):
                        res[n] = "ok"
            except hojas.HojaOcupada:
                res[n] = "HojaOcupada"
        hojas._tomar = _tomar_lento
        hojas.CERROJO_S = 3
        try:
            o1 = threading.Thread(target=corre, args=("O1", a, b), name="O1", daemon=True)
            o2 = threading.Thread(target=corre, args=("O2", b, a), name="O2", daemon=True)
            o1.start()
            o2.start()
            o1.join(12)
            o2.join(12)
        finally:
            hojas._tomar = _tomar0
            hojas.CERROJO_S = _G[(hojas, "CERROJO_S")]
        return res
    _bar = threading.Barrier(2, timeout=1.0)
    _loc = threading.local()
    _rs = _cruce(_wa, _wb, uno_a_uno=False)
    chk("`cerrojos(a, b)` y `cerrojos(b, a)` a la vez: los dos terminan (siempre en el MISMO orden, sin abrazo mortal)",
        _rs == {"O1": "ok", "O2": "ok"}, _rs)
    _bar = threading.Barrier(2, timeout=1.0)
    _loc = threading.local()
    _rs = _cruce(_wa, _wb, uno_a_uno=True)
    chk("…y la prueba SABE verlo (sonda: uno a uno en órdenes opuestos SÍ se abrazan → `HojaOcupada`)",
        "HojaOcupada" in _rs.values(), _rs)

    _we = HojaViva(PS.SHEET, ["ID"])
    with hojas.en_curso(_we, ("prestart", "PRJ-1", "2026-12-20")) as _a:
        with hojas.en_curso(HojaViva(PS.SHEET, ["ID"]), ("prestart", "PRJ-1", "2026-12-20")) as _b:
            pass
        with hojas.en_curso(_we, ("prestart", "PRJ-2", "2026-12-20")) as _c:
            pass
    with hojas.en_curso(_we, ("prestart", "PRJ-1", "2026-12-20")) as _d:
        pass
    try:
        with hojas.en_curso(_we, ("k",)) as _e1:
            raise ValueError("x")
    except ValueError:
        pass
    with hojas.en_curso(_we, ("k",)) as _e2:
        pass
    chk("`en_curso`: aparta la clave (True), la misma en curso → False, otra → True, al salir (o con un error) se suelta",
        (_a, _b, _c, _d, _e1, _e2) == (True, False, True, True, True, True), (_a, _b, _c, _d, _e1, _e2))

    # ── Redes estáticas de D3 ──
    _BORRAN = {"auth", "chat_memoria", "credentials", "daily_log", "expenses", "falsecar", "inventory", "library",
               "manuals", "projects", "rails", "tareas"}       # v777 · «roster» ya no borra filas (el catálogo TRB, fuera)
    _borran = {m for m, a in ARBOLES.items() if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                                                    and n.func.attr in ("delete_rows", "borrar_de", "borrar_filas")
                                                    for n in ast.walk(a))}        # v779 · por tramos (`hojas.borrar_filas`)
    chk("D3 · los módulos que BORRAN filas son los conocidos (uno nuevo: sus escrituras por posición, al cerrojo)",
        _borran == _BORRAN, sorted(_borran ^ _BORRAN))
    _ESC = {"delete_rows", "update_cell", "batch_update", "update_cells", "update"}
    _LEE = {"get_all_records", "get_all_values", "col_values", "row_values", "find", "findall", "cell", "acell"}

    def _with_cerrojo(w):
        out = set()
        for it in w.items:
            c = it.context_expr
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in ("cerrojo", "cerrojos"):
                out |= {x.id for x in c.args if isinstance(x, ast.Name)}
        return out

    def _lee_v(c, v):
        f = c.func
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == v and f.attr in _LEE:
            return True
        nom = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
        if nom in _ESC or nom in ("cerrojo", "cerrojos", "append_row", "append_rows", "en_curso"):
            return False
        return any(isinstance(x, ast.Name) and x.id == v for x in c.args)

    def posicionales_fuera(arboles, mods):
        malas, n = [], 0
        for m in sorted(mods):
            a = arboles[m]
            pp = _padres(a)
            for c in ast.walk(a):
                if not (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in _ESC):
                    continue
                if c.func.attr == "update" and ((c.args and isinstance(c.args[0], (ast.Dict, ast.DictComp)))
                                                or (not c.args and not any(k.arg in ("range_name", "values")
                                                                           for k in c.keywords))):
                    continue                     # `dict.update`, no una hoja
                if not isinstance(c.func.value, ast.Name):
                    malas.append(f"{m}:{c.lineno} escribe en algo que no es un nombre")
                    continue
                n += 1
                v = c.func.value.id
                x, wc = c, None
                while x in pp:
                    x = pp[x]
                    if isinstance(x, ast.With) and v in _with_cerrojo(x):
                        wc = x
                        break
                    if isinstance(x, ast.FunctionDef):
                        break
                if wc is None:
                    malas.append(f"{m}:{c.lineno} {v}.{c.func.attr} SIN el cerrojo de {v}")
                    continue
                if not [y for s in wc.body for y in ast.walk(s) if isinstance(y, ast.Call) and _lee_v(y, v)
                        and y.lineno <= c.lineno]:
                    malas.append(f"{m}:{c.lineno} {v}.{c.func.attr} sin LEER {v} dentro del cerrojo")
        return malas, n

    _mods = _borran | {"stage_progress", "invoices"}
    _pf, _npf = posicionales_fuera(ARBOLES, _mods)
    chk(f"D3 · AST: en las hojas con borrados (+ el avance por etapa y las facturas), las {_npf} escrituras por posición "
        "van dentro del cerrojo de SU hoja y con su lectura delante", not _pf and _npf >= 55, (_npf, _pf))        # v779 · 57: tres borrados fila a fila son ahora `hojas.borrar_de`
    _sonda = {"s": ast.parse("def malo(w):\n    r = w.get_all_records()\n    w.delete_rows(3)\n"
                             "def malo2(w):\n    with hojas.cerrojo(w):\n        w.update_cell(2, 3, 'x')\n"
                             "def bueno(w):\n    with hojas.cerrojo(w):\n        r = w.get_all_records()\n"
                             "        w.update_cell(2, 3, 'x')\n")}
    _ps, _ = posicionales_fuera(_sonda, {"s"})
    chk("…y la red SABE verlo (sonda: sin cerrojo, y con cerrojo pero sin leer; la buena no sale)",
        _ps == ["s:3 w.delete_rows SIN el cerrojo de w", "s:6 w.update_cell sin LEER w dentro del cerrojo"], _ps)

    _esc_mal = []
    for m, a in ARBOLES.items():
        pp = _padres(a)
        for c in ast.walk(a):
            if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "escribir"
                    and isinstance(c.func.value, ast.Name) and c.func.value.id == "hojas"):
                _hs = {e.elts[0].id for arg in c.args if isinstance(arg, ast.List) for e in arg.elts
                       if isinstance(e, ast.Tuple) and isinstance(e.elts[0], ast.Name)}
                x, _en = c, set()
                while x in pp:
                    x = pp[x]
                    if isinstance(x, ast.With):
                        _en |= _with_cerrojo(x)
                    if isinstance(x, ast.FunctionDef):
                        break
                if not _hs or not _hs <= _en:
                    _esc_mal.append(f"{m}:{c.lineno} {sorted(_hs)} fuera de {sorted(_en)}")
    chk("D3 · `hojas.escribir` (varias hojas en una llamada), con TODAS sus hojas en sus `cerrojos`", not _esc_mal, _esc_mal)

    def anidados(arboles):
        def es_cerrojo(n):
            return isinstance(n, ast.With) and any(isinstance(it.context_expr, ast.Call)
                                                   and isinstance(it.context_expr.func, ast.Attribute)
                                                   and it.context_expr.func.attr in ("cerrojo", "cerrojos")
                                                   for it in n.items)
        alias = {}
        for m, a in arboles.items():
            al = {}
            for n in ast.walk(a):
                if isinstance(n, ast.ImportFrom) and n.module == "core":
                    for x in n.names:
                        al[x.asname or x.name] = x.name
            alias[m] = al
        fns = {}
        for m, a in arboles.items():
            for n in ast.walk(a):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fns.setdefault((m, n.name), n)

        def llamadas(m, nodo):
            out = set()
            for c in ast.walk(nodo):
                if not isinstance(c, ast.Call):
                    continue
                f = c.func
                if isinstance(f, ast.Name) and (m, f.id) in fns:
                    out.add((m, f.id))
                elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                    mm = alias[m].get(f.value.id)
                    if mm and (mm, f.attr) in fns:
                        out.add((mm, f.attr))
            return out
        toma = {k for k, n in fns.items() if any(es_cerrojo(x) for x in ast.walk(n))}
        grafo = {k: llamadas(k[0], n) for k, n in fns.items()}
        cambio = True
        while cambio:
            cambio = False
            for k, ll in grafo.items():
                if k not in toma and ll & toma:
                    toma.add(k)
                    cambio = True
        malos = []
        for (m, nom), n in sorted(fns.items()):
            for w in [x for x in ast.walk(n) if es_cerrojo(x)]:
                dentro = set()
                for s in w.body:
                    dentro |= llamadas(m, s)
                if dentro & toma:
                    malos.append(f"{m}.{nom} → {sorted(dentro & toma)}")
        return malos, len(toma)

    _an, _nt = anidados(ARBOLES)
    chk(f"D3 · AST: ninguna de las {_nt} funciones que cogen un cerrojo (directo o no) se llama DENTRO de otro "
        "(dos pasadas que cogen dos hojas al revés se quedarían esperando)", not _an and _nt >= 250, (_nt, _an))
    _sonda = {"m1": ast.parse("from core import hojas\ndef f(w):\n    with hojas.cerrojo(w):\n        g(w)\n"
                              "def g(w):\n    with hojas.cerrojo(w):\n        pass\n")}
    chk("…y la red SABE verlo (sonda: una función con cerrojo llamada dentro de otro)",
        anidados(_sonda)[0] == ["m1.f → [('m1', 'g')]"], anidados(_sonda)[0])

    # Las altas que comprueban «ya está» o numeran: el alta, dentro de su guarda (cerrojo, cerrojos o en_curso)
    _ALTAS = ["agente_memoria.aprender", "agente_memoria.poner_regla", "ausencias.solicitar", "auth.add_group",
              "auth.add_user", "chat_memoria.guardar", "claims.crear_variacion", "claims.crear_reclamacion",
              "claims.crear_liberacion", "clientes.create_cliente", "falsecar.submit", "inventory.add_categoria",
              "invoices.create_factura", "library.add_modelo", "payroll.saldar_horas", "payroll.generar",
              "prestart.submit", "projects.create_grouping", "projects.add_activity", "projects.add_revision",
              "projects.make_current", "quotes.crear", "rails.add_riel", "resumen_envio.suscribir",
              "roster.cambiar_persona", "roster.autopoblar_proyecto", "roster.anadir_trabajo",
              "stage_progress.acreditar", "tareas.crear", "tareas.comentar", "timeclock.clock_in",
              "timeclock.anadir_jornada", "xero.completar_conexion"]

    def altas_fuera(arboles, nombres):
        malas = []
        for spec in nombres:
            m, fn = spec.split(".")
            a = arboles[m]
            pp = _padres(a)
            f = next((n for n in ast.walk(a) if isinstance(n, ast.FunctionDef) and n.name == fn), None)
            if f is None:
                malas.append(spec + " no existe")
                continue
            altas = [n for n in ast.walk(f) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                     and n.func.attr in ("append_row", "append_rows")]
            if not altas:
                malas.append(spec + " sin alta")
            for al in altas:
                x, ok = al, False
                while x in pp and x is not f:
                    x = pp[x]
                    if isinstance(x, ast.With) and any(isinstance(it.context_expr, ast.Call)
                                                       and isinstance(it.context_expr.func, ast.Attribute)
                                                       and it.context_expr.func.attr in ("cerrojo", "cerrojos", "en_curso")
                                                       for it in x.items):
                        ok = True
                        break
                if not ok:
                    malas.append(f"{spec}:{al.lineno}")
        return malas

    _af = altas_fuera(ARBOLES, _ALTAS)
    chk(f"D3 · AST: las {len(_ALTAS)} altas que comprueban «ya está» o dan un número sin reserva (la de la factura, la "
        "cotización y su versión, la certificación, la actividad, la revisión, la memoria) escriben DENTRO de su guarda",
        not _af, _af)
    _PAL = re.compile(r"already|exists|identical|same |duplicate|repeated|twice|overlap", re.I)
    _otras = []
    for m, a in ARBOLES.items():
        if m.endswith("_ui"):
            continue
        for f in ast.walk(a):
            if not isinstance(f, ast.FunctionDef) or f"{m}.{f.name}" in _ALTAS:
                continue
            if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("append_row",
                                                                                                    "append_rows")
                   for n in ast.walk(f)) and any(isinstance(n, ast.Constant) and isinstance(n.value, str)
                                                and _PAL.search(n.value) for n in ast.walk(f)):
                _otras.append(f"{m}.{f.name}")
    chk("…y ninguna OTRA función con un alta y un «already/exists/overlap…» fuera de esa lista (una nueva: a la lista, "
        "con su guarda)", not _otras, _otras)
    _sonda = {"s": ast.parse("def crear(w):\n    if ya():\n        return 'already'\n    w.append_row([1])\n")}
    chk("…y la red SABE verlo (sonda: un alta sin guarda)", altas_fuera(_sonda, ["s.crear"]) == ["s.crear:4"],
        altas_fuera(_sonda, ["s.crear"]))

    # ════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("3. D3 · con hilos: el cruce que Codex vio, provocado")
    # ACL05 · retirar un parte (L1) mientras se revisa otro (L3)
    _HD = DL.HEADERS

    def _partes():
        return HojaViva(DL.SHEET, _HD, [fila(_HD, {"ID": "L1", "Group": "G", "ProjectID": "PRJ-1", "Date": "2026-12-20",
                                                    "Author": "ana", "Text": "a"}),
                                        fila(_HD, {"ID": "L2", "Group": "G", "ProjectID": "PRJ-1", "Date": "2026-12-20",
                                                   "Author": "ben", "Text": "b"}),
                                        fila(_HD, {"ID": "L3", "Group": "G", "ProjectID": "PRJ-1", "Date": "2026-12-20",
                                                   "Author": "cai", "Text": "c"})])
    _h = _partes()
    DL._ws = lambda: _h
    DL._invalidate = _nada
    _h.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: DL.marcar_revisado("L3", "cai", "[]"), lambda: DL.borrar("L1", "ana"), _h)
    chk("ACL05 · revisar L3 mientras se retira L1: L3 revisado, L2 NO, y ninguna fila basura (marcaba la de al lado)",
        _h.leyendo.is_set() and _r1 == (True, "Reviewed.") and _r2 == (True, "Daily log deleted.")
        and _h.col("ID") == ["L2", "L3"] and _h.de("L3", "Reviewed") == "2026-12-20 09:30:00"
        and _h.de("L2", "Reviewed") == "", (_r1, _r2, _h.filas))

    # AGL05 · dos bajas de agrupación a la vez (A y B; C se queda)
    def _agrup():
        return HojaViva(P.GROUPINGS_SHEET, P.GROUPINGS_HEADERS, [["AGR-A", "G", "A", ""], ["AGR-B", "G", "B", ""],
                                                                  ["AGR-C", "G", "C", ""]])
    P.list_projects = lambda *a, **k: []
    P._invalidate = _nada
    for _k, _que in ((1, "la fila se vuelve a buscar bajo el cerrojo"), (2, "la búsqueda y el borrado, juntos")):
        _h = _agrup()
        P._groupings_ws = (lambda hh: (lambda: (hh, None)))(_h)
        _h.pausas = [("T1", _k, 1.0)]
        _r1, _r2 = a_la_vez(lambda: P.delete_grouping("AGR-B", "G"), lambda: P.delete_grouping("AGR-A", "G"), _h)
        chk(f"AGL05 · borrar B y A a la vez ({_que}): queda C (borraba A y C)",
            _h.leyendo.is_set() and _r1[0] and _r2[0] and _h.col("ID") == ["AGR-C"], (_k, _r1, _r2, _h.filas))

    # Cobros: la marca, dos a la vez, quitar con su índice
    _HF = I.FACTURAS_HEADERS

    def _factura(cob="0", cobros="[]"):
        return HojaViva(I.FACTURAS_SHEET, _HF, [fila(_HF, {"ID": "FAC-1", "Group": "G", "Number": "0042", "Total": "100",
                                                           "Collected": cob, "CollectionsJSON": cobros,
                                                           "ExpiryDate": "2027-01-30", "Status": "emitida"})])
    I._invalidate = _nada
    I._rastro = _nada
    _viejo = {"ID": "FAC-1", "Group": "G", "Number": "0042", "Total": "100", "Collected": "0", "CollectionsJSON": "[]",
              "ExpiryDate": "2027-01-30", "Status": "emitida"}
    I.get_factura = lambda fid: dict(_viejo)            # la caché, atrasada a propósito: nada debe decidir con ella
    I.list_facturas = lambda *a, **k: [dict(_viejo)]
    _h = _factura()
    I._ws = lambda: (_h, None)
    _c1 = I.registrar_cobro("FAC-1", 30, "2026-12-20", marca="M1")
    _c2 = I.registrar_cobro("FAC-1", 30, "2026-12-20", marca="M1")
    _cobs = json.loads(_h.de("FAC-1", "CollectionsJSON"))
    chk("ABL03 · el reintento con la MISMA marca (la escritura llegó y la respuesta no): no se suma otra vez",
        _c1 == (True, "Payment recorded.")
        and _c2 == (True, "That payment was already recorded: it was not added again.")
        and float(_h.de("FAC-1", "Collected")) == 30.0 and len(_cobs) == 1 and _cobs[0].get("marca") == "M1",
        (_c1, _c2, _h.filas))
    _c3 = I.registrar_cobro("FAC-1", 30, "2026-12-20", marca="M2")
    chk("…otro cobro (otra marca) sí se suma: 60", _c3 == (True, "Payment recorded.")
        and float(_h.de("FAC-1", "Collected")) == 60.0 and len(json.loads(_h.de("FAC-1", "CollectionsJSON"))) == 2,
        (_c3, _h.filas))
    _h = _factura()
    I._ws = lambda: (_h, None)
    _h.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: I.registrar_cobro("FAC-1", 30, "2026-12-20", marca="MA"),
                        lambda: I.registrar_cobro("FAC-1", 30, "2026-12-20", marca="MB"), _h)
    chk("dos cobros de 30 a la vez: 60 y los dos en el historial (el segundo partía del mismo saldo y pisaba al primero)",
        _h.leyendo.is_set() and _r1[0] and _r2[0] and float(_h.de("FAC-1", "Collected")) == 60.0
        and len(json.loads(_h.de("FAC-1", "CollectionsJSON"))) == 2, (_r1, _r2, _h.filas))

    _h = _factura("60", json.dumps([{"fecha": "2026-12-19", "monto": 30}, {"fecha": "2026-12-20", "monto": 30}]))
    I._ws = lambda: (_h, None)
    _q1 = I.quitar_ultimo_cobro("FAC-1", "Bobo", indice=1)
    _q2 = I.quitar_ultimo_cobro("FAC-1", "Bobo", indice=1)
    _cobs = json.loads(_h.de("FAC-1", "CollectionsJSON"))
    chk("quitar el cobro 1 (lo cobrado, de la lectura FRESCA: la caché decía 0): 30, con su contrapartida",
        _q1 == (True, "Payment of $30.00 removed.") and float(_h.de("FAC-1", "Collected")) == 30.0 and len(_cobs) == 3
        and _cobs[-1].get("origen") == I.QUITADO and _cobs[-1].get("quita") == 1, (_q1, _h.filas))
    chk("…el reintento con el mismo índice no quita OTRO", _q2 == (True, "That payment was already removed: nothing else "
                                                                    "was removed.")
        and float(_h.de("FAC-1", "Collected")) == 30.0 and len(json.loads(_h.de("FAC-1", "CollectionsJSON"))) == 3,
        (_q2, _h.filas))
    _q3 = I.quitar_ultimo_cobro("FAC-1", "Bobo", indice=5)
    chk("…y si el último ya no es el que se vio, no se toca nada", _q3[0] is False and "changed since you looked" in _q3[1]
        and float(_h.de("FAC-1", "Collected")) == 30.0, (_q3, _h.filas))

    # Credenciales: los avisos se sellan por ID (otra pestaña borra una mientras se avisa)
    _HC = CR.HEADERS
    _h = HojaViva(CR.SHEET, _HC, [fila(_HC, {"ID": "CR-1", "User": "u1", "Group": "G", "Type": "White Card",
                                              "ExpiryDate": "2026-12-10"}),
                                  fila(_HC, {"ID": "CR-2", "User": "u2", "Group": "G", "Type": "First Aid",
                                             "ExpiryDate": "2028-01-01"}),
                                  fila(_HC, {"ID": "CR-3", "User": "u3", "Group": "G", "Type": "Forklift (LF)",
                                             "ExpiryDate": "2026-12-15"})])
    CR._ws = lambda: _h
    CR._invalidate = _nada
    auth.list_users = lambda *a, **k: []
    _borro = []

    def _avisa(d, subject, lines):
        if not _borro:
            with _h._mu:
                del _h.filas[1]                  # CR-2 sale de la hoja mientras se manda el primer aviso
            _borro.append(d)
        return {"email": True}
    notify.notify_user = _avisa
    _n = CR.notify_expiring("G")
    chk("los avisos de credenciales se sellan por su ID: CR-1 y CR-3 (sellaba la fila de debajo, o una basura)",
        _n == 2 and _h.col("ID") == ["CR-1", "CR-3"] and _h.de("CR-1", "LastNotice") == "2026-12-20"
        and _h.de("CR-3", "LastNotice") == "2026-12-20", (_n, _h.filas))

    # AAL05 · dos To-do iguales a la vez
    _h = HojaViva(TA.SHEET, TA.HEADERS)
    TA._ws = lambda: _h
    TA._invalidate = _nada
    TA._next_id = lambda recs: "TSK-%04d" % (len(recs) + 1)
    _h.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: TA.crear("PRJ-1", "G", "Buy bolts", "ana"),
                        lambda: TA.crear("PRJ-1", "G", "buy  bolts", "ben"), _h)
    chk("AAL05 · la misma tarea apuntada dos veces a la vez: UNA, y la otra «That task is already on the list.»",
        _h.leyendo.is_set() and len(_h.filas) == 1 and _r1 == (True, "TSK-0001")
        and _r2 == (False, "That task is already on the list."), (_r1, _r2, _h.filas))

    # Dos clientes iguales a la vez (la caché no los ve)
    _h = HojaViva(CL.CLIENTES_SHEET, CL.CLIENTES_HEADERS)
    CL._ws = lambda: (_h, None)
    CL._records = lambda: []
    CL._next_id = lambda: "CLI-%04d" % (len(_h.filas) + 1)
    _h.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: CL.create_cliente("G", "Acme Lifts"), lambda: CL.create_cliente("G", "acme  lifts"), _h)
    chk("el mismo cliente dado de alta dos veces a la vez: UNO (la comprobación de la caché los dejaba pasar)",
        _h.leyendo.is_set() and len(_h.filas) == 1 and _r1 == (True, "CLI-0001")
        and _r2 == (False, "A client with that name already exists in this group."), (_r1, _r2, _h.filas))

    # Dos variaciones a la vez: números distintos
    _hv = HojaViva(CLM.VARIACIONES, CLM.V_HEADERS)
    _hc = HojaViva(CLM.RECLAMACIONES, CLM.C_HEADERS)
    CLM._ws = lambda hoja, headers: {CLM.VARIACIONES: _hv, CLM.RECLAMACIONES: _hc}.get(hoja)
    _hv.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: CLM.crear_variacion("PRJ-1", "G", "Extra A", 100),
                        lambda: CLM.crear_variacion("PRJ-1", "G", "Extra B", 50), _hv)
    chk("dos variaciones a la vez: la 1 y la 2 (salían las dos con el 1)",
        _hv.leyendo.is_set() and _r1[0] and _r2[0] and sorted(_hv.col("Number")) == ["1", "2"]
        and len(set(_hv.col("ID"))) == 2, (_r1, _r2, _hv.filas))

    # Dos certificaciones a la vez: lo que decide el importe, el número y la fila, juntos
    _ib = CLM.C_HEADERS[13]

    def _calc(pid, grupo, pct=None, prj=None, ret_pct=None):
        ya = sum(float(r.get(_ib) or 0) for r in _hc.get_all_records() if r.get("ProjectID") == pid)
        b = round(100.0 - ya, 2)
        return {"hay_contrato": True, "bruto": b, "neto": b, "pct": 50, "contrato": 200, "variaciones": 0, "hecho": 100,
                "antes": ya, "retencion_pct": 0, "retencion": 0, "valor": 100, "menos_deposito": 0,
                "deposito": {"numeros": []}}
    CLM.calcular = _calc
    CLM.no_se_emite = lambda d: ""
    _facturas_emitidas = []
    CLM._emitir_factura = lambda *a, **k: (_facturas_emitidas.append(a), (True, "0099"))[1]
    CLM._nombre_obra = lambda *a, **k: "Obra"
    CLM._leer_fresco = _nada
    _hc.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: CLM.crear_reclamacion("PRJ-1", "G", 50), lambda: CLM.crear_reclamacion("PRJ-1", "G", 50),
                        _hc)
    chk("dos certificaciones a la vez: UNA (con su factura), y la otra «nothing new to claim» (facturaba dos veces)",
        _hc.leyendo.is_set() and len(_hc.filas) == 1 and len(_facturas_emitidas) == 1
        and sorted([_r1[0], _r2[0]]) == [False, True]
        and "There is nothing new to claim" in (_r2[1] if _r1[0] else _r1[1]), (_r1, _r2, _hc.filas))

    # El Pre-Start y el false car, APARTADOS mientras se guardan
    P.nombre_libre = lambda pid, f: f
    drive_store.is_available = lambda *a, **k: False
    _alarmas = []
    alerts.report_problem = lambda *a, **k: (_alarmas.append(a), (True, "ALR"))[1]
    prestart_pdf.generate_prestart_pdf = lambda d: b"%PDF-1.4 ps"
    falsecar_pdf.generate_pdf = lambda d: b"%PDF-1.4 fc"
    _hp = HojaViva(PS.SHEET, PS.HEADERS)
    PS._ws = lambda: _hp
    PS._records = lambda: []                            # la caché no ve nada
    PS._invalidate = _nada
    PS._next_id = lambda recs: "PS-%04d" % (len(recs) + 1)
    _dps = {"proyecto_id": "PRJ-1", "grupo": "G", "fecha": HOY, "gestor": True, "near_miss": "NO", "attendees": [],
            "facilitador": "Ana", "creado_por": "ana"}
    with hojas.en_curso(_hp, ("prestart", "PRJ-1", str(HOY))) as _ap:
        _r = PS.submit(dict(_dps))
    chk("Pre-Start: con la obra y el día EN CURSO (un doble envío), «…being recorded right now…» y nada más",
        _ap and not _r["ok"] and _r["error"].startswith("This Pre-Start is being recorded right now")
        and _r["pdf"] is None and not _hp.log, (_r, _hp.log))
    _r = PS.submit(dict(_dps))
    chk("…suelto: se guarda (y suelta la obra y el día al acabar)", _r["ok"] and _r["id"] == "PS-0001"
        and len(_hp.filas) == 1 and not _alarmas, (_r.get("error"), _hp.filas))
    _r = PS.submit(dict(_dps))
    chk("…y otro del mismo día con la caché sin verlo: lo para la hoja FRESCA (el aviso de «ya hay») sin PDF ni fila",
        not _r["ok"] and _r["ya_hay"] == "PS-0001" and _r["pdf"] is None and len(_hp.filas) == 1, (_r, _hp.filas))
    _hfc = HojaViva(FC.SHEET, FC.HEADERS)
    FC._ws = lambda: _hfc
    FC._invalidate = _nada
    FC._next_id = lambda recs: "FC-%04d" % (len(recs) + 1)
    _dfc = {"proyecto_id": "PRJ-1", "grupo": "G", "fecha": HOY, "gestor": True, "nombre": "Ana", "iniciales": "AA",
            "usuario": "ana", "resultados": {k: {"res": FC.PASA, "nota": ""} for k, _x in FC.CHECKS}}
    with hojas.en_curso(_hfc, ("falsecar", "PRJ-1", str(HOY))) as _ap:
        _r = FC.submit(dict(_dfc))
    chk("false car: con la obra y el día EN CURSO, «…being recorded right now…» y nada más",
        _ap and not _r["ok"] and _r["error"].startswith("This checklist is being recorded right now")
        and _r["pdf"] is None and not _hfc.log, (_r, _hfc.log))
    _r = FC.submit(dict(_dfc))
    _r2 = FC.submit(dict(_dfc))
    chk("…suelto: se guarda, y el segundo del día «already has the checklist»", _r["ok"] and len(_hfc.filas) == 1
        and not _r2["ok"] and _r2["error"] == "This project already has the checklist for that day.", (_r, _r2))

    # «Settle»: lo que se vio se comprueba, y dos a la vez no suman dos veces
    _HN = PR.NOMINAS_HEADERS

    def _colilla():
        return HojaViva(PR.NOMINAS_SHEET, _HN, [fila(_HN, {"ID": "NOM-1", "Group": "G", "User": "ana", "Name": "Ana",
                                                            "PeriodFrom": "2026-12-07", "PeriodTo": "2026-12-13",
                                                            "Hours": "8", "HourlyRate": "40", "Base": "320",
                                                            "ConceptsJSON": "[]", "Net": "320",
                                                            "Status": "pendiente"})])
    _hn = _colilla()
    PR._ws = lambda: (_hn, None)
    PR._records = lambda: columnas.canonizar(_hn.get_all_records())
    PR._invalidate = _nada
    _s = PR.saldar_horas("NOM-1", 2, "Bobo", 0.0, en_colilla=6.0)
    chk("«Settle» con lo que se vio distinto de lo de ahora (6 h vs 8): no añade nada y lo dice",
        _s == (False, "These hours were settled or changed since you looked: nothing was added. Check them and try "
                      "again.") and not _hn.log, (_s, _hn.log))
    _s = PR.saldar_horas("NOM-1", 2, "Bobo", 0.0, en_colilla=8.0)
    chk("…con lo mismo: suma (8 + 2 = 10 h)", _s[0] and float(_hn.de("NOM-1", "Hours")) == 10.0, (_s, _hn.filas))
    _hn = _colilla()
    PR._ws = lambda: (_hn, None)
    PR._records = lambda: columnas.canonizar(_hn.get_all_records())
    _hn.pausas = [("T1", 3, 1.0)]
    _r1, _r2 = a_la_vez(lambda: PR.saldar_horas("NOM-1", 2, "Bobo", 0.0, en_colilla=8.0),
                        lambda: PR.saldar_horas("NOM-1", 2, "Bobo", 0.0, en_colilla=8.0), _hn)
    chk("dos «Settle» de la misma colilla a la vez: UNO suma y el otro se para (sumaban los dos)",
        _hn.leyendo.is_set() and sorted([_r1[0], _r2[0]]) == [False, True]
        and float(_hn.de("NOM-1", "Hours")) == 10.0, (_r1, _r2, _hn.filas))

    # Las altas que comprobaban (o numeraban) con una lectura y escribían aparte: el mismo cruce, provocado
    _ha = HojaViva(AU.SHEET, AU.HEADERS)
    AU._ws = lambda: _ha
    AU._records = lambda: []                            # la caché no ve ninguna
    AU._invalidate = _nada
    AU.exceso = lambda *a, **k: 0
    AU._next_id = lambda recs: "AUS-%04d" % (len(recs) + 1)
    _ha.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: AU.solicitar("G", "ana", "Ana", AU.ENFERMEDAD, "2026-12-21", "2026-12-22"),
                        lambda: AU.solicitar("G", "ana", "Ana", AU.ENFERMEDAD, "2026-12-21", "2026-12-22"), _ha)
    chk("la misma ausencia enviada dos veces a la vez: UNA, y la otra «There is already an absence overlapping…» "
        "(salía dos veces y el saldo bajaba dos)",
        _ha.leyendo.is_set() and len(_ha.filas) == 1 and _r1 == (True, "AUS-0001") and _r2[0] is False
        and str(_r2[1]).startswith("There is already an absence overlapping those dates"), (_r1, _r2, _ha.filas))

    _hj = HojaViva("Timeclock", TC.HEADERS)
    TC._get_worksheet = lambda *a, **k: (_hj, None)
    TC._invalidate_records = _nada
    _e0, _s0 = datetime(2026, 12, 19, 8, 0), datetime(2026, 12, 19, 16, 0)
    _hj.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: TC.anadir_jornada("G", "ana", "Ana", _e0, _s0),
                        lambda: TC.anadir_jornada("G", "ana", "Ana", _e0, _s0), _hj)
    chk("el mismo día sin fichar añadido dos veces a la vez por la oficina: UNA jornada (se pagaba dos veces)",
        _hj.leyendo.is_set() and len(_hj.filas) == 1 and _r1 == (True, 8.0) and _r2[0] is False
        and "overlaps the workday entry from 08:00 to 16:00" in str(_r2[1]), (_r1, _r2, _hj.filas))

    _HA = P.ACTIVITIES_HEADERS
    _hact = HojaViva(P.ACTIVITIES_SHEET, _HA, [fila(_HA, {"ProjectID": "PRJ-1", "Order": "1", "Name": "Rails"}),
                                              fila(_HA, {"ProjectID": "PRJ-2", "Order": "7", "Name": "Doors"}),
                                              fila(_HA, {"ProjectID": "PRJ-1", "Order": "2", "Name": "Car"})])
    P._activities_ws = lambda: (_hact, None)
    P._recompute_project_avance = _nada
    P.list_activities = lambda *a, **k: [{"ProjectID": "PRJ-1", "Order": "1"}, {"ProjectID": "PRJ-1", "Order": "2"}]
    _hact.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: P.add_activity("PRJ-1", "Paint"), lambda: P.add_activity("PRJ-1", "Clean"), _hact)
    _ords = sorted(int(f[_HA.index("Order")]) for f in _hact.filas if f[0] == "PRJ-1")
    chk("dos actividades añadidas a la vez: Orden 3 y 4, leído de la hoja FRESCA (salían las dos con el mismo, que es "
        "la llave de la actividad; el 7 de otra obra no cuenta)",
        _hact.leyendo.is_set() and _r1[0] and _r2[0] and _ords == [1, 2, 3, 4], (_r1, _r2, _hact.filas))

    _HDC = P.DOCUMENTS_HEADERS
    _hdoc = HojaViva(P.DOCUMENTS_SHEET, _HDC, [fila(_HDC, {"ProjectID": "PRJ-1", "Name": "plan.pdf", "Type": "otro",
                                                           "DriveID": "D-A", "UploadedBy": "Bobo",
                                                           "Date": "2026-12-01 10:00:00"})])
    P._documents_ws = lambda: (_hdoc, None)
    _hdoc.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: P.add_revision("PRJ-1", "D-A", "plan B.pdf", "otro", "D-B", "Bobo"),
                        lambda: P.add_revision("PRJ-1", "D-A", "plan C.pdf", "otro", "D-C", "Bobo"), _hdoc)
    _revs = sorted(f[_HDC.index("Rev")] for f in _hdoc.filas[1:])
    chk("dos revisiones del mismo documento a la vez: la B y la C (salían las dos «B»)",
        _hdoc.leyendo.is_set() and sorted([_r1, _r2]) == [(True, "B"), (True, "C")] and _revs == ["B", "C"],
        (_r1, _r2, _hdoc.filas))

    _hre = HojaViva(RE.SHEET, RE.HEADERS)
    RE._ws = lambda: _hre
    RE._invalidate = _nada
    _hre.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: RE.suscribir("G", "ana", "en"), lambda: RE.suscribir("G", "ana", "en"), _hre)
    chk("«Every morning too» con un doble toque: UNA fila de esa persona (eran dos, y dos correos cada mañana)",
        _hre.leyendo.is_set() and _r1[0] and _r2[0] and len(_hre.filas) == 1, (_r1, _r2, _hre.filas))

    _HME = AM.HEADERS
    _hme = HojaViva(AM.SHEET, _HME, [fila(_HME, {"ID": "MEM-0001", "Phrase": "fixed the rails", "Activity": "A1",
                                                 "Kind": AM.APRENDIDA, "Confirmed": "1", "Rejected": "0",
                                                 "Group": "G"})])
    AM._ws = lambda: _hme
    AM._invalidate = _nada
    _hme.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: AM.aprender([("fixed the rails", "A1", 1, 0)], "G", "ana", "L1"),
                        lambda: AM.aprender([("fixed the rails", "A1", 1, 0), ("hung the doors", "A2", 1, 0)],
                                            "G", "ben", "L2"), _hme)
    chk("dos partes confirmados a la vez: la cuenta suma los DOS (1 + 1 + 1 = 3; se perdía uno) y la lección nueva "
        "sale UNA vez, MEM-0002",
        _hme.leyendo.is_set() and _r1 == (True, 1) and _r2 == (True, 2)
        and _hme.de("MEM-0001", "Confirmed") == "3" and _hme.col("ID") == ["MEM-0001", "MEM-0002"], (_hme.filas,))

    _hfa = HojaViva(I.FACTURAS_SHEET, I.FACTURAS_HEADERS)
    I._ws = lambda: (_hfa, None)
    I._next_id = lambda: "FAC-%04d" % (len(_hfa.filas) + 1)
    _hfa.pausas = [("T1", 1, 1.0)]
    _lin = [{"concepto": "Service", "importe": 100}]
    _r1, _r2 = a_la_vez(lambda: I.create_factura("G", "CLI-1", "Acme", _lin),
                        lambda: I.create_factura("G", "CLI-1", "Acme", _lin), _hfa)
    chk("dos facturas emitidas a la vez: la 0001 y la 0002 (el NÚMERO no tiene reserva: salían las dos 0001, y Xero "
        "rechaza la repetida)",
        _hfa.leyendo.is_set() and _r1[0] and _r2[0] and sorted(_hfa.col("Number")) == ["0001", "0002"],
        (_r1, _r2, _hfa.filas))

    _HQ = Q.HEADERS
    _hq = HojaViva(Q.SHEET, _HQ)
    Q._ws = lambda: _hq
    Q._invalidate = _nada
    Q._id_libre = lambda mx: "COT-%04d" % (mx + 1)
    _lq = [{"concepto": "Service", "cantidad": 1, "precio_total": 100, "costo_total": 50, "horas": 0}]
    _hq.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: Q.crear("G", "CLI-1", "Acme", _lq, 10), lambda: Q.crear("G", "CLI-1", "Acme", _lq, 10),
                        _hq)
    chk("dos cotizaciones a la vez: la 0001 y la 0002 (salían las dos 0001)",
        _hq.leyendo.is_set() and _r1[0] and _r2[0] and sorted(_hq.col("Number")) == ["0001", "0002"],
        (_r1, _r2, _hq.filas))
    _hq = HojaViva(Q.SHEET, _HQ, [fila(_HQ, {"ID": "COT-0001", "Group": "G", "ClientID": "CLI-1", "ClientName": "Acme",
                                             "Number": "0001", "LinesJSON": json.dumps(_lq), "TaxPct": "10",
                                             "Status": Q.BORRADOR, "Version": "1"})])
    Q.get_cotizacion = lambda cid: dict(zip(_HQ, _hq.filas[0]))
    CL.get_cliente = lambda cid: {}
    _hq.pausas = [("T1", 1, 1.0)]
    _r1, _r2 = a_la_vez(lambda: Q.nueva_version("COT-0001", "Bobo"), lambda: Q.nueva_version("COT-0001", "Bobo"), _hq)
    _vers = sorted((f[_HQ.index("Number")], f[_HQ.index("Version")]) for f in _hq.filas[1:])
    chk("sacar la versión nueva de la 0001 dos veces a la vez: la v2 y la v3, con el MISMO número (salían dos «v2»)",
        _hq.leyendo.is_set() and _r1[0] and _r2[0] and _vers == [("0001", "2"), ("0001", "3")], (_r1, _r2, _hq.filas))

    # ════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("4. A17 · los casos de Codex")
    _HM = INV.MOV_HEADERS
    chk("AHL05 · `_motivo_de`: perdido → reactivado → (la baja de ahora sin historial) = «» (decía «Lost»)",
        INV._motivo_de([{"Type": "written off", "Note": "Lost", "Created": "2026-12-01 10:00:00"},
                        {"Type": "reactivated", "Note": "", "Created": "2026-12-02 10:00:00"}]) == "")
    chk("…perdido → reactivado → vendido = «Sold», y en cualquier orden de lectura",
        INV._motivo_de([{"Type": "written off", "Note": "Sold", "Created": "2026-12-03 10:00:00"},
                        {"Type": "written off", "Note": "Lost", "Created": "2026-12-01 10:00:00"},
                        {"Type": "reactivated", "Note": "", "Created": "2026-12-02 10:00:00"}]) == "Sold")
    chk("…una baja sola = su motivo", INV._motivo_de([{"Type": "written off", "Note": " Lost ",
                                                       "Created": "2026-12-01 10:00:00"}]) == "Lost")
    _hm = HojaViva(INV.MOV_SHEET, _HM, [fila(_HM, {"ID": "MOV-0001", "Group": "G", "AssetID": "ACT-1",
                                                   "Type": "written off", "Note": "Lost",
                                                   "Created": "2026-12-01 10:00:00"}),
                                        fila(_HM, {"ID": "MOV-0002", "Group": "G", "AssetID": "ACT-1",
                                                   "Type": "reactivated", "Created": "2026-12-02 10:00:00"})])
    INV._ws = lambda title: (_hm, None) if title == INV.MOV_SHEET else (None, "otra hoja")
    INV._invalidate = _nada
    INV._next_mov_id = lambda: "MOV-%04d" % (len(_hm.filas) + 1)
    INV.list_movimientos = lambda g=None, activo_id=None: [r for r in _hm.get_all_records()
                                                           if (g is None or r["Group"] == g)
                                                           and (activo_id is None or r["AssetID"] == activo_id)]
    INV.get_activo = lambda aid: {"ID": "ACT-1", "Group": "G", "Name": "Hoist", "Status": INV.BAJA, "Active": "NO",
                                  "Location": "Main store"}
    chk("AHL05 · la ficha del activo dado de baja otra vez (sin su historial): sin motivo", INV.motivo_baja("G", "ACT-1") == "")
    _b1 = INV.dar_de_baja("ACT-1", "G", "Sold", "Bobo")
    chk("…reintentar la baja APUNTA el motivo («The write-off was already done: its reason is recorded now.»)",
        _b1 == (True, "The write-off was already done: its reason is recorded now.") and len(_hm.filas) == 3
        and _hm.filas[-1][_HM.index("Type")] == "written off" and _hm.filas[-1][_HM.index("Note")] == "Sold"
        and INV.motivo_baja("G", "ACT-1") == "Sold", (_b1, _hm.filas))
    _b2 = INV.dar_de_baja("ACT-1", "G", "Other", "Bobo")
    _b3 = INV.anotar_motivo_baja("ACT-1", "G", "Other", "Bobo")
    chk("…y con el motivo ya puesto: «already written off», y apuntarlo otra vez «already has its reason» (sin escribir)",
        _b2 == (False, "This asset is already written off.")
        and _b3 == (False, "This write-off already has its reason.") and len(_hm.filas) == 3, (_b2, _b3, _hm.filas))

    # AHL02 · quitar una categoría: un intento cortado a medias y el reintento → las etiquetas de TODOS los movidos
    ETQ = r'''
import streamlit as st
from core import inventory_ui as IU, inventory as INV
_E = st.session_state.setdefault("_EST", {"uso": ["ACT-1", "ACT-2", "ACT-3"], "intento": 0})
INV.categorias = lambda g: ["Consumable", "Tool", "C5 Lifting gear"]
INV.categorias_propias = lambda g: ["C5 Lifting gear"]
INV.en_uso_categoria = lambda g, c: [{"ID": x} for x in _E["uso"]] if c == "C5 Lifting gear" else []
def _del(g, c, mover_a=""):
    _E["intento"] += 1
    if _E["intento"] == 1:
        _E["uso"] = ["ACT-3"]
        return False, "2 of 3 moved to Tool. Still in C5 Lifting gear: ACT-3. Try again."
    _E["uso"] = []
    return True, "Category deleted."
INV.del_categoria = _del
IU._etiquetas_nuevas = lambda g, et: st.session_state.setdefault("_ETQ", []).append(sorted(et.get("ids", [])))
IU._categorias_expander("G")
'''
    _at = AppTest.from_string(ETQ, default_timeout=60).run()
    _at.selectbox(key="inv_cat_del").set_value("C5 Lifting gear").run()
    _at.selectbox(key="inv_cat_dest").set_value("Tool").run()
    _at.button(key="inv_cat_delbtn").click().run()
    _mid = dict(_at.session_state["_inv_cat_movidos"]) if "_inv_cat_movidos" in _at.session_state else {}
    _at.button(key="inv_cat_delbtn").click().run()
    _etq = _at.session_state["_ETQ"] if "_ETQ" in _at.session_state else []
    chk("AHL02 · tras el corte se recuerdan los movidos (ACT-1, ACT-2) de esa categoría",
        _mid == {"C5 Lifting gear": ["ACT-1", "ACT-2"]}, _mid)
    chk("…y al terminar, las etiquetas nuevas son de los TRES (salían solo las del reintento: ACT-3)",
        bool(_etq) and _etq[-1] == ["ACT-1", "ACT-2", "ACT-3"]
        and "C5 Lifting gear" not in dict(_at.session_state["_inv_cat_movidos"]), (_etq, _mid))

    # ADL05 · por el ID del cliente, con su nombre de hoy
    CL.list_clientes = lambda g, incluir_inactivos=False: [{"ID": "CLI-0001", "Name": "Acme Lifts Pty"},
                                                           {"ID": "CLI-0002", "Name": "Beta"},
                                                           {"ID": "CLI-0003", "Name": "Beta"}]
    _facs = [{"ClientID": "CLI-0001", "ClientName": "Acme Old Name", "Total": "110", "Collected": "0"},
             {"ClientID": "CLI-0001", "ClientName": "Acme Lifts Pty", "Total": "55", "Collected": "0"},
             {"ClientID": "", "ClientName": "acme lifts  pty", "Total": "10", "Collected": "0"},
             {"ClientID": "", "ClientName": "Beta", "Total": "7", "Collected": "0"},
             {"ClientID": "CLI-0002", "ClientName": "Beta", "Total": "20", "Collected": "0"},
             {"ClientID": "", "ClientName": "", "Total": "3", "Collected": "0"}]
    _pc = FI._por_cliente(_facs, "G")
    chk("ADL05 · Finance: el renombrado UNA vez con su nombre de hoy (175 = 110 + 55 + 10 de una sin ID cuyo nombre es de "
        "una sola ficha); la «Beta» sin ID NO se une a la CLI-0002 (hay dos fichas «Beta»: sería adivinar); sin cliente, "
        "«(no client)»",
        _pc == [("Acme Lifts Pty", 175.0), ("Beta", 20.0), ("Beta", 7.0), ("(no client)", 3.0)], _pc)
    I.list_facturas = lambda *a, **k: [dict(f, Status="emitida", ExpiryDate="2027-01-30") for f in _facs]
    _ct = [(r["client"], r["invoiced_incl_tax"]) for r in CT._por_cliente("G")]
    chk("…y el asistente igual («by_client_all_time»)",
        _ct == [("Acme Lifts Pty", 175.0), ("Beta", 20.0), ("Beta", 7.0), ("—", 3.0)], _ct)

    # Categoría y riel: la comprobación otra vez contra la hoja FRESCA, bajo el cerrojo
    _hcat = HojaViva(INV.CAT_SHEET, INV.CAT_HEADERS, [["G", "C5 hoist"]])
    INV._ws = lambda title: (_hcat, None)
    INV.categorias = lambda g: ["Consumable", "Tool"]          # la caché aún no la ve
    _k1 = INV.add_categoria("G", "c5  Hoist")
    _k2 = INV.add_categoria("G", "C6 Jacks")
    chk("una categoría que la caché no ve y la hoja sí: «That category already exists.»; otra nueva, sí",
        _k1 == (False, "That category already exists.") and _k2 == (True, "Category added.")
        and _hcat.filas == [["G", "C5 hoist"], ["G", "C6 Jacks"]], (_k1, _k2, _hcat.filas))
    _hra = HojaViva(RA.RIELES_SHEET, RA.RIELES_HEADERS, [["T75-3/B", "75", "62"]])
    RA._ws = lambda: (_hra, None)
    RA._invalidate = _nada
    RA.get_rail = lambda ref: None
    _k3 = RA.add_riel("t75-3/b", 75, 62)
    chk("un riel que la caché no ve y la hoja sí: «already exists» y nada escrito", _k3[0] is False
        and "already exists" in _k3[1] and not _hra.log, (_k3, _hra.filas))

    # ════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("5. La pantalla")
    _MARCAS = []

    def _reg(fid, monto, fecha="", marca=""):
        _MARCAS.append(marca)
        return (len(_MARCAS) >= 2), ("Payment recorded." if len(_MARCAS) >= 2 else "Network error")
    I.registrar_cobro = _reg
    I.get_factura = lambda fid: {"ID": "FAC-1", "Group": "G", "Number": "0042", "ClientID": "", "ClientName": "",
                                 "Date": "2026-12-01", "ExpiryDate": "2027-01-30", "LinesJSON": "[]",
                                 "Subtotal": "100", "TaxPct": "0", "Tax": "0", "Total": "100", "Collected": "0",
                                 "CollectionsJSON": "[]", "Status": "emitida"}
    invoice_pdf.generate_invoice_pdf = lambda *a, **k: b"%PDF-1.4"
    contable.identidad = lambda *a, **k: {"legal": "X"}
    contable.tiene_datos_pago = lambda *a, **k: True
    xero_ui.boton_factura = _nada
    FAC = r'''
import streamlit as st
from core import invoices_ui as IU
st.session_state.setdefault("auth", {"usuario": "admin2", "rol": "administrator", "grupo": "G", "nombre": "Bobo"})
IU._detalle_factura("G", "FAC-1")
'''
    _at = AppTest.from_string(FAC, default_timeout=60).run()
    _m0 = _at.session_state["_cobro_marca_FAC-1"] if "_cobro_marca_FAC-1" in _at.session_state else None
    _bt = next((b for b in _at.button if "Record payment" in str(b.label)), None)
    if _bt is not None:
        _bt.click().run()
        _bt = next((b for b in _at.button if "Record payment" in str(b.label)), None)
        if _bt is not None:
            _bt.click().run()
    _m1 = _at.session_state["_cobro_marca_FAC-1"] if "_cobro_marca_FAC-1" in _at.session_state else None
    chk("el formulario del cobro: el reintento tras un error lleva la MISMA marca (la escritura pudo llegar)",
        bool(_m0) and _MARCAS == [_m0, _m0], (_m0, _MARCAS, [str(e.value) for e in _at.exception]))
    chk("…y al salir bien la marca CAMBIA (el cobro siguiente es otro)", bool(_m1) and _m1 != _m0, (_m0, _m1))

    _nu = sin_comentarios(FUENTES["necesita_ui"])
    chk("la bandeja del Home: el cobro lleva su marca, que solo cambia si salió bien",
        "marca = st . session_state . setdefault ( _mk , _I . marca_cobro ( ) ) , marca_k = _mk" in _nu
        and "marca = acc . get ( \"marca\" , \"\" )" in _nu
        and "if ok and acc . get ( \"marca_k\" ) : st . session_state . pop ( acc [ \"marca_k\" ] , None )" in _nu, "")
    _iu = sin_comentarios(FUENTES["invoices_ui"])
    chk("quitar un cobro lleva el que se confirmó (`indice`)",
        "st . session_state [ \"_fac_quitar\" ] = ( fid , _iq )" in _iu
        and "I . quitar_ultimo_cobro ( _qf , quien = _creado_por ( ) , indice = _qi )" in _iu, "")
    _pu = sin_comentarios(FUENTES["payroll_ui"])
    chk("«Settle» manda lo que se vio (`en_colilla`, las horas exactas de las colillas)",
        "en_colilla = _acc . get ( \"en\" )" in _pu and "\"en\" : x . get ( \"en_exactas\" )" in _pu
        and "\"en_exactas\" : en" in sin_comentarios(FUENTES["payroll"]), "")
    _pa = sin_comentarios(seg(FUENTES["payroll"], "saldar_horas"))
    chk("…y `saldar_horas` lo compara con las colillas leídas otra vez bajo el cerrojo",
        "with hojas . cerrojo ( w ) : if en_colilla is not None : _invalidate ( ) n = get_nomina ( nid )" in _pa
        and "horas_en_colillas ( n )" in _pa, "")
    _gn = funcion(FUENTES["payroll"], "generar")
    _wg = [w for w in ast.walk(_gn) if isinstance(w, ast.With) and "cerrojo" in ast.unparse(w.items[0].context_expr)]
    chk("Payroll «Generate»: lo que ya hay (leído FRESCO) y el alta, en el MISMO cerrojo",
        len(_wg) == 1 and ast.unparse(_wg[0].body[0]).strip() == "_invalidate()"
        and "list_nominas(grupo, incluir_anuladas=True)" in ast.unparse(_wg[0]) and "append_rows" in ast.unparse(_wg[0]),
        [ast.unparse(w)[:200] for w in _wg])
    _li = funcion(FUENTES["claims"], "crear_liberacion")
    _wl = [w for w in ast.walk(_li) if isinstance(w, ast.With) and "cerrojo" in ast.unparse(w.items[0].context_expr)]
    chk("la liberación de la retención: lo que decide el importe (FRESCO), el número y la fila, en el MISMO cerrojo",
        len(_wl) == 1 and "_leer_fresco()" in ast.unparse(_wl[0]) and "append_row" in ast.unparse(_wl[0])
        and "_siguiente(" in ast.unparse(_wl[0]), [ast.unparse(w)[:200] for w in _wl])
    # ════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("6. D3 · una hoja OCUPADA en pantalla: el aviso, no una traza")
    # La excepción que sale de `hojas._tomar` cuando otra escritura no suelta la hoja en `CERROJO_S`. Muchas funciones
    # toman el cerrojo FUERA de su `try`: sin la red, Streamlit pintaba una traza roja.
    OCU = """
import streamlit as st
from core import hojas, ui_common as ui

@ui.avisa_si_ocupada
def pinta():
    st.write("antes-v768")
    if st.session_state.get("modo") == "otro":
        raise ValueError("otro-error-v768")
    raise hojas.HojaOcupada("ocupada-v768")

r = pinta()
st.write("despues-v768 %r" % (r,))
"""
    _at = AppTest.from_string(OCU, default_timeout=60).run()
    _txt = [m.value for m in _at.markdown]
    chk("una hoja ocupada: el aviso con su texto, SIN traza, y la pasada sigue (devuelve None)",
        [w.value for w in _at.warning] == ["ocupada-v768"] and not _at.exception and "antes-v768" in _txt
        and "despues-v768 None" in _txt, ([w.value for w in _at.warning], [e.value for e in _at.exception], _txt))
    _at.session_state["modo"] = "otro"
    _at.run()
    chk("…y cualquier OTRO error sube como siempre (no se lo traga)",
        any("otro-error-v768" in str(e.value) for e in _at.exception) and not _at.warning,
        ([e.value for e in _at.exception], [w.value for w in _at.warning]))
    from core import ui_common as UIC

    def _orig_v768(a, b=1):
        """doc-v768"""
        return a + b
    _env = UIC.avisa_si_ocupada(_orig_v768)
    chk("`functools.wraps`: conserva nombre, `__qualname__` y módulo (lo que identifica a un diálogo entre pasadas)",
        _env.__name__ == "_orig_v768" and _env.__qualname__ == _orig_v768.__qualname__
        and _env.__module__ == _orig_v768.__module__ and _env.__doc__ == "doc-v768" and _env(2) == 3, _env.__qualname__)

    # Red AST: las ENTRADAS de pantalla, y TODO diálogo (los que se decoran con `st.dialog` y los que se le pasan)
    def _decorada(f):
        return any(ast.unparse(d).endswith("avisa_si_ocupada") for d in f.decorator_list)

    def _funciones(arbol):
        return {f.name: f for f in ast.walk(arbol) if isinstance(f, ast.FunctionDef)}

    def dialogos(arboles):
        """Toda función que es un diálogo: decorada con `st.dialog(…)` o pasada a `st.dialog(…)(f)`."""
        out = set()
        for m, a in arboles.items():
            fs = _funciones(a)
            for f in fs.values():
                if any("st.dialog" in ast.unparse(d) for d in f.decorator_list):
                    out.add((m, f.name))
            for c in ast.walk(a):
                if (isinstance(c, ast.Call) and isinstance(c.func, ast.Call) and "st.dialog" in ast.unparse(c.func.func)
                        and c.args and isinstance(c.args[0], ast.Name) and c.args[0].id in fs):
                    out.add((m, c.args[0].id))
        return out

    def sin_red(arboles, entradas):
        malas = []
        for m, nom in sorted(set(entradas) | dialogos(arboles)):
            f = _funciones(arboles.get(m, ast.parse(""))).get(nom)
            if f is None or not _decorada(f):
                malas.append(f"{m}.{nom}" + ("" if f is not None else " (no existe)"))
        return malas

    # (por qué cada una: lo que escribe con un cerrojo y se pinta FUERA de `render_admin_content`)
    ENTRADAS = [("home_ui", "render_admin_content"),        # el contenido de TODAS las secciones, los tres roles
                ("timeclock_ui", "render_sidebar_chrono"),  # fichar, salir y cambiar de obra desde el menú lateral
                ("auth_ui", "render_login"),                # entrar (start_session / end_session, `Login`)
                ("auth_ui", "render_sign_out")]             # salir (end_session, `Login`)
    _dlg = dialogos(ARBOLES)
    chk(f"los diálogos que mira la red ({len(_dlg)}): los tres del fichaje y el asistente",
        {("timeclock_ui", "_dialogo_prestart"), ("timeclock_ui", "_dialogo_firmar"), ("timeclock_ui", "_dialogo_falsecar"),
         ("chat_ui", "conversacion")} <= _dlg, sorted(_dlg))
    _sr = sin_red(ARBOLES, ENTRADAS)
    chk("toda entrada de pantalla y TODO diálogo llevan `avisa_si_ocupada`", not _sr, _sr)
    _sonda = {"sonda_ui": ast.parse("@st.dialog('x')\ndef d():\n    pass\n"
                                    "def c():\n    pass\n"
                                    "def b():\n    st.dialog('y')(c)()\n")}
    chk("…y la red SABE verlo (sonda mala: un diálogo decorado y otro pasado, sin la red)",
        sin_red(_sonda, []) == ["sonda_ui.c", "sonda_ui.d"], sin_red(_sonda, []))
    _app = ast.parse(io.open(os.path.join(RAIZ, "app.py"), encoding="utf-8").read())
    _llamadas_app = {(c.func.attr if isinstance(c.func, ast.Attribute) else getattr(c.func, "id", ""))
                     for c in ast.walk(_app) if isinstance(c, ast.Call)}
    chk("…y las entradas de la lista son las que llama `app.py` (no una lista que envejece)",
        all(nom in _llamadas_app for _m, nom in ENTRADAS),
        [nom for _m, nom in ENTRADAS if nom not in _llamadas_app])
finally:
    devuelve()

print(f"\n{N_OK[0]} OK · {len(FALLOS)} FALLO(S)")
if FALLOS:
    print("FALLOS:\n  " + "\n  ".join(FALLOS))
    sys.exit(1)
print("TODO OK")
