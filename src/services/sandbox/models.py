from typing import List, Literal, Optional

from pydantic import BaseModel


class MockEmail(BaseModel):
    """Represents an in-memory mock email message."""

    id: str
    sender: str
    recipient: str
    subject: str
    body: str
    timestamp: str
    is_read: bool = False
    thread_id: Optional[str] = None
    folder: Literal["inbox", "drafts", "sent", "trash"] = "inbox"


class MockCalendarEvent(BaseModel):
    """Represents an in-memory mock calendar event."""

    id: str
    title: str
    start_time: str
    end_time: str
    attendees: List[str]
    description: Optional[str] = ""
    status: str = "confirmed"
