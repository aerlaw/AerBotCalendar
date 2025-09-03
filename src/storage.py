# storage.py
import json
from pathlib import Path
import logging
from dataclasses import dataclass, field

log = logging.getLogger("ICSBot.storage")

@dataclass
class State:
    """Contient le mapping des événements ICS → Discord"""
    mapping: dict = field(default_factory=dict)


class JsonStore:
    """Gestion simple d'un fichier JSON pour l'état du bot."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> State:
        if not self.path.exists():
            log.info(f"Fichier state.json non trouvé, création d'un fichier vide: {self.path}")
            return State()

        try:
            text = self.path.read_text(encoding="utf-8", errors="ignore")
            data = json.loads(text)
            log.info(f"state.json chargé avec succès ({len(data.get('mapping', {}))} entrées)")
            return State(mapping=data.get("mapping", {}))
        except json.JSONDecodeError as e:
            log.warning(f"Erreur JSON dans state.json: {e}. Création d'un état vide.")
            return State()
        except Exception as e:
            log.exception(f"Erreur inattendue en chargeant state.json: {e}")
            return State()

    def save(self, state: State):
        try:
            self.path.write_text(json.dumps(state.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")
            log.info(f"state.json sauvegardé avec succès ({len(state.mapping)} entrées)")
        except Exception as e:
            log.exception(f"Impossible de sauvegarder state.json: {e}")
