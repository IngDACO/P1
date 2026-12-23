# -*- coding: utf-8 -*-
"""Batería de roturas de v781 (13ª y última de la auditoría del 22/12/2026: el Home, el inventario y el código sin uso). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una pantalla que no responde, una alarma de seguridad que no se encuentra, la obra
equivocada y un equipo que consta en dos sitios.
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
G = "verif_v781"
TOPE_S = 900
HO, OP, PU, IN = "core/home_ui.py", "core/operaciones_ui.py", "core/projects_ui.py", "core/inventory.py"
IU, MA = "core/inventory_ui.py", "core/maps.py"
_RED = os.environ.get("COPEX_RED", "")
INTENTOS = []        # lo que el arnés paró en la ÚLTIMA pasada («host MÉTODO»), para decir QUÉ rotura abre el camino


def _tam_red():
    try:
        return os.path.getsize(_RED) if _RED else 0
    except OSError:
        return 0


def _intentos(desde):
    if not _RED:
        return []
    try:
        with open(_RED, "rb") as f:
            f.seek(desde)
            texto = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [l.strip() for l in texto.splitlines() if l.rstrip().endswith("BLOQUEADA")]


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope). En `INTENTOS`, lo que el arnés paró en ella."""
    desde = _tam_red()
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        INTENTOS[:] = _intentos(desde)
        return None
    INTENTOS[:] = _intentos(desde)
    return r.returncode == 0


def di_intentos():
    if INTENTOS:
        print("           ↳ el arnés paró %d intento(s) de escribir: %s" % (len(INTENTOS), "; ".join(sorted(set(INTENTOS)))))


