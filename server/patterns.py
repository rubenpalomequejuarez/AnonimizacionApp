"""Expresiones regulares de detección de datos personales."""
import re

REGEX_PROFESIONES = re.compile(
    r'\b(m[eé]dico|doctora?|enfermero|enfermera|ingeniero|ingeniera|'
    r'abogado|abogada|profesor|profesora|arquitecto|arquitecta|'
    r'polic[ií]a|bombero|bombera|programador|programadora|'
    r'psic[oó]logo|psic[oó]loga|fisioterapeuta|farmac[eé]utico|'
    r'farmac[eé]utica|dentista|veterinario|veterinaria|maestro|maestra|'
    r'juez|jueza|fiscal|notario|notaria|dise[ñn]ador|dise[ñn]adora|'
    r'periodista|economista|bi[oó]logo|bi[oó]loga|qu[ií]mico|qu[ií]mica|'
    r'f[ií]sico|f[ií]sica|matem[aá]tico|matem[aá]tica|historiador|'
    r'historiadora|escritor|escritora|actor|actriz|m[uú]sico|'
    r'director|directora|gerente|administrativo|administrativa|contable|'
    r'electricista|fontanero|fontanera|carp[ií]ntero|carp[ií]ntera|'
    r'mec[aá]nico|mec[aá]nica|conductor|conductora|piloto|marinero|'
    r'marinera|militar|soldado|sargento|teniente|coronel|general)\b',
    re.IGNORECASE
)

REGEX_DIRECCIONES = re.compile(
    r'(?i)\b(calle|c/\.?|avda?\.?|avenida|plaza|pza?\.?|paseo|'
    r'carretera|ctra?\.?|camino|ronda|traves[ií]a|urbanizaci[oó]n|urb\.?|'
    r'polígono|pol\.?|barrio|bº|sector|v[ií]a)\s*\.?\s*'
    r'[a-záéíóúñA-ZÁÉÍÓÚÑ][a-záéíóúñA-ZÁÉÍÓÚÑ0-9\s\-,\.ªº]{2,60}'
    r'(?:\s*[,\-–]\s*\d{1,4}\s*[a-záéíóúA-ZÁÉÍÓÚ]?'
    r'(?:\s*[,\-–]\s*\d{1,2}[ªº]?)?)?'
)

REGEX_CP_CIUDAD = re.compile(
    r'(?<!\d)(0[1-9]|[1-4]\d|5[0-2])\d{3}(?!\d)'
    r'(?:\s+[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑA-Za-záéíóúñ\s\-]{2,30})?'
)

REGEX_CIUDAD_MAYUS = re.compile(
    r'(?<=\d{5}\s)[A-ZÁÉÍÓÚÑ]{3,}(?:\s[A-ZÁÉÍÓÚÑ]{3,}){0,3}\b'
)

REGEX_URL = re.compile(
    r'(?:https?://)'
    r'[a-zA-Z0-9][a-zA-Z0-9\-\.]*\.[a-zA-Z]{2,6}'
    r'(?:/[^\s]*)?'
    r'|'
    r'(?:www\.)'
    r'[a-zA-Z0-9][a-zA-Z0-9\-\.]*\.[a-zA-Z]{2,6}'
    r'(?:/[^\s]*)?'
    r'|'
    r'[a-zA-Z0-9][a-zA-Z0-9\-]*'
    r'\.[a-zA-Z0-9][a-zA-Z0-9\-]+'
    r'\.[a-zA-Z]{2,6}'
    r'(?:/[^\s]*)?'
)

REGEX_TELEFONO = re.compile(
    r'(?<!\d)'
    r'(\+34[\s\-]?)?'
    r'[6-9]\d{2}'
    r'[\s\-]?\d{3}'
    r'[\s\-]?\d{3}'
    r'(?!\d)',
    re.IGNORECASE
)

REGEX_DNI = re.compile(r'(?<!\d)\d{8}[A-HJ-NP-TV-Z](?!\d)', re.IGNORECASE)
REGEX_NIE = re.compile(r'(?<![A-Z])[XYZ]\d{7}[A-HJ-NP-TV-Z](?!\d)', re.IGNORECASE)

REGEX_FECHA_NUMERICA = re.compile(
    r'(?<!\d)\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}(?!\d)'
)
REGEX_FECHA_LITERAL = re.compile(
    r'\b\d{1,2}\s+(de\s+)?(enero|febrero|marzo|abril|mayo|junio|julio|agosto|'
    r'septiembre|octubre|noviembre|diciembre)(\s+de\s+\d{2,4})?\b',
    re.IGNORECASE
)

REGEX_EDAD  = re.compile(r'\b\d{1,3}\s+años?(\s+de\s+edad)?\b', re.IGNORECASE)
REGEX_EMAIL = re.compile(r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b')
REGEX_CP    = re.compile(r'(?<!\d)(0[1-9]|[1-4]\d|5[0-2])\d{3}(?!\d)')
