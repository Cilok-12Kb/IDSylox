# IDSylox — AI-Powered Network Intrusion Detection Dashboard

IDSylox detects network intrusions with a CNN that treats each NetFlow record as an image (**flow-as-image**, using *importance-weighted pixel allocation*). It is trained on the **NF-UNSW-NB15-v3** dataset (10 classes) and includes an LLM-based incident response assistant powered by Gemini, with a human always in the loop.

## Tech Stack

- **Frontend:** React, Vite, TypeScript, Tailwind CSS
- **Backend:** FastAPI, TensorFlow
- **LLM:** Gemini API

## Project Structure

```
IDSylox/
├── Frontend/   React + Vite + TypeScript dashboard UI
├── Backend/    FastAPI service: preprocessing, inference, LLM, storage
│   ├── app/       application code (core, routers, schemas, services, ml, llm, db, mocks)
│   ├── models/    trained model artifacts
│   ├── scripts/   backend utility scripts
│   ├── tests/     backend tests
│   └── data/      local runtime data (SQLite), git-ignored
├── Sensor/     traffic capture agent for the lab VM
└── scripts/    development scripts for the whole project
```

## Status

Work in progress.

- [x] Frontend UI
- [ ] Backend API
- [ ] Model inference
- [ ] LLM assistant
- [ ] Live capture — planned: custom NFStream-based extractor

Live capture is not available. The demo runs in replay mode (`LIVE_SOURCE=replay`) on the NF-UNSW-NB15-v3 test set. nProbe, the tool that produced the dataset features, is not used because version 11.2 requires a license. A future custom extractor based on NFStream plugins would be validated against the dataset using the original UNSW-NB15 pcaps.

## Running the Frontend (for now)

```powershell
cd Frontend
npm install
npm run dev
```

The app is served at http://localhost:5173 and currently uses mock data.

## Persistence (SQLite)

Alerts, incidents, PDF report metadata, assistant chat history, the LLM answer cache, the Gemini daily budget/cooldown, per-minute traffic aggregates and the replay position are stored in SQLite (`Backend/data/idsylox.db`, WAL mode) and survive restarts. The schema is managed by Alembic and `upgrade head` runs automatically at startup. The first migration of a pre-Alembic database makes a one-time backup (`idsylox.db.bak-before-b4`).

- Alert writes are batched (every 200 rows or 1 s) on a single writer thread, with backpressure instead of dropping rows. The last batch is flushed at shutdown.
- Alerts are pruned by `ALERT_RETENTION_DAYS` / `ALERT_MAX_ROWS`; alerts referenced by an incident or a report are never deleted.
- Features and images are not stored; they are recomputed from the stored raw flow. If the active model differs from the one that scored the alert, the alert detail shows a warning.
- With `LIVE_SOURCE=mock` nothing is persisted (random demo data).

### Environment variables (persistence)

| Variable | Default | Meaning |
|---|---|---|
| `ALERT_RETENTION_DAYS` | `7` | Delete alerts older than this many days (`0` = no limit). |
| `ALERT_MAX_ROWS` | `20000` | Keep at most this many alerts (`0` = no limit). Protected alerts may exceed it slightly. |
| `REPLAY_RESET_ON_START` | `false` | `true` restarts the replay from the first CSV row. IDs always continue. |
| `REPORTS_DIR` | `data/reports` | Folder for generated PDFs. |

See `Backend/.env.example` for the full list.

### Backup and restore

Stop the backend first, because the database runs in WAL mode and uses the `-wal` and `-shm` side files.

```powershell
cd Backend
# Backup (consistent copy via the SQLite backup API)
python -c "import sqlite3; s=sqlite3.connect('data/idsylox.db'); d=sqlite3.connect('data/idsylox.backup.db'); s.backup(d); d.close(); s.close()"
# Also keep data/reports/ (the PDFs); the database stores only their metadata.

# Restore (backend stopped)
Remove-Item data/idsylox.db-wal, data/idsylox.db-shm -ErrorAction SilentlyContinue
Copy-Item data/idsylox.backup.db data/idsylox.db -Force
```

If you copy files by hand instead, copy `idsylox.db`, `idsylox.db-wal` and `idsylox.db-shm` together while the backend is stopped.

### Restarting the demo data

- **Replay only:** set `REPLAY_RESET_ON_START=true`, restart the backend, then set it back to `false`. Existing alerts stay until retention removes them.
- **Clean slate:** stop the backend, delete `Backend/data/idsylox.db`, `idsylox.db-wal`, `idsylox.db-shm` and the PDFs in `Backend/data/reports/`. This also deletes user accounts; recreate one with `python scripts/create_user.py`.

## Screenshots

_Coming soon._

## License

_To be decided._