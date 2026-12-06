# Diario Técnico Matutino

Cada mañana junta feeds (Reddit, Hacker News, blogs, arXiv, ROS Discourse) y tus newsletters de Gmail,
los resume con Claude y te manda el diario a Telegram, con la sección final **DÓNDE APLICAR ESTO HOY**.

Diseño: `docs/superpowers/specs/2026-12-06-ia-digest-design.md`.

## Puesta en marcha (una sola vez)

1. **Bot de Telegram**: en Telegram hablá con `@BotFather` → `/newbot` → guardá el *token*.
   Escribile cualquier mensaje a tu bot y abrí `https://api.telegram.org/bot<TOKEN>/getUpdates`
   para ver tu `chat.id`.
2. **API key de Anthropic**: creala en console.anthropic.com.
3. **Gmail por IMAP** (para newsletters; opcional):
   - Activá la verificación en 2 pasos y creá una *contraseña de aplicación* (myaccount.google.com/apppasswords).
   - Activá IMAP en Gmail (Configuración → Reenvío y correo POP/IMAP).
   - Creá la etiqueta `IA-Digest` y un filtro que se la ponga a tus newsletters (The Rundown, TLDR, Import AI, The Batch…).
   - El programa abre la etiqueta en **solo lectura**; no borra ni modifica correos.
4. **Secretos en GitHub** (Settings → Secrets and variables → Actions):
   `ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, y opcionalmente `GMAIL_USER` y `GMAIL_APP_PASSWORD`.
   Sin los de Gmail, el diario funciona solo con feeds.
5. **Probar**: Actions → *Diario Técnico Matutino* → *Run workflow* con `dry_run` activado (corre los tests y
   genera el diario sin enviarlo; en Actions el contenido no se imprime en el log). Luego una corrida con `dry_run` desactivado
   para recibirlo en Telegram.
6. **Activar el horario**: el cron de GitHub **solo corre desde la rama por defecto** (`master`). Hay que mergear a `master`.

## Cosas a vigilar

- **Reddit** suele responder 403 a los servidores de GitHub. Si pasa, el diario sigue y lista la fuente en
  "Fuentes caídas". Alternativas: sacarla de `config/sources.yml` o usar la API oficial de Reddit.
- GitHub **desactiva los cron tras 60 días sin actividad** en el repo. Si un día no llega el diario, revisá la pestaña Actions.
- El cron puede demorarse algunos minutos. Está en UTC: ajustá `0 10 * * *` si cambia tu zona.
- Si llega "⚠️ Diario falló", el job quedó en rojo en Actions y el log trae el detalle del error (sin secretos).
- Costo: cada corrida informa `Tokens: entrada/salida` al pie; con eso calculás el costo real con el precio actual del modelo.

## Personalizar

- Fuentes: `config/sources.yml`. Prompt del "Editor en Jefe": `config/prompt.md`.
- Modelo: variable de repositorio `DIGEST_MODEL` (Settings → Secrets and variables → Actions → Variables; igual `GMAIL_LABEL` para otra etiqueta) (por defecto `claude-haiku-5-5`). Ventana: `--hours N`.
- Local: `cd digest && pip install -r requirements.txt && python -m pytest -q`;
  `python -m src.main --dry-run` (con las variables de entorno necesarias).
- Mover a otro repo: copiá `digest/` y `.github/workflows/digest.yml`; no depende de nada más.
