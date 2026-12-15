# Visor PDF & Anonimización

Aplicación web para abrir un PDF, revisar su texto y sustituir los datos personales por
etiquetas como `[NOMBRE]` o `[DNI]`, de forma que el documento se pueda compartir sin
incumplir el RGPD. Está hecha para la Consejería de Transformación Digital de la Junta de
Andalucía.

**Versión actual: 4.2.1** · [Registro de cambios](CHANGELOG.md) ·
[Todas las versiones](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases) ·
[Documentación técnica](docs/desarrollo.md)

## Qué hace

- Detecta nombres, lugares, organizaciones, fechas, profesiones, edades, correos, teléfonos,
  DNI y direcciones con tres métodos combinables: IA, expresiones regulares y un diccionario
  propio.
- Permite preguntar en un chat local sobre el PDF abierto y cita las páginas usadas; no cambia
  el documento.
- Pregunta entidad por entidad antes de anonimizar, y cualquier etiqueta se puede deshacer
  con un clic.
- Exporta el resultado a PDF, TXT o JSON, o lo imprime.
- Pide usuario y contraseña. Cada persona tiene sus propias palabras en el diccionario.
- Los administradores gestionan las cuentas, ven estadísticas y el consumo de CPU y memoria
  de la aplicación desde la propia web.
- Deja registro de quién hace qué, sin guardar nunca el contenido de los documentos.

## Versiones

| Versión | Fecha | Qué trae | Descarga |
|---|---|---|---|
| **4.2.1** | 03/12/2026 | Correcciones en la anonimización y en la gestión de errores | [v4.2.1](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.2.1) |
| 4.2.0 | 01/12/2026 | Monitor de recursos y modelos de IA actualizados | [v4.2.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.2.0) |
| 4.1.0 | 16/11/2026 | Panel de administración: usuarios y estadísticas | [v4.1.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.1.0) |
| 4.0.0 | 12/11/2026 | Inicio de sesión, roles, auditoría, Docker y nueva arquitectura | [v4.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v4.0.0) |
| 3.0.0 | 23/10/2026 | Versión de partida: visor y anonimización sin cuentas | [v3.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v3.0.0) |

Cada versión se descarga completa desde su página (*Source code*), con su propio README y su
registro de cambios.

## Requisitos

- **Con Docker (recomendado):** Docker Desktop.
- **Sin Docker:** Python 3.10 o superior y Node.js 18 o superior.
- Unos 4 GB de RAM libres para los modelos de IA; con 8 GB va holgado.
- El chat usa `gemma3:1b` por defecto. En una prueba sintética local, las respuestas tardaron
  28 s y 19 s, respectivamente, ejecutándose en CPU; el resultado real depende del equipo y del
  documento.

## Instalación

### Con Docker

```bash
docker compose up -d --build
```

Se levantan cinco servicios permanentes: `api` (Flask), `web` (Vite), `ollama`, `cadvisor` y
`prometheus`. El servicio de una sola ejecución `ollama-models` descarga
`gemma3:1b` y `embeddinggemma-2:270m` la primera vez y termina. También se descargan PyTorch,
Transformers y los modelos de anonimización. Los modelos de Ollama quedan en un volumen y no
se vuelven a descargar en siguientes arranques. Ollama no publica ningún puerto al host.
La web no arranca hasta que la API ha cargado los modelos.

Si quieres cambiar algo de la configuración, copia `.env.example` como `.env` y edítalo.

### Sin Docker

Para el chat, inicia Ollama localmente y descarga los mismos modelos:

```bash
ollama pull gemma3:1b
ollama pull embeddinggemma-2:270m
```

Antes de arrancar el backend, define `ANON_OLLAMA_URL=http://127.0.0.1:11434` en su entorno.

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
| **Preguntar al PDF** | Abre un chat de solo lectura con el documento actual; cita páginas |
| **Anonimizar** | Detecta los datos personales y pregunta uno por uno si se tachan |
| **Guardar** | Exporta el resultado a `.pdf`, `.txt` o `.json` |
| **Imprimir** | Imprime el resultado |
| **Reiniciar** | Vuelve al estado inicial y descarta los cambios |
| **Diccionario** | Muestra tus palabras guardadas y permite borrarlas |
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
backend, la web y Ollama, actualizado cada segundo. La barra se pone ámbar al 70 % y roja al
90 %.

