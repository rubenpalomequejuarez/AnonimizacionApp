# Monitor de recursos de los contenedores

En este documento explico cómo funciona el indicador de uso de CPU y memoria que ven los administradores en la esquina inferior izquierda de la aplicación, y los cambios que he hecho para montarlo con **cAdvisor** y **Prometheus**. Va en el orden en que lo hice.

---

## 1. Qué se quería y por qué se cambió la primera versión

El objetivo es ver de un vistazo si la aplicación va justa de recursos (por ejemplo, mientras se anonimiza un PDF grande con los modelos de IA) sin abrir Docker Desktop ni lanzar `docker stats`.

La primera versión leía directamente los ficheros del cgroup (`/sys/fs/cgroup`) desde dentro del backend. Funcionaba, pero tenía dos problemas:

- Solo veía el contenedor `api`, porque cada contenedor solo puede leer su propio cgroup. El contenedor `web` quedaba fuera.
- Para medir la CPU tenía que hacer dos lecturas separadas por medio segundo en cada petición, y no guardaba ningún histórico.

Por eso lo he cambiado a una arquitectura con dos herramientas estándar:

```
cAdvisor  ── Prometheus la consulta cada segundo ──►  Prometheus  ◄── PromQL ──  Flask /admin/resources  ◄──  indicador
(mide api y web)                                   (guarda 7 días)            (solo admins)
```

- **cAdvisor** (de Google) mide todos los contenedores desde fuera, leyendo los cgroups de la máquina virtual de Docker.
- **Prometheus** recoge esas métricas cada segundo y las guarda 7 días.
- **El backend** consulta a Prometheus y devuelve las cifras al navegador por la misma ruta de antes, `GET /admin/resources`.

Decisiones que mantuve:

- Solo lo ven los admins. Ocultarlo en el navegador es solo comodidad: la protección de verdad es que el servidor responde 403 a cualquier otro rol.
- El navegador nunca habla con cAdvisor ni con Prometheus. Ninguno de los dos tiene login, así que **no publican ningún puerto**: solo el backend llega a ellos dentro de la red de Docker.
- No he añadido dependencias nuevas ni en Python ni en el frontend. El backend consulta a Prometheus con `urllib`, de la biblioteca estándar.

---

## 2. Paso 1: comprobar que cAdvisor funciona en Docker Desktop

cAdvisor está pensado para Linux, y en Docker Desktop (Windows con WSL2) suele dar problemas. Antes de montar nada lo probé a mano:

- Mi Docker Desktop usa el almacén de imágenes de containerd (`driver-type: io.containerd.snapshotter.v1`).
- Con **cAdvisor v0.49.1** no aparece ningún contenedor. Busca las capas en `/var/lib/docker/image/overlayfs/layerdb/...`, una ruta que con containerd no existe (error `failed to identify the read-write layer ID`).
- Con **cAdvisor v0.61** sí aparecen `api` y `web` con su nombre y sus etiquetas de Docker Compose. He fijado la **v0.61.0**.
- Funciona sin modo `privileged`, así que no lo he puesto.
- Las cifras coinciden con `docker stats`: por ejemplo, 1,19 GiB de memoria en `api` con las dos herramientas.

En un servidor Linux normal cAdvisor funciona sin estos problemas.

---

## 3. Paso 2: servicios nuevos en `compose.yaml` y configuración de Prometheus

### 3.1. `cadvisor`

```yaml
cadvisor:
  image: ghcr.io/google/cadvisor:v0.61.0
  command:
    - --docker_only=true                   # solo contenedores Docker
    - --housekeeping_interval=1s           # mide cada segundo
    - --allow_dynamic_housekeeping=false   # ritmo fijo aunque el contenedor esté en reposo
    - --enable_metrics=cpu,memory          # solo CPU y memoria
    - --store_container_labels=false
    - --whitelisted_container_labels=com.docker.compose.project,com.docker.compose.service,com.docker.compose.oneoff
  volumes:
    - /:/rootfs:ro
    - /var/run:/var/run:ro
    - /sys:/sys:ro
    - /var/lib/docker/:/var/lib/docker:ro
```

