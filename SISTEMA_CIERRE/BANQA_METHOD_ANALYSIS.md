# BANQA Method — Análisis y estrategia

## Resumen ejecutivo

BANQA no cerró porque recibiera “un mensaje mejor escrito”. Cerró porque el contacto conectó cinco piezas que el sistema automatizado trataba por separado:

1. investigación real;
2. momento comercial;
3. complejidad de la oferta;
4. una oportunidad visual fácil de entender;
5. reducción del riesgo mediante preview y primera fase.

El sistema anterior había avanzado mucho en seguridad operativa —deduplicación, validación web, canary, cuotas y confirmación de envío—, pero la selección comercial seguía dependiendo demasiado del nicho, la existencia de teléfono y el estado técnico de la web.

En la tanda auditada de 17 candidatos:

- todos tenían `intent_score = 0`;
- ninguno tenía señales de crecimiento;
- 13 tenían la web sin confirmar completamente;
- los mensajes repetían estructuras como “facilitar reservas” y “preparo una preview”.

La conclusión es sencilla: la tubería funcionaba mejor que el criterio comercial que la alimentaba.

## Qué funcionó en BANQA

### Investigación específica

El contacto entendió que BANQA no era únicamente una tienda. Había tienda, proyectos, interior design, home staging y una nueva apertura. El mensaje habló de ordenar esa amplitud, no de “hacer una web”.

### Momento

La segunda tienda convirtió una mejora digital deseable en una conversación con contexto y momento.

### Brecha de valor

La oportunidad no era “no tienen web”. Era que la experiencia digital todavía no transmitía con claridad el valor y la amplitud reales del negocio.

### Preview

La versión privada redujo incertidumbre. El cliente no tenía que imaginar el resultado ni permitir cambios en producción.

### Oferta por fases

Las tres opciones anclaron valor arriba, pero permitieron empezar con una fase de 500 €. Esto evitó que el proyecto pareciera demasiado grande.

### Seguimiento

El seguimiento dio espacio, mantuvo seguridad y evitó presión artificial.

## Comparación con la estrategia automatizada anterior

| Dimensión | Sistema anterior | BANQA Method V6 |
|---|---|---|
| Capacidad económica | Principalmente por nicho | Nicho + servicios + expansión + confianza |
| Necesidad | Sin web, caída o lenta | Brecha entre negocio real y presencia digital |
| Interés | Redes, reseñas y actividad | Expansión, nuevas líneas, complejidad y momento |
| Evidencia | Etiquetas técnicas | `safe_claim` trazable a una fuente |
| Mensaje | Plantillas variables | Contrato de evidencia por canal |
| Preview | Oferta frecuente | Solo score ≥80 y evidencia ≥0,75 |
| Canal | Disponibilidad del contacto | Disponibilidad + naturaleza del negocio |
| Éxito | Volumen enviado | Respuesta, conversación, llamada, propuesta y cierre |

## Debilidades encontradas

1. Las señales premium existían en el scoring, pero no llegaban desde el descubrimiento.
2. Leads no verificados podían recibir estados web demasiado optimistas.
3. El ticket dependía demasiado del nicho.
4. La selección y el almacenamiento utilizaban scores diferentes.
5. Instagram reutilizaba lógica de WhatsApp.
6. El email determinista cambiaba nombre y beneficio, pero no la evidencia.
7. Los follow-ups no conservaban siempre el ángulo exacto del primer mensaje.
8. Había varias fuentes de verdad y generadores superpuestos.
9. Las respuestas reales no recalibraban el ranking.
10. El volumen objetivo favorecía tandas monocultivo y candidatos mediocres.

## El método replicable

### 1. Encontrar un negocio con valor ya existente

Priorizar marcas visuales, servicios de decisión relevante y negocios cuyo cliente necesita confiar antes de comprar.

### 2. Detectar una tensión concreta

Ejemplos:

- cuatro tiendas, pero recorridos digitales dispersos;
- marca visual fuerte, pero servicios difíciles de entender;
- nueva sede sin una experiencia digital que la integre;
- varios públicos y una única entrada genérica;
- proyectos de alto valor con CTA débil.

### 3. Guardar la evidencia

Cada afirmación utilizada debe guardar URL, fecha, confianza y frase segura.

### 4. Proponer una mejora estratégica

No vender “una web”. Proponer:

- ordenar líneas de negocio;
- presentar mejor proyectos;
- separar recorridos por público;
- facilitar una consulta de alto valor;
- preparar la expansión;
- elevar la confianza.

### 5. Pedir permiso para mostrar

La primera CTA debe ser ligera:

- “¿Te comparto una dirección breve?”
- “¿Tiene sentido que te enseñe una idea inicial?”
- “¿Quieres que te mande el razonamiento en dos líneas?”

### 6. Preview solo después del fit

Crear preview cuando:

- score ≥80;
- evidencia ≥0,75;
- existen al menos dos evidencias;
- hay expansión, múltiples líneas o brecha web.

### 7. Propuesta por fases

- Fase 1: dirección visual o recorrido prioritario.
- Fase 2: reconstrucción completa y expansión.
- Fase 3: tienda, automatización, reservas o integraciones.
- Pago recomendado: 50 % al inicio y 50 % al entregar.

## Scoring

