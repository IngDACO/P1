"""El agente de WhatsApp (v722, etapa 2): lee los mensajes NUEVOS de los chats de obra y PROPONE.

Lo que propone (E2, decisión del usuario 01/12/2026): el parte de alguien de la cuadrilla, un pendiente para To-do, un
plano o documento, un problema que plantea el constructor, una pregunta que espera respuesta y un compromiso con fecha.
NUNCA actúa: cada propuesta espera el Confirm de la oficina (E3), y un parte confirmado entra en el sistema de partes
de siempre (allí el agente del parte propone el avance contra el plan; este no toca el plan).

Corre en el PUENTE (el PC de la oficina, `whatsapp_puente.py`), no en la app: solo mensajes nuevos de chats de obra, por
lotes (E5). Y está PARAMETRIZADO: todo lo que decide sale de `whatsapp.ajustes()` (qué tipos, el formato del parte de la
empresa, el glosario, las instrucciones de la oficina, el modelo, el esfuerzo y el tope de gasto). Lo que la oficina
confirma o descarta vuelve como MEMORIA en la llamada siguiente.

⚠️ Lo que se le manda va TACHADO (D4) y con IDs cortos (m1, m2…): los de WhatsApp son de 32 caracteres y no aportan.
"""
import json
import logging
import re
import time
from datetime import date

try:
    import anthropic
except Exception:            # pragma: no cover
    anthropic = None

from core import parte_agente as PA
from core import whatsapp as W

logger = logging.getLogger(__name__)

# ⚠️ Súbelo si cambian las instrucciones o el esquema.
# 2 · las preguntas ya respondidas también se devuelven (examen E6, 01/12: «rubbish?», contestada en el mismo lote, no
# salía, y la oficina perdía cuánto tardó la cuadrilla en contestar).
PROMPT_V = 2
TIEMPO = 60.0
REINTENTOS = 1
MAX_TOKENS = 16000
MAX_NUEVOS = 80          # mensajes nuevos por llamada (los demás, en la siguiente)
CONTEXTO = 15            # mensajes anteriores que se le enseñan para entender los nuevos

_INSTRUCCIONES = """\
You read the WhatsApp chats of a lift installation company (Schindler installs and rip-outs) and pick out what the \
office must know about the project. You never act: everything you return is a PROPOSAL that a person in the office \
confirms or dismisses.

Most messages are chit-chat, jokes, private matters, talk about apps or software, or greetings: return NOTHING for \
them. Only return an item when it is clearly about the project and clearly one of these types:
- log: a daily work report from someone of the crew (who did what on site that day). It usually follows the company \
format shown below, but people type it on a phone, in English or Spanish, with typos. `text` = the report itself (the \
work and the issues, as written, without greetings); `day` = the day the work was done (YYYY-MM-DD, normally the day \
of the message); `who` = the author.
- todo: a concrete thing still to be done by the crew that a message states or implies ("installed door headers, not \
tuned yet" -> "Tune the door headers"). `text` = one short imperative line. Only when it is clearly pending work.
- doc: a drawing, plan or technical document file shared for the project (PDF drawings, specs, revisions). Not photos, \
not notes about software. `summary` names the document (and its revision if it has one).
- issue: a problem that the builder, the client or another trade raises about the lift works or that affects them \
(access, damage, cables, rubbish, safety, delays).
- question: a question from the builder, the client or another trade that expects an answer from the crew or the \
company. Not questions inside the crew, not rhetorical ones. Return it EVEN IF a later message already answers it \
(and then also list it in `answered`): the office tracks how fast the crew answers.
- commitment: someone says they will do something on a specific day or by a date ("Friday I'll reduce the boxes"). \
`due` = that date as YYYY-MM-DD, worked out from the message's date ("Friday" said on Monday 30/11/2026 is \
2026-12-04).

Rules:
- Use ONLY the message ids you are given (m1, m2...). Every item cites the message(s) it comes from; an item must \
cite at least one NEW message.
- `summary`: one short line in English (max 140 characters) saying what it is about, with the key words in it.
- Fill every field; use "" or [] when it does not apply.
- Each message's sender comes with a role: crew, office, builder, client, other or unknown. A log or a todo comes from \
the crew or the office; an issue or a question comes from the builder, client or others.
- `answered`: for each OPEN QUESTION listed (and each question you find in the new messages), if a later message from \
the crew or the office answers it, return the question's id and the answering message's id.
- Text marked [hidden] was removed on purpose (passwords and keys): never guess it.
- When in doubt, leave it out: a missed chit-chat line costs nothing, a wrong proposal costs the office time.
"""


