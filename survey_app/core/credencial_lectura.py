"""La IA lee la foto (o el PDF) de una credencial — v757, D9 del tracker de pendientes.

Al dar de alta una credencial (Planning → Workers → la ficha → Credentials) o al renovarla (Home → «Needs you
today»), la oficina sube la foto de la tarjeta y Claude Sonnet 5.5 lee lo que trae IMPRESO: el tipo, el número,
la clase (carné de conducir), la emisión, la caducidad y el nombre del titular. La app rellena el formulario con
eso y la PERSONA lo comprueba y pulsa «Add»: nada se guarda solo (regla «proponer, no asumir»). ~1 céntimo por foto
(aprobado por el usuario con D9).

· Una tarjeta de High Risk Work trae VARIAS clases (LF, DG, RB…): la primera va al tipo y las demás se dicen, para
  darlas de alta una a una (una credencial por tipo, como el catálogo).
· Las fechas australianas van con el DÍA delante (trampa 54): se le dice al modelo, con el día de hoy en letras.
· Lo que el modelo devuelve es DATO: se valida (tipo del catálogo, fechas posibles, clase de carné) y lo que no
  vale se descarta, nunca se adivina.
· ⚠️ Bajo AppTest no hay clave (`parte_agente.clave_api`, trampa 44): un guardián sustituye `clave_api` y `_llamar`.

Módulo SIN pantalla (por eso sin `_ui`, trampa 61): devuelve códigos de motivo y la pantalla los dice.
"""
import base64
import io
import json
import logging
import time
from datetime import date

try:
    import anthropic
except Exception:            # la app arranca igual sin la librería: solo no lee
    anthropic = None

logger = logging.getLogger(__name__)

MODELO = "claude-sonnet-5-5"
ESFUERZO = "low"
TIEMPO = 30.0            # s por intento: una imagen tarda más que un texto
REINTENTOS = 1
MAX_TOKENS = 8000        # razona por defecto y el razonamiento gasta de aquí (trampa 50)
MAX_PDF = 5 * 1024 * 1024
_BETA_RESPALDO = "server-side-fallback-2026-07-01"

# las clases de High Risk Work que el catálogo tiene, por su código impreso
HRW = {"LF": "Forklift (LF)", "DG": "Dogging (DG)", "RB": "Rigging Basic (RB)",
       "RI": "Rigging Intermediate (RI)", "RA": "Rigging Advanced (RA)", "WP": "EWP / Boom (WP)"}

_MESES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")


def _esquema() -> dict:
    from core import credentials as C
    return {
        "type": "object",
        "properties": {
            "readable": {"type": "boolean"},
            "type": {"type": "string", "enum": list(C.CATALOGO) + [""]},
            "type_other": {"type": "string"},
            "hrw_classes": {"type": "array", "items": {"type": "string", "enum": list(HRW)}},
            "number": {"type": "string"},
            "licence_class": {"type": "string", "enum": list(C.CLASES_LICENCIA)},
            "issued": {"type": "string"},
            "expiry": {"type": "string"},
            "holder_name": {"type": "string"},
        },
        "required": ["readable", "type", "type_other", "hrw_classes", "number", "licence_class", "issued",
                     "expiry", "holder_name"],
        "additionalProperties": False,
    }


_SISTEMA = (
    "You read a photo or scan of a worker's credential card or licence from Australia (construction and lift "
    "installation). Report ONLY what is printed on it. Never guess: leave a field empty when it is not printed or "
    "not legible.\n"
    "Types: «White Card» (general construction induction; it never expires); High Risk Work licence classes: "
    "«Forklift (LF)», «Dogging (DG)», «Rigging Basic (RB)», «Rigging Intermediate (RI)», «Rigging Advanced (RA)», "
    "«EWP / Boom (WP)»; «Working at Heights»; «First Aid» (HLTAID units); «Driver License» (classes C, LR, MR, HR, "
    "HC, MC). Anything else: type «Other» and its name in type_other.\n"
    "A High Risk Work licence can list several classes: put ALL the classes printed in hrw_classes, and the first "
    "one in type.\n"
    "Dates as YYYY-MM-DD. Australian cards print the DAY first: 03/11/2027 is 3 November 2027. issued = date of "
    "issue; expiry = expiry or «valid until» date (empty if the card has none).\n"
    "number = the card or licence number exactly as printed. licence_class only for a driver licence. holder_name = "
    "the name printed on the card.\n"
    "readable = false if this is not a credential or nothing on it can be read."
)


