// Constantes de la aplicación.

// Ruta base de la API; en desarrollo, Vite reenvía estas peticiones a Flask.
export const API_BASE = '/api'

// Etiquetas que puede devolver el backend (server/anonymizers.py y
// server/routes_anonymize.py). Mantener sincronizadas con él.
export const ANON_TAGS = [
  '[NOMBRE]', '[DIRECCION]', '[PROFESION]', '[LUGAR]', '[ORGANIZACION]',
  '[EDAD]', '[FECHA]', '[EMAIL]', '[TEL]', '[DNI]', '[CENSURADO]'
]

// Descripciones legibles para mostrar los tipos de entidad en la interfaz.
// Las claves son los tipos tal como los devuelve el backend (sin corchetes).
export const TYPE_LABELS = {
  NOMBRE:       'Nombre de persona',
  DIRECCION:    'Dirección',
  PROFESION:    'Profesión',
  LUGAR:        'Lugar',
  ORGANIZACION: 'Organización',
  EDAD:         'Edad',
  FECHA:        'Fecha',
  TEL:          'Teléfono',
  EMAIL:        'Correo electrónico o web',
  DNI:          'DNI / NIE',
  CENSURADO:    'Palabra censurada (diccionario)',
}

// Colores de las etiquetas según el método que detectó la entidad.
export const COLORES_METODO = {
  ia:          { bg: '#1a1919', color: '#e0e0e0', borde: '#000000' },
  regex:       { bg: '#696969', color: '#e0e0e0', borde: '#2e2e2e' },
  diccionario: { bg: '#be9d06', color: '#e0e0e0', borde: '#584b00' },
}
