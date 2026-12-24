# -*- coding: utf-8 -*-
"""¿Viene a trabajar ese día? UNA regla para el tablero, Absences, el Home y la ruta del día (v787).

El usuario preguntó si el Panel y Absences concordaban, y cada pantalla lo calculaba por su lado: el lunes 28/12, festivo, la vista Día
decía «11 free» y Absences que no había nadie; quien estaba de vacaciones contaba «with an assignment»; un «Leave» puesto a mano en el
tablero no existía para el saldo ni para la nómina; y una solicitud sin decidir no se veía al planificar.

Quién manda: la AUSENCIA la dice Absences y el DÍA DE EMPRESA, «Company days». La marca que una ausencia deja en el tablero es su
reflejo: si no está (falló la escritura) la persona sigue fuera, y si está y Absences no la conoce, es un desacuerdo y se dice.

Módulo sin pantalla. `roster` lo importa dentro de la función (este importa `roster`)."""
import re

from core import ausencias as AU
from core import dias_empresa as DE
from core import pasada
from core import roster as R
from core.num import parse_date

OBRA, FUERA, CERRADO, LIBRE = "work", "away", "closed", "free"
MARCAS = ("OFF", "LEAVE")                     # lo que una ausencia deja en el tablero; «Training» no es faltar: es tener el día puesto
_ID = re.compile(r"AUS-\d+")


def propia(a) -> bool:
    """¿La pidió la persona o se la puso la oficina? (la que deja un cierre lleva su día de empresa)."""
    return bool(a) and not str(a.get("CompanyDay", "") or "").strip()


def por_dia(grupo, estado) -> dict:
    """`{usuario: {día: ausencia}}` de las que están en `estado`, con los días que gastan (sin festivos). Se lee, no se cambia."""
    def _calcula():
        out = {}
        for a in AU.list_group(grupo, estado=estado):
            suyos = out.setdefault(str(a.get("User", "")), {})
            for d in AU.dias_de(a):
                if d not in suyos or propia(a):
                    suyos[d] = a
        return out
    return pasada.memo(("presencia", str(grupo), estado), _calcula)


class Foto:
    """Lo que hace falta para contestar por cualquiera y cualquier día, leído una vez."""

    def __init__(self, grupo):
        self.grupo = grupo
        self._si, self._espera = por_dia(grupo, AU.APROBADA), por_dia(grupo, AU.PENDIENTE)
        self._ids = {str(a.get("ID", "")): a for a in AU.list_group(grupo, estado=AU.APROBADA)}

    def _de_la_nota(self, nota, d) -> dict:
        """La ausencia APROBADA que dice la nota de la celda, si ese día cae en su rango (un sábado que se liberó, por ejemplo)."""
        for i in _ID.findall(str(nota or "")):
            a = self._ids.get(i)
            if a and (parse_date(a.get("From")) or d) <= d <= (parse_date(a.get("To")) or d):
                return a
        return {}

    def de(self, usuario, d, cel=None) -> dict:
        """`{que, aus, empresa, pedida, choque, suelta, estado}` de esa persona ese día. `cel` = su celda del tablero, como está guardada.

        `que`: OBRA (tiene algo puesto) · FUERA (de vacaciones, de baja, OFF) · CERRADO (la empresa no trabaja) · LIBRE.
        `choque`: tiene trabajo puesto un día que está de ausencia. `suelta`: el tablero dice que falta y Absences no lo sabe.
        `estado`: la marca con la que se pinta («OFF» o «LEAVE») cuando está FUERA."""
        u, c = str(usuario), R._norm_cell(cel)
        trabajo = [x for x in c["asigs"] if x not in MARCAS]
        marca = next((x for x in c["asigs"] if x in MARCAS), "")
        emp = DE.libra(self.grupo, u, d)
        festivo = bool(emp) and str(emp.get("Kind", "")) == DE.FESTIVO
        aus = {} if festivo else (self._si.get(u, {}).get(d) or self._de_la_nota(c["nota"], d))
        que = (OBRA if trabajo else FUERA if propia(aus) else CERRADO if emp else FUERA if aus or marca else LIBRE)
        return {"que": que, "aus": aus, "empresa": emp, "pedida": {} if aus or festivo else self._espera.get(u, {}).get(d) or {},
                "choque": bool(trabajo and aus), "suelta": bool(marca) and not aus and not emp,
                "estado": (AU.cfg_tipo(aus.get("Type", "")).get("estado_roster", "OFF") if aus else marca) if que == FUERA else ""}


def desacuerdos(foto, lunes, datos, dias, gente) -> list:
    """`[{usuario, dia, fecha, clase, aus, marca, id}]` de esa semana. `clase`: «choque» = trabajo puesto un día de ausencia aprobada;
    «suelta» = marca puesta a mano, que Absences no tiene; «caducada» = la de una ausencia (`id`) que ya no está en vigor."""
    out = []
    for u in gente:
        usr = str(u.get("User", ""))
        for dk in dias:
            f = R.fecha_de_dia(lunes, dk)
            cel = (datos.get(usr) or {}).get(dk)
            x = foto.de(usr, f, cel)
            if x["choque"] or x["suelta"]:
                c = R._norm_cell(cel)
                i = (_ID.findall(c["nota"]) or [""])[0]
                out.append({"usuario": usr, "dia": dk, "fecha": f, "aus": x["aus"], "id": i,
                            "clase": "choque" if x["choque"] else "caducada" if i else "suelta",
                            "marca": next((a for a in c["asigs"] if a in MARCAS), "")})
    return out


def fuera_toda(foto, usuario, lunes, semana) -> bool:
    """¿No viene ni un día de esa semana, de lunes a viernes? `semana` = sus celdas."""
    return all(foto.de(usuario, R.fecha_de_dia(lunes, dk), (semana or {}).get(dk))["que"] in (FUERA, CERRADO) for dk in R.DIAS)