def esquema(tipos) -> dict:
    tipos = [x for x in W.TIPOS if x in set(tipos)] or list(W.TIPOS)
    return {
        "type": "object",
        "properties": {
            "items": {"type": "array", "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": tipos},
                    "message_ids": {"type": "array", "items": {"type": "string"}},
                    "summary": {"type": "string"},
                    "who": {"type": "string"},
                    "text": {"type": "string"},
                    "day": {"type": "string"},
                    "due": {"type": "string"},
                },
                "required": ["type", "message_ids", "summary", "who", "text", "day", "due"],
                "additionalProperties": False}},
            "answered": {"type": "array", "items": {
                "type": "object",
                "properties": {"question_id": {"type": "string"}, "answer_id": {"type": "string"}},
                "required": ["question_id", "answer_id"], "additionalProperties": False}},
        },
        "required": ["items", "answered"],
        "additionalProperties": False,
    }


def sistema(aj) -> list:
    """Las instrucciones (iguales para todos) y los ajustes de la empresa (cambian poco): las dos con marca de caché."""
    emp = ["COMPANY SETTINGS (set by the office):",
           "Types the office wants: " + ", ".join(sorted(W.tipos_activos(aj)) or W.TIPOS) + ". Return no other type.",
           "The company's daily log format:\n" + (str(aj.get("log_format") or "").strip() or "-")]
    if str(aj.get("glossary") or "").strip():
        emp.append("Glossary of the company's words:\n" + str(aj["glossary"]).strip())
    if str(aj.get("instructions") or "").strip():
        emp.append("Extra instructions from the office:\n" + str(aj["instructions"]).strip())
    return [{"type": "text", "text": _INSTRUCCIONES, "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": "\n\n".join(emp), "cache_control": {"type": "ephemeral"}}]


def linea(alias, m) -> str:
    """Una línea por mensaje: `[m3] 30/11/2026 14:20 · Mick (builder) · image: texto ↪ m1 [file: x.pdf]`."""
    kind = str(m.get("kind", "") or "").replace("Message", "").replace("extendedText", "text").replace(
        "conversation", "text")
    s = "[%s] %s · %s (%s) · %s: %s" % (alias, m.get("cuando", ""), m.get("sender", "") or "?",
                                          m.get("rol", "") or "unknown", kind or "text",
                                          (m.get("text", "") or "").replace("\n", " / "))
    if m.get("reply_alias"):
        s += " ↪ reply to %s" % m["reply_alias"]
    if m.get("file"):
        s += " [file: %s]" % m["file"]
    return s


def contenido(chat, obra, nuevos, contexto, abiertas, memoria, hoy_txt) -> list:
    """El mensaje del usuario. `nuevos`/`contexto`/`abiertas`: [(alias, m)]; `memoria`: líneas de lo decidido."""
    b = []
    if memoria:
        b.append({"type": "text", "text": "WHAT THE OFFICE DECIDED BEFORE (learn from it):\n" + "\n".join(memoria)})
    b.append({"type": "text", "text": "%s\nCHAT: %s\nJOB: %s" % (hoy_txt, chat, obra or "(not tied to a project yet)")})
    if abiertas:
        b.append({"type": "text", "text": "OPEN QUESTIONS (nobody has answered them yet):\n"
                  + "\n".join(linea(a, m) for a, m in abiertas)})
    if contexto:
        b.append({"type": "text", "text": "EARLIER MESSAGES (context only, already read):\n"
                  + "\n".join(linea(a, m) for a, m in contexto)})
    b.append({"type": "text", "text": "NEW MESSAGES:\n" + "\n".join(linea(a, m) for a, m in nuevos)
              + "\n<end of messages>"})
    return [{"role": "user", "content": b}]


