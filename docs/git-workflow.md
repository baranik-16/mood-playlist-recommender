# Git workflow

The repository uses phase checkpoints rather than academic phase names in code/UI. Each completed, verified engineering release is committed with a feature-oriented message and optionally tagged with a semantic version.

## First repository push

From the project root:

```powershell
git init
git branch -M main
git status
git add .
git status
git commit -m "feat: establish multilingual mood recommendation platform"
git remote add origin https://github.com/<YOUR_USERNAME>/mood-playlist-app.git
git push -u origin main
git tag -a v0.4.0 -m "Verified multilingual catalogue and hybrid recommender"
git push origin v0.4.0
```

Before `git add`, confirm that `.env`, `*.db`, `venv/`, `node_modules/`, `.next/`, model weights and generated `catalog_full.csv` are ignored.

## Every subsequent release

Run verification first:

```powershell
.\scripts\verify.ps1
```

Then:

```powershell
git status
git add .
git status
git commit -m "feat: <engineering change>"
git push origin main
```

For stable checkpoints, tag them:

```powershell
git tag -a v0.5.0 -m "Persistent feedback-driven personalization"
git push origin v0.5.0
```

Recommended commit messages describe the actual change, for example:

- `feat: add persistent feedback-driven personalization`
- `feat: add PostgreSQL migrations and production persistence`
- `test: expand recommendation and security coverage`
- `deploy: add production CI and cloud configuration`
