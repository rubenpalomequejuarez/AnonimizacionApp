# Registro de cambios

Aquí se apuntan los cambios importantes de cada versión, de la más reciente a la más antigua.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y la numeración
sigue [Versionado Semántico](https://semver.org/lang/es/): el primer número cambia cuando hay
cambios incompatibles, el segundo con funcionalidades nuevas y el tercero con correcciones.

## [Sin publicar](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v5.0.0...HEAD)

Nada todavía.

## [5.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v4.4.0...v5.0.0) - 2026-12-22

Versión final del proyecto. El cambio de número marca el cierre: no hay cambios incompatibles
con la 4.4.0.

### Cambiado

- El chat de ayuda redacta las respuestas con **Gemma 3 1B** (`gemma3:1b`), el modelo que ya usó
  el prototipo de la 4.3.0, en lugar de Llama 3.2 1B. Lo sigue sirviendo llama.cpp, y el modelo
  de embeddings no cambia.

### Al actualizar

- Si tienes un `.env` con `ANON_CHAT_MODEL=llama-3.2-1b-instruct`, cámbialo por `gemma3:1b`.
- Ejecuta `docker compose up -d`: la primera vez descarga el modelo nuevo.
- No hace falta volver a crear el índice del chat.

## [4.4.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v4.2.1...v4.4.0) - 2026-12-21

Chat de ayuda con modelos locales y correcciones en la exportación.

El prototipo de la 4.3.0 quedó en la rama `feat/chatbot-ai`, sin integrar en `main`: **esta versión
no incluye el chat sobre el PDF abierto**.

### Añadido

- Botón **Guía IA**: un chat que responde dudas sobre el uso de la aplicación a partir de la
  guía de usuario y las preguntas frecuentes de `docs/ayuda/`. No lee el PDF abierto.
- Dos servicios nuevos en Docker Compose, `llm-chat` (Llama 3.2 1B Instruct) y
  `llm-embeddings` (EmbeddingGemma 300M), servidos con llama.cpp. No publican puertos. La
  primera vez descargan unos 1,1 GB. Sin Docker se puede usar LM Studio.
- Comando `python -m server.rag_index` para crear el índice de la documentación. **Hay que
  ejecutarlo una vez después de instalar**: `rag_index.json` no está en el repositorio.
- Rutas `GET /chat/status` y `POST /chat/message`, que piden sesión como el resto.
- Variables `ANON_CHAT_*`, `ANON_EMBEDDING_*`, `ANON_LLM_TIMEOUT` y `ANON_RAG_*`.
- Tests del chat y de la exportación.

### Seguridad

- El chat solo admite servidores de modelos locales, y la auditoría no guarda el texto de las
  preguntas ni de las respuestas.
- El JSON exportado ya no contiene los datos originales, que permitían deshacer la
  anonimización. Desaparecen `reemplazo` y `palabras_excluidas_manualmente`; en su lugar,
  `texto` contiene la etiqueta y `total_excluidas_manualmente`, solo el número. **Si algún
  programa lee esos dos campos, hay que adaptarlo.** Los JSON exportados con versiones
  anteriores sí llevan los datos originales: trátalos como documentos sin anonimizar.

### Corregido

- El PDF exportado perdía el texto que no cabía en la primera hoja (unas 44 líneas). Ahora
  ocupa todas las hojas necesarias.

## [4.3.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v4.2.1...v4.3.0) - 2026-12-15

Prototipo de chat sobre PDF. Sirvió como base para entender los fundamentos de la integración
de IA (embeddings, búsqueda por similitud, modelos locales) antes de adaptarlos a lo que
realmente se pedía. Versión inicial, antecesora de la 4.4.0.

### Añadido

- Chat que responde preguntas sobre el PDF cargado por el usuario, con consulta local sobre
  su contenido.
- Integración con Ollama en local y con Gemma 3 1B por defecto.
- Chat integrado en el visor de PDF.

## [4.2.1](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v4.2.0...v4.2.1) - 2026-12-03

Correcciones en la anonimización y en la gestión de errores. No añade funcionalidades.

### Cambiado

- Los errores del backend se gestionan en un único sitio (`server/errors.py`) y el frontend
  muestra el motivo real del error.
- `.gitignore` cubre todos los archivos de datos locales (`nombres.json`, `lugares.json`,
  etc.), los entornos virtuales y los temporales.

### Eliminado

- Restos de la plantilla de Vite (`public/` e imágenes de `assets/`) y el montaje de
  `./public` en `compose.yaml`.

### Corregido

- Las etiquetas del texto anonimizado se alinean con el original por anclas, no por posición.
  Antes se desplazaban tras la primera diferencia y algunas palabras se mostraban sin
  anonimizar.
- El diccionario censura solo palabras completas: "Ana" ya no censura parte de "Mariana".
- Las peticiones mal formadas responden 400 en lugar de 500, y los errores internos no se
  muestran al usuario.
- Las etiquetas TEL, LUGAR, ORGANIZACION, EDAD y DNI se muestran bien en la revisión y en el
  menú contextual.
- Al abrir un PDF ya no se llama a `/redact-firma`, una ruta que no existía.

### Seguridad

- Al imprimir, el texto del documento se escapa: un PDF con HTML dentro ya no puede ejecutar
  código en la ventana de impresión.

## [4.2.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v4.1.0...v4.2.0) - 2026-12-01

Monitor de recursos para administradores y modelos de IA actualizados.

### Añadido

- Monitor de CPU y memoria en la esquina inferior izquierda, visible solo para
  administradores. Muestra el backend y la web, se actualiza cada segundo y la barra se pone
  ámbar al 70 % y roja al 90 %.
- Dos servicios nuevos en Docker Compose: **cAdvisor**, que mide los contenedores, y
  **Prometheus**, que guarda las métricas durante 7 días. Ninguno de los dos publica puertos:
  solo los consulta el backend.
- Ruta `GET /admin/resources`, protegida igual que el resto del panel de administración.
- Variable `BIND_HOST` para abrir la aplicación a la red local. Por defecto sigue escuchando
  solo en `127.0.0.1`.
- Plantilla `.env.example` con las variables que se pueden ajustar.
- 17 tests del monitor, que simulan Prometheus y no necesitan Docker.

### Cambiado

- PyTorch pasa de la 2.7.1 a la 2.15.0, y Transformers de la 4.57.3 a la 5.23.0.
- spaCy y su modelo `es_core_news_lg` se instalan ahora con `requirements.txt`. Antes el
  código los usaba si estaban, pero la imagen de Docker no los traía, así que ese refuerzo de
  la IA no llegaba a funcionar.
- `ANON_ALLOWED_ORIGINS` se configura desde el `.env`, junto a `BIND_HOST`, para poder
  abrir la aplicación a la red sin tocar `compose.yaml`.

### Corregido

- Las cifras de las tarjetas de estadísticas se desalineaban cuando una etiqueta ocupaba dos
  líneas.

## [4.1.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v4.0.0...v4.1.0) - 2026-11-16

Panel de administración.

### Añadido

- Botón **Administración** en la cabecera, solo para administradores, que abre un panel con
  pestañas.
- Pestaña **Usuarios**: lista de cuentas, alta de usuarios, cambio de rol, activar y
  desactivar cuentas y restablecer contraseñas.
- Pestaña **Estadísticas**: cuentas totales, activas y desactivadas, administradores activos
  y altas de los últimos 30 días.
- Rutas `/admin/users` y `/admin/stats`. Cualquier ruta bajo `/admin` responde 403 a quien
  no sea administrador y lo deja apuntado en la auditoría.
- Aviso de cuenta desactivada. Solo aparece si la contraseña es correcta, para no revelar qué
  usuarios existen.
- Eventos de auditoría `admin_user_create`, `admin_user_role`, `admin_user_active`,
  `admin_user_password` y `login_disabled`.
- 17 tests nuevos del panel y de las estadísticas.

### Cambiado

- Siempre tiene que quedar al menos un administrador activo, también al usar
  `manage_users.py`.
- Un administrador no puede quitarse el rol ni desactivarse a sí mismo.

### Corregido

- Un elemento con el atributo `hidden` se seguía viendo si su clase le daba otro `display`.

## [4.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/compare/v3.0.0...v4.0.0) - 2026-11-12

Cuentas de usuario y nueva arquitectura. Es la primera versión desarrollada por el equipo
actual a partir de la 3.0.0.

### Añadido

- Inicio de sesión con usuario y contraseña, y dos roles: `admin` y `user`.
- Bloqueo de la cuenta durante 15 minutos tras 5 intentos fallidos.
- La sesión se vuelve a comprobar en cada petición: si se desactiva una cuenta o se cambia su
  contraseña, esa persona se queda fuera en su siguiente clic.
- Cada palabra del diccionario y de las listas tiene propietario. Las palabras de la versión
  anterior pasan a ser globales y se siguen aplicando a todo el mundo.
- Registro de auditoría en `audit.jsonl`. No guarda el texto de los documentos ni las
  palabras del diccionario.
- `manage_users.py` para gestionar usuarios desde la consola.
- Docker Compose con dos servicios, `api` y `web`, comprobación de salud y caché de los
  modelos en un volumen.
- `requirements.txt` con las dependencias de Python.
- 33 tests con pytest.
- El modo oscuro se recuerda entre sesiones.

### Cambiado

- El backend deja de ser un único `backend.py` y se reparte en módulos dentro de `server/`.
  Lo mismo con el frontend: `main.js` se divide en módulos dentro de `src/`.
- El navegador habla con la API a través del proxy `/api` de Vite, en el mismo origen, así
  que ya no hace falta CORS.
- Todos los errores de la API se devuelven en JSON.
- Los archivos JSON se escriben de forma atómica, para que un corte no los deje a medias.

### Eliminado

- El motor de anonimización Presidio, con sus rutas `/anonymize-presidio` y
  `/presidio-status` y su opción en Ajustes.
- La dependencia `flask-cors`.

### Seguridad

- El depurador de Flask está apagado salvo que se pida con `FLASK_DEBUG=1`. En la 3.0.0
  estaba siempre encendido.
- Cookie de sesión `HttpOnly` y `SameSite=Lax`, y respuestas con `Cache-Control: no-store`.
- Se rechazan las peticiones que modifican datos si vienen de un origen no permitido.
- La API y la web solo se publican en `127.0.0.1`.

## [3.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v3.0.0) - 2026-10-23

Versión de partida, tal como la recibió el equipo actual.

### Añadido

- Visor de PDF con el texto original en un panel y el resultado anonimizado en otro.
- Cuatro métodos de anonimización: IA (modelo `BSC-LT/roberta_model_for_anonimization`, con
  spaCy como refuerzo si está instalado), expresiones regulares, diccionario y Presidio
  (opcional).
- Revisión de las entidades detectadas, una a una.
- Diccionario y listas de nombres, lugares, organizaciones y fechas, comunes para todos.
- Búsqueda en el texto, menú de clic derecho, exportación a PDF, TXT y JSON, e impresión.
- Modo oscuro.