class Fallo(Exception):
    """Sin lectura. `motivo` dice por qué y `usd`, lo que costó: ⚠️ v780 · WHA-04: una respuesta cortada o que no vale también se
    PAGA, y sin contarla el mismo lote se mandaba cada 5 min (hasta 50 USD al día) sin que el tope lo frenara."""
    def __init__(self, motivo, usd=0.0):
        super().__init__(motivo)
        self.motivo, self.usd = str(motivo), float(usd or 0.0)

    @property
    def del_lote(self) -> bool:
        """¿Falla por LO QUE SE LE MANDA (un lote más corto puede valer) o porque el servicio no contesta?"""
        return self.motivo in ("refusal", "max_tokens", "json", "timeout")


def _usd_de_un_corte(mensajes, aj) -> float:
    """Lo que PUDO costar una llamada cortada por tiempo (la API no lo dice): la entrada y lo que se escribe en `TIEMPO` segundos,
    por cada intento. Se cuenta de más a propósito: es un tope de gasto."""
    ent = len(json.dumps(mensajes, ensure_ascii=False)) + sum(len(x["text"]) for x in sistema(aj))
    return round((1 + REINTENTOS) * PA.coste_usd({"in": ent // 3, "out": int(TIEMPO * 80)}), 5)


def _llamar(api_key, aj, mensajes, schema):
    if anthropic is None:
        raise Fallo("sin_sdk")
    cliente = anthropic.Anthropic(api_key=api_key, timeout=TIEMPO, max_retries=REINTENTOS)
    t0 = time.time()
    try:
        r = cliente.beta.messages.create(
            model=str(aj.get("model") or W.AJUSTES_POR_DEFECTO["model"]),
            max_tokens=MAX_TOKENS,
            betas=[PA._BETA_RESPALDO],
            fallbacks="default",
            system=sistema(aj),
            messages=mensajes,
            output_config={"effort": str(aj.get("effort") or "low"),
                           "format": {"type": "json_schema", "schema": schema}},
        )
    except anthropic.APITimeoutError:
        raise Fallo("timeout", _usd_de_un_corte(mensajes, aj))
    except anthropic.AuthenticationError:
        raise Fallo("auth")
    except anthropic.RateLimitError:
        raise Fallo("rate_limit")
    except anthropic.APIStatusError as e:
        raise Fallo("api_%s" % getattr(e, "status_code", "?"))
    except anthropic.APIConnectionError:
        raise Fallo("connection")
    u = r.usage                             # v780 · lo que costó, ANTES de saber si vale
    uso = {"in": int(getattr(u, "input_tokens", 0) or 0), "out": int(getattr(u, "output_tokens", 0) or 0),
           "cache_r": int(getattr(u, "cache_read_input_tokens", 0) or 0),
           "cache_w": int(getattr(u, "cache_creation_input_tokens", 0) or 0)}
    usd = PA.coste_usd(uso)
    # ⚠️ El motivo de parada ANTES de leer (trampa 50): un rechazo o un corte traen un JSON que no vale.
    if r.stop_reason in ("refusal", "max_tokens"):
        raise Fallo(r.stop_reason, usd)
    txt = next((b.text for b in r.content if getattr(b, "type", "") == "text"), "")
    try:
        crudo = json.loads(txt)
    except ValueError:
        raise Fallo("json", usd)
    return crudo, {"seg": round(time.time() - t0, 2), "modelo": str(getattr(r, "model", "") or ""), "uso": uso, "usd": usd}


def _fecha(s) -> str:
    s = str(s or "").strip()
    try:
        return date.fromisoformat(s[:10]).isoformat()
    except Exception:
        return ""


def validar(crudo, alias_nuevos, alias_todos, alias_abiertas, tipos) -> tuple:
    """Del JSON del modelo a lo que se acepta: `(items, respuestas)` con los IDs ya REALES. Se descarta lo que cite IDs
    que no se le dieron, lo que no cite ningún mensaje NUEVO, lo de un tipo apagado y lo vacío."""
    tipos = set(tipos)
    items, respuestas = [], []
    preguntas = set(alias_abiertas)          # alias de las preguntas que se pueden dar por respondidas
    for it in (crudo or {}).get("items") or []:
        tp = str(it.get("type", ""))
        ids = [str(x).strip() for x in (it.get("message_ids") or []) if str(x).strip()]
        resumen = re.sub(r"\s+", " ", str(it.get("summary", "") or "")).strip()[:200]
        if tp not in tipos or not ids or any(x not in alias_todos for x in ids):
            continue
        if not any(x in alias_nuevos for x in ids) or not resumen:
            continue
        texto = str(it.get("text", "") or "").strip()
        if tp in ("log", "todo") and not texto:
            texto = resumen
        if tp == "question":
            preguntas.add(ids[0])
        items.append({"type": tp, "message_ids": [alias_todos[x] for x in ids], "summary": resumen,
                      "who": str(it.get("who", "") or "").strip()[:80], "text": texto[:4000],
                      "day": _fecha(it.get("day")), "due": _fecha(it.get("due"))})
    for r in (crudo or {}).get("answered") or []:
        q, a = str(r.get("question_id", "")).strip(), str(r.get("answer_id", "")).strip()
        if q in preguntas and a in alias_nuevos:
            respuestas.append({"question": alias_todos[q], "answer": alias_todos[a]})
    return items, respuestas


def leer(chat, obra, nuevos, contexto, abiertas, aj, memoria=None, hoy_txt="", api_key=None, llamar=None) -> tuple:
    """Una lectura de un lote de un chat. `nuevos`/`contexto`/`abiertas`: listas de mensajes (dicts con `id`, `cuando`,
    `sender`, `rol`, `kind`, `text`, `reply_to`, `file`), YA TACHADOS. Devuelve `(items, respuestas, info)`; lanza
    `Fallo` con el motivo si no hay lectura. `llamar` sustituye la llamada (los guardianes)."""
    alias, n = {}, 0
    for m in list(abiertas) + list(contexto) + list(nuevos):
        if m["id"] not in alias:
            n += 1
            alias[m["id"]] = "m%d" % n

    def con_alias(ms):
        out = []
        for m in ms:
            mm = dict(m)
            if m.get("reply_to") in alias:
                mm["reply_alias"] = alias[m["reply_to"]]
            out.append((alias[m["id"]], mm))
        return out

    inv = {v: k for k, v in alias.items()}
    a_nuevos = {alias[m["id"]] for m in nuevos}
    a_abiertas = {alias[m["id"]] for m in abiertas}
    tipos = W.tipos_activos(aj)
    msgs = contenido(chat, obra, con_alias(nuevos), con_alias(contexto), con_alias(abiertas), memoria or [], hoy_txt)
    if llamar is not None:
        crudo, info = llamar(aj, msgs, esquema(tipos))
    else:
        clave = api_key if api_key is not None else PA.clave_api()
        if not clave:
            raise Fallo("sin_clave")
        crudo, info = _llamar(clave, aj, msgs, esquema(tipos))
    try:
        items, resp = validar(crudo, a_nuevos, inv, a_abiertas, tipos)
    except Exception as e:                  # v780 · un JSON con otra forma: también se pagó
        logger.warning("whatsapp_agente.leer: %s", type(e).__name__)
        raise Fallo("json", (info or {}).get("usd", 0.0))
    return items, resp, info


def hoy_txt(hoy) -> str:
    """⚠️ El mes en letras (trampa 54: con «03/11» un modelo entendió marzo)."""
    return "Today is %s %d %s (%s). Dates in messages are DD/MM/YYYY, day first." % (
        hoy.strftime("%A"), hoy.day, hoy.strftime("%B %Y"), hoy.strftime("%d/%m/%Y"))


def memoria(propuestas, maximo=20) -> list:
    """Lo que la oficina confirmó o descartó, lo más nuevo primero: así aprende lo que a ESTA empresa le sirve."""
    out = []
    for r in propuestas:
        # v780 · lo que decidió una PERSONA, de lo que propone él: ni lo que borró su autor ni las fotos (las propone el puente)
        if r.get("Status") in (W.CONFIRMADA, W.DESCARTADA) and r.get("DecidedBy") and r.get("Type") in W.TIPOS:
            out.append("- %s %s: %s" % ("confirmed" if r["Status"] == W.CONFIRMADA else "DISMISSED (not useful)",
                                        r.get("Type", ""), str(r.get("Summary", ""))[:140]))
        if len(out) >= maximo:
            break
    return out
