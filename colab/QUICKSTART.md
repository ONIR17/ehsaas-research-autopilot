# Start EHSAAS Drive Autopilot in Colab

## 1. Mount Drive

Run this in a fresh Google Colab notebook:

\`\`\`python
from google.colab import drive
drive.mount('/content/drive')
\`\`\`

## 2. Download the worker script from this repository

\`\`\`python
!curl -L "https://raw.githubusercontent.com/ONIR17/ehsaas-research-autopilot/main/colab/ehsaas_drive_autopilot.py" -o /content/ehsaas_drive_autopilot.py
\`\`\`

## 3. Point it at the existing project folder

\`\`\`python
import os
os.environ["EHSAAS_ROOT"] = "/content/drive/MyDrive/PET MOOD TRACKER"
\`\`\`

If your Drive folder has a different name or location, change only that path.

## 4. Start the worker

\`\`\`python
%run /content/ehsaas_drive_autopilot.py
\`\`\`

Keep this cell running. It polls the Drive inbox every 15 seconds. Colab is not a permanent always-on server; the runtime must remain active and may disconnect.

## 5. Queue tasks from another cell

While the worker cell is running, use a second cell:

\`\`\`python
import json, time
from pathlib import Path

root = Path("/content/drive/MyDrive/PET MOOD TRACKER")
inbox = root / "automation/queue/inbox"
inbox.mkdir(parents=True, exist_ok=True)

def queue_ehsaas(task):
    allowed = {"inspect_project", "audit_dog", "audit_cat"}
    if task not in allowed:
        raise ValueError(f"Allowed: {sorted(allowed)}")
    job_id = f"{task}_{int(time.time())}"
    payload = {"id": job_id, "task": task}
    (inbox / f"{job_id}.json").write_text(json.dumps(payload, indent=2))
    print("Queued:", job_id)

queue_ehsaas("inspect_project")
# queue_ehsaas("audit_dog")
# queue_ehsaas("audit_cat")
\`\`\`

## 6. Where results go

- Queue: \`automation/queue/{inbox,running,done,failed}\`
- Logs: \`automation/logs/drive_autopilot/worker.log\`
- Reports: \`reports/autopilot/\`

## Current safe scope

This first Drive-native version can automatically inventory the project and audit dog/cat files. It uses chunked CSV reading for the dog audit. It does not train models, download datasets, overwrite models, or connect the Lovable dashboard. Those are separate phases requiring validation and recovery checks. Original data and model files are read-only to this worker.
