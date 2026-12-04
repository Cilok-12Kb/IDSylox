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
- [ ] Live capture

## Running the Frontend (for now)

```powershell
cd Frontend
npm install
npm run dev
```

The app is served at http://localhost:5173 and currently uses mock data.

## Screenshots

_Coming soon._

## License

_To be decided._