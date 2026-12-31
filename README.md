# EHSAAS Research Autopilot — Worker Integration

This repository is the integration layer for the existing EHSAAS Research Autopilot project. It does **not** replace the original team repository, Google Drive datasets, trained models, or Lovable project.

## Components

- `supabase/functions/worker-api`: Edge Function for one-time Colab pairing and authenticated worker heartbeat.
- `colab/ehsaas_colab_worker.py`: Colab-side worker client.
- `supabase/config.toml`: disables gateway JWT verification for this function because it authenticates its own one-time pairing code / worker token. Keep the function's custom authentication intact.
- `docs/IMPLEMENTATION_STATUS.md`: implementation status and remaining checks.

## Current status

**Foundation only — not yet an autonomous training system.** Pairing and heartbeat endpoints are implemented against the known `worker_connections` fields. Job claiming, progress, completion, failure reporting, and training execution are intentionally not enabled until the live `jobs` schema and existing RPC contracts are inspected.

## Deploy

Deploy only after reviewing the code against the live Supabase schema. Supabase CLI steps:

```bash
supabase login
supabase link --project-ref YOUR_EXISTING_PROJECT_REF
supabase functions deploy worker-api
```

Supabase provides the function's project URL and server-side key as environment variables. Do not paste a service-role/secret key into Colab, GitHub, or frontend code. See [Supabase function secrets](https://supabase.com/docs/guides/functions/secrets) and [deployment guide](https://supabase.com/docs/guides/functions/deploy).

## Pairing flow

1. Sign in to the existing EHSAAS Lovable app.
2. Use its **Prepare Colab pairing** action. The pairing code expires after 10 minutes.
3. In Colab, run the worker script. Enter the deployed function URL ending in `/functions/v1/worker-api`, the Supabase publishable/anon key (not a secret/service-role key), the worker ID, and the one-time pairing code.
4. The API exchanges the one-time code for a worker token. The token stays in the active Colab process.
5. The worker sends a heartbeat every 60 seconds.

Do not commit real tokens, keys, pairing codes, datasets, model files, or private reports.

## Safety

- Never expose the Supabase service-role/secret key to Colab, frontend code, or GitHub.
- The worker endpoint disables gateway JWT verification and performs its own credential checks. Do not remove those checks.
- Do not run downloaded third-party scripts automatically.
- Preserve original models and datasets. Candidate models must be evaluated separately before promotion.
- Behaviour predictions are not proof of an animal's emotional state or a veterinary diagnosis.
