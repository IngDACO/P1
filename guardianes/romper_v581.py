# -*- coding: utf-8 -*-
"""Bateria de roturas de v581 («no dejes nada pendiente»: IDs que no se reciclan y la rejilla
de cifras). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Anclas en
LÍNEA y literales (v570). `--anclas` solo comprueba que cada ancla casa UNA vez.
"""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v581"
TOPE_S = 400


def _sin_helper(pref, mx, hoja, mod, ancho=4, extra=""):
    """El `try` del helper → el `max + 1` a pelo de antes de v581."""
    a = "" if ancho == 4 else f", ancho={ancho}"
    return [(f"    try:\n        from core import hojas\n"
             f"        return hojas.siguiente_id_libre(\"{pref}\", {mx}, propia={hoja}{a})\n"
             f"    except Exception as e:\n"
             f"        logger.warning(\"{mod}: no se pudo comprobar IDs referenciados: %s\", e)\n"
             f"        return f\"{pref}{{{mx} + 1:0{ancho}d}}\"\n",
             f"    return f\"{pref}{{{mx} + 1:0{ancho}d}}\"\n")]


ROTURAS = [
    ("⚠️ COT vuelve a `max + 1` (la primera cotización real sería otra vez la COT-0001)",
     "core/quotes.py", [("    cid = _id_libre(mx_id)\n", '    cid = f"COT-{mx_id + 1:04d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura
    ("ALR vuelve a `max + 1`", "core/alerts.py", [('    return hojas.siguiente_id_libre("ALR-", mx, propia=ALERTS_SHEET)\n',
                                                   '    return f"ALR-{mx + 1:04d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura
    ("PS vuelve a `max + 1`", "core/prestart.py", [('    return hojas.siguiente_id_libre("PS-", mx, propia=SHEET)\n',
                                                    '    return f"PS-{mx + 1:04d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura
    ("CAT vuelve a `max + 1`", "core/catalogo.py",
     [('    return hojas.siguiente_id_libre("CAT-", mx, propia=SHEET, ancho=5)\n',
       '    return f"CAT-{mx + 1:05d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura
    ("ORD vuelve a `max + 1`", "core/orders.py", [('    return hojas.siguiente_id_libre("ORD-", mx, propia=SHEET, ancho=5)\n',
                                                   '    return f"ORD-{mx + 1:05d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura
    ("FAC vuelve a `max + 1`", "core/invoices.py",
     [('    return hojas.siguiente_id_libre("FAC-", mx, propia=FACTURAS_SHEET)\n',
       '    return f"FAC-{mx + 1:04d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura
    ("ACT vuelve a `max + 1`", "core/inventory.py",
     [('    return hojas.siguiente_id_libre("ACT-", mx, propia=ACTIVOS_SHEET)\n',
       '    return f"ACT-{mx + 1:04d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura
    ("MOV vuelve a `max + 1`", "core/inventory.py",
     [('    return hojas.siguiente_id_libre("MOV-", mx, propia=MOV_SHEET)\n',
       '    return f"MOV-{mx + 1:04d}"\n')]),
    # v768 · A16: re-anclada: el generador ya no lleva `try` (sin leer la hoja no hay ID, `hojas.SinIDs`), -4 de sangría; la misma rotura
    ("⚠️ las nóminas vuelven a numerar fila a fila sin comprobar", "core/payroll.py",
     [('    return hojas.siguientes_ids_libres("NOM-", mx, n, propia=NOMINAS_SHEET)\n',
       '    return [f"NOM-{mx + k:04d}" for k in range(1, n + 1)]\n')]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("⚠️ el roster en lote vuelve a numerar por NÚMERO DE FILAS", "core/roster.py",
     [('        next_n = 0\n        for _r in vals[1:]:\n', '        next_n = len(vals) - 1\n        for _r in []:\n')]),
    # v768 · A16: re-anclada: sin el `try` (sin leer la hoja no hay ID) y casa en `autopoblar_proyecto` (la que mira verif_v581; `anadir_trabajo` ya lleva la misma línea); la misma rotura
    ("…o sin saltar los referenciados", "core/roster.py",
     [('str(u), payload])\n\n        if nuevas:\n            from core import hojas\n            # ⚠️ v768 · A16: sin el `except` de los `max + k` (sin la reserva de v654): `siguientes_ids_libres` tiene su red\n            _ids = hojas.siguientes_ids_libres("ROS-", next_n, len(nuevas), propia=ROSTER_SHEET)\n',
       'str(u), payload])\n\n        if nuevas:\n            from core import hojas\n            # ⚠️ v768 · A16: sin el `except` de los `max + k` (sin la reserva de v654): `siguientes_ids_libres` tiene su red\n            _ids = [f"ROS-{next_n + k:04d}" for k in range(1, len(nuevas) + 1)]\n')]),
    ("⚠️ `siguientes_ids_libres` da UNO aunque se pidan varios", "core/hojas.py",
     [("    for _k in range(max(1, int(cuantos or 1))):\n", "    for _k in range(1):\n")]),
    ("⚠️ `ids_referenciados` vuelve a la LISTA (sin PreStarts)", "core/hojas.py",
     [("        titulos = [h for h in _titulos(sheet_id) if h.strip().lower() != propia_l]\n",
       '        titulos = [h for h in tuple(HOJAS_LECTURA) + ("Auditoria",)\n'
       "                   if h.strip().lower() != propia_l]\n")]),
    ("⚠️ el lote vuelve a pedir `'{h}'` a mano (un apóstrofo lo tumba entero)", "core/hojas.py",
     [("        r = lib.values_batch_get([absolute_range_name(h) for h in titulos])\n",
       "        r = lib.values_batch_get([f\"'{h}'\" for h in titulos])\n")]),
    ("…o excluye la propia por el nombre NUEVO (con el viejo, se colaría)", "core/hojas.py",
     [("            propia_l = timeclock.titulo_real(str(propia).strip(), sheet_id).strip().lower()\n",
       "            pass\n")]),
    # v768 · A16: re-anclada: ya no hay respaldo en la caché (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura: la lectura fallida se traga y se cuenta desde CERO
    ("⚠️ facturas: lectura fresca fallida → desde CERO (FAC-0001, que existe)", "core/invoices.py",
     [('    vals = hojas.valores_para_id(None if err else w)\n',
       '    try:\n        vals = hojas.valores_para_id(None if err else w)\n    except hojas.SinIDs:\n        vals = []\n')]),
    # v768 · A16: re-anclada: ya no hay respaldo en la caché (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura: la lectura fallida se traga y se cuenta desde CERO
    ("…inventario", "core/inventory.py",
     [('    vals = hojas.valores_para_id(None if err else w)\n',
       '    try:\n        vals = hojas.valores_para_id(None if err else w)\n    except hojas.SinIDs:\n        vals = []\n')]),
    # v768 · A16: re-anclada: ya no hay respaldo en la caché (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura: la lectura fallida se traga y se cuenta desde CERO
    ("…órdenes", "core/orders.py",
     [('    for r in hojas.filas_para_id(_ws(), SHEET):\n',
       '    try:\n        _fr = hojas.filas_para_id(_ws(), SHEET)\n    except hojas.SinIDs:\n        _fr = []\n    for r in _fr:\n')]),
    # v768 · A16: re-anclada: ya no hay respaldo en la caché (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura: la lectura fallida se traga y se cuenta desde CERO
    ("…catálogo", "core/catalogo.py",
     [('    for r in hojas.filas_para_id(_ws(), SHEET):\n',
       '    try:\n        _fr = hojas.filas_para_id(_ws(), SHEET)\n    except hojas.SinIDs:\n        _fr = []\n    for r in _fr:\n')]),
    # v768 · A16: re-anclada: ya no hay respaldo en la caché (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura: la lectura fallida se traga y se cuenta desde CERO
    ("…cotizaciones", "core/quotes.py", [('    recs = hojas.filas_para_id(_ws(), SHEET)\n    mx_id = mx_num = 0\n',
                                            '    try:\n        recs = hojas.filas_para_id(_ws(), SHEET)\n    except hojas.SinIDs:\n        recs = []\n    mx_id = mx_num = 0\n')]),
    # v768 · A16: re-anclada: ya no hay respaldo en la caché (sin leer la hoja no hay ID, `hojas.SinIDs`); la misma rotura: la lectura fallida se traga y se cuenta desde CERO
    ("…nóminas", "core/payroll.py",
     [('    ids = [str(f[0]) for f in hojas.valores_para_id(w)[1:] if f]\n',
       '    try:\n        ids = [str(f[0]) for f in hojas.valores_para_id(w)[1:] if f]\n    except hojas.SinIDs:\n        ids = []\n')]),
    # v768 · A16: re-anclada: la lectura fresca va por `hojas.filas_para_id` (sin `except`); la misma rotura (el número, de la caché)
    ("⚠️ el NÚMERO de factura vuelve a salir de la caché (dos facturas con el mismo)",
     "core/invoices.py",
     [('    recs = hojas.filas_para_id(None if _err else w)\n',
       '    recs = _records()\n')]),
    ("⚠️ MOV vuelve a sacar el máximo de la CACHÉ", "core/inventory.py",
     [("    for mid in _ids_frescos(MOV_SHEET):\n",
       '    for mid in [r.get("ID", "") for r in _records(MOV_SHEET)]:\n')]),
    ("⚠️ StageProgress vuelve a la posición en el lote (IDs repetidos)", "core/stage_progress.py",
     [('"SP-%s-%d-%d" % (pid, _et, _sp_n + len(_nuevas))', '"SP-%s-%d-%d" % (pid, _et, len(_nuevas))')]),
    ("⚠️ `.cpx-kpis` vuelve a flex (la huérfana a todo el ancho)", "core/theme.py",
     [("  display: grid; gap: 10px; margin: 2px 0 12px;\n",
       "  display: flex; gap: 10px; flex-wrap: wrap; margin: 2px 0 12px;\n")]),
    ("…o la rejilla sin la base de la tarjeta", "core/theme.py",
     [("minmax(min(100%, var(--cpx-min, 150px)), 1fr)", "minmax(min(100%, var(--cpx-min, 104px)), 1fr)")]),
    # ⚠️ v621 · Re-anclada con su razón: las cifras de Timeclock ya son botones en la rejilla del tema
    # ⚠️ v717 · Re-anclada con su razón: las cifras de Timeclock son «cifras sin caja» con la rejilla de SU caja
    ("⚠️ Timeclock pierde la rejilla de sus cifras", "core/timeclock_ui.py",
     [(""".st-key-tc_figs{{container-type:inline-size}}\n""", "")]),
    # ⚠️ v595 · Re-anclada con su razón: la fila HTML de Belting (`_kpi_row`, base 96 px) ya no
    # existe — sus tres cifras son BOTONES activos en la rejilla del tema (`T.por_fila`), como
    # la plomada, Rails y Buffers desde v592-v594. La rotura rompe lo que ahora la sostiene.
    ("…o Belting fuera de la rejilla del tema", "core/belting_ui.py",
     [("""    st.markdown(T.por_fila("cpx_belt_kpis", 3), unsafe_allow_html=True)\n""",
       """    st.markdown('<div style="display:flex;gap:10px;flex-wrap:wrap">', unsafe_allow_html=True)\n""")]),
    ("…o Status de la obra con su flex propio", "core/projects_ui.py",
     [("""    st.markdown('<div class="cpx-kpis" style="margin:8px 0 10px">'\n""",
       """    st.markdown('<div style="display:flex;gap:10px;flex-wrap:wrap;margin:8px 0 10px">'\n""")]),
]
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", "core/hojas.py",
           [("def _titulos(sheet_id: str = \"\") -> list:\n",
             "def _titulos(sheet_id: str = \"\") -> list:   # (control)\n")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
    bak = io.open(p, encoding="utf-8").read()
    txt = bak
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if "--anclas" in sys.argv:
        _m = 0
        for desc, rel, cambios in ROTURAS + [CONTROL]:
            txt = io.open(os.path.join(RAIZ, rel.replace("/", os.sep)), encoding="utf-8").read()
            for viejo, _ in cambios:
                if txt.count(viejo) != 1:
                    _m += 1
                    print("  x%d  %s" % (txt.count(viejo), desc))
        print("anclas: %d mal de %d roturas" % (_m, len(ROTURAS) + 1))
        sys.exit(1 if _m else 0)
    if not corre():
        print("⚠️ %s YA esta rojo: la tanda no probaria nada" % G)
        sys.exit(1)
    print("0. %s verde de base" % G)
    cazadas = total = 0
    for desc, rel, cambios in ROTURAS:
        _ok, bak, p, det = aplica(rel, cambios)
        if _ok is None:
            print("  ??      ancla %s -> %s" % (det, desc))
            continue
        total += 1
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)   # ⚠️ SIEMPRE
        cazadas += (verde is False)
        print("  %s %s" % ("CAZADA  " if verde is False else "ESCAPADA", desc))
    _ok, bak, p, det = aplica(*CONTROL[1:])
    try:
        control_ok = corre() is True
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok     " if control_ok else "MAL    ", CONTROL[0]))
    print("\n=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(0 if cazadas == total == len(ROTURAS) and control_ok else 1)
