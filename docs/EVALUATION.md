# Evaluation

## Covered by automated tests

- Only in-stock catalog items are returned
- Changing any protected field leaves the ranking unchanged, and a deliberately biased ranker is caught
- Stated preferences outrank browsing; matching uses whole words
- Intent-shift questions name the right categories and are skipped for new shoppers
- The fairness audit counts eligible people only, and is inconclusive with one group
- Malformed requests return HTTP 400

## Not covered yet

- Recommendation quality (precision@k, NDCG) on real interaction data
- Outcome parity on representative data, including proxy attributes and intersectional groups
- Load and security testing
