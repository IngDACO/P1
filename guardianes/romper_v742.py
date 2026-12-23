# -*- coding: utf-8 -*-
"""Bateria de roturas de v742 (la app dice la verdad: ninguna llamada tira el `(False, …)`). ⚠️ Verde de BASE primero
(v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas devuelven lo que destapó la validación de Codex del 13/12: un archivo en Drive que no sale en Files,
una fila borrada con el archivo aún en Drive, «Sent» con la nota perdida, un gasto o una obra DUPLICADOS al reintentar.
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
G = "verif_v742"
TOPE_S = 420
PR, PU, PS, FC = "core/projects.py", "core/projects_ui.py", "core/prestart.py", "core/falsecar.py"
INV, ORD, INVO, QU = "core/inventory.py", "core/orders.py", "core/invoices.py", "core/quotes.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    ("⚠️ add_document vuelve a LANZAR con la hoja caída",
     PR, [('    except Exception as e:\n        logger.warning("projects.add_document(%s, %s): %s", pid, drive_id, e)',
           '    except ZeroDivisionError as e:\n        logger.warning("projects.add_document(%s, %s): %s", pid, drive_id, e)')]),
    ("registrar_documento ya no lanza (el Survey contaría archivado lo que no está en Files)",
     PR, [("    if not ok:\n        raise RuntimeError(msg)\n    return drive_id", "    return drive_id")]),
    ("⚠️ Upload tira el resultado y dice «Document uploaded.» (OL02)",
     PU, [("                    ok, msg = P.add_document(pid, up.name, tipo, fid, usuario)\n",
           "                    P.add_document(pid, up.name, tipo, fid, usuario)\n                    ok, msg = True, ''\n")]),
    ("⚠️ «Retry registering» SUBE el archivo otra vez (dos en Drive)",
     PU, [('ok, msg = P.add_document(pid, _sinreg["nombre"], _sinreg["tipo"], _sinreg["fid"], usuario)',
           'ok, msg = P.add_document(pid, _sinreg["nombre"], _sinreg["tipo"], '
           'drive_store.upload(pid, _sinreg["nombre"], b"", ""), usuario)')]),
    ("«Discard it» suelta el pendiente aunque Drive no lo borre",
     PU, [('                if drive_store.delete(_sinreg["fid"]):\n',
           '                if drive_store.delete(_sinreg["fid"]) or True:\n')]),
    ("⚠️ Delete borra la fila aunque Drive no borre el archivo (OL04)",
     # v748 · re-anclada: el DriveID en `_did`, y si otra revisión usa el archivo no se borra de Drive
     PU, [('if _did and not _otras and not drive_store.delete(_did):',
           'if _did and not _otras and not (drive_store.delete(_did) or True):')]),
    ("⚠️ Pre-Start: firmar borra el PDF viejo aunque el nuevo no entrara en Files",
     PS, [("    if nuevo_id and drive_id and nuevo_id != drive_id and _reg:\n",
           "    if nuevo_id and drive_id and nuevo_id != drive_id:\n")]),
    ("Pre-Start: borra el ARCHIVO viejo aunque su línea siga en Files",
     PS, [("            if _okr:\n                drive_store.delete(drive_id)\n",
           "            if True:\n                drive_store.delete(drive_id)\n")]),
    ("Pre-Start: `sin_files` ya no se dice",
     PS, [('    res["sin_files"] = bool(nuevo_id) and not _reg\n', "")]),
    ("⚠️ false car: firmar borra el PDF viejo aunque el nuevo no entrara en Files",
     FC, [("nuevo_id != drive_id and _reg:   # ya no hace falta", "nuevo_id != drive_id:   # ya no hace falta")]),
    ("la pantalla del Pre-Start deja de decir `sin_files` al firmar",
     "core/prestart_ui.py", [('if r.get("archivado") and r.get("sin_files"):', 'if r.get("archivado") and False:')]),
    ("⚠️ _log_mov vuelve a LANZAR con la hoja caída",
     INV, [('    except Exception as e:\n        logger.warning("inventory._log_mov(%s, %s): %s", aid, tipo, e)',
            '    except ZeroDivisionError as e:\n        logger.warning("inventory._log_mov(%s, %s): %s", aid, tipo, e)')]),
    ("⚠️ el aviso del campo dice «Sent» con la nota perdida (PL12)",
     INV, [('    if not _m[0]:\n        return False, (t("Not sent: your note is still in the box. Try again.")',
            '    if False:\n        return False, (t("Not sent: your note is still in the box. Try again.")')]),
    ("«Notice dismissed.» sin su línea",
     INV, [("    if not _m[0]:                   # v742 · sin la línea, el aviso sigue pendiente",
            "    if False:                   # v742 · sin la línea, el aviso sigue pendiente")]),
    ("los movimientos callan la línea del historial perdida",
     INV, [('    return msg if res[0] else msg + " " + t("(Its line in the history could not be written.)")',
            "    return msg")]),
    ("⚠️ retirar una categoría a medias vuelve a dar solo el error (PL07)",
     INV, [('                _faltan = [str(x.get("ID", "")) for x in _uso if str(x.get("ID", "")) not in _hechos]\n',
            '                _faltan = [str(x.get("ID", "")) for x in _uso if str(x.get("ID", "")) not in _hechos]\n'
            "                return False, msg\n")]),
    ("⚠️ «Record the cost now» no busca el gasto ya escrito (doble cargo)",
     ORD, [("    _gid = gasto_de_la_orden(r)\n", '    _gid = ""\n')]),
    ("el gasto de la orden se busca sin mirar la obra",
     ORD, [('str(x.get("ProjectID", "")).strip() == pid and str(x.get("ID", "")).startswith("G-")',
            'str(x.get("ID", "")).startswith("G-")')]),
    ("⚠️ anular la factura dice «Its claim was cancelled too» sin mirarlo",
     INVO, [("            _okc, _mc = _CL.anular(_c, _con_factura=False)\n",
             "            _okc, _mc = True, _CL.anular(_c, _con_factura=False)\n")]),
    ("⚠️ aceptar la cotización no mira el enlace con la obra (otro clic, otra obra)",
     QU, [('    _okl = row is not None and _set(w, row, {"Status": ACEPTADA, "ProjectID": res})[0]',
           '    _okl = row is not None and (_set(w, row, {"Status": ACEPTADA, "ProjectID": res}) or True)')]),
    ("⚠️ el alta de un usuario de campo vuelve a tirar el resultado del email",
     "core/auth_ui.py", [("                    _okc, _mc = auth.set_contact(u, email=em)\n",
                          "                    auth.set_contact(u, email=em)\n                    _okc, _mc = True, ''\n")]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ «Save changes» de la obra vuelve a tirar el resultado (y avisa a la cuadrilla)",
     PU, [('    _okg, _msgg = P.update_project(pid, campos, **({"sobre": _sobre} if _sobre else {}))\n',
       "    P.update_project(pid, campos)\n    _okg, _msgg = True, ''\n")]),
    ("Timeclock: el apunte para el supervisor vuelve a tirarse",
     "core/timeclock_ui.py", [("        ok, msg = correcciones.registrar(*a, **k)\n",
                               "        correcciones.registrar(*a, **k)\n        ok, msg = True, ''\n")]),
    ("el tablero vuelve a tirar «add_field_user»",
     "core/roster_ui.py", [("                            if not P.add_field_user(pid, _u)[0]:\n",
                            "                            P.add_field_user(pid, _u)\n                            if False:\n")]),
    ("⚠️ los adjuntos del alta cuentan los que no quedaron en Files",
     "core/jobs_ui.py", [("            if _ok:\n                n += 1\n", "            if True:\n                n += 1\n")]),
    ("un trabajo hecho calla las fotos sin Files",
     "core/jobs.py", [("    if ok and sin_files:\n", "    if False:\n")]),
    ("las herramientas: `sin_files` ya no se apunta",
     "core/toolruns.py", [('                    res["sin_files"] = True\n', "")]),
    ("el puente vuelve a callar la foto sin Files",
     "whatsapp_puente.py", [("            raise SinFiles(fid, _m)\n", "            pass\n")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PR, [('"""v742 · `add_document` que LANZA si la fila no se escribe:',
                 '"""v742 · `add_document` que LANZA (c) si la fila no se escribe:')])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle)."""
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    print("0. Verde de base")
    _base = corre()
    if not _base:
        print("   ⚠️ el guardian YA esta %s: la tanda saldria «cazada» sin probar nada"
              % ("COLGADO" if _base is None else "rojo"))
        sys.exit(1)
    print("   verde")

    print("")
    print("1. Roturas (cada una debe ponerse ROJA)")
    cazadas = total = 0
    saltadas, colgadas = [], []
    for desc, rel, cambios in ROTURAS:
        _ok, bak, p, det = aplica(rel, cambios)
        if _ok is None:
            print("  ??      ancla %s en %s -> %s" % (det, rel, desc))
            saltadas.append(desc)
            continue
        total += 1
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)   # ⚠️ SIEMPRE
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        cazadas += (not verde)
        print("  %s %s" % ("CAZADA  " if not verde else "ESCAPADA", desc))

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

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado"
              % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGARON el guardian (tope %d s): no son detecciones"
              % (len(colgadas), TOPE_S))
    sys.exit(0 if cazadas == total and not saltadas and not colgadas and control_ok else 1)
