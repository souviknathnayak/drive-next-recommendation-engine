# DriveNext

[![tests](https://github.com/souviknathnayak/drive-next-recommendation-engine/actions/workflows/tests.yml/badge.svg)](https://github.com/souviknathnayak/drive-next-recommendation-engine/actions/workflows/tests.yml)

A small, explainable product recommender. It shows why each item was picked, asks a question when a shopper's intent seems to change, and checks on every request that protected attributes don't affect the ranking.

Python standard library only: no packages, API keys or external calls.

![DriveNext demo](docs/screenshot.png)

## Run it

Requires Python 3.10+.

```bash
python -m app.server                             # open http://localhost:8080
python -m unittest discover -s tests -t . -v     # run the tests
```

## How it works

```mermaid
flowchart LR
    A[Preferences and browsing] --> B[Remove protected fields]
    B --> C[Score in-stock items]
    C --> D[Grounding and counterfactual checks]
    D --> E[Results with evidence]
    A --> F{Intent changed?}
    F -- yes --> G[Ask one question]
```

| Decision | Why |
|---|---|
| Rule-based scoring | Every score can be traced to an input. The trade-off is that it doesn't learn from outcomes. |
| Stated preferences weigh 30, browsing 10 | What a shopper says is a stronger signal than what they clicked. The weights are hand-set, not tuned. |
| Counterfactual check on each request | Re-ranks with each protected field changed and flags any difference, so a future ranker that uses one is caught. |
| Ask when intent shifts | One question is safer than silently overwriting a shopper's profile. |

## API

| Endpoint | Purpose |
|---|---|
| `POST /api/recommend` | Rank a catalog for a shopper |
| `POST /api/fairness-audit` | Compare recommendation rates between groups, offline |
| `GET /api/status` | Request count, latency and guardrail failures |

```bash
curl -X POST localhost:8080/api/recommend \
  -d '{"profile": {"preferences": ["trail"]}, "session_events": [{"category": "travel"}]}'
```

## Limitations

- The catalog is a five-item demo, and there is no offline relevance evaluation yet.
- There is no LLM. The recommender-agent pattern is inspired by [Microsoft RecAI](https://github.com/microsoft/recai), but the agent layer is not built.
- The counterfactual check covers direct use of protected fields, not proxies such as location.
- Metrics are held in memory and reset on restart.

**Next:** evaluate against a public dataset (precision@k, NDCG), then add an LLM layer that may only choose from ranked results.

More: [evaluation](docs/EVALUATION.md) · [governance](docs/GOVERNANCE.md)
