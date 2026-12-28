# Governance notes

This is a prototype. These notes are engineering guidance, not legal advice or a declaration of conformity.

## Classification

Retail product ranking is not generally listed as a high-risk use in Annex III of the [EU AI Act](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32024R1689). Reassess with counsel if the system is used for consequential decisions such as credit, employment, education or essential services.

## Risks

| Risk | Current control | Gap before production |
|---|---|---|
| Unavailable product shown | In-stock filter and grounding check | Live inventory |
| Protected attribute affects ranking | Field removal and per-request counterfactual check | Proxy attributes |
| Unequal outcomes | Offline parity audit | Representative data and a named owner |
| Intent misread | Clarifying question | Measure whether it helps |
| Failed check goes unnoticed | `human_review_required` flag | Alerting and a trained reviewer |

Consent, retention, access control and incident handling are not implemented here.
