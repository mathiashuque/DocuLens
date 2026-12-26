# Evaluation baselines

Run `python -m evals.run_baselines --output evals/results/baseline-v1.json`.

This is a deterministic, no-network harness over synthetic fixtures, fake embeddings, and recorded QA outputs—not a live-model benchmark.

| Suite | Dataset cases | Prediction source | Measured results |
| --- | ---: | --- | --- |
| Retrieval | 9 | deterministic fake embedding | Recall@1/3/5: 0.6667/1.0000/1.0000; MRR: 0.7963 |
| Grounded QA | 7 | recorded output | grounded success: 0.5714; citation validity: 0.6667; invalid citation rate: 0.3333 |

## Methodology and limitations

Retrieval preserves chunk/page provenance and reports cross-document leakage separately. Grounded-QA validates recorded citations against retrieved context; it does not measure live-model answer quality. Classification and extraction fixtures currently support evaluator/validator correctness only because they have no independent stored predictions; no quality score is published for them.

## Scanned-page transcription

`python -m evals.transcription_eval` renders six synthetic English and Spanish pages with known text to image-only PDF pages, runs them through the production page detection and rendering, and reports:

- **Character and word error rate:** edits needed to reach the known text, divided by its length.
- **Quote match rate:** share of expected quotes found exactly in the transcription. Citation validation needs an exact match, so one wrong accent can break a quote even when the error rate is low.

The default run scores hand-written sample outputs. It checks the evaluator, **not a model**, and its numbers must not be quoted as accuracy.

A real measurement makes six paid calls, needs `OPENAI_API_KEY` in the environment, and never runs in tests or CI:

```sh
python -m evals.transcription_eval --live --confirm-paid-calls --output evals/results/transcription-live.json
```

The pages are clean renders. They do not represent handwriting, skewed photos, stamps or poor scans, so a good result here is a lower bar than real documents.