ROTURAS = [
    ('⚠️ INI-04 · el buscador tapa la navegación', HO,
     [('    st.session_state["_search_clear"] = True\n    seccion, sub_label',
       '    seccion, sub_label')]),
    ('INI-13 · «Inventory» no cierra la ficha', HO,
     [('                    _cerrar(_ab)\n                navegar(_k)\n',
       '                    str(_ab)\n                navegar(_k)\n')]),
    ('INI-12 · al propietario, en la empresa «»', HO,
     [('    if _rol() == "owner":\n        return sorted(_en_la_biblioteca',
       '    if False:\n        return sorted(_en_la_biblioteca')]),
    ('INI-12 · y se le niega lo que no se buscó', HO,
     [('    if not res and _rol() == "owner":\n',
       '    if False:\n'),
      ('    elif not res:\n',
       '    if not res:\n')]),
    ('⚠️ INI-08 · «ver todas» con el filtro de antes', OP,
     [('        estado.setdefault("_cart_pending", {})\n',
       '        pass\n')]),
    ('INI-08 · la factura que quedó abierta', OP,
     [('            home_ui._cerrar(k)\n',
       '            str(k)\n')]),
    ('⚠️ INI-09 · «Near miss» a la cartera entera', OP,
     [('                "near": d["near_miss"]}.get(slug)',
       '                }.get(slug)')]),
    ('⚠️ INI-09 · la alarma de una archivada, «0 of 12»', PU,
     [('    if _pide and not _ver_arch:\n',
       '    if False:\n')]),
    ('⚠️ INI-10 · se abre la otra obra del mismo nombre', OP,
     [('x["id"], lambda p=x["id"]: _abrir_obra(p)) for x in _nm_l],',
       'x["id"], lambda p={f["nombre"]: f["pid"] for f in filas}.get(x["proyecto"]): _abrir_obra(p)) for x in _nm_l],')]),
    ('⚠️ INI-05 · vuelve de reparar en manos de alguien', IN,
     [('            cambios.update({"Status": DISPONIBLE, "AssignedTo": "", "ReturnDate": ""})\n',
       '            cambios["Status"] = DISPONIBLE\n'),
      ('            fields = {"AssignedTo": "", "ReturnDate": "", **fields}\n',
       '            pass\n')]),
    ('INI-05 · se edita a «Available» teniéndolo alguien', IN,
     [('            if str(fields.get("LocationType", actual.get("LocationType", ""))) in FUERA:\n',
       '            if False:\n')]),
    ('INI-05 · editarlo en el almacén no lo suelta', IN,
     [('            fields = {"AssignedTo": "", "ReturnDate": "", **fields}\n',
       '            pass\n')]),
    ('⚠️ INI-05 · se «traslada» a una persona estando disponible', IN,
     [('    if str(hacia_tipo) in FUERA and not por_devolver(a):',
       '    if False and not por_devolver(a):')]),
    ('⚠️ INI-05 · «There is nothing to return»', IN,
     [(' or str(a.get("LocationType", "")) == "user"\n',
       '\n')]),
    ('INI-05 · con responsable y en el almacén, tampoco se devuelve', IN,
     [('or bool(str(a.get("AssignedTo", "") or "").strip()) or',
       'or')]),
    ('INI-05 · de reparación a su persona, «Available»', IN,
     [('            cambios["Status"] = EN_USO\n',
       '            cambios["Status"] = DISPONIBLE\n')]),
    ('INI-05 · el traslado ofrece persona y obra', IU,
     [('            _tts = INV.UBIC_TIPOS if INV.por_devolver(a) else [x',
       '            _tts = INV.UBIC_TIPOS if True else [x')]),
    ('⚠️ INI-06 · nada de hace más de 10 años', IU,
     [('min(date(1980, 1, 1), d0 or clock.today())',
       "clock.today() - __import__('datetime').timedelta(days=3650)")]),
    ('INI-06 · una compra futura', IU,
     [('f"inv_reg_fc_{_g}", hasta_hoy=True)',
       'f"inv_reg_fc_{_g}")')]),
    ('INI-14 · «Assets 2» enseña 3', IU,
     [('    st.session_state["inv_ver_baja"] = False',
       '    st.session_state["inv_ver_baja_x"] = False')]),
    ('INI-14 · «Other» lo enseña todo', IU,
     [('_filtrar(ubicacion=_v if str(_v or "").strip() not in ("", "—") else "Todas")',
       '_filtrar(ubicacion=_v if _v in INV.UBIC_TIPOS else "Todas")')]),
    ('INI-16 · la foto perdida, callada', IU,
     [('                _sin_foto = not foto_id             # v781 · INI-16: sin permiso de Drive vuelve vacío, no lanza\n',
       '')]),
    ('PRA-18 · el alta, sin su plan de etapas', PU,
     [('                stage_plan=P.plan_nuevo(_tipo, _cond_elegidas(key)))\n',
       '                stage_plan="")\n')]),
    ('⚠️ PRA-14 · guardar le quita el cliente archivado', PU,
     [('                        _ecli_id = _cur_cid if cliente == _cur_txt else next(\n',
       '                        _ecli_id = next(\n')]),
    ('una función que nadie llama', MA,
     [('def literal_md(',
       'def nadie_me_llama():\n    return 1\n\n\ndef literal_md(')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           MA, [('def literal_md(', '# (control)\ndef literal_md(')])


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel)
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in txt
    for viejo, nuevo in cambios:
        if crlf:
            viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    print("0. Verde de base")
    _base = corre()
    di_intentos()
    if not _base:
        print("  ⚠️ el guardián NO está en verde sin roturas: la batería no prueba nada")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (deben poner ROJO al guardián)")
    cazadas, total, saltadas, colgadas = 0, len(ROTURAS), [], []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, det = aplica(rel, cambios)
        if ok is None:
            saltadas.append(desc)
            print("  ??       %s  (ancla %s)" % (desc, det))
            continue
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        if not verde:
            cazadas += 1
        print("  %s %s" % ("CAZADA  " if not verde else "ESCAPADA", desc))
        di_intentos()

    print("")
    print("2. Control (debe seguir VERDE)")
    _d, _r, _c = CONTROL
    _ok, bak, p, det = aplica(_r, _c)
    control_ok = False
    if _ok is None:
        print("  ??      ancla del control %s" % det)
    else:
        try:
            control_ok = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        print("  %s %s" % ("ok     " if control_ok else "MAL    ", _d))
        di_intentos()

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
