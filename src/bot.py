# bot.py
import discord
from discord.ext import commands, tasks
from discord import app_commands
from datetime import datetime, timezone, date, time
import pytz
import json
from pathlib import Path
import requests
from icalendar import Calendar
from dateutil.rrule import rrulestr
from dotenv import load_dotenv
import os

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID"))
ANNOUNCE_CHANNEL_ID = int(os.getenv("ANNOUNCE_CHANNEL_ID"))
URL_ICS = os.getenv("ICS_URL")
STATE_FILE = Path(os.getenv("STATE_FILE", "state.json"))
TIMEZONE = os.getenv("TIMEZONE", "Europe/Paris")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# --- Storage ---
def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"mapping": {}}

def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

# --- ICS functions ---
def fetch_ics(url):
    resp = requests.get(url)
    resp.raise_for_status()
    return Calendar.from_ical(resp.text)

def ensure_datetime(dt, tz):
    """Convertit date -> datetime et applique le timezone si nécessaire."""
    if isinstance(dt, datetime):
        return tz.localize(dt) if dt.tzinfo is None else dt
    elif isinstance(dt, date):
        dt_dt = datetime.combine(dt, time.min)
        return tz.localize(dt_dt)
    else:
        raise TypeError(f"Type inattendu pour dt: {type(dt)}")

def parse_events(cal, tz_str=TIMEZONE):
    tz = pytz.timezone(tz_str)
    events = []
    for component in cal.walk():
        if component.name != "VEVENT":
            continue
        dtstart = component.get("dtstart").dt
        dtend = component.get("dtend").dt
        summary = str(component.get("summary") or "")
        description = str(component.get("description") or "")
        location = str(component.get("location") or "")

        # gérer les récurrences
        if component.get("rrule"):
            rrule = component.get("rrule").to_ical().decode()
            rrule_obj = rrulestr(rrule, dtstart=dtstart)
            for occ in rrule_obj:
                events.append({
                    "summary": summary,
                    "description": description,
                    "location": location,
                    "start": ensure_datetime(occ, tz),
                    "end": ensure_datetime(dtend, tz),
                    "uid": str(component.get("uid"))
                })
        else:
            events.append({
                "summary": summary,
                "description": description,
                "location": location,
                "start": ensure_datetime(dtstart, tz),
                "end": ensure_datetime(dtend, tz),
                "uid": str(component.get("uid"))
            })
    return events

# --- Bot sync ---
state = load_state()

async def create_or_update_events():
    guild = bot.get_guild(GUILD_ID)
    if not guild:
        print("Guild introuvable")
        return

    cal = fetch_ics(URL_ICS)
    events = parse_events(cal)
    now = datetime.now(timezone.utc)
    existing_events = await guild.fetch_scheduled_events()
    created = updated = 0

    for rec in events:
        if rec["end"] < now:
            continue

        # cherche un event existant avec le même nom et start_time
        matching_ev = next(
            (ev for ev in existing_events if ev.name == rec["summary"][:100] and ev.start_time == rec["start"]),
            None
        )

        fp = f"{rec['summary']}_{rec['start']}_{rec['end']}_{rec['location']}_{rec['description']}"

        if matching_ev:
            stored = state["mapping"].get(rec["uid"])
            old_fp = stored.get("fingerprint") if stored else None

            if old_fp != fp:
                await matching_ev.edit(
                    name=rec["summary"][:100],
                    description=rec["description"][:1000] or None,
                    start_time=rec["start"],
                    end_time=rec["end"],
                    entity_type=discord.EntityType.external,
                    location=rec["location"] or "En ligne",
                    privacy_level=discord.PrivacyLevel.guild_only
                )
                updated += 1
                state["mapping"][rec["uid"]] = {"discord_event_id": matching_ev.id, "fingerprint": fp}
        else:
            ev = await guild.create_scheduled_event(
                name=rec["summary"][:100],
                description=rec["description"][:1000] or None,
                start_time=rec["start"],
                end_time=rec["end"],
                entity_type=discord.EntityType.external,
                location=rec["location"] or "En ligne",
                privacy_level=discord.PrivacyLevel.guild_only
            )
            created += 1
            state["mapping"][rec["uid"]] = {"discord_event_id": ev.id, "fingerprint": fp}

    save_state(state)
    print(f"Calendrier sync: {created} créés, {updated} mis à jour")
    if ANNOUNCE_CHANNEL_ID:
        ch = guild.get_channel(ANNOUNCE_CHANNEL_ID)
        if ch:
            await ch.send(f"Calendrier sync: **{created}** créés, **{updated}** mis à jour.")

# --- Slash commands ---
@bot.event
async def on_ready():
    print(f"Connecté en tant que {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"Slash commands sync: {synced}")
    except Exception as e:
        print("Erreur sync slash commands:", e)

@app_commands.command(name="sync", description="Synchroniser le calendrier ICS → Discord")
async def sync_cmd(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    await create_or_update_events()
    await interaction.followup.send("Sync terminée.", ephemeral=True)

@app_commands.command(name="status", description="Afficher l’état de la dernière synchro")
async def status_cmd(interaction: discord.Interaction):
    total = len(state["mapping"])
    await interaction.response.send_message(f"Événements suivis: {total}", ephemeral=True)

bot.tree.add_command(sync_cmd)
bot.tree.add_command(status_cmd)

bot.run(TOKEN)
