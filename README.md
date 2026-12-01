# Visor PDF & Anonimización

Aplicación web para abrir un PDF, revisar su texto y sustituir los datos personales por
etiquetas como `[NOMBRE]` o `[DNI]`, de forma que el documento se pueda compartir sin
incumplir el RGPD. Está hecha para la Consejería de Transformación Digital de la Junta de
Andalucía.

**Versión 4.1.0** · [Registro de cambios](CHANGELOG.md) ·
[Todas las versiones](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases)

> Esta es una versión anterior. La más reciente está en la página de
> [versiones](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases).

## Qué hace

- Detecta nombres, lugares, organizaciones, fechas, profesiones, edades, correos, teléfonos,
  DNI y direcciones con tres métodos combinables: IA, expresiones regulares y un diccionario
  propio.
- Pregunta entidad por entidad antes de anonimizar, y cualquier etiqueta se puede deshacer
  con un clic.
- Exporta el resultado a PDF, TXT o JSON, o lo imprime.
- Pide usuario y contraseña. Cada persona tiene sus propias palabras en el diccionario.
- Los administradores gestionan las cuentas y ven estadísticas desde la propia web.
- Deja registro de quién hace qué, sin guardar nunca el contenido de los documentos.

**Novedad de esta versión:** el panel de administración, con las pestañas Usuarios y
Estadísticas.

## Requisitos

- **Con Docker (recomendado):** Docker Desktop.
- **Sin Docker:** Python 3.10 o superior y Node.js 18 o superior.
- Unos 4 GB de RAM libres para los modelos de IA; con 8 GB va holgado.

## Instalación

### Con Docker

```bash
docker compose up -d --build
```

Se levantan dos contenedores: `api` (Flask) y `web` (Vite). La primera vez tarda bastante
porque descarga PyTorch, Transformers y el modelo de IA; el modelo queda en un volumen y las
siguientes veces arranca mucho más rápido. La web no arranca hasta que la API ha cargado el
modelo.

Si necesitas el token de Hugging Face, copia `.env.example` como `.env` y rellénalo.

### Sin Docker

Backend, en una terminal:

```bash
python -m venv venv
venv\Scripts\activate            # Windows
source venv/bin/activate         # Linux / macOS
pip install -r requirements.txt
python backend.py
```

Tarda entre 15 y 60 segundos en arrancar mientras carga el modelo.

Frontend, en otra terminal:

```bash
npm install
npm run dev
```

### Crear el primer administrador

Hasta que exista un administrador nadie puede entrar. Solo hace falta la primera vez:

```bash
docker compose exec api python manage_users.py add ana --role admin   # con Docker
python manage_users.py add ana --role admin                           # sin Docker
```

Pide la contraseña por teclado, sin mostrarla. El resto de cuentas se crean después desde el
panel de administración.

### Abrir la aplicación

Entra en **http://localhost:5173**. El puerto 5000 es solo la API.

## Guía de uso

### Iniciar sesión

Escribe el usuario y la contraseña que te haya dado el administrador. Tras 5 intentos
fallidos la cuenta se bloquea 15 minutos. La sesión dura 8 horas; para salir antes, pulsa
**Cerrar sesión**.

### La pantalla principal

A la izquierda está el texto del PDF original y a la derecha el resultado anonimizado.

| Botón | Para qué |
|---|---|
| **Abrir PDF** | Carga un documento |
| **Anonimizar** | Detecta los datos personales y pregunta uno por uno si se tachan |
| **Guardar** | Exporta el resultado a `.pdf`, `.txt` o `.json` |
| **Imprimir** | Imprime el resultado |
| **Reiniciar** | Vuelve al estado inicial y descarta los cambios |
| **Diccionario** | Muestra tus palabras guardadas y permite borrarlas |
| **Modo oscuro** | Cambia el tema; la preferencia se recuerda |
| **Ajustes** | Elige los métodos de anonimización y los tipos de dato |
| **Administración** | Solo para administradores |

### Anonimizar un documento

1. Pulsa **Abrir PDF** y elige el archivo.
2. Pulsa **Anonimizar**. Por cada dato detectado puedes elegir *Anonimizar*, *Dejar como
   está* o *Cancelar* para terminar con lo que lleves decidido.
3. Si una etiqueta no debería estar, haz clic derecho sobre ella y quita la anonimización.
4. Cuando el resultado te convenza, pulsa **Guardar** o **Imprimir**.

### Métodos de anonimización

En **Ajustes** puedes activar uno o varios a la vez:

- **IA**: un modelo de lenguaje entrenado para anonimizar. Es el más preciso y viene
  activado. Puedes elegir qué tipos de dato busca.
- **Expresiones regulares**: más rápido y menos preciso. Va bien con formatos fijos como
  teléfonos, correos, fechas o DNI.
- **Diccionario**: tacha solo las palabras que hayas guardado tú y las globales.

### El diccionario

Selecciona un texto y, con clic derecho, añádelo al diccionario. Tus palabras solo te afectan
a ti. Las **globales** las pone un administrador y se aplican a todo el mundo; en la lista
llevan la etiqueta "global" y un candado en lugar del botón de borrar.

### Administración

Los administradores ven el botón **Administración**, con dos pestañas:

- **Usuarios**: crear cuentas, cambiar el rol, activar o desactivar y restablecer
  contraseñas. Las cuentas no se borran, se desactivan.
- **Estadísticas**: cuentas totales, activas, desactivadas, administradores activos y altas
  de los últimos 30 días.

Un administrador no puede quitarse el rol ni desactivarse a sí mismo, y siempre tiene que
quedar al menos uno activo. Para cambiar tu propia contraseña usa
`manage_users.py passwd <usuario>`.

### Gestión desde la consola

```bash
python manage_users.py list
python manage_users.py add luis
python manage_users.py passwd luis
python manage_users.py role luis --role admin
python manage_users.py disable luis
python manage_users.py enable luis
```

Con Docker, antepón `docker compose exec api`.

## Configuración

| Variable | Por defecto | Para qué |
|---|---|---|
| `HUGGING_FACE_API_KEY` | — | Token opcional de Hugging Face (en `.env`) |
| `ANON_ALLOWED_ORIGINS` | localhost 5173/4173/5000 | Orígenes aceptados al modificar datos |
| `ANON_DATA_DIR` | raíz del proyecto | Carpeta de los datos |
| `ANON_SECRET_KEY` | — | Clave de firma de las sesiones; si falta, se usa `secret.key` |
| `ANON_SESSION_HOURS` | `8` | Duración de la sesión |
| `FLASK_DEBUG` | `0` | Con `1` activa el depurador. Nunca en producción |

## Tests

```bash
pip install pytest
python -m pytest
```

50 tests. Usan una carpeta temporal y un modelo falso, así que no tocan tus datos ni cargan
la IA.

## Limitaciones conocidas

- **El modelo de IA solo lee unas 400 palabras por página.** Lo que queda al final no se
  analiza y no se avisa.
- **spaCy no viene instalado.** El código lo usa como refuerzo si está, pero
  `requirements.txt` no lo incluye. Se corrige en la 4.2.0.
- **La firma digital no se quita del PDF que se muestra**, porque el frontend llama a una ruta
  (`/redact-firma`) que no existe. Del texto anonimizado sí se quita.
- **La pestaña de palabras globales del panel está vacía.**

## Documentación

- [docs/panel-admin.md](docs/panel-admin.md): cómo se hizo el panel de administración.
- [CHANGELOG.md](CHANGELOG.md): cambios de cada versión.
