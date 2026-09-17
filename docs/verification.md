# v0.5 Verification

Run from the project root:

```powershell
.\scripts\verify.ps1
```

The script fails immediately when any native command returns a non-zero exit code.

## Checks

1. Backend + ML source compilation.
2. Backend pytest suite.
3. Recommendation catalogue language/diversity sanity evaluation.
4. Personalization persistence/context/repeat-suppression sanity evaluation.
5. PyTorch + Transformers runtime import.
6. Frontend ESLint.
7. Optimized Next.js production build.

## Metric wording

Catalogue and personalization scripts are engineering sanity checks. They do not claim Precision@K, Recall@K or NDCG. Real held-out recommendation metrics require enough unbiased first-party interaction/relevance data.

The user-facing `/api/v1/personalization/evaluation` endpoint therefore reports observed behavioral rates and sample readiness separately from held-out ranking metrics.
