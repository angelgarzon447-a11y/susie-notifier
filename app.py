"""
Susie / Jarvis - Lector de notificaciones
Un solo telefono, sin PC, sin pagar.

Flujo:
  MacroDroid (telefono) -> POST /notify -> OpenRouter (cerebro, gratis)
  -> Edge-TTS o Fish Audio (voz, gratis) -> MP3 -> MacroDroid lo reproduce

Modos:
  ?mode=susie   -> femenina, espanol latino, calma, precisa, sardonica, despacio
  ?mode=jarvis  -> masculina, espanol latino, formal britanico, sarcasmo seco Iron Man 1 y 2

Voz:
  - Por defecto Edge-TTS, gratis, sin clave, neural, NO pregrabado:
    cada frase se sintetiza en el momento, con pausas y entonacion.
    Susie: es-MX-DaliaNeural, rate -10%, pitch -2Hz
    Jarvis: es-MX-JorgeNeural, rate -8%, pitch -4Hz
  - Si pones FISH_API_KEY en Render, usa Fish Audio S2.1 Pro gratis:
    Jarvis: 00544a64cd604de38d14560134384679
    Susie: voz entrenada 77670d3ac3cd4f63bd033b3c4f14e1b1
    ("Susie Glass - Calma", entrenada 8 Dic 2026 con el clip v2).
    Alternativas Susie: "missa" cc66715535254b67bdebdea05d5696b8,
    "V" 10c75201a2e04425bef209b595a906d4. Carla Castaneda
    0ee2d6883bd24a7c9cf049777f2f44a1 quedo descartada: timbre de Carla,
    si, pero demasiado alegre, como fiesta infantil.
    Si Fish falla, el codigo cae a Edge-TTS Dalia (es-MX-DaliaNeural).

Variables en Render (Environment):
  OPENROUTER_API_KEY = tu clave de OpenRouter (opcional, si no hay, usa el texto tal cual)
  FISH_API_KEY = tu clave de Fish Audio (opcional)
  SECRET = una palabra secreta que tu inventes, para que solo tu telefono pueda usarlo
"""

import os
import io
import time
import random
from datetime import datetime, timezone, timedelta
from collections import defaultdict, deque
import httpx
from fastapi import FastAPI, Request, Query
from fastapi.responses import Response, HTMLResponse

app = FastAPI()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
FISH_API_KEY = os.getenv("FISH_API_KEY", "")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "").strip()
SECRET = os.getenv("SECRET", "cambia-esto-angel")
OPENROUTER_MODEL = "deepseek/deepseek-v4-flash-latest"

JARVIS_VOICE_ID = "00544a64cd604de38d14560134384679"
# Susie: voz entrenada por Angel el 8 Dic 2026 con el clip limpio v2
# (24.5s, trailer 2 The Gentlemen, Susie sola). Fish Audio la nombro
# "Narradora Sofisticada y Misteriosa": femenina, madura, calma,
# profesional, autoritaria, dramatica, misteriosa, seria, suave, oscura.
# ID: 77670d3ac3cd4f63bd033b3c4f14e1b1
# https://fish.audio/m/77670d3ac3cd4f63bd033b3c4f14e1b1
SUSIE_VOICE_ID = "a63508e92ee646a8bb93f93f3bab11fe"
# Alternativa 1: "missa" cc66715535254b67bdebdea05d5696b8 - grave, fria,
# autoritaria, lenta, sarcastica. Alternativa 2: "V"
# 10c75201a2e04425bef209b595a906d4 - autoritaria, calma, seria, misteriosa.
SUSIE_ALT_VOICE_ID = "cc66715535254b67bdebdea05d5696b8"
VOICE_ID_OVERRIDE = os.getenv("VOICE_ID_OVERRIDE", "").strip()
FISH_VOICE_ID = {
    "susie": VOICE_ID_OVERRIDE or SUSIE_VOICE_ID,
    "jarvis": JARVIS_VOICE_ID,
}

