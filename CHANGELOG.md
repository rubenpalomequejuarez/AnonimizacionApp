# Registro de cambios

Aquí se apuntan los cambios importantes de cada versión, de la más reciente a la más antigua.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y la numeración
sigue [Versionado Semántico](https://semver.org/lang/es/): el primer número cambia cuando hay
cambios incompatibles, el segundo con funcionalidades nuevas y el tercero con correcciones.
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
