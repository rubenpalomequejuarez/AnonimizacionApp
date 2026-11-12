// Referencias a elementos del DOM que utilizan varios módulos.

// Canvas usado por el visor PDF y contenedor donde se muestra el texto procesado.
export const canvas = document.getElementById('lienzo-pdf')
export const output = document.getElementById('textoSalida')

// El canvas solo se muestra cuando el visor PDF lo necesita.
canvas.style.display = 'none'
