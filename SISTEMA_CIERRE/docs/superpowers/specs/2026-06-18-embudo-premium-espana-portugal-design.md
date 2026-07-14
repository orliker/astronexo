# Embudo premium España–Portugal

## Objetivo

Maximizar conversaciones comerciales de calidad sin sacrificar seguridad ni precisión.

- WhatsApp: objetivo de 20 contactos diarios; mínimo operativo de 10 leads aprobados.
- Email: solamente leads de ticket medio o alto con señales comerciales fuertes.
- Mercado inicial: España y Portugal.
- Prioridad: contacto directo del propietario o decisor; si no se puede confirmar, usar el mejor contacto comercial disponible y reducir su puntuación.
- Regla central: ningún lead se envía cuando una contradicción crítica permanece sin resolver.

## Arquitectura

El sistema se divide en seis módulos con responsabilidades separadas:

1. **Descubrimiento diario**
   - Ejecuta un scraping nuevo cada día.
   - Combina fuentes públicas: OpenStreetMap, buscadores, sitio oficial, directorios sectoriales y redes públicas.
   - Amplía ciudades y nichos hasta alcanzar 20 candidatos aprobados o agotar el presupuesto de búsqueda.

2. **Resolución de identidad**
   - Agrupa fichas que representan el mismo negocio.
   - Deduplica por teléfono, email, dominio, nombre normalizado, dirección y coordenadas.
   - Conserva evidencias y el origen de cada dato.

3. **Verificación**
   - Comprueba negocio activo, teléfono móvil plausible, disponibilidad de WhatsApp, idioma, web oficial y correo.
   - Clasifica la web como: inexistente, rota, mejorable, correcta o excelente.
   - Una web se considera oficial solo con señales concordantes: dominio propio, enlaces desde perfiles oficiales, nombre/dirección coincidentes o email del mismo dominio.

4. **Inteligencia comercial**
   - Detecta la necesidad más probable: web nueva, renovación, menú QR, reservas, automatización WhatsApp, agente de voz, SEO local u otra solución soportada.
   - Calcula cuatro puntuaciones independientes:
     - capacidad de pago;
     - necesidad/dolor verificable;
     - intención o momento comercial;
     - accesibilidad del decisor.
   - Produce una probabilidad final y una explicación legible basada únicamente en evidencias.

5. **Selección por canal**
   - WhatsApp admite tickets altos, medios y bajos, ordenados por probabilidad de conversación.
   - Email exige ticket medio/alto y una puntuación mínima superior.
   - Se selecciona un único canal inicial por negocio para evitar contacto simultáneo invasivo.

6. **Redacción, revisión y envío**
   - El mensaje usa una observación verificable y una sola oferta relevante.
   - Máximo cuatro líneas para WhatsApp; idioma nativo correcto; sin afirmaciones no demostradas.
   - Antes del envío pasa validadores deterministas y una revisión de coherencia.
   - Se registra el lead inmediatamente antes y después del envío mediante escritura atómica.

## Señales de probabilidad

### Capacidad de pago

- sector y ticket habitual;
- varias ubicaciones o señales de expansión;
- volumen y calidad de reseñas;
- precios/servicios premium visibles;
- contratación, reformas, nueva apertura o crecimiento;
- presencia digital activa y cuidada.

### Necesidad

- no existe web oficial verificada;
- web rota, lenta, no adaptada a móvil o desactualizada;
- reservas, carta, catálogo o contacto difíciles;
- dependencia exclusiva de Instagram, Google Maps o agregadores;
- procesos repetitivos que encajan con automatización.

### Intención/momento

- apertura reciente;
- publicaciones o reseñas recientes;
- expansión, nueva sede, nuevas actividades o temporada próxima;
- inversión reciente en imagen, fotografía o redes;
- respuesta pública activa a clientes.

### Acceso al decisor

- móvil o email publicado en perfil personal/profesional del fundador;
- nombre del propietario asociado por varias fuentes públicas;
- negocio independiente y pequeño;
- contacto comercial directo;
- penalización para centralitas, cadenas, franquicias y recepciones genéricas.

## Modelo de decisión

- Cada dimensión se puntúa de 0 a 25.
- Se aplican bloqueos críticos antes del score:
  - negocio cerrado;
  - identidad ambigua;
  - teléfono duplicado entre negocios sin relación confirmada;
  - web/contacto contradictorio;
  - idioma no confirmado;
  - contacto previo o rechazo.
- El score total ordena los candidatos, pero no puede anular un bloqueo crítico.
- Objetivo diario: 20 WhatsApps.
- Si hay 10–19 aprobados, el buscador amplía fuentes, nichos y ciudades.
- Nunca se rebajan los bloqueos críticos para completar volumen.

## Mensajería

Cada mensaje debe incluir:

1. saludo natural;
2. observación concreta demostrable;
3. una oportunidad directamente relacionada con esa observación;
4. oferta de valor de bajo compromiso, preferentemente preview específica;
5. pregunta fácil de responder.

La preview no se presenta como genérica. Se elige por nicho y necesidad; si no existe una adecuada, se ofrece prepararla antes de compartir un enlace irrelevante.

## Métricas

El sistema registrará:

- descubiertos;
- deduplicados;
- verificados;
- rechazados por cada motivo;
- aprobados por canal/ticket/necesidad;
- enviados;
- entregados o WhatsApp inexistente;
- respuestas;
- respuestas positivas;
- solicitudes de preview;
- reuniones;
- propuestas y clientes.

El aprendizaje se basa en resultados reales por nicho, ciudad, señal, oferta y variante de mensaje. No se optimiza únicamente la tasa de envío.

## Seguridad y cumplimiento

- Lista de exclusión permanente para rechazos y solicitudes de no contacto.
- Límites diarios, horario comercial y un solo primer contacto por negocio.
- Sin ocultar identidad ni inventar relación previa.
- Datos utilizados únicamente desde fuentes públicas y relevantes para el contacto comercial.
- El auto-responder no negocia ni promete precios/plazos; escala señales calientes.

## Pruebas y criterios de aceptación

1. Dos fichas con el mismo teléfono no pueden entrar juntas en una tanda.
2. Ningún mensaje afirma ausencia o fallo de web sin evidencia suficiente.
3. Español y portugués no se mezclan.
4. Ningún mensaje queda truncado, supera cuatro líneas o usa placeholders.
5. Email solo selecciona ticket medio/alto.
6. WhatsApp produce hasta 20 aprobados y nunca menos de 10 por falta de búsqueda sin haber ampliado fuentes.
7. Un reinicio no duplica envíos.
8. El modo simulación genera un informe de evidencias, score y mensaje sin enviar.
9. El envío real requiere que todas las pruebas, la simulación y la revisión de los 20 candidatos sean correctas.

## Lanzamiento de hoy

1. Mantener el bot pausado.
2. Corregir primero los defectos críticos y añadir pruebas.
3. Ejecutar scraping fresco España–Portugal.
4. Obtener y revisar los mejores 20 candidatos.
5. Ejecutar simulación completa.
6. Enviar solamente después de verificar sesión, cupo, deduplicación, mensajes y registro.
7. Confirmar en logs los 20 resultados o explicar con evidencia por qué el mínimo seguro fue menor.