| Criterio | Peso |
|---|---:|
| Potencial económico | 20 |
| Encaje premium/visual | 15 |
| Brecha marca/web | 15 |
| Expansión/momento | 15 |
| Múltiples servicios | 10 |
| Confianza necesaria | 10 |
| Conversión | 10 |
| Acceso | 5 |

El score bruto se multiplica por:

`0,70 + 0,30 × calidad_de_evidencia`

Estados:

- `ENVIAR_HOY`: score ≥75, evidencia ≥0,70, dos evidencias y ángulo específico.
- `GUARDAR`: oportunidad interesante todavía insuficientemente documentada.
- `DESCARTAR`: score <50, sin ángulo o con bloqueo crítico.

## Priorización por nichos

### Prioridad alta

- interiorismo y reformas;
- arquitectura;
- inmobiliaria premium;
- home staging;
- hoteles boutique;
- clínicas privadas visuales;
- mobiliario y decoración;
- consultoras B2B especializadas;
- marcas con varias sedes.

### Prioridad media

- academias premium;
- veterinarias con varias especialidades;
- gimnasios boutique;
- ópticas y audiología;
- estudios profesionales.

### Baja o bloqueada

- negocio sin evidencia, sin marca y sin ticket aparente;
- directorios;
- grandes franquicias sin decisor local;
- instituciones públicas;
- restaurantes, belleza y tatuaje cuando no exista una señal extraordinaria;
- leads cuyo único argumento sea “no encontré web”.

## Estrategia por canal

### Email

Para negocios premium, B2B y ofertas complejas. Permite desarrollar observación, oportunidad y preview sin parecer un mensaje de chat interminable.

### WhatsApp

Solo si el móvil es oficial o existe acceso directo. Máximo cuatro líneas y una pregunta.

### Instagram

Cuando el perfil visual sea una evidencia central o el dueño gestione personalmente la cuenta. No debe reutilizar el WhatsApp.

## Secuencia recomendada

### Primer contacto

Observación factual → oportunidad → permiso para compartir una idea.

### Seguimiento 1

Aportar un segundo ángulo. No repetir “¿viste mi mensaje?”.

### Seguimiento 2

Cierre tranquilo: dejar la puerta abierta y detener la secuencia.

### “Envíame información”

Enviar tres puntos: qué se observó, qué se mejoraría primero y qué resultado práctico tendría.

### “Precio”

Explicar que depende del alcance y presentar una primera fase acotada antes de opciones superiores.

### “Ya tenemos web”

Confirmar que la propuesta no es “tener web”, sino elevar claridad, confianza o conversión de una web existente.

### “Ahora no”

Agradecer, preguntar si tiene sentido retomarlo en una fecha concreta y no insistir si no la ofrecen.

### Piden llamada

Proponer 15–20 minutos con agenda: situación actual, prioridad y siguiente fase.

### Piden ejemplo

Enviar un ejemplo relevante o preparar una dirección visual únicamente si supera el gate de preview.

## Campaña para este mes

- Investigar superficialmente 200–500 negocios.
- Enriquecer los mejores 60.
- Revisar profundamente 20.
- Contactar 8–12 BANQA-fit por día.
- Completar el volumen operativo solo con candidatos estándar verificados.
- No dedicar una preview completa antes de recibir una microseñal de interés, salvo candidatos excepcionales.
- Mantener un máximo por nicho para evitar monocultivos.
- Revisar resultados semanalmente, no solo envíos.

### A/B testing sencillo

- Mantener el mismo tipo de lead.
- Cambiar únicamente la CTA o el primer ángulo.
- Mínimo 20–30 contactos por variante antes de decidir.
- Medir conversación útil, no aperturas.

## Métricas

- respuesta / enviados;
- conversación / enviados;
- llamadas / enviados;
- propuestas / enviados;
- cierres / enviados;
- valor cerrado;
- cierres por nicho;
- cierres por señal;
- cierres por canal;
- cierres con y sin preview.

## Tanda shadow del 19 de junio de 2026

La prueba generó cinco candidatos `ENVIAR_HOY`, todos con dos fuentes y preview elegible:

1. Espai Interior Home Staging — 82.
2. Estudio Carmen Alférez — 82.
3. Juan Parrabera Interiorismo — 81.
4. Mokara Estudio — 81.
5. DC Decoración — 81.

Los resultados completos están en `BANQA_METHOD_V6/output`.

## Qué debería hacer Alex mañana

1. Revisar manualmente los cinco mensajes y confirmar que la observación sigue siendo correcta.
2. Empezar por Juan Parrabera, Mokara y Espai Interior: tienen más complejidad y mejor encaje BANQA.
3. Utilizar email para Juan Parrabera, DC Decoración y Carmen Alférez.
4. Utilizar Instagram para Mokara y Espai Interior si la cuenta sigue activa y parece gestionada por una persona decisora.
5. No enviar los tres canales al mismo negocio. Elegir uno.
6. No preparar cinco previews completas. Pedir permiso primero.
7. Si responden, preparar una dirección visual pequeña centrada en un único recorrido.
8. Proponer llamada breve solo después de interés.
9. Presentar tres fases y mantener una entrada accesible.
10. Registrar respuesta, conversación, llamada, propuesta y cierre en la hoja shadow.
11. Al final del día, revisar qué evidencia y CTA produjeron conversación real.

