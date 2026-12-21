# Plan de trabajo y seguimiento — Método Productivo

## Corte operativo y ruta al 18 de enero de 2027 — 14 de diciembre de 2026

**Escenario objetivo:** portal, Admin y tienda comercial operativos; la apertura únicamente informativa es contingencia ante un bloqueante real. La integración funcional y normalización operativa local fueron aceptadas por el promotor con reservas. El 14-dic aceptó Home, calculadora de cuatro escenarios, Check y PDF, Excel gratuito, contenidos, contacto, administración y dos compras Stripe TEST por 398.00 MXN agregados. La segunda tuvo webhook auténtico; la primera requirió conciliación posterior con Finance. Véase la [matriz de aceptación](MP-INT-02_IMPLEMENTACION_LOCAL_2026-11-26.md#aceptación-operativa-del-promotor--14-de-diciembre-de-2026). No hubo ingreso real ni habilitación LIVE.

| Secuencia indispensable | Criterio de salida | Responsable sugerido | Estado |
| --- | --- | --- | --- |
| Corrección y homologación visual | Selección expresa de variantes, revisión de portal/Admin/tienda en escritorio y móvil, aceptación del promotor | Diseño, producto y desarrollo | [Inventario principal concluido en local, 25/25](#evidencia-de-ch-05). El 15-dic-2026 concluyó la implementación y aceptación de los [siete prototipos aprobados de v1.6 (HV-01 a HV-07)](#matriz-de-homologación-visual). Ese día el promotor también aceptó [HV-08.01 · TI-01](#evidencia-de-hv-0801), [HV-08.02 · TI-02](#evidencia-de-hv-0802) y [HV-08.04 · TI-04](#evidencia-de-hv-0804). UAT-05 sigue abierta para los entregables complementarios |
| Estabilidad operativa | Causa o contención verificable del error de E/S, monitoreo y recuperación reproducible | Infraestructura y operación | Pendiente; paralelo a visual si el entorno sigue estable |
| Staging O-02 y servicios externos | Dominio/TLS, Cloud Run/SQL, almacenamiento privado, correo, secretos, migración controlada, reversión y observabilidad aceptados | Infraestructura, seguridad y promotor | Pendiente; bloquea lanzamiento |
| Aceptación comercial en staging | Móvil físico, transición y cese de polling, reenvío auténtico duplicado, perfiles/permisos, excepciones financieras y entrega de archivo válido | QA, finanzas, seguridad y promotor | Pendiente; bloquea cobros LIVE |
| Gate jurídico y comercial | Avisos/retención, fiscalidad, soporte, productos/precios, política de vigencia y autorización LIVE expresas. [PU-11 · Aceptación versionada, reembolsos y CFDI](O-02_PREPARACION_STAGING.md#pu-11--ruta-crítica-del-candidato-comercial) | Promotor, jurídico, finanzas y operación | Pendiente; bloquea lanzamiento comercial |
| Corte de lanzamiento | CI del SHA candidato, humo de portal/Admin/compra/entrega, respaldo y plan de incidente, aceptación conjunta | Producto, QA y operación | Pendiente |

**Resolución del promotor sobre UAT-06:** cerrada por falta de evidencia de exposición del secreto Stripe TEST. No hay incidente acreditado, rotación extraordinaria, acción correctiva ni impacto en ruta crítica por esta observación. Pueden mantenerse sin intervención especial los controles ordinarios de firma y credenciales previstos para staging y producción. La viabilidad del 18-ene-2027 sigue **condicionada por los demás gates**: infraestructura, privacidad, comercio, staging, correo/archivo productivos, aceptación de pago y entrega y autorización LIVE. Pueden diferirse las variantes visuales no seleccionadas, mejoras cosméticas no críticas, pruebas de espera real de 14 días y ampliaciones editoriales que no afecten contenido aprobado. Este corte no inicia ninguna corrección.

## Matriz de homologación visual

**Criterio transversal de aceptación desde el 18-dic-2026.** Además de la fidelidad al prototipo individual, comparar la jerarquía, los colores, la tipografía, los espaciados, la alineación y la adaptación móvil con las pantallas aceptadas de la misma familia. Documentar el propósito funcional de cada excepción. Se aplica a las siguientes intervenciones sin reabrir cierres previos.

| Alcance | Implementación y aceptación del promotor | Seguimiento |
|---|---|---|
| HV-01 · PU-01 · Home V04-E | **E1 · Implementada y aceptada definitivamente el 14-dic-2026** | Cerrada por visto bueno expreso del promotor |
| HV-01 · Cabecera, logotipo, navegación, pie e Inter | **E1 · Aceptados el 14-dic-2026** en el alcance compartido de Home | Se conserva la presentación interior de las demás vistas |
| HV-02 · PU-02 · Acerca de V03-E | **E1 · Implementada y aceptada definitivamente el 14-dic-2026** | [Cerrada por visto bueno expreso del promotor](#evidencia-de-hv-02) |
| HV-03 · PU-03 · Herramientas V04-E | **E1 · Implementada y aceptada definitivamente el 14-dic-2026** | [Cerrada por visto bueno expreso del promotor](#evidencia-de-hv-03) |
| HV-04 · PU-05 · Recursos V03-E | **E1 · Implementada y aceptada definitivamente el 14-dic-2026** | [Cerrada sin reservas por el promotor](#evidencia-de-hv-04) |
| HV-05 · PU-06 · Contenidos V03-E | **E1 · Implementada y aceptada definitivamente el 14-dic-2026** | [Cerrada sin reservas por el promotor](#evidencia-de-hv-05) |
| HV-06 · PU-09 · Contacto V03-E | **E1 · Implementada y aceptada definitivamente el 14-dic-2026** | [Cerrada sin reservas por el promotor](#evidencia-de-hv-06) |
| HV-07 · PU-04 · Punto de equilibrio V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Cerrada sin reservas por el promotor](#evidencia-de-hv-07) |
| HV-08.01 · TI-01 · Catálogo de Tienda V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Cerrada sin reservas por el promotor](#evidencia-de-hv-0801) |
| HV-08.02 · TI-02 · Ficha del producto V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Cerrada sin reservas por el promotor](#evidencia-de-hv-0802) |
| HV-08.03 · TI-03 · Contingencias de compra V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Aceptación de TI-03](#evidencia-de-hv-0803) y [cierre de HV-08](#cierre-de-hv-08) |
| HV-08.04 · TI-04 · Estado del pedido V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Cierre visual aceptado por el promotor](#evidencia-de-hv-0804). [Transición local acreditada posteriormente por el promotor](#evidencia-operativa-de-uat-03-y-decisión-sobre-ti-03) |
| HV-08.05 · TI-05 · Acceso y descarga V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Aceptación visual y funcional de TI-05](#evidencia-de-hv-0805) |
| HV-08.06 · TI-06 · Recuperación de compras V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Aceptación de TI-06](#evidencia-de-hv-0806) |
| HV-09 · PU-07 · Detalle de artículo V03-E | **E1 · Implementada y aceptada definitivamente el 15-dic-2026** | [Aceptación de PU-07](#evidencia-de-hv-09) · [HV-09-A01 aceptado y cerrado el 18-dic-2026](#hv-09-a01) |
| HV-10 · PU-08 · Catálogo de videos V03-E | **E1 · Implementada y aceptada definitivamente el 18-dic-2026** | [Evidencia de PU-08](#evidencia-de-hv-10). UAT-05 abierta |
| HV-11.01 · RE-01 · Mapa de Caja PyME V03-E | **E1 · Implementada y aceptada definitivamente el 18-dic-2026** | [Aceptación de RE-01](#evidencia-de-hv-1101). UAT-05 abierta |
| HV-11.02 · RE-02 · Confirmación de solicitud V03-E | **E1 · Implementada y aceptada definitivamente el 18-dic-2026** | [Aceptación de RE-02](#evidencia-de-hv-1102). UAT-05 abierta |
| HV-11.03 · RE-03 · Acceso privado y descarga V03-E | **E1 · Implementada y aceptada definitivamente el 18-dic-2026** | [Aceptación de RE-03](#evidencia-de-hv-1103) y [cierre de HV-11](#cierre-de-hv-11) |
| HV-12.01 · PU-10 · Aviso de privacidad V03-E | **E1 · Implementada y aceptada definitivamente el 18-dic-2026** | [Aceptación de PU-10](#evidencia-de-hv-1201). D-06 pendiente |
| HV-12.02 · PU-11 · Términos de uso y compra V03-E | **E1 · Implementada y aceptada en local el 18-dic-2026** | [Evidencia y límites](#evidencia-de-hv-1202). D-06 y requisitos comerciales abiertos |
| CH-01 · Entrada de Check PyME V04-E | **E1 · Implementada y aceptada definitivamente en local** | [Evidencia de CH-01](#evidencia-de-ch-01). UAT-05 abierta |
| CH-02 · Cuestionario de Check PyME V04-E | **E1 · Implementada y aceptada definitivamente en local** | [Evidencia de CH-02](#evidencia-de-ch-02) |
| CH-03 · Captura de datos y consentimientos V05-E | **E1 · Implementada y aceptada definitivamente en local** | [Evidencia de CH-03](#evidencia-de-ch-03) |
| CH-04 · Resultado e informe V04-E | **E1 · Implementada y aceptada definitivamente en local** | [Evidencia de CH-04](#evidencia-de-ch-04) |
| CH-05 · Contexto vencido o inválido V04-E | **E1 · Implementada y aceptada definitivamente en local** | [Evidencia de CH-05](#evidencia-de-ch-05) |
| Admin, correos, PDF y errores generales | Fuera de los cierres HV-01 a HV-12.02 | UAT-05 abierta para los elementos complementarios, incluido Admin (OBS-07) |

### Evidencia de HV-01

El promotor otorgó el visto bueno definitivo a la implementación el 14 de diciembre de 2026. La referencia es DV-D01 del 30-nov-2026, línea visual v1.6, archivo `MP_Home_V04-E.html` con SHA-256 `1d03b7dd3d974285b8671b75b2b6906da7d78d09d5653aa0f243efc7aace44c9`. Base funcional `14a90453bec1c3a09f286e60d789af8684b37155`, entorno local `mpint02integration` en el puerto 8777.

| Ventana en Chrome | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Captura](../qa_artifacts/hv01-home-1365x900.png) | [Completa](../qa_artifacts/hv01-home-1365x900-full.png) |
| 390 × 844 | [Captura](../qa_artifacts/hv01-home-390x844.png) | [Completa](../qa_artifacts/hv01-home-390x844-full.png) |
| 369 × 545 | [Captura](../qa_artifacts/hv01-home-369x545.png) | [Completa](../qa_artifacts/hv01-home-369x545-full.png) |

Se conservan los resultados de la implementación sin repetir pruebas en el cierre.

- Las tres ventanas anteriores y los anchos 760, 761, 850, 851, 1050 y 1051 px a 900 px de alto coincidieron píxel por píxel con V04-E usando Inter y el logo locales en ambas versiones. No hubo desbordamiento horizontal. Los tamaños móviles se emularon en Chrome.
- Los 23 enlaces mostraron foco por teclado. Se verificaron enlaces extendidos, hover y movimiento reducido. Los seis CTA respondieron HTTP 200 y la analítica HTTP 204 para `check` (dos enlaces), `content`, `tools`, `resources` y `store`.
- Se comprobaron 13 rutas públicas a 369, 390 y 1365 px sin desbordamiento. Pasaron 10 de 10 pruebas focalizadas de Django en SQLite en memoria. La captura del Check sigue siendo obligatoria.

### Evidencia de HV-02

El 14 de diciembre de 2026 el promotor otorgó su visto bueno definitivo a Acerca de V03-E (PU-02). Aceptó conservar el interlineado de los títulos del pie de HV-01 (1.15 frente a 1.12 del prototipo) y la composición sin fotografía del fundador. Ambas decisiones quedan cerradas sin acciones pendientes.

Referencia DV-D02 del 30-nov-2026, línea visual v1.6. SHA-256 verificado de `MP_About_V03-E.html` en la integración `63353b7408764d21b422bbed5d01bd82157f7d133d2346e4d771abc782738a97`. Base `eaca07798ebaa5d9571a48e3cca7e0ccd2a31ec7`, entorno local `mpint02integration`, ruta `/acerca/`.

| Ventana en Chrome | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Captura](../qa_artifacts/hv02-about-1365x900.png) | [Completa](../qa_artifacts/hv02-about-1365x900-full.png) |
| 390 × 844 | [Captura](../qa_artifacts/hv02-about-390x844.png) | [Completa](../qa_artifacts/hv02-about-390x844-full.png) |
| 369 × 545 | [Captura](../qa_artifacts/hv02-about-369x545.png) | [Completa](../qa_artifacts/hv02-about-369x545-full.png) |

Resultados conservados de la integración, sin repetir pruebas locales durante el cierre.

- La cabecera y el contenido hasta el pie coincidieron píxel por píxel con la referencia usando los recursos locales en ambas versiones. No hubo desbordamiento horizontal en las tres ventanas anteriores ni a 760, 761, 850, 851, 1050 y 1051 px de ancho por 900 px de alto. Las vistas móviles se emularon en Chrome.
- Los 22 enlaces mostraron foco visible por teclado. Se verificaron el salto al contenido, las tarjetas con enlace extendido, el movimiento reducido y las cinco rutas del contenido (HTTP 200).
- Pasaron 4 de 4 pruebas focalizadas de Django en SQLite en memoria. Las tres capturas completas de Home coincidieron con las aceptadas en HV-01. Los componentes compartidos permanecen intactos.

### Evidencia de HV-03

El 14 de diciembre de 2026 el promotor otorgó su visto bueno definitivo a Herramientas V04-E (PU-03). Aceptó expresamente la imagen real de Inflación Copilot MX, el pie de página de HV-01, el indicador activo de Herramientas (`aria-current="location"` con subrayado verde) y la conservación de los destinos funcionales y componentes compartidos.

La referencia es DV-D03 de la línea visual v1.6. La huella SHA-256 de `MP_Tools_V04-E.html` verificada durante la integración fue `1725ab69ed4e246fd55656b0dee758fcef3e913545bc51e502ff3186dc7c4efd`. Base `a0a052d2fd7a9de39a99169bc4664886da29f39e`, entorno local `mpint02integration`, ruta `/herramientas/`.

| Ventana en Chrome | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Captura](../qa_artifacts/hv03-tools-1365x900.png) | [Completa](../qa_artifacts/hv03-tools-1365x900-full.png) |
| 390 × 844 | [Captura](../qa_artifacts/hv03-tools-390x844.png) | [Completa](../qa_artifacts/hv03-tools-390x844-full.png) |
| 369 × 545 | [Captura](../qa_artifacts/hv03-tools-369x545.png) | [Completa](../qa_artifacts/hv03-tools-369x545-full.png) |

Se conservan los resultados de la integración sin repetir pruebas locales durante el cierre.

- La cabecera y el contenido hasta el pie coincidieron píxel por píxel con V04-E, excluyendo el recuadro de la imagen real de Copilot. Su posición y tamaño coincidieron con el marcador del prototipo. No hubo desbordamiento en las tres ventanas anteriores ni a 760, 761, 850, 851, 1050 y 1051 px de ancho por 900 px de alto. Las vistas móviles se emularon en Chrome.
- Se verificaron el foco de los 21 enlaces por teclado, los estados al pasar el puntero y el movimiento reducido. La calculadora (`/herramientas/punto-de-equilibrio/`), [Inflación Copilot MX](https://fluted-oath-477301-c1.web.app/) y Check PyME (`/check-pyme/`) respondieron HTTP 200. Copilot abrió en otra pestaña con `noopener noreferrer`.
- Pasaron 7 de 7 pruebas focalizadas de Django en SQLite en memoria. Home y Acerca de coincidieron con sus capturas aceptadas en los tres tamaños. Contenidos conservó la variante editorial de Copilot sin cargar `tools.css`.

### Evidencia de HV-04

El 14 de diciembre de 2026 el promotor otorgó su visto bueno definitivo a Recursos V03-E (PU-05). Aceptó la corrección de la inconsistencia CSS del prototipo para mantener visible «Conocer el recurso» en los estados disponible y pruebas. Aceptó también la presentación de los tres estados, la conservación de los componentes compartidos y la adaptación del contexto de presentación de Recursos en `core/views.py`. El almacenamiento determina la disponibilidad. Cuando falta el archivo, la ficha muestra «Ver información del recurso».

Referencia DV-D04 de la línea visual v1.6. SHA-256 de `MP_Resources_V03-E.html` verificado durante la integración `837125f0724e5ddd7720baefb56cbb9a8a57b3acf976d4afa89af215e092a6b4`. Base `eafd468362921a048e12b413703f754a3ea9185a`, entorno local `mpint02integration`, ruta `/recursos/`.

| Ventana en Chrome · archivo disponible para pruebas | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Captura](../qa_artifacts/hv04-resources-1365x900.png) | [Completa](../qa_artifacts/hv04-resources-1365x900-full.png) |
| 390 × 844 | [Captura](../qa_artifacts/hv04-resources-390x844.png) | [Completa](../qa_artifacts/hv04-resources-390x844-full.png) |
| 369 × 545 | [Captura](../qa_artifacts/hv04-resources-369x545.png) | [Completa](../qa_artifacts/hv04-resources-369x545-full.png) |

Se conservan las capturas a 390 × 844 de las variantes [disponible](../qa_artifacts/hv04-resources-available-390x844-full.png) y [temporalmente no disponible](../qa_artifacts/hv04-resources-unavailable-390x844-full.png), renderizadas en memoria. Resultados de la integración sin repetir pruebas locales durante el cierre.

- La cabecera y el contenido hasta el pie coincidieron con V03-E tras retirar el selector de simulación y corregir la visibilidad del CTA en la comparación en memoria. Los tres estados se verificaron sin desbordamiento en las tres ventanas indicadas y a 760, 761, 850, 851, 1050 y 1051 px de ancho por 900 px de alto. Las vistas móviles se emularon en Chrome.
- Se verificaron los 21 enlaces por teclado, el foco, los estados al pasar el puntero y el movimiento reducido. Los enlaces al Mapa de Caja PyME, Check PyME y Tienda respondieron HTTP 200 por GET. No se solicitaron recursos ni se descargó el Excel.
- Pasaron 4 de 4 pruebas focalizadas de Django con SQLite en memoria. Home, Acerca de y Herramientas coincidieron con sus capturas aceptadas en los tres tamaños.

RE-01, RE-02 y RE-03 quedan pendientes de homologación independiente dentro de UAT-05, sin constituir una reserva de HV-04.

### Evidencia de HV-05

El 14 de diciembre de 2026 el promotor otorgó su visto bueno definitivo a Contenidos V03-E (PU-06). Aceptó el catálogo dinámico de artículos y videos, los cuatro estados editoriales, las adaptaciones funcionales del prototipo y la activación voluntaria de YouTube. También aceptó conservar los componentes compartidos y las reglas de publicación.

La referencia es DV-D05 de la línea visual v1.6. La huella SHA-256 de `MP_Contents_V03-E.html` verificada durante la integración fue `c163dbd9bb02791dccd168b19772f83749b7636919a0c3f07e6f64e572f291ea`. Base `a3cbbff9331eba1919084930c348903c8ddeb3c7`, entorno local `mpint02integration`, ruta `/blog/`.

| Chrome · dos artículos y dos videos publicados | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Captura](../qa_artifacts/hv05-blog-1365x900.png) | [Completa](../qa_artifacts/hv05-blog-1365x900-full.png) |
| 390 × 844 | [Captura](../qa_artifacts/hv05-blog-390x844.png) | [Completa](../qa_artifacts/hv05-blog-390x844-full.png) |
| 369 × 545 | [Captura](../qa_artifacts/hv05-blog-369x545.png) | [Completa](../qa_artifacts/hv05-blog-369x545-full.png) |

Las capturas de [solo artículos](../qa_artifacts/hv05-blog-articles-390x844-full.png), [solo videos](../qa_artifacts/hv05-blog-videos-390x844-full.png) y [sin publicaciones](../qa_artifacts/hv05-blog-empty-390x844-full.png) corresponden a variantes en memoria a 390 × 844. Se conservan los resultados de la integración sin repetir pruebas locales durante el cierre.

- Los cuatro estados coincidieron en los nueve tamaños (36 comparaciones) sin desbordamiento horizontal. Se usaron las tres ventanas indicadas y los anchos 760, 761, 850, 851, 1050 y 1051 px a 900 px de alto. Las vistas móviles se emularon en Chrome.
- La comparación igualó los datos editoriales y retiró los elementos de demostración. Excluyó el pie compartido y los accesos adicionales a YouTube y al catálogo de videos con su aviso de reproducción externa.
- Se verificaron los cinco filtros, las categorías sin resultados, las tarjetas con y sin imagen, el recorte visual a tres líneas y la paginación de 20 registros sintéticos (9, 9 y 2) conservando la categoría. Se comprobó el foco de 31 enlaces por teclado, el paso del puntero y el movimiento reducido.
- Los dos artículos, el catálogo de videos y Copilot respondieron HTTP 200. YouTube se cargó al pulsar Enter, sin solicitudes previas al proveedor. Pasaron 7 de 7 pruebas focalizadas de Django en SQLite en memoria. Las 12 comparaciones de HV-01 a HV-04 coincidieron con sus capturas aceptadas.

PU-07 (detalle de artículo) y PU-08 (catálogo independiente de videos) siguen pendientes de homologación independiente en UAT-05, sin reservas para HV-05.

### Evidencia de HV-06

El 14 de diciembre de 2026 el promotor aceptó definitivamente Contacto V03-E (PU-09). Aceptó los seis estados del formulario, la conservación de las validaciones, los contratos funcionales y los componentes compartidos, y la diferencia de dos píxeles a 760 px sin corrección adicional.

Referencia DV-D06, línea visual v1.6. SHA-256 del prototipo verificado durante la integración `eb72721febd545a45cf8e72e4cade01c0968d705b6491bf700b439659ecb24d1`. Base `8c1ec4bc43763419a6b25dbd300fa6b919ba6ac3`, entorno local `mpint02integration`, ruta `/contacto/`.

| Chrome · formulario inicial | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Captura](../qa_artifacts/hv06-contact-1365x900.png) | [Completa](../qa_artifacts/hv06-contact-1365x900-full.png) |
| 390 × 844 | [Captura](../qa_artifacts/hv06-contact-390x844.png) | [Completa](../qa_artifacts/hv06-contact-390x844-full.png) |
| 369 × 545 | [Captura](../qa_artifacts/hv06-contact-369x545.png) | [Completa](../qa_artifacts/hv06-contact-369x545-full.png) |

Además del estado inicial se documentaron [comentario](../qa_artifacts/hv06-contact-selected-comment.png), [solicitud](../qa_artifacts/hv06-contact-selected-request.png), [campos obligatorios y errores](../qa_artifacts/hv06-contact-blank-390.png), [correo inválido con datos conservados](../qa_artifacts/hv06-contact-invalid-390.png) y confirmación de [comentario](../qa_artifacts/hv06-contact-comment-390.png) o [solicitud](../qa_artifacts/hv06-contact-request-390.png).

Se conservan las verificaciones de la integración sin repetir pruebas locales durante el cierre.

- La comparación inicial hasta el pie compartido coincidió en ocho de nueve tamaños. Solo difirieron dos píxeles de un borde a 760 px. Se revisaron las tres ventanas indicadas y los anchos 760, 761, 850, 851, 1050 y 1051 px a 900 px de alto, sin desbordamiento horizontal. Las vistas móviles se emularon en Chrome.
- Se verificaron Inter y logotipo locales, navegación, privacidad, teclado, foco, enlaces de error, paso del puntero y movimiento reducido. Las 15 comparaciones de HV-01 a HV-05 coincidieron con las capturas aceptadas.
- Pasaron 10 de 10 pruebas focalizadas con SQLite y correo en memoria, incluida la protección CSRF. No se crearon registros operativos ni se enviaron correos reales.

La configuración de notificaciones internas (UAT-02) sigue fuera del alcance de HV-06. UAT-05 permanece abierta para las demás pantallas.

### Evidencia de HV-07

El 15 de diciembre de 2026 el promotor aceptó definitivamente Punto de equilibrio V03-E (PU-04). Aceptó la presentación de los escenarios financieros y estados alternativos, la exclusión de «Usar un ejemplo» (PE-06) y el uso de `break_even.js` para [ocultar el resultado anterior al editar importes](../qa_artifacts/hv07-break-even-stale.png) (PE-03). Se conservaron las fórmulas y validaciones de Django, las reglas de negocio y los componentes compartidos.

Referencia DV-D07 de la línea base v1.6. SHA-256 verificado de `MP_BreakEven_V03-E.html` durante la integración `8868dce50d4061a8aa7ae38ffc1492f77d558852247ae7ca184d5084ccae7c31`. Base `41b1e12a390114b851a63f2b74b07ae33e7e22e4`, entorno `mpint02integration`, ruta `/herramientas/punto-de-equilibrio/`.

| Chrome | Formulario inicial | Resultado ordinario |
|---|---|---|
| 1365 × 900 | [Inicial](../qa_artifacts/hv07-break-even-start-1365x900-full.png) | [Resultado](../qa_artifacts/hv07-break-even-normal-1365x900-full.png) |
| 390 × 844 | [Inicial](../qa_artifacts/hv07-break-even-start-390x844-full.png) | [Resultado](../qa_artifacts/hv07-break-even-normal-390x844-full.png) |
| 369 × 545 | [Inicial](../qa_artifacts/hv07-break-even-start-369x545-full.png) | [Resultado](../qa_artifacts/hv07-break-even-normal-369x545-full.png) |

Se conservan 42 capturas y los resultados de la integración sin repetir pruebas locales al cierre.

- El formulario inicial coincidió en nueve tamaños y el resultado ordinario en siete al igualar datos y explicaciones, excluyendo los controles de laboratorio y el pie compartido. El promotor aceptó sin correcciones las diferencias de 309 píxeles a 850 px y dos a 1050 px.
- El caso ordinario dio 300 unidades y $75,000.00 MXN. El [redondeo](../qa_artifacts/hv07-break-even-rounded-390x844-full.png) dio 301 y $75,250.00 MXN. Con [margen cero](../qa_artifacts/hv07-break-even-zero-390x844-full.png) o [negativo](../qa_artifacts/hv07-break-even-negative-390x844-full.png) las unidades y los ingresos indicaron «No aplica».
- Los diez estados en nueve tamaños no presentaron desbordamiento horizontal. Incluyeron campos inválidos, cifras elevadas, costos fijos cero, costos fijos y margen simultáneamente cero y nueva operación. Se verificaron teclado, foco, puntero, movimiento reducido y recálculo. Coincidieron las 18 capturas de control de HV-01 a HV-06.
- Pasaron 13 de 13 pruebas focalizadas, incluidas las verificaciones de interacción y analítica. Se comprobó además el rechazo sin CSRF. Se usaron respuestas Django con SQLite en memoria y recursos de localhost:8777. Se verificó la redirección local sin abrir una sesión operativa.

Quedan implementados y aceptados los siete prototipos de v1.6. UAT-05 continúa abierta para las demás pantallas y elementos complementarios.

Las secciones siguientes son el plan histórico acumulado; sus estados fechados no sustituyen este corte.

**Actualizado:** 9 de noviembre de 2026 (objetivo comercial de lanzamiento; se conservan los cortes y decisiones anteriores)
**Punto de partida:** bloque local B0 del Check PyME v1.3 y estructura pública del portal pendiente.

**Alcance de este plan:** construir y publicar la plataforma integral de Fase A —contenidos, educación financiera, herramientas, captación y orientación—, completar el Check como componente diferenciador y preparar la tienda de productos digitales propios para el lanzamiento gradual del 18 de enero de 2027, con pagos operativos sujetos a sus decisiones y gates. La Fase C conserva sus dependencias propias.

**Nota de vigencia comercial (9-nov-2026):** el objetivo vigente incluye B-02–B-08 y una tienda con cobro y entrega controlada para el lanzamiento gradual del 18-ene-2027. La secuencia histórica que situaba H6 después de la medición H5 se conserva como antecedente, pero H5 no impide preparar y probar B-02–B-08 en paralelo. La activación LIVE exige aceptación integral de pagos, entrega, privacidad, soporte, operación fiscal e infraestructura, además de autorización expresa. B-01 y su piloto TEST no acreditan esos requisitos. MP-EXT-01 permanece en Fase A; O-02 continúa pendiente de decisiones y despliegue.

## Cómo usar este documento

- Marcar `[x]` solo cuando la actividad cumpla su criterio de aceptación y exista evidencia revisable.
- Registrar en la [bitácora de avances](#bitácora-de-avances) fecha, ID, responsable, resultado y enlace a evidencia. Una tarea iniciada conserva `[ ]` hasta su cierre.
- Actualizar la tabla de hitos en cada revisión semanal. Estados: **Pendiente**, **En curso**, **Bloqueado** o **Aceptado**.
- Documentar cambios de alcance, responsables y decisiones en el [registro de decisiones](#registro-de-decisiones). No interpretar las estimaciones como fechas comprometidas.

**Fuentes rectoras:** [Concepto y alcance v0.8](producto/concepto_alcance_v08.docx), [BRD v0.6](producto/BRD_Plataforma_Digital_v0_6.docx), [Arquitectura v0.5](arquitectura/arquitectura_v05.docx), [Sitemap y journeys v0.2](experiencia/Sitemap_Journeys_FaseA_v0_2.docx), [Catálogo de acciones v0.1](producto/check-pyme/Catalogo_Acciones_Check_PyME_v0_1.json) y [Propuesta visual v0.2](experiencia/propuesta_visual_portal_metodo_productivo_v0_2.md). El estado técnico actual está en [ESTADO.md](ESTADO.md) y [VERIFICACION.md](VERIFICACION.md).

Las precisiones funcionales aprobadas en D-01–D-09 rigen cuando un documento visual o de recorridos anterior todavía presenta una cuestión como propuesta o pendiente. No se modifican esas fuentes en este reenfoque.

## Línea base verificada

- [x] Check de ocho preguntas, score, niveles y selección determinista de tres acciones; catálogo de 72 acciones idéntico al JSON aprobado.
- [x] Captura de nombre, correo y empresa, WhatsApp opcional, consentimientos separados y liberación inmediata del resultado y PDF.
- [x] Acceso por contexto de sesión, salida explícita y ausencia de recuperación pública por correo o ID.
- [x] Prueba local: 28 pruebas Django y recorrido completo en Chrome de escritorio y Edge con viewport móvil (17 de octubre de 2026).

**Límite de la línea base:** B0 es un prototipo de desarrollo; `DJANGO_DEBUG=0` está bloqueado. La prueba móvil no se hizo en un dispositivo físico. No se han validado PostgreSQL, despliegue ni operación con datos reales.

## Hitos y seguimiento

Estimación orientativa para una persona de desarrollo a tiempo completo con apoyo parcial de producto, diseño, QA, operación y revisión de privacidad. Los trabajos de H1, H2 y H3 pueden coordinarse en paralelo cuando sus dependencias reales lo permitan. La Fase A podría requerir **12–16 semanas de construcción y validación**, más el periodo necesario para medir sus resultados. El reenfoque puede afectar la distribución del esfuerzo y el calendario; se revisará con capacidad y alcance de cada incremento antes de cambiar estas estimaciones.

| Hito | Entrega | Estimación | Responsable | Estado | Fecha objetivo | Evidencia de aceptación |
| --- | --- | --- | --- | --- | --- | --- |
| H0 | Decisiones y criterios de aceptación cerrados | 1 semana | Por asignar | En curso | Por definir | Registro de decisiones y backlog aprobados |
| H1 | Check PyME listo para aceptación funcional | 3–4 semanas | Por asignar | Pendiente | Por definir | Pruebas, PDF final, retención y orientación operativos |
| H2 | Capacidades públicas de Fase A completas | 4–5 semanas | Por asignar | Pendiente | Por definir | Recorridos J4–J8 y backoffice probados |
| H3 | Staging y controles de producción preparados | 3–4 semanas, en paralelo | Por asignar | Pendiente | Por definir | Despliegue, seguridad, monitoreo y restauración probados |
| H4 | Piloto, aceptación y publicación de Fase A | 2 semanas de QA/piloto | Por asignar | Pendiente | Por definir | Acta de aceptación y plan de operación |
| H5 | Gate de resultados de Fase A evaluado | Según tráfico real | Por asignar | Pendiente | Por definir | Reporte de métricas y decisión documentada |
| H6 | Fase B: recursos de pago | Estimar tras H5 | Por asignar | Pendiente | Por definir | Gate B y pruebas de compra/entrega |
| H7 | Fase C: servicios y eventos | Estimar tras H6 | Por asignar | Pendiente | Por definir | Gate C y pruebas de agenda/eventos |

## H0 — Decisiones previas y backlog

**Cierre:** cada decisión tiene responsable, versión, criterio de aceptación y aprobación registrada. Los pendientes exclusivos de B/C no bloquean la construcción de A.

- [x] **D-01** Aprobar contenido, orden, diseño y disclaimer editorial del PDF del Check; definir qué respuestas textuales incluir. [Decisión aprobada](decisiones/D-01_PDF_CHECK.md). La revisión jurídica del aviso permanece en D-06.
- [x] **D-02** Definir duración e invalidación del contexto activo: recarga, historial, otra pestaña, cierre de pestaña y abandono; documentar límites técnicos de RF-A17. [Decisión actualizada y aprobada el 23-oct-2026](decisiones/D-02_CONTEXTO_ACTIVO_CHECK.md): 30 minutos de inactividad renovables, sin máximo absoluto; `/privacidad/` no revoca ni renueva; formularios obsoletos no actúan sobre una ejecución nueva.
- [x] **D-03** Definir qué hecho medible constituye `PDF_DOWNLOADED`, cómo distinguir reintentos y qué hacer cuando no puede confirmarse la entrega completa. [Decisión aprobada](decisiones/D-03_MEDICION_DESCARGA_PDF.md). C-05 permanece sin iniciar.
- [x] **D-04** Aprobado el demostrador web gratuito, sus entradas, fórmula, mensajes y casos límite; se preserva la futura tienda de herramientas Excel de pago en Fase B. [Decisión aprobada](decisiones/D-04_CALCULADORA_PUNTO_EQUILIBRIO.md). La implementación funcional y visual de A-02 fue aceptada con salvedades; el ID continúa en curso por O-08.
- [x] **D-05** Aprobada la plantilla Excel gratuita de flujo de efectivo de 13 semanas como primer lead magnet, su política de acceso y el alcance funcional del correo transaccional. [Decisión aprobada](decisiones/D-05_PRIMER_LEAD_MAGNET.md). A-03 cuenta con cierre funcional local del 22 de octubre de 2026; sus dependencias operativas permanecen abiertas.
- [x] **D-06** Aprobado el alcance funcional de los textos de servicio, privacidad y consentimiento comercial, preferencias y baja. [Decisión funcional aprobada](decisiones/D-06_TEXTOS_PRIVACIDAD_CONSENTIMIENTOS.md). Antes de producción siguen pendientes datos reales del responsable, avisos definitivos, canales ARCO, revisión jurídica y validación de retenciones; implementación y verificación no iniciadas.
- [x] **D-07** Aprobado el flujo funcional de orientación: botón sin campo adicional, una solicitud abierta por diagnóstico, seguimiento básico y correo principal con WhatsApp alternativo autorizado. [Decisión funcional aprobada](decisiones/D-07_OPERACION_ORIENTACION.md). C-09 y C-10 pendientes; responsable concreto, horario y objetivo de primera respuesta se configurarán antes de habilitar atención pública.
- [x] **D-08** Aprobadas fuente, exclusiones, deduplicación, inicio y corte de medición del gate de Fase A, con tasa de captación de leads por sesión calificada. [Decisión aprobada](decisiones/D-08_MEDICION_GATE_FASE_A.md). O-08 y O-09 siguen sin implementar ni verificar; H5 no se ha evaluado.
- [x] **D-09** Aprobado el gobierno editorial del catálogo: promotor responsable y autoridad de aprobación, trazabilidad en GitHub y revisión versionada de cambios publicados. [Decisión aprobada](decisiones/D-09_GOBIERNO_CATALOGO_ACCIONES.md). El catálogo v0.1 y la selección v0.1 permanecen intactos; C-03, C-13 y C-15 no se cierran por esta decisión.
- [x] **D-10** Aprobadas historias y aceptación trazables a RF-A01–RF-A17, prioridad transversal de A-01, cuatro entregas incrementales y coordinación de H1/H2/H3. [Decisión aprobada](decisiones/D-10_BACKLOG_TRAZABILIDAD.md). A-01 inicia por la Entrega 1 y permanece en curso.

## Estrategia de ejecución transversal aprobada

Los hitos H1, H2 y H3 **conservan sus resultados y criterios de cierre**, pero no son una cola obligatoria. Se coordinan por dependencias verificables y pueden avanzar en paralelo. El Check B0 se incorpora al recorrido público sin esperar a que H1 esté cerrado; la finalización de H1 no es requisito general para comenzar H2. El orden de ejecución podrá revisarse con justificación de producto registrada en esta bitácora, manteniendo requisitos, decisiones aprobadas y controles de publicación. [D-10](decisiones/D-10_BACKLOG_TRAZABILIDAD.md) aprueba esta secuencia y su trazabilidad.

Las siguientes **entregas son cortes incrementales del plan vigente**, no fases comerciales nuevas. Un ID puede aportar a varios cortes y permanece abierto hasta cumplir todos sus criterios de aceptación. **Entrega 1: APROBADA CON SALVEDADES por el promotor el 17 de octubre de 2026.** A-01 sigue EN CURSO; H2 conserva su aceptación integral pendiente. **Entrega 2: EN CURSO desde el 19 de octubre de 2026 con A-02**, sin aceptación integral. Entregas 3–4 no iniciadas.

| Corte | Resultado visible y verificable | IDs vinculados | Evidencia de revisión |
| --- | --- | --- | --- |
| **Entrega 1 — Estructura integral navegable** | Home, encabezado, navegación, pie, identidad visual, diseño responsivo y estructura de las secciones públicas de Fase A, recorribles en desarrollo. Contenido provisional identificado; funciones pendientes no aparentan estar operativas. | A-01 como prioridad inicial; estructura de A-02, A-03, A-05, A-07 y A-08 sin cerrar esos IDs; integración de la entrada al Check B0 | Recorrido de rutas y enlaces, capturas móvil/escritorio, teclado/foco y lista de contenidos y funciones pendientes. |
| **Entrega 2 — Capacidades funcionales** | Calculadora, lead magnet, blog, videos, contacto y Check PyME se completan por recorridos con resultados reales. | A-02, A-03, A-05–A-07 y C-01–C-15, según dependencia | Pruebas funcionales y de error por recorrido; evidencia de las decisiones aplicables. |
| **Entrega 3 — Integración y operación** | Formularios, correo, backoffice, analítica, almacenamiento y controles compartidos integrados con los recorridos. | A-04, A-09, C-06–C-10 y O-02–O-09, según aplicación | Pruebas de integración, estados de entrega/error, acceso autorizado y registros operativos. |
| **Entrega 4 — Verificación y publicación** | Staging, seguridad, restauración, QA, piloto y publicación; evaluación del gate tras tráfico público. | H3, H4 y H5 con sus tareas O, R y M | Evidencias de H3, aceptación H4 y reporte/decisión H5. |

### Primera entrega: alcance y aceptación

**Cierre visual autorizado:** el promotor aprobó con salvedades la estructura integral navegable tras tres rondas AV-01–AV-29. AV-24–AV-29 quedaron resueltos con evidencia de entrada compacta al Check, navegación «Contenidos», posicionamiento de marca, revisión móvil, encabezado compartido y breadcrumbs accesibles. La aceptación cubre la estructura pública en desarrollo, identidad oficial, Home, navegación, páginas interiores responsivas e integración del acceso al Check B0; no acredita funciones futuras ni aceptación integral de H2.

**Salvedades registradas:** (1) favicon oficial pendiente; (2) instrumentación y verificación de clics principales de A-01 pendientes; (3) prueba en dispositivo móvil físico pendiente de la actividad de verificación correspondiente. El contenido provisional y las funciones futuras continúan en su backlog y no bloquean este cierre estructural.

- La Home comunica el conjunto de contenidos, educación financiera, herramientas y orientación asociada al Check, conforme al BRD, el sitemap y la propuesta visual. No se presenta el portal como un único cuestionario.
- En desarrollo, desde la Home se recorre la entrada al Check, herramientas, recurso gratuito, blog, contacto y páginas institucionales y legales previstas para Fase A. Encabezado y pie ofrecen enlaces coherentes; las rutas privadas o de propósito específico no se anuncian como páginas públicas.
- La identidad, componentes base y diseño responsivo funcionan en móvil y escritorio. El recorrido básico se puede completar con teclado, con foco visible y sin enlaces rotos.
- Todo texto de ejemplo se identifica como provisional. No se publican páginas vacías, testimonios inventados, formularios ficticios ni llamadas a acciones que aparenten una función disponible. Las páginas legales provisionales no se publican hasta cumplir D-06 y R-05.
- El recorrido, capturas de móvil y escritorio, comprobación de enlaces y teclado, y la lista de funciones pendientes sustentan esta aceptación con salvedades. A-01 solo se cierra al cumplir su alcance completo, incluida la medición de clics principales; la aceptación de Entrega 1 no cierra A-02, A-03, A-05, A-07, A-08 ni H2.

### Secuencia ejecutable y dependencias

| Orden inicial aprobado | Actividades e IDs | Dependencia indispensable / paralelismo | Condición y evidencia del siguiente corte |
| --- | --- | --- | --- |
| **Inicio inmediato** | A-01: identidad, componentes, Home, navegación y estructura responsiva; aprovechar la entrada existente del Check B0. | BRD, sitemap y propuesta visual vigentes. No requiere cerrar H1, correo, pagos ni entorno productivo. | Entrega 1 navegable en desarrollo, con capturas, revisión de enlaces y pendientes visibles. |
| **Paralelo al inicio** | Preparar historias de A-02, A-05, A-06, A-07 y C-01–C-04; revisar interfaces necesarias de O-02/O-08. | D-01–D-10 definen lo correspondiente; la implementación de esas funciones requiere una autorización posterior y su dependencia concreta. | Criterios y pruebas por historia; ninguna preparación documental equivale a implementación. |
| **Funciones por recorrido** | A-02; A-05/A-06; A-07; A-03 con cierre funcional local; avance de C-01–C-15. | D-04 para calculadora; D-05 y archivo externo para entrega real del lead magnet; D-02/D-03/D-06/D-07 para Check. Blog, video y contacto pueden avanzar mientras se cierra H1. | Resultados funcionales, errores y accesibilidad verificados por recorrido; dependencias operativas abiertas hasta su verificación. |
| **Integración paralela** | A-04/A-09 y O-02–O-09, C-06–C-10 según función. | PostgreSQL para pruebas persistentes; correo para entregas/notificaciones; almacenamiento privado para archivos/PDF; MFA para backoffice; analítica conforme a D-08. | Evidencia de integración y seguridad; fallos y estados operativos visibles. |
| **Condicionado antes de publicar** | Publicación legal de A-08, R-05 y requisitos jurídicos de D-06; configuración de atención de D-07; resto de H3/H4. | Textos legales definitivos, datos del responsable, canales ARCO, revisión jurídica y retenciones validadas; responsable, horario y primera respuesta de orientación; controles de staging y publicación. | H1–H3 aceptados y H4 verificado antes de R-08; H5 solo tras liberación pública e instrumentación comprobada. |

**Bloqueos acotados:** el Excel definitivo ya permitió verificar la entrega funcional local de A-03; los textos y datos jurídicos pendientes bloquean publicación legal, no el diseño de páginas; la configuración de orientación bloquea habilitar atención pública, no registrar su historia. Las dependencias de correo, almacenamiento, PostgreSQL y MFA se atienden en sus actividades operativas antes de publicación, sin detener A-01. No se anticipan pagos, agenda ni servicios de Fases B/C.

## H1 — Cierre del Check PyME (B1)

**Dependencias para cerrar H1:** D-01, D-02, D-03, D-06 y D-07. Sus trabajos pueden avanzar en paralelo a A-01 y otros componentes de H2.

**Cierre:** el recorrido J1/J3 cumple sus criterios en PostgreSQL, navegador real y dispositivos previstos, con fallos recuperables y datos sujetos a la política de retención.

### Acceso, resultado y PDF

- [ ] **C-01 — ACEPTACIÓN FUNCIONAL LOCAL (23-oct-2026).** La regla D-02 actualizada de contexto activo, vencimiento, salida e invalidación fue implementada y aceptada por el promotor. Las pruebas cubren historial, enlaces directos y pestañas múltiples. La casilla de cierre integral permanece abierta hasta verificar solicitudes verdaderamente concurrentes en PostgreSQL; esta aceptación no cierra C-02 ni H1. [Evidencia](VERIFICACION.md).
- [ ] **C-02** Mantener el resultado inaccesible antes de la captura y después de salir; evitar caché del contenido sensible y conservar reintentos autorizados.
- [ ] **C-03** Finalizar el PDF editorial, su contenido versionado y la igualdad de hallazgos/acciones con el resultado en pantalla.
- [ ] **C-04** Ante fallo de PDF, conservar el resultado, mostrar mensaje y reintento, registrar `ERROR_OPERATIONAL` y evitar diagnósticos duplicados.
- [ ] **C-05** Implementar la medición de descarga aprobada en D-03 sin equiparar una respuesta generada con un archivo guardado por la persona.

### Datos, consentimiento y orientación

- [ ] **C-06** Sustituir textos de prueba por los textos aprobados; conservar versión, fecha y evidencia técnica del consentimiento por finalidad.
- [ ] **C-07** Implementar eliminación o anonimización de contacto, respuestas y resultado al cumplir 12 meses; resolver leads compartidos, consentimientos y copias de respaldo conforme a la política aprobada.
- [ ] **C-08** Crear una tarea programada de retención con registro de ejecución, errores y prueba de reejecución segura.
- [ ] **C-09** Completar solicitud de orientación con el botón aprobado en D-07, sin campo de descripción ni nueva captura; reutilizar los datos existentes, permitir una sola solicitud abierta por diagnóstico y mantenerla separada del consentimiento comercial.
- [ ] **C-10** Notificar internamente la solicitud; registrar éxito/fallo del correo y asegurar que el backoffice permita seguimiento `nuevo → contactado → cerrado`.
- [ ] **C-11** Revisar el modelo de Lead y contacto capturado frente a los datos mínimos del BRD, preservando el snapshot inmutable de cada diagnóstico.

### Verificación del Check

- [ ] **C-12** Probar persistencia, doble envío e idempotencia con PostgreSQL y solicitudes concurrentes.
- [ ] **C-13** Añadir pruebas de fallos de PDF, correo, caducidad, retención y aislamiento entre sesiones; conservar la prueba de las 6,561 combinaciones.
- [ ] **C-14** Probar el recorrido en Chrome y Edge, al menos un dispositivo móvil físico y teclado; registrar defectos y evidencias.
- [ ] **C-15** Hacer prueba de comprensión de las ocho preguntas con 5–10 PyMEs; versionar cualquier cambio de redacción como una nueva versión del Check.

## H2 — Capacidades públicas de Fase A

**Dependencias para cerrar H2:** D-04, D-05 y diseño/contenido aprobados para las funciones respectivas. A-01 puede iniciar de inmediato con las fuentes visuales y de navegación vigentes; H1 completo no es condición para empezar H2.

**Cierre:** los recorridos públicos del sitemap funcionan sin cuenta, producen los eventos acordados y pueden operarse desde el backoffice.

- [ ] **A-01 — EN CURSO** Implementar design system y Home responsiva: logo, tipografías, navegación, CTA, secciones editoriales y pie con enlaces legales; medir clics principales. **Prioridad inicial transversal:** construir primero la estructura navegable de las secciones públicas de Fase A como incremento verificable, sin marcar A-01 como terminado antes de cumplir su alcance completo.
- [ ] **A-02 — EN CURSO; implementación funcional y visual APROBADA CON SALVEDADES** Calculadora de D-04 sin captura de datos personales, con validación, resultado servido por Django y funcionamiento sin JavaScript. El promotor aceptó la implementación y los ajustes A02-AV01–AV08 el 19 de octubre de 2026. AV-06 conserva la limitación aceptada de F5: el navegador puede reenviar el POST; la aplicación deduplica eventos y vuelve a GET vacío, sin persistir importes ni exigir JavaScript. Falta integrar y verificar la medición transversal O-08 antes de cerrar el ID. Entrega 2 permanece EN CURSO.
- [x] **A-03 — APROBADA; cierre funcional local (22-oct-2026).** El promotor confirmó la descarga manual del Excel definitivo `Mapa_de_Caja_PyME_v0.3.xlsx` desde el recorrido J4. Formulario, lead único por correo, consentimiento comercial separado, correo local, enlace privado de 72 horas y hasta tres accesos autorizados por POST verificados. La corrección CSRF usa `Referrer-Policy: strict-origin` en la página de acceso; no se guardó captura de la descarga para proteger el enlace privado. La suite Django de 83 pruebas fue correcta. O-02/O-03/O-04/O-07/O-08, concurrencia en PostgreSQL y revisión jurídica siguen independientes; este cierre no autoriza despliegue ni cierra Entrega 2.
- [ ] **A-04** Implementar preferencias y baja de comunicaciones comerciales sin afectar mensajes necesarios del servicio.
- [x] **A-05 — APROBADA, cierre funcional y visual local (20-oct-2026).** Blog Django SSR con listado público, detalle por slug único, cuatro categorías, fecha, metadatos SEO básicos, CTA contextual y gestión de borradores/publicación/retiro en el backoffice existente con OTP. Incluye editor Quill, HTML saneado en servidor, vista previa protegida, biblioteca de imágenes reutilizables y tablas editables; A05-AV09/10 quedan aprobados. Pruebas técnicas y publicación/retiro manual verificados por el promotor. Contenido editorial real y persistencia de medios O-03 siguen pendientes para operar/publicar; el cierre local no habilita despliegue productivo.
- [x] **A-06 — APROBADA, cierre funcional y visual local (20-oct-2026).** Videos destacados de YouTube con fuente validada, estados editoriales y reproducción responsiva activada por el visitante, sin alojar video en Django. El promotor verificó la reproducción efectiva. Videos reales aprobados y seguimiento editorial de disponibilidad son pendientes de operación, independientes del cierre funcional; no habilita despliegue productivo.
- [x] **A-07 — APROBADA; cierre funcional y visual local (21-oct-2026).** El promotor aceptó A07-AV01, el formulario público con tipo, mensaje, nombre y correo obligatorios, validación y confirmación, la persistencia en `leads.ContactSubmission` y la bandeja OTP con búsqueda, filtros, conteos, estados y notas. El modelo conserva compatibilidad con registros históricos sin contacto. La notificación local conserva la solicitud si falla. La corrección aislada de cierre de archivos temporales en pruebas A-05 quedó verificada. O-02, O-04, O-07, O-08 y validación jurídica siguen pendientes independientes; este cierre no habilita operación productiva ni cierra Entrega 2 o hitos superiores.
- [ ] **A-08** Publicar páginas Acerca de, Privacidad y Términos con textos aprobados y enlaces desde formularios y pie.
- [ ] **A-09** Ampliar backoffice para artículos, recursos, testimoniales, leads, solicitudes y métricas; registrar acciones administrativas sensibles.
- [ ] **A-10** Crear sitemap, robots, canonical, OpenGraph y páginas 404/500 útiles; revisar indexación prevista en el sitemap.
- [x] **MP-EXT-01 — ACEPTADA FUNCIONAL Y VISUALMENTE EN LOCAL (9-nov-2026); integración externa de Inflación Copilot MX.** **Aprobada para incorporar a Fase A / Entrega 2** el 6-nov-2026, con **prioridad P2** como tarea breve que puede ejecutarse en paralelo; **objetivo temporal: antes del 31-dic-2026**, sin fecha exacta ni autorización de despliegue. En `/herramientas/`, agregar ficha con descripción y enlace externo a `https://fluted-oath-477301-c1.web.app`; en Contenidos, agregar referencia contextual educativa (inflación, INPC y poder adquisitivo), sin exigir un artículo nuevo. **Aceptar únicamente con**: verificación de enlace y apertura externa segura/comunicada, navegación por teclado y en escritorio/móvil, prueba de humo del recorrido mínimo del Copilot publicado (rango de datos, consulta válida, respuesta y rechazo controlado) y evidencia de revisión; revisar antes de promocionar tráfico los controles/costos de la API pública sin rate limiting. **Fuera de alcance:** `iframe`, migración de código, intercambio de datos entre las aplicaciones, cambios a FastAPI/React y retiro de Streamlit. **Dependencias:** funcionamiento verificado de la URL externa y controles de publicación de Método Productivo; **no depende del desmontaje de Streamlit**, aplazado a revisión el 29-ene-2027. [Decisión y seguimiento canónico en Notion](https://app.notion.com/p/3fcdcc8a437a81cc8bced59a00e86a57).

  **Seguimiento local (9-nov-2026; pendiente de aceptación del promotor):** implementación en `templates/tools.html`, `templates/blog.html`, `static/app.css`, `core/tests.py` y `content/tests.py`; este registro se añade en `docs/PLAN_TRABAJO.md`. La ficha y la referencia contextual usan la URL aprobada con apertura segura en otra pestaña, sin registros editoriales ficticios ni cambios a la aplicación externa. Pruebas focalizadas: 16/16; suite SQLite: 130 correctas y dos omisiones justificadas de concurrencia; suite PostgreSQL 16 aislada: 132/132, incluidas 2/2 concurrentes sin omisiones. `manage.py check`, comprobación de migraciones y `git diff --check`: correctos. Evidencia visual local fuera del repositorio: Herramientas y Contenidos en escritorio (1365 × 900) y móvil (390 × 844); navegación por teclado y foco visible comprobados. Prueba de humo de bajo volumen del Copilot publicado: rango enero de 2000 a octubre de 2026, consulta válida con respuesta utilizable y rechazo controlado de fecha fuera de rango.

  **Criterios técnicos:** AC-01 ficha incorporada y calculadora preservada; AC-02 referencia contextual separada de artículos, también con catálogo vacío; AC-03 URL exacta en ambas páginas; AC-04 apertura externa segura y comunicada; AC-05 uso mediante teclado sin JavaScript; AC-06 revisión visual de escritorio y móvil sin desbordamientos observados; AC-07 recorrido mínimo publicado comprobado; AC-08 pruebas del portal correctas; AC-09 sin dependencias, migraciones, intercambio de datos ni cambios funcionales ajenos al alcance. **Pendientes de publicación:** aprobación visual y editorial expresa del promotor, controles y costos de la API pública aún sin verificación suficiente antes de promocionar tráfico, y controles de publicación del portal. Esta evidencia local no autoriza despliegue ni cambia el estado pendiente de MP-EXT-01.

  **Segunda iteración UX/UI local (9-nov-2026; pendiente de aceptación visual definitiva):** se conservaron las rutas y el enlace externo; `templates/tools.html` presenta CTA principal para Punto de equilibrio, tarjeta secundaria de Copilot y tarjeta ligera de Diagnósticos con Check PyME. `templates/blog.html` sitúa el módulo educativo aprobado entre Artículos y Videos; ambos usan `templates/includes/inflation_copilot.html` y estilos acotados en `static/app.css`. Se ajustaron `core/tests.py` y `content/tests.py`. UX-01–UX-11 verificados localmente: 40 px entre tarjetas en escritorio, 24 px en móvil, foco visible con desplazamiento de 4 px, contraste medido de 7.56:1 en el texto normal de Diagnósticos y ausencia de desbordamiento horizontal a 1365 × 900 y 390 × 844. Cuatro capturas de esta iteración se conservan fuera del repositorio en `mp_ext_01_ux_2026-11-09`. Pruebas focalizadas 16/16; SQLite 132 ejecutadas, dos omisiones de concurrencia justificadas; PostgreSQL 16 aislado 132/132 sin omisiones y clase concurrente 2/2. `manage.py check`, comprobación de migraciones y `git diff --check` correctos. La aprobación visual del promotor y las condiciones de publicación indicadas arriba siguen pendientes.

  **Ajustes UX/UI finales locales (9-nov-2026; pendientes de aceptación visual):** por decisión posterior se retiraron de `templates/blog.html` el encabezado y las cuatro tarjetas estáticas de líneas editoriales, junto con sus selectores exclusivos de `static/app.css`; las categorías, filtros, paginación y estados vacíos de artículos permanecen. En Herramientas se redujo a 24 px en escritorio y 20 px en móvil la separación entre Punto de equilibrio, Copilot y Check PyME; el CTA de Copilot usa azul institucional. La variante `tool` de `templates/includes/inflation_copilot.html` muestra una captura auténtica de la interfaz publicada, servida desde `static/copilot/inflacion-copilot-preview.webp` (WebP, 14.5 KB), con texto alternativo, dimensiones y carga diferida; la variante `editorial` mantiene su composición sin imagen. Captura original y cuatro evidencias finales de navegador se conservan fuera de Git en `mp_ext_01_qa_external_2026-11-09` y `mp_ext_01_final_2026-11-09`. Se ajustaron `core/tests.py` y `content/tests.py`: focalizadas 16/16; SQLite 132 pruebas con dos omisiones concurrentes justificadas; PostgreSQL 16 aislado 132/132 sin omisiones y concurrencia 2/2. `manage.py check`, migraciones y `git diff --check` correctos. La captura contiene el rango y fuente visibles al 9-nov-2026; revisar su vigencia antes de publicar y cuando se actualicen los datos. Continúan pendientes la aprobación visual expresa del promotor y los controles de publicación y costos antes de promocionar tráfico.

  **Cierre de aceptación local (9-nov-2026):** el promotor aceptó MP-EXT-01 funcional y visualmente, incluida la simplificación final de estados vacíos de Contenidos. El portal integra Inflación Copilot MX mediante enlaces externos seguros y comunicados, sin intercambio de datos entre aplicaciones: ficha en Herramientas con CTA azul institucional y captura auténtica local, y módulo educativo en Contenidos entre Artículos y Videos. Se eliminaron las cuatro tarjetas editoriales estáticas; categorías, filtros, paginación y publicaciones permanecen. La presentación compartida reside en `templates/includes/inflation_copilot.html`. Archivos del incremento: `templates/tools.html`, `templates/blog.html`, `templates/includes/inflation_copilot.html`, `static/app.css`, `static/copilot/inflacion-copilot-preview.webp`, `core/tests.py`, `content/tests.py` y este plan. Verificación final: 16/16 pruebas focalizadas; SQLite 132 pruebas descubiertas, 130 correctas y dos omisiones concurrentes justificadas; PostgreSQL 16 aislado 132/132 sin omisiones, incluida concurrencia 2/2; Django check, migraciones y `git diff --check` correctos; revisión de escritorio, móvil y navegación por teclado. Los cortes anteriores conservan el estado que tenían antes de esta aceptación. **No hubo despliegue ni autorización de producción.** Pendientes independientes: verificar controles y costos de la API pública antes de promocionar tráfico, revisar la vigencia de la imagen del Copilot antes de publicar y satisfacer los requisitos generales de publicación de Método Productivo.

## H3 — Infraestructura, seguridad y operación de Fase A

**Cierre:** staging reproduce la configuración objetivo; un despliegue y una restauración se pueden repetir siguiendo runbooks, sin datos de producción en pruebas.

- [x] **INF-LOCAL-01 — Docker local (29-oct-2026).** Infraestructura de desarrollo con Django/Python 3.12 y PostgreSQL 16 **APROBADA Y CERRADA** por el promotor, incluidas Docker AV-01 y AV-02. Compose mantiene servicios y volúmenes independientes de SQLite; el recurso Excel se monta opcionalmente en solo lectura. Aceptación local respaldada por 100/100 pruebas Django, 2/2 concurrentes A-03, comprobaciones técnicas y pruebas manuales del promotor. Este ID identifica el incremento local y no sustituye ni cierra O-01 u O-02: staging, Cloud Run, Cloud SQL y despliegue siguen pendientes. [Evidencia](VERIFICACION.md) y [operación](../README.md).
- [x] **O-01 — CERRADA / ACEPTADA (29-oct-2026).** El promotor aceptó la preparación técnica de la aplicación completa en un entorno local aislado equivalente a staging: configuración segura con `DEBUG=0`, PostgreSQL, Gunicorn, estáticos, sesiones/CSRF y backoffice OTP, sin regresión de Docker local. Evidencia: [VERIFICACION.md](VERIFICACION.md). Este cierre no acredita despliegue ni infraestructura GCP; `security.W005` y `security.W021` siguen abiertas hasta definir dominio y política HSTS.
- [ ] **O-02** Desplegar monolito Django en Cloud Run y PostgreSQL en Cloud SQL; verificar migraciones, transacciones, concurrencia y conexión. [Preparación operativa sin cargos externos](O-02_PREPARACION_STAGING.md) documentada el 29-oct-2026; despliegue e integración cloud pendientes.

**Gate de entrada a O-02:** permanece pendiente. Su apertura requiere decisiones explícitas del promotor sobre región GCP, dominio o estrategia de dominio, Cloud Run, Cloud SQL, Secret Manager, almacenamiento persistente y privado, medios, correo transaccional y presupuesto/costo autorizado. Estas decisiones no se resuelven por el cierre de O-01.
- [ ] **O-03** Configurar almacenamiento privado de archivos/PDF y metadatos necesarios; impedir rutas permanentes públicas.
- [ ] **O-04** Integrar proveedor de correo transaccional, estados de envío y error; configurar dominio y entregabilidad antes de publicar.
- [ ] **O-05** Guardar secretos fuera del código; configurar HTTPS, hosts, cookies seguras y permisos mínimos.
- [ ] **O-06** Completar enrolamiento y runbook de MFA del backoffice; limitar acceso al personal autorizado.
- [ ] **O-07** Añadir límite de solicitudes compartido en formularios y endpoints sensibles, y CAPTCHA donde el riesgo lo justifique; probar varias instancias.
- [ ] **O-08 — EN CURSO (O08-01 aceptado en alcance técnico y funcional local).** Implementar eventos de página, CTA, herramientas, Check, formularios, correo y errores; excluir tráfico interno/bots y evitar datos sensibles innecesarios. El primer incremento registra navegación pública, CTA principales de Home e interacción de la calculadora mediante sesión técnica, con deduplicación y separación del periodo local. O08-FIX-01 corrigió y verificó la distinción de fichas dinámicas, los referentes inválidos y la identidad de eventos por UUID. El promotor aceptó O08-01 y O08-FIX-01 para uso local el 3-nov-2026. Siguen pendientes el resto de recorridos, la verificación transversal, la medición pública y O-09; no cierra A-01 ni A-02 ni autoriza despliegue. [Evidencia](VERIFICACION.md).
- [ ] **O-09** Construir reporte del gate: sesiones calificadas, tasa de captación de leads por sesión calificada, finalización, diagnósticos y orientación, con periodo y definiciones aprobados en D-08. Pendiente de implementación y verificación.
- [ ] **O-10** Configurar logs con ID de solicitud, alertas de errores e integraciones, health check y tablero de operación.
- [ ] **O-11** Automatizar backups y realizar una restauración en entorno aislado; documentar responsables y tiempos de recuperación.
- [ ] **O-12** Ampliar CI/CD: formato/lint, pruebas, análisis de dependencias, build, despliegue a staging, smoke test y promoción manual.

## H4 — QA, piloto y salida productiva de Fase A

**Dependencias:** H1, H2 y H3 aceptados.  
**Cierre:** aprobación conjunta de producto, operación, QA y revisión de privacidad; sin defectos críticos abiertos ni incidentes graves de datos o seguridad.

- [ ] **R-01** Ejecutar pruebas de extremo a extremo de J1 y J3–J9, incluidos envíos duplicados, correo fallido, PDF fallido, expiración y recuperación operativa.
- [ ] **R-02** Revisar formularios, teclado, foco, contraste y mensajes frente al objetivo WCAG 2.2 AA; corregir hallazgos priorizados.
- [ ] **R-03** Medir y ajustar rendimiento y experiencia móvil/desktop; verificar Core Web Vitals en condiciones razonables.
- [ ] **R-04** Probar cargas y límites de abuso esperados, concurrencia de datos, backups y restauración.
- [ ] **R-05** Validar textos, consentimiento, retención, aviso de privacidad y operación del correo antes de usar datos reales.
- [ ] **R-06** Ejecutar piloto controlado, registrar observaciones y resolver problemas de comprensión o conversión sin alterar silenciosamente el Check versionado.
- [ ] **R-07** Preparar checklist de publicación, responsables de incidentes, rollback, monitoreo inicial y acta de aceptación.
- [ ] **R-08** Publicar Fase A y comprobar rutas, eventos, entregas y alertas con tráfico controlado.

## H5 — Medición y decisión de avanzar a Fase B

**Cierre:** reporte con periodo, fuentes, exclusiones, resultados y decisión explícita: avanzar, iterar A o ampliar muestra. Los umbrales del BRD son hipótesis iniciales, no promesas comerciales.

- [ ] **M-01** Confirmar al menos 500 sesiones calificadas acumuladas, excluyendo bots y tráfico interno/de prueba.
- [ ] **M-02** Medir la tasa de captación de leads por sesión calificada y contrastarla con la referencia inicial de 5 %, con las limitaciones de atribución documentadas en D-08.
- [ ] **M-03** Medir finalización del Check entre quienes lo inician y contrastarla con 40 %.
- [ ] **M-04** Confirmar al menos 15 diagnósticos liberados y 3 solicitudes de orientación.
- [ ] **M-05** Revisar errores, entregabilidad, privacidad y seguridad; confirmar ausencia de incidentes graves.
- [ ] **M-06** Documentar la decisión de producto y actualizar backlog y estimación de B.

## H6 — Fase B: monetización digital para el lanzamiento gradual

**Antecedente de secuencia:** H6 se planteó originalmente condicionado a la decisión de H5. La nota de vigencia comercial anterior permite preparar y validar B-02–B-08 antes de completar la medición H5; no modifica los criterios de aceptación ni autoriza ventas LIVE por sí sola.

**Antes de construir:** aprobar catálogo/precios, operación fiscal, políticas de reembolso y soporte. La compra usa correo capturado en Checkout; el Check mantiene su propio recorrido sin magic link.

- [x] **B-01 — APROBADA; cierre funcional y visual local (22-oct-2026).** Catálogo y fichas dinámicas, productos autoadministrables desde el backoffice OTP, imágenes reutilizables, vista previa, publicación/retiro y piloto opcional de Payment Link TEST fueron aceptados por el promotor. El botón requiere producto publicado, entorno TEST, URL validada, desarrollo e interruptor explícito; no concede entrega ni activa ventas reales. El promotor completó un pago simulado del Simulador de Crédito. La primera oferta productiva, sus condiciones comerciales y el resto de H6 siguen sujetos a aprobación y verificación propias; este cierre no autoriza despliegue ni cierra H5/H6.
- [ ] **B-02 — EN DESARROLLO.** Diseñar orden, pago, derecho de entrega, descarga, magic link y auditoría; usar un entorno de pruebas de pagos separado del modo real. **B-02A aceptada en alcance técnico local (10-nov-2026):** núcleo interno de órdenes, intentos y auditoría conforme a B-02-D01–D06 y corrección R01. **B-02B aceptada técnicamente en alcance local con salvedades (10-nov-2026):** modelo estructural de derecho, unicidad, vigencia de 336 horas, límite fijo de tres, identidad versionada y guardas PostgreSQL. No concede derechos: el catálogo aún carece de una versión privada verificable y R01 impide estados de pago confirmado. B-03 deberá completar el snapshot antes de Checkout y garantizar concesión y auditoría atómicas; B-04, B-05 y B-06 mantienen sus dependencias. Véanse [B-02A](decisiones/B-02A_NUCLEO_TRANSACCIONAL.md) y [B-02B](decisiones/B-02B_DERECHO_ENTREGA.md). Stripe, confirmación de pago, enlaces, descargas y publicación continúan pendientes.
- [ ] **B-03 — EN DESARROLLO LOCAL.** Integrar Stripe Checkout Sessions para pago único y confirmar el pago en el servidor mediante webhook validado e idempotente; nunca liberar por la página de retorno. **B-03-D01 a D06 aprobadas como decisiones arquitectónicas por el promotor el 11-nov-2026**, con condiciones de configuración y contratos técnicos aún pendientes según [B-03A](decisiones/B-03A_IDENTIDAD_ARCHIVO.md). **B-03A aceptada técnicamente en alcance local el 11-nov-2026:** registro y verificación de versión privada y snapshot completo. **B-03B aceptada técnicamente en alcance local con salvedades:** preparación idempotente de Checkout solo con proveedor simulado, registro de resultado incierto y guardas de sesión; véase [B-03B](decisiones/B-03B_CHECKOUT_SESSIONS.md). **B-03C aceptada técnicamente en alcance local con salvedades para B-03D:** recepción interna y persistencia de eventos sintéticos autenticados, duplicados y contradicciones; véase [B-03C](decisiones/B-03C_EVIDENCIA_WEBHOOK.md). **B-03D integrada:** conciliación con proveedor determinista sin red, roles PostgreSQL TEST separados, verificación temporal, concesión atómica y recuperación; véase [B-03D](decisiones/B-03D_CONFIRMACION_LOCAL.md). **B-03E1 implementada localmente el 12-nov-2026 y pendiente de revisión:** adaptador SDK Stripe TEST deshabilitado por defecto, contratos Checkout y conciliación, respuestas sintéticas y guía de conexión; véase [B-03E1](decisiones/B-03E_ADAPTADORES_TEST.md). GCS operativo, retención, credenciales TEST, prueba de conexión real, credenciales de producción y publicación permanecen pendientes. No hay Checkout real, webhook publicado ni derechos comerciales operativos.

- [ ] **B-04** Enviar acceso por correo al comprador tras pago confirmado; GET del enlace no consume uso ni descarga.
- [ ] **B-05** Aplicar vigencia de 14 días desde pago y máximo de tres **descargas exitosas** por derecho, compartidas entre enlaces reemitidos; probar fallos y concurrencia.
- [ ] **B-06** Implementar reemisión sin reiniciar límites y excepciones de soporte documentadas y auditadas.
- [ ] **B-07** Implementar solicitud y seguimiento de factura manual asistida, sin almacenar ni distribuir XML/PDF de CFDI en la plataforma.
- [ ] **B-08** Probar pagos exitosos, pendientes/fallidos, webhooks repetidos, conciliación, recuperación y entrega; medir el gate B del BRD.

**Referencia del piloto B-01:** Simulador de Crédito — Prueba Método Productivo; producto `prod_VU03aSWkY1qGQK`, precio `price_1UT23CDEvKci1tgSdgGv8n96`, $499.00 MXN en Stripe TEST, cuenta TEROS; [Payment Link de prueba](https://buy.stripe.com/test_28E8wP9GZ2U1dzIcNS2go01). El promotor verificó un pago simulado desde la ficha. Stripe tiene configurado el retorno a `/tienda/` en el entorno local; **la navegación final de retorno aún no fue confirmada manualmente**. No existe confirmación de pago por webhook ni entrega automática. El piloto no habilita ventas LIVE ni sustituye B-03.

## H7 — Fase C: servicios y eventos (condicionada a H6)

- [ ] **F-01** Aprobar servicios, duración, precios, cupos, cancelación, reprogramación, reembolsos y vencimiento de reservas temporales.
- [ ] **F-02** Implementar disponibilidad, bloqueo temporal, caducidad y prevención de dobles reservas.
- [ ] **F-03** Integrar pago y confirmación de cita/evento; usar Google Calendar como integración operativa, con la base interna como fuente de verdad.
- [ ] **F-04** Implementar acceso por propósito para gestionar citas e inscripciones, sin cuentas públicas.
- [ ] **F-05** Implementar recordatorios y seguimiento de errores y cambios de agenda.
- [ ] **F-06** Probar concurrencia, zonas horarias, fallos de pago/Calendar, cambios y cancelaciones; medir el gate C del BRD.

## Registro de decisiones

| ID | Asunto y decisión | Responsable | Fecha | Documento/versión y evidencia |
| --- | --- | --- | --- | --- |
| D-01 | Aprobado el contenido y diseño del PDF, incluidas las ocho respuestas textuales; revisión jurídica del aviso en D-06 | Promotor del proyecto | 2026-10-17 | [D-01_PDF_CHECK.md](decisiones/D-01_PDF_CHECK.md); aprobación expresa en la conversación |
| D-02 | Original 17-oct: 30 minutos de inactividad y 2 horas absolutas. Actualización aprobada 23-oct: solo 30 minutos renovables; excepción de privacidad sin renovación y rechazo de formularios de ejecuciones anteriores. Persisten salida, sesión y límite de detección del cierre externo. | Promotor del proyecto | 2026-10-17; actualización 2026-10-23 | [D-02_CONTEXTO_ACTIVO_CHECK.md](decisiones/D-02_CONTEXTO_ACTIVO_CHECK.md); aprobaciones expresas en la conversación |
| D-03 | Aprobada la entrega reportada por el cliente mediante acuse válido; intentos y diagnósticos únicos separados; ventana de espera pendiente de definición técnica en C-05 | Promotor del proyecto | 2026-10-17 | [D-03_MEDICION_DESCARGA_PDF.md](decisiones/D-03_MEDICION_DESCARGA_PDF.md); autorización expresa en la revisión documental |
| D-04 | Aprobado el demostrador web gratuito de punto de equilibrio para Fase A; A-02 no implementado ni verificado; lead magnet y tienda Excel conservan decisiones propias | Promotor del proyecto | 2026-10-17 | [D-04_CALCULADORA_PUNTO_EQUILIBRIO.md](decisiones/D-04_CALCULADORA_PUNTO_EQUILIBRIO.md); autorización expresa en la conversación |
| D-05 | Aprobada la plantilla Excel gratuita de flujo de efectivo de 13 semanas; 3 días y 3 accesos autorizados por enlace; correo transaccional sin invitación al Check. A-03 pendiente y Excel definitivo de provisión externa | Promotor del proyecto | 2026-10-17 | [D-05_PRIMER_LEAD_MAGNET.md](decisiones/D-05_PRIMER_LEAD_MAGNET.md); autorización expresa en la conversación |
| D-06 | Aprobado el alcance funcional de finalidades, textos, consentimiento comercial opcional, preferencias y baja; pendiente validación jurídica y datos reales antes de publicación | Promotor del proyecto | 2026-10-17 | [D-06_TEXTOS_PRIVACIDAD_CONSENTIMIENTOS.md](decisiones/D-06_TEXTOS_PRIVACIDAD_CONSENTIMIENTOS.md); autorización expresa en la conversación |
| D-07 | Aprobado el flujo funcional de orientación sin descripción adicional ni agrupación por 24 horas; correo principal, WhatsApp alternativo autorizado y una solicitud abierta por diagnóstico; operación pública sujeta a configuración de responsable, horario y primera respuesta | Promotor del proyecto | 2026-10-17 | [D-07_OPERACION_ORIENTACION.md](decisiones/D-07_OPERACION_ORIENTACION.md); autorización expresa en la conversación |
| D-08 | Aprobada la medición desde liberación pública instrumentada, corte acumulado al alcanzar 500 sesiones calificadas, tasa de leads únicos por sesión calificada y exclusiones documentadas; H5 exige decisión expresa | Promotor del proyecto | 2026-10-17 | [D-08_MEDICION_GATE_FASE_A.md](decisiones/D-08_MEDICION_GATE_FASE_A.md); autorización expresa en la conversación |
| D-09 | Aprobado el gobierno editorial: promotor responsable y aprobador de nuevas versiones del catálogo y la selección; registro en GitHub y correcciones de borradores separadas de cambios publicados | Promotor del proyecto | 2026-10-17 | [D-09_GOBIERNO_CATALOGO_ACCIONES.md](decisiones/D-09_GOBIERNO_CATALOGO_ACCIONES.md); autorización expresa en la conversación |
| D-10 | Aprobada: prioridad transversal A-01, cuatro entregas incrementales, ejecución coordinada de H1/H2/H3 y trazabilidad RF-A01–RF-A17; desarrollo autorizado solo para Entrega 1 de A-01 | Promotor del proyecto | 2026-10-17 | [D-10_BACKLOG_TRAZABILIDAD.md](decisiones/D-10_BACKLOG_TRAZABILIDAD.md); autorización expresa en la conversación |

## Bitácora de avances

Añadir una fila por avance relevante, bloqueo o aceptación. Usar el ID de la casilla correspondiente.

| Fecha | ID | Responsable | Avance o bloqueo | Evidencia / enlace | Próximo paso |
| --- | --- | --- | --- | --- | --- |
| 2026-10-17 | B0 | Equipo técnico | Línea base verificada: 28 pruebas Django y recorrido Chrome/Edge | [VERIFICACION.md](VERIFICACION.md) | Cerrar H0 |
| 2026-10-17 | D-01 | Promotor del proyecto | Aprobó contenido, orden, diseño y ocho respuestas textuales del PDF | [D-01_PDF_CHECK.md](decisiones/D-01_PDF_CHECK.md) | Implementar C-03; completar revisión jurídica del aviso antes de publicación |
| 2026-10-17 | D-02 | Promotor del proyecto | Aprobó la redacción de duración e invalidación del contexto activo | [D-02_CONTEXTO_ACTIVO_CHECK.md](decisiones/D-02_CONTEXTO_ACTIVO_CHECK.md) | Implementar C-01 y C-02 |
| 2026-10-17 | D-03 | Promotor del proyecto | Aprobó la definición operativa y el ciclo de intentos de `PDF_DOWNLOADED`; C-05 no iniciado | [D-03_MEDICION_DESCARGA_PDF.md](decisiones/D-03_MEDICION_DESCARGA_PDF.md) | Planificar e implementar C-05; definir técnicamente la ventana de espera |
| 2026-10-17 | D-04 | Promotor del proyecto | Aprobó el demostrador gratuito de punto de equilibrio; A-02 aún no implementado ni verificado | [D-04_CALCULADORA_PUNTO_EQUILIBRIO.md](decisiones/D-04_CALCULADORA_PUNTO_EQUILIBRIO.md) | Planificar A-02 conforme a las dependencias de H2 |
| 2026-10-17 | D-05 | Promotor del proyecto | Aprobó el primer lead magnet y retiró del correo transaccional la invitación al Check; A-03 no implementado ni verificado, Excel definitivo pendiente de provisión externa | [D-05_PRIMER_LEAD_MAGNET.md](decisiones/D-05_PRIMER_LEAD_MAGNET.md) | Integrar el Excel cuando corresponda ejecutar A-03 |
| 2026-10-17 | D-06 | Promotor del proyecto | Aprobó el alcance funcional; siguen pendientes los avisos definitivos, datos del responsable, canales ARCO, revisión jurídica y validación de retenciones; sin implementación ni verificación | [D-06_TEXTOS_PRIVACIDAD_CONSENTIMIENTOS.md](decisiones/D-06_TEXTOS_PRIVACIDAD_CONSENTIMIENTOS.md) | Completar requisitos jurídicos antes de producción |
| 2026-10-17 | D-07 | Promotor del proyecto | Aprobó orientación con botón sin descripción, una solicitud abierta por diagnóstico, correo principal y WhatsApp alternativo autorizado; C-09/C-10 sin implementar ni verificar | [D-07_OPERACION_ORIENTACION.md](decisiones/D-07_OPERACION_ORIENTACION.md) | Configurar responsable, horario y objetivo de respuesta antes de habilitar atención pública |
| 2026-10-17 | D-08 | Promotor del proyecto | Aprobó reglas de medición, tasa por sesión calificada y primer corte al alcanzar 500 sesiones; O-08/O-09 sin implementar ni verificar y H5 sin evaluar | [D-08_MEDICION_GATE_FASE_A.md](decisiones/D-08_MEDICION_GATE_FASE_A.md) | Instrumentar y verificar métricas cuando corresponda ejecutar O-08/O-09 |
| 2026-10-17 | D-09 | Promotor del proyecto | Aprobó gobierno editorial, autoridad de nuevas versiones, trazabilidad en GitHub y regla de correcciones; sin cambios al catálogo ni implementación técnica | [D-09_GOBIERNO_CATALOGO_ACCIONES.md](decisiones/D-09_GOBIERNO_CATALOGO_ACCIONES.md) | Revisar D-10; ejecutar C-03, C-13 y C-15 según la secuencia del plan |
| 2026-10-17 | D-10 | Promotor del proyecto | Aprobó IDs iniciales, matriz RF-A01–RF-A17, prioridad A-01, cuatro entregas y cierre con evidencia; autorizó Entrega 1 | [D-10_BACKLOG_TRAZABILIDAD.md](decisiones/D-10_BACKLOG_TRAZABILIDAD.md) | Construir y presentar Entrega 1 para aprobación visual, sin cerrar A-01 |
| 2026-10-17 | A-01 | Equipo técnico | En curso: estructura navegable implementada para revisión visual; 30 pruebas Django correctas y rutas públicas revisadas en Chrome de escritorio/móvil. Medición de clics y aprobación visual pendientes | [Home escritorio](../qa_artifacts/portal-home-desktop.png), [Home móvil](../qa_artifacts/portal-home-mobile.png), [Herramientas escritorio](../qa_artifacts/portal-tools-desktop.png), [Herramientas móvil](../qa_artifacts/portal-tools-mobile.png) | Recibir revisión visual del promotor; mantener A-01 abierta hasta completar sus criterios |
| 2026-10-17 | A-01 | Equipo técnico | Segunda iteración visual AV-01–AV-23: jerarquía de Home, navegación, páginas específicas y composición móvil ajustadas. Capturas en escritorio al 100 % y en 369×545/390×844; Check revisado hasta resultado móvil. Entrega 1 sigue sin aceptación visual; medición de clics y cierre de A-01 pendientes | [Home escritorio](../qa_artifacts/av2-home-1365x900.png), [Home 369×545](../qa_artifacts/av2-home-369x545.png), [Herramientas escritorio](../qa_artifacts/av2-tools-1365x900.png), [Contacto escritorio](../qa_artifacts/av2-contact-1365x900.png), [Resultado Check móvil](../qa_artifacts/av2-check-result-369x545.png) | Revisión visual del promotor; atender observaciones antes de solicitar aceptación de Entrega 1 |
| 2026-10-17 | A-01 | Equipo técnico | Tercera ronda AV-24–AV-29: entrada del Check compacta, «Contenidos» homologado, mensaje de marca ampliado, sección activa y breadcrumbs accesibles. Las seis rutas se revisaron a 1365×900, 369×545 y 390×844 sin desbordamiento horizontal; 32 pruebas Django correctas y Check recorrido hasta resultado con datos ficticios. Entrega 1 aún requiere aceptación visual del promotor | [Check escritorio](../qa_artifacts/av3-check-1365x900.png), [Check móvil](../qa_artifacts/av3-check-369x545.png), [Home móvil](../qa_artifacts/av3-home-369x545.png), [Contenidos móvil](../qa_artifacts/av3-content-369x545.png), [Resultado Check móvil](../qa_artifacts/av3-check-result-369x545.png) | Presentar Entrega 1 para aprobación visual definitiva; mantener A-01 abierta hasta completar sus criterios |
| 2026-10-17 | A-01 / Entrega 1 | Promotor del proyecto | **APROBADA CON SALVEDADES.** Cierre visual de AV-01–AV-29, con AV-24–AV-29 resueltos según la evidencia de la tercera ronda. Favicon oficial, clics principales de A-01 y prueba en móvil físico pendientes. A-01 sigue EN CURSO; H2 pendiente de aceptación integral; D-10 permanece aprobada | [Verificación de Entrega 1](VERIFICACION.md), [Home móvil](../qa_artifacts/av3-home-369x545.png), [Entrada Check móvil](../qa_artifacts/av3-check-369x545.png) | Completar salvedades en sus actividades; preparar A-02 como siguiente capacidad funcional prioritaria conforme a D-04, sin iniciar Entrega 2 automáticamente |
| 2026-10-19 | A-02 / Entrega 2 | Equipo técnico | **EN CURSO.** Calculadora mensual Django con `Decimal`, tres entradas, cuatro resultados, casos de margen y eventos por interacción. 40 pruebas Django correctas; `manage.py check` correcto; Chrome sin JavaScript en 1365×900, 369×545 y 390×844 sin desbordamiento. No se declara A-02 terminada ni Entrega 2 aceptada | [Calculadora escritorio](../qa_artifacts/a02-calculator-1365x900.png), [Calculadora móvil 369×545](../qa_artifacts/a02-calculator-369x545.png), [Calculadora móvil 390×844](../qa_artifacts/a02-calculator-390x844.png), [Prueba visual](../qa_artifacts/a02_verify.cjs) | Revisión funcional y visual del promotor; O-08 debe integrar/verificar medición transversal antes del cierre de instrumentación |
| 2026-10-19 | A-02 / refinamiento AV-01–AV-07 | Equipo técnico | AV-01, AV-02, AV-03, AV-04, AV-05 y AV-07 resueltos: breadcrumb jerárquico, tarjetas móviles sin desborde, advertencia íntegra y legible, errores por campo, Limpiar por GET y moneda negativa con signo previo. **AV-06 parcial:** F5 reenvía el POST en Chrome; el token lo deduplica y Django redirige a GET vacío, sin persistir importes ni duplicar eventos. Evitar incluso ese reenvío requeriría conservar el resultado entre POST y GET o depender de JavaScript; se mantiene la solución mínima de D-04. 42 pruebas Django y revisión Chrome sin JavaScript en 1365×900, 369×545 y 390×844 correctas. A-02 permanece EN CURSO | [Resultado móvil](../qa_artifacts/a02-refined-positive-369x545.png), [Error móvil](../qa_artifacts/a02-refined-error-369x545.png), [Margen negativo móvil](../qa_artifacts/a02-refined-negative-369x545.png), [Prueba de navegador](../qa_artifacts/a02_refine_verify.cjs) | Revisión del promotor; completar O-08 y criterios pendientes antes de cerrar A-02 |
| 2026-10-19 | A-02 / AV-08 | Equipo técnico | **Estados visuales implementados:** positivo conserva cuatro tarjetas normales; cero usa advertencia ámbar; negativo usa alerta roja suave y destaca margen y explicación. Cada estado se identifica también por texto. Sin cambios a fórmulas, límites, validaciones ni eventos. 44 pruebas Django correctas; Chrome sin JavaScript en 1365×900, 369×545 y 390×844: cuatro tarjetas por estado, cifras exactas, sin desbordamiento y contraste medido superior a 7:1 en etiquetas y explicaciones. A-02 sigue EN CURSO; AV-06 y O-08 conservan sus salvedades | [Positivo móvil](../qa_artifacts/a02-state-positive-369x545.png), [Cero móvil](../qa_artifacts/a02-state-zero-369x545.png), [Negativo móvil](../qa_artifacts/a02-state-negative-369x545.png), [Prueba comparativa](../qa_artifacts/a02_states_verify.cjs) | Revisión visual del promotor antes de cerrar A-02; completar O-08 según plan |
| 2026-10-19 | A-02 / aceptación funcional y visual | Promotor del proyecto | **APROBADA CON SALVEDADES** la implementación funcional y visual de la calculadora, incluidos A02-AV01–AV08. Se acepta AV-06: F5 puede reenviar el POST, pero no duplica eventos y termina en GET vacío; no se añaden persistencia de importes ni JavaScript obligatorio. Se aprueban los estados positivo, cero y negativo de AV-08 tras revisión de escritorio y móvil. **A-02 y Entrega 2 siguen EN CURSO; D-04 permanece APROBADA; O-08 requiere integración y verificación transversal.** | [Verificación A-02](VERIFICACION.md), [D-04](decisiones/D-04_CALCULADORA_PUNTO_EQUILIBRIO.md), [Positivo escritorio](../qa_artifacts/a02-state-positive-1365x900.png), [Cero escritorio](../qa_artifacts/a02-state-zero-1365x900.png), [Negativo escritorio](../qa_artifacts/a02-state-negative-1365x900.png) | Integrar y verificar O-08 cuando se autorice; avanzar según secuencia de Entrega 2 sin declarar A-02 terminada |
| 2026-10-19 | A-05 / A-06 / Entrega 2 | Equipo técnico | **EN CURSO.** Se integró la sección Contenidos con artículos y videos publicados, administración editorial en el backoffice OTP, validación de enlaces YouTube y reproducción activada por el visitante. Sin publicaciones reales: estado vacío útil. Se verificó con contenido sintético temporal, eliminado al terminar; 53 pruebas Django y Chrome a 1365×900, 369×545 y 390×844 sin desbordamiento ni solicitud al reproductor antes del clic. A-09 no se cierra por esta integración parcial; A-01, A-02 y O-08 conservan su estado. | [Contenidos vacío escritorio](../qa_artifacts/a05a06-empty-1365x900.png), [Contenidos vacío móvil](../qa_artifacts/a05a06-empty-369x545.png), [Contenido sintético escritorio](../qa_artifacts/a05a06-synthetic-1365x900.png), [Contenido sintético móvil](../qa_artifacts/a05a06-synthetic-369x545.png), [Detalle sintético móvil](../qa_artifacts/a05a06-detail-390x844.png), [Prueba de navegador](../qa_artifacts/a05a06_verify.cjs) | Revisión funcional y visual del promotor; cargar contenido editorial real solo tras su aprobación, verificar en staging y completar criterios de cierre antes de marcar A-05/A-06 terminadas |
| 2026-10-19 | A-05 / A05-AV02–AV05 | Equipo técnico | **EN CURSO.** Se añadió editor Quill local al Admin, lista permitida de HTML saneada en servidor, selector de imágenes autorizadas, biblioteca JPG/PNG/WebP con miniaturas y validación real del archivo, imagen destacada, referencias protegidas y vista previa de borradores con OTP. Estado vacío sin filtros ni afirmación de publicaciones inexistentes. 57 pruebas Django y un recorrido Chrome con base aislada cubren creación, imagen, borrador, vista previa, publicación, edición y retiro; escritorio y móvil sin desbordamiento. No se creó contenido real ni se cambió A-06. | [Editor escritorio](../qa_artifacts/a05-editor-desktop.png), [Editor móvil](../qa_artifacts/a05-editor-mobile.png), [Biblioteca escritorio](../qa_artifacts/a05-media-admin-desktop.png), [Biblioteca móvil](../qa_artifacts/a05-media-admin-mobile.png), [Artículo móvil sintético](../qa_artifacts/a05-article-mobile.png), [Prueba de navegador](../qa_artifacts/a05_editor_browser.cjs) | Revisión del promotor; contenido editorial aprobado y almacenamiento persistente O-03 antes de publicar en infraestructura de despliegue. A-05/A-06 siguen EN CURSO |
| 2026-10-20 | A-05 / A05-AV09–AV10 | Equipo técnico | **EN CURSO.** Quill Table Better 1.2.3, compatible con Quill 2, permite insertar y editar tablas; nh3 conserva solo etiquetas y atributos de tabla necesarios. El caso sintético Mes/Pedidos/Variación mantuvo encabezados, 12 celdas, alineación, borrador, reapertura, vista previa, publicación y retiro. Una tabla de ocho columnas se desplaza dentro de su bloque a 369 y 390 px sin desbordar la página. Se confirmó que Quill guardaba espacios no separables de manera generalizada; se normalizan al guardar y al mostrar artículos existentes, sin alterar su texto almacenado. 61 pruebas Django, recorrido Chrome aislado, check y migraciones correctos. A-05/A-06 permanecen EN CURSO. | [Editor con tabla](../qa_artifacts/a05-table-editor-desktop.png), [Vista previa](../qa_artifacts/a05-table-preview-desktop.png), [Publicado móvil](../qa_artifacts/a05-table-public-369.png), [Tabla ancha móvil](../qa_artifacts/a05-table-wide-369.png), [Prueba de navegador](../qa_artifacts/a05_table_browser.cjs) | Revisión funcional y visual del promotor; contenido editorial real sujeto a aprobación. O-03 pendiente para persistencia de medios en despliegue. Sin commit, push ni despliegue en esta ronda |
| 2026-10-20 | A-05 / A-06 / A05-AV09–AV10 | Promotor del proyecto | **APROBADOS Y CERRADOS EN ALCANCE FUNCIONAL/VISUAL LOCAL.** El promotor confirmó editor, biblioteca, tablas, vista previa, publicación y retiro de artículos, y reproducción efectiva de YouTube. La base local conserva un artículo y un video sintéticos como borradores; no hay publicaciones sintéticas visibles. 61 pruebas Django, recorridos Chrome aislados, `manage.py check`, migraciones y `git diff --check` correctos antes de versionar. No se cierran Entrega 2, H2–H4, A-09 ni O-03. | [Verificación A-05/A-06](VERIFICACION.md), [tabla publicada móvil](../qa_artifacts/a05-table-public-369.png), [tabla ancha móvil](../qa_artifacts/a05-table-wide-369.png) | Preparar contenido real revisado y resolver O-03 y controles de publicación en sus actividades; no iniciar A-07 en este cierre |
| 2026-10-20 | A-07 / Entrega 2 | Equipo técnico | **EN CURSO, listo para revisión.** `/contacto/` recibe comentario sin datos personales o solicitud con correo para respuesta; registra estado y fecha, confirma por GET posterior, limita la finalidad a atención y permite seguimiento en backoffice OTP. La notificación local usa destinatario configurable; su fallo conserva la solicitud y queda visible. Pruebas de A-07 y regresión core/Check correctas; Chrome sin JavaScript en 1365×900, 369×545 y 390×844 sin desbordamiento. La suite completa detecta un bloqueo de archivo temporal en una prueba preexistente de medios de A-05 en Windows, descrito en VERIFICACION. | [Verificación A-07](VERIFICACION.md), [Contacto escritorio](../qa_artifacts/a07-contact-1365x900.png), [Contacto móvil](../qa_artifacts/a07-contact-369x545.png), [Error móvil](../qa_artifacts/a07-contact-error-369x545.png) | Revisión funcional y visual del promotor. O-04, O-07, O-08, aviso jurídico y prueba de dispositivo físico continúan por separado; no publicar |
| 2026-10-21 | A-07 / A07-AV01 | Equipo técnico | **EN CURSO, listo para revisión del promotor.** Comentario y solicitud exigen tipo, mensaje, nombre y correo válido. Se eliminó la casilla pública de respuesta, sin agregar marketing ni otros datos. El modelo y la tabla existentes permanecen compatibles con registros históricos sin nombre/correo; no hay migración nueva. Se cerraron en las pruebas de A-05 las respuestas de imagen que retenían archivos en Windows. Suite completa de 71 pruebas correcta con directorio temporal escribible, check, migraciones y diff sin incidencias; Chrome sin JavaScript en escritorio y dos tamaños móviles, sin desbordamiento. | [Verificación A07-AV01](VERIFICACION.md), [Formulario escritorio](../qa_artifacts/a07-contact-1365x900.png), [Formulario móvil](../qa_artifacts/a07-contact-369x545.png), [Error móvil](../qa_artifacts/a07-contact-error-369x545.png) | Revisión funcional y visual del promotor; O-04, O-07, O-08 y revisión jurídica siguen abiertos; no publicar ni cerrar A-07 |
| 2026-10-21 | A-07 / bandeja ligera | Equipo técnico | **EN CURSO, listo para revisión.** Se amplió el Django Admin OTP sobre `leads_contactsubmission`: lista con remitente, estado, categoría y fecha; filtros por categoría/estado; detalle y notas; conteos globales de recibidos y pendientes (nuevo o en seguimiento) calculados desde la base. No hay tabla, CRM ni página pública nuevos. QA visual aislada con tres registros sintéticos en base de prueba: escritorio y 390×844 sin desbordamiento. Suite Django completa de 72 pruebas correcta; fallo de archivo temporal de A-05 resuelto mediante cierre de respuestas en sus pruebas. | [Verificación](VERIFICACION.md), [Bandeja escritorio](../qa_artifacts/a07-inbox-1365x900.png), [Bandeja móvil](../qa_artifacts/a07-inbox-390x844.png), [Detalle](../qa_artifacts/a07-inbox-detail-1365x900.png) | Revisión del promotor; O-04, O-07, O-08 y validación jurídica independientes. Sin commit, push ni despliegue |
| 2026-10-21 | A-07 / cierre local | Promotor del proyecto | **APROBADA Y CERRADA EN ALCANCE FUNCIONAL/VISUAL LOCAL.** Aceptados A07-AV01, formulario, persistencia, bandeja OTP y corrección aislada del archivo temporal de A-05. La suite completa de 72 pruebas, check, migraciones y revisión de diff sustentan el cierre técnico; las capturas corresponden a datos sintéticos. Entrega 2 y los hitos superiores permanecen abiertos. | [Verificación A-07](VERIFICACION.md), [Contacto móvil](../qa_artifacts/a07-contact-390x844.png), [Bandeja móvil](../qa_artifacts/a07-inbox-390x844.png) | Resolver O-02, O-04, O-07, O-08 y validación jurídica en sus actividades; sin despliegue |
| 2026-10-21 | A-03 / J4 | Equipo técnico | **EN CURSO.** Se preparó el formulario y la entrega privada del Mapa de Caja PyME v0.3 conforme a D-05. Diez pruebas focalizadas y 82 pruebas Django completas correctas; check, migraciones y diff sin incidencias. Chrome en escritorio y móvil sin desbordamiento. El Excel definitivo no está en el equipo; la interfaz bloquea la solicitud y evita prometer un correo o archivo inexistente. La migración se aplicó a SQLite local; correo local y concurrencia sin prueba PostgreSQL. | [Verificación A-03](VERIFICACION.md), [escritorio](../qa_artifacts/a03-resource-desktop.png), [móvil](../qa_artifacts/a03-resource-mobile.png) | Integrar el Excel externo y revisar con el promotor; después verificar PostgreSQL y pendientes operativos en sus IDs |
| 2026-10-22 | A-03 / cierre funcional local | Promotor del proyecto | **APROBADA EN ALCANCE FUNCIONAL LOCAL.** El promotor completó la descarga manual del Excel definitivo. Se corrigió el rechazo CSRF de `Origin: null` mediante `Referrer-Policy: strict-origin` en la página privada; un origen ajeno permanece rechazado. La suite completa de 83 pruebas Django fue correcta. No se conserva captura de la descarga para evitar exponer el enlace privado. Entrega 2, H2 y H3 permanecen abiertos. | [Verificación A-03](VERIFICACION.md) | O-02, O-03, O-04, O-07, O-08, prueba de concurrencia en PostgreSQL y revisión jurídica en sus actividades; sin despliegue |
| 2026-10-22 | B-01 / primer incremento | Equipo técnico | **EN CURSO.** Catálogo y ficha dinámicos en `/tienda/` y `/tienda/<slug>/`; modelo y Admin OTP para borrador, publicación, retiro y vista previa protegida. Imagen editorial reutilizable sin exponer borradores. Segundo producto sintético creado desde Admin en prueba automatizada sin rutas ni plantillas adicionales. Suite Django de 88 pruebas y recorrido visual aislado de escritorio/móvil correctos. Sin compra ni entrega comercial. | [Verificación B-01](VERIFICACION.md), [catálogo escritorio](../qa_artifacts/b01-catalog-desktop.png), [ficha móvil](../qa_artifacts/b01-detail-mobile.png), [Admin](../qa_artifacts/b01-admin-desktop.png) | Revisión funcional y visual del promotor; definición de la primera ficha comercial. H5/H6 y B-02–B-08 abiertos; sin despliegue |
| 2026-10-22 | B-01 / piloto de Checkout TEST | Equipo técnico | **EN CURSO, listo para revisión.** Se añadió un Payment Link TEST opcional al producto con validación estricta de HTTPS y `buy.stripe.com/test_`. El botón de prueba aparece bajo el precio solo con producto publicado, entorno TEST, `DEBUG=1` e interruptor `STORE_TEST_CHECKOUT_ENABLED=1`. No se asignó el enlace de $499 a ningún producto, incluido el DEMO de $299. Suite Django de 90 pruebas correcta; Chrome verificó ficha y enlace sintéticos a escritorio y móvil, interceptando la navegación sin contactar Stripe. No hay cargos ni entrega de archivos. | [Verificación B-01](VERIFICACION.md), [ficha TEST escritorio](../qa_artifacts/b01-detail-desktop.png), [ficha TEST móvil](../qa_artifacts/b01-detail-mobile.png) | Revisión del promotor; conservar H5/H6 y B-02–B-08 abiertos. Sin commit, push ni despliegue |
| 2026-10-22 | B-01 / cierre funcional y visual local | Promotor del proyecto | **APROBADA EN ALCANCE LOCAL.** El promotor revisó la tienda, la ficha del producto publicado y completó un pago simulado desde el Checkout TEST del Simulador de Crédito. La base local confirma que el producto publicado coincide con las referencias TEST y $499 MXN; el DEMO de $299 no tiene ese enlace. Stripe tiene configurada una redirección de retorno a `/tienda/`, pero la navegación final en navegador sigue pendiente de confirmación. Última suite Django reportada: 90 pruebas correctas. No se habilitan ventas LIVE ni entrega comercial. | [Verificación B-01](VERIFICACION.md), [ficha TEST escritorio](../qa_artifacts/b01-detail-desktop.png), [ficha TEST móvil](../qa_artifacts/b01-detail-mobile.png) | H5/H6, B-02–B-08, Checkout Sessions, webhook, órdenes, derechos, correo comercial, almacenamiento definitivo y condiciones fiscales/jurídicas/operativas permanecen abiertos; sin despliegue |
| 2026-10-23 | D-02 / C-01 | Promotor del proyecto / equipo técnico | **D02-AV01–AV03 APROBADAS; C-01 EN CURSO.** Se sustituyó el máximo absoluto por 30 minutos renovables desde actividad válida, se exceptuó `/privacidad/` sin renovar vigencia y se ligaron los formularios a su ejecución para rechazar los obsoletos. Se conservó trazabilidad de D-02 original y no se cerró C-02 ni H1. | [Decisión D-02](decisiones/D-02_CONTEXTO_ACTIVO_CHECK.md), [verificación C-01](VERIFICACION.md) | Revisión funcional del promotor; concurrencia real en PostgreSQL y criterios restantes de H1 en sus actividades |
| 2026-10-23 | C-01 / captura / Privacidad | Promotor del proyecto | **ACEPTACIÓN FUNCIONAL LOCAL.** El promotor aprobó C-01, la presentación y los textos provisionales de captura, el enlace al aviso existente y el retorno contextual de Privacidad. D-02 queda aprobada y actualizada. En Chrome se verificaron pestañas múltiples, rechazo de formularios obsoletos, cierre de la pestaña del aviso, regreso desde Herramientas y visita directa; 76 pruebas Django pertinentes, suite completa de 100 pruebas y dos recorridos de navegador correctos. La casilla C-01 sigue abierta por concurrencia PostgreSQL no comprobada. | [Verificación y capturas](VERIFICACION.md), [D-02](decisiones/D-02_CONTEXTO_ACTIVO_CHECK.md) | C-02 y otros trabajos de H1, C-06/D-06 legal, concurrencia real PostgreSQL y demás gates pendientes; sin despliegue |
| 2026-10-26 | CI PostgreSQL / hito local C-01 | Equipo técnico | **CI DESBLOQUEADO.** Se aislaron con `TransactionTestCase` las pruebas de archivos streaming y se conservaron cierres de respuesta y recursos. GitHub Actions: 2/2 pruebas concurrentes A-03, módulos de lead magnet, tienda y contenidos, y suite completa de 100/100 correctas; check y migraciones sin incidencias. No se modificó lógica de negocio. | [Run 40416826119](https://github.com/EdgarTrejoh/metodo_productivo/actions/runs/40416826119), [verificación](VERIFICACION.md) | C-01 conserva abierta su verificación de concurrencia propia en PostgreSQL; C-02, C-06/D-06, H1 y O-02 siguen pendientes; sin despliegue |
| 2026-10-29 | INF-LOCAL-01 / Docker AV-01 y AV-02 | Promotor del proyecto | **APROBADO Y CERRADO EN DESARROLLO LOCAL.** El promotor confirmó el recurso privado, la descarga y el backoffice con usuario, contraseña y TOTP; creó un producto sintético en borrador, comprobó que no aparece públicamente y que persiste tras reiniciar contenedores. Las pruebas técnicas de Docker y PostgreSQL se registran por separado. SQLite permanece intacto. | [Verificación](VERIFICACION.md), [instrucciones Docker](../README.md) | C-01 concurrente en PostgreSQL, C-02, C-06/D-06, O-02, H1 y gates superiores siguen abiertos; no hay despliegue productivo |
| 2026-10-29 | O-01 / cierre administrativo | Promotor del proyecto | **CERRADA / ACEPTADA EN SU ALCANCE.** Se aceptó la preparación segura de staging equivalente en entorno local aislado, con 103/103 pruebas Docker/PostgreSQL y 103/103 Windows/SQLite, `check`, migraciones y `git diff --check` correctos. `security.W005` y `security.W021` permanecen abiertas. | [Verificación O-01](VERIFICACION.md) | O-02 pendiente y sujeto a decisiones explícitas del gate; C-02 lista para aceptación formal por separado. Sin despliegue GCP |
| 2026-11-03 | O08-01 / instrumentación local | Promotor del proyecto | **ACEPTADO en alcance técnico y funcional local.** Se instrumentaron páginas públicas, CTA principales de Home y uso efectivo de la calculadora con identificador técnico de sesión; la calificación local se registra una vez. El periodo local no integra el gate oficial. D-08 se homologó con D-02: 30 minutos renovables, sin máximo absoluto, preservando la referencia histórica sustituida. | [Verificación O08-01](VERIFICACION.md), [D-08](decisiones/D-08_MEDICION_GATE_FASE_A.md) | Completar y verificar O-08/O-09 en sus alcances; A-01, A-02 y H5 siguen abiertos; sin autorización de despliegue |
| 2026-11-03 | O08-FIX-01 / revisión técnica local | Promotor del proyecto | **ACEPTADO en alcance local.** Se corrigieron y verificaron claves de páginas dinámicas, manejo de `Referer` inválido e integridad de UUID para CTA y herramienta. Chrome local con base sintética aislada comprobó navegación, recargas, artículos distintos, CTA, enlace sin JavaScript, calculadora y referente inválido. Suites completas SQLite y PostgreSQL: 125/125 cada una. | [Verificación O08-FIX-01](VERIFICACION.md), [recorrido Chrome](../qa_artifacts/o08_fix_browser.cjs) | O-08/O-09, A-01, A-02 y H5 siguen abiertos; sin autorización de despliegue |

## Regla común de terminado

Una actividad se marca `[x]` cuando tiene: implementación o decisión aprobada, prueba adecuada al riesgo, evidencia enlazada, documentación operativa actualizada y responsable de operación definido. Para publicar, además debe pasar en staging y no mantener defectos críticos abiertos.

## Actualización MP-INT-02 — 26 de noviembre de 2026

**Candidato técnico aislado; aceptación manual pendiente.** La rama `integracion/cierre-local-2026-11-26` conserva la arquitectura financiera B-02A–B-03E1, integró la operación pública local y ejecutó 224/224 pruebas PostgreSQL. Una compra auténtica de Stripe TEST quedó confirmada por webhook firmado y rol financiero separado; Mailpit, descarga privada, recuperación, Check PyME, PDF, calculadora y recurso Excel se recorrieron en navegador. `start-local.ps1` se probó tras detener los servicios aislados, con persistencia de pedido y mensajes. Véase [reporte de implementación](MP-INT-02_IMPLEMENTACION_LOCAL_2026-11-26.md).

Las altas nuevas de artículo, video y producto se realizaron desde Django Admin con sesión OTP y aparecieron en el portal público. El producto recibió una versión PDF privada y una acción administrativa creó/verificó su Product y Price Stripe TEST; abrió Checkout TEST por 20.00 MXN, que se canceló sin derecho digital. La compra pagada y entregada corresponde al primer producto sintético. Se consultaron desde Admin los listados de pedidos, evidencias financieras, entrega, descargas, recuperación, diagnósticos y leads. Siguen **abiertas** la reproducción externa del video, la navegación visual móvil a 390 px efectivos, el recorrido externo de Inflación Copilot y la estrategia definitiva de traslado de datos históricos. En Chrome, la página de retorno a 433 px efectivos no mostró desbordamiento, pero falló la captura visual. Cancelación y rechazo de tarjeta se verificaron en Checkout TEST: los pedidos respectivos quedaron sin pago confirmado ni derecho digital. El portal operativo en 8767/8768 permanece separado; no se aplicaron allí migraciones integradas. La aceptación del promotor y cualquier fusión a `main` requieren decisión posterior. Las referencias históricas anteriores de B-02/B-03 describen sus fechas respectivas y no el estado del candidato aislado.

## Estado vigente de MP-INT-02 — integración funcional local (11 de diciembre de 2026)

El candidato funcional local TEST `a28c735a28446e6b093eb917c9b186fea97c2bba`, identificado por la etiqueta anotada local `mp-int-02-local-functional-2026-12-11`, aprobó 422/422 pruebas PostgreSQL y 5/5 JavaScript. La primera corrida fallida (421/422) y su corrección focalizada se conservan como historial. La [matriz vigente de 34 observaciones](MP-INT-02_BACKLOG_OBSERVACIONES_2026-11-27.md) y la [evidencia técnica](MP-INT-02_IMPLEMENTACION_LOCAL_2026-11-26.md) sustituyen las afirmaciones de estado provisional de los cortes anteriores **sólo para conocer el estado actual**; esos cortes permanecen intactos como historia.

OBS-03 se cierra en alcance local por la trazabilidad de commits, cambios preservados y candidato reconciliado; OBS-06 se cierra en alcance local mediante esta actualización del plan sin borrar su historia. Las cinco variantes rastreadas aún pendientes en `main` siguen preservadas para selección editorial o visual posterior. OBS-05 conserva pendiente la decisión sobre datos históricos no sintéticos: las transacciones sintéticas TEST se preservan como evidencia y **se excluyen del traslado a producción**. No se infiere de estos cierres una fusión con `main`, aceptación de staging ni habilitación de cobros LIVE. La apertura informativa y la tienda comercial tienen gates distintos en el backlog; O-02 y la autorización de despliegue siguen pendientes.

### Referencia visual de HV-08.01

El 15 de diciembre de 2026 el promotor aprobó el diseño del catálogo TI-01 del archivo `MP_Store_V03-E.html`, SHA-256 `b7fdbec7d4af7782fc4fa5eeffbdf81d2062006367c349f84fb3f36281712fe4`. Esta referencia se suma a los siete prototipos de v1.6. La base de integración es `6a8185024c91dee0a1c430050ead7af0036e97d1`.

La decisión del promotor sustituye la visibilidad condicionada del prototipo. «Cómo funciona» conserva sus tres pasos y la aclaración «Para productos habilitados para compra.» en todo momento, incluso sin productos o con la compra deshabilitada. La guía es informativa e independiente de la disponibilidad comercial y financiera. El alcance se limita al catálogo de `/tienda/`. TI-02 a TI-06 quedan fuera de esta intervención.

### Evidencia de HV-08.01

El 15 de diciembre de 2026 el promotor aceptó definitivamente la implementación del catálogo de Tienda V03-E (TI-01). Aceptó los seis estados comprobados, la guía «Cómo funciona» siempre visible e independiente del flujo financiero y la conservación de las condiciones comerciales, rutas y reglas de negocio. Aceptó sin correcciones las variaciones menores de renderizado en el logotipo, imágenes y bordes de las capturas de control.

Se conservan las 30 capturas y los resultados de la integración sin repetir pruebas locales durante el cierre.

| Catálogo operativo | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Inicial](../qa_artifacts/hv08-01-store-live-1365x900.png) | [Completa](../qa_artifacts/hv08-01-store-live-1365x900-full.png) |
| 390 × 844 | [Inicial](../qa_artifacts/hv08-01-store-live-390x844.png) | [Completa](../qa_artifacts/hv08-01-store-live-390x844-full.png) |
| 369 × 545 | [Inicial](../qa_artifacts/hv08-01-store-live-369x545.png) | [Completa](../qa_artifacts/hv08-01-store-live-369x545-full.png) |

- Se compararon el catálogo operativo de tres productos y cinco variantes en memoria. Se comprobó el [catálogo vacío](../qa_artifacts/hv08-01-store-empty-390x844-full.png), un producto [sin imagen](../qa_artifacts/hv08-01-store-one-1365x900-full.png) con compra deshabilitada y habilitada, un producto [con imagen](../qa_artifacts/hv08-01-store-image-390x844-full.png) y [varios productos con textos extensos](../qa_artifacts/hv08-01-store-many-390x844-full.png).
- Las 54 comparaciones del contenido en nueve tamaños coincidieron al igualar los datos y aplicar la decisión del promotor. No hubo desbordamiento horizontal. Se verificaron los tres pasos, los resúmenes completos, precios, moneda, foco, teclado, puntero y movimiento reducido.
- Las tres fichas y la recuperación respondieron HTTP 200. Pasaron las cinco pruebas focalizadas en memoria. Se revisaron las siete pantallas aceptadas anteriormente. No se modificaron productos operativos ni se realizaron compras TEST.

UAT-05 permanece abierta para las 17 pantallas restantes y los elementos complementarios.

### Referencia visual de HV-08.02

El 15 de diciembre de 2026 el promotor aprobó el diseño de la ficha comercial TI-02, archivo `MP_StoreDetail_V03-E.html`, SHA-256 `e3bb23f4ecc236cb5ba484ed9335bb65a5aa69a7ed088c4d8294ebe3b18ac86b`. Base de integración `7aec21d8712fb19c7423f2a5df1946f87d1e674f`.

La ficha muestra la portada completa solo si existe. La caja de compra precede al contenido en móvil y permanece fija al desplazarse en escritorio solo si cabe completa. En la vista previa privada se conservan los datos registrados y se omite la caja solo si carece de datos aplicables. No se ofrecen compra ni recuperación en esa vista. La autorización se limita a TI-02 y conserva el flujo comercial TEST vigente.

### Evidencia de HV-08.02

El 15 de diciembre de 2026 el promotor aceptó definitivamente la Ficha del producto V03-E (TI-02). Aceptó los ocho estados comprobados, las vistas previas privadas, el comportamiento sticky de la caja de compra mediante `store_detail.js`, la actualización de las pruebas focalizadas y la conservación de los contratos comerciales y financieros.

Se conservaron las 44 capturas y los resultados de la integración sin repetir pruebas locales durante el cierre.

| Simulador de crédito | Vista inicial | Página completa |
|---|---|---|
| 1365 × 900 | [Inicial](../qa_artifacts/hv08-02-detail-live-1365x900.png) | [Completa](../qa_artifacts/hv08-02-detail-live-1365x900-full.png) |
| 390 × 844 | [Inicial](../qa_artifacts/hv08-02-detail-live-390x844.png) | [Completa](../qa_artifacts/hv08-02-detail-live-390x844-full.png) |
| 369 × 545 | [Inicial](../qa_artifacts/hv08-02-detail-live-369x545.png) | [Completa](../qa_artifacts/hv08-02-detail-live-369x545-full.png) |

- Coincidieron exactamente 77 de 81 comparaciones del contenido en nueve resoluciones. El promotor aceptó sin correcciones las cuatro variaciones de 238 píxeles cada una a 1051 px en la guía de compra. No hubo desbordamiento horizontal.
- Se revisaron productos con compra TEST habilitada y [sin compra](../qa_artifacts/hv08-02-detail-off-1365x900-full.png), con imagen completa y [sin portada](../qa_artifacts/hv08-02-detail-second-1365x900-full.png), [textos y precios extensos](../qa_artifacts/hv08-02-detail-long-390x844-full.png) y condiciones de entrega presentes o [ausentes](../qa_artifacts/hv08-02-detail-noTerms-390x844-full.png).
- Las vistas previas [completa](../qa_artifacts/hv08-02-detail-preview-1365x900-full.png) e [incompleta](../qa_artifacts/hv08-02-detail-partial-1365x900-full.png) conservaron la privacidad y omitieron compra y recuperación. La caja apareció antes del contenido en móvil. En escritorio permaneció visible al desplazarse a [900 px](../qa_artifacts/hv08-02-detail-scroll-1365x900.png) y 1050 px de alto, y siguió el flujo normal a [480 px](../qa_artifacts/hv08-02-detail-scroll-1365x480.png) y 600 px.
- Pasaron las siete pruebas focalizadas. Se verificaron POST, CSRF, correspondencia de `intent` con la sesión y autorización de la vista previa. No se inició ninguna compra ni se generaron eventos financieros.

UAT-05 sigue abierta para las 16 pantallas restantes y los elementos complementarios. HV-08.03 / TI-03 requiere instrucciones expresas del promotor.

### Referencia visual de HV-08.04

El 15 de diciembre de 2026 el promotor aprobó Estado del pedido V03-E y las precisiones de presentación de TI-04. Prototipo `MP_StoreResult_V03-E.html`, SHA-256 `25b0b286f5910f16b7217f6bc392221917338bc904d5fd46e9bd58517b06c1a4`. Base `17d1fe785a681ec8dc12ac151fd4db5b52b2e957`. Se adelantó TI-04 por autorización expresa. TI-03 conserva su identificador y sigue pendiente.

La página `/tienda/resultado/` usa la selección por sesión y pedido. La presentación conserva los textos de `_result_projection()`, los atributos de `_result_payload()`, los datos históricos y las fechas locales de Django. Solo `can_restart` autoriza mostrar el formulario POST de nueva compra. La marca terminal detiene la consulta automática. El derecho concedido no acredita recepción del correo, descarga, cuotas ni vigencia.

### Evidencia de HV-08.04

El 15 de diciembre de 2026 el promotor aceptó definitivamente la implementación visual de Estado del pedido V03-E (TI-04). Aceptó los siete estados, la consistencia entre la vista inicial de Django y las actualizaciones JSON, la jerarquía de acciones según las autorizaciones del servidor y el tratamiento de los fallos temporales y del límite de actualización. También aceptó la distinción entre pago, derecho de descarga y disponibilidad efectiva, las adaptaciones de JavaScript y pruebas focalizadas, las variaciones menores de renderizado y los límites de la validación aislada. Se conservaron las 75 capturas sin repetir pruebas locales durante el cierre.

La tabla enlaza capturas completas de Chrome en escritorio y móvil y el resultado tras actualizar mediante JSON controlado. Se utilizaron datos ficticios en memoria. Las variantes «nueva compra» representan la autorización visible del servidor sin enviar el formulario.

| Estado | Consulta automática | Acción principal | 1365 × 900 | 390 × 844 | 369 × 545 | Comparación con JSON |
|---|---|---|---|---|---|---|
| pending | Sí | Consultar de nuevo | [Ver](../qa_artifacts/hv08-04-result-pending-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-pending-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-pending-369x545-full.png) | Inicial |
| observed | Sí | Consultar de nuevo | [Ver](../qa_artifacts/hv08-04-result-observed-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-observed-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-observed-369x545-full.png) | [Coincide](../qa_artifacts/hv08-04-transition-pending-observed-390.png) |
| confirmed | No | Recuperar el acceso | [Ver](../qa_artifacts/hv08-04-result-confirmed-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-confirmed-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-confirmed-369x545-full.png) | [Coincide](../qa_artifacts/hv08-04-transition-pending-confirmed-390.png) |
| confirmed con nueva compra | No | Recuperar el acceso | [Ver](../qa_artifacts/hv08-04-result-confirmed-new-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-confirmed-new-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-confirmed-new-369x545-full.png) | [Coincide](../qa_artifacts/hv08-04-transition-observed-confirmed-new-390.png) |
| issue | No | Escribir a soporte | [Ver](../qa_artifacts/hv08-04-result-issue-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-issue-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-issue-369x545-full.png) | [Coincide](../qa_artifacts/hv08-04-transition-pending-issue-390.png) |
| closed | No | Volver a la tienda | [Ver](../qa_artifacts/hv08-04-result-closed-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-closed-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-closed-369x545-full.png) | [Coincide](../qa_artifacts/hv08-04-transition-pending-closed-390.png) |
| closed con nueva compra | No | Iniciar una compra nueva | [Ver](../qa_artifacts/hv08-04-result-closed-new-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-closed-new-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-closed-new-369x545-full.png) | [Coincide](../qa_artifacts/hv08-04-transition-pending-closed-new-390.png) |
| choices | No | Seleccionar pedido | [Ver](../qa_artifacts/hv08-04-result-choices-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-choices-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-choices-369x545-full.png) | Solo HTML |
| missing | No | Recuperar una compra | [Ver](../qa_artifacts/hv08-04-result-missing-1365x900-full.png) | [Ver](../qa_artifacts/hv08-04-result-missing-390x844-full.png) | [Ver](../qa_artifacts/hv08-04-result-missing-369x545-full.png) | Solo HTML |

- Las 81 comparaciones del contenido principal coincidieron con el prototipo al igualar datos, mensajes autorizados y etiquetas, retirar los simuladores y usar movimiento reducido. Se revisaron las tres ventanas indicadas y los anchos 760, 761, 850, 851, 1050 y 1051 px a 900 px de alto, sin desbordamiento horizontal.
- Se comprobaron las transiciones de la tabla, la [confirmación desde entrega en revisión](../qa_artifacts/hv08-04-transition-observed-confirmed-390.png), el [fallo temporal](../qa_artifacts/hv08-04-transition-pending-fail-390.png), la [recuperación posterior](../qa_artifacts/hv08-04-transition-retry-confirmed-390.png) y el [límite de 60 segundos](../qa_artifacts/hv08-04-timeout-390.png) con cancelación de la consulta pendiente. Las 16 capturas de actualizaciones exitosas en escritorio y móvil coincidieron con los estados iniciales equivalentes. La consulta mantuvo el mismo pedido.
- Se verificaron teclado, foco, puntero, regiones de aviso, copia con portapapeles simulado y [selección manual](../qa_artifacts/hv08-04-manual.png). Se compararon las nueve pantallas anteriores en tres tamaños. Se observaron variaciones de rasterizado sin cambios en sus archivos ni carga de estilos o scripts de TI-04.
- Pasaron 12 pruebas de Django en SQLite en memoria y 12 de JavaScript. En la prueba de confirmación que requiere PostgreSQL se actualizó únicamente la comprobación de presentación terminal, ya que copiar la referencia requiere el script. Ese caso de integración no se ejecutó en este corte. Se verificó la ausencia de consultas automáticas en estado terminal de forma aislada.
- Las 75 capturas no acreditan una transacción real. No se iniciaron compras ni se cambiaron pedidos operativos. UAT-03 permanece abierta para la acreditación operativa integral. UAT-05 sigue abierta para las 15 pantallas restantes y los elementos complementarios. TI-03, TI-05 y TI-06 requieren instrucciones expresas del promotor.

### Referencia visual de HV-08.05

El 15 de diciembre de 2026 el promotor aprobó el diseño Acceso y descarga V03-E (TI-05) y sus precisiones técnicas. Prototipo `MP_StoreAccess_V03-E.html`, SHA-256 `fdb3b6b688b92b3c7eea503ab399a86da28b4cc87af891bed805a0a32b2b7036`. Base `480c5262d0a01e491ecf6ceea8e488ff284911af` en main.

### Evidencia de HV-08.05

El 15 de diciembre de 2026 el promotor otorgó su visto bueno definitivo a Acceso y descarga V03-E (HV-08.05 · TI-05). Tras la corrección del POST con CSRF, comprobó el acceso vigente con tres descargas restantes, descargó el archivo Excel, lo abrió y confirmó que quedaban dos descargas. Esta validación del promotor complementa los ensayos aislados que se detallan a continuación. Se conservaron las 42 capturas sin repetir pruebas ni consumir descargas durante el cierre.

Al cierre de HV-08.05, el promotor había aceptado 11 de las 25 pantallas.

Chrome, respuestas Django aisladas, identificadores y datos ficticios. Se comparó el contenido principal de los 14 escenarios en 1365 × 900, 390 × 844, 369 × 545 y anchos de 760, 761, 850, 851, 1050 y 1051 px a 900 px de alto. Coincidieron las 126 comparaciones sin desbordamiento horizontal. La referencia se preparó sin simuladores, con Inter local, la altura de cabecera compartida y los mismos textos y datos dinámicos. La página usa el logotipo oficial, la zona horaria de Django, la etiqueta de cuota con dos puntos y el texto vigente de cuota agotada. Cada rechazo muestra el panel genérico con el mensaje escapado del servidor.

| Escenario | 1365 × 900 | 390 × 844 | 369 × 545 |
|---|---|---|---|
| 5 restantes | [Ver](../qa_artifacts/hv08-05-access-q5-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-q5-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-q5-369x545-full.png) |
| 3 restantes | [Ver](../qa_artifacts/hv08-05-access-q3-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-q3-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-q3-369x545-full.png) |
| 2 restantes | [Ver](../qa_artifacts/hv08-05-access-q2-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-q2-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-q2-369x545-full.png) |
| Última descarga | [Ver](../qa_artifacts/hv08-05-access-q1-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-q1-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-q1-369x545-full.png) |
| Agotadas, sin formulario | [Ver](../qa_artifacts/hv08-05-access-q0-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-q0-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-q0-369x545-full.png) |
| Enlace inválido | [Ver](../qa_artifacts/hv08-05-access-invalid-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-invalid-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-invalid-369x545-full.png) |
| Enlace inválido o reemplazado | [Ver](../qa_artifacts/hv08-05-access-replaced-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-replaced-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-replaced-369x545-full.png) |
| Vigencia vencida | [Ver](../qa_artifacts/hv08-05-access-expired-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-expired-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-expired-369x545-full.png) |
| Acceso no disponible | [Ver](../qa_artifacts/hv08-05-access-unavailable-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-unavailable-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-unavailable-369x545-full.png) |
| Archivo en revisión | [Ver](../qa_artifacts/hv08-05-access-review-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-review-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-review-369x545-full.png) |
| Límite al autorizar | [Ver](../qa_artifacts/hv08-05-access-limit-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-limit-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-limit-369x545-full.png) |
| Sin confirmación vigente | [Ver](../qa_artifacts/hv08-05-access-unconfirmed-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-unconfirmed-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-unconfirmed-369x545-full.png) |
| Versión no disponible | [Ver](../qa_artifacts/hv08-05-access-version-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-version-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-version-369x545-full.png) |
| Pérdida de vigencia al autorizar | [Ver](../qa_artifacts/hv08-05-access-stale-1365x900-full.png) | [Ver](../qa_artifacts/hv08-05-access-stale-390x844-full.png) | [Ver](../qa_artifacts/hv08-05-access-stale-369x545-full.png) |

- Pasaron cuatro pruebas Django en memoria, incluidas la consulta sin consumo existente y la transferencia simulada. Se conservaron POST, CSRF, identificador, token y respuestas HTTP. Pasaron tres pruebas JavaScript. Chrome comprobó el POST interceptado con y sin JavaScript, el bloqueo de cuatro segundos sin reintentos ni descuento local, la selección manual, la referencia extensa, el foco por teclado, el cambio al pasar el puntero y el movimiento reducido. La copia usa únicamente la referencia comercial.
- Antes de corregir el POST, las respuestas de las vistas de acceso y descarga (HTML 200, denegaciones 403, método 405 y transferencia 200) devolvieron `Referrer-Policy: no-referrer` y `Cache-Control: private, no-store`. El HTML incluye `noindex,nofollow`. El 403 por CSRF ausente se genera antes de las vistas, conserva `same-origin` y carece de `Cache-Control`. Su cobertura requeriría intervenir fuera del alcance autorizado.
- La pantalla utiliza recursos locales sin analítica ni parámetros privados adicionales. El token permanece en la ruta contractual. Los registros de infraestructura que incluyan rutas completas podrían conservarlo. No se añadieron registros ni se modificaron políticas globales. Las capturas solo muestran datos sintéticos.
- Las diez pantallas aceptadas conservaron sus plantillas y recursos. Se comparó el mismo HTML aislado con recursos locales y con los extraídos en memoria del commit base. Coincidieron las 30 capturas comparadas en las tres resoluciones de escritorio y móvil de la tabla.
- No se ejercitó el motor completo de entrega ni se consumieron descargas operativas. UAT-05 sigue abierta. La actualización de UAT-03 figura más abajo. TI-03 y TI-06 permanecen pendientes.

### Corrección del POST de descarga de TI-05

En Chrome, la página con `Referrer-Policy: no-referrer` hizo que el POST nativo enviara `Origin: null`. Django lo rechazó con HTTP 403 antes de ejecutar la vista, aun con el campo y la cookie CSRF válidos. La comprobación anterior interceptaba el POST sin pasarlo por el middleware y la prueba Django omitía el origen. La corrección aplica `same-origin` al HTML de acceso y denegación. La transferencia y la respuesta 405 conservan `no-referrer`. Se mantienen `private, no-store` en las vistas y `noindex,nofollow` en el HTML.

Se usaron pestañas normales de Chrome en el origen local. Playwright pasó al cliente Django con CSRF obligatorio el cuerpo del formulario, la cookie y los encabezados de origen generados por Chrome. El acceso, los registros y el almacenamiento se simularon en memoria. Se ejecutaron las funciones reales `begin_download()` y `stream_private_version()` sin transferencia operativa.

| Política del HTML | JavaScript | Origin del POST | HTTP | Inicio de descarga | Bytes recibidos en Chrome |
|---|---|---|---|---|---|
| no-referrer | Con y sin | null | 403 | Ninguno | 0 de archivo |
| same-origin | Con y sin | http://127.0.0.1:8777 | 200 | Uno por envío | 23 por envío, contenido verificado |

Pasaron las cuatro pruebas de `store/test_access_view.py`. El origen local con CSRF válido permite el POST. La ausencia de CSRF, su valor inválido y los orígenes `null` y externo no autorizado con CSRF válido produjeron 403 antes de resolver el acceso. No se modificaron los orígenes confiables ni el motor de entrega.

La política permite enviar la URL completa como referencia al mismo origen. Los registros internos que recojan esa cabecera podrían incluir la ruta privada. Se omitió la referencia en las peticiones de recursos estáticos del ensayo y no se guardaron tokens en las evidencias. No se alteraron las políticas globales ni los registros. Se mantienen las 42 capturas anteriores.

### Evidencia operativa de UAT-03 y decisión sobre TI-03

El promotor acreditó la transición automática de pendiente a confirmada sin recarga manual de la compra TEST `MP-7S91Y-6MDFS-8YQVW-VJDCV-A2CJS1` mediante reactivación controlada de Finance y confirmó la recepción del correo en Mailpit. También aceptó la reactivación de Finance tras el código de salida 255 y la recuperación de `MP-6CSBY-ZEKEV-871SV-KDMRQ-3ABHCW` con conservación de la fecha original de pago y generación del correo de entrega. No se repitieron estas operaciones. Queda acreditado el pendiente de transición automática local de UAT-03. La evidencia comunicada no incluye una medición independiente del cese del sondeo.

El promotor decidió reutilizar Contingencias de compra V03-E (TI-03) para las contingencias observadas. Se mantienen las seis pantallas de tienda. En la futura integración se verificará que las acciones ofrecidas correspondan a la elegibilidad determinada por el backend. TI-03 no se ha iniciado.

### Referencia visual de HV-08.06

El promotor aprobó el diseño Recuperación de compras V03-E (TI-06) y las precisiones técnicas para su integración. Prototipo `MP_StoreRecover_V03-E.html`, SHA-256 `203ab38a0130cf587c33b32a31664aa55f4549b80aa66451cf295e6c7e177484`. Base `cc9af19cbd4e48f27d15ecc2815b5010557b8cda` en main.

### Evidencia de HV-08.06

El 15 de diciembre de 2026 el promotor otorgó su visto bueno definitivo a Recuperación de compras V03-E (HV-08.06 · TI-06). Aceptó el formulario y la confirmación, las 18 comparaciones visuales coincidentes, las siete pruebas Django aprobadas, la uniformidad de las seis respuestas públicas y el funcionamiento con CSRF activo sin JavaScript adicional. También aceptó la conservación de las once pantallas anteriores, sus evidencias funcionales sobre recuperación, acceso, vigencia y cuota de descarga, y las limitaciones de las pruebas aisladas. Se conservaron las seis capturas sin repetir pruebas locales durante el cierre.

| Estado | 1365 × 900 | 390 × 844 | 369 × 545 |
|---|---|---|---|
| Formulario | [Ver](../qa_artifacts/hv08-06-recover-form-1365x900-full.png) | [Ver](../qa_artifacts/hv08-06-recover-form-390x844-full.png) | [Ver](../qa_artifacts/hv08-06-recover-form-369x545-full.png) |
| Solicitud recibida | [Ver](../qa_artifacts/hv08-06-recover-sent-1365x900-full.png) | [Ver](../qa_artifacts/hv08-06-recover-sent-390x844-full.png) | [Ver](../qa_artifacts/hv08-06-recover-sent-369x545-full.png) |

El GET local de `/tienda/recuperar/` devolvió HTTP 200, `Referrer-Policy: same-origin` y `noindex,nofollow`. Se conserva la frase condicional del servidor «Si hay compras elegibles asociadas al correo indicado, prepararemos sus accesos para envío». Solo `sent` muestra la confirmación. El navegador valida el correo requerido de hasta 254 caracteres y CSS muestra la orientación. No se añadieron JavaScript, temporizadores ni reglas de validación.

Coincidieron las 18 comparaciones del contenido principal en Chrome, sin desbordamiento horizontal. Se usaron las tres resoluciones de la tabla y 760, 761, 850, 851, 1050 y 1051 px de ancho a 900 px de alto. Se retiraron los simuladores de la referencia y se igualaron la altura de la cabecera, Inter local y el mensaje condicional vigente. Se comprobaron los recursos locales, el teclado, el foco visible, el cambio al pasar el puntero, el movimiento reducido y las rutas de tienda y contacto. Para las once pantallas aceptadas se usó el mismo HTML aislado con recursos locales y con recursos del commit base. Coincidieron las 33 comparaciones en las tres resoluciones de la tabla.

En pestañas normales de Chrome con y sin JavaScript, la validación nativa bloqueó el campo vacío y el formato inválido. Playwright pasó el POST nativo, su cookie, cuerpo y encabezados al cliente Django aislado con CSRF obligatorio y servicio de recuperación simulado. El origen fue `http://127.0.0.1:8777`. En ambos casos se obtuvo GET 200, POST 200 y GET 200 al elegir «Usar otro correo», con formulario limpio y sin correo en la URL ni en la confirmación. Pasaron las siete pruebas de `store/test_recovery_view.py`, incluidos los rechazos 403 por CSRF ausente o inválido y origen nulo o no autorizado.

En una comprobación adicional se ejecutaron `recover()`, `recover_email()` cuando correspondía y la evaluación de cuota con registros y almacenamiento simulados en memoria. Los seis POST con CSRF válido devolvieron HTTP 200 y un HTML idéntico byte a byte, SHA-256 `698028b76bf75f7624be3e93b7e1199215e71aae88a0dd0a838750e7f56d3250`.

| Escenario sintético | Elementos de lote simulados | Respuesta pública |
|---|---:|---|
| Una compra elegible | 1 | Solicitud recibida |
| Correo inválido enviado directamente a Django | 0 | Solicitud recibida |
| Sin compras | 0 | Solicitud recibida |
| Cuota agotada | 0 | Solicitud recibida |
| Solicitud limitada | 0 | Solicitud recibida |
| Dos compras elegibles | 2 | Solicitud recibida |

Estas comprobaciones acreditan la presentación pública. No se procesaron notificaciones reales, se reemplazaron enlaces operativos ni se probó la entrega integral. Se mantienen las decisiones de UAT-03 y TI-03. Al cierre de HV-08.06, el promotor había aceptado 12 de 25 pantallas y TI-03 seguía pendiente.

### Referencia visual de HV-08.03

El 15 de diciembre de 2026 el promotor aprobó Contingencias de compra V03-E (TI-03) y las precisiones de presentación. La solicitud menciona `MP_StoreCheckoutError_V03.html`. La referencia utilizada es el adjunto `MP_StoreCheckoutError_V03-E.html`, SHA-256 `d27291901bba3c814e581187245c96ad14fbcec0e71abacb4aa3177e8022271a`. Base `941654b098f586e0175f29a5aba3c631803bad66` en main.

Se ratifica la [decisión de reutilizar TI-03](#evidencia-operativa-de-uat-03-y-decisión-sobre-ti-03). Las seis pantallas de tienda se conservan. Las contingencias utilizan una sola plantilla en los POST de compra y reinicio. No hay una URL GET independiente para la incidencia.

### Evidencia de HV-08.03

El 15 de diciembre de 2026 el promotor aceptó definitivamente Contingencias de compra V03-E (TI-03) sin ajustes adicionales. Aprobó el diseño implementado, las 99/99 comparaciones visuales coincidentes, las 8/8 pruebas Django aprobadas y las 36/36 comparaciones de conservación de las doce pantallas anteriores. Aceptó los once escenarios y sus 33 capturas, la corrección de la oferta de nueva compra, la consulta del pedido autorizado, la revalidación de elegibilidad y las limitaciones documentadas de las pruebas aisladas. Se conservaron las evidencias sin repetir pruebas locales durante el cierre.

La tabla registra las acciones de cada captura con datos sintéticos. Siempre hay acceso a soporte, recuperación y tienda. La consulta requiere una coincidencia de producto e intención con el pedido autorizado por TI-04. No se selecciona el último pedido de la sesión. Sin una coincidencia inequívoca se omiten la consulta y el reinicio.

| Contingencia | Consultar | Reiniciar | 1365 × 900 | 390 × 844 | 369 × 545 |
|---|---|---|---|---|---|
| Producto no preparado, sin intención identificable | No | No | [Ver](../qa_artifacts/hv08-03-checkout-product-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-product-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-product-369x545-full.png) |
| Producto no preparado, pedido autorizado | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-product-order-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-product-order-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-product-order-369x545-full.png) |
| Intención ajena o inválida | No | No | [Ver](../qa_artifacts/hv08-03-checkout-invalid-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-invalid-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-invalid-369x545-full.png) |
| Sesión vinculada pendiente de conciliación | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-pending-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-pending-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-pending-369x545-full.png) |
| Pago en revisión | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-review-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-review-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-review-369x545-full.png) |
| Reinicio rechazado por operación pendiente | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-denied-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-denied-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-denied-369x545-full.png) |
| Conflicto con pedido pendiente | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-conflict-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-conflict-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-conflict-369x545-full.png) |
| Incidencia del proveedor con pedido pendiente | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-provider-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-provider-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-provider-369x545-full.png) |
| Incidencia del archivo con pedido pendiente | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-file-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-file-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-file-369x545-full.png) |
| Operación inválida con explicación genérica | Sí | No | [Ver](../qa_artifacts/hv08-03-checkout-generic-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-generic-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-generic-369x545-full.png) |
| Conflicto con pedido elegible para reinicio | Sí | Sí | [Ver](../qa_artifacts/hv08-03-checkout-eligible-1365x900-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-eligible-390x844-full.png) | [Ver](../qa_artifacts/hv08-03-checkout-eligible-369x545-full.png) |

**Hallazgo operativo del 15 de diciembre.** Antes se mostraba el formulario al existir `restart_order`. En los casos «La sesión vinculada requiere conciliación» y «Esta intención aún tiene una compra o sesión pendiente de resolver», se reprodujo el HTTP 409 con pedido autorizado, enlace a TI-04 mediante `_result_url()` y ausencia de formulario. El POST directo de una operación incierta sigue rechazado. La prueba que antes exigía los campos de reinicio para ese caso ahora verifica ambas respuestas y la identidad del pedido.

**Elegibilidad.** Los casos de producto no preparado, intención inválida, compra pendiente, pago en revisión y reinicio rechazado no ofrecen reinicio. Para las demás incidencias con pedido autorizado, el formulario depende de `_result_payload()['can_restart']` y de la elegibilidad vigente. Se comprobaron también las variantes elegibles de proveedor y archivo. La consulta de presentación no produjo escrituras ni cambios de sesión. Se mantienen los controles de identidad, transacción y linaje del POST. Se conservan los mensajes de conciliación y se sustituyen las excepciones técnicas por explicaciones públicas según su tipo o causa.

**Validación aislada.** Pasaron ocho pruebas Django de `CheckoutErrorTests` y `CheckoutPublicIntentTests` con SQLite en memoria, datos sintéticos y proveedor simulado. Incluyen sesiones y pedidos ajenos, campos manipulados, textos escapados, CSRF, respuesta privada, revalidación y redirección. Los rechazos ajenos a la plantilla conservan sus respuestas 403, 405 o 409 según el caso. El HTML de TI-03 mantiene `same-origin`, `private, no-store`, `Vary: Cookie` y `noindex,nofollow`.

En Chrome con y sin JavaScript, Playwright trasladó los POST nativos con cookies, cuerpo y origen local al cliente Django aislado con CSRF obligatorio. El reinicio elegible devolvió 302 hacia la ficha. Se comprobó el destino sin seguir la redirección hacia el portal operativo. Al simular pérdida de elegibilidad entre la presentación y el POST, Django devolvió 409 sin formulario y la consulta navegó al pedido correcto de TI-04. No hubo llamadas a Stripe, compras operativas, entregas ni cambios en Finance. La validación aislada no acredita concurrencia real en PostgreSQL.

**Comparación visual.** Coincidieron las 99 comparaciones del contenido principal de los 11 escenarios en las tres resoluciones de la tabla y en 760, 761, 850, 851, 1050 y 1051 px de ancho a 900 px de alto. Para comparar se retiraron las simulaciones y se igualaron Inter local, altura de cabecera, mensajes y acciones autorizadas. Cuando existe pedido consultable, la consulta ocupa la acción principal y el retorno a tienda pasa a la guía. Se verificaron mensajes largos sin desbordamiento horizontal, teclado, foco, cambio al pasar el puntero, movimiento reducido, logotipo y recursos locales. Coincidieron las 36 comparaciones de las doce pantallas aceptadas usando el mismo HTML aislado con los recursos actuales y los del commit base.

### Cierre de HV-08

Con la aceptación de HV-08.03, el promotor cerró HV-08 el 15 de diciembre de 2026. La tienda digital suma **6/6 pantallas aceptadas (100 %)**, de TI-01 a TI-06. El cierre cubre exclusivamente la homologación visual y el funcionamiento de las acciones de presentación. No autoriza la operación comercial LIVE.

Al cierre de HV-08, la homologación general alcanzó **13/25 pantallas aceptadas (52 %)**. UAT-05 quedó abierta para las 12 pantallas restantes y los elementos complementarios. Se conserva la acreditación de la transición automática local de UAT-03. Las demás familias esperan autorización expresa.

### Referencia visual de HV-09

El promotor aprobó Detalle de artículo V03-E (PU-07) y sus precisiones técnicas. La solicitud menciona `MP_ArticleDetail_V03.html`. Se utilizó el adjunto `MP_ArticleDetail_V03-E.html`, SHA-256 `f7a96e1cb163089060945317928350754651a086b2209f4d8261fd8e4470bacd`. Base `4d36d25c6ac2098c3953bde1031c193291d01ab0` en main.

### Evidencia de HV-09

El 15 de diciembre de 2026 el promotor otorgó su visto bueno definitivo a Detalle de artículo V03-E (HV-09 · PU-07). Aceptó el diseño implementado, las 54 comparaciones visuales realizadas, las 12/12 pruebas Django aprobadas, las 39/39 comparaciones coincidentes de las pantallas anteriores y las 22 capturas. También aceptó los cuatro CTA contextuales, el desplazamiento independiente de las tablas anchas y la conservación del saneamiento editorial, el SEO y la vista previa autorizada. El visto bueno incluye las diferencias visuales menores y las limitaciones documentadas. La reproducción remota de video quedó sin acreditar en esta intervención. Se conservaron las evidencias sin repetir pruebas locales durante el cierre.

El [artículo de integración](http://127.0.0.1:8777/blog/articulo-sintetico-integracion/) y el [segundo artículo](http://127.0.0.1:8777/blog/segundo-articulo-sintetico/) devolvieron HTTP 200. Ambos usan el CTA Check PyME y carecen de portada, tabla y video. Las variantes se renderizaron en memoria con datos sintéticos. La ilustración del prototipo se utilizó solamente en las pruebas. La pantalla conserva la proporción natural sin imponer las dimensiones de muestra.

| Caso | 1365 × 900 | 390 × 844 | 369 × 545 |
|---|---|---|---|
| Artículo de integración local | [Ver](../qa_artifacts/hv09-article-live-1365x900-full.png) | [Ver](../qa_artifacts/hv09-article-live-390x844-full.png) | [Ver](../qa_artifacts/hv09-article-live-369x545-full.png) |
| Completo · Finanzas · Punto de equilibrio | [Ver](../qa_artifacts/hv09-article-complete-1365x900-full.png) | [Ver](../qa_artifacts/hv09-article-complete-390x844-full.png) | [Ver](../qa_artifacts/hv09-article-complete-369x545-full.png) |
| Sin portada · Negocios · Herramientas | [Ver](../qa_artifacts/hv09-article-no-image-1365x900-full.png) | [Ver](../qa_artifacts/hv09-article-no-image-390x844-full.png) | [Ver](../qa_artifacts/hv09-article-no-image-369x545-full.png) |
| Sin video · Datos · Recursos | [Ver](../qa_artifacts/hv09-article-no-video-1365x900-full.png) | [Ver](../qa_artifacts/hv09-article-no-video-390x844-full.png) | [Ver](../qa_artifacts/hv09-article-no-video-369x545-full.png) |
| Sin portada ni video · Tecnología · Check PyME | [Ver](../qa_artifacts/hv09-article-text-1365x900-full.png) | [Ver](../qa_artifacts/hv09-article-text-390x844-full.png) | [Ver](../qa_artifacts/hv09-article-text-369x545-full.png) |
| Vista previa autorizada sin fecha | [Ver](../qa_artifacts/hv09-article-preview-1365x900-full.png) | [Ver](../qa_artifacts/hv09-article-preview-390x844-full.png) | [Ver](../qa_artifacts/hv09-article-preview-369x545-full.png) |
| Título de 180 caracteres, resumen de 360, tabla de 13 columnas, imagen insertada y texto extenso | [Ver](../qa_artifacts/hv09-article-wide-1365x900-full.png) | [Ver](../qa_artifacts/hv09-article-wide-390x844-full.png) | [Ver](../qa_artifacts/hv09-article-wide-369x545-full.png) |

**Comparación visual.** Se compararon seis escenarios sintéticos en las tres resoluciones de la tabla y en 760, 761, 850, 851, 1050 y 1051 px de ancho a 900 px de alto. Se retiraron controles y simulaciones de la referencia y se igualaron Inter local, contenido y elementos opcionales. Se midieron posición horizontal, ancho, altura, tamaño de letra, interlineado y color de los bloques aplicables. Se conservó la columna de 72ch. La altura del cuerpo varía con el marcado saneado, los párrafos de Quill en las celdas, la imagen insertada y el desplazamiento de tablas. No se exigió igualdad de píxeles. Los dos artículos locales y los seis escenarios se ajustaron sin desbordamiento horizontal de página. Coincidieron 39/39 comparaciones de las trece pantallas aceptadas con el mismo HTML aislado y recursos locales frente a los del commit base.

**Tablas y navegación.** Se mantuvo `article_tables`, con región enfocada por tabulador y desplazamiento mediante flechas sin mover la página. [Tabla desplazada en móvil](../qa_artifacts/hv09-article-table-scroll-390x844.png). Se verificaron encabezados, alineación derecha y centrada en párrafos autorizados y cifras tabulares. No se infirieron columnas numéricas ni se amplió el saneamiento. Los cuatro destinos del CTA y el regreso a Contenidos respondieron HTTP 200. Chrome comprobó foco, hover, movimiento reducido, fuentes y recursos locales.

**Video.** Se conservaron `video_card.html`, `video_embed.js` y la selección de Django. No hubo solicitudes externas antes de activar el reproductor. La activación por teclado creó el iframe de YouTube con el identificador esperado y ocupó el área 16:9 en los nueve tamaños. Sin JavaScript se comprobó la navegación al enlace externo. Se interceptaron ambas solicitudes externas con el identificador sintético. No se verificó la reproducción de un video remoto real.

**Pruebas focalizadas.** Pasaron 12 pruebas Django en SQLite en memoria sobre publicación, permisos de vista previa, SEO público y privado, saneamiento, tablas, imágenes, CTA y selección de video. La vista previa autorizada conserva el aviso, `noindex,nofollow` y la ausencia de canonical y Open Graph. Se conserva la diferencia vigente de selección del video entre la vista previa y la publicación pública.

Con el cierre de HV-09, el portal público suma **8/11 pantallas aceptadas** y la tienda digital conserva **6/6 pantallas consolidadas**. La homologación general alcanza **14/25 pantallas aceptadas (56 %)**. UAT-05 permanece abierta para las 11 restantes y los elementos complementarios. Se mantiene la decisión sobre UAT-03. PU-08 quedó entonces pendiente de autorización.

### Referencia visual de HV-10

El 15-dic-2026 el promotor aprobó el diseño Catálogo de videos V03-E (PU-08) y sus precisiones técnicas. La referencia efectiva fue el adjunto `MP_VideoCatalog_V03-E.html`, citado en la solicitud sin el sufijo -E. SHA-256 `ea2a70837a4600e8171bf57981994f9b86f8632fb6912643986158386501e10d`. Base de integración `3f676f6472485c5b3417a0dba9c522b7117c16ab`.

### Evidencia de HV-10

El 18-dic-2026 el promotor otorgó el VoBo definitivo al Catálogo de videos V03-E y al ajuste del hero institucional. Aceptó las 54 comparaciones (44 idénticas y diez diferencias justificadas), las 9/9 pruebas Django, las 42/42 comparaciones de conservación, las 9/9 del encabezado, las 18 capturas y las limitaciones documentadas, incluida la reproducción remota sin acreditar. Se conservan las evidencias sin repetir pruebas.

El portal público suma **9/11**, la tienda **6/6** y la homologación general **15/25 (60 %)**. UAT-05 sigue abierta para diez pantallas y los elementos complementarios. Se mantienen los cierres de HV-08 y HV-09 y la decisión sobre UAT-03.

#### Ajuste autorizado del encabezado · 15-dic-2026

El promotor autorizó sustituir el encabezado claro de V03-E por el hero institucional de Contenidos únicamente en PU-08. Sobre el fondo azul, «CONTENIDOS · VIDEOS» precede a un único h1 con «Ideas para aprender» en blanco y «y poner en práctica.» en menta. La descripción es «Finanzas, negocios, datos y tecnología en formato audiovisual.».

Chrome confirmó la coincidencia píxel a píxel del hero en las nueve resoluciones de referencia indicadas abajo. Se igualaron los textos de Contenidos en memoria para la comparación. La posición y dimensiones coincidieron sin desbordamiento horizontal. Esta validación se limita al encabezado y se registra por separado. Se conserva la evidencia anterior sin repetir ni sumar pruebas. Ajuste aceptado junto con HV-10.

Capturas vigentes del catálogo local · [1365 × 900](../qa_artifacts/hv10-video-hero-1365x900-full.png) · [390 × 844](../qa_artifacts/hv10-video-hero-390x844-full.png) · [369 × 545](../qa_artifacts/hv10-video-hero-369x545-full.png)

#### Evidencia previa al ajuste del encabezado

[Catálogo local](http://127.0.0.1:8777/blog/videos/). Resultados de la implementación anterior al ajuste del hero.

- Chrome en 1365×900, 390×844, 369×545 y anchos de 760, 761, 850, 851, 1050 y 1051 px con altura de 900 px. Catálogo local con dos videos y seis variantes de Django en memoria. Tres, dos y una columna según el ancho, sin desbordamiento horizontal. Enlaces alineados por fila. Inter y logotipo locales.
- Se comparó el área principal con la referencia sin simulaciones, igualando la posición de inicio bajo la cabecera, la tipografía local y el contenido dinámico de tarjetas y contadores. Se usó el proveedor real y el aviso «Al reproducir, se carga contenido de YouTube». De 54 comparaciones, 44 coincidieron píxel a píxel. Las diez diferencias se limitaron al texto de reproducción a 1051 y 1365 px en los cinco casos con tarjetas. Al unificar ese texto en un solo nodo en memoria coincidieron las diez. Se conserva el span de la tarjeta compartida.
- 9/9 pruebas Django aprobadas en SQLite en memoria, cinco nuevas y cuatro de compatibilidad. Se comprobaron exclusiones, orden, totales de 0, 1, 12 y 15, rangos 1–12 y 13–15, parámetros inválidos y fuera de rango, título de 180 y descripción de 1000 caracteres sin cortes, incluidos términos sin espacios.
- Chrome verificó navegación GET de ida y vuelta, identificadores únicos, aviso asociado, teclado, foco, hover y movimiento reducido. Cero solicitudes externas previas. Dos activaciones independientes en youtube-nocookie.com, iframe 16:9 sin aviso superpuesto en las nueve resoluciones y enlace externo sin JavaScript. Las solicitudes externas se interceptaron. La reproducción remota real queda sin acreditar.
- 42/42 comparaciones de conservación coincidentes en las catorce pantallas aceptadas a las tres resoluciones principales. Se usaron escenarios aislados y recursos de la base, incluida la tarjeta anterior en Contenidos y Detalle de artículo. Ambos mantienen h3 y el reproductor vigente. Se conservaron las publicaciones operativas.

| Estado | Escritorio | Móvil | Móvil compacto |
|---|---|---|---|
| Catálogo local | [1365x900](../qa_artifacts/hv10-video-live-1365x900-full.png) | [390x844](../qa_artifacts/hv10-video-live-390x844-full.png) | [369x545](../qa_artifacts/hv10-video-live-369x545-full.png) |
| Sin publicaciones | [1365x900](../qa_artifacts/hv10-video-empty-1365x900-full.png) | [390x844](../qa_artifacts/hv10-video-empty-390x844-full.png) | [369x545](../qa_artifacts/hv10-video-empty-369x545-full.png) |
| Un video | [1365x900](../qa_artifacts/hv10-video-one-1365x900-full.png) | [390x844](../qa_artifacts/hv10-video-one-390x844-full.png) | [369x545](../qa_artifacts/hv10-video-one-369x545-full.png) |
| Primera de dos páginas | [1365x900](../qa_artifacts/hv10-video-first-1365x900-full.png) | [390x844](../qa_artifacts/hv10-video-first-390x844-full.png) | [369x545](../qa_artifacts/hv10-video-first-369x545-full.png) |
| Última de dos páginas | [1365x900](../qa_artifacts/hv10-video-last-1365x900-full.png) | [390x844](../qa_artifacts/hv10-video-last-390x844-full.png) | [369x545](../qa_artifacts/hv10-video-last-369x545-full.png) |

### HV-09-A01

El 18-dic-2026, tras el [cierre de HV-10](https://github.com/EdgarTrejoh/metodo_productivo/actions/runs/50330706935) en `f405659605c87e988556102500bea4ac5b0fab7a` con CI satisfactoria, se ajustó localmente el encabezado y la alineación de PU-07. El promotor otorgó el **VoBo definitivo y cierre de HV-09-A01 el 18-dic-2026**.

El promotor aceptó el hero institucional, la alineación de la columna editorial, las 9/9 verificaciones de consistencia visual y las 9/9 de alineación, las seis capturas adicionales, las diferencias y limitaciones documentadas y el criterio transversal de consistencia entre pantallas de una misma familia. Se conservan las evidencias sin repetir pruebas locales ni duplicar resultados de HV-09.

El ajuste corresponde a PU-07 y conserva su aceptación funcional. El portal público mantiene 9/11, la tienda digital 6/6 y la homologación general 15/25 (60 %). UAT-05 permanece abierta para las diez pantallas restantes y los elementos complementarios.

El fondo azul ocupa todo el ancho. La categoría y la fecha usan menta claro. A diferencia de los títulos fijos de los catálogos, el título editorial dinámico aparece completo en blanco en un solo h1. La columna centrada usa la misma referencia de 72ch en ambos contenedores para evitar que el tamaño o el peso de cada bloque cambien sus bordes. La imagen destacada conserva su límite independiente de 900 px.

Chrome comparó estilos calculados con Contenidos y Catálogo de videos en 1365×900, 390×844, 369×545 y anchos de 760, 761, 850, 851, 1050 y 1051 px a 900 px de alto. Coincidieron colores, tipografía del título y espaciado vertical del hero en las nueve resoluciones. Coincidieron los bordes de encabezado, cuerpo, CTA, video cuando existe y regreso. Sin desbordamiento horizontal. Contraste mínimo del texto del hero de 9,21 a 1. Foco visible por teclado en las acciones a 1051 px.

Se consultó el [artículo local publicado](http://127.0.0.1:8777/blog/articulo-sintetico-integracion/) con fecha. La variante editorial sin fecha, con título de 180 caracteres, resumen de 360 y video, se renderizó directamente en memoria sin base de datos. Esta comprobación visual conserva la acreditación anterior de permisos y reproducción con sus limitaciones. Las evidencias originales de HV-09 permanecen separadas.

| Caso | Escritorio | Móvil | Compacto |
|---|---|---|---|
| Publicado | [1365 × 900](../qa_artifacts/hv09-a01-local-1365x900.png) | [390 × 844](../qa_artifacts/hv09-a01-local-390x844.png) | [369 × 545](../qa_artifacts/hv09-a01-local-369x545.png) |
| Vista previa en memoria | [1365 × 900](../qa_artifacts/hv09-a01-preview-1365x900.png) | [390 × 844](../qa_artifacts/hv09-a01-preview-390x844.png) | [369 × 545](../qa_artifacts/hv09-a01-preview-369x545.png) |

### Referencia visual de HV-11.01

El 18-dic-2026 el promotor aprobó el diseño de Mapa de Caja PyME V03-E (RE-01) y sus precisiones técnicas. Prototipo `MP_LeadMagnetResource_V03-E.html` con SHA-256 `1bff04f55309d2288c8416472e3b9177b74eb71c026585b4f5a7e17116bb6828`. Base `c4cfcc08be1d7d20ffaecff0538244f31818b929`.

### Evidencia de HV-11.01

[Solicitud local](http://127.0.0.1:8777/recursos/mapa-de-caja-pyme/). El 18-dic-2026 el promotor otorgó el **VoBo definitivo a HV-11.01 · RE-01** en desarrollo. Aceptó la implementación visual, las 9/9 verificaciones del hero y las 9/9 del formulario, las 27/36 comparaciones idénticas y las nueve diferencias justificadas, las 45/45 comparaciones de conservación, las 7/7 pruebas Django, CSRF con y sin JavaScript, el consentimiento comercial opcional, las doce capturas y las limitaciones de la validación aislada. Se conservan las evidencias sin repetir pruebas locales.

Portal público **9/11**, tienda digital **6/6**, flujo de recursos **1/3** y homologación general **16/25 (64 %)**. UAT-05 permanece abierta para las nueve pantallas restantes y los elementos complementarios. D-06 sigue pendiente de revisión jurídica antes de producción. Se mantienen las reglas de negocio y los cierres anteriores, incluidos HV-08, HV-09, HV-09-A01 y HV-10.

- Chrome a 1365×900, 390×844, 369×545 y anchos de 760, 761, 850, 851, 1050 y 1051 px a 900 px de alto. En las nueve resoluciones se comprobaron los estilos del hero contra Recursos y la cuadrícula, tarjeta y campo de correo contra Recuperación de compras. Se aplican las medidas de Recursos y «PyME» en menta en una segunda línea del único h1. El prototipo mostraba el título blanco. Se conserva la descripción vigente.
- Cuatro estados por nueve resoluciones. Se comparó la región del formulario y la orientación con la referencia sin simulaciones, igualando Inter local, posición de inicio, textos vigentes y valores de Django. 27/36 coincidencias exactas. Las nueve diferencias se debieron al azul institucional de la casilla marcada. Al igualar únicamente ese color en la referencia en memoria coincidieron las nueve. Sin desbordamiento horizontal. Se comprobaron las trece semanas, teclado, foco visible, hover, movimiento reducido y recursos locales.
- 45/45 comparaciones de conservación en las quince pantallas aceptadas a los tres tamaños principales, con HTML aislado de plantillas sin cambios y recursos locales contrastados con HEAD.
- 7/7 pruebas Django de `leads.test_resource_presentation`. GET con indisponibilidad mantiene 200 y POST devuelve 503, ambos sin formulario. Errores de campo y límite conservan 200, mensajes del servidor y valores capturados. Consentimiento opcional desmarcado inicialmente. Redirección 302 hacia RE-02 con y sin consentimiento y ante aceptación o fallo simulado del correo.
- Chrome con y sin JavaScript envió POST tradicional sin consentimiento. Se interceptó la navegación y se procesaron el cuerpo y los encabezados de origen y cookie en el cliente Django aislado con CSRF activo. Política same-origin, origen local, 302 a `/recursos/mapa-de-caja-pyme/gracias/` sin datos personales en URL y 403 sin cookie CSRF en ambas modalidades. No se añadió JavaScript. La prueba termina en la redirección.
- Se simuló el registro de analítica incluso para GET, que normalmente registra una vista. Disponibilidad, límites, emisión y correo se simularon para las variantes. Se confirmó por separado en lectura que el archivo privado está disponible. Sin solicitudes operativas, envíos, cambios de enlaces ni modificación del Excel. La validación cubre la presentación y los contratos HTTP, sin acreditar entrega real ni revisar la aprobación jurídica. Se mantienen 72 horas y hasta tres accesos autorizados.

| Estado | Escritorio | Móvil | Compacto |
|---|---|---|---|
| Disponible | [1365x900](../qa_artifacts/hv11-01-available-1365x900.png) | [390x844](../qa_artifacts/hv11-01-available-390x844.png) | [369x545](../qa_artifacts/hv11-01-available-369x545.png) |
| No disponible | [1365x900](../qa_artifacts/hv11-01-unavailable-1365x900.png) | [390x844](../qa_artifacts/hv11-01-unavailable-390x844.png) | [369x545](../qa_artifacts/hv11-01-unavailable-369x545.png) |
| Errores y consentimiento marcado | [1365x900](../qa_artifacts/hv11-01-errors-1365x900.png) | [390x844](../qa_artifacts/hv11-01-errors-390x844.png) | [369x545](../qa_artifacts/hv11-01-errors-369x545.png) |
| Límite de solicitudes | [1365x900](../qa_artifacts/hv11-01-limited-1365x900.png) | [390x844](../qa_artifacts/hv11-01-limited-390x844.png) | [369x545](../qa_artifacts/hv11-01-limited-369x545.png) |

### Referencia visual de HV-11.02

El 18-dic-2026 el promotor aprobó el diseño Confirmación de solicitud V03-E (RE-02) y las precisiones técnicas. Prototipo `MP_LeadMagnetThanks_V03-E.html` con SHA-256 `65726bcfc0de5264a2c6a99d8d99cac5aeff657a5d8caf6600b08516fcc5fb50`. Base `482a6936149ca7267201235d18fed6bdcc8ceebc`.

### Evidencia de HV-11.02

[Confirmación local](http://127.0.0.1:8777/recursos/mapa-de-caja-pyme/gracias/). Si falta la solicitud en sesión o no existe, Django redirige a [RE-01](http://127.0.0.1:8777/recursos/mapa-de-caja-pyme/). El 18-dic-2026 el promotor otorgó el **VoBo definitivo y cierre de HV-11.02 · RE-02** en desarrollo.

El promotor aceptó la implementación y su consistencia con RE-01, las 45/45 comparaciones visuales (36 del prototipo y nueve de PENDING), las 9/9 pruebas Django, las 48/48 comparaciones de conservación, la matriz de estados y acciones, la validación CSRF con y sin JavaScript y la conservación de las reglas de reintento, vigencia, accesos y consentimiento comercial. Aceptó las quince capturas y las diferencias y limitaciones documentadas. Las pruebas aisladas no acreditan la recepción efectiva del correo operativo. Se conservaron las evidencias sin repetir pruebas locales.

Portal público **9/11**, tienda digital **6/6**, flujo de recursos **2/3** y homologación general **17/25 (68 %)**. UAT-05 permanece abierta para las ocho pantallas restantes y los elementos complementarios. D-06 sigue pendiente. Se mantienen todos los cierres anteriores.

Todos los estados ofrecen soporte, regreso a Recursos y Check PyME opcional. Los indicadores de bloqueo y límite pertenecen a la respuesta del reintento. El formulario solo aparece ante un fallo sin esos indicadores. El servidor vuelve a verificar la disponibilidad y los límites al recibir el POST.

| Estado y HTTP | Acción específica | Escritorio | Móvil | Compacto |
|---|---|---|---|---|
| SENT · 200 | Solicitar con otro correo | [1365x900](../qa_artifacts/hv11-02-sent-1365x900.png) | [390x844](../qa_artifacts/hv11-02-sent-390x844.png) | [369x545](../qa_artifacts/hv11-02-sent-369x545.png) |
| FAILED · 200 | Reintentar envío mediante POST | [1365x900](../qa_artifacts/hv11-02-failed-1365x900.png) | [390x844](../qa_artifacts/hv11-02-failed-390x844.png) | [369x545](../qa_artifacts/hv11-02-failed-369x545.png) |
| FAILED con blocked · 503 | Sin reintento | [1365x900](../qa_artifacts/hv11-02-blocked-1365x900.png) | [390x844](../qa_artifacts/hv11-02-blocked-390x844.png) | [369x545](../qa_artifacts/hv11-02-blocked-369x545.png) |
| FAILED con limited · 429 | Sin reintento | [1365x900](../qa_artifacts/hv11-02-limited-1365x900.png) | [390x844](../qa_artifacts/hv11-02-limited-390x844.png) | [369x545](../qa_artifacts/hv11-02-limited-369x545.png) |
| PENDING · 200 | Sin reintento | [1365x900](../qa_artifacts/hv11-02-pending-1365x900.png) | [390x844](../qa_artifacts/hv11-02-pending-390x844.png) | [369x545](../qa_artifacts/hv11-02-pending-369x545.png) |

- Chrome en 1365×900, 390×844, 369×545 y anchos de 760, 761, 850, 851, 1050 y 1051 px con altura de 900 px. Se comprobaron los estilos del hero con RE-01 y las dimensiones de cuadrícula y tarjetas con Recuperación de compras. Se adoptaron Inter local, espaciado de RE-01 y «recibida» en menta dentro del único h1. Sin desbordamiento horizontal ni solicitudes externas. Teclado, foco, hover y movimiento reducido comprobados.
- En la región de tarjetas coincidieron píxel a píxel 36/36 comparaciones de los cuatro escenarios del prototipo tras normalizar tipografía, posición de inicio y textos autorizados. El reintento se explica en condicional y la orientación distingue apertura, autorización de entrega y consumo de cuota. PENDING carecía de ejemplo propio en el HTML. Se verificó por separado en nueve resoluciones contra el patrón ámbar con texto neutral y sin formulario. Coincidieron 9/9. Se retiraron controles, políticas y scripts de simulación.
- 48/48 comparaciones de conservación en las 16 pantallas aceptadas a las tres resoluciones principales. Se contrastaron recursos locales y los de la base con HTML aislado de las mismas plantillas sin cambios.
- 9/9 pruebas Django de `leads.test_thanks_presentation` con SQLite en memoria, sin migraciones. Se verificaron sesiones ausentes y sin coincidencia, acciones, privacidad, noindex,nofollow, HTTP 503 y 429, rechazo sin CSRF y ausencia de emisión adicional ante POST en SENT o PENDING. En ambos casos de consentimiento se comprobó que el reintento autorizado desactiva la solicitud sintética anterior, cambia el enlace, conserva la decisión comercial, inicia 72 horas con contador en cero, actualiza la sesión y redirige a RE-02.
- Con JavaScript habilitado y deshabilitado, Chrome envió el POST tradicional con Origin local y política same-origin. Se interceptó la navegación y se procesaron cuerpo, cookie y origen mediante el cliente Django con CSRF activo y sesión sintética. HTTP 302 hacia RE-02 con CSRF válido y 403 sin cookie CSRF. El enlace para cambiar de correo abrió RE-01 mediante GET sin parámetros, con formulario limpio y consentimiento desmarcado. Sin JavaScript adicional.
- Las pruebas utilizaron datos aislados y simularon servicios de correo, disponibilidad y límites. La comprobación de Chrome simuló también la emisión y terminó en la redirección. La validación cubre la presentación y el contrato de reintento en desarrollo. No acredita recepción de correo real ni autoriza textos productivos. No se generaron correos operativos ni se modificaron solicitudes, enlaces reales o el Excel.

### Referencia visual de HV-11.03

El 18-dic-2026 el promotor aprobó el diseño Acceso privado y descarga V03-E (RE-03) con las precisiones técnicas de la intervención. Adjunto `MP_LeadMagnetAccess_V03-E.html` con SHA-256 `ea25d7aeeadab8c14be97ed6109d3d3215bcfe48471d7695e16936043637bf8e`. Base `6a2af320bebd1a1d31c13c79dad431c9c74be023`.

### Evidencia de HV-11.03

El 18-dic-2026 el promotor otorgó el **VoBo definitivo a HV-11.03 · RE-03**. Aceptó las 81/81 comparaciones visuales, 11/11 pruebas Django, 51/51 comparaciones de conservación, nueve variantes y 27 capturas. Aceptó también la diferenciación de las incidencias HTTP 409, 410 y 503, las validaciones de CSRF, privacidad y cabeceras, la conservación del bloque transaccional y las reglas de consumo de accesos, así como las diferencias y limitaciones documentadas. Se omite el enlace privado en las evidencias.

#### Pruebas automatizadas y evidencias aisladas

| Presentación y HTTP | Acciones | Escritorio | Móvil | Compacto |
|---|---|---|---|---|
| Tres accesos · 200 | Confirmar descarga y volver a abrir | [1365x900](../qa_artifacts/hv11-03-three-1365x900.png) | [390x844](../qa_artifacts/hv11-03-three-390x844.png) | [369x545](../qa_artifacts/hv11-03-three-369x545.png) |
| Dos accesos · 200 | Confirmar descarga y volver a abrir | [1365x900](../qa_artifacts/hv11-03-two-1365x900.png) | [390x844](../qa_artifacts/hv11-03-two-390x844.png) | [369x545](../qa_artifacts/hv11-03-two-369x545.png) |
| Último acceso · 200 | Confirmar descarga y volver a abrir | [1365x900](../qa_artifacts/hv11-03-one-1365x900.png) | [390x844](../qa_artifacts/hv11-03-one-390x844.png) | [369x545](../qa_artifacts/hv11-03-one-369x545.png) |
| Archivo ausente en GET · 200 | Volver a abrir y soporte y Recursos | [1365x900](../qa_artifacts/hv11-03-unavailable-1365x900.png) | [390x844](../qa_artifacts/hv11-03-unavailable-390x844.png) | [369x545](../qa_artifacts/hv11-03-unavailable-369x545.png) |
| Vencido, sustituido o agotado · 410 | Solicitar otro enlace y soporte | [1365x900](../qa_artifacts/hv11-03-expired-1365x900.png) | [390x844](../qa_artifacts/hv11-03-expired-390x844.png) | [369x545](../qa_artifacts/hv11-03-expired-369x545.png) |
| Operación inválida · 409 | Volver a abrir y soporte | [1365x900](../qa_artifacts/hv11-03-invalidop-1365x900.png) | [390x844](../qa_artifacts/hv11-03-invalidop-390x844.png) | [369x545](../qa_artifacts/hv11-03-invalidop-369x545.png) |
| Operación autorizada previamente · 409 | Volver a abrir y soporte | [1365x900](../qa_artifacts/hv11-03-duplicate-1365x900.png) | [390x844](../qa_artifacts/hv11-03-duplicate-390x844.png) | [369x545](../qa_artifacts/hv11-03-duplicate-369x545.png) |
| Conflicto al autorizar · 409 | Volver a abrir y soporte | [1365x900](../qa_artifacts/hv11-03-conflict-1365x900.png) | [390x844](../qa_artifacts/hv11-03-conflict-390x844.png) | [369x545](../qa_artifacts/hv11-03-conflict-369x545.png) |
| Archivo ausente o error de apertura en POST · 503 | Volver a abrir y soporte | [1365x900](../qa_artifacts/hv11-03-storage-1365x900.png) | [390x844](../qa_artifacts/hv11-03-storage-390x844.png) | [369x545](../qa_artifacts/hv11-03-storage-369x545.png) |

- La plantilla distingue las incidencias mediante el contexto de la vista. Los tres HTTP 409 indican respectivamente que la operación ya no está disponible, ya fue autorizada o no pudo autorizarse. Ninguno muestra vencimiento, agotamiento, cuota ni formulario. Solo el 410 ofrece solicitar otro enlace. El 503 informa que esta operación no consumió un acceso y evita asegurar que el enlace siga vigente. Se conservaron las condiciones, el bloque transaccional y FileResponse.
- 11/11 pruebas Django de `leads.test_access_presentation` en SQLite en memoria. Se comprobaron las tres cuotas, agotamiento, vencimiento después del GET, sustitución, operación de otra sesión o desplazada por otro GET, duplicado, reversión ante conflicto, indisponibilidad en GET y POST, error de apertura, CSRF y tokens desconocidos o malformados. Se verificaron el contador, los registros de autorización y los eventos. No se ejecutaron migraciones.
- HTML 200, 409, 410 y 503 con `Cache-Control: private, no-store`, `Referrer-Policy: strict-origin`, `Vary: Cookie` y `noindex,nofollow`. Archivo 200 con `no-store` y `no-referrer`. El 403 por CSRF y los 404 se procesan fuera de la plantilla y conservan su tratamiento independiente. Las cabeceras específicas de RE-03 no se extienden a esas respuestas ni a los registros globales.
- Chrome con y sin JavaScript. Navegación interceptada y solicitudes procesadas por Django aislado con sesión, cookie, origen y CSRF activo, sin acceso al Excel privado. En cada modalidad GET 200 sin consumo, POST 200 con transferencia de un archivo sintético y un único acceso autorizado, después GET 200 con operación distinta y dos accesos restantes. El bloqueo de reenvío impidió otro POST ante clic repetido y reenvío programático. El contador se mantuvo en tres hasta el GET. La interfaz no declara recepción ni guardado. Sin temporizadores, consultas automáticas ni envíos externos.
- Chrome a 1365×900, 390×844, 369×545 y anchos de 760, 761, 850, 851, 1050 y 1051 px con altura de 900 px. Hero contrastado con RE-01 y cuadrícula y tarjetas con RE-02. Se incorporó el indicador de TI-05. 81/81 comparaciones coincidentes de las tarjetas de nueve variantes frente a la referencia adaptada en memoria con Inter local, igualando inicio de la región, indicador, mensajes, condiciones y acciones autorizadas. Se incluye el GET de nueva consulta también en accesos vigentes, el aviso de última consulta y el texto del 410 que contempla sustitución. Se verificaron navegación activa, logotipo local, teclado, foco, hover, movimiento reducido y ausencia de desbordamiento. Se conservaron 27 capturas sintéticas.
- 51/51 comparaciones de conservación de las 17 pantallas anteriores en los tres tamaños principales con HTML aislado de plantillas sin cambios y recursos locales frente a la base. La validación aislada no acredita entrega operativa.

#### Evidencia operativa local declarada por el promotor

El 18-dic-2026 el promotor confirmó mediante su checklist los seis pasos satisfactorios del recorrido local. Se registran por separado de las pruebas automatizadas y sin repetir el recorrido durante el cierre.

1. Solicitó la plantilla.
2. Consultó la confirmación de solicitud.
3. Recibió el correo en Mailpit.
4. Consultó el enlace privado y vio tres accesos restantes.
5. Descargó y abrió el archivo Excel.
6. Volvió a consultar el enlace y vio dos accesos restantes.

La recepción en Mailpit acredita el recorrido local. La entrega de correo en producción sigue sin acreditarse.

### Cierre de HV-11

El 18-dic-2026 se cerró el flujo de recursos con [RE-01](#evidencia-de-hv-1101), [RE-02](#evidencia-de-hv-1102) y [RE-03](#evidencia-de-hv-1103) aceptadas. Portal público **9/11**, tienda digital **6/6**, flujo de recursos **3/3 (100 %)** y homologación general **18/25 (72 %)**. UAT-05 permanece abierta para PU-10, PU-11, CH-01 a CH-05 y los elementos complementarios. D-06 sigue pendiente. Se mantienen los cierres anteriores.

### Referencia visual de HV-12.01

18-dic-2026 · PU-10. El promotor aprobó el diseño y la delimitación del alcance de `MP_Privacy_V03-E.html`, SHA-256 `99a607e5392cf3585bd91d6aa8ee0da342198881b11453762d87fcf020454db5`. Base `25af07d9bd0ed74ffae32cd0583eeeb3869fa5db`. Hero compacto autorizado para lectura documental, con «privacidad» en menta. Se mantienen componentes comunes, ocho secciones y su contenido vigente, campos dinámicos, marcadores y retorno. Se retiran controles de simulación y leyendas internas de revisión y publicación. La comprobación previa de proveedores queda en el expediente D-06.

### Evidencia de HV-12.01

**HV-12.01 cerrada el 18-dic-2026.** El promotor otorgó su VoBo definitivo a la implementación visual local y aceptó los resultados, las siete diferencias menores y las diez capturas detalladas a continuación. Aceptó también la conservación del contrato YAML, los escenarios de configuración y relectura, la navegación y el retorno, las adecuaciones de pruebas autorizadas y las dependencias documentadas para el candidato.

Portal público **10/11**, tienda digital **6/6**, flujo de recursos **3/3**, Check PyME **0/5**. Homologación general **19/25 (76 %)**. UAT-05 abierta para PU-11, CH-01 a CH-05 y los elementos complementarios. Se mantienen los cierres anteriores. GET local de `/privacidad/` con HTTP 200 y `noindex,nofollow`.

- Chrome con Django en memoria, YAML temporales y recursos locales. 1365×900, 390×844, 369×545 y anchos 760, 761, 850, 851, 1050 y 1051 a 900 px de alto. Tres configuraciones por resolución. Para aislar el diseño se igualaron en la referencia el contenido dinámico del artículo, metadatos, color autorizado del título, Inter local, apertura del índice y posición inicial. Comparación desde el hero hasta el fin de la cuadrícula, sin cabecera, retorno ni pie. Coincidieron 27/27 mediciones de geometría del hero, título, metadatos, índice, documento, ocho encabezados y tabla. 20/27 recortes idénticos. En 1365 sin YAML y 1050 y 1051 en los tres estados variaron 508 píxeles en dos filas de la zona del índice por caso, sin cambio de dimensiones. No se atribuye igualdad literal a textos dinámicos ni a controles del prototipo.
- Sin desbordamiento horizontal de página en los tres estados y la variante adicional con valores largos en los nueve tamaños. Teclado, foco visible de los ocho encabezados, hover, movimiento reducido, índice lateral limitado al documento y expansión móvil. Desplazamiento de tabla por teclado en 369, 390 y 851. Se neutralizó localmente el margen global de tabla y se adaptó la orientación al ancho disponible. 54/54 capturas de conservación coincidentes para las 18 pantallas previas en tres tamaños con entradas sintéticas equivalentes y recursos de referencia. Sin repetir recorridos operativos.
- Evidencia en `qa_artifacts/hv12-01-{absent,partial,complete}-{1365x900,390x844,369x545}.png` e `hv12-01-index-390x844.png`. Datos ficticios. Ausencia con marcadores, configuración parcial con valores presentes y completa con fecha, versión, canal, correo enlazado y proveedores.
- Retorno con `privacy_return.js` intacto. Inicio en visita directa y externa, regreso a Contacto tras usar el índice, cierre de pestaña desde captura de Check con orientación manual, valor de formulario conservado y contexto sintético de ocho respuestas intacto. Sin JavaScript se comprobó el ancla final y la alternativa de inicio. Sin completar el diagnóstico.
- 13/13 pruebas Django focalizadas de configuración y retorno, sin migraciones. Relectura entre peticiones, escape, canal opcional, exclusión del archivo de Git y Docker y vista provisional en staging aun con configuración completa. Ausencia devuelve configuración nula. YAML malformado, estructura o claves no admitidas, correo, fecha o URL inválidos producen `ImproperlyConfigured` en el validador. La exigencia de completitud rechaza datos faltantes. Sin cambios en el tratamiento de errores.
- Integridad de pruebas. Antes de ejecutar, se adaptaron las aserciones de la leyenda retirada, título y aviso de incompletitud a la instrucción visual expresa. Se verifica la ausencia de la leyenda en los cinco casos, plantilla, robots, título único, anclas y marcadores. Se conservan los casos editoriales y de validación y se refuerzan la barrera de staging y la relectura. Sin ejecución de CI en esta fase. Todo cambio de pruebas por fallo posterior deberá registrar ejecución, error, causa raíz, diferencial, impacto en cobertura y criterios y resultado posterior. No eliminar pruebas, rebajar validaciones ni modificar expectativas para obtener éxito.

Siguen abiertos el vaciado de información administrativa definitiva, la [habilitación fuera de local, suministro externo y persistencia del YAML y procedimiento operativo de actualización, validación y restitución](O-02_PREPARACION_STAGING.md), la cobertura de los tratamientos de Tienda, la correspondencia entre versiones del aviso y textos de consentimiento y la preparación efectiva para publicación conforme a D-06. Se mantiene YAML para el lanzamiento del 18-ene-2027, sin CMS ni ampliación administrativa. La [configuración administrativa, cobertura de Tienda y evolución potencial](privacidad/D06_EXPEDIENTE_PREPUBLICACION.md) se separan de la aceptación visual. Sin autorización de publicación.

### Referencia visual de HV-12.02

18-dic-2026 · PU-11. El promotor aprobó el diseño `MP_Terms_V03-E.html` y las precisiones AP-T01 a AP-T05. SHA-256 `b5ea7f5bf3cd0ee440bf5b44a11c2b0c87848e894ca9e51dc82e0d681b593bf6`. Base `d2b8ecec4ea49187d762e80020f60d513d93d55b`. Se conserva el marco documental de PU-10 mediante su hoja de estilos intacta. El CSS específico trata los recuadros, subtítulos y movimiento reducido del retorno. El script solo adapta la apertura del índice al ancho. Sin JavaScript el índice inicia abierto y las anclas funcionan.

### Evidencia de HV-12.02

**HV-12.02 cerrada el 18-dic-2026.** El promotor otorgó el VoBo visual y funcional local a PU-11 con AP-T01 a AP-T05 y aceptó la diferencia de renderizado documentada. Se conserva el resultado original de 26/27. Quedan aceptadas las dos pantallas documentales de HV-12 en ese alcance. D-06 y la preparación contractual y comercial siguen abiertas.

**Conciliación.** Las 57 comparaciones de conservación cubren 19 pantallas anteriores (10 del portal, 6 de Tienda y 3 de recursos) en tres tamaños cada una. PU-11 se evaluó por separado. Su aceptación añade una pantalla al acumulado. Portal público **11/11**, Tienda **6/6**, recursos **3/3** y Check PyME **0/5**, total **20/25 (80 %)**. UAT-05 sigue abierta para CH-01 a CH-05 y elementos complementarios. Las variantes, capturas y verificaciones adicionales no aumentan el inventario.

Se ratifica el Escenario A del 18-ene-2027 con Tienda habilitada desde el primer día. Son prioritarias la consolidación del candidato de despliegue y la ruta crítica comercial referenciada al final de esta sección.

- **Presentación.** Chrome local en `/terminos/` respondió HTTP 200 con un único título y `noindex,nofollow`. En pruebas aisladas, 9/9 comparaciones con PU-10 de alineación, ancho, espaciado y tratamiento tipográfico del encabezado y disposición de tarjetas. Los saltos naturales de texto pueden alterar la altura. Se comprobaron 1365×900, 390×844, 369×545 y anchos 760, 761, 850, 851, 1050 y 1051 a 900 px de alto.
- **Comparación con V03-E.** Se retiraron los scripts de simulación y se igualaron Inter local, el color menta autorizado, el contenido del artículo, metadatos, apertura del índice y posición inicial. Se comparó el área del hero al fin de la cuadrícula, sin navegación común ni pie. Con tres estados de configuración coincidieron 27/27 mediciones de geometría del encabezado, índice, documento, nueve encabezados de sección y dos recuadros. 26/27 recortes idénticos. En 1365×900 sin YAML variaron 1 234 píxeles sin cambios geométricos. La diferencia se localizó en el índice (x 998–1251, y 394–672 del recorte). Una segunda captura consecutiva coincidió sin modificar estilos ni contenido entre ambas. Esta verificación se excluye del recuento. La comparación normalizada evalúa diseño, no equivalencia jurídica ni literal.
- **Accesibilidad y navegación.** Sin desbordamiento horizontal de página en los tres estados y una variante con identidad y domicilio extensos en los nueve tamaños. Se verificaron los nueve destinos por teclado con foco, hover, posición sticky en escritorio, expansión móvil y movimiento reducido. Se corrigió localmente una transición heredada del enlace de inicio. Se comprobó la navegación a Privacidad, vuelta a Términos e Inicio y las nueve anclas sin JavaScript. Recursos locales.
- **Conservación.** 57/57 capturas coincidentes de las 19 pantallas previas en tres tamaños con datos sintéticos y comparación contra el código y recursos de la base. Incluye PU-10.
- **Configuración y aislamiento.** 21/21 pruebas Django focalizadas en memoria, siete nuevas de PU-11 y catorce existentes de configuración, retorno y estructura. Se verificaron ausencia, datos parciales, completitud del esquema de Privacidad, escape, relectura de identidad y domicilio en ambos documentos, independencia del correo ARCO y de la versión y fecha, y aislamiento en Acerca de. Staging conserva la página provisional bajo configuración de prueba. Sin despliegue ni cambios del YAML real.
- **Evidencias.** Doce capturas en `qa_artifacts`. Nueve documentos completos `hv12-02-{absent,partial,complete}-{1365x900,390x844,369x545}.png`, índice abierto `hv12-02-index-390x844.png` y vistas del servidor local `hv12-02-local-{1365,390}.png`.
- **Diferencias autorizadas.** Versión y fecha de Términos y plazos sin aprobar quedan como pendientes, sin adoptar la versión propuesta ni los cinco días tentativos. Se corrigió la concordancia de los tres accesos autorizados del Excel gratuito. Se precisaron el consumo por autorización, el pago único en MXN, la cuota por pedido, la transferencia íntegra registrada por el servidor y la emisión manual de CFDI. Guardar el archivo en el dispositivo no se acredita por la transferencia.
- **Control de CI.** Se añadieron casos sin cambiar pruebas anteriores. La CI de cierre se verifica sobre el SHA publicado. Ante cualquier fallo futuro registrar ejecución e intento, etapa, error original, causa, corrección y diferencial, impacto en cobertura y criterios, y resultado posterior. No eliminar casos ni reducir validaciones.

Quedan abiertos los [requisitos del candidato comercial](O-02_PREPARACION_STAGING.md#pu-11--ruta-crítica-del-candidato-comercial) y [D-06](privacidad/D06_EXPEDIENTE_PREPUBLICACION.md). Las cláusulas de aceptación versionada son una propuesta aún pendiente de implementación y acreditación. No se ejecutaron compras, reembolsos ni trámites fiscales.

### Evidencia de CH-01

El promotor aprobó el diseño de entrada V04-E sobre `945a630be7aebfe93b65fa5358ec7911f517618e`. La huella SHA-256 de `MP_CheckEntry_V04-E.html` coincide con `4f3d3da0653fbeffee865056e2e2fc4ec25f3d4839703b5e6c2dc602efe26131`. Se integraron CH01-A01 a CH01-A05 (acento menta, hero compacto hasta 420 px, navegación activa, precisión sobre cifras y documentos financieros, título y descripción). Se conservaron los componentes comunes, el aviso local, los enlaces Django, el inicio por POST con CSRF y D-01/D-02. Sin scripts, controles ni políticas de simulación.

- Chrome local sin JavaScript, Inter y logotipo locales. 9/9 recortes del contenido principal idénticos al prototipo con Inter local, sin simulación y alineados al inicio del main, desde el breadcrumb hasta el final de la tarjeta lateral. Se compararon por separado posición horizontal, dimensiones, tipografía y fondo de cabecera, marca, navegación y pie con Home y Herramientas (9/9 para cada una).
- 1365×900, 390×844, 369×545 y 760, 761, 850, 851, 1050 y 1051 × 900. Sin desbordamiento horizontal, movimiento reducido y botón completo en el primer viewport. Borde inferior del botón redondeado hacia arriba en 601, 536, 536, 564, 598, 560, 560, 565 y 531 px respectivamente. Seis capturas en `qa_artifacts/ch01-entry-{1365x900,390x844,369x545}[-full].png`.
- 60/60 comparaciones de conservación de las 20 pantallas anteriores en tres tamaños, con HTML sintético equivalente de plantillas sin cambios y recursos locales frente a HEAD. Se contabiliza una sola serie. Sin repetir recorridos operativos.
- 33/33 comprobaciones Django en memoria (28 del flujo, 4 de estructura y navegación y 1 de contrato adicional ejecutada en memoria). Se verificaron inicio y sustitución de ejecución, rechazo de GET y CSRF inválido, primera pregunta, ocho respuestas, captura, sesión, privacidad, informe y revocación sin alterar las pruebas existentes.
- Chrome con y sin JavaScript en escritorio y móvil compacto respectivamente. Hover, foco por teclado y envío con Enter. Se interceptó el POST del navegador para procesarlo exclusivamente con Django en memoria y CSRF activo. El primer intento de seguir el 302 directamente en el navegador volvió a la entrada por falta de sesión compartida con la base aislada. Se verificaron el 302 y el GET de la primera pregunta en la misma sesión de prueba y se devolvió ese HTML a Chrome. Una ejecución y un evento CHECK_STARTED por inicio. No se acredita así un recorrido operativo completo con sesión real.

**CH-01 cerrada.** El promotor otorgó el VoBo definitivo a la implementación visual y funcional local. Aceptó las seis capturas, las 9/9 comparaciones visuales, las 60/60 comprobaciones de conservación de las veinte pantallas anteriores y las 33/33 comprobaciones Django focalizadas, con las limitaciones del ensayo aislado descritas arriba.

Portal público 11/11, Tienda 6/6, recursos 3/3 y Check PyME **1/5 (20 %)**. Avance acumulado **21/25 (84 %)**. UAT-05 permanece abierta para CH-02 a CH-05 y los elementos complementarios. Siguen pendientes staging, D-06 y la preparación comercial. Se mantiene el Escenario A del 18-ene-2027 con portal, Admin y Tienda comercial operativos desde el primer día. Este cierre local no autoriza la publicación ni la operación LIVE.

### Evidencia de CH-02

El promotor aprobó el diseño `MP_CheckQuestion_V04-E.html` (SHA-256 verificado `227d8a5d04ce32d8413ac31dd85c73390761c6ec2284e6d7264c5aec878bf464`). Base de implementación en main `7eba5051d02c455cf3f66e4958b1220eac7504f6`, CI #83 satisfactoria para esa base.

CH02-A01 a A07 abarcan encabezado azul compacto, número en menta, ajuste móvil de opciones y espacios, advertencia separada de salida y privacidad, botones institucionales, contratos de navegación y breadcrumb alineado. Django aporta las preguntas y respuestas. Solo ante errores se carga el script que limpia atributos de error al cambiar la selección. El aviso se oculta también sin JavaScript. En core/tests.py se sustituyó la expectativa anterior de ausencia de breadcrumb por comprobaciones de la ruta, enlaces y estado activo conforme a A07. Se conservaron los casos existentes.

**Comparación en Chrome.** Ocho preguntas en 1365×900, 390×844, 369×545 y anchos 760, 761, 850, 851, 1050 y 1051 a 900 px de alto. Con referencia reutilizada entre preguntas coincidieron 72/72 geometrías y 45/72 imágenes, con variaciones de borde observadas en escritorio. Al recargar la referencia para cada pregunta coincidieron 72/72 imágenes del área desde la ruta hasta la nota de salida, con Inter local y sin controles del prototipo. La recarga independiente evita arrastrar el estado visual de la pregunta anterior y permite comparar cada render inicial en las mismas condiciones. Se contabilizan una sola vez las 72 combinaciones. Sin desbordamiento horizontal, opciones de al menos 48 px de alto y desplazamiento vertical natural. Se verificaron teclado, foco, movimiento reducido, selección y errores. Conservación de las 21 pantallas anteriores en tres tamaños frente a la base, 63/63. Se guardaron 14 capturas en `qa_artifacts/ch02-*.png`.

**Contratos.** 35/35 pruebas Django focalizadas. Se comprobaron CSRF, execution, rechazo de formularios anteriores y opciones inválidas, inactividad, GET anterior, POST de respuesta y salida, privacidad sin renovación, CHECK_COMPLETED y redirección a captura. En Chrome con y sin JavaScript, volver recupera la respuesta enviada y descarta cambios sin enviar al navegar por Anterior. Solicitudes sintéticas en Django aislado con SQLite en memoria y redirecciones seguidas por el cliente de pruebas. La entrada y los recursos CSS y JS locales respondieron HTTP 200.

**CH-02 cerrada.** El promotor otorgó el VoBo definitivo a la implementación visual y funcional local de los siete ajustes CH02-A01 a CH02-A07. Aceptó las 72 comparaciones definitivas, las 63 comprobaciones de conservación y las 35 pruebas Django focalizadas. Se conservan ambos resultados y las 14 capturas. Sin cambios al motor de diagnóstico, banco de preguntas, modelos ni migraciones.

Portal público 11/11, Tienda 6/6, recursos 3/3 y Check PyME **2/5 (40 %)**. Avance acumulado **22/25 (88 %)**. UAT-05 permanece abierta para CH-03 a CH-05 y los elementos complementarios. Siguen pendientes D-06, staging y la preparación comercial. Se mantiene el Escenario A del 18-ene-2027 con portal público, Admin y Tienda comercial desde el primer día.

### Evidencia de CH-03

Diseño aprobado por el promotor. `MP_CheckCapture_V05-E.html`, SHA-256 verificado `262e743fe327cfdbf46c8828c844f56379dfd0ef059d1fa12ff96005b1d4be06`. Base `ca18e5a6cef76aabb18865c714cdf4978d7437ff`, CI #84 satisfactoria para esa base.

CH03-A01 a A09 cubren encabezado compacto, acento menta, ruta, campos, privacidad, decisiones independientes, errores y foco, botón e integración con D-06. CD-28 actualiza solo la etiqueta comercial de CaptureForm, cotejada con D-06 línea 38. CD-29 elimina la leyenda jurídica del formulario. La [discrepancia de versionado](decisiones/D-06_TEXTOS_PRIVACIDAD_CONSENTIMIENTOS.md#trazabilidad-de-consentimientos-del-check-pyme) queda pendiente en la ruta crítica. Sin cambios en persistencia, servicio obligatorio, motor ni sesiones.

**Chrome.** Formulario inicial frente al prototipo con Inter local, sin simulaciones y con origen vertical alineado. Coincidieron 9/9 geometrías e imágenes desde el breadcrumb hasta el final de la tarjeta en 1365×900, 390×844, 369×545 y anchos 760, 761, 850, 851, 1050 y 1051 con alto de 900. En cada tamaño se comprobaron siete variantes (inicial, completo, sin opcionales, vacíos, correo inválido, teléfono inválido y falta de servicio con comercial seleccionado), sin desbordamiento horizontal, con campos de al menos 46 px y movimiento reducido. Las 63 comprobaciones de estado incluyen las nueve vistas iniciales. 21 capturas en `qa_artifacts/ch03-*.png`. Conservación de 22 pantallas en tres tamaños frente a la base, 66/66 con contenido aislado y plantillas previas intactas.

**Contrato.** 41/41 pruebas Django focalizadas finales. Se adaptaron las expectativas del titular con acento y de la leyenda retirada. En la primera ejecución local (40/41), una comprobación nueva de test_capture_privacy_and_independent_consents buscó texto continuo donde el prototipo separa «12 meses» en un span. Se corrigió la aserción para comparar el párrafo HTML completo, incluido el marcado del plazo, sin cambiar el texto esperado ni la plantilla. La repetición satisfactoria corresponde al mismo conjunto de 41 casos. Sin eliminación de casos. En Chrome con y sin JavaScript se verificaron teclado, foco, errores, aviso en otra pestaña sin renovar contexto y POST con CSRF seguido de 302 al resultado, con y sin aceptación comercial. Cliente Django aislado en SQLite en memoria con redirección seguida por el cliente de pruebas. Sin datos operativos ni acreditación de staging.

**CH-03 cerrada.** El promotor otorgó el VoBo definitivo a la implementación visual y funcional local de CH03-A01 a A09, CD-28 y CD-29, la coincidencia literal con D-06 y la documentación de la discrepancia de versionado. Aceptó las 63 verificaciones de presentación, 66 comprobaciones de conservación y 41 pruebas Django finales. Se conservan las 21 capturas y ambos resultados de pruebas. No se modificaron los mecanismos de persistencia, registros históricos, modelos ni migraciones.

Avance acumulado **23/25 (92 %)** y Check PyME **3/5 (60 %)**. UAT-05 abierta para CH-04, CH-05 y los elementos complementarios. Se mantienen D-06, staging y preparación comercial pendientes y el Escenario A del 18-ene-2027. Sin autorización de publicación ni comunicaciones comerciales.

### Evidencia de CH-04

El promotor aprobó el diseño `MP_CheckResult_V04-E.html`. SHA-256 verificado `9ef3bb966ebbf4a8dcc2edf561a6d795a3264e4b4dbb60cefe633abf6fdb1f9d`. Base `eb9d5b0cd6d02b47d23903c4082cc8d9ce149586`, CI #85 satisfactoria para esa base.

CH04-A01 a A03 separan título y empresa, representan la puntuación persistida mediante anillo con alternativa textual y priorizan el PDF. A04 a A06 conservan las ocho dimensiones, listas de fortalezas y brechas y las tres acciones con sus entregables en orden. A07 a A10 mantienen la orientación según registro efectivo, la salida progresiva con devolución del foco, la adaptación móvil y los contratos Django. No se trasladaron estados ficticios de fallo, cierre ni vencimiento. Se conservan las versiones registradas por el motor.

**Comparación en Chrome.** Gestión en desarrollo, baja visibilidad, gestión controlada sin brechas, ausencia de fortalezas y nombre largo en 1365×900, 390×844, 369×545 y anchos 760, 761, 850, 851, 1050 y 1051 a 900 px de altura. Se comparó desde la ruta hasta el final de la tarjeta de salida, con Inter local y sin controles ni leyendas de laboratorio. Coincidieron 45/45 geometrías. El primer recorte dio 28/45 imágenes idénticas y 17 diferencias de una fila de píxeles en el límite inferior. Al dar a la referencia el mismo espacio posterior al documento para no cortar ese borde coincidieron 45/45 imágenes. Se cuentan una sola vez. También se comprobaron cero puntos y un nombre de 180 caracteres con marcado escapado, sin desbordamiento. Conservación de 23 pantallas en tres tamaños frente a la base, 69/69. Evidencia en 23 capturas `qa_artifacts/ch04-*.png`.

**Pruebas.** 44/44 Django focalizadas en SQLite en memoria, incluidos 0, 6, 7, 11, 12 y 16 puntos, hallazgos únicos, empates, catálogo, reintento del PDF sin duplicar diagnóstico ni registrar descarga completada, orientación idempotente con un evento e independencia comercial. CSRF inválido devuelve 403, formulario anterior 409 y contexto inválido, vencido o revocado 410 con la plantilla existente. Sin sesión, la ruta local respondió 410.

En Chrome se usaron datos sintéticos y un transporte HTTP temporal en bucle local hacia el cliente Django aislado con CSRF. La primera interceptación de red canceló la descarga y se descartó como evidencia. Mediante HTTP, tanto con JavaScript como sin él, se verificaron GET del PDF 200, privacidad en otra pestaña sin alterar el contexto, orientación 302 a resultado y salida 302 a entrada. Se cotejaron 21 elementos del PDF descargado con el caso de desarrollo, incluidas puntuaciones, dimensiones, hallazgos, acciones, entregables y versiones. Muestra en [PDF provisional](../qa_artifacts/ch04-dev-provisional.pdf). Se corrigió la prioridad CSS de hidden al abrir la confirmación. Se verificaron teclado, foco, Escape, cancelación, confirmación, movimiento reducido y POST directo sin JavaScript. No hubo contactos reales.

**Dependencias abiertas.** [D-01](decisiones/D-01_PDF_CHECK.md) mantiene pendientes identidad y logotipo, fecha de emisión, texto de las ocho respuestas, versión de plantilla, trazabilidad de los textos originales, diseño ejecutivo e impresión y retiro de identificadores de prueba. [D-07](decisiones/D-07_OPERACION_ORIENTACION.md) requiere responsable, horario, objetivo de primera respuesta y acreditación de notificación y seguimiento. La prueba aislada no acredita atención pública, entrega de correo ni aceptación del PDF definitivo.

**CH-04 cerrada.** El promotor otorgó el VoBo definitivo a la implementación visual y funcional local de los diez ajustes CH04-A01 a CH04-A10. Aceptó las 45 comparaciones definitivas, las 69 comprobaciones de conservación y las 44 pruebas Django focalizadas. Se preservan el resultado inicial, la justificación del recorte, las 23 capturas y el PDF sintético. Sin cambios al motor de diagnóstico, catálogo, puntuación, persistencia, modelos ni migraciones. El PDF definitivo y la habilitación pública de orientación siguen pendientes.

Avance acumulado **24/25 (96 %)** y Check PyME **4/5 (80 %)**. UAT-05 permanece abierta para CH-05 y los entregables complementarios. Continúan pendientes D-01, D-06, D-07, infraestructura, staging y preparación comercial. Se conserva el Escenario A del 18-ene-2027 con portal público, Admin y Tienda comercial desde el primer día, sin autorización de publicación.

### Evidencia de CH-05

Diseño V04-E aprobado por el promotor. Prototipo `MP_CheckExpired_V04-E.html`, SHA-256 verificado `04663c1ea865c1efff1f4368ca2b382a5aa22fb989d2b8971dcc9ae0b54aba1a`. Base `68aa9f563c34d2f1e9d8652688dafe4a0f274ec5` en main, CI #86 satisfactoria para esa base.

**Implementación local aceptada.** CH05-A01 a A03 aplican acento menta, distribución compacta y separación de avisos y acciones. A04 presenta las posibles causas de indisponibilidad, los 30 minutos y la ausencia de recuperación pública. A05 diferencia el formulario anterior y advierte de la revocación compartida al navegar fuera del Check, con la excepción de Privacidad. A06 y A07 conservan los enlaces GET, el renderizado Django y las respuestas privadas. Sin scripts de pantalla ni cambios al backend.

**Chrome sin JavaScript.** Dos estados en 1365×900, 390×844, 369×545 y 760, 761, 850, 851, 1050 y 1051 px de ancho por 900 de alto. Comparación desde la ruta de navegación hasta el borde inferior de la tarjeta, con Inter local y sin simuladores. Primera pasada con 18/18 geometrías y 9/18 imágenes idénticas. Las diferencias de 410 se localizaron en el recordatorio. Al restituir el span del texto conforme al prototipo coincidieron 18/18 imágenes. Se cuentan una sola vez. Sin desbordamiento horizontal, CTA de 46 px y enlace secundario de 44 px, teclado, foco visible y movimiento reducido. Seis capturas en `qa_artifacts/ch05-*.png`. Conservación de las 24 pantallas aceptadas en tres tamaños, 72/72 con datos aislados y recursos comparados contra la base.

**Contratos.** 49/49 pruebas Django focalizadas en SQLite en memoria, incluidas cinco nuevas. HTTP 409 con stale=True en POST de pregunta, captura, orientación y salida de otra ejecución. Se conservan ejecución, respuestas y actividad. HTTP 410 en resultado y PDF sin diagnóstico, al vencer o tras revocación. Preguntas y captura mantienen redirección a entrada sin contexto. GET de entrada y Privacidad no renuevan ni revocan. Iniciar exige POST con CSRF y sustituye la ejecución. Ambos estados conservan `Cache-Control: no-store, private` y `Referrer-Policy: same-origin`. En localhost se corroboraron por GET sin sesión los dos 410 y el CSS 200. El 409 se obtuvo con cliente Django aislado, sin crear ejecuciones operativas.

**CH-05 cerrada.** El promotor otorgó el VoBo definitivo a la implementación visual y funcional local de CH05-A01 a CH05-A07. Aceptó las 18 comparaciones definitivas, las 72 comprobaciones de conservación y las 49 pruebas Django focalizadas. Se conservan las dos mediciones, las seis capturas y las evidencias de HTTP 409 y 410.

**Frente de homologación visual concluido para el inventario principal.** Portal público PU-01 a PU-11 (11/11), Tienda digital TI-01 a TI-06 (6/6), recursos gratuitos RE-01 a RE-03 (3/3) y Check PyME CH-01 a CH-05 **5/5 (100 %)**. Total **25/25 (100 %)**. Los dos estados de CH-05 corresponden a una sola pantalla. UAT-05 sigue abierta exclusivamente para entregables complementarios. Permanecen pendientes D-01, D-06, D-07, infraestructura, staging y preparación comercial. La transición se guía por [O-02](O-02_PREPARACION_STAGING.md), sin habilitar el despliegue ni la operación LIVE. El Escenario A mantiene portal público, Admin y Tienda comercial para el 18-ene-2027, con aceptación comercial independiente. Sin autorización de despliegue.
