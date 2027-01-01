"""Read-only remote recognition against a locally built Flipper-IRDB index."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from .reference_signals import Fingerprint, equivalent, fingerprint, parsed
from .waveforms import decode_signal

REVISION = "677dcea60a8bcfb4071062bbb6bf518768505628"
URL = f"https://codeload.github.com/Lucaslhm/Flipper-IRDB/zip/{REVISION}"
SHA256 = "d7969c603b505b1d46493647ce03abc54846115fb03597647ee6349a10467145"
INDEX_NAME = f"flipper-{REVISION[:10]}-v1.sqlite3"
MAX_DOWNLOAD = 32 * 1024 * 1024
MAX_OBSERVATIONS = 128
LEADERS = 40


def _fields(text: str):
    """Names start records, even when the optional comment separator is absent."""
    current = {}
    for line in text.splitlines():
        key, _, value = line.partition(":")
        key = key.strip().lower()
        if key == "name":
            if current:
                yield current
            current = {"name": value.strip()[:100]}
        elif current and key in ("type", "protocol", "address", "command", "data", "frequency"):
            current[key] = value.strip()
    if current:
        yield current


def _number(value: str) -> int:
    data = bytes.fromhex(value)
    if len(data) != 4:
        raise ValueError("Not four bytes")
    return int.from_bytes(data, "little")


def _button(record: dict) -> Fingerprint | None:
    if record.get("type") == "parsed":
        return parsed(record["protocol"], _number(record["address"]), _number(record["command"]))
    if record.get("type") == "raw":
        hz = int(record["frequency"])
        if 20000 <= hz <= 60000:
            return fingerprint([int(x) for x in record["data"].split()], hz)
    return None


def _description(path: str) -> tuple[str, str, str]:
    parts = path[:-3].split("/")
    category, brand, name = parts[0], parts[1] if len(parts) > 2 else "", parts[-1]
    if category == "_Converted_":
        category = "Converted"
        brand = parts[3] if len(parts) > 4 else ""
        if parts[1] == "CSV" and len(parts) > 5:
            # A code family, not a model number.
            category = parts[4]
            name = "Code set " + name
    if brand and not name.casefold().startswith(brand.casefold()):
        name = brand + " " + name
    return tuple(" ".join(s.replace("_", " ").split()) for s in (name, category, brand))


def _populate(db: sqlite3.Connection, source: ZipFile) -> dict:
    db.executescript("""
        PRAGMA temp_store=FILE;
        PRAGMA cache_size=-4096;
        CREATE TABLE profile(id INTEGER PRIMARY KEY, path TEXT, title TEXT, kind TEXT, brand TEXT);
        CREATE TABLE button(code TEXT, profile INTEGER, label TEXT, shape BLOB);
        CREATE TABLE metadata(info TEXT);
    """)
    stats = {
        "revision": REVISION,
        "profiles": 0,
        "buttons": 0,
        "skipped": 0,
        "excluded": 0,
        "raw": 0,
    }
    for entry in source.infolist():
        if not entry.filename.lower().endswith(".ir"):
            continue
        path = entry.filename.partition("/")[2]
        if (
            entry.file_size > 2_000_000
            or not path
            or ".." in path.split("/")
            or "/example/" in path.casefold()
            or len(path) > 400
        ):
            stats["excluded"] += 1
            continue
        text = source.read(entry).decode("utf-8-sig", "replace")
        # Universal library files deliberately mix unrelated models.
        if not text.lower().startswith("filetype: ir signals file"):
            stats["excluded"] += 1
            continue
        pid = stats["profiles"] + 1
        rows = []
        for record in _fields(text):
            try:
                sig = _button(record)
            except (ValueError, KeyError, OverflowError):
                sig = None
            if not sig or not record["name"]:
                stats["skipped"] += 1
                continue
            rows.append((sig.key, pid, record["name"], sig.shape))
            stats["raw"] += int(sig.shape is not None)
        if not rows:
            stats["excluded"] += 1
            continue
        db.execute("INSERT INTO profile VALUES(?,?,?,?,?)", (pid, path, *_description(path)))
        db.executemany("INSERT INTO button VALUES(?,?,?,?)", rows)
        stats["profiles"] += 1
        stats["buttons"] += len(rows)
    if not stats["profiles"]:
        raise ValueError("No usable remote files")
    db.executescript("CREATE INDEX codes ON button(code);CREATE INDEX profiles ON button(profile);")
    db.execute("INSERT INTO metadata VALUES(?)", (json.dumps(stats),))
    db.commit()
    return stats


def build_index(archive: Path, target: Path) -> dict:
    """Verify the pinned public archive before parsing. Never extract its paths."""
    with archive.open("rb") as fp:
        if hashlib.file_digest(fp, "sha256").hexdigest() != SHA256:
            raise ValueError("Flipper-IRDB archive differs from the pinned release")
        fp.seek(0)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            work = Path(temp) / "index.sqlite3"
            with ZipFile(fp) as source, closing(sqlite3.connect(work)) as db:
                stats = _populate(db, source)
            os.replace(work, target)
            return stats


def _open(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)


def status(path: Path) -> dict:
    try:
        if not path.is_file():
            return {"ready": False}
        with closing(_open(path)) as db:
            data = json.loads(db.execute("SELECT info FROM metadata").fetchone()[0])
            if (
                data["revision"] == REVISION
                and type(data["profiles"]) is int
                and db.execute("SELECT 1 FROM button LIMIT 1").fetchone()
            ):
                return {**data, "ready": True}
    except (sqlite3.Error, ValueError, KeyError, TypeError, OSError):
        pass
    return {"ready": False}


def _capture(row: dict) -> Fingerprint | None:
    try:
        hz, timings = decode_signal(row)
        return fingerprint([abs(t) for t in timings], hz)
    except ValueError:
        return None


def _label(s: str) -> str:
    name = " ".join(s.replace("_", " ").split())
    return name[:1].upper() + name[1:]


def _next_button(db: sqlite3.Connection, leaders: list[int], seen: set[str]) -> str | None:
    """Prefer a common button that splits the tied remotes into smaller groups."""
    if not 2 <= len(leaders) <= LEADERS:
        return None
    options = defaultdict(set)
    groups = defaultdict(set)
    labels = {}
    for pid in leaders:
        for code, label in db.execute("SELECT code,label FROM button WHERE profile=?", (pid,)):
            if code in seen or code.startswith("raw:"):
                continue
            groups[code].add(pid)
            clean = _label(label)
            alias = re.sub("[^a-z0-9]", "", clean.casefold())
            if alias not in {
                "info",
                "display",
                "guide",
                "help",
                "menu",
                "back",
                "exit",
                "return",
                "options",
                "red",
                "green",
                "yellow",
                "blue",
                "list",
                "subtitle",
                "subtitles",
                "text",
                "epg",
                "up",
                "down",
                "left",
                "right",
                "ok",
                "0",
                "1",
                "2",
                "3",
                "4",
                "5",
                "6",
                "7",
                "8",
                "9",
                "speed",
                "timer",
                "mode",
                "light",
                "swing",
                "oscillate",
                "fan",
                "clock",
                "zoom",
            }:
                continue
            options[alias].add((pid, code))
            labels.setdefault(alias, clean)
    best = (0, 0, "")
    for alias, values in options.items():
        # Estimate how many candidates a capture would eliminate. Count hits
        # under ANY label in each profile to avoid recommending shared codes.
        if len({pid for pid, _ in values}) != len(values):
            continue
        eliminated = [len(leaders) - len(groups[code]) for _, code in values]
        if min(eliminated) > 0:
            best = max(best, (sum(eliminated), len(values), labels[alias]))
    return best[-1] or None


def _raw_matches(options: dict[int, dict[bytes, set[str]]]) -> dict[int, set[str]]:
    """Match distinct recordings to distinct reference traces, at most once each.

    Two noisy samples can both match the same trace without matching each
    other. Use an augmenting path so the order cannot change the score.
    """
    owners = {}

    def assign(index, tried):
        for shape in options[index]:
            if shape in tried:
                continue
            tried.add(shape)
            if shape not in owners or assign(owners[shape], tried):
                owners[shape] = index
                return True
        return False

    for index in options:
        assign(index, set())
    # When multiple traces fit, suggest only a name common to every possibility.
    return {i: set().union(*options[i].values()) for i in owners.values()}


def identify(path: Path, captures: list[dict]) -> dict:
    """Rank file groups by independent evidence. Never count a held key twice."""
    if len(captures) > MAX_OBSERVATIONS:
        raise ValueError("Too many captures")
    observed = [_capture(row) for row in captures]
    # Timing tolerance is not transitive. Group in a stable order, requiring
    # every member to agree, then restore the caller's row order for labels.
    groups: list[list[Fingerprint]] = []
    positions = {}
    for sig in sorted({s for s in observed if s}, key=lambda s: (s.key, s.shape or b"")):
        for i, group in enumerate(groups):
            if all(equivalent(sig, prior) for prior in group):
                positions[sig] = i
                group.append(sig)
                break
        else:
            positions[sig] = len(groups)
            groups.append([sig])
    indices = [positions.get(sig) for sig in observed]
    hits = defaultdict(dict)
    raw_hits = defaultdict(dict)
    recognized = 0
    with closing(_open(path)) as db:
        for i, group in enumerate(groups):
            found = False
            for pid, label, shape in db.execute(
                "SELECT profile,label,shape FROM button WHERE code=?", (group[0].key,)
            ):
                # A repeat can sit on the other side of the match threshold.
                # Pool all plausible traces and labels, awarding at most one hit.
                target = Fingerprint(group[0].key, shape)
                if any(equivalent(sig, target) for sig in group):
                    if shape is not None:
                        labels = raw_hits[pid].setdefault(i, {}).setdefault(shape, set())
                    else:
                        labels = hits[pid].setdefault(i, set())
                    labels.add(_label(label))
                    found = True
            recognized += int(found)
        for pid, options in raw_hits.items():
            hits[pid].update(_raw_matches(options))
        best = max(map(len, hits.values()), default=0)
        leaders = [pid for pid, m in hits.items() if len(m) == best]
        records = []
        for pid in leaders:
            source, title, kind, brand = db.execute(
                "SELECT path,title,kind,brand FROM profile WHERE id=?", (pid,)
            ).fetchone()
            records.append(
                (
                    source.startswith("_Converted_/"),
                    title.casefold(),
                    pid,
                    {"name": title, "category": kind, "brand": brand, "path": source},
                )
            )
        candidates = []
        for _, _, pid, record in sorted(records)[:LEADERS]:
            matches = hits[pid]
            record["hits"] = [i in matches for i in indices]
            record["labels"] = [
                next(iter(matches[i])) if i in matches and len(matches[i]) == 1 else None
                for i in indices
            ]
            candidates.append(record)
        suggestion = (
            _next_button(db, leaders, {g[0].key for g in groups}) if best == recognized else None
        )
    return {
        "candidates": candidates,
        "leaders": len(leaders),
        "matched": best,
        "recognized": recognized,
        "distinct": len(groups),
        "duplicates": len(captures) - indices.count(None) - len(groups),
        "ignored": indices.count(None),
        "raw": sum(g[0].shape is not None for g in groups),
        "suggestion": suggestion,
    }
