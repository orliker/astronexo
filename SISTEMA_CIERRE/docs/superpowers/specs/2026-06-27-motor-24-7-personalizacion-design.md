# Motor AstroNexo 24/7 y personalizacion comercial

## Objetivo

Convertir AstroNexo en un sistema de prospeccion que descubre y verifica negocios continuamente, selecciona prospectos disponibles durante el fin de semana y prepara un contacto personalizado basado en problemas demostrables. El sistema debe aprender de resultados reales y del feedback humano sin enviar a negocios inexistentes, cerrados o incorrectamente identificados.

El scraper puede trabajar 24/7. El contacto comercial solo se realiza en una ventana razonable para el negocio, respetando su zona horaria, horario publicado y supresiones.

## Principios

1. Evidencia antes que volumen: ningun mensaje puede afirmar un problema no observado.
2. Una cura por mensaje: se ofrece el servicio con mayor relacion causal con el problema detectado.
3. Decisor correcto: se pide por propietario, gerencia o responsable de crecimiento; no por quien mantiene la web.
4. Disponibilidad por negocio: fin de semana se decide con horario normalizado, no con un interruptor global.
5. No restaurantes: quedan excluidos de las nuevas tandas y de la prospeccion de fin de semana.
6. Supresion global: una baja bloquea telefono, email, negocio y futuras campanas.
7. Humano en decisiones de riesgo: precio, negociacion, reclamaciones, datos sensibles, llamada solicitada o baja confianza se escalan.
8. Aprendizaje auditable: cada ajuste debe mostrar que resultado, fuente, servicio y franja lo produjo.

## Arquitectura

### 1. Disponibilidad

Un modulo independiente interpreta horarios OSM y devuelve `open`, `closed` o `unknown` para una fecha y hora. Debe comprender `24/7`, dias individuales, rangos, jornadas partidas y `off`. La ausencia de horario nunca se considera apertura confirmada.

El scraper conserva el valor original y agrega fuente, fecha de comprobacion, pais, zona horaria y disponibilidad de sabado/domingo. Los casos `closed` se bloquean; los `unknown` solo pueden utilizar canales asincronicos de bajo riesgo o quedar en reserva.

### 2. Ciclo 24/7

El orquestador separa dos actividades:

- Descubrimiento y preparacion: puede ejecutarse todo el dia.
- Contacto: usa ventanas locales y una politica diferente para laborables, sabado y domingo.

El fin de semana prioriza negocios donde el decisor suele estar operativo: estetica, peluqueria, gimnasios, clinicas abiertas, inmobiliarias, automocion, comercios, ecommerce, hoteles/turismo y empresas de eventos. Se excluyen restaurantes y cadenas.

### 3. Diagnostico y oferta

Cada candidato obtiene observaciones verificables y una hipotesis comercial. El catalogo incluye:

- Web o landing de conversion.
- Ecommerce y recuperacion de ventas.
- SEO local y optimizacion de ficha/presencia.
- Auditoria digital, SEO o conversion.
- Identidad digital y contenido.
- Automatizacion de WhatsApp e Instagram.
- Bot de llamadas, filtrado y agenda.
- Scraper/autoprospeccion AstroNexo.
- Aplicacion interna, portal de clientes o aplicacion comercial.
- Paquete combinado solo cuando dos problemas dependan claramente entre si.

Cada oferta debe registrar `observed_evidence`, `pain_hypothesis`, `service_key`, `expected_outcome`, `confidence` y `decision_maker`. Si la confianza es insuficiente, el mensaje pregunta y no afirma.

### 4. Mensajes

El mensaje se construye con identidad, observacion, consecuencia plausible, cura especifica y una pregunta sencilla. No utiliza halagos genericos, urgencia falsa, auditorias inventadas ni frases de plantilla. El copy cambia para sabado y domingo y no presupone que el destinatario es la empresa si la identidad no esta verificada.

Antes de aprobarlo se comprueba:

- Coincidencia entre negocio, telefono, dominio y red social.
- Evidencia que respalda el problema mencionado.
- Servicio coherente con nicho y problema.
- Ausencia de afirmaciones tecnicas no verificadas.
- Longitud, naturalidad, idioma y opt-out.
- Diversidad respecto a los mensajes recientes.

### 5. Respuestas y feedback humano

Todas las conversaciones usan los estados `RESPONDER`, `ESPERAR`, `ESCALAR` y `NO_CONTACTAR`. Telegram confirma la entrega del aviso y ofrece decisiones humanas registrables: correcto, editar, interesado, contacto incorrecto, posponer y no contactar.

Solo los envios confirmados pertenecen a la lista blanca. Se revisan todos los contactos por paginacion, no solo los ultimos 30. Tras tres intercambios, baja confianza o cualquier peticion de precio/llamada, el bot escala en lugar de archivar.

### 6. Aprendizaje

Cada intento conserva candidato, servicio, fuente, variante, score base, instante UTC, zona local, dia y franja. Cada respuesta se atribuye a un unico intento enviado anteriormente.

El aprendizaje usa niveles global, servicio, fuente, servicio+fuente y franja. `contacto_equivocado` penaliza la fuente; demo, llamada o interes premian oferta y mensaje. Se usan ventana temporal, minimos de muestra, suavizado y limites para evitar cambios extremos. El feedback humano puede corregir la etiqueta automatica de forma idempotente y auditable.

## Seguridad y fallos

- Telegram no puede marcar un aviso como entregado si la API fallo.
- El contenido insertado en HTML de Telegram se escapa.
- Los fallos se reintentan sin duplicar mensajes.
- El lector de correo no modifica correos ajenos al outreach.
- `manual_review`, `reserved` y `failed_retryable` no cuentan como enviados.
- Tasas y atribuciones nunca pueden superar el numero de intentos reales.
- Ninguna prueba o simulacion envia mensajes reales.

## Verificacion

La implementacion se realiza con TDD. Se prueban horarios, domingo, geografia, exclusion de restaurantes, evidencia de mensajes, diversidad, supresion global, lista blanca, Telegram, limite de vueltas, atribucion unica, feedback humano, aprendizaje por fuente/franja e integracion del orquestador.

La demostracion final debe generar una tanda simulada de fin de semana y mostrar por prospecto: horario, evidencia, problema, servicio, decisor, mensaje, score y razon de seleccion. La suite completa debe pasar antes de considerar activo el nuevo comportamiento.
