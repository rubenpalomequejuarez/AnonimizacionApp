// Convierte caracteres especiales en entidades HTML para mostrar texto como contenido,
// evitando que se interprete como marcado.
export function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}
