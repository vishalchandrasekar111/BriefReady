# BriefReady

BriefReady is Team Akatsuki’s CodeEncoders Hackathon project. It will turn vague client requests into actionable briefs while keeping client-confirmed requirements distinct from assumptions.

## Local setup

From the project root, use Python 3.10 or later. In PowerShell, run the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run
```

Open [the local homepage](http://127.0.0.1:5000/). It displays the team heading and a message confirming that JavaScript ran.

## Smoke test

```powershell
.\.venv\Scripts\python.exe -m pytest
```
