# -*- coding: utf-8 -*-
"""Una copia ENTERA de una base de datos SQLite que otro programa esta escribiendo (v787). La usa copia_copex.ps1.

    py -3.12 foto_sqlite.py origen.db destino.db

La memoria de las tandas (C:/CopeX/tandas/memoria_roturas.db) se escribe sin parar mientras corre una: rclone la copiaba en vivo, veia que
cambiaba y la copia de esa noche acababa con «1 fallo». Aqui la lee SQLite de una vez, se comprueba y se deja con la fecha del original (si no
ha cambiado, no se vuelve a subir). Sale con 0 si `destino` es una copia buena; con 1, y SIN `destino`, si no."""
import os
import sqlite3
import sys


def foto(origen, destino) -> str:
    """Deja en `destino` una copia comprobada de `origen`. Devuelve "" o por que no se pudo."""
    tmp = destino + ".tmp"
    for f in (destino, tmp):                   # la de otra noche no puede hacerse pasar por la de hoy
        if os.path.exists(f):
            os.remove(f)
    if not os.path.exists(origen):
        return "no existe " + origen
    fecha = os.stat(origen)
    try:
        a = sqlite3.connect("file:%s?mode=ro" % os.path.abspath(origen).replace("\\", "/"), uri=True, timeout=60)
        b = sqlite3.connect(tmp)
        try:
            a.backup(b)                        # de una vez: nadie escribe en medio
            mal = b.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            b.close()
            a.close()
        if mal != "ok":
            return "la copia no esta bien: " + str(mal)
        os.utime(tmp, ns=(fecha.st_atime_ns, fecha.st_mtime_ns))
        os.replace(tmp, destino)
        return ""
    except (sqlite3.Error, OSError) as e:
        return "%s: %s" % (type(e).__name__, e)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("uso: foto_sqlite.py origen destino")
        sys.exit(2)
    mal = foto(sys.argv[1], sys.argv[2])
    print("  no se pudo copiar la base: " + mal if mal else "  copia entera: %.0f MB" % (os.path.getsize(sys.argv[2]) / 1e6))
    sys.exit(1 if mal else 0)
