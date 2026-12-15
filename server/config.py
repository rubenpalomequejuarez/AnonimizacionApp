"""Configuración y constantes del backend."""
import os
from pathlib import Path

# Raíz del proyecto (carpeta que contiene backend.py)
BASE_DIR = Path(__file__).resolve().parent.parent

# Carpeta donde se guardan los datos (diccionarios, usuarios, auditoría, clave).
# Por defecto la raíz del proyecto; se puede cambiar con ANON_DATA_DIR.
DATA_DIR = Path(os.environ.get("ANON_DATA_DIR") or BASE_DIR)

# ============================================================
# ARCHIVOS DE DATOS
# ============================================================

DICTIONARY_FILE     = str(DATA_DIR / "dictionary.json")
NOMBRES_FILE        = str(DATA_DIR / "nombres.json")
LUGARES_FILE        = str(DATA_DIR / "lugares.json")
ORGANIZACIONES_FILE = str(DATA_DIR / "organizaciones.json")
FECHAS_FILE         = str(DATA_DIR / "fechas.json")

FILE_MAP = {
    "nombres":        NOMBRES_FILE,
    "lugares":        LUGARES_FILE,
    "organizaciones": ORGANIZACIONES_FILE,
    "fechas":         FECHAS_FILE,
}


# ============================================================
# PALABRAS EXCLUIDAS DEL NER
# ============================================================

PALABRAS_EXCLUIDAS = {
    'el','la','los','las','un','una','unos','unas','de','del','al',
    'en','con','por','para','sin','sobre','ante','bajo','me','mi',
    'se','su','yo','tu','él','ella','nos','es','son','soy','fue',
    'enero','febrero','marzo','abril','mayo','junio','julio','agosto',
    'septiembre','octubre','noviembre','diciembre',
    'lunes','martes','miércoles','jueves','viernes','sábado','domingo',
    'resolución','orden','decreto','ley','artículo','disposición',
    'boletín','boja','boe','bop','anexo','expediente','procedimiento',
    'consejería','delegación','dirección','subdirección','servicio',
    'sección','negociado','unidad','departamento','ministerio',
    'junta','diputación','ayuntamiento','gobierno','estado',
    'administración','entidad','organismo','institución','fundación',
    'tribunal','juzgado','sala','magistrado','letrado',
    'convocatoria','subvención','concesión','modalidad','programa',
    'formación','empleo','trabajo','empresa','contrato','acuerdo',
    'bases','reguladoras','concurrencia','competitiva','materia',
    'profesional','ocupadas','trabajadoras','personas','desempleadas',
    'previstas','publicación','oficial','número','fecha','página',
    'primero','segundo','tercero','cuarto','quinto','sexto',
    'andalucía','españa','madrid','barcelona','valencia','sevilla',
    'málaga','granada','córdoba','huelva','jaén','cádiz','almería',
}


# ============================================================
# AUTENTICACIÓN Y AUDITORÍA
# ============================================================

USERS_FILE      = str(DATA_DIR / "users.json")      # usuarios y hashes de contraseña
AUDIT_FILE      = str(DATA_DIR / "audit.jsonl")     # registro de eventos (una línea por evento)
SECRET_KEY_FILE = str(DATA_DIR / "secret.key")      # clave de firma de la cookie de sesión

ROLES = ("admin", "user")

SESSION_HOURS       = int(os.environ.get("ANON_SESSION_HOURS", "8"))
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 1024

# Bloqueo temporal tras demasiados intentos de login fallidos
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES   = 15

# Periodo (en días) que cubren las estadísticas del panel de administración
STATS_PERIOD_DAYS = 30

# Monitor de recursos (ver server/resources.py y el apartado 4.11 de docs/desarrollo.md).
# # cAdvisor mide los contenedores, Prometheus guarda las métricas y el backend las consulta.
PROMETHEUS_URL     = os.environ.get("ANON_PROMETHEUS_URL", "").rstrip("/")   # vacío = monitor desactivado
COMPOSE_PROJECT    = os.environ.get("ANON_COMPOSE_PROJECT", "")              # vacío = cualquier proyecto
# Incluye Ollama para que el panel muestre también el consumo de los modelos locales.
MONITORED_SERVICES = ("api", "web", "ollama")   # servicios de compose.yaml que se muestran, en este orden
PROMETHEUS_TIMEOUT = 2                # segundos por consulta
CPU_RATE_WINDOW = "5s"                # media de unas 5 muestras: reacciona rápido sin dar saltos
MAX_WORD_LENGTH = 200                 # Longitud máxima de una palabra de diccionario / lista

# Orígenes de navegador aceptados en peticiones que modifican datos
# (Vite en desarrollo y en preview, y el propio Flask).
_DEFAULT_ORIGINS = (
    "http://localhost:5173", "http://127.0.0.1:5173",
    "http://localhost:4173", "http://127.0.0.1:4173",
    "http://localhost:5000", "http://127.0.0.1:5000",
)
ALLOWED_ORIGINS = frozenset(
    o.strip() for o in os.environ.get("ANON_ALLOWED_ORIGINS", ",".join(_DEFAULT_ORIGINS)).split(",") if o.strip()
)
