# AstroNexo — Análisis de mercado e identidad diferencial

*Para que el motor no venda "un estudio más", sino algo con identidad propia.*

---

## 1) El mercado y la competencia (a quién nos enfrentamos)

Cuando un negocio local o una pyme quiere presencia digital, hoy elige entre:

| Competidor típico | Qué ofrece | Su punto débil (nuestra oportunidad) |
|---|---|---|
| **Agencia tradicional** | Web "profesional" a medida | Cara (1.000-5.000€+), lenta (semanas/meses), trato distante, te tratan como un número |
| **Plataformas DIY** (Wix, Squarespace) | Plantillas que montas tú | Genéricas, mensualidad para siempre, te atan a su ecosistema, soporte robótico |
| **Freelancer de marketplace** (Fiverr) | Barato y rápido | Calidad de lotería, comunicación difícil, desaparecen tras entregar |
| **El sobrino / conocido** | Gratis o muy barato | Sin compromiso, sin mantenimiento, queda a medias |

**El hueco del mercado:** nadie junta *trato cercano + rapidez + precio honesto + cosa a medida (no plantilla) + sin ataduras*. Ahí entramos.

---

## 2) Nuestra identidad (qué nos hace diferentes — los 5 pilares)

Esto NO se dice como eslogan; se **transmite** en cómo escribimos y trabajamos:

1. **Cercanía real.** No somos una agencia que te trata como un ticket. Somos
   personas que se interesan por *tu* proyecto, tu historia y tus planes.
2. **Velocidad.** Lo que una agencia tarda semanas, nosotros días. Sin burocracia.
3. **Precio honesto.** Pago único razonable, no mensualidades eternas ni sustos.
   (El precio NUNCA se menciona en el primer contacto — pero es parte de la identidad.)
4. **A medida, no plantilla.** Construimos según *tu* visión, no encajamos tu negocio
   en una plantilla genérica. Lo tuyo es tuyo, sin ataduras a plataformas.
5. **Acompañamiento.** No entregamos y desaparecemos; estamos ahí para ayudar a escalar.

> **Regla de oro inquebrantable:** todo esto lo hacemos "yo y mi equipo", personas.
> JAMÁS se menciona IA, bots ni automatización. En ningún mensaje, en ningún escenario.

---

## 3) Cómo se traduce a la estrategia de contacto (ya implementado en el código)

| Situación | Estrategia | Dónde está en el código |
|---|---|---|
| Cliente **local pequeño/mediano** | Tono cercano, "amigo del barrio que sabe de esto" | `personalizar._registro_de` → LOCAL_CERCANO |
| **Empresa B2B grande** | Tono profesional, autoridad serena, de socio técnico a socio | `personalizar._registro_de` → B2B_GRANDE |
| Negocio **sin web / web caída** o local visual | Sí ofrecer preview/demo (impacta, tiene sentido) | `personalizar._conviene_preview` |
| **B2B grande** o quien ya tiene web buena | NO ofrecer preview (esperan conversación, no demo genérica) | `personalizar._conviene_preview` |
| Lead en Holanda / Alemania / Italia / Francia | Mensaje en SU idioma, nunca otro | `core_idioma` |
| Fin de semana | Solo negocios que abren sáb/dom (hostelería, estética…) | `core_validacion.abre_en_finde` |

**Dinero:** nunca en el primer mensaje. El objetivo del primer contacto es *conectar
y abrir conversación*, no vender. El precio llega cuando hay interés, como propuesta a medida.

**Previews:** se ofrecen solo cuando convienen. Si mandar una demo a alguien que no va
a responder no sirve de nada, no se manda; se prioriza la conversación.

---

## 4) Mensaje único por negocio (no hay dos iguales)

Cada mensaje se genera con la IA a partir de las señales reales del lead (nombre,
nicho, ciudad, estado de su web, si tiene redes) + un tono aleatorio dentro del
registro correcto. Es imposible que dos negocios reciban el mismo texto. El fallback
sin IA usa plantillas combinatorias (varias aperturas/observaciones/cierres por idioma)
para que tampoco se repitan.

---

## 5) Frase-resumen de posicionamiento (para tu cabeza, no para enviar)

> "La cercanía de un amigo que sabe de esto, la rapidez que una agencia no te da, y
> algo hecho a tu medida sin atarte a nadie — hecho por personas que se interesan de
> verdad por tu negocio."