def clave_api() -> str:
    """La de `parte_agente`: vacía bajo AppTest (trampa 44)."""
    from core import parte_agente
    return parte_agente.clave_api()


def disponible(api_key=None) -> bool:
    return anthropic is not None and bool(api_key if api_key is not None else clave_api())


class _Fallo(Exception):
    pass


def _bloque(datos: bytes, mime: str) -> dict:
    """La tarjeta como bloque del mensaje: un PDF tal cual (hasta 5 MB) y una foto en JPEG reducida y girada por su
    EXIF (`chat_ui.foto_para_api`, la del asistente: una sola definición)."""
    if str(mime or "").lower() == "application/pdf" or bytes(datos[:5]) == b"%PDF-":
        if len(datos) > MAX_PDF:
            raise _Fallo("too_big")
        return {"type": "document",
                "source": {"type": "base64", "media_type": "application/pdf",
                           "data": base64.b64encode(datos).decode("ascii")}}
    from core import chat_ui
    try:
        b = chat_ui.foto_para_api(io.BytesIO(datos))
    except Exception as e:
        logger.warning("credencial_lectura: foto ilegible: %s", e)
        raise _Fallo("image")
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b}}


def _llamar(api_key, bloque, hoy):
    """Una llamada. Devuelve `(crudo, info)`; lanza `_Fallo` con el motivo si no hay lectura."""
    cliente = anthropic.Anthropic(api_key=api_key, timeout=TIEMPO, max_retries=REINTENTOS)
    _dia = f"{hoy.day} {_MESES[hoy.month - 1]} {hoy.year}"
    t0 = time.time()
    try:
        r = cliente.beta.messages.create(
            model=MODELO,
            max_tokens=MAX_TOKENS,
            betas=[_BETA_RESPALDO],
            fallbacks="default",
            system=_SISTEMA,
            messages=[{"role": "user", "content": [
                bloque,
                {"type": "text", "text": f"Today is {_dia}. Read this credential."}]}],
            output_config={"effort": ESFUERZO, "format": {"type": "json_schema", "schema": _esquema()}},
        )
    except anthropic.APITimeoutError:
        raise _Fallo("timeout")
    except anthropic.AuthenticationError:
        raise _Fallo("auth")
    except anthropic.RateLimitError:
        raise _Fallo("rate_limit")
    except anthropic.APIStatusError as e:
        raise _Fallo("api_%s" % getattr(e, "status_code", "?"))
    except anthropic.APIConnectionError:
        raise _Fallo("connection")
    # ⚠️ el motivo de parada ANTES de leer: un rechazo o un corte por tokens traen un JSON que no vale
    if r.stop_reason == "refusal":
        raise _Fallo("refusal")
    if r.stop_reason == "max_tokens":
        raise _Fallo("max_tokens")
    _txt = next((b.text for b in r.content if getattr(b, "type", "") == "text"), "")
    try:
        crudo = json.loads(_txt)
    except ValueError:
        raise _Fallo("json")
    u = r.usage
    info = {"seg": round(time.time() - t0, 2), "modelo": str(getattr(r, "model", "") or MODELO),
            "uso": {"in": int(getattr(u, "input_tokens", 0) or 0), "out": int(getattr(u, "output_tokens", 0) or 0)}}
    return crudo, info


