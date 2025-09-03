# -*- coding: utf-8 -*-

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import json
from typing import Dict


@dataclass
class State:
    # uid ICS -> {"discord_event_id": int, "fingerprint": str}
    mapping: Dict[str, dict]


class JsonStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({"mapping": {}})


    def _write(self, data: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        tmp.replace(self.path)


    def load(self) -> State:
        if not self.path.exists() or self.path.stat().st_size == 0:
            return State(mapping={})  # état initial vide
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return State(**data)
        except json.JSONDecodeError:
            # si fichier corrompu, on repars de zéro
            return State(mapping={})


    def save(self, state: State) -> None:
        self._write({"mapping": state.mapping})