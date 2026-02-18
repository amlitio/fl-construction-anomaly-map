from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re

ALGO_VERSION = "mvp-0.1.0"

POBOX_RE = re.compile(r"\b(p\s*o\s*box|po\s*box|p\.o\.\s*box)\b", re.I)

@dataclass
class Reason:
    points: int
    code: str
    detail: str

def _hash_inputs(obj: dict) -> str:
    s = json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(s).hexdigest()

def score_license_row(row: dict) -> tuple[int, dict[str,int], list[Reason], dict]:
    # A) License health
    A = 0
    reasons: list[Reason] = []
    status = (row.get("status") or "").strip().upper()
    expires_on = row.get("expires_on")
    discipline_flag = bool(row.get("discipline_flag"))

    inactive_statuses = {"INACTIVE","EXPIRED","DELINQUENT","NULL","VOID","SUSPENDED","REVOKED"}
    if status in inactive_statuses:
        A += 20
        reasons.append(Reason(20, "LICENSE_STATUS_RISK", f"Status: {status or 'UNKNOWN'}"))
    elif not status:
        A += 10
        reasons.append(Reason(10, "LICENSE_STATUS_UNKNOWN", "Status is missing/unknown"))

    if expires_on:
        days = (expires_on - datetime.now(timezone.utc).date()).days
        if 0 <= days <= 30:
            A += 10
            reasons.append(Reason(10, "LICENSE_EXPIRING_SOON", f"Expires in {days} days"))
        elif 31 <= days <= 60:
            A += 5
            reasons.append(Reason(5, "LICENSE_EXPIRING_60D", f"Expires in {days} days"))

    if discipline_flag:
        A += 10
        reasons.append(Reason(10, "LICENSE_DISCIPLINE_FLAG", "Discipline flag present"))

    A = min(30, A)

    # Other components are computed via queries outside this function
    components = {"license_health": A, "address_cluster": 0, "network_concentration": 0, "permit_outliers": 0}
    inputs = {"license_id": str(row.get("license_id")), "status": status, "expires_on": expires_on, "discipline_flag": discipline_flag}
    return A, components, reasons, inputs

def score_address_cluster(std_address: str | None, entity_count: int, license_count: int) -> tuple[int, list[Reason], dict]:
    B = 0
    reasons: list[Reason] = []

    def points_entities(n: int) -> int:
        if 25 <= n: return 20
        if 10 <= n <= 24: return 12
        if 5 <= n <= 9: return 5
        return 0

    def points_licenses(n: int) -> int:
        if 15 <= n: return 15
        if 6 <= n <= 14: return 10
        if 3 <= n <= 5: return 5
        return 0

    pe = points_entities(entity_count)
    pl = points_licenses(license_count)
    base = max(pe, pl)
    if base:
        B += base
        if pe >= pl:
            reasons.append(Reason(base, "ADDRESS_ENTITY_CLUSTER", f"{entity_count} entities at address"))
        else:
            reasons.append(Reason(base, "ADDRESS_LICENSE_CLUSTER", f"{license_count} licenses at address"))

    if std_address and POBOX_RE.search(std_address):
        B += 5
        reasons.append(Reason(5, "ADDRESS_POBOX_HEURISTIC", "Address resembles PO Box / virtual office"))

    B = min(25, B)
    inputs = {"std_address": std_address, "entity_count": entity_count, "license_count": license_count}
    return B, reasons, inputs

def score_network(ra_entity_count: int, top_officer_entity_count: int, shared_officer_count: int) -> tuple[int, list[Reason], dict]:
    C = 0
    reasons: list[Reason] = []

    # Registered agent spread
    if 100 <= ra_entity_count:
        C += 15; reasons.append(Reason(15, "RA_HIGH_SPREAD", f"Registered agent on {ra_entity_count} entities"))
    elif 25 <= ra_entity_count <= 99:
        C += 10; reasons.append(Reason(10, "RA_MED_SPREAD", f"Registered agent on {ra_entity_count} entities"))
    elif 10 <= ra_entity_count <= 24:
        C += 5; reasons.append(Reason(5, "RA_LOW_SPREAD", f"Registered agent on {ra_entity_count} entities"))

    # Officer spread
    if 25 <= top_officer_entity_count:
        C += 10; reasons.append(Reason(10, "OFFICER_HIGH_SPREAD", f"Officer appears on {top_officer_entity_count} entities"))
    elif 10 <= top_officer_entity_count <= 24:
        C += 7; reasons.append(Reason(7, "OFFICER_MED_SPREAD", f"Officer appears on {top_officer_entity_count} entities"))
    elif 5 <= top_officer_entity_count <= 9:
        C += 3; reasons.append(Reason(3, "OFFICER_LOW_SPREAD", f"Officer appears on {top_officer_entity_count} entities"))

    if shared_officer_count >= 3:
        C += 3; reasons.append(Reason(3, "MULTI_SHARED_OFFICERS", f"{shared_officer_count} officers appear on 3+ entities"))

    C = min(20, C)
    inputs = {"ra_entity_count": ra_entity_count, "top_officer_entity_count": top_officer_entity_count, "shared_officer_count": shared_officer_count}
    return C, reasons, inputs

def score_permit_outliers(count_90d: int, peer_median_count: float, peer_p95_count: float,
                          value_90d: float, peer_median_value: float, peer_p95_value: float) -> tuple[int, list[Reason], dict]:
    D = 0
    reasons: list[Reason] = []

    if count_90d >= peer_p95_count and peer_p95_count > 0:
        D += 15
        reasons.append(Reason(15, "PERMIT_COUNT_P95", f"90d count {count_90d} ≥ peer P95 {peer_p95_count:.0f}"))
    elif peer_median_count > 0 and count_90d >= 2*peer_median_count and count_90d >= 5:
        D += 10
        reasons.append(Reason(10, "PERMIT_COUNT_2X_MEDIAN", f"90d count {count_90d} ≥ 2× median {peer_median_count:.1f}"))

    if value_90d >= peer_p95_value and peer_p95_value > 0:
        D += 10
        reasons.append(Reason(10, "PERMIT_VALUE_P95", f"90d value ${value_90d:,.0f} ≥ peer P95 ${peer_p95_value:,.0f}"))
    elif peer_median_value > 0 and value_90d >= 2*peer_median_value and value_90d >= 250000:
        D += 6
        reasons.append(Reason(6, "PERMIT_VALUE_2X_MEDIAN", f"90d value ${value_90d:,.0f} ≥ 2× median ${peer_median_value:,.0f}"))

    D = min(25, D)
    inputs = {
        "count_90d": count_90d, "peer_median_count": peer_median_count, "peer_p95_count": peer_p95_count,
        "value_90d": value_90d, "peer_median_value": peer_median_value, "peer_p95_value": peer_p95_value
    }
    return D, reasons, inputs

def assemble_score(subject_type: str, subject_id: str, components: dict[str,int], reasons: list[Reason], inputs: dict) -> dict:
    total = min(100, sum(components.values()))
    return {
        "subject_type": subject_type,
        "subject_id": subject_id,
        "score_total": int(total),
        "components": {k:int(v) for k,v in components.items()},
        "reasons": [r.__dict__ for r in reasons],
        "algo_version": ALGO_VERSION,
        "as_of": datetime.now(timezone.utc).isoformat(),
        "inputs_hash": _hash_inputs(inputs),
        "inputs": inputs,
    }