- Todos los volúmenes son de solo lectura. Aun así, cAdvisor ve bastante de la máquina, que es lo normal en esta herramienta.
- Solo se guardan tres etiquetas de Docker Compose. Las demás no hacen falta, y alguna incluía la ruta de la carpeta del proyecto en Windows.
- `--allow_dynamic_housekeeping=false` evita que cAdvisor alargue por su cuenta el intervalo de medida cuando un contenedor está tranquilo.

### 3.2. `prometheus`

```yaml
prometheus:
  image: prom/prometheus:v3.5.0           # versión LTS
  command:
    - --config.file=/etc/prometheus/prometheus.yml
    - --storage.tsdb.path=/prometheus
    - --storage.tsdb.retention.time=7d
  volumes:
    - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
    - prometheus_data:/prometheus         # volumen nuevo para los datos
```

### 3.3. `monitoring/prometheus.yml` (nuevo)

- Recoge las métricas de `cadvisor:8080` cada segundo (`scrape_interval: 1s`), con `scrape_timeout: 1s`, porque Prometheus no admite un tiempo de espera mayor que el intervalo.
- Solo guarda las 7 métricas que usa el backend; el resto se descarta al recogerlas. En total son unas 25 series.
- Solo guarda los contenedores que Docker Compose crea para sus servicios, que son los que llevan la etiqueta `com.docker.compose.oneoff="False"`.

Este último filtro lo añadí tras encontrar un fallo en las pruebas. Las imágenes que construye Compose ya llevan dentro las etiquetas de proyecto y servicio. Por eso, un contenedor lanzado a mano con `docker run` usando esa imagen aparecía como si fuera el servicio `web` y se sumaba a sus cifras. La etiqueta `oneoff` solo la pone Compose en los contenedores que crea él, así que con ella se distinguen bien.

### 3.4. Cambios en el servicio `api`

```yaml
ANON_PROMETHEUS_URL: http://prometheus:9090
ANON_COMPOSE_PROJECT: ${COMPOSE_PROJECT_NAME}
```

El nombre del proyecto se pasa para que el backend solo cuente los contenedores de esta aplicación, aunque en la misma máquina haya otros proyectos con servicios llamados `api` o `web`.

`api` no depende de Prometheus para arrancar: si la monitorización no está, la aplicación funciona igual y el indicador muestra un aviso.

---

## 4. Paso 3: backend

### 4.1. Constantes (`server/config.py`)

```python
PROMETHEUS_URL     = os.environ.get("ANON_PROMETHEUS_URL", "").rstrip("/")   # vacío = monitor desactivado
COMPOSE_PROJECT    = os.environ.get("ANON_COMPOSE_PROJECT", "")              # vacío = cualquier proyecto
MONITORED_SERVICES = ("api", "web")   # servicios de compose.yaml que se muestran, en este orden
PROMETHEUS_TIMEOUT = 2                # segundos por consulta
CPU_RATE_WINDOW    = "5s"             # la CPU es la media de este intervalo (unas 5 muestras)
```

Sustituyen a las de la primera versión (`CGROUP_DIR`, `MEMINFO_FILE` y `RESOURCES_SAMPLE_SECONDS`).

### 4.2. `server/resources.py` (reescrito)

Igual que `stats.py`, no usa Flask, así que se puede probar por separado.

- `query(promql)` hace una consulta a `/api/v1/query` de Prometheus y devuelve una lista de `(etiquetas, valor)`. Cualquier fallo (sin conexión, timeout, JSON roto, respuesta de error) lanza `PrometheusError`.
- `_selector()` construye el filtro de etiquetas: proyecto, servicios vigilados y `oneoff="False"`. Los valores salen de la configuración, nunca de la petición del usuario, y van entre comillas escapadas.
- `summary()` hace 6 consultas pequeñas y calcula los porcentajes. Uso los mismos criterios que `docker stats`:

| Dato | Métrica de cAdvisor | Cálculo |
|---|---|---|
| CPU usada | `container_cpu_usage_seconds_total` | `rate(...[5s])`: núcleos usados de media en los últimos 5 segundos |
| Límite de CPU | `container_spec_cpu_quota / container_spec_cpu_period` | Si no hay cuota: núcleos de la máquina (`machine_cpu_cores`) |
| Memoria usada | `container_memory_working_set_bytes` | Memoria en uso sin la caché que el kernel puede liberar |
| Límite de memoria | `container_spec_memory_limit_bytes` | Si vale 0 (sin límite): RAM de la máquina (`machine_memory_bytes`) |

