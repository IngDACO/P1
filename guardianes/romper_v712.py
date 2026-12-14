# -*- coding: utf-8 -*-
"""Batería de roturas de v712 (el paquete del expediente de entrega). ⚠️ Verde de BASE primero (v459) y NO en
paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v712"
TOPE_S = 300
HP, HO, PU = "core/handover_pack.py", "core/handover_ui.py", "core/projects_ui.py"

ROTURAS = [
    ("los Pre-Start dejan de ir al requisito j", HP,
     [('POR_TIPO = {"prestart": "risk", ', 'POR_TIPO = {')]),
    ("van las credenciales de TODOS, no solo de quien trabajó", HP,
     [("        if u.lower() not in quien:\n            continue\n", "")]),
    ("un nombre repetido pisa al otro dentro del ZIP", HP,
     [("        while n.lower() in usados:", "        while False:")]),
    ("un documento de un requisito que la obra no tiene, igual va", HP,
     [('        if clave not in claves or not str(drive or "").strip():', '        if not str(drive or "").strip():')]),
    ("lo que no se pudo bajar no queda apuntado", HP,
     [('                logger.warning("handover_pack: no se pudo bajar %s: %s", x["nombre"], e)\n'
       '                fuera.append(x["nombre"])\n',
       '                logger.warning("handover_pack: no se pudo bajar %s: %s", x["nombre"], e)\n')]),
    ("el índice vuelve al orden interno (a, c, f, j, l, b…)", HP,
     [('    for f in sorted(filas, key=lambda x: (x["letra"] == "FC", x["letra"])):\n        _inc',
       '    for f in filas:\n        _inc')]),
    ("el índice no dice lo que quedó fuera", HP,
     [('    if fuera:\n        h.append(P_(d("Not included"), "h"))', '    if False:\n        h.append(P_(d("Not included"), "h"))')]),
    ("el índice de la obra sin el aviso de que no es un certificado", HP,
     [("        h.append(_tabla(_ta, [10 * mm, 88 * mm, 20 * mm, 31 * mm, 31 * mm]))\n    h.append(Spacer(1, 8))\n    h.append(P_(",
       "        h.append(_tabla(_ta, [10 * mm, 88 * mm, 20 * mm, 31 * mm, 31 * mm]))\n    h.append(Spacer(1, 8))\n    0 and h.append(P_(")]),
    ("el índice sin las fechas reales (requisito c)", HP,
     [('    if _acts:\n        h.append(P_(d("Commissioning records', '    if False:\n        h.append(P_(d("Commissioning records')]),
    ("el edificio mezcla los ascensores (sin carpeta por ascensor)", HP,
     [('bajar or _bajar_drive, prefijo=car + "/",', 'bajar or _bajar_drive, prefijo="",')]),
    ("el índice del edificio sin la leyenda de las letras", HP,
     [('    h.append(P_(d("The items"), "h"))\n', '')]),
    ("el índice del edificio sin lo que le falta a cada ascensor", HP,
     [('        _falta = " ".join(a.get("faltan") or []) or "—"', '        _falta = "—"')]),
    ("el paquete también sin poder editar (fuera de la oficina)", HO,
     [("        if editable:\n            boton_paquete(pid, grupo, prj, key_prefix)",
       "        if True:\n            boton_paquete(pid, grupo, prj, key_prefix)")]),
    ("bajar el ZIP relanza la página", HO,
     [('key=key, on_click="ignore", width="stretch")', 'key=key, width="stretch")')]),
    ("el panel de la agrupación sin el paquete del edificio", PU,
     [("        _HO.boton_paquete_agrupacion(ag, grupo, proys)", "        pass")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", HP,
           [("# Un paquete enorme no cabe en la memoria del Cloud", "# (control) Un paquete enorme no cabe en la memoria del Cloud")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak.replace("\r\n", "\n")
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if corre() is not True:
        print("⚠️ el guardian YA esta rojo: la tanda saldria «cazada» sin probar nada")
        sys.exit(1)
    print("0. Verde de base: ok")
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg))
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if r is False:
            cazadas += 1
            print("  ok    cazada: %s" % desc)
        else:
            print("  ESCAPA %s (%s)" % (desc, "COLGADA" if r is None else "verde"))
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok   " if r is True else "ESCAPA", desc))
    if r is not True:
        malas.append(desc)
    if corre() is not True:
        print("⚠️ el guardian NO vuelve a verde tras restaurar")
        malas.append("restaurar")
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
