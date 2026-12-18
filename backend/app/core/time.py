from datetime import datetime, timezone


def utc_now() -> datetime:
    """Timezone-aware current time. All timestamps in the system are UTC."""
    return datetime.now(timezone.utc)
