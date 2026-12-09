"""OmniCommerce topology, read from the repository itself (stdlib only).

Single source of truth for the runtime, the deploy agent and CI:
  services/<name>/service.json      port, language, HTTP dependencies
  contracts/events/catalog.json     event producer and consumers
  contracts/events/<Event>.json     event schema
"""
from __future__ import annotations

import json
import re
from pathlib import Path

INTERNAL_OFFSETS = (1000, 2000)  # blue / green upstream ports: service port + offset


def repo_root(start: str | Path | None = None) -> Path:
    p = Path(start or __file__).resolve()
    for cand in [p, *p.parents]:
        if (cand / "services").is_dir() and (cand / "contracts").is_dir():
            return cand
    raise SystemExit("Run this inside the OmniCommerce repository (folder with services/ and contracts/).")


def short(name: str) -> str:
    """order-service -> order (the segment used in /api/v1/<short>/...)."""
    return name[:-len("-service")] if name.endswith("-service") else name


def services(root: Path) -> dict[str, dict]:
    out = {}
    for f in sorted((root / "services").glob("*/service.json")):
        meta = json.loads(f.read_text(encoding="utf-8"))
        name = meta.get("service") or f.parent.name
        out[name] = {**meta, "dir": f.parent, "short": short(name), "language": language(f.parent, meta)}
    return out


def language(path: Path, meta: dict | None = None) -> str:
    if (path / "pom.xml").exists():
        return "java"
    if (path / "go.mod").exists():
        return "go"
    if list(path.glob("*.csproj")):
        return "dotnet"
    if (path / "package.json").exists():
        return "node"
    if (path / "main.py").exists():
        return "python"
    return (meta or {}).get("language", "unknown")


def catalog(root: Path) -> dict[str, dict]:
    f = root / "contracts" / "events" / "catalog.json"
    return json.loads(f.read_text(encoding="utf-8")).get("events", {}) if f.exists() else {}


def schema(root: Path, event: str) -> dict:
    """{field: json type} of an event schema as it is in this checkout."""
    meta = catalog(root).get(event) or {}
    f = root / (meta.get("schema") or f"contracts/events/{event}.json")
    if not f.exists():
        return {}
    props = json.loads(f.read_text(encoding="utf-8")).get("properties") or {}
    return {k: (v.get("type") if isinstance(v, dict) else None) or "string" for k, v in props.items()}


def produced_by(root: Path, service: str) -> list[str]:
    return [e for e, m in catalog(root).items() if m.get("producer") == service]


def consumed_by(root: Path, service: str) -> list[str]:
    return [e for e, m in catalog(root).items() if service in (m.get("consumers") or [])]


def kebab(event: str) -> str:
    """OrderCreated -> order-created (the consumer's own handler path /events/<kebab>)."""
    return re.sub(r"(?<!^)(?=[A-Z])", "-", event).lower()


SOURCE_EXT = (".java", ".js", ".py", ".go", ".cs", ".properties", ".json", ".yml", ".yaml")


def services_for_paths(root: Path, paths: list[str]) -> dict[str, list[str]]:
    """Which services must be redeployed for these changed files, and why.

    services/<svc>/**                     -> <svc>
    database/<engine>/migrations/<svc>/** -> <svc>
    contracts/events/<Event>.json         -> the producer of <Event> (it now emits the new shape;
                                             consumers keep the shape they were deployed with)
    shared/<path>                         -> every service whose source mentions the file name
    anything else (docs, ops, README)     -> nothing
    """
    svcs = services(root)
    cat = catalog(root)
    why: dict[str, list[str]] = {}

    def add(svc: str, reason: str):
        if svc in svcs:
            why.setdefault(svc, [])
            if reason not in why[svc]:
                why[svc].append(reason)

    for p in paths:
        p = p.replace("\\", "/")
        parts = p.split("/")
        if parts[0] == "services" and len(parts) > 2:
            add(parts[1], p)
        elif parts[0] == "database" and "migrations" in parts:
            i = parts.index("migrations")
            if len(parts) > i + 2:
                add(parts[i + 1], p)
        elif parts[0] == "contracts" and len(parts) == 3 and p.endswith(".json") and parts[2] != "catalog.json":
            event = Path(parts[2]).stem
            producer = (cat.get(event) or {}).get("producer")
            if producer:
                add(producer, f"{p} (producer of {event})")
        elif parts[0] == "shared" and len(parts) > 1:
            needle = parts[-1]
            for name, meta in svcs.items():
                for src in meta["dir"].rglob("*"):
                    if src.is_file() and src.suffix in SOURCE_EXT and "node_modules" not in src.parts and "target" not in src.parts:
                        try:
                            if needle in src.read_text(encoding="utf-8", errors="ignore"):
                                add(name, f"{p} (read by {src.relative_to(root).as_posix()})")
                                break
                        except OSError:
                            pass
    return why
