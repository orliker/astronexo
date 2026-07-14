# AstroNexo — Autonomous B2B outreach engine

An outreach system that discovers, qualifies and contacts businesses **with no human in the loop**.
Every message is written by an LLM. Nothing is sent until a validator I wrote agrees it's good enough.

It runs on a scheduler every 30 minutes and sustains **10 WhatsApp + 50 Instagram DMs + 60 emails a day**.

> Portfolio repository. Credentials, lead data and browser sessions are not included —
> see [`.env.example`](.env.example) for the variables the system expects.

---

## The interesting problem

Anyone can wire an LLM to a mail sender. The hard part is that **an LLM writing 120 cold messages a day
will embarrass you roughly 120 times a day** — it will pitch a table-booking system to a bakery, open with
"you might be losing customers", paste raw scraper output into the message, or write in Spanish to a
business in Manchester.

So the architecture is not *generate → send*. It's **generate → prosecute → send**.

### The guardrail layer (`message_guard.py`)

Every generated message is run past a set of rejection rules before it can leave:

| Guard | Rejects |
|---|---|
| `idioma_mezclado` | Message language doesn't match the lead's market |
| `oferta_reservas_a_negocio_walk_in` | Offering a booking system to a counter-service business (bakery, kiosk) |
| `url_en_mensaje` | Any URL — kills deliverability and reads like spam |
| `muletilla_generica` | Sales clichés ("you may be losing customers…") |
| `evidencia_cruda_pegada` | Raw scraper evidence leaked into the copy |

A rejected message doesn't get patched — it gets **regenerated**. The prompt is the hypothesis; the guard
is the test. This is the piece I'd point at first in an interview.

### Why the language guard exists

It started as a real bug. The prompt was written entirely in Spanish, so Gemini wrote Spanish copy for UK
leads — and the validator then rejected **100% of emails**. The fix wasn't a bigger prompt: it was making
output language an explicit, testable property of the pipeline (`output_language()`), enforced in the
system prompt *and* checked after generation.

---

## Architecture

```
motor-astronexo/          Lead discovery
  └─ Overpass / OpenStreetMap  → tens of thousands of businesses per sweep
  └─ web verification           → does this business actually have a website?
  └─ persistent cache (30d TTL) → stop re-verifying the same leads every cycle

SISTEMA_CIERRE/           Orchestration + delivery
  ├─ orquestador.py           scheduler, quotas, channel priority
  ├─ message_strategy.py      prompt construction, per-market language
  ├─ message_guard.py         ← the rejection rules
  ├─ commercial_diagnosis.py  which service actually fits this business
  ├─ wa_rampa.py              anti-ban ramp-up for WhatsApp
  └─ senders: WhatsApp (Playwright) · Email (SMTP) · Instagram (Node)
```

**Ordering matters:** WhatsApp → Instagram → email. Discovery runs in a 7–9am prep window so that at 9:00
the system *sends* rather than *searches*.

## Engineering decisions worth explaining

- **The lead pool is never the bottleneck.** Overpass returns ~14,700 businesses for Madrid alone. If a
  channel reports "no leads", that's a funnel bug, not an empty world — so the code treats it as one.
- **A silent dependency failure is the worst kind.** `discover_official_web` was failing without raising:
  the package had been renamed (`duckduckgo-search` → `ddgs`), so businesses *without* a website — the
  primary target — were never being flagged as such. No error, no crash, just quietly wrong results.
  Root cause fixed, plus a regression check.
- **Zero results is a valid answer.** `ddgs>=9` raises on an empty result set. The code was treating that
  as a failed search. But "we searched and found no website" is exactly the signal we're looking for.
- **Rate limits are a product constraint, not a config value.** `wa_rampa.py` ramps WhatsApp volume over
  weeks (8 → 15 → 20). The env var can only ever *lower* the ceiling, never raise it.

## Stack

Python · Playwright · Node.js · Gemini API · OpenStreetMap/Overpass · SMTP · pytest

## Running it

```bash
python -m venv .venv && .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env       # then add your own keys
python SISTEMA_CIERRE/orquestador.py
```

---

**Alexander Ruiz** — Porto, Portugal · orlaikerpo@gmail.com
