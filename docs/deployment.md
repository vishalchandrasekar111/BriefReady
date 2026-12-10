# Deploy BriefReady to Render

## Service configuration

| Setting | Value |
| --- | --- |
| Service type | Web Service |
| Runtime | Python |
| Git repository | `vishalchandrasekar111/BriefReady` |
| Branch | `main` |
| Root directory | Repository root. Leave the field blank. |
| Instance type | Free for the Round 2 demo |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn --bind 0.0.0.0:$PORT app:app` |
| Health check path | `/health` |
| Environment variables | `PYTHON_VERSION=3.14.10`, `FLASK_DEBUG=0` |

Render supplies `PORT`. Leave it unset in the service’s custom environment variables unless there is a specific need to override it. Gunicorn imports the Flask application from `app.py`, binds to the assigned port, and serves both the API and static assets. The WSGI application sets Flask debug mode to false. [Render web services](https://render.com/docs/web-services#port-binding) · [Render Python versions](https://render.com/docs/python-version)

The pinned Gunicorn release, `27.0.1`, supports Python 3.10 and later. The requirements marker installs it on POSIX platforms, including Render’s Linux runtime. Local Windows development uses Flask’s development server. The app has no database, API keys, persistent disk, Node build step, or external runtime service requirements. [Gunicorn package metadata](https://pypi.org/project/gunicorn/27.0.1/)

## Verification before deployment

From the repository root on Linux, install the requirements into a Python 3.14.10 environment. Then check and start the WSGI entry point using a local port.

```sh
python --version
python -m pip install -r requirements.txt
PORT=8000
gunicorn --check-config --bind 0.0.0.0:$PORT app:app
gunicorn --bind 0.0.0.0:$PORT app:app
```

From a second terminal, request `http://127.0.0.1:8000/health`. Expect HTTP 200 and `{"status":"ok"}`. The route reads no project input and makes no external checks. Its purpose is to show that the application is running and accepts HTTP requests. [Render health checks](https://render.com/docs/health-checks)

Local Windows checks covered Python 3.10.11 and 3.14.10. The Python 3.14.10 Linux x86-64 wheels resolve, including Gunicorn and the pinned packages with native code. Actual Gunicorn startup and port binding remain Linux verification tasks.

## Deployment steps

1. After approval, confirm that the intended release commit is on `main` and that its tests pass.
2. In the Render dashboard, choose **New → Web Service**, connect the GitHub repository, and enter the settings above.
3. Confirm the instance is **Free** before creating the service. For the first release, turn off auto-deploys if future pushes should require manual approval.
4. Create the service when deployment is authorized. Check the build and start logs for the expected Python version, successful Gunicorn startup, and a passing health check.
5. Complete the hosted checks below on the Render HTTPS URL. [Render Flask deployment guide](https://render.com/docs/deploy-flask)

## Hosted verification checklist

- [ ] The service reports healthy, and `GET /health` returns HTTP 200 with the expected JSON body.
- [ ] The homepage renders over HTTPS. The stylesheet and both JavaScript files load. `/static/workspace_storage.mjs` is served as `text/javascript` or `application/javascript`, and the browser shows no strict-MIME module error.
- [ ] The restaurant example returns 56.25% clarity and **Not passed**, with 2 of 6 critical decisions resolved.
- [ ] Test a synthetic clarification, a saved-workspace restore, Unicode evidence highlighting, and brief copying through the hosted interface.
- [ ] Confirm that analysis, clarification, and restore responses include `Cache-Control: no-store`. Confirm that debug pages are disabled and that deployment logs contain no request or answer bodies.
- [ ] Confirm that local saving is opt-in. A saved workspace from localhost is scoped to localhost and is unavailable on the Render origin. Complete the [independent checklist](manual_test_checklist.md) against the hosted URL.

## Free hosting limitations

Free services can sleep after 15 minutes of inactivity, and the first request after sleep can take about a minute. Test a cold start before the demo. Free instances have usage limits and are intended for demos and evaluation. BriefReady relies on no server disk state. Optional saved workspaces remain unencrypted in the user’s browser. [Render Free instance limits](https://render.com/docs/free)