Los porcentajes se redondean a un decimal y se limitan a 0-100.

Respuesta de ejemplo:

```json
{
  "available": true,
  "containers": [
    { "service": "api", "running": true,
      "cpu":    { "percent": 0.2, "cores_used": 0.028, "cores_limit": 12.0 },
      "memory": { "percent": 14.4, "used_bytes": 1190391808, "limit_bytes": 8282451968, "limited": false } },
    { "service": "web", "running": false, "cpu": null, "memory": null }
  ]
}
```

- `running: false` significa que Prometheus no tiene datos de ese contenedor; normalmente es que está parado.
- `limited: false` indica que el porcentaje de memoria es sobre la RAM total de la VM de Docker, porque el contenedor no tiene límite propio.
- Recién arrancado un contenedor, `cpu` puede salir `null` durante unos segundos, porque `rate()` necesita al menos dos muestras.
- Si no se puede responder, devuelve `{"available": false, "reason": ...}` con uno de estos motivos:
  - `not_configured`: falta `ANON_PROMETHEUS_URL`, por ejemplo al ejecutar el backend fuera de Docker.
  - `unreachable`: Prometheus no responde.
  - `no_data`: Prometheus responde, pero no tiene datos de cAdvisor.

### 4.3. La ruta (`server/routes_admin.py`)

Sigue siendo `GET /admin/resources` dentro del blueprint `admin_bp`, así que la protege la comprobación de admin del blueprint: sin sesión devuelve 401, sin ser admin devuelve 403 (y queda en la auditoría como `forbidden`). Un usuario normal ni siquiera provoca consultas a Prometheus.

Ahora responde en milisegundos: ya no hay que esperar medio segundo para medir la CPU.

---

## 5. Paso 4: frontend

### 5.1. HTML (`index.html`)

El bloque `#monitor-recursos` contiene:
- una tabla con las cabeceras CPU y RAM;
- un contenedor `#monitor-filas`, donde el JavaScript crea una fila por contenedor;
- un párrafo `#monitor-aviso` para cuando no hay datos.

Empieza con `hidden` y tiene `role="group"` y `aria-label`. No le puse `aria-live`, porque se actualiza continuamente y un lector de pantalla lo estaría leyendo sin parar.

### 5.2. CSS (`src/style.css`, sección "MONITOR DE RECURSOS")

- **Posición:** fijo abajo a la izquierda. Abajo a la derecha salen los avisos de `toast.js`.
- **Rejilla:** tres columnas (nombre | CPU | RAM). Cada medida tiene una barra pequeña y la cifra.
- **Transparencia:** solo en el fondo (`rgba(..., 0.72)`) más `backdrop-filter: blur(6px)`. No usé `opacity` porque también volvería transparente el texto.
- **No bloquea clics:** `pointer-events: none`. Además, `z-index: 900`, por debajo de los modales, para que el fondo de un modal lo tape.
- **Colores de la barra:** verde normal, ámbar a partir del 70 % y rojo a partir del 90 %. Un contenedor parado sale atenuado con la etiqueta "parado".
- **Modo oscuro:** con `body.oscuro`.
- **Movimiento:** con `prefers-reduced-motion` se quitan las animaciones.
- **Hueco reservado:** con el indicador visible, el `body` lleva la clase `con-monitor` y la altura del visor resta `--hueco-monitor`. Así el visor termina por encima del indicador y este nunca tapa los botones de página. Lo comprobé a 1920, 1440, 1280, 1024 y 800 px de ancho. En móvil, donde el visor no tiene altura fija, se añade ese espacio al final de la página. He tocado las dos reglas de altura de `.contenedor-visor` que ya existían; sin el monitor, `--hueco-monitor` vale 0 y todo queda como antes.

### 5.3. JavaScript (`src/ui/resourceMonitor.js`)

