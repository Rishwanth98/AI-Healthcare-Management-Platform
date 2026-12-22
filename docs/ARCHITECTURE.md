# Architecture & Design Reference

## 1. Normalized Database Schema (11 Tables)

- `users` — Auth accounts (`admin`, `doctor`, `patient`), Argon2 hashes, active flag.
- `patients` — Patient profiles linked 1:1 to `users` (optional), unique `patient_code`, soft-delete `is_active`.
- `doctors` — Doctor profiles linked 1:1 to `users` (optional), specialization, fee, experience.
- `doctor_availability` — Recurring weekly schedule blocks (`day_of_week` 0–6, start/end times, slot length).
- `appointments` — Core scheduling table with unique nullable `active_slot_key` (`doctor_id:YYYY-MM-DD:HH:MM`) preventing double-booking at the DB level while freeing slots on cancellation.
- `invoices` — 1:1 linked to `appointments`, subtotal/tax/total, status (`pending`, `paid`, `cancelled`).
- `payments` — Simulated payment ledger linked to `invoices`.
- `prediction_logs` — Audit trail of ML predictions, input snapshots, model versions, and probabilities.
- `chat_sessions` & `chat_messages` — Per-user isolated conversation history with tool names and JSON payloads.
- `audit_logs` — Tracks auth events, CRUD changes, billing actions, ML calls, and MCP tool calls (`source="api"|"chatbot"|"mcp"`).

## 2. Role-Based Access Control (RBAC) Matrix

| Resource / Action | Admin | Doctor | Patient |
| :--- | :---: | :---: | :---: |
| List all patients | Yes | Yes | No (`403`) |
| View/Update own patient profile | Yes | — | Yes (no `is_active`) |
| Create/Deactivate patients | Yes | No (`403`) | No (`403`) |
| Browse/Search doctors | Yes | Yes | Yes |
| Create/Deactivate doctors | Yes | No (`403`) | No (`403`) |
| View doctor schedule | Full | Full | Redacted (no patient names) |
| Book appointment | Any patient | Any patient | Self only |
| Mark appointment completed/no-show | Yes | Own appointments | No (`403`) |
| Cancel appointment | Any | Own appointments | Own scheduled only |
| Generate invoice / change status | Yes | No (`403`) | No (`403`) |
| Record simulated payment | Yes | No (`403`) | Own pending invoice only |
| Dashboard overview | Clinic scope | Doctor scope | Patient scope |
| AI chat & MCP tools | Authenticated | Authenticated | Strict ownership |

## 3. Technical Interview Highlights

1. **Why `pwdlib[argon2]` + `PyJWT` instead of `passlib`/`python-jose`?** Modern, actively maintained libraries with full Python 3.14 compatibility and OWASP-recommended Argon2 hashing.
2. **How is race-condition double booking prevented?** Dual-layer defense: explicit slot conflict check in `appointment_service.py` *plus* a unique nullable column `active_slot_key` that raises `IntegrityError` under concurrent inserts and resets to `NULL` on cancellation.
3. **Why can't the LLM leak another patient's data or run SQL?** The LLM only classifies intent into validated JSON actions. Data access flows through the **MCP Python SDK v2 `MCPServer`** → Pydantic input schemas → JWT auth → service-layer ownership checks → SQLAlchemy ORM.
4. **Why require `confirm=True` for write tools?** Protects against misparsed natural-language prompts or prompt injection accidentally booking or cancelling appointments without explicit human approval.
5. **Why keep `features.py` free of `sklearn`?** Decouples runtime inference prep from training dependencies, keeping FastAPI startup fast and resilient even if `scikit-learn` DLLs aren't loaded on a host machine.
