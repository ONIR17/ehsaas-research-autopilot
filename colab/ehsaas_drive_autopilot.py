"""EHSAAS Drive-native autopilot for Google Colab.

No Supabase account or paid API required. Reads JSON jobs from automation/queue/inbox,
runs allowlisted inspection/audit tasks, and writes reports/logs to the Drive project.
This version is deliberately read-only with respect to datasets and trained models.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

POLL_SECONDS = 15
ROOT = Path(os.environ.get("EHSAAS_ROOT", "/content/drive/MyDrive/PET MOOD TRACKER"))
QUEUE = ROOT / "automation" / "queue"
INBOX, RUNNING, DONE, FAILED = (QUEUE / x for x in ("inbox", "running", "done", "failed"))
LOG_DIR = ROOT / "automation" / "logs" / "drive_autopilot"
REPORT_DIR = ROOT / "reports" / "autopilot"
STOP = False

def now():
    return datetime.now(timezone.utc).isoformat()

def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    tmp.replace(path)

def log(message):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    line = f"[{now()}] {message}"
    print(line, flush=True)
    with (LOG_DIR / "worker.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")

def initialise():
    if not ROOT.exists():
        raise FileNotFoundError(
            f"EHSAAS Drive folder not found: {ROOT}\n"
            "Mount Google Drive and set EHSAAS_ROOT to your PET MOOD TRACKER folder."
        )
    for p in (INBOX, RUNNING, DONE, FAILED, LOG_DIR, REPORT_DIR):
        p.mkdir(parents=True, exist_ok=True)
    log(f"Initialised. Project root: {ROOT}")

def project_inventory():
    ignored = {".git", "__pycache__", ".ipynb_checkpoints"}
    folders, files = [], []
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ignored]
        rel = Path(base).relative_to(ROOT)
        for d in dirs:
            folders.append(str(rel / d))
        for name in names:
            p = Path(base) / name
            try:
                files.append({"path": str(p.relative_to(ROOT)), "size_bytes": p.stat().st_size})
            except OSError:
                pass
    report = {
        "project": "EHSAAS", "root": str(ROOT), "generated_at": now(),
        "folder_count": len(folders), "file_count": len(files),
        "folders": sorted(set(folders)), "files": files,
        "safety": "Inventory only; no dataset or model files modified."
    }
    write_json(REPORT_DIR / "project_inventory_autopilot.json", report)
    return report

def audit_dog():
    import pandas as pd
    candidates = [
        ROOT / "processed/dog/dog_model2_train.csv",
        ROOT / "DOG DATA/processed/dog/dog_model2_train.csv",
    ]
    csv_path = next((p for p in candidates if p.exists()), None)
    if csv_path is None:
        matches = list(ROOT.glob("**/dog_model2_train.csv"))
        csv_path = matches[0] if matches else None
    if csv_path is None:
        raise FileNotFoundError("Could not locate dog_model2_train.csv under the EHSAAS Drive folder.")
    # Chunked scan: avoids loading a multi-GB CSV into RAM.
    rows, labels, columns, missing = 0, {}, None, {}
    for chunk in pd.read_csv(csv_path, chunksize=200_000):
        rows += len(chunk)
        columns = list(chunk.columns)
        for col, count in chunk.isna().sum().items():
            missing[col] = missing.get(col, 0) + int(count)
        if "Label" in chunk:
            counts = chunk["Label"].value_counts(dropna=False)
            for label, count in counts.items():
                key = str(label)
                labels[key] = labels.get(key, 0) + int(count)
    report = {
        "project": "EHSAAS", "species": "dog", "generated_at": now(),
        "file": str(csv_path.relative_to(ROOT)), "rows": rows, "columns": columns,
        "label_counts": dict(sorted(labels.items())),
        "missing_values": missing,
        "safety": "Read-only chunked audit. No training or model replacement performed."
    }
    write_json(REPORT_DIR / "dog_dataset_audit_autopilot.json", report)
    return report

def audit_cat():
    paths = [
        ROOT / "CAT DATA/23605842/anno_data.RDATA",
        ROOT / "CAT DATA/23605842/accel_data.RDATA",
        ROOT / "models/cat_random_forest.rds",
        ROOT / "models/cat_random_forest_weighted.rds",
        ROOT / "backend/src/ehsaas_predictor.py",
    ]
    checks = [{"path": str(p.relative_to(ROOT)), "exists": p.exists(),
               "size_bytes": p.stat().st_size if p.exists() else None} for p in paths]
    rscript = shutil.which("Rscript")
    report = {
        "project": "EHSAAS", "species": "cat", "generated_at": now(),
        "files": checks, "rscript_available": bool(rscript),
        "rscript_path": rscript,
        "safety": "File and runtime audit only. Original RDS/RDATA files untouched."
    }
    write_json(REPORT_DIR / "cat_integration_audit_autopilot.json", report)
    return report

TASKS = {
    "inspect_project": project_inventory,
    "audit_dog": audit_dog,
    "audit_cat": audit_cat,
}

def process_job(job_file: Path):
    job = json.loads(job_file.read_text(encoding="utf-8"))
    task = job.get("task")
    job_id = str(job.get("id") or job_file.stem)
    if task not in TASKS:
        raise ValueError(f"Unsupported task '{task}'. Allowed: {', '.join(TASKS)}")
    log(f"Starting {job_id}: {task}")
    result = TASKS[task]()
    write_json(REPORT_DIR / f"job_{job_id}.json", {
        "job_id": job_id, "task": task, "status": "completed",
        "started_or_completed_at": now(), "result": result
    })
    log(f"Completed {job_id}: {task}")

def process_pending():
    jobs = sorted(INBOX.glob("*.json"))
    for source in jobs:
        target = RUNNING / source.name
        try:
            source.replace(target)
            process_job(target)
            target.replace(DONE / target.name)
        except Exception as exc:
            log(f"FAILED {source.name}: {exc}")
            try:
                write_json(REPORT_DIR / f"failure_{source.stem}.json", {
                    "job_file": source.name, "status": "failed",
                    "error": str(exc), "traceback": traceback.format_exc(),
                    "generated_at": now()
                })
                if target.exists():
                    target.replace(FAILED / target.name)
            except Exception as move_exc:
                log(f"Could not move failed job: {move_exc}")

def request_stop(*_):
    global STOP
    STOP = True
    log("Stop requested; finishing current task.")

def run_forever():
    initialise()
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    log(f"Polling inbox every {POLL_SECONDS}s. Allowed tasks: {', '.join(TASKS)}")
    while not STOP:
        process_pending()
        time.sleep(POLL_SECONDS)
    log("Worker stopped cleanly.")

def add_job(task: str, job_id: str | None = None):
    if task not in TASKS:
        raise ValueError(f"Allowed tasks: {', '.join(TASKS)}")
    job_id = job_id or f"{task}_{int(time.time())}"
    write_json(INBOX / f"{job_id}.json", {"id": job_id, "task": task, "created_at": now()})
    print(f"Queued {job_id} -> {INBOX}")

if __name__ == "__main__":
    initialise()
    run_forever()
