from enum import StrEnum


class ConversationMode(StrEnum):
    AI = "AI"
    QUEUED = "QUEUED"
    HUMAN = "HUMAN"
    CLOSED = "CLOSED"


class MessageRole(StrEnum):
    USER = "USER"
    AI = "AI"
    HUMAN = "HUMAN"


class TurnStatus(StrEnum):
    COLLECTING = "COLLECTING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    SUPERSEDED = "SUPERSEDED"
    FAILED = "FAILED"


class HandoffStatus(StrEnum):
    WAITING = "WAITING"
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"
