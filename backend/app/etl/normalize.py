from app.utils.text import norm_name

def normalize_address(raw: str | None) -> str:
    # MVP: trim + collapse spaces; keep for USPS-standardization later
    if not raw:
        return ""
    return " ".join(raw.strip().split())
