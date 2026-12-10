# BriefReady

BriefReady is Team Akatsuki’s CodeEncoders Hackathon project. It will turn vague client requests into actionable briefs while keeping client-confirmed requirements distinct from assumptions.

## Local setup

From the project root, use Python 3.10 or later. In PowerShell, run the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run
```

Open [BriefReady locally](http://127.0.0.1:5000/) and use **Load example** to try the complete analysis and clarification workflow.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
node --test tests/test_workspace_storage.mjs
```

See the [Round 2 testing report](docs/testing_report.md) and [independent browser checklist](docs/manual_test_checklist.md).
