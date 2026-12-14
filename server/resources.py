"""Uso de CPU y memoria de los contenedores de la aplicación (api, web y ollama).

De dónde salen los datos
------------------------
  cAdvisor   mide todos los contenedores desde fuera (lee los cgroups de la VM de Docker).
  Prometheus recoge esas métricas cada 1 s y las guarda unos días (monitoring/prometheus.yml).
  Este módulo consulta a Prometheus por HTTP con PromQL: GET <PROMETHEUS_URL>/api/v1/query.

Ninguno de los dos tiene login ni puertos publicados: solo el backend llega a ellos,
y la ruta /admin/resources exige ser admin.

Métricas de cAdvisor que se usan
--------------------------------
  container_cpu_usage_seconds_total   segundos de CPU acumulados -> rate() = núcleos en uso
  container_memory_working_set_bytes  memoria en uso sin la caché liberable (lo que muestra `docker stats`)
  container_spec_cpu_quota / _period  límite de CPU (no existe si el contenedor no tiene límite)
  container_spec_memory_limit_bytes   límite de memoria (0 = sin límite)
  machine_cpu_cores / machine_memory_bytes  núcleos y RAM de la VM de Docker (referencia sin límite)

Los contenedores se identifican por las etiquetas de Docker Compose (proyecto, servicio y
oneoff), no por su nombre, que cambia si se recrean o se escalan.

Como stats.py, no depende de Flask: en los tests se sustituye query() por datos falsos.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

from .config import (
    PROMETHEUS_URL, COMPOSE_PROJECT, MONITORED_SERVICES,
    PROMETHEUS_TIMEOUT, CPU_RATE_WINDOW,
)

SERVICE_LABEL = "container_label_com_docker_compose_service"
PROJECT_LABEL = "container_label_com_docker_compose_project"
ONEOFF_LABEL  = "container_label_com_docker_compose_oneoff"   # "False" solo en contenedores de servicio


class PrometheusError(Exception):
    """Prometheus no responde, o responde algo que no es un resultado válido."""


# ============================================================
# CONSULTA A PROMETHEUS
# ============================================================

def query(promql, url=None, timeout=None):
    """Consulta instantánea. Devuelve una lista de (etiquetas, valor) o lanza PrometheusError."""
    url = url or PROMETHEUS_URL
    endpoint = f"{url}/api/v1/query?" + urllib.parse.urlencode({"query": promql})
    try:
        with urllib.request.urlopen(endpoint, timeout=timeout or PROMETHEUS_TIMEOUT) as resp:
            body = json.load(resp)
    except (urllib.error.URLError, OSError, ValueError) as e:   # sin conexión, timeout, JSON roto
        raise PrometheusError(str(e)) from e

    if not isinstance(body, dict) or body.get("status") != "success":
        raise PrometheusError(f"respuesta no válida: {str(body)[:200]}")
    try:
        return [(r["metric"], float(r["value"][1])) for r in body["data"]["result"]]
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise PrometheusError(f"formato inesperado: {e}") from e


def _quote(value):
    """Valor entre comillas para un selector PromQL."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _selector():
    """Filtro de etiquetas: los servicios vigilados del proyecto de Compose (si se conoce).

    oneoff="False" deja fuera contenedores lanzados a mano con la imagen del servicio
    (la imagen ya lleva las etiquetas de proyecto y servicio) y los de `docker compose run`.
    """
    parts = [f"{SERVICE_LABEL}=~{_quote('|'.join(MONITORED_SERVICES))}", f'{ONEOFF_LABEL}="False"']
    if COMPOSE_PROJECT:
        parts.insert(0, f"{PROJECT_LABEL}={_quote(COMPOSE_PROJECT)}")
    return ",".join(parts)


def _per_service(promql):
    """{servicio: valor} para una consulta agregada 'by' servicio."""
    return {labels.get(SERVICE_LABEL): value for labels, value in query(promql)}


def _single(promql):
    """Primer valor de una consulta que devuelve una sola serie, o None."""
    result = query(promql)
    return result[0][1] if result else None


# ============================================================
# CÁLCULOS
# ============================================================

def percent(value, total):
    """value / total en %, con un decimal y acotado a 0-100. None si falta alguno."""
    if value is None or not total:
        return None
    return round(min(max(value / total * 100, 0.0), 100.0), 1)


def _cpu(used, quota_cores, machine_cores):
    """Núcleos en uso y su % sobre el límite (la cuota si la hay, si no los de la máquina)."""
    if used is None:
        return None
    limit = machine_cores
    if quota_cores and quota_cores > 0:
        limit = min(quota_cores, machine_cores) if machine_cores else quota_cores
    return {
        "percent":     percent(used, limit),
        "cores_used":  round(used, 3),
        "cores_limit": round(limit, 3) if limit else None,
    }


def _memory(used, limit, machine_bytes):
    """Memoria en uso y su % sobre el límite (el del contenedor si lo hay, si no la RAM total)."""
    if used is None:
        return None
    limited = bool(limit and limit > 0)
    total = limit if limited else machine_bytes
    return {
        "percent":     percent(used, total),
        "used_bytes":  int(used),
        "limit_bytes": int(total) if total else None,
        "limited":     limited,   # False: el % es sobre la RAM total de la VM de Docker
    }


# ============================================================
# RESUMEN (lo que devuelve GET /admin/resources)
# ============================================================

def summary():
    """CPU y memoria de cada servicio vigilado.

    {"available": True, "containers": [{"service", "running", "cpu", "memory"}, ...]}
    Si no se puede: {"available": False, "reason": "not_configured" | "unreachable" | "no_data"}.
    """
    if not PROMETHEUS_URL:
        return {"available": False, "reason": "not_configured"}

    sel, by = _selector(), f"sum by ({SERVICE_LABEL})"
    try:
        machine_cores = _single("max(machine_cpu_cores)")
        machine_bytes = _single("max(machine_memory_bytes)")
        cpu_used  = _per_service(f'{by} (rate(container_cpu_usage_seconds_total{{{sel},cpu="total"}}[{CPU_RATE_WINDOW}]))')
        cpu_quota = _per_service(f"max by ({SERVICE_LABEL}) (container_spec_cpu_quota{{{sel}}} / container_spec_cpu_period{{{sel}}})")
        mem_used  = _per_service(f"{by} (container_memory_working_set_bytes{{{sel}}})")
        mem_limit = _per_service(f"max by ({SERVICE_LABEL}) (container_spec_memory_limit_bytes{{{sel}}})")
    except PrometheusError:
        return {"available": False, "reason": "unreachable"}

    if machine_cores is None and not mem_used:   # Prometheus responde, pero cAdvisor no le da datos
        return {"available": False, "reason": "no_data"}

    containers = []
    for service in MONITORED_SERVICES:
        running = service in mem_used
        containers.append({
            "service": service,
            "running": running,
            "cpu":     _cpu(cpu_used.get(service), cpu_quota.get(service), machine_cores) if running else None,
            "memory":  _memory(mem_used.get(service), mem_limit.get(service), machine_bytes) if running else None,
        })
    return {"available": True, "containers": containers}