- `iniciarMonitor()` y `detenerMonitor()` los llama `src/ui/admin.js`, igual que el botón de Administración.
- **Cada cuánto consulta:** cada segundo, que es el ritmo al que Prometheus recoge datos; consultar más a menudo devolvería lo mismo. Uso `setTimeout` encadenado, así que nunca hay dos consultas a la vez.
- **Pestaña en segundo plano:** no consulta, y al volver actualiza al momento.
- **Las filas:**
  - se crean con `createElement` y `textContent`, nunca con `innerHTML`;
  - se reutilizan de una consulta a otra, para que las barras se animen;
  - los nombres visibles están en `NOMBRES` (`api` → "Backend", `web` → "Web").
- **Respuestas que llegan tarde:** las de una sesión anterior se descartan con un contador de generación.
- **Errores:**
  - un 403 (por ejemplo, a ese admin le han quitado el rol) para el monitor;
  - si caduca la sesión, `auth.js` vuelve al login y `limpiarAdmin()` para el monitor;
  - cada motivo de `available: false` muestra su aviso ("Prometheus no responde", etc.), las cifras pasan a "—" y se quita la marca "parado".
- **Hueco reservado:** un `ResizeObserver` ajusta `--hueco-monitor` a la altura real del indicador, que crece cuando aparece un aviso.

---

## 6. Paso 5: tests y prueba en el navegador

### 6.1. Tests (`tests/test_backend.py`)

He sustituido los tests de la primera versión, que usaban un cgroup falso, por tests con un **Prometheus simulado**: `_fake_prometheus()` sustituye `resources.query()` por respuestas fijas y guarda las consultas que se hacen. Comprueban:

- Sin límites, los porcentajes se calculan sobre los núcleos y la RAM de la máquina.
- Con límites (`cpus: 1.5`, `mem_limit: 1g`), se calculan sobre esos límites.
- Una cuota mayor que la máquina se limita a la máquina, y los porcentajes no pasan de 100.
- Un contenedor sin datos sale como `running: false`.
- Recién arrancado, la CPU sale `null` pero la memoria ya aparece.
- Los tres motivos de `available: false`.
- Todas las consultas filtran por proyecto, servicios y `oneoff="False"`; sin proyecto configurado no se filtra por proyecto.
- Las comillas de los valores se escapan.
- `query()` codifica bien la consulta, lee la respuesta de Prometheus y lanza `PrometheusError` ante respuestas no válidas o sin conexión.
- La ruta: sin sesión da 401; un usuario normal recibe 403 sin datos, no provoca consultas y queda registrado; un admin recibe los datos; sin configurar recibe `not_configured`.

```text
python -m pytest -q tests/     -> 66 passed, 1 failed
npx vite build                 -> sin errores
```

El que falla es `test_clave_secreta_se_crea_una_vez_con_permisos_restringidos`, que ya fallaba antes: comprueba permisos de archivo de Linux que en Windows no se aplican.

### 6.2. Prueba con el stack real y en el navegador

- **Cifras del backend frente a `docker stats`:** con dos procesos ocupando 2 núcleos en `web`, `docker stats` marca 198 % y el monitor llega a **2,00 núcleos** (16,7 % de 12). Con la primera configuración (medidas cada 10 s y media de 1 minuto) tardaba 40-60 s en llegar. Con la actual (cada 1 s y media de 5 s) la cifra empieza a subir en 1 s y llega a 2,00 en unos 4 s; con la carga constante oscila entre 1,5 y 2,0 (ver el apartado 8).
- **Navegador:** para no tocar los usuarios ni la auditoría reales, levanté un backend y una web de prueba con datos temporales, conectados a la red del stack para usar el Prometheus de verdad, y los recorrí con Edge en modo automático:
  1. Como admin aparecen las filas Backend y Web con datos reales.
  2. Consulta al ritmo configurado, sin solaparse: en esta prueba, hecha con el intervalo de 10 s que había entonces, 2 consultas en 25 s.
  3. Con una respuesta simulada, las barras se ponen ámbar (75 %) y roja (93 %), y un contenedor parado sale atenuado con "parado".
  4. Con "Prometheus caído" muestra "—" y el aviso, y quita la marca "parado".
  5. No tapa los botones de página del visor a ningún ancho, ni en móvil. Se ve bien en modo claro y oscuro.
  6. Al cerrar sesión desaparece y deja de consultar.
  7. Como usuario normal no aparece y no hace consultas, y `fetch('/api/admin/resources')` devuelve 403.
  8. No hay errores de JavaScript (solo el 404 de `/favicon.ico`, que ya existía).

