# Pip — Bug Detective

A small Streamlit developer buddy for SSW 625 Assignment 4. Pip lets a live Gemini model choose the supplied tools, feeds the real observations back to the model, and displays a beginner-friendly evidence-based report.

## Run locally

Use Python 3.12:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .streamlit\secrets.example.toml .streamlit\secrets.toml
# Edit secrets.toml privately. Never commit it.
.venv\Scripts\python -m streamlit run app.py
```

The tested model is `gemini-3.5-flash-lite`. Use a Gemini Developer API project on the Free tier and do not enable paid billing. Model availability and quota are account-dependent. The instructor never supplies a key.

## Deploy to Streamlit Community Cloud

1. Put the sanitized project contents at the root of `Victor-Del-Rio/SSW625_HW4` on `main`.
2. At https://share.streamlit.io/deploy select that repository, `main`, and `app.py`.
3. In Advanced settings choose Python 3.12. Paste your local `.streamlit/secrets.toml` values into the platform's Secrets box, not GitHub.
4. Deploy. Make the app public in Sharing settings.
5. Open the published `https://...streamlit.app` URL in a signed-out/private browser window. Run Calculator, Reset, and Task counter. Check Replay a saved run.
6. Keep it available through grading and at least seven days after the due date, unless grading is confirmed complete. Free hosting may require a wake-up step.

Only `GEMINI_API_KEY` and `GEMINI_MODEL` are needed. Never upload the real secrets file, local logs, virtual environment, or API key. A source ZIP is not an app entrypoint: GitHub must contain the extracted files.

## Evidence and boundaries

Required supplied examples, requirements, tests, and `tools.py` are unchanged. Calculator intentionally has one failing test (floor division), task_counter passes three supplied tests. Average is optional and remains available.

`controller.py` allows at most four tool executions and five model calls. It validates actions and the selected case, requires inspection and actual test results, returns observations to the model, and rejects mismatched statuses and invented test-output quotations. No arbitrary visitor code runs. Tool/environment failures are distinguished from assertion failures. The app never changes classroom source code.

The activity notebook exposes brief action reasons, actual observations, and next steps. It does not request a private reasoning transcript. Exact repeated requests are cached for ten minutes within a session and labeled; Reset clears the session cache. Changing the case or task removes stale displayed results.

`saved_runs/` contains actual completed live-Gemini runs with real pytest output. The app labels replay and displays its original case and time. Replays are not new runs. Controller and interface tests use clearly identified scripted planner fixtures; those fixtures are never shipped as live replay recordings.

## Check implementation

```powershell
python -m pytest -q tests/test_controller.py tests/test_interface.py
```

Running all supplied case tests includes the intentionally failing calculator/average examples; a nonzero exit is expected. Do not alter them to make the baseline pass.

Capture a genuine live replay with `python capture_evidence.py --case calculator`. Failed live attempts go to git-ignored local evidence, never to the successful replay list.

## Human judgment

An initial live task_counter run suggested testing missing `done` fields. The written contract requires every dictionary to contain a boolean `done` field, so this was limited to a possible requirements extension rather than a confirmed defect or required fix. The prompt was improved accordingly. The original run is retained honestly with its prompt hash.

Public accessibility, classmate feedback, and the final submitted URL require the user's deployment and a real peer trial. No peer feedback is invented. See `peer_test.txt` and `recording_script.txt`.

## Sources

- Assignment 4 and the supplied Developer Buddy starter.
- Gemini API: https://ai.google.dev/gemini-api/docs/structured-output and https://ai.google.dev/gemini-api/docs/pricing
- Streamlit deployment: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app

Developed for Victor Del Rio Foces with AI-assisted implementation and verification; Victor reviews requirement judgments, manages deployment and obtains real peer feedback.
