# Git Workflow & Release Process

Major engineering work is developed on descriptive feature branches off `main`, verified locally and via GitHub Actions CI, merged cleanly into `main`, and tagged at stable release checkpoints.

## Standard Feature Workflow

```powershell
# 1. Sync main
git checkout main
git pull origin main

# 2. Create a descriptive branch
git checkout -b feat/postgresql-alembic-migrations

# 3. Implement changes and run full local verification
.\scripts\verify.ps1

# 4. Inspect tracked files and confirm no secrets/binaries are staged
git status
git ls-files | Select-String -Pattern '\.env$|\.db$|\.sqlite|\.safetensors|\.pt$'

# 5. Commit using Conventional Commits
git add .
git commit -m "feat: migrate persistence layer to PostgreSQL and Alembic"

# 6. Push branch and open a Pull Request (CI runs automatically)
git push -u origin feat/postgresql-alembic-migrations
```

## Conventional Commit Style

- `feat:` new feature or subsystem capability
- `fix:` bug fix or regression repair
- `perf:` measurable latency/throughput optimization
- `test:` unit, integration, evaluation, or migration tests
- `ci:` GitHub Actions or verification script changes
- `docs:` architecture, ML, evaluation, security, or deployment docs
- `chore:` containerization, tooling, or release maintenance

## Release Tagging

After merging to `main` and verifying CI passes:

```powershell
git checkout main
git pull origin main
git tag -a v1.0.0 -m "v1.0.0: Production-ready multilingual mood recommender platform"
git push origin v1.0.0
```

## Security Exclusions

`.gitignore` excludes `.env`, `*.db`, `*.sqlite*`, `venv/`, `node_modules/`, `.next/`, large generated `backend/data/catalog_full.csv`, Hugging Face caches, and downloaded model weights (`*.safetensors`, `*.pt`, `*.pth`, `*.bin`). Always preserve `.env.example`, seed datasets, configuration manifests, migrations, and reproducible scripts in Git.