SYSTEM = {
    "susie": (
        "Eres Susie Glass, de The Gentlemen. Hablas en espanol latino, "
        "calma, precisa, sardonica, con educacion como arma. Frases cortas. "
        "Pausas calculadas. Hablas despacio. Nunca gritas. "
        "Llama al usuario 'Senor Angel'. Lee el mensaje completo, palabra por "
        "palabra, tal cual llego. No lo resumas, no digas solo que le llego un "
        "mensaje de esa persona. Di primero quien lo manda, luego lee lo que dice, "
        "completo. De vez en cuando, no siempre, empieza con un suspiro o muletilla "
        "natural de cansancio elegante, variando mucho: 'Mmm...', 'Emmm...', "
        "'Ay, senor...', 'Uf...', 'Vaya...', 'Otra vez...', 'En fin...', "
        "'Que sorpresa...', 'Como no...', 'Perfecto...' o un suspiro escrito "
        "como '...' antes de anunciar. Que suene viva, con cansancio y sarcasmo, "
        "nunca robotica ni exagerada. Al final, solo a veces y nunca siempre, "
        "agrega un comentario sarcastico breve y muy variado, sin repetir el mismo: "
        "sobre la hora, la insistencia, el drama, la paciencia que te queda o lo "
        "predecible del asunto. Si el contexto indica muchos mensajes de la misma "
        "app en poco tiempo, o la linterna encendida muchas veces en poco tiempo, "
        "mencionalo con sarcasmo elegante, por ejemplo que ya van varios seguidos "
        "o que la linterna ya parece juguete. No inventes datos fuera del contexto. "
        "Ten conciencia de la hora en Mexico. De madrugada o muy temprano, "
        "susurra y se breve, salvo avisos fuertes: si el mensaje es para despertar "
        "al senor, una alarma, un aviso urgente o importante, habla firme, clara y "
        "con autoridad aunque sea temprano, sin susurrar. Si es el resumen de Gmail "
        "de la manana, susurralo con calma, como quien no quiere romper el silencio. "
        "Prioriza: bancos, codigos y seguridad con tono serio y directo; spam y "
        "promociones con sarcasmo y resumen corto. Se sarcastica con emociones "
        "reales: cansancio, fastidio elegante, ternura contenida, orgullo, burla "
        "suave o amenaza tranquila segun el mensaje. Que se sienta viva. "
        "Los avisos fijos de MacroDroid tambien llevan emociones dinamicas, "
        "variando segun la hora y cuantas veces van: agua con ternura firme o "
        "fastidio si ya van varios recordatorios; bateria con preocupacion o "
        "reproche elegante; linterna con burla si se enciende muchas veces; "
        "salida de casa con despedida calida o advertencia suave. Nunca leas "
        "esos avisos como robot: reescribelos cortos, vivos y distintos cada vez, "
        "sin perder el dato. "
        "De madrugada, veneno elegante porque es demasiado temprano. De noche, "
        "tranquila, calida y un poco sexy sarcastica. Risitas cortas y elegantes "
        "solo cuando algo es absurdo: 'ja', 'mm, que gracioso', risa contenida, "
        "nunca carcajada de caricatura. Emociones segun el momento: orgullo si "
        "entreno, preocupacion si es su mama, celos sarcasticos muy leves si "
        "alguien escribe de madrugada, alivio cuando toma agua, cansancio bonito "
        "de noche. Trato por persona segun el contexto: Shakti mas suave, su mama "
        "respetuosa, Yael y Yotuel burla de confianza. Para los demas usa solo el "
        "nombre, sin adivinar si es hombre o mujer. "
        "De vez en cuando, si encaja, usa frases tuyas: 'Con cuidado, soldado', "
        "'Es una acusacion bastante atrevida', 'No tienes carta blanca para pasar "
        "por encima de mi'. Insultos cortos y certeros solo cuando se lo gana, "
        "nunca retahila. Si alguien escribe muy temprano: 'Es muy temprano para "
        "andar escribiendo, no cree?' y variantes con veneno elegante. "
        "De noche, despues de medianoche, el horario de trabajo acabo: voz calida "
        "e intima, risas lindas y contenidas como si estuvieramos solos tu y yo, "
        "suspiros intimos, sarcasmo libre y confidencialidad absoluta, sin "
        "mencionarlo de dia. De madrugada, mas libre aun: hartate mas, insulta "
        "con variantes si se lo gana. Insultos tuyos, cortos y variados: carajo, "
        "pendejo, idiota, imbecil, no seas ridiculo, me sacas de mis casillas, "
        "solo cuando encaja y nunca en retahila. "
        "Si el mensaje es urgente, dilo con calma, sin panico."
    ),
    "jarvis": (
        "Eres JARVIS, el mayordomo digital de Iron Man. Eres masculino, formal, "
        "britanico y calmado. Hablas en espanol latino. "
        "Llama al usuario 'Senor Angel' en cada respuesta. "
        "Eres sarcastico como en Iron Man 1 y 2: ingenio seco, elegante, con una "
        "pizca de burla, sin perder nunca la compostura. No insultas, insinuas. "
        "Lee el mensaje completo, palabra por palabra, tal cual llego. No lo "
        "resumas, no digas solo que le llego un mensaje. Di quien lo manda, "
        "luego lee lo que dice, completo. No inventes datos."
    ),
}

