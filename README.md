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

## Screenshots

_Coming soon._

## License

_To be decided._