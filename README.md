# Susie / Jarvis — Lector de notificaciones

Un solo teléfono, sin PC, sin pagar. Todo en este teléfono + nube gratis.

## ¿Es posible que suene natural, no pregrabado? Sí.

Sí, porque nada está pregrabado. Cada notificación se genera en el momento:

1. **OpenRouter / DeepSeek gratis** reescribe el mensaje con el tono de Susie o de Jarvis, en español latino, con frases cortas y pausas. Cada mensaje sale distinto.
2. **Edge-TTS neural gratis** (o Fish Audio S2.1 Pro gratis) sintetiza esa frase nueva, con voz, ritmo y entonación. No es un audio guardado, es voz generada al momento.
3. **El tono se controla así:**
   - Susie: voz Fish Audio entrenada `77670d3ac3cd4f63bd033b3c4f14e1b1` ("Susie Glass - Calma", entrenada 8 Dic 2026 con el clip limpio v2 de 24.5s; Fish la nombra "Narradora Sofisticada y Misteriosa"), y si Fish falla, `es-MX-DaliaNeural`, femenina mexicana, velocidad -10%, tono -2Hz. Despacio, calma, precisa. Alternativas: `missa` y `V`.
   - Jarvis: voz Fish Audio `00544a64cd604de38d14560134384679`, o si no hay clave, `es-MX-JorgeNeural`, masculina mexicana, velocidad -8%, tono -4Hz. Formal, sarcasmo seco.

La voz entrenada es para uso personal en tu teléfono, no para publicarla como si fuera Carla Castañeda ni para hacerla decir cosas en público. La voz de Carla en Fish quedó descartada porque suena demasiado alegre.

## Lo que tienes que instalar

### En el teléfono (todo gratis, Play Store / web)

1. **MacroDroid** — el oído. Escucha notificaciones y manda el texto al servidor, luego reproduce el audio.
   https://play.google.com/store/apps/details?id=com.arlosoft.macrodroid

2. **GitHub** — para guardar el código. Cuenta gratis, sin tarjeta.
   https://github.com

3. **Render** — donde vive el servidor gratis, sin tarjeta. 750 horas/mes, se duerme a los 15 min sin tráfico.
   https://render.com

4. **OpenRouter** — el cerebro gratis. Ya tienes cuenta. Modelo `deepseek/deepseek-v4-flash-latest`.
   https://openrouter.ai

5. **Fish Audio** — la voz de Jarvis gratis. Ya tienes cuenta y clave “Capri”. Modelo `s2.1-pro-free`.
   https://fish.audio

6. **UptimeRobot (opcional, gratis)** — pega a tu URL de Render cada 10 min para que no se duerma.
   https://uptimerobot.com

No necesitas Termux, no necesitas otro teléfono, no necesitas PC. El código se sube desde el navegador del teléfono a GitHub, y Render lo despliega solo.

## Paso 1 — Sube el código a GitHub

1. En GitHub, crea un repositorio nuevo, `susie-notifier`, público.
2. Sube estos 3 archivos: `app.py`, `requirements.txt`, `render.yaml`.
   Se pueden subir desde el navegador del teléfono, botón Add file > Upload files.

## Paso 2 — Despliégalo en Render

1. En Render, New > Web Service, conecta GitHub y elige ese repositorio.
2. Plan: **Free**. Build: `pip install -r requirements.txt`. Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`.
   Si usas el `render.yaml`, Render lo detecta solo.
3. En Environment, pon:
   - `SECRET` = inventa una palabra, por ejemplo `susie-angel-123`
   - `OPENROUTER_API_KEY` = tu clave de OpenRouter
   - `FISH_API_KEY` = tu clave de Fish Audio (opcional, solo para Jarvis)
4. Deploy. Te dará una URL, por ejemplo:
   `https://susie-notifier.onrender.com`
5. Prueba en el navegador: abre esa URL, debe decir “Esta vivo”.

## Paso 3 — MacroDroid en el teléfono

Crea UNA macro, por ejemplo “Susie lee WhatsApp”:

**Trigger / Disparador:**
- Notification Received > elige WhatsApp (luego repite para Gmail)
- Desmarca “Prevent multiple triggers” si quieres que lea cada mensaje