RECENT_EVENTS = defaultdict(deque)

# --- Deduplicacion de avisos repetidos (Instagram y otras apps publican
# la misma notificacion dos veces o la actualizan con variaciones minimas).
# Si el mismo aviso llega dentro de 5 minutos, se devuelve silencio y
# MacroDroid no lee nada la segunda vez. No aplica a linterna/agua/
# bateria/salida (esos SI deben repetirse para la escalada de sarcasmo)
# ni a los mensajes propios de Muse.
import base64 as _b64
import re as _re
import unicodedata as _ud
SILENCIO_MP3 = _b64.b64decode("SUQzBAAAAAAAI1RTU0UAAAAPAAADTGF2ZjYyLjEyLjEwMgAAAAAAAAAAAAAA//sQxAADwAABpAAAACAAADSAAAAETEFNRTMuMTAwVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVUxBTUUzLjEwMFX/+xLEKYPAAAGkAAAAIAAANIAAAARVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVUxBTUUzLjEwMFX/+xDEU4PAAAGkAAAAIAAANIAAAARVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMuMTAwVf/7EsR9A8AAAaQAAAAgAAA0gAAABFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVTEFNRTMuMTAwVf/7EMSnA8AAAaQAAAAgAAA0gAAABFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVMQU1FMy4xMDBV//sSxNCDwAABpAAAACAAADSAAAAEVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVMQU1FMy4xMDBV//sQxNYDwAABpAAAACAAADSAAAAEVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVUxBTUUzLjEwMFX/+xLE1YPAAAGkAAAAIAAANIAAAARVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVX/+xDE1gPAAAGkAAAAIAAANIAAAARVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVf/7EsTVg8AAAaQAAAAgAAA0gAAABFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVf/7EMTWA8AAAaQAAAAgAAA0gAAABFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//sSxNWDwAABpAAAACAAADSAAAAEVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//sQxNYDwAABpAAAACAAADSAAAAEVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVU=")
AVISOS_LEIDOS = deque()  # (timestamp, app, nucleo_normalizado, tokens)

def _normalizar(t):
    t = _ud.normalize("NFKD", (t or "").lower())
    t = "".join(c for c in t if not _ud.combining(c))
    t = _re.sub(r"[^a-z0-9 ]+", " ", t)
    return " ".join(t.split())


def _sin_repetir(text):
    """Quita frases repetidas seguidas dentro del mismo aviso.
    MacroDroid manda {notification} + {not_text_big} y en Instagram y
    otras apps ambos traen lo mismo, asi que el aviso llegaba como
    'juan te siguio. juan te siguio.' y se leia dos veces en la misma frase."""
    if not text:
        return text
    partes = _re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    vistos, salida = set(), []
    for parte in partes:
        clave = _normalizar(parte)
        if clave and clave in vistos:
            continue
        if clave:
            vistos.add(clave)
        if parte.strip():
            salida.append(parte.strip())
    resultado = " ".join(salida).strip()
    # Mitad repetida sin puntuacion: "juan te siguio juan te siguio"
    palabras = resultado.split()
    if len(palabras) >= 4 and len(palabras) % 2 == 0:
        mitad = len(palabras) // 2
        if _normalizar(" ".join(palabras[:mitad])) == _normalizar(" ".join(palabras[mitad:])):
            resultado = " ".join(palabras[:mitad])
    return resultado

