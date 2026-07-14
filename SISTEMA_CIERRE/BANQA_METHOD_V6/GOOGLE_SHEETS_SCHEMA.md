# Esquema recomendado para Google Sheets

V6 no escribe en Google Sheets. Este esquema se propone para una hoja separada llamada `BANQA_METHOD_SHADOW`.

## Identidad y evidencia

| Columna | Uso |
|---|---|
| lead_id | Identificador estable, no email ni teléfono |
| company_name | Nombre comercial |
| organization_id | Marca matriz |
| location_id | Sede concreta |
| source_url_1 | Primera fuente oficial |
| source_url_2 | Segunda fuente oficial |
| personalization_evidence | Frase factual usada para personalizar |
| evidence_quality | Confianza media 0–1 |
| critical_blocks | Bloqueos canónicos |

## BANQA fit

| Columna | Uso |
|---|---|
| banqa_fit_score | Score final 0–100 |
| premium_visual_fit | Señal 0–1 |
| expansion_signal | Señal 0–1 |
| web_mismatch_signal | Señal 0–1 |
| multi_service_signal | Señal 0–1 |
| trust_signal | Señal 0–1 |
| conversion_signal | Señal 0–1 |
| access_signal | Señal 0–1 |
| state | ENVIAR_HOY / GUARDAR / DESCARTAR |
| preview_candidate | TRUE solo si supera el gate |

## Estrategia

| Columna | Uso |
|---|---|
| outreach_angle | Ángulo específico |
| suggested_channel | email / whatsapp / instagram |
| first_message_type | Tipo de apertura |
| followup_strategy | Siguiente toque |
| recommended_offer | Oferta inicial |
| reason_for_contact | Motivo factual |

## Mensajes

| Columna | Uso |
|---|---|
| email_subject | Asunto validado |
| email_body | Email validado |
| whatsapp_body | WhatsApp validado |
| instagram_body | DM validado |
| message_version | Variante A/B |
| validation_status | READY / BLOCKED |
| validation_errors | Motivos del bloqueo |

## Funnel comercial

| Columna | Uso |
|---|---|
| sent_at | Fecha real de envío manual |
| response_at | Primera respuesta |
| conversation_started | Conversación útil |
| call_booked | Llamada agendada |
| proposal_sent | Propuesta enviada |
| closed_won | Cliente cerrado |
| closed_value | Valor del cierre |
| lost_reason | Motivo de pérdida |

Las tasas se calculan sobre enviados: respuesta, conversación, llamada, propuesta y cierre.
