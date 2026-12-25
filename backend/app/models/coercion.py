"""Type normalization helpers for untrusted AI JSON outputs."""

from typing import Any

NOT_SPECIFIED = "Not specified in the paper"


def coerce_str(value: Any, default: str = NOT_SPECIFIED) -> str:
    """Normalize arbitrary AI output (list, dict, number, None) into a clean string."""
    if value is None:
        return default
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned if cleaned else default
    if isinstance(value, list):
        parts = [str(item).strip() for item in value if item is not None and str(item).strip()]
        return "; ".join(parts) if parts else default
    if isinstance(value, dict):
        parts = [f"{k}: {v}" for k, v in value.items() if v is not None and str(v).strip()]
        return "; ".join(parts) if parts else default
    return str(value).strip() or default


def coerce_str_list(value: Any) -> list[str]:
    """Normalize arbitrary AI output into a list of non-empty strings."""
    if value is None:
        return []
    if isinstance(value, list):
        result: list[str] = []
        for item in value:
            if item is None:
                continue
            if isinstance(item, dict):
                s = "; ".join(f"{k}: {v}" for k, v in item.items() if v is not None)
            else:
                s = str(item).strip()
            if s and s.lower() not in {"none", "n/a", "null"}:
                result.append(s)
        return result
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned or cleaned.lower() in {"none", "n/a", "null", NOT_SPECIFIED.lower()}:
            return []
        if "\n" in cleaned:
            return [line.lstrip("-*• ").strip() for line in cleaned.splitlines() if line.strip()]
        return [cleaned]
    return [str(value).strip()]


def coerce_int_or_none(value: Any) -> int | None:
    """Normalize page number values such as 'p. 4', '4', 4.0, or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, float):
        iv = int(value)
        return iv if iv > 0 else None
    if isinstance(value, str):
        digits = "".join(ch for ch in value if ch.isdigit())
        if digits:
            iv = int(digits)
            return iv if iv > 0 else None
    return None
