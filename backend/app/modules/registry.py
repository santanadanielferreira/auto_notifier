from __future__ import annotations

import importlib
import inspect
import pkgutil
from typing import Dict, List

import app.modules as modules_pkg
from app.modules.base import BaseCheckModule


class ModuleRegistry:
    """Descobre e registra automaticamente subclasses de BaseCheckModule."""

    def __init__(self) -> None:
        self._modules: Dict[str, BaseCheckModule] = {}

    def discover(self) -> None:
        self._modules.clear()
        for module_info in pkgutil.iter_modules(modules_pkg.__path__, prefix="app.modules."):
            if module_info.name.endswith((".base", ".registry")):
                continue
            imported = importlib.import_module(module_info.name)
            for name, obj in inspect.getmembers(imported, inspect.isclass):
                if (
                    not name.startswith("_")
                    and issubclass(obj, BaseCheckModule)
                    and obj is not BaseCheckModule
                    and not inspect.isabstract(obj)
                    and hasattr(obj, "manifest")
                ):
                    instance = obj()
                    self._modules[instance.manifest.slug] = instance

    def get(self, slug: str) -> BaseCheckModule:
        if slug not in self._modules:
            raise KeyError(f"Modulo '{slug}' nao encontrado.")
        return self._modules[slug]

    def list_modules(self) -> List[dict]:
        items: List[dict] = []
        for slug in sorted(self._modules):
            mod = self._modules[slug]
            items.append(
                {
                    **mod.manifest.model_dump(mode="json"),
                    "config_schema": mod.config_model.model_json_schema(),
                }
            )
        return items


module_registry = ModuleRegistry()
