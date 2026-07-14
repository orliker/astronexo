# BRIEFING — 2026-06-06T11:34:00+01:00

## Mission
Build a strict contact validation system for emails (DNS/SMTP) and phone numbers (WhatsApp formatting).

## 🔒 My Identity
- Archetype: worker
- Roles: implementer, qa, specialist
- Working directory: C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo\.agents\worker_m2_validation
- Original parent: 21fc0973-8893-44b6-9a3e-3182e7d6da13
- Milestone: Milestone 2: Strict Contact Validation System

## 🔒 Key Constraints
- Must verify email via DNS MX and SMTP RCPT TO without sending.
- Must verify phone numbers for WhatsApp validity using phonenumbers library.
- MUST NOT cheat. Genuine implementation required.
- Do not use hardcoded test results.

## Current Parent
- Conversation ID: 21fc0973-8893-44b6-9a3e-3182e7d6da13
- Updated: 2026-06-06T11:34:00+01:00

## Task Summary
- **What to build**: Email and phone validator.
- **Success criteria**: 5 emails (2 fake rejected, 3 real accepted), 5 phones (valid format for WhatsApp).
- **Interface contracts**: N/A
- **Code layout**: validation/ folder in project root.

## Key Decisions Made
- Use dnspython for MX lookup.
- Use smtplib for SMTP check.
- Use phonenumbers for phone validation.