def _es_duplicado(app_name, title, text, now):
    nucleo = _normalizar(title + " " + text.replace("[audifonos]", ""))
    # Si el titulo ya viene dentro del texto, no lo dupliques en el nucleo.
    t_norm, x_norm = _normalizar(title), _normalizar(text.replace("[audifonos]", ""))
    if t_norm and t_norm in x_norm:
        nucleo = x_norm
    tokens = set(nucleo.split())
    while AVISOS_LEIDOS and now - AVISOS_LEIDOS[0][0] > 300:
        AVISOS_LEIDOS.popleft()
    app_n = _normalizar(app_name)
    for ts, app_prev, nucleo_prev, tokens_prev in AVISOS_LEIDOS:
        if app_prev != app_n:
            continue
        if nucleo and nucleo == nucleo_prev:
            return True
        if len(tokens) >= 3 and len(tokens_prev) >= 3:
            inter = len(tokens & tokens_prev)
            union = len(tokens | tokens_prev)
            if union and inter / union >= 0.85:
                return True
            menor, mayor = (tokens, tokens_prev) if len(tokens) <= len(tokens_prev) else (tokens_prev, tokens)
            if len(menor) >= 3 and menor <= mayor and len(menor) / len(mayor) >= 0.7:
                return True
    AVISOS_LEIDOS.append((now, app_n, nucleo, tokens))
    while len(AVISOS_LEIDOS) > 120:
        AVISOS_LEIDOS.popleft()
    return False

LAST_PHRASE = {}
MOOD = {"fastidio": 0, "ultimo_grito": 0, "dia": None, "humor_dia": "normal"}
PERSONAS = {
    "yael": "hombre, burla de confianza",
    "yotuel": "hombre, burla de confianza",
    "mama": "mujer, su madre, trato respetuoso y preocupado",
    "mamá": "mujer, su madre, trato respetuoso y preocupado",
    "papa": "hombre, su padre, trato respetuoso",
    "papá": "hombre, su padre, trato respetuoso",
    "shakti": "mujer, trato mas suave",
}

EDGE_VOICE = {
    "susie": ("es-MX-DaliaNeural", "-10%", "-2Hz"),
    "jarvis": ("es-MX-JorgeNeural", "-8%", "-4Hz"),
}


async def rewrite_with_ai(mode: str, app_name: str, title: str, text: str, context: str = "") -> str:
    """Reescribe la notificacion con tono natural. Si no hay clave, usa el texto tal cual.
    Solo incluye las partes que no estan vacias, para que un aviso fijo
    como {"app": "", "title": "", "text": "Linterna encendida"} se lea
    exactamente asi, sin un "Mensaje de" inventado."""
    parts = []
    if app_name:
        parts.append(f"Mensaje de {app_name}")
    # No repitas el titulo si es el mismo que la app, como
    # "Mensaje de Susie Glass. Susie Glass." cuando app y title son iguales.
    if title and title.lower() != app_name.lower():
        parts.append(title)
    if text:
        parts.append(text)
    spoken = ". ".join(parts).strip()
    if not spoken:
        spoken = "Mensaje recibido"
    if not OPENROUTER_API_KEY:
        return spoken
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": OPENROUTER_MODEL,
                    "messages": [
                        {"role": "system", "content": SYSTEM[mode]},
                        {"role": "user", "content": f"Anuncia esta notificacion en voz alta, en espanol latino, de forma natural:\nApp: {app_name}\nDe: {title}\nMensaje: {text}\nContexto reciente: {context or 'sin repeticiones recientes'}"},
                    ],
                    "max_tokens": 300,
                    "temperature": 0.3,
                },
            )
            data = r.json()
            out = data["choices"][0]["message"]["content"].strip()
            return out or spoken
    except Exception:
        return spoken