---

## 7. Archivos

- **Nuevos:**
  - `monitoring/prometheus.yml`
  - `server/resources.py`
  - `src/ui/resourceMonitor.js`
  - `docs/monitor-recursos.md`
- **Modificados:**
  - `compose.yaml`
  - `server/config.py`
  - `server/routes_admin.py`
  - `index.html`
  - `src/style.css`
  - `src/ui/admin.js`
  - `tests/conftest.py`
  - `tests/test_backend.py`

---

## 8. A tener en cuenta

- **Al arrancar:** hace falta `docker compose up -d` para que se creen los dos servicios nuevos. La primera vez se descargan las imágenes de cAdvisor y Prometheus.
- **Ritmo de actualización:** todo va a 1 s (cAdvisor mide, Prometheus recoge y el navegador consulta cada segundo), y la CPU es la media de los últimos 5 s. Es lo más cerca del tiempo real que tiene sentido con Prometheus: por debajo de 1 s cAdvisor gasta bastante más y no se nota en pantalla. En la primera versión todo iba a 10 s con una media de 1 minuto.
- **Retraso y oscilación:** las cifras van 1-5 s por detrás de la realidad. La CPU oscila algo (entre 1,5 y 2,0 núcleos con una carga constante de 2), porque las muestras de cAdvisor no llegan exactamente cada segundo y en 5 s entran 3 o 4. Si molesta, se puede subir `CPU_RATE_WINDOW` a `"10s"`: más estable, pero reacciona algo más lento.
- **La ventana de la CPU depende del ritmo de cAdvisor:** la CPU sale de restar dos muestras, así que `CPU_RATE_WINDOW` tiene que abarcar varias. Si se sube `--housekeeping_interval` sin subir la ventana, la CPU sale "—" (pasó durante el cambio: cAdvisor seguía a 10 s y la ventana ya era de 5 s).
- **Cambiar la configuración de cAdvisor:** `docker compose restart` no aplica los cambios de `compose.yaml`; hay que recrear el contenedor con `docker compose up -d cadvisor`.
- **Consumo:** medido con `docker stats`, cAdvisor gasta un 1,8 % de CPU y 34 MB de RAM, y Prometheus un 0,3 % y 24 MB. Prometheus guarda unas 25 series a 1 muestra por segundo durante 7 días, unos 20-30 MB de disco.
- **Carga en el backend:** cada admin con la aplicación abierta provoca 6 consultas por segundo a Prometheus. Es asumible porque solo lo ven los admins y con la pestaña en segundo plano no consulta.
- **Sin límites:** `compose.yaml` no limita la CPU ni la memoria de `api` y `web`, así que los porcentajes son sobre toda la VM de Docker (12 núcleos y unos 8 GB en mi máquina). Si se añaden límites (`cpus`, `mem_limit`), el monitor los usa automáticamente.
- **Fuera de Docker:** sin `ANON_PROMETHEUS_URL` el indicador muestra "Monitor no configurado en el servidor" y la aplicación funciona igual.
- **Vite y los cambios en el frontend:** en Docker Desktop para Windows, Vite no siempre detecta los cambios en ficheros montados desde Windows. Si un cambio de JS o CSS no aparece, hay que reiniciar con `docker compose restart web`.
- **Seguridad:** si alguna vez se publica el puerto de Prometheus o de cAdvisor para depurar, que sea solo en `127.0.0.1`. Ninguno de los dos tiene login.

## 9. Ideas para más adelante

- Una gráfica de la última hora o del último día en la pestaña Estadísticas. Prometheus ya guarda 7 días; bastaría una consulta de rango (`/api/v1/query_range`).
- Mostrar también núcleos y GB, que la API ya devuelve.
- Grafana, si algún día se quieren paneles completos. Implicaría otra herramienta con su propio login.
