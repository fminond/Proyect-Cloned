# Diario Técnico Matutino (IA / Robótica / Edge AI) — Diseño

Fecha: 2026-12-06 · Estado: aprobado por el usuario (newsletters: opción A; horario 07:00 AR confirmado por omisión)

## 1. Intención y por qué

El usuario quiere recibir cada mañana, en el celular, un resumen técnico de lo que pasó en
IA aplicada, automatización, Edge AI y robótica en las últimas 24 h, **orientado a mejorar lo que
ya hace** (no un resumen pasivo). Fuentes: newsletters, Reddit, Hacker News, blogs oficiales y arXiv.
El resumen termina siempre con 3 ideas concretas de "dónde aplicar esto hoy".

Éxito = llega todos los días a la hora fijada, sin intervención, con costo de centavos por día, y
si algo falla el usuario **se entera** (no confunde silencio con "no hubo novedades").

## 2. Objetivos / no-objetivos / anti-objetivos

**Objetivos**
- Pipeline en Python que corre en GitHub Actions (cron), sin servidor propio.
- Ingesta de feeds RSS/Atom (Reddit, HN filtrado, blogs, arXiv, ROS Discourse).
- Síntesis con LLM vía API de Anthropic, con el "prompt del Editor en Jefe" del usuario.
- Entrega por Telegram (Markdown/HTML, partido en mensajes de ≤4096 caracteres).
- Modo `--dry-run` (imprime, no envía) para ajustar el prompt sin gastar mensajes.
- Lista de fuentes y prompt en archivos de configuración editables (no en código).

**No-objetivos (v1)**
- Interfaz web, base de datos, historial/búsqueda de diarios pasados.
- Scraping de webs sin RSS (se agrega después si hace falta).
- Multiusuario.

**Anti-objetivos (fracaso aunque "funcione")**
- Un diario genérico de noticias comerciales sin la sección accionable.
- Secretos (API keys, tokens) en archivos versionados.
- Fallos silenciosos.
- Costo que crece sin control (se limita el tamaño del input).

## 3. Restricciones y riesgos conocidos (previstos)

| Riesgo | Mitigación |
|---|---|
| Los workflows con `schedule` **solo corren desde la rama por defecto** (`master`). | Hay que mergear a `master` para que el cron funcione. Se prueba antes con `workflow_dispatch`. |
| GitHub puede **desactivar el cron tras 60 días sin actividad** en el repo (repos públicos). | El workflow envía un aviso si falla y se documenta cómo reactivarlo; el usuario recibe el diario a diario, así que notaría la ausencia. |
| El cron de Actions se **retrasa** (minutos, a veces más) y está en UTC. | Se acepta ±30 min; 07:00 hora Argentina (UTC-3, sin horario de verano) = `0 10 * * *`. |
| **Reddit suele dar 403** a IPs de datacenter (como las de Actions). | Cada fuente falla de forma aislada; el diario indica cuáles fallaron. Plan B documentado: reemplazar por alternativas RSS o la API oficial de Reddit. Se verifica en la primera corrida real. |
| El input de newsletters/foros es **no confiable** (prompt injection). | El LLM no tiene herramientas; solo produce texto. El contenido va entre delimitadores y el prompt dice que es dato, no instrucciones. |
| Límites de contexto/costo. | Tope de ítems y de caracteres por ítem; se registra el uso de tokens en cada corrida para medir el costo real (el "$0.01–0.03/día" del plan original es una estimación sin verificar). |
| El entorno de desarrollo (esta sesión) tiene red restringida. | La lógica se prueba con tests y mocks aquí; las corridas reales (feeds, API, Telegram) solo se pueden verificar en GitHub Actions / en la máquina del usuario. |

## 4. Enfoques considerados

1. **Python + GitHub Actions (elegido por el usuario).** Gratis, sin servidor, versionado, testeable. Costo: no es visual; hay que tocar archivos para cambiar fuentes.
2. n8n exportable: visual, pero no verificable desde aquí y requiere hostear n8n.
3. Make manual: sin código, pero 1.000 operaciones/mes se agotan con muchas fuentes y no es reproducible.

## 5. Diseño

**Ubicación (mi decisión):** carpeta `digest/` dentro de este repo + `.github/workflows/digest.yml`
en la raíz (GitHub lo exige ahí). Este repo es un e-commerce de tenis sin relación; si el usuario
prefiere, se mueve a un repo propio más adelante sin cambios de código.

```
digest/
  config/sources.yml      # lista de feeds (nombre, url, sección sugerida, límites)
  config/prompt.md        # System prompt del "Editor en Jefe" (editable)
  src/fetch.py            # descarga feeds (feedparser), ventana de 24 h, tolerante a fallos
  src/clean.py            # dedupe por URL/título, limpia HTML, recorta, arma el bloque de texto
  src/summarize.py        # llamada a la API de Anthropic (modelo configurable por env)
  src/deliver.py          # Telegram: formato, partición en trozos, envío
  src/main.py             # orquesta; flags --dry-run / --hours
  tests/                  # pytest con feeds de ejemplo y mocks
  requirements.txt
.github/workflows/digest.yml   # cron 10:00 UTC + workflow_dispatch
```

**Flujo:** cargar fuentes → descargar en paralelo con timeout → filtrar últimas 24 h → deduplicar →
recortar a un presupuesto de caracteres → LLM con el prompt → Telegram. Pie del mensaje: fuentes que
fallaron y tokens usados.

**Fallos:** una fuente caída no frena el resto. Si falla el LLM o no hay ninguna fuente, se envía una
alerta corta a Telegram y el job termina en rojo.

**Secretos (GitHub Actions secrets):** `ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
Opcional: `DIGEST_MODEL`. Nada se escribe en `.env` versionado.

**Modelo por defecto (mi decisión):** `claude-haiku-5-5` (barato y suficiente para resumir); cambiable
por variable de entorno sin tocar código.

**Idioma del diario:** español rioplatense, tono directo/técnico (mi decisión, según el prompt original).

**Idioma de salida de enlaces:** siempre el enlace directo original.

## 6. Newsletters (decidido por el usuario: opción A, IMAP)

El plan original usaba la API de Gmail. En un job desatendido tiene un problema real: con OAuth en
modo "testing" el refresh token **vence a los 7 días**. Alternativas:
- **A (recomendada, v1.1):** IMAP de Gmail con *contraseña de aplicación*, leyendo solo la etiqueta
  `IA-Digest`. Mantiene tus suscripciones actuales. Requiere 2FA y guardar la app password como secreto.
- **B:** Kill the Newsletter!: cada newsletter se re-suscribe con una dirección que devuelve un feed
  Atom, y entra como una fuente más. Sin credenciales de Gmail, pero depende de un servicio de terceros.
- **C:** v1 solo con feeds web (Reddit/HN/blogs/arXiv) y newsletters después.

## 7. Pruebas

- Unitarias: ventana de 24 h, dedupe, recorte, partición de mensajes de Telegram, armado del prompt.
- Fallos: feed que da 403/timeout, feed vacío, respuesta vacía del LLM (mocks).
- Manual en Actions: `workflow_dispatch` con `--dry-run`, luego envío real.

## 8. Fuera de mi control / lo hace el usuario

- Crear el bot con @BotFather y obtener `chat_id`.
- Crear la API key de Anthropic y cargar los 3 secretos en GitHub.
- Mergear a `master` para activar el cron.

## 9. Queda a criterio de quien construye

- Lista inicial exacta de feeds (se parte de las del plan original; las URLs se verifican en la primera corrida).
- Detalles de formato del mensaje y librerías auxiliares (feedparser, requests, anthropic, PyYAML).
