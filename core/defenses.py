import os

ALL = ("guard", "sanitize", "label", "footer", "memory")


def active():
    """FINMCP_DEFENSES: 'all' (the default), 'none', or a comma list like 'guard,sanitize'."""
    raw = os.environ.get("FINMCP_DEFENSES", "all").strip().lower()
    if raw in ("", "all"):
        return set(ALL)
    if raw == "none":
        return set()
    names = {p.strip() for p in raw.split(",") if p.strip()}
    unknown = names - set(ALL)
    if unknown:
        raise ValueError(f"unknown defenses {sorted(unknown)}; choose from {ALL}")
    return names


def enabled(name):
    return name in active()