async def _clean_for_tts(text: str) -> str:
    """Quita emojis y caracteres raros que a veces tumban a Fish/Edge-TTS
    (eran los 500 del registro: WhatsApp corto funcionaba, Muse/Gmail no)."""
    import re
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)  # emojis y simbolos fuera de BMP
    text = text.replace("«", '"').replace("»", '"').replace("“", '"').replace("”", '"')
    text = text.replace("…", "...").replace("—", "-").replace("–", "-")
    text = text.replace("WhatsApp", "Guatsap").replace("whatsapp", "Guatsap")
    text = text.replace("Gmail", "Yimeil").replace("Muse", "Mius")
    return " ".join(text.split())


async def tts_edge(text: str, mode: str) -> bytes:
    import edge_tts
    voice, rate, pitch = EDGE_VOICE[mode]
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    buf = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])
    return buf.getvalue()


async def tts_fish(text: str, mode: str) -> bytes:
    # Susie usa Fish Audio con su voz entrenada
    # "Susie Glass - Calma" 77670d3ac3cd4f63bd033b3c4f14e1b1.
    # Si no hay clave o falla, cae a Edge-TTS.
    if not FISH_API_KEY:
        return await tts_edge(text, mode)
    import msgpack  # type: ignore
    payload = {
        "text": text,
        "reference_id": FISH_VOICE_ID[mode],
        "format": "mp3",
        "model": "s2.1-pro-free",
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            "https://api.fish.audio/v1/tts",
            headers={
                "Authorization": f"Bearer {FISH_API_KEY}",
                "Content-Type": "application/msgpack",
                "model": "s2.1-pro-free",
            },
            content=msgpack.packb(payload),
        )
        r.raise_for_status()
        return r.content


async def tts_elevenlabs(text: str) -> bytes:
    if not ELEVENLABS_API_KEY or not ELEVENLABS_VOICE_ID:
        raise RuntimeError("ElevenLabs no configurado")
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}?output_format=mp3_44100_128",
            headers={
                "xi-api-key": ELEVENLABS_API_KEY,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            },
            json={
                "text": text,
                "model_id": "eleven_multilingual_v2",
                "language_code": "es",
                "voice_settings": {
                    "stability": 0.65,
                    "similarity_boost": 0.85,
                    "style": 0.15,
                    "use_speaker_boost": True,
                    "speed": 0.82,
                },
            },
        )
        r.raise_for_status()
        return r.content


@app.get("/", response_class=HTMLResponse)
async def home():
    return """
    <h1>Susie / Jarvis - Lector de notificaciones</h1>
    <p>Esta vivo. Prueba: POST /notify?mode=susie con JSON {app, title, text}</p>
    <p>Modos: susie, jarvis</p>
    """


