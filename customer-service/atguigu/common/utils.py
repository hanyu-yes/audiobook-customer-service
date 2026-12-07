import uuid
from datetime import UTC, datetime


def get_uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def get_utcnow() -> datetime:
    # MySQL DATETIME 不保存时区，统一使用无时区的 UTC 时间，避免 Python 端比较报错
    return datetime.now(UTC).replace(tzinfo=None)