El chat prepara el texto de todas las páginas al abrir el PDF. Solo responde sobre texto que
puede recuperar del documento, muestra las páginas de referencia y no ejecuta acciones. Los
PDF escaneados sin capa de texto requieren OCR, que todavía no está incluido. El índice queda
en memoria del backend, se elimina al cerrar o reiniciar el documento y caduca tras dos horas
sin actividad; si el PDF queda abandonado, el backend lo purga al recibir la siguiente petición
de chat. Ni el contenido del PDF ni las preguntas se escriben en la auditoría.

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

## Configuración

| Variable | Por defecto | Para qué |
|---|---|---|
| `BIND_HOST` | `127.0.0.1` | Interfaz en la que Docker publica los puertos. `0.0.0.0` la abre a la red |
| `HUGGING_FACE_API_KEY` | — | Token opcional de Hugging Face |
| `ANON_ALLOWED_ORIGINS` | localhost 5173/4173/5000 | Orígenes aceptados al modificar datos, separados por comas |
| `ANON_DATA_DIR` | raíz del proyecto | Carpeta de los datos |
| `ANON_SECRET_KEY` | — | Clave de firma de las sesiones; si falta, se usa `secret.key` |
| `ANON_SESSION_HOURS` | `8` | Duración de la sesión |
| `ANON_OLLAMA_URL` | `http://127.0.0.1:11434` | Dirección de Ollama; Compose la fija a la red interna |
| `ANON_CHAT_MODEL` | `gemma3:1b` | Modelo generativo local de Ollama |
| `ANON_EMBEDDING_MODEL` | `embeddinggemma-2:270m` | Modelo local de embeddings |
| `ANON_CHAT_MAX_DISTANCE` | `0.65` | Distancia máxima inicial para aceptar un fragmento recuperado |
| `ANON_PROMETHEUS_URL` | — | Dirección de Prometheus. Vacía, el monitor queda desactivado |
| `FLASK_DEBUG` | `0` | Con `1` activa el depurador. Nunca en producción |

Con Docker, `BIND_HOST`, `HUGGING_FACE_API_KEY`, `ANON_ALLOWED_ORIGINS` y los ajustes del chat
van en el `.env`; el resto las fija `compose.yaml`. Sin Docker, todas se definen como variables
del sistema.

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

`users.json`, `secret.key` y `audit.jsonl` no deben subirse nunca al repositorio: ya están
en `.gitignore`.

El índice de Chroma del PDF activo es efímero: vive en memoria y no se añade a esos archivos.

## Tests

```bash
pip install pytest
python -m pytest    # backend
npm test            # alineación del frontend, con Node
```

Los del backend usan una carpeta temporal y un modelo falso, así que no tocan tus datos ni
cargan la IA, y tardan unos segundos. Los del frontend no necesitan navegador ni dependencias
extra.

## Limitaciones conocidas

- **El modelo de IA solo lee unas 400 palabras por página.** Si una página tiene más, lo que
  queda al final no se analiza y no se avisa. Es la limitación más seria.
- **El chat necesita texto extraíble del PDF.** Los documentos escaneados no se pueden consultar
  hasta incorporar OCR. Las respuestas pueden equivocarse: hay que comprobar las páginas citadas.
- **En textos jurídicos y administrativos el modelo se equivoca más**, porque está entrenado
  con español general.
- **La firma digital se sigue viendo en el panel izquierdo**, que muestra el PDF tal cual. Del
  texto anonimizado sí se quita.
- **La pestaña de palabras globales del panel está vacía.** Por ahora, para crear una palabra
  global hay que llamar a la API con `"global": true`.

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
server/             backend: sesión, usuarios, anonimización, rutas, monitor
src/                frontend: visor, anonimización y panel de administración
monitoring/         configuración de Prometheus
tests/              tests de pytest y, en tests/frontend/, de Node
docs/desarrollo.md  documentación técnica
```

La explicación completa de cómo está montado cada módulo está en
[docs/desarrollo.md](docs/desarrollo.md).
