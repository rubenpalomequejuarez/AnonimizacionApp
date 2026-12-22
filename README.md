# Visor PDF & Anonimización

Aplicación web para abrir un PDF, revisar su texto y sustituir los datos personales por
etiquetas como `[NOMBRE]` o `[DNI]`, de forma que el documento se pueda compartir sin
incumplir el RGPD. Está hecha para la Consejería de Transformación Digital de la Junta de
Andalucía.

**Versión actual: 5.0.0** · [Registro de cambios](CHANGELOG.md) ·
[Todas las versiones](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases) ·
[Documentación técnica](docs/desarrollo.md)

## Qué hace

- Detecta nombres, lugares, organizaciones, fechas, profesiones, edades, correos, teléfonos,
  DNI y direcciones con tres métodos combinables: IA, expresiones regulares y un diccionario
  propio.
- Pregunta entidad por entidad antes de anonimizar, y cualquier etiqueta se puede deshacer
  con un clic.
- Exporta el resultado a PDF, TXT o JSON, o lo imprime.
- Resuelve dudas de uso con un chat de ayuda que funciona con modelos locales.
- Pide usuario y contraseña. Cada persona tiene sus propias palabras en el diccionario.
- Los administradores gestionan las cuentas, ven estadísticas y el consumo de CPU y memoria
  de la aplicación desde la propia web.
- Deja registro de quién hace qué, sin guardar nunca el contenido de los documentos.

## Versiones

| Versión | Fecha | Qué trae | Descarga |
|---|---|---|---|
| **5.0.0** | 22/12/2026 | Versión final: el chat de ayuda pasa a usar Gemma 3 1B | [v5.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v5.0.0) |
| 4.4.0 | 21/12/2026 | Chat de ayuda con modelos locales y correcciones al exportar | [v4.4.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.4.0) |
| 4.3.0 | 15/12/2026 | Prototipo de chat sobre el PDF abierto. En rama aparte, no incluido en la 4.4.0 | [v4.3.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.3.0) |
| 4.2.1 | 03/12/2026 | Correcciones en la anonimización y en la gestión de errores | [v4.2.1](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.2.1) |
| 4.2.0 | 01/12/2026 | Monitor de recursos y modelos de IA actualizados | [v4.2.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.2.0) |
| 4.1.0 | 16/11/2026 | Panel de administración: usuarios y estadísticas | [v4.1.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.1.0) |
| 4.0.0 | 12/11/2026 | Inicio de sesión, roles, auditoría, Docker y nueva arquitectura | [v4.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.0.0) |
| 3.0.0 | 23/10/2026 | Versión de partida: visor y anonimización sin cuentas | [v3.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v3.0.0) |

Cada versión se descarga completa desde su página (*Source code*), con su propio README y su
registro de cambios.

## Requisitos

- **Con Docker (recomendado):** Docker Desktop.
- **Sin Docker:** Python 3.10 o superior y Node.js 18 o superior.
- Unos 4 GB de RAM libres para los modelos de IA, más 1,5 GB para los del chat de ayuda.

## Instalación

### Con Docker

```bash
docker compose up -d --build
```

Se levantan seis contenedores: `api` (Flask), `web` (Vite), `cadvisor`, `prometheus` y los dos
modelos del chat, `llm-chat` y `llm-embeddings`.
La primera vez tarda bastante porque descarga PyTorch, Transformers y los modelos de IA; los
modelos quedan en un volumen y las siguientes veces arranca mucho más rápido. La web no
arranca hasta que la API ha cargado los modelos.

