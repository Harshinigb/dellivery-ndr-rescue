# Deployment Guide — Dellivery NDR Rescue

## 1. Deployment overview

The application is designed to run as a single Docker-based
web service containing the React frontend, FastAPI backend
and application background workers.

The production entry point is:

`backend/app/deployment.py`

FastAPI serves the compiled React application and the
REST API from the same public HTTPS origin.

## 2. Container architecture

The root Dockerfile contains two build stages:

1. Node.js stage: install frontend dependencies and compile
   the React and TypeScript application.
2. Python stage: install backend dependencies, include the
   compiled frontend and start the production application.

The container uses one application worker to preserve
the existing single-process coordination model.

## 3. Recommended hosting

Render is a suitable hosting option for the pilot.

Recommended configuration:

| Setting | Value |
|---|---|
| Service type | Web Service |
| Runtime | Docker |
| Root directory | Repository root |
| Dockerfile | Dockerfile |
| Health check path | /api/health |
| Application workers | 1 |
| Persistent disk mount | /app/data |
| Initial disk size | 1 GB |

A paid instance with a persistent disk is recommended
for continuous background processing and database retention.

Free hosting can support a temporary demonstration but
may sleep during inactivity and lose local database state
across restarts.

Hosting references:

- https://render.com/docs/web-services
- https://render.com/docs/disks
- https://render.com/docs/free

## 4. Environment configuration

Use `.env.example` as the reference configuration.

Configure actual secrets through the hosting platform's
environment variable settings.

| Variable | Purpose |
|---|---|
| TMS_BASE_URL | Hosted TMS sandbox |
| TMS_API_KEY | Application sandbox credentials |
| APP_ENCRYPTION_KEY | Encryption of stored credentials |
| OPS_TOKEN | Operations console authorization |
| EVAL_ENABLED | Assessment API availability |
| DEMO_ENABLED | Synthetic shipment demonstrations |
| BACKGROUND_ENABLED | Automatic workers |
| LLM_ENABLED | Optional model fallback |
| GROQ_API_KEY | Groq authentication |
| LLM_MODEL | Selected model |
| VOICE_ENABLED | Voice follow-up functionality |
| TWILIO_ACCOUNT_SID | Twilio account configuration |
| TWILIO_AUTH_TOKEN | Twilio authentication |
| TWILIO_FROM_NUMBER | Authorized calling number |
| VOICE_TEST_TO | Verified consenting test recipient |
| VOICE_TWIML_URL | Public TwiML webhook |

Never publish actual credential values.

For initial deployment, keep background processing and
voice calls disabled until the application health,
database and API configuration are verified.

Enable assessment hooks explicitly before the automated
evaluation takes place.

## 5. Database configuration

The SQLite database is created at:

```text
/app/data/rescue.sqlite3
```

For persistent deployment, mount a disk at `/app/data`.

The persistent database stores conversations, shipment
operations, audit events, brand configuration and
voice-call attempt records.

Do not upload the local operational database into the
public Git repository.

Without persistent storage, restart-safe deduplication
cannot be guaranteed across hosting restarts.

## 6. Deployment procedure

1. Create the public GitHub repository.
2. Push the sanitized application source.
3. Connect the repository to Render.
4. Create a Docker Web Service.
5. Configure environment variables.
6. Attach persistent storage when using a supported
   paid compute plan.
7. Configure `/api/health` as the health check path.
8. Deploy the application.
9. Verify the public frontend and API endpoints.
10. Enable the required background services.
11. Configure and verify the voice webhook.
12. Run final live assessment tests.

## 7. Voice webhook configuration

After deployment, the backend exposes the TwiML endpoint:

```text
/api/voice/twiml
```

Set `VOICE_TWIML_URL` to the deployed application's public
HTTPS URL followed by `/api/voice/twiml`.

The public webhook returns a delivery reminder message.
It does not authorize shipment writes or initiate calls.

The voice worker must remain restricted to an explicitly
authorized sandbox demo and verified test recipient.

Enable outbound calling only after successful webhook
verification.

Continuous voice processing and restart-safe call attempt
history require persistent application storage.

Temporary Cloudflare tunnels are not required after
successful cloud deployment.

## 8. Post-deployment verification

Verify the following:

- Frontend loads from the public URL.
- Health endpoint returns HTTP 200.
- Swagger documentation is available.
- Assessment hooks are enabled.
- Operations endpoints require authorization.
- TMS sandbox connection succeeds.
- Customer chat returns multilingual replies.
- Shipment changes require confirmation.
- Verified TMS write-back succeeds.
- Duplicate operations are prevented.
- STOP prevents further automated communication.
- Brand restrictions are enforced.
- Background polling and reminders operate.
- Voice webhook returns valid TwiML.
- Authorized outbound voice demonstration succeeds.
- Database state survives a controlled restart when using
  persistent storage.

## 9. Local combined application test

Build the frontend:

```powershell
cd frontend
npm run build
cd ..
```

Start the combined application:

```powershell
cd backend
python -m uvicorn app.deployment:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open:

- http://127.0.0.1:8000
- http://127.0.0.1:8000/api/health
- http://127.0.0.1:8000/docs

## 10. Release security checks

From the repository root:

```powershell
python release_preflight.py
```

Verify that real credentials, private databases,
customer datasets, temporary webhook URLs and local
installation artifacts are not included.

Manually inspect public screenshots for private information.

## 11. Deployment status

The combined frontend and backend have been verified locally.

The Docker configuration has been prepared. Its container
build must still be verified by the hosting platform.

## Live Demo

- Application: https://dellivery-ndr-rescue-l3d7.onrender.com/
- API Documentation: https://dellivery-ndr-rescue-l3d7.onrender.com/docs
- Health Check: https://dellivery-ndr-rescue-l3d7.onrender.com/api/health

### Deployment Status

- Frontend and backend deployed successfully on Render.
- Live TMS integration and pagination verified.
- Both mandatory evaluation API endpoints tested successfully.
- Sandbox delivery rescheduling and write-back verified.
- Twilio voice follow-up successfully tested locally.
- Hosted voice configuration verification pending.

The free Render instance uses ephemeral SQLite storage
and may experience cold-start delays.