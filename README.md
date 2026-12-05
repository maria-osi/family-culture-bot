# Family Culture Bot

Bot de Telegram para encontrar actividades culturales infantiles por zona, edad, fecha y presupuesto. El piloto enviará un resumen cada viernes a un chat privado autorizado. El último hito añadirá preguntas en español en ese mismo chat.

## Funcionamiento previsto

1. Los adaptadores consultarán agendas verificables, como las del Ayuntamiento de Madrid, bibliotecas, centros culturales y museos.
2. Python filtrará y ordenará las actividades con las preferencias del perfil. Las fichas mostrarán fecha, lugar, edad, precio y enlace a la fuente, junto con los detalles de inscripción disponibles.
3. Telegram entregará el resumen semanal. SQLite conservará el historial de envíos para evitar repeticiones.
4. El chatbot usará Groq para interpretar preguntas en lenguaje natural. La aplicación aplicará los filtros y preparará la respuesta a partir de las actividades obtenidas.

## Configuración

El [perfil de ejemplo](config/profiles.example.yml) usa datos ficticios. El piloto leerá las preferencias privadas de `config/profiles.yml`, que queda fuera de Git. La [política de búsqueda](config/search_policy.yml) recoge las fuentes iniciales, los campos requeridos y el orden de los criterios.

Los secretos del bot se configurarán mediante variables de entorno. Para desarrollo local, el archivo `.env` está excluido de Git.

## Estado

La implementación está pendiente. La [hoja de ruta](docs/ROADMAP.md) detalla el orden de entrega y la [arquitectura](docs/ARCHITECTURE.md) describe cómo se conectarán los componentes.
