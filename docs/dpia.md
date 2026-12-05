<!-- setup-compliance sha256=dbbbeff912d18435f6fb8148dab0c14802ff58c15c963d60502866b1875eabad -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-04.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** personas adultas usuarias y sus hijos, incluidos menores de 14 años.
- **Categorías especiales:** no se solicitan ni almacenan categorías especiales del artículo 9 del RGPD.
- **Estado de la DPIA:** pendiente.

Fuente: docs/CONSTITUTION.md, sección «Datos personales»

## 1. Descripción del tratamiento y sus fines

El bot tratará el identificador necesario para mantener la conversación de Telegram, ciudad, zonas de búsqueda, edades infantiles, fechas, presupuesto, intereses e historial de actividades ya enviadas. Los datos se usarán para buscar, filtrar, ordenar y entregar recomendaciones culturales, evitar repeticiones y enviar avisos solicitados. Los perfiles y el historial se conservarán mientras estén activos y se eliminarán tras una solicitud válida o doce meses de inactividad.

Las fuentes de actividades son agendas públicas y verificables. Para interpretar consultas, Groq recibirá una frase de búsqueda minimizada tras una revisión local de los campos que pueden salir. Para redactar explicaciones, recibirá únicamente hechos autorizados de actividades públicas. El nombre, los identificadores de Telegram, las direcciones privadas, el perfil completo y el historial se mantienen fuera de ambas solicitudes.

Fuente: README.md; docs/ROADMAP.md; config/profiles.example.yml; config/search_policy.yml; entrevista (2026-12-04)

## 2. Necesidad y proporcionalidad

La finalidad exige conocer un área aproximada, la edad o franja de edad, las fechas, el presupuesto y los intereses. No necesita el nombre real del menor, su dirección exacta ni categorías especiales. El plazo propuesto es la vida activa del perfil, con eliminación automática tras doce meses de inactividad.

> **Hueco:** determinar y documentar la base jurídica de cada tratamiento antes de recoger datos; si se elige el consentimiento, definir su prueba, retirada y, cuando corresponda, la intervención de quien ejerza la patria potestad o tutela.

Fuente: docs/CONSTITUTION.md, secciones «Principios» y «Datos personales»; entrevista (2026-12-04)

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger datos familiares que no sean necesarios o conservarlos más tiempo del previsto. | Media | Media | DP-01; RGPD 5 |
| Tratar datos de menores sin una base o intervención adulta adecuadas. | Media | Alta | DP-04; RGPD 8, LOPDGDD 7 y 92 |
| No explicar con claridad el tratamiento al iniciar el bot. | Media | Media | DP-06; RGPD 12-14, LOPDGDD 11 |
| No poder atender acceso, rectificación, supresión, limitación, portabilidad u oposición. | Media | Media | DP-07; RGPD 15-21 |
| Enviar a Telegram, Groq o al alojamiento más datos de los necesarios. | Media | Alta | DP-10; RGPD 28, LOPDGDD 28 |
| Exponer perfiles, identificadores, tokens o preferencias en registros, errores o accesos no autorizados. | Media | Alta | DP-11; RGPD 32, LOPDGDD 5 |
| No detectar, evaluar o documentar una brecha con tiempo suficiente. | Media | Alta | DP-12; RGPD 33-34 |
| Suprimir o rectificar datos sin aplicar el bloqueo exigible. | Baja | Media | DP-13; LOPDGDD 32 |
| Ampliar el sistema a tratamiento a gran escala de datos de menores sin revisar la DPIA. | Baja | Alta | DP-14; RGPD 35 |

Fuente: docs/CONSTITUTION.md; README.md; data-protection-guideline, checklist v0.1.0; entrevista (2026-12-04)

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Recogida o conservación excesivas | Limitar el perfil a los campos necesarios, justificar cada campo y borrar tras doce meses de inactividad. | Pendiente de implementación |
| Tratamiento de datos de menores | Dirigir el alta a una persona adulta y definir el flujo aplicable si la base jurídica es el consentimiento. | Pendiente de decidir la base jurídica |
| Falta de información | Mostrar información básica de privacidad durante el alta y enlazar la información completa. | Pendiente de implementación |
| Ejercicio de derechos | Crear una vía para exportar, rectificar, borrar, limitar y oponerse al tratamiento. | Pendiente de implementación |
| Terceros con datos excesivos | Documentar Telegram, Groq y el alojamiento. Revisar las condiciones aplicables y limitar los campos por integración. | Pendiente de revisar proveedores y configurar las integraciones |
| Exposición o acceso no autorizado | TLS, secretos fuera de Git, acceso mínimo, cifrado del almacenamiento y registros sin datos personales. | Parcial: secretos fuera de Git ya documentado |
| Brechas | Registrar accesos e incidentes sin copiar datos personales y definir evaluación y notificación. | Pendiente de implementación |
| Supresión y rectificación | Diseñar bloqueo con plazo y destrucción posterior cuando sea jurídicamente exigible. | Pendiente de análisis |
| Cambio de escala o finalidad | Revisar la DPIA antes de ampliar usuarios, datos, fuentes personales o decisiones sobre personas. | Pendiente |

Fuente: docs/CONSTITUTION.md, sección «Principios»; README.md; docs/ROADMAP.md; data-protection-guideline, checklist v0.1.0; entrevista (2026-12-04)

> **Hueco:** revisar condiciones, región de tratamiento y controles de retención de Groq antes de activar la interpretación externa de consultas.

## Registro local de trazas

- **Monitoreo local de trazas:** no configurado.
- **Dónde se guardan:** no aplica mientras no se active.
- **Retención documentada:** no existe para trazas porque no hay una solución declarada.
- **Ámbito y acceso:** por decidir si se activa monitoreo.

Fuente: entrevista (2026-12-04)

> **Hueco:** definir contenido, ubicación, acceso y retención antes de activar cualquier registro local de trazas.

## Revisión

La persona responsable del proyecto revisará esta evaluación antes del primer despliegue con familias y cuando cambien la finalidad, las categorías de datos, los destinatarios, el proveedor de IA, la escala o las decisiones automatizadas.

Fuente: entrevista (2026-12-04)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
