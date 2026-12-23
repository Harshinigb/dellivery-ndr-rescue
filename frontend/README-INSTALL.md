# Step 36 — Operations console

Copy the four complete files in this ZIP's frontend/src directory into the EXISTING frontend/src directory of your project. Replace App.tsx when prompted. Do not delete your other files or recreate the Vite project.

Files:
- App.tsx — adds Operations and Customer chat navigation; existing private chat links continue to work.
- OpsDashboard.tsx — authorized dashboard, real-time metrics, filters and pagination, conversation view, timeline, takeover, resume and human messaging.
- OpsDashboard.css — matching responsive styling.
- opsApi.ts — typed calls to your existing operations backend.

Keep the existing CustomerChat.tsx (including your replaceAll compatibility fix), api.ts, App.css, index.css, main.tsx, package.json and vite.config.ts.

In the frontend terminal run npm run build, then npm run dev.
Keep FastAPI running at 127.0.0.1:8000. Open http://localhost:5173/#/ops.
Enter the OPS_TOKEN already configured in your project's .env. Do not share the token or place it in frontend code. The app keeps it in memory, not localStorage. Reloading requires signing in again.

Check that:
1. The dashboard shows real backend metrics and rows, including your resolved sample shipment.
2. Search by a test AWB, filter by status, language and reason, and reset filters.
3. Open a shipment, inspect Conversation and Timeline.
4. On an active synthetic test conversation (not a closed or resolved one), open Customer chat in another tab, take over, send a human message, then resume AI. Use synthetic sandbox data only.
5. Sign out and verify the dashboard requires a token again.

Metrics are retrieved from the backend, not invented. Rescue outcomes represent actions recorded, not final delivery proof. The console polls the local operations API every seven seconds and the open detail every five seconds. Filters and pagination are server-side. The backend's authenticated operations endpoints remain responsible for authorization, PII masking and safe write-back. This patch does not change backend logic.
