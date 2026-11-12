// Muestra una notificación temporal con estilo según su tipo.
export function mostrarToast(mensaje, tipo = 'exito') {
  // Selecciona colores para éxito, advertencia o error.
  const col = {
    exito:       { bg: '#166534', borde: '#15803d' },
    advertencia: { bg: '#92400e', borde: '#b45309' },
    error:       { bg: '#991b1b', borde: '#b91c1c' },
  }[tipo] || { bg: '#166534', borde: '#15803d' }

  // Crea el elemento, lo anima al aparecer y lo elimina después de unos segundos.
  const toast = document.createElement('div')
  toast.style.cssText = `position:fixed;bottom:24px;right:24px;z-index:99999;background:${col.bg};color:white;padding:12px 20px;border-radius:8px;border:1px solid ${col.borde};box-shadow:0 4px 16px rgba(0,0,0,0.25);font-size:13.5px;font-weight:600;font-family:var(--fuente);max-width:320px;opacity:0;transition:opacity 0.25s;`
  toast.textContent = mensaje
  document.body.appendChild(toast)
  requestAnimationFrame(() => { toast.style.opacity = '1' })
  setTimeout(() => { toast.style.opacity = '0'; setTimeout(() => toast.remove(), 300) }, 3000)
}