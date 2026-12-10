# Línea base de la búsqueda semanal

La tarea programada de Codex sirve de referencia para validar el resumen del piloto de Telegram y orientar el inventario de fuentes. Esta línea base recoge lo que indican las instrucciones y el formato de una ejecución observada, a partir de evidencia desidentificada. El piloto de Telegram seguirá su propio flujo de búsqueda y envío. [Plan de entrega del piloto](ROADMAP.md).

## Instrucciones de la tarea de Codex

- **Frecuencia y periodo.** La tarea se ejecuta los lunes y jueves y busca actividades para la semana y el fin de semana. La evidencia disponible no precisa la hora de ejecución ni las fechas de inicio y fin que usa cada ejecución.
- **Zonas.** La búsqueda prioriza Valdebebas, Hortaleza y Sanchinarro, en ese orden. Se amplía al centro de Madrid si faltan opciones cercanas de interés.
- **Filtros y selección.** Busca cuentacuentos, teatro infantil, títeres, magia, talleres, juegos y otros eventos familiares compatibles con la edad preescolar dentro del periodo y las zonas de búsqueda. Para incluir una actividad en el calendario principal, la fuente debe respaldar la edad, la fecha y la hora. Las actividades ya comunicadas quedan fuera.
- **Fichas y lagunas.** Cada ficha recoge fecha y hora, lugar, edad, precio, inscripción o condiciones y enlace a la fuente. Los datos opcionales que la fuente no permite verificar se indican como «sin confirmar». Si la búsqueda no encuentra novedades compatibles y verificadas, la salida resume las fuentes comprobadas y la programación pendiente o incompleta.

## Formato observado en una salida de Codex

La salida observada estaba en ruso. Incluía una introducción breve, grupos por zona, una ficha por actividad, una recomendación final y enlaces a las fuentes.

## Fuentes citadas en la evidencia

Las observaciones citan bibliotecas de Valdebebas, el Centro Cultural Sanchinarro, la programación infantil oficial del Ayuntamiento de Madrid y del distrito de Hortaleza, otros centros culturales y fuentes locales con enlace verificable. Queda por confirmar cuáles de estas fuentes figuraban en las instrucciones y cuáles se consultaron en la ejecución observada.

## Política prevista para el bot

El piloto enviará un resumen en español cada viernes por Telegram. Su política prioriza las agendas oficiales y las fuentes primarias verificables. El bot filtrará según el perfil privado, descartará actividades caducadas o canceladas, unificará duplicados y evitará repetir envíos salvo que cambie información relevante. Consultará las fuentes comerciales como último recurso y ordenará sus actividades compatibles con el presupuesto después de las opciones públicas. En esa política, la hora de inicio figura entre los campos preferidos. [Política de búsqueda](../config/search_policy.yml).

## Ejemplos sintéticos

Las actividades, las consultas a las agendas y el enlace de ejemplo son ficticios. La ventana ilustrada va del 10 al 16 de diciembre de 2029.

### Actividad aceptada y dato opcional sin confirmar

**Valdebebas · Cuentacuentos «La maleta de las nubes»**

Sábado 15 de diciembre, a las 11:00, en la sala familiar de la Biblioteca del Olmo. Para público de 3 a 5 años. Gratuito. Inscripción sin confirmar. [Ficha ficticia](https://example.org/actividades/maleta-de-las-nubes).

La ficha ilustra una actividad dentro de la ventana y de la zona prioritaria. La fuente del ejemplo respalda fecha, hora y edad. La actividad puede incluirse con la inscripción indicada como sin confirmar.

### Actividad descartada

El taller de títeres «Sombras de cartón» figura en una agenda ficticia de Hortaleza el 16 de diciembre para público de 3 a 5 años. La agenda no publica la hora. La falta de un horario verificable deja el taller fuera del calendario principal.

### Salida sin novedades

> Del 10 al 16 de diciembre no se han verificado actividades nuevas compatibles. Se revisaron las agendas de bibliotecas de Valdebebas, del Centro Cultural Sanchinarro y la programación infantil municipal de Hortaleza y del centro de Madrid. Sigue pendiente el horario de un taller en Hortaleza y el Centro Cultural Sanchinarro aún no ha publicado su programación del fin de semana.

El mensaje identifica las fuentes comprobadas y las lagunas que siguen abiertas. La salida mantiene fuera las actividades ya comunicadas.

## Lista de comparación del piloto

La [guía de operación](operations.md#lista-de-comprobación-del-primer-resumen-frente-a-codex) resume esta lista para aplicarla al primer resumen real.

- [ ] Fijar para ambos resúmenes la misma ventana con fechas de inicio y fin y los mismos filtros de zona, edad, tipos de actividad y presupuesto cuando corresponda. Aplicar el mismo criterio de partida para las actividades ya comunicadas. Registrar los parámetros comunes sin copiar datos del perfil.
- [ ] Comparar la cobertura de fuentes y actividades. Registrar las fuentes comprobadas, las pendientes o incompletas y las actividades presentes en ambos resúmenes o solo en uno.
- [ ] Comprobar la adecuación a los filtros y las reglas de selección. Revisar fecha, hora, lugar, edad, precio, duplicados, actividades ya comunicadas y datos sin confirmar. Anotar los motivos de descarte que se puedan verificar.
- [ ] Abrir los enlaces y comprobar que llevan a la actividad o a la agenda que respalda la ficha. Registrar los enlaces ausentes, inaccesibles o que apuntan a otra actividad.
- [ ] Comparar la legibilidad y el orden de las fichas, sus campos y la presentación de los datos sin confirmar. Si no hay novedades, comprobar que el resumen identifica las fuentes revisadas y las lagunas abiertas.
- [ ] Registrar el resultado de cada criterio con lo que muestra Codex, lo que muestra Telegram, la coincidencia o diferencia y su evidencia. En el repositorio y en los materiales de revisión, usar referencias públicas desvinculadas del perfil y ejemplos ficticios. Excluir perfiles, identificadores, credenciales y resultados reales de la familia.
