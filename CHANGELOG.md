# Registro de cambios

Aquí se apuntan los cambios importantes de cada versión, de la más reciente a la más antigua.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y la numeración
sigue [Versionado Semántico](https://semver.org/lang/es/): el primer número cambia cuando hay
cambios incompatibles, el segundo con funcionalidades nuevas y el tercero con correcciones.
## [3.0.0](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases/tag/v3.0.0) - 2026-10-23

Versión de partida, tal como la recibió el equipo actual.

### Añadido

- Visor de PDF con el texto original en un panel y el resultado anonimizado en otro.
- Cuatro métodos de anonimización: IA (modelo `BSC-LT/roberta_model_for_anonimization`, con
  spaCy como refuerzo si está instalado), expresiones regulares, diccionario y Presidio
  (opcional).
- Revisión de las entidades detectadas, una a una.
- Diccionario y listas de nombres, lugares, organizaciones y fechas, comunes para todos.
- Búsqueda en el texto, menú de clic derecho, exportación a PDF, TXT y JSON, e impresión.
- Modo oscuro.
