# Family Culture Bot

Bot de Telegram para encontrar actividades culturales infantiles por zona, edad, fecha y presupuesto. En el piloto, una sola persona adulta recibirá el resumen de cada viernes en su chat privado. El último hito añadirá preguntas en español en ese mismo chat.

## Funcionamiento previsto

1. Los adaptadores consultarán agendas verificables, como las del Ayuntamiento de Madrid, bibliotecas, centros culturales y museos.
2. Python filtrará y ordenará las actividades con la política de búsqueda y los filtros de la consulta cuando proceda. Las fichas mostrarán fecha, lugar, edad, precio y enlace a la fuente, junto con los detalles de inscripción disponibles.
3. Telegram entregará el resumen semanal mediante plantillas. El piloto descarta los datos de entrega tras cada operación.
4. La prueba inicial de Groq usará ejemplos sintéticos. El chatbot usará Groq para interpretar preguntas en lenguaje natural una vez verificado el flujo real. La aplicación aplicará los filtros y preparará la respuesta a partir de las actividades obtenidas.

## Configuración

El piloto guardará solo el nombre de la persona titular en `config/profiles.yml`, que queda fuera de Git. El [perfil de ejemplo](config/profiles.example.yml) muestra el modelo general con datos ficticios. La [política del piloto](docs/dpia.md#piloto-personal) detalla el acceso, la retirada del nombre y las comprobaciones previas al uso real. La [política de búsqueda](config/search_policy.yml) recoge las fuentes iniciales, los campos requeridos y el orden de los criterios.

Los secretos del bot se configurarán mediante variables de entorno. Para desarrollo local, el archivo `.env` está excluido de Git.

## Estado

La implementación está pendiente. La [hoja de ruta](docs/ROADMAP.md) detalla el orden de entrega y la [arquitectura](docs/ARCHITECTURE.md) describe cómo se conectarán los componentes.
