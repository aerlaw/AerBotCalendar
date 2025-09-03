# -*- coding: utf-8 -*-

from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

import os
import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

from .config import load_config
from .logging_conf import setup_logging
from .calendar_sync import fetch_ics, parse_events
from .storage import JsonStore, State

load_dotenv()
GUILD_ID = int(os.getenv("GUILD_ID"))

INTENTS = discord.Intents.default()
INTENTS.message_content = True  # pour les commandes si nécessaire
BOT_PREFIX = "!"


class ICSBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=BOT_PREFIX, intents=INTENTS, help_command=None)
        self.config = load_config()
        self.store = JsonStore(Path(self.config.data_dir) / "state.json")
        self.state = self.store.load()
        setup_logging()
        self.log = logging.getLogger("ICSBot")
        self.tree.on_error = self.on_app_command_error

    async def setup_hook(self) -> None:
        guild_obj = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild_obj)
        await self.tree.sync(guild=guild_obj)
        print("Commands synced!")
        self.sync_calendar.start()

    async def on_ready(self):
        self.log.info("Connecté en tant que %s (%s)", self.user, self.user.id)
        print(f"BOT READY: {self.user} ({self.user.id})")

    async def on_app_command_error(self, interaction: discord.Interaction, error: Exception):
        self.log.exception("Slash command error: %s", error)
        if not interaction.response.is_done():
            await interaction.response.send_message("Une erreur est survenue.", ephemeral=True)

    # ---------- Slash Commands ----------
    @discord.app_commands.command(
        name="sync",
        description="Synchroniser le calendrier ICS → événements Discord"
    )
    async def sync_cmd(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        created, updated = await self._sync_once()
        await interaction.followup.send(
            f"Sync terminée. Créés: {created}, Mis à jour: {updated}",
            ephemeral=True
        )

    @discord.app_commands.command(
        name="status",
        description="Afficher l’état de la dernière synchro"
    )
    async def status_cmd(self, interaction: discord.Interaction):
        total = len(self.state.mapping)
        await interaction.response.send_message(
            f"Événements suivis: {total}", ephemeral=True
        )

    # ---------- Commandes préfixe (optionnel) ----------
    @commands.command(name="sync")
    async def sync_cmd_prefix(self, ctx: commands.Context):
        created, updated = await self._sync_once()
        await ctx.reply(f"Sync terminée. Créés: {created}, Mis à jour: {updated}")

    # ---------- Tâche de synchro périodique ----------
    @tasks.loop(minutes=1)
    async def sync_calendar(self):
        await self.wait_until_ready()
        interval = max(1, self.config.sync_interval_minutes)
        created, updated = await self._sync_once()
        self.log.info(
            "Sync périodique: créés=%s mis_a_jour=%s (prochain run dans %d min)",
            created,
            updated,
            interval
        )

    async def _sync_once(self) -> tuple[int, int]:
        """Lit l’ICS, crée/maj les événements programmés Discord."""
        try:
            cal = fetch_ics(self.config.ics_url)
            events = parse_events(cal, self.config.timezone)
        except Exception as e:
            self.log.exception("Échec fetch/parse ICS: %s", e)
            return (0, 0)

        guild = self.get_guild(self.config.guild_id)
        if guild is None:
            self.log.error("Guild introuvable: %s", self.config.guild_id)
            return (0, 0)

        created = updated = 0
        now = datetime.now(timezone.utc)
        existing_events = await guild.fetch_scheduled_events()

        for rec in events:
            # Ignorer les événements déjà passés
            if rec.end < now:
                continue

            matching_ev = next(
                (ev for ev in existing_events if ev.name == rec.summary[:100] and ev.start_time == rec.start),
                None
            )

            fp = rec.fingerprint()

            if matching_ev:
                stored = self.state.mapping.get(rec.uid)
                old_fp = stored.get("fingerprint") if stored else None

            if old_fp != fp:
                # Mettre à jour l'événement si le contenu a changé
                await self._update_event(matching_ev, rec)
                updated += 1
                self.state.mapping[rec.uid] = {"discord_event_id": matching_ev.id, "fingerprint": fp}
        else:
            # Créer un nouvel événement Discord
            ev = await self._create_event(guild, rec)
            created += 1
            self.state.mapping[rec.uid] = {"discord_event_id": ev.id, "fingerprint": fp}

        self.store.save(self.state)

        # Annonce dans le channel si configuré
        if (created or updated) and self.config.announce_channel_id:
            ch = guild.get_channel(self.config.announce_channel_id)
            if ch:
                await ch.send(
                    f"Calendrier sync: **{created}** créés, **{updated}** mis à jour."
                )

        return (created, updated)

    async def _create_event(self, guild: discord.Guild, rec) -> discord.ScheduledEvent:
        rec.ensure_future()  # décale start/end si nécessaire
        existing_events = await guild.fetch_scheduled_events()

        for ev in existing_events:
            if ev.name == rec.summary[:100] and ev.start_time == rec.start:
                return ev
        print(f"Créer l’événement: {rec.summary}, {rec.start} → {rec.end}")

        return await guild.create_scheduled_event(
            name=rec.summary[:100],
            description=(rec.description or "")[:1000] or None,
            start_time=rec.start,
            end_time=rec.end,
            entity_type=discord.EntityType.external,
            location=rec.location or "En ligne",
            privacy_level=discord.PrivacyLevel.guild_only,
        )


    async def _update_event(self, ev: discord.ScheduledEvent, rec) -> None:
        print(f"Update événement: {rec.summary}, {rec.start} → {rec.end}")
        await ev.edit(
            name=rec.summary[:100],
            description=(rec.description or "")[:1000] or None,
            start_time=rec.start,
            end_time=rec.end,
            location=rec.location or "En ligne",
            privacy_level=discord.PrivacyLevel.guild_only,
        )


if __name__ == "__main__":
    setup_logging("INFO")
    bot = ICSBot()
    bot.run(bot.config.token)