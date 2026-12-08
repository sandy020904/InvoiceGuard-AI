# Deployment

Render's native Python runtime includes Node.js and npm. The build installs locked Python and npm dependencies and compiles React. One Uvicorn process serves both the frontend and the API, listens on Render's assigned PORT, and exposes /api/health for database connectivity checks. [Render native runtimes](https://render.com/docs/native-runtimes)

## Local verification

Follow the README setup and production frontend build instructions. Open http://127.0.0.1:8000 and check http://127.0.0.1:8000/api/health. Local storage defaults to the data directory. [Local setup](../README.md#what-i-built-and-how-to-run-it)

## Credential-gated Render demo

1. Publish the source to a candidate-owned GitHub repository after review and authorization. Ensure .env and data are excluded.
2. Create a Render Blueprint from the repository root using render.yaml. For manual setup, create a free Python Web Service and copy the build command, start command, health check path, and environment settings from the Blueprint.
3. Set OPENROUTER_API_KEY as a secret. The Blueprint selects AI_PROVIDER=openrouter and OPENROUTER_MODEL=`nvidia/nemotron-3.5-super-vl:free`. To use Gemini instead, set AI_PROVIDER=gemini and add GEMINI_API_KEY and GEMINI_MODEL. Keep APP_ENV=production. DEMO_USER defaults to reviewer. Retrieve the generated DEMO_PASSWORD from Render and share it privately with intended reviewers. Use a strong unique password of at least 16 characters if setting it manually.
4. Visit the assigned HTTPS URL. Confirm /api/health succeeds and the workspace requests the demo credentials. In a separate unauthenticated client, confirm /api/invoices returns 401. Sign in and upload only synthetic documents. Review the application's records and test the CSV. Share the URL only after these checks.

Render Free spins down after 15 idle minutes and can take about one minute to wake. Its filesystem is ephemeral. SQLite records and uploaded originals disappear on redeploy, restart or idle spin-down. Duplicate detection starts with the records available after each restart. Run one process and one replica. A production financial workflow requires durable storage, real authorization, retention rules, monitoring and secure access. [Render Free](https://render.com/docs/free) · [Blueprint reference](https://render.com/docs/blueprint-spec)

The demo login gates shared records, previews and mutation endpoints. Reviewers with the same credentials share a single synthetic workspace. The app limits concurrent uploads and provider calls. Keep credentials private, use HTTPS, set provider quotas and use fictional fixtures only. A public anonymous link with unrestricted upload or history is outside this deployment configuration.

Deployment status and the exact local execution evidence are recorded in the verification log.

