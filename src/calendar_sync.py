# -*- coding: utf-8 -*-

from __future__ import annotations
import logging
from datetime import datetime, timedelta
from typing import List

import pytz
import requests
from icalendar import Calendar

from .models import EventRecord

log = logging.getLogger(__name__)

def fetch_ics(url: str) -> Calendar:
    log.info("Téléchargement ICS depuis %s", url)
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    r.encoding = 'utf-8'
    return Calendar.from_ical(r.text)

def make_aware(dt: datetime, tz: pytz.timezone) -> datetime:
    if dt.tzinfo is None:
        return tz.localize(dt)
    return dt

def parse_events(cal: Calendar, assumed_tz: str, window_days: int = 60) -> List[EventRecord]:
    tz = pytz.timezone(assumed_tz)
    now = datetime.utcnow().replace(tzinfo=pytz.utc)
    start_window = now - timedelta(days=7)
    end_window = now + timedelta(days=window_days)

    out: List[EventRecord] = []

    for comp in cal.walk('vevent'):
        uid = str(comp.get('uid') or "")
        summary = str(comp.get('summary') or "Sans titre")
        description = str(comp.get('description') or "") or None
        location = str(comp.get('location') or "") or None

        dtstart = comp.decoded('dtstart')
        dtend = comp.decoded('dtend')

        # Normalise les dates sans heure
        if hasattr(dtstart, 'year') and not hasattr(dtstart, 'hour'):
            dtstart = datetime(dtstart.year, dtstart.month, dtstart.day)
        if hasattr(dtend, 'year') and not hasattr(dtend, 'hour'):
            dtend = datetime(dtend.year, dtend.month, dtend.day)

        dtstart_aware = make_aware(dtstart, tz).astimezone(pytz.utc)
        dtend_aware = make_aware(dtend, tz).astimezone(pytz.utc)

        # Ignore les événements hors fenêtre
        if dtend_aware < start_window or dtstart_aware > end_window:
            continue

        out.append(EventRecord(
            uid=uid,
            summary=summary,
            description=description,
            location=location,
            start=dtstart_aware,
            end=dtend_aware,
        ))

    log.info("%d événements parsés depuis l'ICS", len(out))
    return out