Para que funcione el chat hay que crear su índice una vez (ver
[Chat de ayuda](#chat-de-ayuda-guía-ia)). El resto de la aplicación no lo necesita.

Si quieres cambiar algo de la configuración, copia `.env.example` como `.env` y edítalo.

### Sin Docker

Backend, en una terminal:

```bash
python -m venv venv
venv\Scripts\activate            # Windows
source venv/bin/activate         # Linux / macOS
pip install -r requirements.txt
python backend.py
```

Tarda entre 15 y 60 segundos en arrancar mientras carga los modelos.

Frontend, en otra terminal:

```bash
npm install
npm run dev
```

Sin Docker no hay monitor de recursos: el indicador avisa de que no está configurado y el
resto de la aplicación funciona igual.

### Crear el primer administrador

Hasta que exista un administrador nadie puede entrar. Solo hace falta la primera vez:

```bash
docker compose exec api python manage_users.py add ana --role admin   # con Docker
python manage_users.py add ana --role admin                           # sin Docker
```

Pide la contraseña por teclado, sin mostrarla. Cambia `ana` por el nombre que quieras. El
resto de cuentas se crean después desde el panel de administración.

### Abrir la aplicación

Entra en **http://localhost:5173**. El puerto 5000 es solo la API: si lo abres no verás la
aplicación.

## Guía de uso

### Iniciar sesión

Escribe el usuario y la contraseña que te haya dado el administrador. El icono del ojo
muestra la contraseña mientras la escribes. Tras 5 intentos fallidos la cuenta se bloquea 15
minutos. La sesión dura 8 horas; para salir antes, pulsa **Cerrar sesión**.

### La pantalla principal

A la izquierda está el texto del PDF original y a la derecha el resultado anonimizado. Los
botones de la cabecera son:

| Botón | Para qué |
|---|---|
| **Abrir PDF** | Carga un documento |
| **Anonimizar** | Detecta los datos personales y pregunta uno por uno si se tachan |
| **Guardar** | Exporta el resultado a `.pdf`, `.txt` o `.json` |
| **Imprimir** | Imprime el resultado |
| **Reiniciar** | Vuelve al estado inicial y descarta los cambios |
| **Diccionario** | Muestra tus palabras guardadas y permite borrarlas |
| **Guía IA** | Abre el chat de ayuda |
| **Modo oscuro** | Cambia el tema; la preferencia se recuerda |
| **Ajustes** | Elige los métodos de anonimización y los tipos de dato |
| **Administración** | Solo para administradores (ver más abajo) |

### Anonimizar un documento

1. Pulsa **Abrir PDF** y elige el archivo.
2. Pulsa **Anonimizar**. Por cada dato detectado puedes elegir *Anonimizar*, *Dejar como
   está* o *Cancelar* para terminar con lo que lleves decidido.
3. Si una etiqueta no debería estar, haz clic derecho sobre ella y quita la anonimización.
4. Cuando el resultado te convenza, pulsa **Guardar** o **Imprimir**.

Cada etiqueta lleva el color del método que la detectó, según la leyenda de encima del panel
derecho.

### Métodos de anonimización

En **Ajustes** puedes activar uno o varios a la vez:

- **IA**: un modelo de lenguaje con spaCy de refuerzo. Es el más preciso y viene activado.
  Puedes elegir qué tipos de dato busca.
- **Expresiones regulares**: más rápido y menos preciso. Va bien con formatos fijos como
  teléfonos, correos, fechas o DNI.
- **Diccionario**: tacha solo las palabras que hayas guardado tú y las globales.

### El diccionario

Selecciona un texto y, con clic derecho, añádelo al diccionario: a partir de ahí se tachará
siempre en tus documentos. Tus palabras solo te afectan a ti. Las **globales** las pone un
administrador y se aplican a todo el mundo; en la lista llevan la etiqueta "global" y un
candado en lugar del botón de borrar.

Evita palabras muy cortas o comunes: el diccionario las tacha en cualquier contexto.

### Administración

Los administradores ven el botón **Administración**, con dos pestañas:

- **Usuarios**: crear cuentas, cambiar el rol, activar o desactivar y restablecer
  contraseñas. Las cuentas no se borran, se desactivan, y la persona afectada queda fuera en
  su siguiente clic.
- **Estadísticas**: cuentas totales, activas, desactivadas, administradores activos y altas
  de los últimos 30 días.

Además, en la esquina inferior izquierda ven el **monitor de recursos**: CPU y memoria del
backend y de la web, actualizado cada segundo. La barra se pone ámbar al 70 % y roja al 90 %.

Un administrador no puede quitarse el rol ni desactivarse a sí mismo, y siempre tiene que
quedar al menos uno activo. Para cambiar tu propia contraseña usa
`manage_users.py passwd <usuario>`.

### Gestión desde la consola

`manage_users.py` sirve de respaldo si el panel no está disponible:

```bash
python manage_users.py list
python manage_users.py add luis               # crea un 'user'
python manage_users.py passwd luis
python manage_users.py role luis --role admin
python manage_users.py disable luis
python manage_users.py enable luis
```

Con Docker, antepón `docker compose exec api`. Los cambios se aplican sin reiniciar.

### Chat de ayuda (Guía IA)

El botón **Guía IA** abre un chat que responde dudas sobre el uso de la aplicación a partir
de la documentación de `docs/ayuda/` (guía de usuario y preguntas frecuentes). Funciona con
dos modelos locales, sin enviar nada fuera de la máquina:

- **Gemma 3 1B Instruct** (Q4_K_M) redacta las respuestas.
- **EmbeddingGemma 300M** convierte la documentación y las preguntas en vectores para buscar
  los fragmentos relevantes.

**Con Docker** los sirve [llama.cpp](https://github.com/ggml-org/llama.cpp), el motor que usa
LM Studio por dentro, en dos contenedores: `llm-chat` y `llm-embeddings`. No hay que instalar
nada: la primera vez descargan los modelos (unos 1,1 GB) al volumen `llm_models`. Con
`docker compose ps` se ve cuándo están `healthy`.

**Sin Docker** se puede usar [LM Studio](https://lmstudio.ai) con los dos modelos descargados
y su servidor iniciado en el puerto 1234 (es la configuración por defecto). El identificador de
cada modelo en LM Studio tiene que coincidir con `ANON_CHAT_MODEL` y `ANON_EMBEDDING_MODEL`.

Después, crea el índice:

```bash
docker compose exec api python -m server.rag_index trozos docs/ayuda    # revisa el troceado
docker compose exec api python -m server.rag_index indexar docs/ayuda   # crea rag_index.json
docker compose exec api python -m server.rag_index buscar "¿cómo exporto a PDF?"   # calibrar el umbral
```

Sin Docker, quita `docker compose exec api`. Hay que volver a indexar cuando cambie la
documentación o el modelo de embeddings; no hace falta reiniciar el backend. No se usa una
base de datos vectorial: con unas decenas de fragmentos basta compararlos todos.

## Configuración

| Variable | Por defecto | Para qué |
|---|---|---|
| `BIND_HOST` | `127.0.0.1` | Interfaz en la que Docker publica los puertos. `0.0.0.0` la abre a la red |
| `HUGGING_FACE_API_KEY` | — | Token opcional de Hugging Face |
| `ANON_ALLOWED_ORIGINS` | localhost 5173/4173/5000 | Orígenes aceptados al modificar datos, separados por comas |
| `ANON_DATA_DIR` | raíz del proyecto | Carpeta de los datos |
| `ANON_SECRET_KEY` | — | Clave de firma de las sesiones; si falta, se usa `secret.key` |
| `ANON_SESSION_HOURS` | `8` | Duración de la sesión |
| `ANON_PROMETHEUS_URL` | — | Dirección de Prometheus. Vacía, el monitor queda desactivado |
| `ANON_CHAT_URL` | `http://127.0.0.1:1234/v1` (Docker: `http://llm-chat:8080/v1`) | Servidor del modelo de chat. Solo se admiten direcciones locales |
| `ANON_EMBEDDING_URL` | la de `ANON_CHAT_URL` (Docker: `http://llm-embeddings:8080/v1`) | Servidor del modelo de embeddings |
| `ANON_EMBEDDING_MODEL` | `text-embedding-embeddinggemma-300m` | Modelo de embeddings, para indexar y buscar |
| `ANON_CHAT_MODEL` | `gemma3:1b` | Modelo que redacta las respuestas del chat |
| `ANON_LLM_TIMEOUT` | `120` | Segundos máximos de espera al servidor de modelos |
| `ANON_RAG_TOP_K` | `3` | Trozos de documentación que recibe el modelo |
| `ANON_RAG_MIN_SIMILITUD` | `0.35` | Similitud mínima para usar un trozo; por debajo, no se llama al modelo |
| `ANON_RAG_MODO` | `rag` | `completo` envía toda la documentación (solo para comparar) |
| `FLASK_DEBUG` | `0` | Con `1` activa el depurador. Nunca en producción |

Con Docker, `BIND_HOST`, `HUGGING_FACE_API_KEY`, `ANON_ALLOWED_ORIGINS`, `ANON_CHAT_*`,
`ANON_EMBEDDING_*` y `ANON_LLM_TIMEOUT` van en el `.env`. Las demás, incluidas las `ANON_RAG_*`,
hay que añadirlas a `environment` del servicio `api` en `compose.yaml`. Sin Docker, todas se
definen como variables del sistema.

Para usar la aplicación desde otros equipos de la red, pon en el `.env`
`BIND_HOST=0.0.0.0` y añade a `ANON_ALLOWED_ORIGINS` la dirección con la que se entra (por
ejemplo `http://192.168.1.20:5173`). Si falta, el servidor rechazará los cambios.

## Datos

Los datos se guardan en archivos dentro de `ANON_DATA_DIR`:

| Archivo | Contenido |
|---|---|
| `users.json` | Usuarios, roles y hashes de contraseña |
| `secret.key` | Clave que firma las cookies de sesión |
| `audit.jsonl` | Registro de eventos |
| `dictionary.json` | Diccionario, con propietario por palabra |
| `nombres.json`, `lugares.json`, `organizaciones.json`, `fechas.json` | Listas de términos |
| `rag_index.json` | Índice del chat de ayuda (trozos y vectores). Se regenera con `server.rag_index` |

`users.json`, `secret.key` y `audit.jsonl` no deben subirse nunca al repositorio: ya están
en `.gitignore`.

## Tests

```bash
pip install pytest
python -m pytest    # backend
npm test            # alineación y exportación del frontend, con Node
```

Los del backend usan una carpeta temporal y un modelo falso, así que no tocan tus datos ni
cargan la IA, y tardan unos segundos. Los del frontend no necesitan navegador ni dependencias
extra.

## Limitaciones conocidas

- **El modelo de IA solo lee unas 400 palabras por página.** Si una página tiene más, lo que
  queda al final no se analiza y no se avisa. Es la limitación más seria.
- **En textos jurídicos y administrativos el modelo se equivoca más**, porque está entrenado
  con español general.
- **La firma digital se sigue viendo en el panel izquierdo**, que muestra el PDF tal cual. Del
  texto anonimizado sí se quita.
- **La pestaña de palabras globales del panel está vacía.** Por ahora, para crear una palabra
  global hay que llamar a la API con `"global": true`.
- **El chat de ayuda puede equivocarse.** Usa un modelo muy pequeño, que a veces responde mal
  aunque la documentación sea correcta.

## Antes de llevarlo a producción

La configuración actual es para uso local. Para un servidor real faltaría:

- HTTPS y la cookie de sesión marcada como `Secure`.
- Un servidor de aplicaciones como Gunicorn en lugar del servidor de desarrollo de Flask.
- Servir el frontend compilado (`npm run build`) en lugar de `npm run dev`.
- Una base de datos en lugar de archivos JSON si va a haber muchos usuarios a la vez.

## Estructura del proyecto

```
backend.py          arranque de la API
manage_users.py     gestión de usuarios por consola
server/             backend: sesión, usuarios, anonimización, rutas, monitor, chat
src/                frontend: visor, anonimización y panel de administración
monitoring/         configuración de Prometheus
tests/              tests de pytest y, en tests/frontend/, de Node
docs/ayuda/         guía y preguntas frecuentes que usa el chat
docs/desarrollo.md  documentación técnica
```

La explicación completa de cómo está montado cada módulo está en
[docs/desarrollo.md](docs/desarrollo.md).
