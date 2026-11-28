from datetime import datetime
import threading
from typing import Dict, List, Optional
import uuid

from .models import MockCalendarEvent, MockEmail
from .seed_data import get_seed_emails, get_seed_events

DEFAULT_USER_EMAIL = "user@workspace.local"


def _parse_iso(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp string into a naive/aware datetime."""
    return datetime.fromisoformat(ts)


class MockSandboxService:
    """Thread-safe in-memory mock email and calendar service."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._emails: List[MockEmail] = []
        self._events: List[MockCalendarEvent] = []
        self.reset_state()

    def get_emails(self, folder: str = "inbox") -> List[MockEmail]:
        """Return emails in the specified folder, sorted newest first."""
        with self._lock:
            filtered = [e.model_copy() for e in self._emails if e.folder == folder]
        filtered.sort(key=lambda e: _parse_iso(e.timestamp), reverse=True)
        return filtered

    def get_unread_emails(self) -> List[MockEmail]:
        """Return unread emails in the inbox, sorted newest first."""
        with self._lock:
            unread = [
                e.model_copy()
                for e in self._emails
                if e.folder == "inbox" and not e.is_read
            ]
        unread.sort(key=lambda e: _parse_iso(e.timestamp), reverse=True)
        return unread

    def get_email_by_id(self, email_id: str) -> Optional[MockEmail]:
        """Return a single email by ID, or None if not found."""
        with self._lock:
            for email in self._emails:
                if email.id == email_id:
                    return email.model_copy()
        return None

    def mark_as_read(self, email_id: str) -> bool:
        """Mark an email as read. Return True if found, False otherwise."""
        with self._lock:
            for email in self._emails:
                if email.id == email_id:
                    email.is_read = True
                    return True
        return False

    def mark_as_unread(self, email_id: str) -> bool:
        """Mark an email as unread. Return True if found, False otherwise."""
        with self._lock:
            for email in self._emails:
                if email.id == email_id:
                    email.is_read = False
                    return True
        return False

    def create_incoming_email(
        self,
        sender: str,
        subject: str,
        body: str,
        recipient: str = DEFAULT_USER_EMAIL,
        thread_id: Optional[str] = None,
    ) -> MockEmail:
        """Simulate receiving a new incoming email in the inbox."""
        email = MockEmail(
            id=f"email_{uuid.uuid4().hex[:8]}",
            sender=sender,
            recipient=recipient,
            subject=subject,
            body=body,
            timestamp=datetime.now().isoformat(),
            is_read=False,
            thread_id=thread_id,
            folder="inbox",
        )
        with self._lock:
            self._emails.append(email)
            return email.model_copy()

    def create_draft(
        self,
        to: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
    ) -> MockEmail:
        """Create and store an email draft in the drafts folder."""
        draft = MockEmail(
            id=f"email_{uuid.uuid4().hex[:8]}",
            sender=DEFAULT_USER_EMAIL,
            recipient=to,
            subject=subject,
            body=body,
            timestamp=datetime.now().isoformat(),
            is_read=True,
            thread_id=thread_id,
            folder="drafts",
        )
        with self._lock:
            self._emails.append(draft)
            return draft.model_copy()

    def send_draft(self, draft_id: str) -> Optional[MockEmail]:
        """Move an existing draft to the sent folder and update its timestamp."""
        with self._lock:
            for email in self._emails:
                if email.id == draft_id and email.folder == "drafts":
                    email.folder = "sent"
                    email.is_read = True
                    email.timestamp = datetime.now().isoformat()
                    return email.model_copy()
        return None

    def update_draft(
        self,
        draft_id: str,
        body: Optional[str] = None,
        subject: Optional[str] = None,
        to: Optional[str] = None,
    ) -> Optional[MockEmail]:
        """Update fields of an existing draft without dispatching it."""
        with self._lock:
            for email in self._emails:
                if email.id == draft_id and email.folder == "drafts":
                    if body is not None:
                        email.body = body
                    if subject is not None:
                        email.subject = subject
                    if to is not None:
                        email.recipient = to
                    email.timestamp = datetime.now().isoformat()
                    return email.model_copy()
        return None

    def move_to_trash(self, email_id: str) -> bool:
        """Move an email to the trash folder. Return True if found, False otherwise."""
        with self._lock:
            for email in self._emails:
                if email.id == email_id:
                    email.folder = "trash"
                    return True
        return False

    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
    ) -> MockEmail:
        """Send an email directly and store it in the sent folder."""
        email = MockEmail(
            id=f"email_{uuid.uuid4().hex[:8]}",
            sender=DEFAULT_USER_EMAIL,
            recipient=to,
            subject=subject,
            body=body,
            timestamp=datetime.now().isoformat(),
            is_read=True,
            thread_id=thread_id,
            folder="sent",
        )
        with self._lock:
            self._emails.append(email)
            return email.model_copy()

    def list_events(self) -> List[MockCalendarEvent]:
        """Return all calendar events sorted chronologically by start_time."""
        with self._lock:
            events = [ev.model_copy() for ev in self._events]
        events.sort(key=lambda ev: _parse_iso(ev.start_time))
        return events

    def check_availability(self, start_time: str, end_time: str) -> Dict[str, object]:
        """Check whether a time window overlaps any existing calendar events."""
        req_start = _parse_iso(start_time)
        req_end = _parse_iso(end_time)
        if req_end <= req_start:
            raise ValueError("end_time must be after start_time")

        with self._lock:
            conflicts = [
                ev.model_copy()
                for ev in self._events
                if ev.status != "cancelled"
                and req_start < _parse_iso(ev.end_time)
                and req_end > _parse_iso(ev.start_time)
            ]

        conflicts.sort(key=lambda ev: _parse_iso(ev.start_time))
        return {
            "available": len(conflicts) == 0,
            "conflicts": [ev.model_dump() for ev in conflicts],
        }

    def create_event(
        self,
        title: str,
        start_time: str,
        end_time: str,
        attendees: List[str],
        description: str = "",
    ) -> Dict[str, object]:
        """Create a new confirmed calendar event."""
        parsed_start = _parse_iso(start_time)
        parsed_end = _parse_iso(end_time)
        if parsed_end <= parsed_start:
            raise ValueError("end_time must be after start_time")

        event = MockCalendarEvent(
            id=f"evt_{uuid.uuid4().hex[:8]}",
            title=title,
            start_time=start_time,
            end_time=end_time,
            attendees=list(attendees),
            description=description,
            status="confirmed",
        )
        with self._lock:
            self._events.append(event)
            return {"status": "created", "event": event.model_dump()}

    def delete_event(self, event_id: str) -> bool:
        """Delete a calendar event by ID. Return True if removed, False otherwise."""
        with self._lock:
            for idx, ev in enumerate(self._events):
                if ev.id == event_id:
                    del self._events[idx]
                    return True
        return False

    def reset_state(self) -> None:
        """Reload fresh email and calendar fixtures from seed_data."""
        with self._lock:
            self._emails = get_seed_emails()
            self._events = get_seed_events()


sandbox_service = MockSandboxService()
