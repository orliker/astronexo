# CONTEXTO PARA IA: motor-astronexo

Ruta en el respaldo: 01_ESCRITORIO_LOCAL\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo

## Descripción recuperada

# Motor AstroNexo â€” GuÃ­a del sistema (v2)

Motor de prospecciÃ³n B2B/B2C: **busca** negocios, los **filtra** por un embudo de
calidad, **personaliza** mensajes y **contacta** por email y WhatsApp. TÃº solo
cierras las ventas de los que respondan interesados.

> **Lo primero (seguridad).** Antes de usar nada, lee la secciÃ³n [Seguridad](#seguridad-haz-esto-hoy).

---

## CÃ³mo arrancar (lo Ãºnico que necesitas)

**Doble clic en `INICIAR_ASTRONEXO.bat`.** Eso es todo. Ese ejecutable:
1. Detecta el Python correcto de tu PC (evita el stub roto de Microsoft Store que da "Permission denied").
2. La primera vez, instala solo las dependencias necesarias.
3. Corre el ciclo completo: buscar clientes â†’ escribir mensajes â†’ enviar emails â†’ enviar WhatsApp.
4. Te abre `panel.html` y `bandeja.html` al terminar.

Para las 2 tandas automÃ¡ticas (10:00 y 16:30), programa `autopiloto_diario.bat` en el
Programador de tareas de Windows (corre en silencio y registra todo en `autopiloto.log`).

## Estructura técnica

Manifiestos: requirements.txt
Carpetas principales: .agents, demos, fotos_instagram, highticket, highticket_v2, Perfil_Bot, scraper, simulator, validation, whatsapp_bot, __pycache__
Repositorio remoto: No detectado en esta raíz.

## Credenciales y servicios

No hay .env visible en esta raíz. Verificar Vercel, GitHub, Supabase, APIs y gestores de secretos.

## Instrucción para continuar

Analiza todo el proyecto 'motor-astronexo' desde esta carpeta. Lee primero este contexto, el README, los manifiestos, Git y el código. Determina objetivo, arquitectura, estado actual, cómo ejecutarlo, servicios externos, errores pendientes y próximos pasos. No sobrescribas trabajo existente ni expongas credenciales.

## Lista de reanudación

- Instalar dependencias según los manifiestos.
- Restaurar variables de entorno de forma segura.
- Comprobar rama, cambios sin commit y remoto Git.
- Ejecutar pruebas/build antes de modificar.
- Identificar despliegues y dominios asociados.
