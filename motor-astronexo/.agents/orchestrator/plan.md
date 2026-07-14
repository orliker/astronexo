# AstroNexo Business Engine - Lead Engine Plan

## Milestones

| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 1 | Scraping/Bypass | Scraper script to extract 5 businesses from a protected web environment | none | PLANNED |
| 2 | Validation | Email SMTP validation and WhatsApp phone validation | none | PLANNED |
| 3 | Market Simulator | AI agent simulator to test A/B/C prospect messages | none | PLANNED |

## Interface Contracts
- **Scraping**: Output `JSON` with business data.
- **Validation**: Read emails and phones, return validated list.
- **Simulator**: Return a report with 3 strategies and Win Rate.

## Acceptance Criteria
- [ ] Scraping script demonstration on 5 businesses returning JSON.
- [ ] Email validation script rejecting 2 false, accepting 3 real.
- [ ] Phone validation script.
- [ ] Simulator script producing a report for a €3000 service.
