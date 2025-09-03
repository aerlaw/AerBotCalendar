# -*- coding: utf-8 -*-

from dataclasses import dataclass
from datetime import datetime, timezone

@dataclass(slots=True)
class EventRecord:
    uid: str
    summary: str
    description: str | None
    location: str | None
    start: datetime  # UTC
    end: datetime    # UTC

    def fingerprint(self) -> str:
        # Fingerprint to detect changes
        parts = [
            self.summary or "",
            self.description or "",
            self.location or "",
            self.start.isoformat(),
            self.end.isoformat(),
        ]
        return "|".join(parts)

    def ensure_future(self, min_delta_seconds: int = 60):
        """Décale start/end si elles sont dans le passé pour éviter les erreurs Discord."""
        now = datetime.now(timezone.utc)
        if self.end < now:
            delta = now - self.end
            self.start += delta
            self.end += delta
        elif self.start < now:
            # Start passé mais end futur
            duration = self.end - self.start
            self.start = now
            self.end = self.start + duration
