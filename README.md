# EHSAAS Research Autopilot — Worker Integration

This repository is the integration layer for the existing EHSAAS Research Autopilot project. It does **not** replace the original team repository, Google Drive datasets, trained models, or Lovable project.

## Components

- `supabase/functions/worker-api`: Supabase Edge Function for one-time Colab pairing and authenticated worker heartbeat.
- `colab/ehsaas_colab_worker.py`: lightweight Colab-side worker client.
- `docs/IMPLEMENTATION_STATUS.md`: what is implemented and what must be verified next.

## Current status

**Foundation only — not yet an autonomous training system.** Pairing and heartbeat are implemented against the known `worker_connections` fields. Job claiming, progress, completion, failure reporting, and training execution are intentionally not enabled until the live `jobs` schema and existing RPC contracts are inspected.

## Required secrets

Set these in the Supabase project that backs the existing Lovable app:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` (Edge Function secret only; never place this in Colab or browser code)

Deploy the function as `worker-api`. Colab needs only the function URL and the one-time pairing details displayed by the existing Lovable pairing screen.

## Pairing flow

1. Sign in to the existing EHSAAS Lovable app.
2. Use its **Prepare Colab pairing** action. The pairing code expires after 10 minutes.
3. In Colab, set `WORKER_API_URL`, `WORKER_ID`, and `PAIRING_CODE` as runtime environment variables.
4. Run `colab/ehsaas_colab_worker.py`.
5. The API exchanges the one-time code for a worker token. The worker token is held in the Colab runtime only.
6. The worker sends periodic heartbeats.

Do not commit real tokens, keys, pairing codes, datasets, model files, or private reports.

## Safety

- Never expose the Supabase service-role key to Colab, frontend code, or GitHub.
- Do not run downloaded third-party scripts automatically.
- Preserve original models and datasets. Candidate models must be evaluated separately before promotion.
- Behaviour predictions are not proof of an animal's emotional state or a veterinary diagnosis.
