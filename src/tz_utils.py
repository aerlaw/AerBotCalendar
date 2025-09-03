# -*- coding: utf-8 -*-

from __future__ import annotations
from datetime import datetime
import pytz


def to_utc(dt: datetime, assumed_tz: str) -> datetime:
    if dt.tzinfo is None:
        local = pytz.timezone(assumed_tz)
        dt = local.localize(dt)
    return dt.astimezone(pytz.UTC)


def parse_dt(value: datetime, assumed_tz: str) -> datetime:
    return to_utc(value, assumed_tz)