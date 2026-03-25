# Publish this source tree to GitHub

This project is already arranged as a GitHub-ready repository layout:

- `.github/workflows/ci.yml` for automated tests
- `.gitignore`
- `LICENSE`
- `README.md`
- build scripts for Windows packaging

## Minimal command-line flow

```bash
git init -b main
git add .
git commit -m "Initial commit"
git remote add origin REMOTE-URL
git push -u origin main
```

## GitHub CLI alternative

```bash
gh repo create --source=. --public --push
```

Replace `--public` with `--private` if needed.
