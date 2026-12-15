# Documentación técnica

Versión **4.2.1**. Este documento explica cómo está montada la aplicación por dentro, para
quien tenga que mantenerla o ampliarla. La instalación y el uso están en el
[README](../README.md), y la lista de cambios de cada versión en el
[CHANGELOG](../CHANGELOG.md).

## Índice

1. [Introducción](#1-introducción)
2. [Qué cambió respecto a la V3](#2-qué-cambió-respecto-a-la-v3)
3. [Arquitectura](#3-arquitectura)
4. [Backend](#4-backend)
5. [La API](#5-la-api)
6. [Frontend](#6-frontend)
7. [Estilos](#7-estilos)
8. [index.html](#8-indexhtml)
9. [Los archivos de datos](#9-los-archivos-de-datos)
10. [Docker y monitorización](#10-docker-y-monitorización)
11. [Variables de entorno](#11-variables-de-entorno)
12. [Tests](#12-tests)
13. [Seguridad: qué protege qué](#13-seguridad-qué-protege-qué)
14. [Entidades que se anonimizan](#14-entidades-que-se-anonimizan)
15. [Limitaciones pendientes](#15-limitaciones-pendientes)
16. [Tamaño de los archivos](#16-tamaño-de-los-archivos)

---

## 1. Introducción

El **Visor PDF & Anonimización** es una aplicación web hecha para la Consejería de
Transformación Digital de la Junta de Andalucía. Sirve para abrir un PDF, ver su texto y
sustituir los datos personales que contenga por etiquetas del tipo `[NOMBRE]` o `[DNI]`, de
forma que el documento se pueda compartir sin incumplir el RGPD.

Hasta la V3 era una herramienta de un solo uso: quien tuviera acceso al puerto entraba, y
todo lo que se guardaba (el diccionario, las listas de nombres) era común para cualquiera que
la abriera. En la V4 eso cambia: **hay cuentas, hay contraseñas, hay dos roles y cada usuario
tiene sus propias palabras**. Además queda registro de quién hace qué, y los administradores
tienen un panel para gestionarlo todo y vigilar el consumo de la aplicación.

El otro gran cambio no se ve desde fuera: tanto el backend como el frontend estaban en dos
archivos enormes y ahora están repartidos en módulos pequeños, cada uno con una
responsabilidad. Y hay tests, que antes no había ninguno.

Lo que se usa:

| Capa | Tecnología |
|---|---|
| Frontend | Vite 8, JavaScript con módulos ES, pdfjs-dist 5 |
| Backend | Python 3.12 con Flask 3.1 |
| Detección de entidades | PyTorch 2.15, Transformers 5.23 (`BSC-LT/roberta_model_for_anonimization`) y spaCy 3.8 (`es_core_news_lg`) |
| Chat local | ChromaDB 1.5.9 en memoria, Ollama con `gemma3:1b` y `embeddinggemma-2:270m` |
| Sesiones | Cookie firmada de Flask, contraseñas con los hashes de Werkzeug |
| Estilos | CSS a mano, con variables propias y sin frameworks |
| Despliegue | Docker Compose: API, web, Ollama, cAdvisor y Prometheus |
| Monitorización | cAdvisor 0.61 y Prometheus 3.5 (LTS) |
| Tests | pytest para el backend y `node:test` para la alineación del frontend |

---

## 2. Qué cambió respecto a la V3

### 2.1. Ahora hay que iniciar sesión

Lo primero que se ve al abrir la aplicación es un formulario de usuario y contraseña. Por
detrás es una sesión guardada en una cookie firmada por Flask.

La parte importante de cómo está montado está en `server/auth.py`, en un `before_request` que
se ejecuta antes que cualquier ruta. La regla es **denegar por defecto**: solo `/login`,
`/session` y `/logout` son públicas; todo lo demás exige sesión. Se hizo así a propósito,
porque la alternativa (ir marcando ruta por ruta cuál está protegida) falla el día que alguien
añade una ruta nueva y se olvida de protegerla. Con esta forma, una ruta nueva nace protegida.

Hay un detalle que da bastante juego y conviene entender: **la sesión se vuelve a comprobar
contra `users.json` en cada petición**. En la cookie no solo se guarda el nombre de usuario,
también un campo `pv`, que es un trozo del hash de la contraseña. En cada petición se compara
el `pv` de la cookie con el que hay ahora mismo en el archivo. Si no coinciden, es que la
contraseña ha cambiado, y la sesión deja de valer. Lo mismo si la cuenta se ha desactivado.
Gracias a esto, cuando un admin desactiva a alguien o le cambia la contraseña, **esa persona
se queda fuera en su siguiente clic**, sin reiniciar el servidor ni esperar a que caduque nada.

Otras cosas del login:

- A los **5 intentos fallidos** la cuenta se bloquea 15 minutos. El bloqueo va por nombre de
  usuario y se guarda en memoria. Una vez bloqueado, aunque escribas la contraseña buena sigue
  sin dejarte entrar hasta que pase el tiempo. Es intencionado; si no, bastaría con acertar
  para saltárselo. Un login correcto antes de llegar a los cinco reinicia el contador.
- Si la contraseña es **correcta pero la cuenta está desactivada**, se le dice claramente:
  "Tu cuenta está desactivada. Contacta con un administrador". Esto se puede hacer porque esa
  persona ya ha demostrado que es la dueña de la cuenta. En cambio, si la contraseña es mala,
  el mensaje es siempre el genérico "Usuario o contraseña incorrectos", tanto si el usuario
  existe como si no, para que nadie pueda ir probando nombres a ver cuáles hay.
- Por el mismo motivo, cuando se comprueba un usuario que no existe se verifica igualmente la
  contraseña contra un hash ficticio. Si no se hiciera, la respuesta sería notablemente más
  rápida para los usuarios inexistentes y eso también delata qué cuentas hay.
- La cookie es `HttpOnly` (JavaScript no puede leerla) y `SameSite=Lax`. Tiene un nombre
  propio, `anon_session`, porque en `localhost` las cookies no se separan por puerto y, si se
  llamara como la de por defecto, podría pisarse con la de otro proyecto.
- La sesión dura 8 horas, configurable con `ANON_SESSION_HOURS`.

### 2.2. Roles y panel de administración

Hay dos roles, `admin` y `user`. Los admins ven un botón "Administración" en la cabecera que
abre un modal con pestañas, parecido a los de Diccionario y Ajustes.

Conviene insistir en una cosa: **ocultar el botón no protege nada**. Cualquiera puede abrir la
consola del navegador y llamar a `/admin/users` a mano. Lo que protege de verdad es un
`before_request` en `routes_admin.py` que comprueba el rol y devuelve 403 si no eres admin,
además de dejarlo apuntado en la auditoría.

Hay dos pestañas funcionando:

- **Usuarios**: la tabla con todas las cuentas (nombre, rol, si está activo y cuándo se creó),
  un formulario para crear una nueva y otro para restablecer contraseñas.
- **Estadísticas**: una fila de tarjetas con el número de cuentas totales, activas,
  desactivadas, cuántos administradores activos hay y cuántas altas ha habido en los últimos
  30 días.

Algunas reglas que se aplican tanto en el panel como en el script de consola:

- **Los usuarios no se borran, se desactivan.** Si se borraran pasarían dos cosas malas: las
  palabras que esa persona hubiera metido en el diccionario se quedarían sin dueño, y en la
  auditoría aparecerían acciones de un usuario que ya no existe en ninguna parte.
- **Un admin no puede quitarse permisos a sí mismo**, ni bajarse a `user` ni desactivarse. Si
  lo intenta recibe un 400 con "No puedes quitarte permisos a ti mismo".
- **Siempre tiene que quedar al menos un administrador activo.** La comprobación no está en
  las rutas sino dentro de `users._update()`, que es la función por la que pasan los cambios
  de rol, de estado y de contraseña. Al ponerla ahí, el script de consola también la respeta:
  no puedes dejar la aplicación sin administrador ni entrando en el servidor.
- **Un admin no cambia su propia contraseña desde el panel.** El botón "Restablecer" está
  desactivado en tu propia fila. El motivo es el `pv` explicado arriba: cambiarte la
  contraseña invalida tu propia sesión y te echa de la aplicación en ese mismo momento. Para
  cambiar la tuya está `manage_users.py passwd`.

### 2.3. Las palabras del diccionario tienen propietario

Esto es lo que más cambia en el día a día, así que conviene explicarlo despacio.

**Cómo era en la V3.** El diccionario (`dictionary.json`) era una lista de cadenas:

```json
["Expediente 4521", "Clínica del Pilar"]
```

Como no había usuarios, esa lista era de todos. Si alguien añadía una palabra, se le censuraba
a cualquiera que usara la aplicación. Con cuentas eso no vale: si Ana añade el nombre de un
expediente suyo, no tiene sentido que a Luis se le empiece a tachar esa misma palabra en sus
documentos, que no tienen nada que ver.

**Cómo es ahora.** Cada entrada guarda, además de la palabra, de quién es:

```json
[
  {"word": "Expediente 4521",   "owner": "ana"},
  {"word": "Clínica del Pilar", "owner": "luis"},
  {"word": "Fundación Progreso", "owner": null}
]
```

Hay dos tipos de entrada:

- **Palabra de un usuario** (`owner` con un nombre). Solo se le aplica a esa persona y solo
  ella la ve en su lista. Es el caso normal: todo lo que añades desde el menú de clic derecho
  nace con tu nombre.
- **Palabra global** (`owner: null`). Es una palabra **sin dueño, que se le aplica a todo el
  mundo**: aparece en la lista de todos los usuarios, a todos se les censura, y nadie salvo un
  admin puede quitarla. Están pensadas para términos que interesan a toda la organización, por
  ejemplo el nombre de una entidad que siempre hay que tachar salga en el documento que salga.

Las palabras globales salen de dos sitios:

1. **De los archivos antiguos.** Cuando el sistema lee una entrada que es una cadena suelta
   (el formato de la V3), la interpreta como global. Es lo lógico: esas palabras se le
   aplicaban a todo el mundo y así siguen haciéndolo. Gracias a esto los archivos de la V3
   funcionan tal cual, sin tener que convertir nada.
2. **De un admin que las cree a propósito**, enviando `"global": true` en el cuerpo de la
   petición. Aquí está la pega: esa opción **todavía no tiene interfaz**. La pestaña "Palabras"
   del panel, que es donde iría, está sin hacer. Hoy por hoy, para crear una palabra global
   hay que llamar a la API a mano o editar el JSON. El backend ya lo soporta entero; lo que
   falta son los botones.

En la lista del diccionario esto se ve así: las globales llevan una etiqueta "global" al lado,
y las que no puedes borrar (porque son de otro o son globales y tú no eres admin) muestran un
candado 🔒 en lugar del botón de eliminar.

El resumen de quién puede hacer qué:

| | Qué ve | Qué puede añadir | Qué puede borrar |
|---|---|---|---|
| `user` | las suyas y las globales | solo las suyas | solo las suyas |
| `admin` | todas, de quien sean | las suyas, las de otros y las globales | cualquiera |

Un admin que quiera borrar la palabra de otra persona tiene que decir de quién es, mandando
`"owner": "luis"` o `"global": true`. Si no lo dice, el servidor entiende que va a por las
suyas. Esto es a propósito, para que borrar lo de otro sea siempre un acto deliberado.

Lo mismo se aplica a `nombres.json`, `lugares.json` y `organizaciones.json`, que funcionan
exactamente igual.

### 2.4. Registro de auditoría

Hay un archivo nuevo, `audit.jsonl`, con **una línea JSON por evento**. Solo se escribe al
final, nunca se relee ni se reescribe entero. La razón es que así, si el proceso se corta a
mitad de una escritura, como mucho se estropea la última línea; el resto del historial queda
intacto.

La auditoría **no** guarda el texto de los documentos ni el contenido de las palabras del
diccionario. De una palabra se apunta su longitud (`word_len`), no la palabra. El chat conserva
temporalmente el texto del PDF y los fragmentos indexados en memoria para poder responder;
ese índice pertenece al usuario, se elimina al cerrar el documento y caduca tras dos horas.
La purga por caducidad es perezosa: se realiza en la siguiente petición de chat o indexación.
Sería bastante absurdo montar una herramienta para quitar datos personales y acabar
escribiéndolos todos en un log.

Una línea tiene esta pinta:

```json
{"ts":"2026-02-03T10:14:22.481Z","event":"dictionary_add","user":"ana","ip":"10.0.0.8","owner":"ana","word_len":15,"added":true}
```

Los eventos que se registran son: `login_ok`, `login_fail`, `login_blocked`, `login_disabled`,
`logout`, `access_denied`, `origin_rejected`, `forbidden`, `anonymize`, `dictionary_add`,
`dictionary_remove`, `list_add`, `list_remove`, `admin_user_create`, `admin_user_role`,
`admin_user_active` y `admin_user_password`.

Dos detalles: la IP se lee de `X-Forwarded-For` cuando la petición viene del proxy de Vite
(si no, todas serían `127.0.0.1` y no servirían de nada), y `log_event()` nunca lanza
excepciones. Si falla al escribir, lo avisa por consola y sigue. Que no se pueda escribir el
log no es motivo para tumbar la petición del usuario.

### 2.5. El backend repartido en módulos

`backend.py` ha pasado de 608 líneas a 52. Ahora solo crea la app, registra los blueprints y
los manejadores de error. Todo lo demás vive en el paquete `server/`, con un módulo por tema:
usuarios, autenticación, auditoría, estadísticas, recursos, listas de palabras, modelos,
patrones, motores de anonimización, errores y las rutas separadas en tres archivos.

`users.py`, `stats.py`, `resources.py` y `wordlists.py` no importan Flask, y eso permite
probarlos en los tests sin levantar un servidor ni cargar los modelos de IA, que tardan casi
un minuto en arrancar.

### 2.6. El frontend repartido en módulos

`main.js` ha pasado de 847 líneas a 20: importa los módulos y llama a `iniciarSesion()`. Cada
módulo registra sus propios listeners al cargarse, así que importarlo es activarlo.

El estado compartido está en `src/state.js`, dentro de un objeto `state`. Esto tiene truco: un
módulo ES **no puede reasignar una variable que ha importado de otro**. Si `pageNum` fuera un
`let` exportado, `pdf.js` no podría cambiarlo. Metiéndolo como propiedad de un objeto
(`state.pageNum = 2`) sí funciona, porque lo que se modifica es el objeto, no el enlace.

### 2.7. Se acabó el CORS: ahora todo pasa por `/api`

En la V3 el frontend llamaba directamente a `http://127.0.0.1:5000` y el backend tenía CORS
abierto a cualquier origen. Eso con cookies de sesión se complica bastante y además es mala
idea.

Ahora `API_BASE` es `/api`, una ruta relativa. Vite coge todo lo que empiece por `/api`, le
quita el prefijo y se lo pasa a Flask. Para el navegador todo ocurre en el mismo origen
(`localhost:5173`), así que **CORS desaparece del proyecto** (ya no se usa `flask-cors`) y la
cookie viaja sin configuración especial.

Como red extra, las peticiones que modifican datos (POST, PUT, PATCH, DELETE) se rechazan con
403 si el navegador manda una cabecera `Origin` que no está en la lista de permitidos.

Un efecto práctico de esto: hay que abrir siempre **el 5173**. El 5000 solo sirve la API y, si
lo abres directamente, no verás la aplicación.

### 2.8. Fuera Presidio

El cuarto motor de anonimización (Microsoft Presidio) se ha quitado del todo: del backend, del
frontend, de los ajustes y de la leyenda. En la práctica casi nunca estaba instalado, la
interfaz tenía que gestionar el caso de "no disponible" por todas partes y el mantenimiento no
compensaba. Quedan los tres de siempre: IA, RegEx y Diccionario.

### 2.9. Monitor de recursos

Desde la 4.2.0, los administradores ven en la esquina inferior izquierda el uso de CPU y
memoria de los contenedores `api`, `web` y `ollama`. La idea es saber de un vistazo si la
aplicación va justa, por ejemplo mientras se anonimiza un PDF grande o se consulta el chat,
sin abrir Docker Desktop.

Se probaron dos formas más sencillas antes de llegar a la actual, y se descartaron:

- **Leer el cgroup desde el backend** (`/sys/fs/cgroup`). Funcionaba, pero cada contenedor
  solo puede leer el suyo, así que `web` quedaba fuera. Además había que hacer dos lecturas
  separadas por medio segundo en cada petición para calcular la CPU.
- **Lanzar `docker stats` desde el backend.** El contenedor `api` no tiene acceso al motor de
  Docker. Dárselo significaría montar `/var/run/docker.sock`, y quien controla ese socket
  controla la máquina entera: un fallo en la web se convertiría en acceso total. Además cada
  llamada tarda unos 2 segundos y no guarda histórico.

La solución usa dos herramientas estándar:

```
cAdvisor ── Prometheus la consulta cada 1 s ──► Prometheus ◄── PromQL ── Flask /admin/resources ◄── indicador
(mide api, web y ollama)                        (guarda 7 días)          (solo admins)
```

**cAdvisor** mide todos los contenedores desde fuera, **Prometheus** guarda las métricas y el
**backend** le pregunta con PromQL. El navegador nunca habla con ninguno de los dos: no tienen
login, así que no publican puertos y solo se llega a ellos desde la red interna de Docker.
Los detalles de cada pieza están en los apartados [4.11](#411-serverresourcespy),
[6.12](#612-uiresourcemonitorjs) y [10](#10-docker-y-monitorización).

### 2.10. Cosas más pequeñas

- El **modo oscuro se recuerda** entre sesiones, en `localStorage`. La lectura y la escritura
  van dentro de un `try/catch` porque en navegación privada o con el almacenamiento bloqueado
  el acceso lanza una excepción y tiraría el módulo entero.
- Los JSON se escriben de forma **atómica**: primero en un archivo temporal y luego un
  `os.replace` encima del bueno. Si el proceso muere a mitad, el archivo original sigue
  entero; nunca te encuentras un `users.json` cortado por la mitad.
- Todas las respuestas llevan `Cache-Control: no-store`.
- Los datos que vienen de otras personas (nombres de usuario, palabras del diccionario) se
  pintan siempre con `textContent`, nunca con `innerHTML`.
- El depurador de Flask está apagado salvo que pongas `FLASK_DEBUG=1`. En la V3 estaba
  siempre encendido, y con él cualquiera que provoque un error puede ejecutar código en el
  servidor desde la página de error.

---

## 3. Arquitectura

Sigue siendo cliente-servidor desacoplado. El frontend lo sirve Vite en el 5173 y habla con
Flask (5000) a través del proxy `/api`. Con Docker se suman cAdvisor y Prometheus, sin puertos
publicados.

```
proyecto/
├── backend.py                  Crea la app Flask y registra los blueprints
├── manage_users.py             Gestión de usuarios por consola
├── requirements.txt
├── server/
│   ├── config.py               Constantes, rutas de archivos y variables de entorno
│   ├── auth.py                 Login, sesión y la guardia que protege toda la API
│   ├── users.py                Usuarios, contraseñas y validaciones
│   ├── stats.py                Cifras del panel de administración
│   ├── resources.py            CPU y memoria de los contenedores, consultando a Prometheus
│   ├── audit.py                Registro de eventos
│   ├── storage.py              Leer y escribir JSON sin corromperlo
│   ├── errors.py               Errores de la API y su conversión a JSON
│   ├── wordlists.py            Diccionario y listas, con dueño por palabra
│   ├── models.py               Carga de los modelos NER y spaCy
│   ├── patterns.py             Expresiones regulares compiladas
│   ├── anonymizers.py          Los motores de anonimización
│   ├── routes_anonymize.py     Rutas de anonimización
│   ├── chat.py                 Chat local del PDF, Chroma efímero y cliente Ollama
│   ├── routes_lists.py         Rutas de diccionario y listas
│   └── routes_admin.py         Rutas del panel de administración
├── src/
│   ├── main.js                 Punto de entrada
│   ├── config.js               Constantes del frontend
│   ├── state.js                Estado compartido
│   ├── api.js                  Peticiones, sesión caducada y tipos de error
│   ├── auth.js                 Login, logout y pantallas
│   ├── dom.js                  Referencias al DOM que usan varios módulos
│   ├── utils.js                escapeHtml
│   ├── pdf.js                  Abrir, mostrar y navegar el PDF
│   ├── search.js               Buscar y resaltar
│   ├── export.js               Guardar en PDF, TXT, JSON e imprimir
│   ├── style.css
│   ├── anonymize/
│   │   ├── align.js            Emparejar original y anonimizado (sin DOM)
│   │   ├── merge.js            Pintar el resultado y restaurar
│   │   ├── run.js              Anonimizar sin preguntar y llamadas a la API
│   │   └── review.js           Revisión entidad a entidad
│   └── ui/
│       ├── chatbot.js          Índice temporal del PDF y chat de solo lectura
│       ├── admin.js            Panel de administración: usuarios
│       ├── adminStats.js       Panel de administración: estadísticas
│       ├── resourceMonitor.js  Monitor de recursos de la esquina
│       ├── modals.js           Modales de diccionario y ajustes
│       ├── settings.js         Ajustes y leyenda
│       ├── contextMenu.js      Menú del clic derecho
│       ├── theme.js            Modo oscuro
│       └── toast.js            Avisos temporales
├── monitoring/
│   └── prometheus.yml          Qué recoge Prometheus y cada cuánto
├── tests/                      pytest y, en tests/frontend/, node:test
├── index.html
├── vite.config.js
├── compose.yaml
├── Dockerfile.api
├── Dockerfile.web
└── (datos)                     users.json, dictionary.json, nombres.json, lugares.json,
                                organizaciones.json, fechas.json, audit.jsonl, secret.key
```

### Flujo del código

1. Se carga la página, pero la herramienta está oculta: el `<body>` arranca con la clase
   `auth-comprobando` mientras se pregunta a `GET /session` si hay sesión. Si no la hay,
   aparece el formulario de login.
2. Una vez dentro, el usuario abre un PDF.
3. `pdfjs-dist` saca el texto de la página y lo muestra en el panel izquierdo.
4. El frontend extrae el texto de todas las páginas y lo manda a `/chat/documents` para
   indexarlo temporalmente en Chroma; al finalizar, el panel habilita las consultas sobre
   ese PDF (ver [Chat local del PDF](#chat-local-del-pdf)).
5. Al pulsar **Anonimizar**, el texto de la página actual se manda a los endpoints de los métodos que estén
   activos en Ajustes.
6. El backend devuelve el texto con las etiquetas puestas, aplicando las palabras del
   diccionario que le correspondan **a ese usuario** más las globales.
7. El frontend va preguntando entidad por entidad si se anonimiza o se deja.
8. El resultado aparece en el panel derecho con las etiquetas coloreadas según el método que
   las detectó. Desde ahí se puede restaurar cualquiera con un clic, buscar, exportar o
   imprimir.
9. Por el camino, cada operación deja su línea en `audit.jsonl`; las preguntas y el texto del
   PDF no se guardan en esa auditoría.

---

## 4. Backend

### 4.1. `backend.py`

52 líneas que solo montan la aplicación.

- Crea la app con `static_folder=None`. Esta aplicación **solo sirve la API**; los archivos
  estáticos los sirve Vite, así que no hace falta que Flask se ocupe de ellos.
- Llama a `init_auth(app)`, que configura la cookie de sesión y engancha la guardia.
- Registra los tres blueprints.
- Llama a `register_error_handlers(app)`, de `server/errors.py`, para que **cualquier** error
  salga en JSON, incluidos los 404 y las excepciones no previstas. En la V3, un error
  inesperado devolvía la página HTML de Flask y el frontend, que esperaba JSON, se quedaba
  colgado con un error raro de parseo. Está explicado en el
  [apartado 4.12](#412-servererrorspy).
- Expone `GET /` como comprobación de que el servidor está vivo.
- Al arrancar, si no hay ningún usuario, imprime el comando para crear el primero. Sin eso,
  una instalación nueva se queda en un login al que no puedes entrar y no es evidente por qué.

### 4.2. `server/config.py`

Aquí están los valores que conviene poder cambiar en un sitio:

| Constante | Por defecto | Para qué |
|---|---|---|
| `DATA_DIR` | raíz del proyecto | Dónde se guardan los datos; se cambia con `ANON_DATA_DIR` |
| `ROLES` | `("admin", "user")` | Los roles que existen |
| `SESSION_HOURS` | 8 | Cuánto dura la sesión |
| `MIN_PASSWORD_LENGTH` | 8 | Mínimo de la contraseña |
| `MAX_PASSWORD_LENGTH` | 1024 | Máximo, para que nadie mande 10 MB y tenga al servidor hasheando |
| `MAX_FAILED_LOGINS` | 5 | Fallos antes de bloquear |
| `LOCKOUT_MINUTES` | 15 | Cuánto dura el bloqueo |
| `STATS_PERIOD_DAYS` | 30 | Días que cubren las estadísticas |
| `PROMETHEUS_URL` | vacío | Dirección de Prometheus; vacío desactiva el monitor |
| `COMPOSE_PROJECT` | vacío | Proyecto de Docker Compose que se vigila |
| `MONITORED_SERVICES` | `("api", "web", "ollama")` | Servicios que salen en el monitor, en ese orden |
| `PROMETHEUS_TIMEOUT` | 2 | Segundos de espera por consulta |
| `CPU_RATE_WINDOW` | `"5s"` | Ventana sobre la que se calcula la media de CPU |
| `MAX_WORD_LENGTH` | 200 | Longitud máxima de una palabra del diccionario |
| `ALLOWED_ORIGINS` | localhost 5173/4173/5000 | Orígenes aceptados al escribir |

También está `PALABRAS_EXCLUIDAS`, una lista de términos que el detector de entidades **no**
debe tachar aunque los marque. Son artículos y preposiciones, los meses y días, vocabulario
administrativo ("resolución", "expediente", "consejería", "convocatoria") y los nombres de las
provincias andaluzas. El modelo tiende a marcar "Consejería de..." como organización y
"Andalucía" como lugar, y en estos documentos eso es ruido constante, no un dato personal.

### 4.3. `server/auth.py`

**La clave secreta.** `load_secret_key()` usa `ANON_SECRET_KEY` si existe y, si no, lee o crea
`secret.key` con permisos `0600`. Si se generara una clave nueva en cada arranque, todas las
sesiones se caerían cada vez que reiniciaras el servidor.

**El bloqueo por intentos.** Un diccionario en memoria, protegido con un lock, que guarda los
instantes de los fallos recientes de cada usuario. Se quitan las entradas viejas al consultar
y, si el diccionario pasa de 1000 claves, se limpia entero; si no, alguien que pruebe nombres
inventados a lo bruto podría hacerlo crecer sin límite.

**`_session_user()`** devuelve un par `(usuario, motivo)`. Lo del motivo es porque hay dos
formas de perder la sesión y no se cuentan igual: si te han desactivado la cuenta, se te dice;
si el `pv` no cuadra porque te han cambiado la contraseña, no se concreta nada, porque esa
diferencia podría usarse para sacar información.

**`init_auth(app)`** configura la cookie y registra dos funciones: la guardia antes de cada
petición (que comprueba el `Origin` en escrituras, exige sesión y deja el usuario en `g.user`)
y una después, que añade `Cache-Control: no-store`.

### 4.4. `server/users.py`

Todo lo que toca `users.json`. No importa Flask, de ahí que el script de consola y los tests
puedan usarlo directamente.

El archivo tiene esta forma:

```json
{
  "version": 1,
  "users": {
    "ana": {
      "password_hash": "scrypt:32768:8:1$...",
      "role": "admin",
      "active": true,
      "created": "2026-01-15T09:30:00Z"
    }
  }
}
```

El nombre de usuario tiene que cumplir `^[a-z0-9][a-z0-9._-]{2,31}$`: entre 3 y 32 caracteres,
empezando por letra o número. Se normaliza a minúsculas, así que "Ana" y "ana" son la misma
persona y da igual cómo lo escribas al entrar.

Los errores se lanzan como `UserError`, con el mensaje ya escrito en español y listo para
enseñar. Así la ruta no tiene que traducir nada: convierte la excepción en un 400 y manda el
texto tal cual.

`list_users()` nunca devuelve el `password_hash` ni el `pv`. Hay un test que lo comprueba,
porque es el típico campo que se cuela sin querer al añadir una columna a la tabla.

### 4.5. `server/routes_admin.py`

Blueprint con prefijo `/admin`. El `before_request` que comprueba el rol va a nivel de
blueprint, no de ruta, para que cualquier ruta que se añada después quede protegida sin
acordarse de nada. Un usuario normal que llama a `/admin/resources` recibe el 403 antes de
que se haga ninguna consulta a Prometheus.

Cuando una acción sale bien, la respuesta incluye la lista de usuarios ya actualizada
(`{"ok": true, "users": [...]}`). Así el frontend repinta la tabla sin tener que hacer una
segunda petición, y no se da el caso en el que la tabla muestra un estado y el servidor
tiene otro.

Solo se usan GET y POST, igual que en el resto de la API.

### 4.6. `server/routes_lists.py` y `server/wordlists.py`

`wordlists.py` es donde vive la lógica de los propietarios que se explica en el
[apartado 2.3](#23-las-palabras-del-diccionario-tienen-propietario):

- `load_entries()` lee el archivo y normaliza las dos formas posibles: las cadenas sueltas del
  formato antiguo pasan a ser `{"word": ..., "owner": null}`.
- `load_words(filepath, usuario)` devuelve las palabras que hay que aplicarle a alguien: las
  suyas y las globales, sin repetidas. Es la que usan los motores de anonimización.
- `visible_entries(filepath, username, role)` devuelve lo que esa persona puede ver, marcando
  cada entrada con `editable`. El frontend usa esa marca para enseñar el botón de borrar o el
  candado.
- `add_entry()` evita duplicados. Tiene un caso curioso: si la palabra ya existe como global y
  un usuario intenta añadirla como suya, no se añade, porque ya se le está aplicando igualmente
  y tendría dos entradas que hacen lo mismo.
- `remove_entries()` devuelve `(eliminadas, bloqueadas)`. Si no ha podido borrar nada pero
  había coincidencias que no te pertenecen, la ruta responde 403 con "Solo puedes eliminar tus
  propias palabras", que es más útil que un "no encontrado" cuando la palabra sí está ahí
  delante en la lista.

En `routes_lists.py` se aplican los permisos y se audita cada operación con la **longitud** de
la palabra, nunca con la palabra.

### 4.7. La anonimización

**`server/models.py`** carga los dos modelos al importarse: el pipeline NER de Hugging Face
(con `aggregation_strategy="simple"`, que junta los trozos de palabra en una sola entidad) y
spaCy `es_core_news_lg`. Si spaCy falla, `nlp` se queda en `None`, se avisa por consola con el
motivo y la aplicación sigue funcionando sin ese refuerzo en lugar de no arrancar. Cargar esto
lleva entre 15 y 60 segundos según la máquina.

**`server/patterns.py`** tiene las expresiones regulares compiladas a nivel de módulo, para no
recompilarlas en cada petición: profesiones (más de 50, con las variantes de género),
direcciones, código postal con ciudad, ciudad en mayúsculas, URL, teléfono, DNI, NIE, fecha
numérica, fecha literal, edad y correo.

**`server/anonymizers.py`** tiene los dos motores:

`anonymize_text(text, tipos_permitidos)` es el de IA. El orden es: quitar la firma digital →
NER de Transformers (solo lo que supere el 80 % de certeza) → spaCy para lo que al primero se
le haya escapado → las regex de profesión, dirección y código postal → el resto de regex →
limpiar etiquetas repetidas seguidas. Una función interna, `añadir()`, descarta los
solapamientos y las palabras de la lista de excluidas antes de aceptar cada sustitución.

Las regex por tipo están agrupadas en una tabla, `REGLAS_REGEX`, y un bucle aplica solo las
que tocan. En la V3 era una cadena de `if`, uno por tipo, cada uno con sus llamadas sueltas a
`sub()`. Hacía lo mismo, pero añadir un tipo nuevo obligaba a tocar varios sitios. El orden de
aplicación se ha mantenido igual, incluso cuando un tipo tiene varios patrones, porque
cambiarlo altera el resultado.

`anonymize_text_regex(text, usuario)` es la versión sin IA, con un orden fijo pensado para que
los patrones no se pisen (las URL antes que los correos, el NIE antes que el DNI, y así
sucesivamente).

`remove_firma(text)` limpia lo que mete la firma electrónica en el texto extraído: bloques de
verificación de integridad, el Código Seguro de Verificación, las líneas `FIRMADO POR ...
FECHA ...`, las cadenas largas en base64 (que son certificados) y los correos de la firma.

**`server/routes_anonymize.py`** valida la petición antes de llamar a los motores. Si el cuerpo
no es un objeto JSON, si `text` no es una cadena o está vacío, o si `tipos` no es una lista de
cadenas, responde 400 con el motivo. Antes de la 4.2.1 esos casos acababan en un 500.

El diccionario (`/anonymize-dictionary`) usa la misma expresión regular que las listas,
`build_regex_from_list()` de `storage.py`: solo palabras completas, sin distinguir mayúsculas y
con las más largas primero. Hasta la 4.2.0 aplicaba un `re.sub()` por cada palabra, sin
comprobar que fuera una palabra completa, así que "Ana" censuraba parte de "Mariana" y el
resultado dependía del orden del archivo.

### 4.8. `server/audit.py`

Ya está explicado en el [apartado 2.4](#24-registro-de-auditoría). Tiene dos funciones:
`log_event()` y `read_events(limit)`. Esta última lee solo el final del archivo con un `deque`
y se salta las líneas que no sean JSON válido; está preparada para una futura pestaña de
auditoría en el panel, que todavía no existe.

### 4.9. `server/stats.py`

Calcula las cifras del panel sin depender de Flask. `summary()` devuelve:

```json
{
  "period_days": 30,
  "users": {"total": 12, "active": 10, "inactive": 2, "active_admins": 2, "new": 3}
}
```

Está escrito pensando en que va a crecer: cada bloque de estadísticas es su propia función, y
añadir uno nuevo (accesos, anonimizaciones del mes) es escribir otra función y añadir su clave
en `summary()`. `summary()` acepta un parámetro `now` para que los tests puedan fijar la fecha
y comprobar el corte de los 30 días sin depender del día en que se ejecuten.

### 4.10. `server/storage.py`

`load_json_list`, `save_json_list`, `atomic_write_json` y `build_regex_from_list`.

De esta última conviene saber que **ordena las palabras de más larga a más corta** antes de
unirlas con `|`. Importa: si el diccionario tiene "Clínica" y "Clínica del Pilar" y la corta
va primero, la expresión regular casa solo "Clínica" y deja " del Pilar" a la vista.

### 4.11. `server/resources.py`

Consulta a Prometheus y calcula los porcentajes del monitor. Como `stats.py`, no usa Flask.
Usa `urllib`, de la biblioteca estándar, así que no añade dependencias.

- `query(promql)` llama a `/api/v1/query` y devuelve una lista de `(etiquetas, valor)`.
  Cualquier fallo (sin conexión, timeout, JSON roto, respuesta de error) lanza
  `PrometheusError`.
- `_selector()` construye el filtro de etiquetas: proyecto de Compose, servicios vigilados y
  `oneoff="False"`. Los valores salen de la configuración, nunca de la petición, y van entre
  comillas escapadas.
- `summary()` hace 6 consultas pequeñas y usa los mismos criterios que `docker stats`:

| Dato | Métrica de cAdvisor | Cálculo |
|---|---|---|
| CPU usada | `container_cpu_usage_seconds_total` | `rate(...[5s])`: núcleos usados de media en los últimos 5 s |
| Límite de CPU | `container_spec_cpu_quota / container_spec_cpu_period` | Si no hay cuota, los núcleos de la máquina |
| Memoria usada | `container_memory_working_set_bytes` | Memoria en uso sin la caché que el kernel puede liberar |
| Límite de memoria | `container_spec_memory_limit_bytes` | Si vale 0, la RAM de la máquina |

Los porcentajes se redondean a un decimal y se limitan a 0-100. La respuesta es
`{"available": true, "containers": [...]}`, con `running: false` para un contenedor del que
no hay datos. Si no se puede responder, devuelve `{"available": false, "reason": ...}` con
`not_configured` (falta `ANON_PROMETHEUS_URL`), `unreachable` (Prometheus no responde) o
`no_data` (responde, pero sin datos de cAdvisor).

Los contenedores se identifican por las etiquetas de Compose, no por su nombre, que cambia si
se recrean. La etiqueta `oneoff="False"` se añadió tras un fallo en las pruebas: las imágenes
que construye Compose ya llevan las etiquetas de proyecto y servicio, así que un contenedor
lanzado a mano con esa imagen se sumaba a las cifras de `web`. `oneoff` solo la pone Compose
en los contenedores de servicio.

**La ventana de la CPU depende del ritmo de cAdvisor.** La CPU sale de restar dos muestras,
así que `CPU_RATE_WINDOW` tiene que abarcar varias. Con muestras cada segundo, 5 s da unas 5.
Si se sube `--housekeeping_interval` sin subir la ventana, la CPU sale "—".

### 4.12. `server/errors.py`

Desde la 4.2.1, los errores se gestionan en un único sitio. Una ruta no construye la respuesta
de error a mano: **lanza una excepción** y un manejador global la convierte en JSON.

```python
from .errors import PeticionInvalida

if not word:
    raise PeticionInvalida("Palabra vacía")
```

| Excepción | Código | Cuándo |
|---|---:|---|
| `PeticionInvalida` | 400 | El cuerpo o los parámetros no son válidos |
| `NoAutenticado` | 401 | No hay sesión válida |
| `Prohibido` | 403 | Hay sesión, pero no permiso |
| `DemasiadosIntentos` | 429 | Bloqueo temporal tras varios logins fallidos |

Todas heredan de `ApiError`, que acepta campos extra para la respuesta (así sale el
`retry_after` del bloqueo de login). `json_body(request)` devuelve el cuerpo como `dict` o lanza
`PeticionInvalida`, y evita repetir esa comprobación en cada ruta.

`register_error_handlers(app)` registra tres manejadores, del más concreto al más general:

1. **`ApiError`**: el mensaje está pensado para el usuario y se envía tal cual, con su código.
2. **Errores HTTP de Werkzeug** (404, 405, 413…): se envía su descripción.
3. **Cualquier otra excepción**: es un fallo nuestro. Se apunta con la traza completa en el log
   del servidor y al cliente solo le llega "Error interno del servidor". Así una excepción no
   enseña rutas, versiones ni datos a quien la provoque.

Lo usan `auth.py`, `routes_lists.py` y `routes_anonymize.py`. `routes_admin.py` todavía
construye sus errores con `jsonify`, porque es anterior a este módulo. Funciona igual, pero una
ruta nueva debería usar `errors.py`.

---

### 4.13. `server/chat.py`

Implementa el backend del chat como un blueprint Flask con el prefijo `/chat`. La guardia
global de `auth.py` exige una sesión válida antes de atender estas rutas. El módulo valida
el texto recibido, crea y elimina índices temporales, busca contexto en ChromaDB y solicita
la generación a Ollama.

Al indexar, `_read_pages()` valida la lista de páginas, sus números y el tamaño total.
`_split_page()` divide el texto de cada página en fragmentos de 220 palabras con un
solapamiento de 40 palabras. `_embed()` solicita a EmbeddingGemma los vectores en lotes de
hasta 32; cada fragmento se guarda en ChromaDB junto con su texto y número de página. La
colección utiliza distancia coseno.

Al recibir una pregunta, `_answer()` genera su vector y pide a ChromaDB como máximo los cinco
fragmentos más cercanos. Descarta los que superan `ANON_CHAT_MAX_DISTANCE`; si ninguno cumple
el umbral, devuelve una abstención sin llamar a Gemma. Si hay contexto, lo combina con la
pregunta y el historial permitido y llama al modelo generativo. Las páginas citadas se obtienen
de los metadatos de los fragmentos recuperados, no del texto generado por el modelo.

Los límites de entrada, la propiedad por usuario, el vencimiento del índice a las dos horas
y la limpieza al cerrar o sustituir el PDF acotan el uso de memoria y evitan que una cuenta
consulte el índice de otra. ChromaDB usa `EphemeralClient`, por lo que un reinicio del backend
elimina los índices. La auditoría registra metadatos operativos, pero no el texto del PDF ni
la pregunta. El prompt trata el documento como contenido no confiable; es una instrucción al
modelo, no una garantía de que toda respuesta sea correcta.

## 5. La API

Todo pide sesión salvo lo marcado como público. Todas las respuestas son JSON, también los
errores, que siempre tienen la forma `{"error": "<mensaje>"}` (ver
[apartado 4.12](#412-servererrorspy)). Un cuerpo mal formado responde 400.

### Sesión

| Método | Ruta | Público | Cuerpo | Qué hace |
|---|---|:---:|---|---|
| POST | `/login` | sí | `{username, password}` | Entra. 401 si las credenciales fallan, 403 si la cuenta está desactivada, 429 si está bloqueada |
| GET | `/session` | sí | — | Dice si hay sesión y de quién |
| POST | `/logout` | sí | — | Cierra la sesión |

### Anonimización

| Método | Ruta | Cuerpo | Qué hace |
|---|---|---|---|
| POST | `/anonymize` | `{text, tipos[]}` | Motor de IA, limitado a los tipos que se le pasen |
| POST | `/anonymize-regex` | `{text}` | Solo expresiones regulares |
| POST | `/anonymize-dictionary` | `{text}` | Diccionario del usuario más las globales |

### Chat local del PDF

| Método | Ruta | Cuerpo | Qué hace |
|---|---|---|---|
| POST | `/chat/documents` | `{pages:[{page,text}]}` | Valida e indexa las páginas con texto y devuelve `documentId` |
| POST | `/chat/ask` | `{documentId,question,history[]}` | Devuelve `answer` y `sources` con las páginas recuperadas |
| DELETE | `/chat/documents/<id>` | — | Elimina el índice temporal si pertenece al usuario |

El modelo `embeddinggemma-2:270m` crea vectores para documentos y preguntas, usando los
prefijos de tarea del modelo. `gemma3:1b` redacta la respuesta. Ambos se ejecutan con Ollama
dentro de Docker. Las citas de página se calculan a partir de los metadatos de ChromaDB.

La selección de `gemma3:1b` se basó en una prueba sintética local de diez páginas: las dos
respuestas tardaron 28,3 y 19,2 segundos, frente a 60,8 y 32,9 segundos con `gemma3:4b`;
el pico de memoria observado en Ollama bajó de 4,76 a 2,27 GiB. La indexación no mejoró
(43,3 frente a 39,8 segundos). Son mediciones de ese equipo y documento de prueba, no una
garantía para otros entornos. La [guía específica del chat](./chat-local.md) describe el flujo,
los parámetros y las limitaciones con más detalle.

### Diccionario y listas

| Método | Ruta | Cuerpo | Qué hace |
|---|---|---|---|
| GET | `/get-dictionary` | — | Lo que puedes ver, con `{word, owner, editable}` |
| POST | `/add-to-dictionary` | `{word}` y, si eres admin, `owner` o `global` | Añade una palabra |
| POST | `/remove-from-dictionary` | igual | Borra una palabra |
| GET | `/get-list/<tipo>` | — | `nombres`, `lugares`, `organizaciones` o `fechas` |
| POST | `/add-to-list/<tipo>` | `{word}` | Añade a la lista |
| POST | `/remove-from-list/<tipo>` | `{word}` | Borra de la lista |

### Administración (solo admins)

| Método | Ruta | Cuerpo | Qué hace |
|---|---|---|---|
| GET | `/admin/users` | — | Todos los usuarios, sin hashes |
| POST | `/admin/users` | `{username, password, role}` | Crea uno |
| POST | `/admin/users/<nombre>/role` | `{role}` | Cambia el rol |
| POST | `/admin/users/<nombre>/active` | `{active}` | Activa o desactiva |
| POST | `/admin/users/<nombre>/password` | `{password}` | Pone una contraseña nueva |
| GET | `/admin/stats` | — | Las cifras del periodo |
| GET | `/admin/resources` | — | CPU y memoria de `api`, `web` y `ollama` |

Y `GET /` devuelve "Backend funcionando ✅".

---

## 6. Frontend

### 6.1. `main.js`

Importa los estilos y los módulos, y llama a `iniciarSesion()`. Nada más. Cada módulo se
encarga de engancharse a lo suyo cuando se carga.

### 6.2. `config.js`

`API_BASE = '/api'`, la lista de etiquetas `ANON_TAGS`, los nombres legibles de cada tipo
(`TYPE_LABELS`, los que se ven en el modal de revisión) y los colores de cada método.

`ANON_TAGS` y `TYPE_LABELS` tienen que coincidir con las etiquetas que emite el backend. Hasta
la 4.2.0 no coincidían: el frontend esperaba `TELEFONO` y el backend emite `TEL`, faltaban
`LUGAR`, `ORGANIZACION` y `EDAD`, y `[DNI]` no estaba en `ANON_TAGS`. Si se añade una
etiqueta nueva en el backend, hay que añadirla aquí también.

### 6.3. `state.js`

El estado compartido:

| Propiedad | Qué guarda |
|---|---|
| `pdfDoc`, `pageNum`, `totalPages` | El documento abierto y por dónde vas |
| `originalMap` | Qué texto original hay detrás de cada etiqueta visible |
| `textoOriginalActual` | El texto plano de la página de ahora |
| `palabrasExcluidas` | Las palabras que has restaurado a mano; se vacía al cambiar de página |
| `usuario` | `{username, role}` de quien ha entrado |

Y `modoConfig`, con los métodos activos y los tipos de entidad que procesa la IA.

Lo de `palabrasExcluidas` tiene su lógica: las exclusiones son de la página en la que estás,
no del documento entero. Si decides que en esta página "Carmen" no se tache porque es el
nombre de una calle, no tiene por qué valer esa decisión tres páginas después, donde puede ser
una persona.

### 6.4. `api.js`

Todas las peticiones al backend pasan por aquí. Hay dos funciones:

- `fetchApiStatus()` devuelve `{ok, status, data}` sin lanzar por códigos de error, y manda
  `credentials: 'same-origin'` para que vaya la cookie. La usa quien necesita mirar el código,
  como el login.
- `fetchApi()` devuelve directamente los datos y lanza `ApiError` si la respuesta no es
  correcta, con el mensaje que mandó el servidor en el campo `error`.

Cualquier fallo se convierte en uno de tres errores con nombre:

| Error | Cuándo | Qué se hace |
|---|---|---|
| `SesionCaducada` | El servidor responde 401 | Se avisa al manejador de `auth.js`, que vuelve al login |
| `ErrorConexion` | No se pudo contactar con el servidor | Se avisa al usuario |
| `ApiError` | Cualquier otro error (400, 403, 500…) | Se muestra el motivo que dio el servidor |

`describirError(err)` da el texto para el usuario en los tres casos. Tener errores con nombre
permite distinguir "se te ha caído la sesión" de "no hay red" o de "el servidor ha dicho que
no", que se avisan distinto. Por eso verás `catch` que comprueban `SesionCaducada` y no hacen
nada: el login ya está en pantalla, no hace falta enseñar además un aviso de error.

Hay una excepción, `silent401`, que usa el propio formulario de login: ahí un 401 significa
"contraseña incorrecta" y hay que enseñarlo en el formulario, no echar a nadie a una pantalla
en la que ya está.

### 6.5. `auth.js`

Controla qué se ve, con clases en el `<body>`: `auth-comprobando` mientras se pregunta por la
sesión, `auth-login` para el formulario, y ninguna de las dos cuando ya estás dentro.

Lleva el formulario, el botón de ver/ocultar la contraseña (con sus atributos ARIA), los
mensajes de error, el chip con tu nombre y la etiqueta "admin" si lo eres, y el botón de salir.

Cuando se cierra la sesión, `limpiarDatosLocales()` reinicia el visor, cierra todos los
modales, vacía la lista del diccionario y limpia el panel de administración. La razón es
práctica: en un puesto compartido, el siguiente que entre no debería encontrarse el documento
del anterior en pantalla ni su lista de palabras.

### 6.6. `pdf.js`

Abre el archivo, saca el texto con `getTextContent()` y lo vuelca en `#capa-texto`. La firma
electrónica no se quita aquí: la quita el backend del texto en cada anonimización
(`remove_firma()`). Hasta la 4.2.0, al abrir un PDF se llamaba a `/redact-firma`, una ruta que
nunca existió. También lleva
los botones de pasar página de los dos paneles y exporta `reiniciarVisor()`.

El canvas `#lienzo-pdf` sigue oculto. El texto se muestra en un div encima, que es lo que
permite seleccionarlo, buscar en él y hacerle clic derecho.

Para el chat, al abrir un PDF también se extrae el texto de todas sus páginas y se envía a
`/chat/documents`. El campo de consulta permanece deshabilitado hasta que la API devuelve un
identificador de índice. Un contador de generación invalida la extracción anterior cuando se
abre otro PDF o se reinicia el visor, evitando asociar un índice al documento equivocado.

### 6.7. `anonymize/align.js` y `anonymize/merge.js`

El backend devuelve texto, no posiciones. Para pintar el resultado hay que averiguar qué
palabras del original sustituye cada etiqueta, y eso es lo que hace `align.js`. No toca el DOM,
así que se prueba con Node (ver [apartado 12](#12-tests)).

Comparar palabra por palabra **por posición** no funciona, porque el backend cambia el número
de palabras: una etiqueta sustituye a varias, colapsa espacios, fusiona etiquetas repetidas y
elimina la firma. Hasta la 4.2.0 se hacía así, y a partir de la primera diferencia las
etiquetas caían sobre palabras equivocadas.

`etiquetarPalabras()` busca **anclas**: palabras normales del texto anonimizado que también
están en el original. Lo que queda entre dos anclas es un hueco:

- si en el hueco del anonimizado hay etiquetas, las palabras originales se reparten entre ellas
  (las que sobran van a la primera: "Juan Pérez García" es un solo `[NOMBRE]`);
- si el hueco del original no tiene nada enfrente, el backend lo eliminó y no se muestra;
- en cualquier otro caso, las palabras se quedan como están.

Para no anclar palabras comunes ("de", "la") en el sitio equivocado, un ancla se confirma con
la palabra siguiente, salvo que esté muy cerca (5 palabras como mucho). Las etiquetas con
puntuación pegada, como `[NOMBRE],`, se reconocen igual.

`combinarMetodos()` junta los métodos activos con la prioridad **IA > RegEx > Diccionario**, y
`agruparFragmentos()` convierte el resultado en una lista de fragmentos: texto normal o
entidades, donde una entidad de varias palabras es un solo fragmento.

`merge.js` es la parte que sí toca el DOM. `pintarFragmentos()` genera los spans con su
`data-idx`, escapando el texto con `escapeHtml()`, y respeta las entidades que hayas excluido.
`quitarAnonimizacion(span)` devuelve el texto original y además lo apunta en
`palabrasExcluidas`, para que no vuelva a tacharse en esta página.

### 6.8. `anonymize/run.js` y `anonymize/review.js`

Son los dos modos de anonimizar:

`run.js` tiene `updateText()`, que anonimiza y ya está, sin preguntar nada. Se usa cuando
cambias de página, cuando tocas los ajustes (con 400 ms de espera para no lanzar una petición
por cada clic) y después de añadir o quitar algo del diccionario. También tiene lo que comparten
los dos modos: leer la página actual y llamar a los métodos activos.

Si el backend responde con error, el panel derecho muestra "No se pudo anonimizar" y el
motivo. **Nunca se muestra el texto original como si estuviera anonimizado**, que es lo que
pasaba hasta la 4.2.0.

`review.js` es lo que hace el botón **Anonimizar**: calcula las entidades con `align.js` y va
preguntando una por una con tres opciones (*Anonimizar*, *Dejar como está*, *Cancelar*). Cada
pregunta es una entidad completa, sea "Juan Pérez" o una dirección entera, y no palabra a
palabra. Si dices que no a una entidad, se restaura en todos los métodos a la vez y queda
excluida, y si el mismo texto vuelve a salir en la página no se pregunta otra vez. *Cancelar*
corta las preguntas que queden, pero conserva lo que ya hubieras decidido.

### 6.9. `ui/admin.js`

El panel de administración. Cosas a tener en cuenta si hay que tocarlo:

- Las pestañas se declaran en el HTML con un atributo `data-panel` que dice qué panel abren.
  En el JS hay un mapa, `CARGAR_PANEL`, que asocia cada panel con su función de carga, y esa
  función se ejecuta **cada vez que se muestra** la pestaña, para que las cifras no se queden
  viejas. Añadir una sección nueva es añadir su HTML y su línea en ese mapa.
- `enviarAccion()` desactiva el control mientras espera la respuesta, así un doble clic no
  manda dos peticiones. Si el servidor dice que no, muestra el error y vuelve a cargar la
  tabla, porque si no el desplegable se quedaría enseñando un rol que en realidad no se ha
  guardado.
- Toda la tabla se construye con `createElement` y `textContent`. Los nombres los escribe
  gente y podrían llevar HTML dentro.
- `MIN_CLAVE` y `ROLES` están **copiados** de `server/config.py`, solo para poder avisar antes
  de enviar. El servidor valida igual. Si los cambias allí, hay que cambiarlos aquí a mano;
  está indicado en un comentario.
- `actualizarVisibilidadAdmin()` también arranca o para el monitor de recursos, y
  `limpiarAdmin()` lo para al cerrar sesión.

### 6.10. `ui/adminStats.js`

Pinta la fila de tarjetas con lo que devuelve `/admin/stats`. Las tarjetas están declaradas en
una lista, `TARJETAS_USUARIOS`, con una línea por cifra; añadir una es añadir esa línea y su
clave en `server/stats.py`.

Si un dato no viene, se muestra "—" en lugar de 0, porque un cero parece una cifra real y
haría pensar que no hay administradores activos cuando lo que pasa es que el dato no ha
llegado.

### 6.11. El resto de la interfaz

| Módulo | De qué se encarga |
|---|---|
| `modals.js` | Modal del diccionario (con las etiquetas de dueño y el candado) y modal de ajustes |
| `chatbot.js` | Prepara el índice temporal del PDF y gestiona el chat, sus respuestas y citas |
| `settings.js` | Las casillas de los métodos, los chips de tipos de IA y la leyenda de colores |
| `contextMenu.js` | El menú del clic derecho: quitar anonimización y añadir al diccionario |
| `theme.js` | Modo oscuro, que se recuerda |
| `toast.js` | Los avisos que salen abajo a la derecha |
| `search.js` | Buscar y resaltar sin romper las etiquetas ya puestas |
| `export.js` | Guardar en PDF (con jsPDF), TXT y JSON, e imprimir (con el texto escapado) |

De `search.js` merece la pena un apunte: al resaltar recorre los nodos de texto con un
`TreeWalker` que **rechaza** los que estén dentro de una etiqueta anonimizada. Si no lo
hiciera, buscar "NOMBRE" rompería los spans y se perdería el `data-idx`, que es lo que permite
restaurar la palabra después.

`chatbot.js` mantiene el identificador del índice y hasta seis mensajes de conversación.
Deshabilita el envío durante la indexación y mientras espera una respuesta; al cambiar de PDF
invalida las operaciones antiguas y solicita borrar el índice que ya no se usa.

### 6.12. `ui/resourceMonitor.js`

Consulta `/admin/resources` y pinta una fila por contenedor con dos barras, CPU y RAM.

- **Ritmo:** cada segundo, que es el ritmo al que Prometheus recoge datos; consultar más a
  menudo devolvería lo mismo. Usa `setTimeout` encadenado, así que nunca hay dos consultas a
  la vez.
- **Pestaña en segundo plano:** no consulta, y al volver actualiza al momento.
- **Respuestas que llegan tarde:** cada arranque o parada cambia un contador de generación, y
  la respuesta de una sesión anterior se descarta en vez de pintarse.
- **Errores:** un 403 (al admin le han quitado el rol) para el monitor. Cada motivo de
  `available: false` muestra su aviso, las cifras pasan a "—" y se quita la marca "parado".
- **Las filas** se crean con `createElement` y se reutilizan de una consulta a otra, para que
  las barras se animen.
- **Hueco reservado:** un `ResizeObserver` guarda la altura real del indicador en
  `--hueco-monitor`, y el CSS se la resta al visor para que nunca tape sus botones.

La fila de Ollama permite ver el coste del modelo generativo, que se ejecuta en su propio
contenedor pero comparte la memoria disponible en la máquina.

---

## 7. Estilos

`style.css`, 1602 líneas, organizado por secciones y con estas variables:

| Variable | Valor | Para qué |
|---|---|---|
| `--verde-ja` | `#087021` | El verde corporativo |
| `--verde-ja-oscuro` | `#065718` | Hover y énfasis |
| `--verde-ja-claro` | `#e8f5eb` | Fondos suaves |
| `--gris-claro` | `#f5f0e8` | Fondo general |
| `--gris-texto` | `#4a5568` | Texto secundario |
| `--borde` | `#d8e0d9` | Bordes |
| `--radio` | `6px` | Esquinas |

Los colores de las etiquetas (`.tag-ia` negro, `.tag-regex` gris, `.tag-diccionario` dorado)
están definidos **solo en el CSS**; el JavaScript se limita a poner las clases. Así se pueden
cambiar sin abrir un solo archivo `.js`.

Lo añadido en la V4: la pantalla de login (`.tarjeta-login` y las clases `auth-*` del body),
el chip de usuario de la cabecera, el modal de administración con sus pestañas, la tabla de
usuarios, las tarjetas de estadísticas y el monitor de recursos.

Algunos detalles que conviene conocer:

- `[hidden] { display: none !important; }` va al principio para que el atributo `hidden`
  funcione siempre. Sin ella, la clase `.boton` (con `display: inline-flex`) dejaba ver el
  botón de Administración a todo el mundo.
- La etiqueta de cada tarjeta de estadísticas reserva siempre el alto de dos líneas, para que
  las cifras queden alineadas aunque unas etiquetas sean más largas que otras.
- El monitor es transparente solo en el fondo (`rgba(..., 0.72)` con `backdrop-filter`), no
  con `opacity`, que también aclararía el texto. Lleva `pointer-events: none` para no
  bloquear clics y `z-index: 900`, por debajo de los modales.

El modo oscuro es la clase `.oscuro` en el `<body>`; se refleja también en `data-theme` del
`<html>` y se guarda.

---

## 8. `index.html`

404 líneas. Lo que hay dentro:

| Bloque | Qué es |
|---|---|
| `#formulario-login` | La pantalla de entrada |
| `#modal-revision` | El que pregunta entidad por entidad |
| `#modal-diccionario` | La lista de palabras |
| `#modal-ajustes` | Métodos activos y chips de tipos |
| `#modal-admin` | El panel de administración |
| `#monitor-recursos` | El monitor de la esquina, oculto salvo para admins |
| `header.encabezado-sitio` | Logo, botones, chip de usuario y botón de salir |
| `main.contenido` | Panel del PDF a la izquierda y resultado a la derecha |

Dentro del modal de administración están `#panel-admin-usuarios` (con la tabla
`#tabla-usuarios`, el formulario de alta y el de restablecer contraseña),
`#panel-admin-estadisticas` (con `#tarjetas-estadisticas`) y `#panel-admin-palabras`, que está
reservado y vacío.

El monitor no lleva `aria-live`: se actualiza cada segundo y un lector de pantalla lo estaría
leyendo sin parar.

De fuera se cargan solo dos cosas: la tipografía Source Sans 3 de Google Fonts y jsPDF 2.5.1
desde cdnjs.

---

## 9. Los archivos de datos

Todos van a parar a `DATA_DIR`, que por defecto es la raíz del proyecto y se puede cambiar con
`ANON_DATA_DIR`.

| Archivo | Qué contiene | ¿Va a git? |
|---|---|:---:|
| `users.json` | Usuarios, roles y hashes de contraseña | No |
| `secret.key` | La clave con la que se firman las cookies | No |
| `audit.jsonl` | El registro de eventos | No |
| `dictionary.json` | El diccionario, con dueño por palabra | No |
| `nombres.json` | Nombres que hay que tachar siempre | No |
| `lugares.json` | Lugares que hay que tachar siempre | No |
| `organizaciones.json` | Organizaciones que hay que tachar siempre | No |
| `fechas.json` | Fechas precalculadas en varios formatos y los años de 1900 a 2029 | No |

Ninguno está en el repositorio. Los tres primeros no deben subirse nunca: `users.json` tiene
los hashes, `secret.key` permite falsificar sesiones y `audit.jsonl` lleva nombres de usuario
e IPs. Si falta alguna de las listas, se trata como vacía.

Sobre el diccionario, un aviso: meter palabras muy cortas o muy comunes da problemas, porque
el patrón se aplica en todos los contextos. Añadir "Sol" tacha también "Sol" dentro de
cualquier frase donde aparezca.

---

## 10. Docker y monitorización

`compose.yaml` levanta cinco servicios permanentes y una tarea de inicialización de modelos.
La instalación paso a paso está en el
[README](../README.md#instalación); aquí van los detalles de cómo está montado.

**`api`** usa `python:3.12-slim`. Publica el 5000 en `BIND_HOST` (por defecto `127.0.0.1`).
Tiene un *healthcheck* contra `/session` con `start_period` de 180 segundos, porque los
modelos tardan en cargar y si no el contenedor se daría por muerto antes de terminar de
arrancar. La caché de Hugging Face va en un volumen con nombre, para no volver a descargar el
modelo en cada reconstrucción.

**`web`** usa `node:24-alpine` y espera a que `api` esté sano antes de arrancar. Monta `src/`,
`index.html` y la configuración de Vite desde el proyecto. En Docker Desktop para Windows,
Vite no siempre detecta los cambios en esos archivos: si un cambio no aparece, hay que hacer
`docker compose restart web`.

**`ollama`** ejecuta los modelos localmente y no publica puertos. Los pesos se guardan en el
volumen `ollama_models`. `ollama-models` espera a que la API de Ollama esté sana, descarga los
tags configurados en el `.env` y termina; la API Flask espera a que esa tarea finalice. Esto
mantiene los pesos fuera de la imagen de la aplicación. `OLLAMA_MAX_LOADED_MODELS=1` y
`OLLAMA_NUM_PARALLEL=1` limitan los modelos cargados y las peticiones simultáneas; al alternar
entre embeddings y generación, el cambio de modelo puede añadir latencia.

**`cadvisor`** (v0.61.0) mide los contenedores leyendo los cgroups de la máquina virtual de
Docker. Hace falta la 0.61 o superior: las anteriores no ven los contenedores con el almacén
containerd que usa Docker Desktop. Sus opciones:

- `--housekeeping_interval=1s` y `--allow_dynamic_housekeeping=false`: mide cada segundo,
  a ritmo fijo, aunque el contenedor esté en reposo.
- `--enable_metrics=cpu,memory`: solo lo que se usa.
- `--store_container_labels=false` y una lista blanca con las tres etiquetas de Compose que
  hacen falta. Las demás sobran, y alguna incluía la ruta de la carpeta del proyecto.
- Todos sus volúmenes son de solo lectura.

**`prometheus`** (v3.5.0, versión LTS) guarda las métricas 7 días en el volumen
`prometheus_data`. Su configuración está en `monitoring/prometheus.yml`:

- Recoge de `cadvisor:8080` cada segundo, con `scrape_timeout: 1s` (Prometheus no admite un
  tiempo de espera mayor que el intervalo).
- Solo guarda las 7 métricas que usa el backend y descarta los contenedores que no son de
  servicio (`oneoff` distinto de `False`). En total son unas 25 series, unos 20-30 MB de disco
  en 7 días.

Ninguno de los dos publica puertos: no tienen login. Si alguna vez hace falta abrirlos para
depurar, que sea solo en `127.0.0.1`.

**Consumo medido:** cAdvisor un 1,8 % de CPU y 34 MB de RAM, Prometheus un 0,3 % y 24 MB.
Cada admin con la aplicación abierta provoca 6 consultas por segundo a Prometheus.

**Retraso:** las cifras van 1-5 s por detrás de la realidad. La CPU oscila algo (entre 1,5 y
2,0 núcleos con una carga constante de 2), porque las muestras de cAdvisor no llegan
exactamente cada segundo. Si molesta, subir `CPU_RATE_WINDOW` a `"10s"` la estabiliza a cambio
de reaccionar algo más lento. Bajar de 1 s no compensa: cAdvisor gasta bastante más y no se
nota en pantalla.

**Al cambiar la configuración de cAdvisor:** `docker compose restart` no aplica los cambios de
`compose.yaml`. Hay que recrear el contenedor con `docker compose up -d cadvisor`.

---

## 11. Variables de entorno

| Variable | Por defecto | Para qué |
|---|---|---|
| `ANON_DATA_DIR` | raíz del proyecto | Dónde se guardan los datos |
| `ANON_SECRET_KEY` | — | Clave de firma; si no está, se usa `secret.key` |
| `ANON_SESSION_HOURS` | `8` | Duración de la sesión |
| `ANON_OLLAMA_URL` | `http://127.0.0.1:11434` | Dirección HTTP de Ollama; Compose usa `http://ollama:11434` |
| `ANON_CHAT_MODEL` | `gemma3:1b` | Tag del modelo generativo Ollama |
| `ANON_EMBEDDING_MODEL` | `embeddinggemma-2:270m` | Tag de embeddings Ollama |
| `ANON_CHAT_MAX_DISTANCE` | `0.65` | Distancia coseno máxima inicial de recuperación |
| `ANON_ALLOWED_ORIGINS` | localhost 5173/4173/5000 | Orígenes aceptados al escribir, separados por comas |
| `ANON_PROMETHEUS_URL` | — | Dirección de Prometheus; vacía desactiva el monitor |
| `ANON_COMPOSE_PROJECT` | — | Proyecto de Compose que se vigila; vacío, cualquiera |
| `FLASK_DEBUG` | `0` | Con `1` enciende el depurador. Nunca en producción |
| `FLASK_HOST` | `127.0.0.1` | En qué interfaz escucha Flask |
| `API_PROXY_TARGET` | `http://127.0.0.1:5000` | A dónde manda Vite las peticiones `/api` |
| `HUGGING_FACE_API_KEY` | — | Token opcional de Hugging Face (llega como `HF_TOKEN`) |
| `BIND_HOST` | `127.0.0.1` | Interfaz en la que Docker publica la web y la API |

`HUGGING_FACE_API_KEY`, `BIND_HOST`, `ANON_ALLOWED_ORIGINS` y las tres variables de modelos
del chat se leen del `.env` (ver `.env.example`); el resto las fija `compose.yaml`.

---

## 12. Tests

```bash
python -m pytest    # backend
npm test            # alineación del frontend (node:test, sin dependencias)
```

91 tests de Python: 84 en `tests/test_backend.py` y 7 en `tests/test_chat.py`. Por áreas:

| Área | Qué comprueba |
|---|---|
| La guardia | Que todas las rutas piden sesión, incluidas las que no existen (sin sesión dan 401, con sesión dan 404 en JSON) |
| Login | Correcto, incorrecto, que da igual mayúsculas en el usuario, el bloqueo a los 5 fallos y el logout |
| Cuentas desactivadas | Qué mensaje recibe cada caso y que desactivar cierra la sesión en el acto |
| Cookies y cabeceras | `HttpOnly`, `SameSite`, rechazo de un origen ajeno, `no-store` |
| Usuarios | Que se guarda el hash y no la contraseña, las validaciones y los permisos del `secret.key` |
| El script | `manage_users.py` de principio a fin |
| Dueños de palabras | Que cada uno gestiona las suyas, que el admin las ve todas y que el formato antiguo sigue valiendo |
| Auditoría | Que registra sin datos personales, que solo añade líneas y que aguanta una línea rota |
| Panel | 403 para quien no es admin, alta y gestión, no quitarse permisos, que siempre quede un admin |
| Estadísticas | El resumen y que las altas nuevas respeten el periodo |
| Monitor | Porcentajes con y sin límites, contenedor parado, CPU aún sin datos, los tres motivos de "sin datos", los filtros de cada consulta y la ruta (401, 403 sin consultar a Prometheus, 200) |
| Chat | Autenticación, validación de páginas e historial, aislamiento por usuario, auditoría sin texto, abstención y citas |
| Errores | Que los errores son JSON y no se cachean, que un error interno no enseña detalles, los campos extra de `ApiError` y los 400 por cuerpo o `tipos` inválidos |
| Diccionario | Que solo censura palabras completas |

La fixture `env` monta una carpeta temporal y reemplaza `server.models` por un doble, así que
los tests no cargan los modelos ni tocan los datos reales. Los del monitor sustituyen
`resources.query()` por respuestas fijas, así que tampoco necesitan Docker.

Los 13 tests de `tests/frontend/align.test.js` prueban `align.js` con casos reales que antes
fallaban: entidades de varias palabras, espacios múltiples, firma eliminada, etiquetas con
puntuación pegada, palabras comunes y la prioridad entre métodos. Usan el `node:test` que trae
Node, así que no añaden dependencias.

`test_clave_secreta_se_crea_una_vez_con_permisos_restringidos` falla en Windows: comprueba
permisos de archivo de Linux, que Windows no aplica. En Linux y en Docker pasa.

---

## 13. Seguridad: qué protege qué

| Qué hay | Dónde | Qué evita |
|---|---|---|
| Guardia de denegar por defecto | `auth.init_auth` | Que una ruta nueva se quede abierta por un olvido |
| Revalidar la sesión en cada petición | `auth._session_user` | Que un usuario desactivado siga trabajando con la cookie que ya tenía |
| Bloqueo a los 5 fallos | `auth.seconds_locked` | Que se puedan probar contraseñas a lo bruto |
| Hash ficticio y mensaje genérico | `users.check_credentials` | Que se puedan averiguar los nombres de usuario, por tiempo o por mensaje |
| Comprobación de rol en `/admin/*` | `routes_admin._solo_admin` | Que ocultar el botón se confunda con proteger la ruta |
| Comprobación del `Origin` | `auth._guard` | Que otra web haga peticiones aprovechando tu cookie |
| Cookie `HttpOnly` y `SameSite=Lax` | `auth.init_auth` | Que se pueda robar la sesión desde JavaScript |
| `Cache-Control: no-store` | `auth._no_store` | Que queden respuestas con datos en la caché del navegador |
| `textContent` en vez de `innerHTML` | `ui/admin.js`, `ui/modals.js`, `ui/resourceMonitor.js` | XSS a través de nombres y palabras escritos por otros |
| `escapeHtml()` en el resultado y al imprimir | `anonymize/merge.js`, `export.js` | XSS a través del contenido del propio PDF |
| Escritura atómica | `storage.atomic_write_json` | Quedarse con un `users.json` partido por la mitad |
| Auditoría sin datos personales | `audit.log_event` | Que el registro acabe siendo la fuga que querías evitar |
| Índice temporal por usuario | `chat._get_document`, `chat._expire_documents` | Evitar accesos cruzados y limitar la conservación del índice; la purga TTL es perezosa |
| Depurador apagado | `backend.py` | Ejecución de código desde la página de error de Werkzeug |
| Errores genéricos al cliente | `errors.register_error_handlers` | Enseñar rutas, versiones y trazas a quien provoque un fallo |
| cAdvisor y Prometheus sin puertos | `compose.yaml` | Que cualquiera de la red lea las métricas de herramientas sin login |
| Sin socket de Docker en `api` | `compose.yaml` | Que un fallo en la web dé control sobre la máquina |

### Lo que falta para producción

- **HTTPS.** `SESSION_COOKIE_SECURE` está en `False` porque hoy se usa en local por HTTP. El
  día que haya HTTPS hay que ponerlo en `True`.
- **Un servidor de verdad.** `app.run()` es el de desarrollo de Flask. En producción tocaría
  Gunicorn o similar.
- **Build del frontend.** El contenedor `web` ejecuta `npm run dev`. Habría que servir el
  resultado de `npm run build` desde un servidor estático.
- **Base de datos.** `users.json` y las listas son archivos. Con varias instancias del backend
  o con mucha gente a la vez, convendría pasar a una base de datos.

---

## 14. Entidades que se anonimizan

| Etiqueta | Qué cubre |
|---|---|
| `[NOMBRE]` | Nombres de personas |
| `[LUGAR]` | Lugares, códigos postales y ciudades |
| `[ORGANIZACION]` | Empresas, entidades y organismos |
| `[FECHA]` | Fechas en cualquier formato |
| `[PROFESION]` | Profesiones y ocupaciones |
| `[EDAD]` | Edades en años |
| `[EMAIL]` | Correos y URLs |
| `[TEL]` | Teléfonos |
| `[DNI]` | DNI y NIE |
| `[DIRECCION]` | Direcciones postales |
| `[CENSURADO]` | Palabras del diccionario |

---

## 15. Limitaciones pendientes

### El chat necesita texto extraíble y puede equivocarse

El visor no incluye OCR: un PDF escaneado sin capa de texto no se puede indexar. Las respuestas
se generan con los fragmentos recuperados y pueden ser incorrectas o incompletas; hay que
comprobar las páginas citadas. La recuperación usa un umbral de distancia inicial configurable
(`ANON_CHAT_MAX_DISTANCE`) que aún debe calibrarse con documentos reales. El consumo combinado
de Ollama y los modelos de anonimización tampoco se ha medido todavía; 8 GB de RAM pueden ser
insuficientes.

### La firma se sigue viendo en el panel izquierdo

El panel izquierdo muestra el texto tal como sale del PDF, con la firma electrónica. Del panel
derecho sí desaparece, porque `remove_firma()` se ejecuta en el servidor dentro de los dos
motores. Hasta la 4.2.0 el frontend llamaba a `/redact-firma` para quitarla también del PDF,
pero esa ruta no existió nunca (tampoco en la V3), así que en la 4.2.1 se quitó la llamada.

### Firma eliminada justo después de una etiqueta

Si el backend elimina un trozo de firma que va justo detrás de una etiqueta, `align.js` no
puede saber dónde acaba la entidad y mete ese trozo dentro de ella. En pantalla no se ve,
porque queda tapado por la etiqueta, pero al restaurarla con un clic aparece junto al texto
original. Hay un test que lo documenta (`LIMITACIÓN CONOCIDA` en `align.test.js`).

### La pestaña de palabras globales está vacía

`#panel-admin-palabras` existe en el HTML, pero la sección no tiene nada dentro. Mientras no
se haga, la única forma de crear una palabra global es llamar a la API con `"global": true` o
editar el JSON a mano, como se cuenta en el
[apartado 2.3](#23-las-palabras-del-diccionario-tienen-propietario).

### El modelo solo lee las primeras 400 palabras

El Transformer tiene una ventana de 512 tokens, que son unas 350-400 palabras. Cuando una
página tiene más texto, **el modelo ignora el resto y no avisa de nada**: los datos personales
de esa parte simplemente no se detectan, y desde fuera parece que la página estaba limpia.

Es la limitación más seria que queda.

### El modelo falla en documentos administrativos

Está entrenado con español general, así que en textos jurídicos y administrativos se le
escapan cosas y marca otras que no tocan. Solo se aplican las detecciones por encima del 80 %
de certeza, y `PALABRAS_EXCLUIDAS` quita buena parte del ruido típico, pero esa lista es fija
y hay que ir ampliándola conforme aparecen casos.

### Constantes duplicadas entre el cliente y el servidor

`MIN_CLAVE` y `ROLES` están copiados en `src/ui/admin.js` desde `server/config.py`, para poder
avisar antes de mandar la petición. El servidor valida igualmente, así que no es un agujero,
pero si cambian en el backend y no aquí, el aviso del navegador dirá una cosa y el servidor
otra.

### El bloqueo de login se pierde al reiniciar

El contador de intentos fallidos está en la memoria del proceso. Si reinicias el backend, se
borra, y si algún día hay varias instancias, cada una llevaría su propia cuenta (con cinco
procesos serían 25 intentos en vez de 5). Para un despliegue con varios procesos habría que
moverlo a algo compartido.

---

## 16. Tamaño de los archivos

Contando todas las líneas de cada archivo, en la 4.2.1.

### Backend

| Archivo | Líneas |
|---|---:|
| `backend.py` | 52 |
| `manage_users.py` | 109 |
| `server/anonymizers.py` | 204 |
| `server/audit.py` | 79 |
| `server/auth.py` | 233 |
| `server/config.py` | 98 |
| `server/errors.py` | 83 |
| `server/models.py` | 22 |
| `server/patterns.py` | 78 |
| `server/resources.py` | 169 |
| `server/routes_admin.py` | 129 |
| `server/routes_anonymize.py` | 81 |
| `server/routes_lists.py` | 128 |
| `server/stats.py` | 50 |
| `server/storage.py` | 50 |
| `server/users.py` | 166 |
| `server/wordlists.py` | 112 |
| **Total** | **1 843** |

### Frontend

| Archivo | Líneas |
|---|---:|
| `src/main.js` | 20 |
| `src/api.js` | 80 |
| `src/auth.js` | 150 |
| `src/config.js` | 34 |
| `src/dom.js` | 8 |
| `src/export.js` | 89 |
| `src/pdf.js` | 83 |
| `src/search.js` | 73 |
| `src/state.js` | 25 |
| `src/utils.js` | 7 |
| `src/anonymize/align.js` | 148 |
| `src/anonymize/merge.js` | 80 |
| `src/anonymize/review.js` | 74 |
| `src/anonymize/run.js` | 73 |
| `src/ui/admin.js` | 276 |
| `src/ui/adminStats.js` | 74 |
| `src/ui/contextMenu.js` | 93 |
| `src/ui/modals.js` | 110 |
| `src/ui/resourceMonitor.js` | 191 |
| `src/ui/settings.js` | 62 |
| `src/ui/theme.js` | 41 |
| `src/ui/toast.js` | 16 |
| **Total JavaScript** | **1 807** |
| `src/style.css` | 1 602 |
| `index.html` | 404 |

### Comparación con la V3

| | V3 (3.0.0) | V4 (4.2.1) |
|---|---:|---:|
| `backend.py` | 608 | 52, más 1 682 repartidas en `server/` |
| `main.js` | 847 | 20, más 1 787 repartidas en módulos |
| `style.css` | 993 | 1 602 |
| `index.html` | 282 | 404 |
| Tests | 0 | 1 010 |