def _fecha(v):
    """Una fecha ISO posible (1990-2100), o None. Nada de adivinar formatos: el modelo la da en ISO."""
    try:
        d = date.fromisoformat(str(v or "").strip()[:10])
    except ValueError:
        return None
    return d if date(1990, 1, 1) <= d <= date(2100, 12, 31) else None


def validar(crudo) -> tuple:
    """Del JSON del modelo a lo que el formulario acepta: `(lectura, None)` o `(None, motivo)`.

    lectura = {tipo, tipo_otro, numero, clase, emision, vencimiento (date|None), titular, otras (tipos del catálogo
    impresos en la misma tarjeta), descartado (lo que el modelo dio y no valía)}."""
    from core import credentials as C
    c = crudo if isinstance(crudo, dict) else {}
    if not c.get("readable"):
        return None, "unreadable"
    descartado = []
    tipo = str(c.get("type") or "")
    if tipo not in C.CATALOGO:
        if tipo:
            descartado.append("type")
        tipo = ""
    otro = " ".join(str(c.get("type_other") or "").split())[:60]
    _hrw = []
    for k in c.get("hrw_classes") or []:
        n = HRW.get(str(k))
        if n and n not in _hrw:
            _hrw.append(n)
    if not tipo and _hrw:
        tipo = _hrw[0]
    if not tipo and otro:
        tipo = "Other"
    if tipo != "Other":
        otro = ""
    otras = [n for n in _hrw if n != tipo]
    numero = " ".join(str(c.get("number") or "").split())[:40]
    clase = str(c.get("licence_class") or "")
    if tipo != "Driver License" or clase not in C.CLASES_LICENCIA:
        clase = ""
    emi, ven = _fecha(c.get("issued")), _fecha(c.get("expiry"))
    if str(c.get("issued") or "").strip() and emi is None:
        descartado.append("issued")
    if str(c.get("expiry") or "").strip() and ven is None:
        descartado.append("expiry")
    if tipo in C.SIN_VENCIMIENTO:
        ven = None                      # una White Card no vence (v633): una fecha leída ahí es otra cosa
    if emi and ven and ven < emi:
        descartado.append("expiry")     # caduca antes de emitirse: una de las dos está mal leída → no se pone
        ven = None
    titular = " ".join(str(c.get("holder_name") or "").split())[:80]
    if not (tipo or numero or emi or ven):
        return None, "nothing"
    return {"tipo": tipo, "tipo_otro": otro, "numero": numero, "clase": clase, "emision": emi,
            "vencimiento": ven, "titular": titular, "otras": otras, "descartado": descartado}, None


def leer(datos: bytes, mime: str = "", hoy: date | None = None, api_key=None) -> tuple:
    """Lee una tarjeta: `(lectura, info)` o `(None, motivo)`. Motivos: no_key, too_big, image, unreadable, nothing,
    timeout, auth, rate_limit, api_NNN, connection, refusal, max_tokens, json."""
    api_key = clave_api() if api_key is None else api_key
    if not disponible(api_key):
        return None, "no_key"
    try:
        bloque = _bloque(bytes(datos or b""), mime)
        crudo, info = _llamar(api_key, bloque, hoy or date.today())
    except _Fallo as e:
        return None, str(e)
    lectura, motivo = validar(crudo)
    if lectura is None:
        return None, motivo
    logger.info("credencial_lectura: %s s, %s", info.get("seg"), info.get("uso"))
    return lectura, info


def parecido_nombre(titular: str, nombre: str) -> bool:
    """¿El nombre de la tarjeta y el de la persona comparten alguna palabra (de 2 letras o más)? Sin uno de los dos,
    no se puede decir que NO: True."""
    a = {w for w in str(titular or "").casefold().replace(",", " ").split() if len(w) >= 2}
    b = {w for w in str(nombre or "").casefold().replace(",", " ").split() if len(w) >= 2}
    return not a or not b or bool(a & b)
