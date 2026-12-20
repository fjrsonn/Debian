"""Declarative JSON layout loading and safe customization operations."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from . import config

SOURCE_LAYOUTS = Path(__file__).resolve().parents[2] / "layouts"
PACKAGE_LAYOUTS = SOURCE_LAYOUTS if SOURCE_LAYOUTS.is_dir() else Path(sys.prefix) / "share/fjr/layouts"
SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")


class LayoutError(ValueError):
    pass


def layout_dirs() -> list[Path]:
    user = config.config_dir() / "layouts"
    return [PACKAGE_LAYOUTS, user]


def validate(data: Any, path: Path | None = None) -> dict:
    where = str(path) if path else "layout"
    if not isinstance(data, dict):
        raise LayoutError(f"{where}: a raiz precisa ser um objeto JSON")
    for key in ("id", "name", "description", "system_prompt", "panes"):
        if key not in data:
            raise LayoutError(f"{where}: campo obrigatorio ausente: {key}")
    if not isinstance(data["id"], str) or not SLUG.fullmatch(data["id"]):
        raise LayoutError(f"{where}: id deve usar letras minusculas, numeros, _ ou -")
    if not isinstance(data["name"], str) or not isinstance(data["description"], str):
        raise LayoutError(f"{where}: name e description precisam ser texto")
    if "category" in data and data["category"] not in (
        "Rede", "Monitoramento", "Forense", "Pentest", "Wi-fi", "OSINT",
        "Blue", "Red", "Reverse", "Malware", "Cloud", "SIEM", "DevSecOps",
    ):
        raise LayoutError(f"{where}: categoria invalida")
    if not isinstance(data["system_prompt"], str) or not isinstance(data["panes"], list):
        raise LayoutError(f"{where}: system_prompt deve ser texto e panes uma lista")
    if len(data["panes"]) > 5:
        raise LayoutError(f"{where}: no maximo cinco panes de ferramentas")
    for index, pane in enumerate(data["panes"], start=1):
        if not isinstance(pane, dict) or not isinstance(pane.get("title"), str):
            raise LayoutError(f"{where}: pane {index} precisa de title")
        argv = pane.get("command", ["bash"])
        if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
            raise LayoutError(f"{where}: command da pane {index} precisa ser lista de argumentos")
    return data


def all_layouts() -> list[dict]:
    found: dict[str, dict] = {}
    for directory in layout_dirs():
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            try:
                item = validate(json.loads(path.read_text(encoding="utf-8")), path)
                found[item["id"]] = {**item, "_path": path}
            except (OSError, json.JSONDecodeError, LayoutError) as exc:
                print(f"Aviso: layout ignorado ({path.name}): {exc}")
    return sorted(found.values(), key=lambda item: item["name"].casefold())


def get_layout(layout_id: str) -> dict:
    for layout in all_layouts():
        if layout["id"] == layout_id:
            return layout
    raise LayoutError(f"Layout nao encontrado: {layout_id}")


def save_custom(data: dict) -> Path:
    item = validate(data)
    directory = config.config_dir() / "layouts"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{item['id']}.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.chmod(0o600)
    temporary.replace(target)
    return target


def delete_custom(layout_id: str) -> None:
    if not SLUG.fullmatch(layout_id):
        raise LayoutError("id invalido")
    target = config.config_dir() / "layouts" / f"{layout_id}.json"
    if not target.is_file():
        raise LayoutError("Somente layouts personalizados podem ser removidos pelo menu")
    target.unlink()
