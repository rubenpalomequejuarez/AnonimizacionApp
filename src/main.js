// Punto de entrada del frontend.
// Cada módulo registra sus propios listeners al importarse.

import './style.css'

// Importar estos módulos inicializa sus funcionalidades y registra sus eventos.
import './pdf.js'
import './anonymize/review.js'
import './export.js'
import './search.js'
import './ui/theme.js'
import './ui/contextMenu.js'
import './ui/modals.js'
import './ui/settings.js'
import './ui/admin.js'
// Registra eventos y estado de la interfaz del chat al iniciar la aplicación.
import './ui/chatbot.js'

import { iniciarSesion } from './auth.js'

// La herramienta permanece oculta hasta que el servidor confirme la sesión.
iniciarSesion()
