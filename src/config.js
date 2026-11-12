// Constantes de la aplicación.

// Ruta base de la API; en desarrollo, Vite reenvía estas peticiones a Flask.
export const API_BASE = '/api'

// Etiquetas de anonimización que se pueden usar como reemplazo de entidades.
export const ANON_TAGS = [
  '[NOMBRE]', '[DIRECCION]', '[PROFESION]', '[LUGAR]',
  '[ORGANIZACION]', '[EDAD]', '[FECHA]', '[EMAIL]', '[TEL]', '[CENSURADO]'
]

// Descripciones legibles para mostrar los tipos de entidad en la interfaz.
export const TYPE_LABELS = {
  NOMBRE:    'Nombre de persona',
  DIRECCION: 'Dirección',
  PROFESION: 'Profesión',
  FECHA:     'Fecha',
  TELEFONO:  'Teléfono',
  EMAIL:     'Correo electrónico',
  DNI:       'DNI / Identificación',
  CENSURADO: 'Palabra censurada (diccionario)',
  OTRO:      'Otro dato personal'
}

// Colores de las etiquetas según el método que detectó la entidad.
export const COLORES_METODO = {
  ia:          { bg: '#1a1919', color: '#e0e0e0', borde: '#000000' },
  regex:       { bg: '#696969', color: '#e0e0e0', borde: '#2e2e2e' },
  diccionario: { bg: '#be9d06', color: '#e0e0e0', borde: '#584b00' },
}
