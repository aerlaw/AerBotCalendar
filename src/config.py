# -*- coding: utf-8 -*-

from dataclasses import dataclass
from dotenv import load_dotenv
import os


@dataclass(frozen=True)
class Config:
    token: str
    guild_id: int
    ics_url: str
    timezone: str
    sync_interval_minutes: int
    data_dir: str
    announce_channel_id: int | None


def load_config() -> Config:
    load_dotenv()

    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN manquant dans .env")


    guild_id = int(os.getenv("GUILD_ID", "0"))
    if not guild_id:
        raise RuntimeError("GUILD_ID manquant dans .env")


    ics_url = os.getenv("ICS_URL")
    if not ics_url:
        raise RuntimeError("ICS_URL manquant dans .env")


    timezone = os.getenv("TIMEZONE", "Europe/Paris")
    sync_interval_minutes = int(os.getenv("SYNC_INTERVAL_MINUTES", "60"))
    data_dir = os.getenv("DATA_DIR", "./data")
    os.makedirs(data_dir, exist_ok=True)


    announce_raw = os.getenv("ANNOUNCE_CHANNEL_ID")
    announce_channel_id = int(announce_raw) if announce_raw and announce_raw.isdigit() else None


    return Config(
        token=token,
        guild_id=guild_id,
        ics_url=ics_url,
        timezone=timezone,
        sync_interval_minutes=sync_interval_minutes,
        data_dir=data_dir,
        announce_channel_id=announce_channel_id,
    )