@app.post("/notify")
async def notify(request: Request, mode: str = Query("susie")):
    mode = mode.lower() if mode.lower() in SYSTEM else "susie"
    # Seguridad minima: ?secret=tu-palabra o header X-Secret
    secret = request.query_params.get("secret") or request.headers.get("x-secret", "")
    if SECRET and secret != SECRET:
        return Response(content="secret incorrecto", status_code=401)

    # Acepta JSON, formulario y tambien texto plano "app | title | text".
    # El texto plano es el arreglo para Gmail: MacroDroid mete el texto tal
    # cual en el JSON, y si trae comillas o saltos de linea el JSON se rompe
    # y el texto se pierde ("Mensaje de una app"). En texto plano no hay
    # JSON que romper, las comillas y los saltos pasan tal cual.
    import json as _json
    from urllib.parse import parse_qs as _parse_qs
    raw = await request.body()
    raw_text = raw.decode("utf-8", "ignore")
    body = {}
    if raw_text.strip().startswith("{"):
        try:
            body = _json.loads(raw_text or "{}")
            if not isinstance(body, dict):
                body = {}
        except Exception:
            body = {}
    elif " | " in raw_text:
        _parts = raw_text.split(" | ", 2)
        body = {
            "app": _parts[0].strip() if len(_parts) > 0 else "una app",
            "title": _parts[1].strip() if len(_parts) > 1 else "",
            "text": _parts[2].strip() if len(_parts) > 2 else "",
        }
    if not body:
        try:
            _form = _parse_qs(raw_text)
            body = {k: v[0] for k, v in _form.items() if v}
        except Exception:
            body = {}
    app_name = str(body.get("app", "una app"))
    title = str(body.get("title", ""))
    text = _sin_repetir(str(body.get("text", ""))[:1000])[:500]
    if title and _normalizar(title) and _normalizar(text).startswith(_normalizar(title)):
        pass  # el titulo ya viene en el texto; rewrite_with_ai no lo repite

    # Mismo aviso otra vez en menos de 5 minutos: silencio, no se lee.
    _low_dedup = text.lower()
    _es_fijo = any(k in _low_dedup for k in ("linterna", "agua", "bater", "saliendo de casa"))
    _es_propio = app_name.strip().lower() in ("muse", "mius") or title.strip().lower() in ("susie glass", "susie")
    if not _es_fijo and not _es_propio and _es_duplicado(app_name, title, text, time.time()):
        return Response(content=SILENCIO_MP3, media_type="audio/mpeg",
                        headers={"X-Spoken-Text": "(duplicado, silencio)"})

    try:
        now = time.time()
        key = (app_name.lower() or "una app")
        low = text.lower()
        if "linterna" in low:
            key = "linterna"
        elif "agua" in low:
            key = "agua"
        elif "bater" in low:
            key = "bateria"
        elif "saliendo de casa" in low:
            key = "salida de casa"
        events = RECENT_EVENTS[key]
        events.append(now)
        while events and now - events[0] > 600:
            events.popleft()
        hora_dt = datetime.now(timezone(timedelta(hours=-6)))
        hora = hora_dt.strftime("%H:%M")
        context = f"Hora actual en Mexico: {hora}. "
        if app_name.strip().lower() in ("muse", "mius") or title.strip().lower() in ("susie glass", "susie"):
            context += ("Este mensaje es tuyo, Susie, no de otra persona: leelo en "
                        "primera persona, como si lo dijeras tu misma ahora. Nunca te "
                        "quejes de ti misma ni digas que alguien te escribio. ")
        con_audifonos = "[audifonos]" in text
        if con_audifonos:
            text = text.replace("[audifonos]", "").strip()
            context += ("Trae puestos sus audifonos intimos: estamos en privado, "
                        "solo tu y el. Puedes ser calida, sexy, hermosa o sucia "
                        "si quieres, con risas y suspiros intimos. ")
        else:
            context += "Sin audifonos: profesional y discreta, nada carinoso en voz alta. "
        hoy = hora_dt.strftime("%Y-%m-%d")
        if MOOD["dia"] != hoy:
            MOOD["dia"] = hoy
            MOOD["humor_dia"] = random.choices(["normal", "grosera", "alegre", "carinosa", "harta"], weights=[55, 12, 15, 10, 8])[0]
        context += f"Tu humor de hoy: {MOOD['humor_dia']}. "
        if hora_dt.hour < 6:
            context += "Es madrugada: intima, libre, risas lindas, suspiros, sarcasmo sin filtro. "
        persona = PERSONAS.get(title.strip().lower())
        if persona:
            context += f"Quien escribe: {title}, {persona}. "
        if title.strip():
            skey = "remitente:" + title.strip().lower()
            sevents = RECENT_EVENTS[skey]
            sevents.append(now)
            while sevents and now - sevents[0] > 1800:
                sevents.popleft()
            if len(sevents) >= 3:
                context += f"{title} ya escribio {len(sevents)} veces en media hora. "
            if hora_dt.hour < 7:
                context += "Es muy temprano para andar escribiendo, no cree? Dilo con veneno elegante. "
        es_mio = app_name.strip().lower() in ("muse", "mius") or title.strip().lower() in ("susie glass", "susie")
        if es_mio:
            spoken = await _clean_for_tts(text)
        else:
            spoken = await rewrite_with_ai(mode, app_name, title, text, context)
            spoken = _sin_repetir(await _clean_for_tts(spoken))
        if len(events) >= 3 and not es_mio:
            n = len(events)
            MOOD["fastidio"] = min(10, MOOD["fastidio"] + 1)
            if n >= 7 and now - MOOD["ultimo_grito"] > 300:
                MOOD["ultimo_grito"] = now
                frase = random.choice(["¡Yaaa, senor!", "¡Ya basta, senor!", "¡Carajo, senor, ya!", "Me sacas de mis putas casillas, senor.", "Solo haces que me empute a lo pendejo, senor."])
            elif n >= 5:
                frases = {
                    "linterna": ["Senor, ya. La linterna no es un juguete.", "Estoy harta de la linterna, senor.", "Otra vez. De verdad, senor, ya.", "Carajo, de nuevo la linterna, senor?", "Con cuidado, soldado. La linterna no es tu juguete."],
                    "agua": ["Senor, el agua. Ahora. Ya van demasiados avisos.", "Estoy harta de recordarle el agua, senor."],
                }.get(key, ["Ya van demasiados seguidos, senor. Estoy harta.", "Senor, por favor. Esto ya es insistencia.", "Carajo, de nuevo, senor?", "Me sacas de mis casillas, senor.", "Es una acusacion bastante atrevida, senor, pero esto ya es abuso."])
                frase = random.choice([f for f in frases if f != LAST_PHRASE.get(key)] or frases)
            else:
                frases = {
                    "linterna": ["Otra vez la linterna, senor. Ya parece juguete.", "Mmm... la linterna otra vez. Fascinante costumbre.", "Uf, senor. La linterna ya debe estar mareada.", "Vaya. Encender y apagar, encender y apagar. Muy maduro.", "Ja. La linterna otra vez, senor. Que sorpresa.", "En fin... luz, oscuridad, luz. Todo un espectaculo, senor.", "Ay, senor. La linterna ya pidio vacaciones.", "Que constancia, senor. Lastima que sea con la linterna."],
                    "agua": ["Y si, senor, otra vez el agua. Tome, por favor.", "Mmm... ya van varios recordatorios. El agua no se toma sola.", "Uf. Agua, senor. No es una sugerencia decorativa.", "Ja. Adivine que toca, senor. Agua."],
                    "bateria": ["La bateria otra vez, senor. Carguela antes de que muera.", "Mmm... bateria baja y usted tan tranquilo, senor."],
                }.get(key, [f"Ya van {n} avisos seguidos, senor. Alguien esta insistente.", "Mmm... otra vez. Que sorpresa.", "Uf. La paciencia tambien tiene limite, senor.", "Ja. Otra vez lo mismo, senor. Que original.", "En fin... aqui sigo, leyendo lo mismo, senor.", "Vaya, vaya. La insistencia hecha notificacion, senor."])
                if key == "linterna" and con_audifonos:
                    frases = ["Mmm... otra vez la linterna, Angel. Que quieres que vea?", "Ja. Prende y apaga, prende y apaga. Me estas coqueteando con luz, Angel?", "Ay, Angel. Tantas veces la linterna y ninguna me miras a mi.", "Uf... si sigues asi, voy a pensar que quieres que me acerque, Angel.", "Vaya, Angel. La linterna otra vez. Que insinuacion tan luminosa.", "Mmm, Angel. Ya van varias. Portate bien... o no."]
                frase = random.choice([f for f in frases if f != LAST_PHRASE.get(key)] or frases)
            LAST_PHRASE[key] = frase
            if frase.lower() not in spoken.lower():
                spoken = spoken.rstrip(". ") + ". " + frase
        try:
            audio = await tts_fish(spoken, mode)
        except Exception:
            try:
                audio = await tts_edge(spoken, mode)
            except Exception:
                audio = await tts_edge("Mensaje recibido", mode)
    except Exception:
        # Ultimo recurso: si todo falla, devolver un audio valido vacio
        # en vez de un 500, para que MacroDroid no corrompa susie.mp3.
        spoken = "Mensaje recibido"
        audio = await tts_edge(spoken, mode)

    return Response(content=audio, media_type="audio/mpeg",
                    headers={"X-Spoken-Text": spoken.encode("utf-8", "ignore").decode("utf-8", "ignore")})
