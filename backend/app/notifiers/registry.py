from __future__ import annotations

import importlib
import inspect
import pkgutil
from typing import Dict, List

import app.notifiers as notifiers_pkg
from app.notifiers.base import BaseNotifier


class NotifierRegistry:
    """Descobre e registra automaticamente adaptadores BaseNotifier."""

    def __init__(self) -> None:
        self._notifiers: Dict[str, BaseNotifier] = {}

    def discover(self) -> None:
        self._notifiers.clear()
        for mod_info in pkgutil.iter_modules(notifiers_pkg.__path__, prefix="app.notifiers."):
            if mod_info.name.endswith((".base", ".registry")):
                continue
            imported = importlib.import_module(mod_info.name)
            for _, obj in inspect.getmembers(imported, inspect.isclass):
                if (
                    issubclass(obj, BaseNotifier)
                    and obj is not BaseNotifier
                    and not inspect.isabstract(obj)
                ):
                    instance = obj()
                    self._notifiers[instance.manifest.channel_type] = instance

    def get(self, channel_type: str) -> BaseNotifier:
        if channel_type not in self._notifiers:
            raise KeyError(f"Canal de notificacao '{channel_type}' nao encontrado.")
        return self._notifiers[channel_type]

    def list_notifiers(self) -> List[dict]:
        items: List[dict] = []
        for channel_type in sorted(self._notifiers):
            notifier = self._notifiers[channel_type]
            items.append(
                {
                    **notifier.manifest.model_dump(mode="json"),
                    "config_schema": notifier.config_model.model_json_schema(),
                }
            )
        return items


notifier_registry = NotifierRegistry()
