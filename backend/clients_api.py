from fastapi import APIRouter, HTTPException, BackgroundTasks
from pathlib import Path
import json
from typing import Dict
import subprocess
import sys

router = APIRouter()

# =====================================================
# PATHS
# =====================================================

CLIENTS_FILE = Path(
    "/Users/suryeshpandey/Per4mence_guru/Ad-Manager/google_ads_api_project/scripts/clients_ads_accounts.json"
)

CURRENCY_FILE = Path(
    "/Users/suryeshpandey/Per4mence_guru/Ad-Manager/google_ads_api_project/scripts/client_currency_overrides.json"
)

BACKFILL_SCRIPT = Path(
    "/Users/suryeshpandey/Per4mence_guru/Ad-Manager/google_ads_api_project/scripts/backfill_single_client_6_months.py"
)

REMOVE_DB_SCRIPT = Path(
    "/Users/suryeshpandey/Per4mence_guru/Ad-Manager/google_ads_api_project/scripts/remove_client_from_db.py"
)

# =====================================================
# JSON HELPERS
# =====================================================

def read_json(path: Path, default):
    if not path.exists():
        return default
    with open(path, "r") as f:
        return json.load(f)


def write_json(path: Path, data):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    tmp.replace(path)

# =====================================================
# BACKGROUND TASKS
# =====================================================

def trigger_single_client_backfill(client_name: str, ads_account_id: str):
    """
    Fire-and-forget background backfill for a single newly added client.
    """
    print(
        f"🚀 Triggering 180-day backfill for client "
        f"{client_name} ({ads_account_id})",
        flush=True,
    )

    subprocess.Popen(
        [
            sys.executable,
            str(BACKFILL_SCRIPT),
            "--client-name",
            client_name,
            "--ads-account-id",
            ads_account_id,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def trigger_client_db_removal(ads_account_id: str):
    """
    Fire-and-forget DB cleanup for removed client.
    """
    print(
        f"🗑️ Triggering DB cleanup for client {ads_account_id}",
        flush=True,
    )

    subprocess.Popen(
        [
            sys.executable,
            str(REMOVE_DB_SCRIPT),
            "--ads-account-id",
            ads_account_id,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

# =====================================================
# GET CLIENTS
# =====================================================

@router.get("/clients")
def get_clients():
    clients = read_json(CLIENTS_FILE, [])
    currencies = read_json(CURRENCY_FILE, {})

    enriched = []
    for c in clients:
        enriched.append(
            {
                **c,
                "currency": currencies.get(c["ads_account_id"], "INR"),
                "status": "active",
            }
        )

    return enriched

# =====================================================
# ADD CLIENT (AUTO BACKFILL)
# =====================================================

@router.post("/clients/add")
def add_client(payload: Dict, background_tasks: BackgroundTasks):
    name = payload["client_name"]
    cid = payload["ads_account_id"]
    currency = payload.get("currency", "INR")

    clients = read_json(CLIENTS_FILE, [])
    currencies = read_json(CURRENCY_FILE, {})

    if any(c["ads_account_id"] == cid for c in clients):
        raise HTTPException(status_code=400, detail="Client already exists")

    # Add client
    clients.append(
        {
            "client_name": name,
            "ads_account_id": cid,
        }
    )
    write_json(CLIENTS_FILE, clients)

    # Currency override
    if currency != "INR":
        currencies[cid] = currency
        write_json(CURRENCY_FILE, currencies)

    # 🔥 Trigger 6-month backfill
    background_tasks.add_task(
        trigger_single_client_backfill,
        name,
        cid,
    )

    return {
        "ok": True,
        "backfill_started": True,
    }

# =====================================================
# REMOVE CLIENT (AUTO DB CLEANUP)
# =====================================================

@router.delete("/clients/{ads_account_id}")
def remove_client(
    ads_account_id: str,
    background_tasks: BackgroundTasks,
):
    clients = read_json(CLIENTS_FILE, [])
    currencies = read_json(CURRENCY_FILE, {})

    if not any(c["ads_account_id"] == ads_account_id for c in clients):
        raise HTTPException(status_code=404, detail="Client not found")

    clients = [
        c for c in clients if c["ads_account_id"] != ads_account_id
    ]
    currencies.pop(ads_account_id, None)

    write_json(CLIENTS_FILE, clients)
    write_json(CURRENCY_FILE, currencies)

    # 🔥 Trigger DB cleanup
    background_tasks.add_task(
        trigger_client_db_removal,
        ads_account_id,
    )

    return {
        "ok": True,
        "db_cleanup_started": True,
    }