**Acciones, en este orden:**
1. HTTP Request
   - Method: POST
   - URL: `https://TU-APP.onrender.com/notify?mode=susie&secret=TU-SECRET`
     Para Jarvis cambia `mode=jarvis`.
   - Content Type: application/json
   - Body:
     ```json
     {"app": "WhatsApp", "title": "{not_title}", "text": "{not_text}"}
     ```
     MacroDroid tiene variables para título y texto de la notificación. En la app aparecen como `{not_title}` y `{not_text}` / `{notification_title}` según la versión. Usa el botón `{}` para insertarlas, no las escribas a mano si no salen.
   - Save response to file: `/storage/emulated/0/Download/susie.mp3` o en la carpeta que MacroDroid te deje.
     Si tu versión de MacroDroid no deja guardar la respuesta, usa la acción “Download File” con la misma URL, o la acción “Speak Text” como plan B (ver abajo).
2. Play Sound / Reproducir sonido
   - Archivo: el `susie.mp3` que acabas de guardar
   - Volumen: el de multimedia, no el de notificaciones

**Permisos importantes:**
- MacroDroid > Acceso a notificaciones: ACTIVADO
- Ajustes de Android > MacroDroid > Batería: **Sin restricciones**
- Ajustes > MacroDroid > Permitir en segundo plano: ACTIVADO
- Si Android lo mata, no avisa. Esto es lo que más falla.

Repite la macro para Gmail, cambiando `{"app": "Gmail", ...}` y `mode=susie` si quieres.

### Macro para los avisos de Muse (que Susie te lea mis recordatorios)

La misma macro, con el disparador en la app de Muse, para que los recordatorios y avisos que te mando aquí suenen con la voz de Susie:

**Trigger / Disparador:**
- Notification Received > elige la app de Muse

**Acciones, en este orden:**
1. HTTP Request — Method: POST — URL: `https://TU-APP.onrender.com/notify?mode=susie&secret=TU-SECRET` — Content Type: application/json — Body: `{"app": "Muse", "title": "{not_title}", "text": "{not_text}"}` — guarda la respuesta en `/storage/emulated/0/Download/susie.mp3`
2. Play Sound / Reproducir sonido — Archivo: ese `susie.mp3`

Así sigues hablando conmigo aquí, en texto, y tu teléfono lee mis avisos en voz alta con Susie. No hace falta otra app ni otra cuenta: el servidor ya acepta cualquier `app` en el JSON, Muse incluido.

## Plan B — sin servidor, hoy mismo

Si Render tarda o falla, MacroDroid solo ya lee en voz alta, sin IA:

Trigger: Notification Received > WhatsApp
Action: Speak Text > Texto: `Mensaje de WhatsApp, {not_title}, {not_text}`
Voz: Ajustes de Android > Texto a voz > voz española femenina, velocidad lenta.

Eso suena natural porque Android TTS es neural, no pregrabado, pero no resume como Susie ni como Jarvis. Es el plan B, no el final.

## Probar que suena natural

Mándate un WhatsApp a ti mismo desde otro chat, o pídele a alguien que te escriba:
“Señor Ángel, mensaje de WhatsApp. Shakti dice que…”

Debe sonar distinto cada vez, con pausas, no igual que un audio guardado. Si suena robótico, baja la velocidad en `app.py`: Susie `-10%` a `-15%`, Jarvis `-8%` a `-12%`, y vuelve a desplegar en Render.

## Límites honestos

- Render gratis se duerme a los 15 min. El primer mensaje después de dormir tarda ~1 minuto en despertar. UptimeRobot gratis lo mantiene despierto.
- Fish Audio S2.1 Pro gratis es por uso justo, sin tope duro publicado, y la ventana gratis cambia. Si se acaba, el código cae solo a Edge-TTS, que sigue gratis.
- No leas TODAS las apps al principio. Solo WhatsApp y Gmail. Si lees todo, te va a hablar hasta por un anuncio.
- Tus notificaciones pasan por Render / OpenRouter / Fish Audio. No pongas claves ni códigos en los mensajes que leas en voz alta en público.
