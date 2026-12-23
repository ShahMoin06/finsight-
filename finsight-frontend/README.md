# FinSight Frontend

Next.js 14 + TypeScript dashboard for the FinSight analysis API. See the [project README](../README.md) for the full picture.

```bash
npm install
npm run dev          # http://localhost:3000
```

The backend must be running (`python app.py` in `../finsight`). Point the frontend at another backend with
`NEXT_PUBLIC_FLASK_URL=http://host:5000/api/v1` in `.env.local`.

| Route | What it shows |
|---|---|
| `/upload` | Upload a PSX annual report PDF, or open the demo company |
| `/results` | Health score, Altman Z″, DuPont, headline figures, risk flags, ratio table, commentary, PDF export |
| `/results?demo=1` | Shareable link straight to the demo dashboard |

The last analysis is kept in `sessionStorage`, so refreshing `/results` does not re-run the LLM.
