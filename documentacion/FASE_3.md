# Fase 3: plan y seguimiento

Fecha de inicio de este registro: 26 de noviembre de 2026.
Referencia: los dos PDF de esta carpeta. Versión base: commit `f778f36`, «Fase dos entregada».

## Criterios de evaluación

| Criterio | Peso | Evidencia necesaria |
| --- | --- | --- |
| GitHub como control de versiones | 10 % | Repositorio e historial de cambios verificables |
| Interfaces amigables y responsivas | 10 % | Recorrido de todas las pantallas en escritorio y móvil |
| Aplicación finalizada sin errores | 30 % | Demostración completa y resultados de pruebas |
| Clases, objetos, funciones y MVC | 10 % | Explicación de la arquitectura y su relación con el código |
| Captura y validación de datos | 15 % | Pruebas de entradas inválidas y mensajes comprensibles |
| Scrum con Trello | 25 % | Backlog, sprints, historias, estimaciones y burndown |

La presentación es grupal y la defensa individual. Los archivos se entregan comprimidos en ZIP o RAR.

## Incremento 1: arranque y correcciones comprobadas

- Archivo de arranque y dependencias reproducibles.
- Inicialización del esquema sin restablecer usuarios ni contraseñas existentes.
- Contraseñas con hash y migración de cuentas heredadas al iniciar sesión.
- Cierre de conexiones SQLite después de confirmar o revertir transacciones.
- Conservación del modo de edición y los valores del formulario al rechazar un producto.
- Mensaje comprensible al intentar crear un código de producto duplicado.
- Diez pruebas automatizadas aprobadas con Python 3.14.3. Incluyen compras, recepción única, ventas atómicas, stock insuficiente, CSRF, autenticación y regresiones.
- Arranque real comprobado desde otro directorio en un puerto local temporal: acceso y 14 pantallas respondieron HTTP 200 con una copia de la base recibida. Se conservaron los 32 productos, 11 compras, 13 ventas y 56 movimientos. Esto comprueba respuestas del servidor, no reemplaza la revisión visual de las pantallas.

Existe una advertencia de deprecación de Starlette sobre su cliente de pruebas HTTPX; no afecta los diez resultados, pero se revisará al actualizar dependencias.

## Product backlog propuesto

Las estimaciones son propuestas iniciales en puntos, no horas ni evidencia histórica de trabajo. El equipo debe confirmar responsables, capacidad y fechas. No existe todavía un tablero Trello ni un burndown real.

| ID | Historia de usuario | Puntos | Criterio de aceptación | Estado |
| --- | --- | --- | --- | --- |
| HU-01 | Como integrante, quiero instalar e iniciar el sistema para demostrarlo en otro equipo. | 3 | Instalación documentada, arranque y acceso sin borrar datos existentes. | Implementada; validación en otro equipo pendiente |
| HU-02 | Como administrador, quiero acceder conservando mis credenciales y mis datos. | 3 | Contraseñas con hash, migración heredada y reinicios sin restablecer la cuenta. | Pruebas aprobadas |
| HU-03 | Como administrador, quiero corregir productos con mensajes claros y sin perder la edición. | 2 | Duplicados e importes inválidos rechazados; reintento actualiza el mismo producto. | Pruebas aprobadas |
| HU-04 | Como usuario, quiero formularios que expliquen datos inválidos. | 5 | Revisar campos vacíos, tipos, longitudes, correos y referencias en cada módulo; sin errores técnicos visibles. | Pendiente |
| HU-05 | Como usuario, quiero operar desde móvil y escritorio. | 5 | Navegación, formularios y tablas utilizables a 390 y 1366 píxeles; evidencias por pantalla. | Pendiente |
| HU-06 | Como responsable, quiero permisos coherentes con cada rol. | 3 | Menú y acciones concordantes para administrador, compras, bodega, vendedor y gerencia. | Pendiente |
| HU-07 | Como equipo, queremos explicar la arquitectura y los diagramas de la solución. | 5 | Revisar UML previo y documentar componentes, clases/objetos y responsabilidades reales; completar separación si corresponde. | Pendiente; falta documento anterior |
| HU-08 | Como equipo, queremos gestionar avances en Trello. | 3 | Tablero con backlog, historias, estimaciones, responsables y sprints reales. | Pendiente de crear/conectar Trello |
| HU-09 | Como equipo, queremos mostrar el progreso con un burndown verificable. | 2 | Registrar puntos restantes en cada corte real; no inventar fechas ni cierres pasados. | Pendiente de seguimiento |
| HU-10 | Como expositor, quiero demostrar el circuito completo y entregar el proyecto. | 3 | Catálogos, productos, compra, recepción, venta e inventario; guion, evidencias y ZIP comprobado. | Pendiente |

## Sprints propuestos

1. **Base ejecutable y correcciones:** HU-01 a HU-03. Implementación inicial realizada en este incremento; registrar el estado real al crear Trello.
2. **Validación, permisos e interfaces:** HU-04 a HU-06.
3. **Arquitectura, evidencias y defensa:** HU-07 y HU-10. HU-08 y HU-09 acompañan la gestión desde que se cree el tablero.

Esta agrupación no demuestra que se hayan realizado sprints previamente. La rúbrica indica entrega el 26 de noviembre; las fechas y el alcance que aún pueda presentar el equipo deben confirmarse.

## Preparación del tablero

Nombre sugerido: Comercial Las Palmas - Fase 3. Listas: Product backlog, Sprint backlog, En curso, En revisión y Terminado. Cada tarjeta debe incluir ID, historia, criterios, estimación, responsable y enlace al commit o evidencia. Mover a Terminado solo después de validar los criterios.

Para el burndown, fijar el alcance al iniciar el sprint y anotar fecha, puntos totales, restantes y cambios de alcance. Con un solo corte no se puede afirmar una tendencia de avance. No se generó una gráfica ficticia.

## Pendientes para considerar finalizada la entrega

- Validar visualmente todos los flujos y los cinco roles.
- Completar Trello y conservar evidencias reales del seguimiento.
- Recuperar/revisar UML y documentación anteriores.
- Comprobar instalación en un segundo equipo y preparar el paquete final.
- Practicar la defensa individual de decisiones, validaciones, transacciones y control de versiones.
