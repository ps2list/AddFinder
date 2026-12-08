# AddFinder

Configurable 2dehands.be listing monitor with multiple independent searches, Telegram notifications, GitHub Actions scheduling, and a password-protected dashboard.

## Components
- `addfinder.py`: scheduled search runner
- `sources/twedehands.py`: 2dehands API adapter
- `searches.json`: editable search profiles
- `web/`: static dashboard (GitHub Pages)
- `cloudflare/worker.js`: password login + GitHub-backed dashboard API
- `.github/workflows/search.yml`: every-five-minute workflow

Read `SETUP.md` before enabling the workflow. The first release intentionally fails closed when the 2dehands API fails or when a radius filter cannot be verified from listing coordinates.
