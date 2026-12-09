"""Market dossiers: competitors, dated observations, what is still unknown.

A dossier lives in .openguildkit/market/ID.json and is shared with the team through git.
The CLI validates it and attaches it to consultations; the host agent gathers the
observations within the project's research policy. Its dates decide what is stale, due or in
the future: they follow the real clock, whatever SOURCE_DATE_EPOCH says.

Entry: dossier_path, validate_dossier, validate_watch, load_dossier, dossier_text, save_dossier
Tests: tests/test_market.py
"""

import codecs
import json
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

from . import clock
from .errors import OgkError
from .sensitive import public_evidence_url
from .storage import parse_json, read_bytes, read_json, write_text

MARKET_DIR = "market"
KINDS = ("direct", "substitute")
_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_SPACE = re.compile(r"[ \t\r\n]*")
STALE_DAYS = 180
TO_DESCRIBE = "To describe."
COMPETITOR_FIELDS = ("id", "name", "kind", "url", "segment", "archived")
# Words that say nothing about a feature, in English and French, left out of the relevance check.
_COMMON_WORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "our", "their", "should", "whether", "what", "which", "when",
    "how", "les", "des", "une", "pour", "avec", "dans", "sur", "que", "qui", "est", "par", "aux", "nos", "leur",
})


def dossier_path(state: Path, dossier_id: str) -> Path:
    if not _ID.fullmatch(dossier_id) or len(dossier_id) > 64:
        raise OgkError("OGK-MARKET-014", "Use a dossier ID of lowercase letters, digits and hyphens.")
    return state / MARKET_DIR / f"{dossier_id}.json"


def _one_text_line(value, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip().splitlines()) != 1:
        raise OgkError("OGK-MARKET-015", f"{field} must be a single line of text.")
    return value.strip()


def _day(value, field: str) -> str:
    """A YYYY-MM-DD date that is not in the future (one day of margin for time zones)."""
    if not isinstance(value, str) or not _DAY.fullmatch(value):
        raise OgkError("OGK-MARKET-001", f"{field} must be a date written YYYY-MM-DD.")
    try:
        day = date.fromisoformat(value)
    except ValueError as error:
        raise OgkError("OGK-MARKET-002", f"{field} must be a real date written YYYY-MM-DD: {value}.") from error
    if day > clock.real_today() + timedelta(days=1):
        raise OgkError("OGK-MARKET-003", f"{field} is in the future ({value}): write the date the information dates from.")
    return value


def _list(container: dict, key: str, field: str) -> list:
    value = container.get(key, [])
    if not isinstance(value, list):
        raise OgkError("OGK-MARKET-004", f"{field} must be a JSON list.")
    return value


def _competitor(item: dict, competitors: dict, label: str) -> str:
    value = item.get("competitor")
    if not isinstance(value, str) or value not in competitors:
        raise OgkError("OGK-MARKET-005", f"{label} names an unknown competitor {value!r}: add it first with market competitor.")
    return value


def _cited(text: str, field: str) -> str:
    """A source that is a link must be a public https link without credentials; notes and documents stay as written."""
    if re.match(r"https?://", text, re.IGNORECASE):
        public_evidence_url(text, field)
    return text


def _source(value, field: str) -> dict:
    if not isinstance(value, dict) or not {"ref", "date"} <= value.keys() <= {"ref", "date", "title"}:
        raise OgkError("OGK-MARKET-016", f"{field} needs ref and date, and can add title.")
    source = {"ref": _cited(_one_text_line(value["ref"], f"{field}.ref"), f"{field}.ref"), "date": _day(value["date"], f"{field}.date")}
    if "title" in value:
        source["title"] = _one_text_line(value["title"], f"{field}.title")
    return source


def _archived(value, field: str) -> dict:
    """Who archived an entry, why and on which day (market archive): it stays in the file, out of the active lists."""
    if not isinstance(value, dict) or value.keys() != {"by", "reason", "date"}:
        raise OgkError("OGK-MARKET-037", f"{field} needs by, reason and date.")
    return {"by": _one_text_line(value["by"], f"{field}.by"), "reason": _one_text_line(value["reason"], f"{field}.reason"),
            "date": _day(value["date"], f"{field}.date")}


def validate_dossier(dossier: dict, dossier_id: str) -> dict:
    """Check a dossier's shape: competitors, dated observations, an optional watch, what is archived."""
    allowed = {"id", "title", "market", "audience", "feature", "competitors", "observations", "unknowns", "watch", "archived"}
    if not isinstance(dossier, dict) or not {"id", "market", "audience", "feature", "competitors"} <= dossier.keys() <= allowed:
        raise OgkError("OGK-MARKET-017", "A dossier needs id, market, audience, feature and competitors.")
    if dossier["id"] != dossier_id:
        raise OgkError("OGK-MARKET-018", f"The dossier's id must be {dossier_id}.")
    result = {"id": dossier_id}
    for field in ("title", "market", "audience", "feature"):
        if field in dossier:
            result[field] = _one_text_line(dossier[field], field)
    competitors = {}
    for item in dossier["competitors"] if isinstance(dossier["competitors"], list) else [None]:
        if not isinstance(item, dict) or not {"id", "name", "kind"} <= item.keys() <= set(COMPETITOR_FIELDS):
            raise OgkError("OGK-MARKET-019", "Each competitor needs id, name and kind (direct or substitute), and can add url, segment "
                                             "and archived.")
        if not _ID.fullmatch(str(item["id"])) or item["id"] in competitors:
            raise OgkError("OGK-MARKET-020", f"Competitor IDs are unique lowercase slugs: {item['id']!r}.")
        if item["kind"] not in KINDS:
            raise OgkError("OGK-MARKET-021", "A competitor's kind is direct or substitute.")
        competitors[item["id"]] = {key: (item[key] if key == "kind" else _archived(item[key], f"competitor {item['id']} archived")
                                         if key == "archived" else _one_text_line(item[key], key))
                                   for key in COMPETITOR_FIELDS if key in item}
    result["competitors"] = list(competitors.values())
    result["observations"] = _observations(dossier, competitors)
    result["unknowns"] = [_one_text_line(item, "unknown") for item in _list(dossier, "unknowns", "unknowns")]
    if "watch" in dossier:
        result["watch"] = validate_watch(dossier["watch"], competitors)
    if "archived" in dossier:
        result["archived"] = _archived(dossier["archived"], "archived")
    return result


def _observations(dossier: dict, competitors: dict) -> list[dict]:
    """The dated, sourced observations of a dossier, each about one of its competitors, with unique IDs."""
    observations = []
    for index, item in enumerate(_list(dossier, "observations", "observations"), start=1):
        if not isinstance(item, dict) or not {"id", "competitor", "claim", "source"} <= item.keys() <= {
                "id", "competitor", "claim", "source", "feature", "archived"}:
            raise OgkError("OGK-MARKET-022", "Each observation needs id, competitor, claim and source, and can add feature and archived.")
        observation: dict[str, object] = {
            "id": _one_text_line(item["id"], "observation id"),
            "competitor": _competitor(item, competitors, f"Observation {index}"),
            "claim": _one_text_line(item["claim"], "claim"),
        }
        if "feature" in item:
            observation["feature"] = _one_text_line(item["feature"], "feature")
        observation["source"] = _source(item["source"], f"observation {index} source")
        if "archived" in item:
            observation["archived"] = _archived(item["archived"], f"observation {index} archived")
        observations.append(observation)
    if len({item["id"] for item in observations}) != len(observations):
        raise OgkError("OGK-MARKET-023", "Observation IDs must be unique.")
    return observations


def validate_watch(watch: dict, competitors: dict) -> dict:
    if not isinstance(watch, dict) or not {"sources", "every_days"} <= watch.keys() <= {"sources", "every_days", "paused", "changes"}:
        raise OgkError("OGK-MARKET-024", "A watch needs sources and every_days, and can add paused and changes.")
    every = watch["every_days"]
    if type(every) is not int or not 1 <= every <= 366:
        raise OgkError("OGK-MARKET-025", "every_days is a whole number of days between 1 and 366.")
    sources = []
    for item in _list(watch, "sources", "watch.sources"):
        if not isinstance(item, dict) or not {"competitor", "url", "kind"} <= item.keys() <= {
                "competitor", "url", "kind", "last_checked", "provided_by"}:
            raise OgkError("OGK-MARKET-026", "Each watched source needs competitor, url and kind, and can add last_checked and provided_by.")
        competitor = _competitor(item, competitors, "A watched source")
        if not isinstance(item["url"], str) or not item["url"].startswith("https://"):
            raise OgkError("OGK-MARKET-006", "Watched sources are public https pages.")
        public_evidence_url(item["url"].strip(), "url")
        source = {"competitor": competitor, "url": _one_text_line(item["url"], "url"), "kind": _one_text_line(item["kind"], "kind")}
        if "last_checked" in item:
            source["last_checked"] = _day(item["last_checked"], "last_checked")
        if "provided_by" in item:
            if "last_checked" not in item:
                raise OgkError("OGK-MARKET-027", "A source provided by a person also has last_checked, the day it was provided.")
            source["provided_by"] = _one_text_line(item["provided_by"], "provided_by")
        sources.append(source)
    changes = []
    for item in _list(watch, "changes", "watch.changes"):
        if not isinstance(item, dict) or not {"competitor", "what", "date", "source", "verified_by"} <= item.keys():
            raise OgkError("OGK-MARKET-028", "Each change needs competitor, what, date, source and verified_by.")
        changes.append({
            "competitor": _competitor(item, competitors, "A change"), "what": _one_text_line(item["what"], "what"), "date": _day(item["date"], "date"),
            "source": _cited(_one_text_line(item["source"], "source"), "source"), "verified_by": _one_text_line(item["verified_by"], "verified_by"),
        })
    paused = watch.get("paused", False)
    if type(paused) is not bool:
        raise OgkError("OGK-MARKET-007", "paused is true or false, without quotes.")
    return {"every_days": every, "paused": paused, "sources": sources, "changes": changes}


def load_dossier(state: Path, dossier_id: str) -> dict:
    path = dossier_path(state, dossier_id)
    if not path.is_file():
        raise OgkError("OGK-MARKET-008", f"Unknown market dossier {dossier_id}. Create it with openguildkit market new {dossier_id}.")
    return validate_dossier(read_json(path), dossier_id)


def _json_list(items: list, indent: str) -> str:
    """A list with one item per line, so that adding, changing or removing an item touches its own line."""
    if not items:
        return "[]"
    inner = indent + "  "
    return "[\n" + ",\n".join(inner + json.dumps(item, ensure_ascii=False) for item in items) + f"\n{indent}]"


def _json_value(value, indent: str) -> str:
    """A value in the dossier layout, for a field whose line starts with indent."""
    if isinstance(value, dict):
        return _json_fields(value, indent)
    if isinstance(value, list):
        return _json_list(value, indent)
    return json.dumps(value, ensure_ascii=False)


def _json_fields(fields: dict, indent: str) -> str:
    inner = indent + "  "
    lines = [f"{inner}{json.dumps(key)}: {_json_value(value, inner)}" for key, value in fields.items()]
    return "{\n" + ",\n".join(lines) + f"\n{indent}}}"


def dossier_text(dossier: dict) -> str:
    """The dossier file: fields in a fixed order and one list item per line, so a one-line change is a one-line diff."""
    return _json_fields(validate_dossier(dossier, dossier["id"]), "") + "\n"


def _top_fields(source: str) -> dict:
    """Where each top-level field of a JSON object sits: the space before its key, its key, its value's span."""
    decoder, fields = json.JSONDecoder(), {}
    position = _SPACE.match(source).end() + 1
    while True:
        start = _SPACE.match(source, position).end()
        if source[start] == "}":
            return fields
        key, end = decoder.raw_decode(source, start)
        value_start = _SPACE.match(source, source.index(":", end) + 1).end()
        value_end = decoder.raw_decode(source, value_start)[1]
        fields[key] = (position, start, value_start, value_end)
        position = _SPACE.match(source, value_end).end()
        if source[position] == "}":
            return fields
        position += 1


def _patched(source: str, old: dict, new: dict) -> str:
    """The file text with only the changed top-level fields rewritten in the dossier layout; the rest keeps its bytes."""
    newline = "\r\n" if "\r\n" in source else "\n"
    fields = _top_fields(source)
    if not fields.keys() <= new.keys():
        return dossier_text(new).replace("\n", newline)

    def value(key: str, at: int) -> str:
        """The new value of key, indented like the line of the key that starts at `at`."""
        line = source[source.rfind("\n", 0, at) + 1:at]
        indent = line[:len(line) - len(line.lstrip(" \t"))]
        return _json_value(new[key], indent).replace("\n", newline)

    order, edits = list(new), []
    for index, key in enumerate(order):
        if old.get(key) == new[key]:
            continue
        if key in fields:
            _, start, value_start, value_end = fields[key]
            edits.append((value_start, value_end, value(key, start)))
            continue
        # A field the file lacks goes before the next field of the layout, or after the last one.
        later = next((name for name in order[index + 1:] if name in fields), None)
        if later is not None:
            space, start = fields[later][:2]
            edits.append((start, start, f"{json.dumps(key)}: {value(key, start)}," + source[space:start]))
        else:
            space, start, _, value_end = fields[list(fields)[-1]]
            edits.append((value_end, value_end, "," + source[space:start] + f"{json.dumps(key)}: {value(key, start)}"))
    pieces, last = [], 0
    for start, end, text in sorted(edits, key=lambda edit: edit[0]):
        pieces += [source[last:start], text]
        last = end
    return "".join(pieces) + source[last:]


def save_dossier(state: Path, dossier: dict) -> None:
    """Write a dossier. In an existing file only the changed fields are rewritten, so the rest keeps its form,
    its byte order mark and its line endings, and a one-line change stays a one-line diff."""
    path = dossier_path(state, dossier["id"])
    new = validate_dossier(dossier, dossier["id"])
    if not path.is_file():
        write_text(path, dossier_text(new))
        return
    raw = read_bytes(path)
    old = validate_dossier(parse_json(raw, str(path)), dossier["id"])
    mark = "﻿" if raw.startswith(codecs.BOM_UTF8) else ""
    write_text(path, mark + _patched(raw.decode("utf-8-sig"), old, new))


def new_dossier(dossier_id: str, fields: dict) -> dict:
    """An empty dossier that market check accepts; what is not given yet is marked to describe."""
    dossier = {"id": dossier_id}
    if fields.get("title"):
        dossier["title"] = fields["title"]
    for field in ("market", "audience", "feature"):
        dossier[field] = fields.get(field) or TO_DESCRIBE
    dossier.update(competitors=[], observations=[], unknowns=[])
    return validate_dossier(dossier, dossier_id)


def describe(dossier: dict, fields: dict) -> dict:
    """Change the title, market, audience or feature of a dossier."""
    given = {key: value for key, value in fields.items() if value is not None}
    if not given:
        raise OgkError("OGK-MARKET-029", "Give --title, --market, --audience or --feature.")
    return validate_dossier({**dossier, **given}, dossier["id"])


def add_competitor(dossier: dict, competitor: dict) -> dict:
    if any(item["id"] == competitor["id"] for item in dossier["competitors"]):
        raise OgkError("OGK-MARKET-030", f"Competitor {competitor['id']} is already in the dossier.")
    entry = {key: value for key, value in competitor.items() if value is not None}
    return validate_dossier({**dossier, "competitors": [*dossier["competitors"], entry]}, dossier["id"])


def add_observation(dossier: dict, observation: dict) -> dict:
    """Add a dated, sourced observation; an existing ID is replaced so a refresh keeps one entry."""
    entry = {key: observation[key] for key in ("id", "competitor", "claim")}
    entry["source"] = {"ref": observation["ref"], "date": observation["date"]}
    if observation.get("feature"):
        entry["feature"] = observation["feature"]
    kept = [item for item in dossier["observations"] if item["id"] != entry["id"]]
    return validate_dossier({**dossier, "observations": [*kept, entry]}, dossier["id"])


def set_unknown(dossier: dict, text: str, remove: bool = False) -> dict:
    text = _one_text_line(text, "unknown")
    unknowns = list(dossier["unknowns"])
    if remove:
        if text not in unknowns:
            raise OgkError("OGK-MARKET-031", f"The dossier has no unknown {text!r}. Run market check to list them.")
        unknowns.remove(text)
    elif text not in unknowns:
        unknowns.append(text)
    return validate_dossier({**dossier, "unknowns": unknowns}, dossier["id"])


def _watch(dossier: dict) -> dict:
    if "watch" not in dossier:
        raise OgkError("OGK-MARKET-032", "The dossier watches no source yet: add one with market watch.")
    return dossier["watch"]


def watch_source(dossier: dict, source: dict, every_days: int | None = None) -> dict:
    """Follow a public page of a competitor; every_days sets the review interval (30 days by default)."""
    watch = dossier.get("watch", {"sources": [], "every_days": every_days or 30, "paused": False, "changes": []})
    if every_days is not None:
        watch = {**watch, "every_days": every_days}
    if any(item["url"] == source["url"] for item in watch["sources"]):
        raise OgkError("OGK-MARKET-033", f"{source['url']} is already watched.")
    watch = {**watch, "sources": [*watch["sources"], source]}
    return validate_dossier({**dossier, "watch": watch}, dossier["id"])


def _checked(sources: list[dict], url: str, day: str) -> list[dict]:
    return [{**item, "last_checked": day} if item["url"] == url else item for item in sources]


def mark_checked(dossier: dict, url: str, day: str | None = None) -> dict:
    """Record that a watched source was reviewed, with no change to keep."""
    watch = _watch(dossier)
    if not any(item["url"] == url for item in watch["sources"]):
        raise OgkError("OGK-MARKET-034", f"{url} is not a watched source of the dossier. Run market due to list them.")
    day = _day(day or clock.real_today().isoformat(), "date")
    return validate_dossier({**dossier, "watch": {**watch, "sources": _checked(watch["sources"], url, day)}}, dossier["id"])


def mark_provided(dossier: dict, url: str, by: str, day: str | None = None) -> dict:
    """Record that a person reviewed a watched page and provided what it says, for a project under local-only."""
    watch = _watch(dossier)
    if not any(item["url"] == url for item in watch["sources"]):
        raise OgkError("OGK-MARKET-009", f"{url} is not a watched source of the dossier. Run market due to list them.")
    by = _one_text_line(by, "--by")
    day = _day(day or clock.real_today().isoformat(), "date")
    sources = [{**item, "provided_by": by} if item["url"] == url else item for item in _checked(watch["sources"], url, day)]
    return validate_dossier({**dossier, "watch": {**watch, "sources": sources}}, dossier["id"])


def record_change(dossier: dict, change: dict, today: str | None = None) -> dict:
    """Keep a verified change; when its source is a watched page, that page counts as checked today."""
    watch = _watch(dossier)
    entry = {key: change[key] for key in ("competitor", "what", "date", "source", "verified_by")}
    today = today or clock.real_today().isoformat()
    watch = {**watch, "changes": [*watch["changes"], entry], "sources": _checked(watch["sources"], entry["source"], today)}
    return validate_dossier({**dossier, "watch": watch}, dossier["id"])


def archive_entry(dossier: dict, competitor: str | None, observation: str | None, by: str, reason: str) -> dict:
    """Archive the dossier, or one competitor or observation entered by mistake (#618): it stays in the file with who
    archived it, why and when, out of the gaps, the watch and the consultations. Nothing is deleted."""
    stamp = {"by": _one_text_line(by, "--by"), "reason": _one_text_line(reason, "--reason"),
             "date": clock.real_today().isoformat()}
    if competitor and observation:
        raise OgkError("OGK-MARKET-038", "Archive one entry at a time: --competitor or --observation, or neither for the whole "
                                         "dossier.")
    if not competitor and not observation:
        return validate_dossier({**dossier, "archived": stamp}, dossier["id"])
    key, kind, wanted = ("competitors", "competitor", competitor) if competitor else ("observations", "observation", observation)
    entry = next((item for item in dossier[key] if item["id"] == wanted), None)
    if entry is None:
        raise OgkError("OGK-MARKET-039", f"The dossier has no {kind} {wanted}. Run market check, or read the dossier file.")
    if "archived" in entry:
        raise OgkError("OGK-MARKET-040", f"{kind.capitalize()} {wanted} is {archived_words(entry['archived'])}.")
    items = [{**item, "archived": stamp} if item is entry else item for item in dossier[key]]
    return validate_dossier({**dossier, key: items}, dossier["id"])


def archived_words(stamp: dict) -> str:
    return f"already archived by {stamp['by']} on {stamp['date']} ({stamp['reason']})"


def active_entries(dossier: dict) -> tuple[list[dict], list[dict]]:
    """The competitors and observations not archived, an observation of an archived competitor left out too."""
    competitors = [item for item in dossier["competitors"] if "archived" not in item]
    kept = {item["id"] for item in competitors}
    return competitors, [item for item in dossier["observations"] if "archived" not in item and item["competitor"] in kept]


def require_active(dossier: dict, competitor: str | None, observation: str | None = None) -> None:
    """Refuse to add to an archived competitor, or to replace an archived observation: both stay as they were."""
    found = next((item for item in dossier["competitors"] if item["id"] == competitor and "archived" in item), None)
    if found:
        raise OgkError("OGK-MARKET-041", f"Competitor {competitor} is archived ({found['archived']['reason']}): add the "
                                         "competitor again under another ID.")
    found = next((item for item in dossier["observations"] if item["id"] == observation and "archived" in item), None)
    if found:
        raise OgkError("OGK-MARKET-042", f"Observation {observation} is archived ({found['archived']['reason']}): record the "
                                         "new one under another ID.")


def set_paused(dossier: dict, paused: bool) -> dict:
    return validate_dossier({**dossier, "watch": {**_watch(dossier), "paused": paused}}, dossier["id"])


def due_issue(dossier_id: str, source: dict, research: str = "public-sources") -> dict:
    """The title and body of the issue a scheduled job opens for a source to review. Under local-only, no agent
    opens the page: a person reviews it and records it with market provided."""
    if research == "local-only":
        return {
            "title": f"Market watch: review {source['competitor']} {source['kind']} ({dossier_id})",
            "body": (f"The watched source {source['url']} of market dossier `{dossier_id}` is due for review "
                     f"(last checked: {source.get('last_checked', 'never')}).\n\n"
                     f"Research is local-only: no agent opens the page. A person reviews it, then records it:\n\n"
                     f"- `openguildkit market provided {dossier_id} --url {source['url']} --by INITIALS`\n"
                     f"- then, for a change to keep: `openguildkit market change {dossier_id} --competitor "
                     f"{source['competitor']} --what TEXT --source {source['url']} --date YYYY-MM-DD "
                     f"--verified-by NAME`\n"),
        }
    return {
        "title": f"Market watch: review {source['competitor']} {source['kind']} ({dossier_id})",
        "body": (f"The watched source {source['url']} of market dossier `{dossier_id}` is due for review "
                 f"(last checked: {source.get('last_checked', 'never')}).\n\n"
                 f"Review it within the project's research policy, then record the result:\n\n"
                 f"- nothing changed: `openguildkit market checked {dossier_id} --url {source['url']}`\n"
                 f"- a change to keep: `openguildkit market change {dossier_id} --competitor {source['competitor']} "
                 f"--what TEXT --source {source['url']} --date YYYY-MM-DD --verified-by NAME`\n"),
    }


def dossier_gaps(dossier: dict, research: str, today: date | None = None) -> list[str]:
    """What the dossier still lacks before Product and Marketing can rely on it."""
    today = today or clock.real_today()
    gaps = list(dossier.get("unknowns", []))
    for field in ("market", "audience", "feature"):
        if dossier[field] == TO_DESCRIBE:
            gaps.append(f"Describe the dossier's {field}: openguildkit market describe {dossier['id']} --{field} TEXT.")
    competitors, observations = active_entries(dossier)
    kinds = {item["kind"] for item in competitors}
    for kind in KINDS:
        if kind not in kinds:
            gaps.append(f"No {kind} competitor is listed.")
    provided = {item["url"] for item in dossier.get("watch", {}).get("sources", []) if "provided_by" in item}
    observed = {item["competitor"] for item in observations}
    for competitor in competitors:
        if competitor["id"] not in observed:
            gaps.append(f"No dated observation for {competitor['name']}.")
    for item in observations:
        age = (today - date.fromisoformat(item["source"]["date"])).days
        if age > STALE_DAYS:
            gaps.append(f"Observation {item['id']} is {age} days old.")
        if research == "local-only" and item["source"]["ref"].startswith("http") and item["source"]["ref"] not in provided:
            gaps.append(f"Observation {item['id']} cites a public page although research is local-only: confirm it was provided.")
    for index, item in enumerate(dossier.get("watch", {}).get("changes", []), start=1):
        if research == "local-only" and item["source"].startswith("http") and item["source"] not in provided:
            gaps.append(f"Change {index} ({item['competitor']}) cites a public page although research is local-only: "
                        "confirm a person provided it.")
    if research == "local-only":
        gaps.append("Research is local-only: public sources stay to be documented when the project allows them.")
    return gaps


def due_sources(dossier: dict, today: date | None = None) -> list[dict]:
    """Watched sources whose review is due."""
    watch = dossier.get("watch")
    if not watch or watch["paused"] or "archived" in dossier:
        return []
    today = today or clock.real_today()
    due, kept = [], {item["id"] for item in active_entries(dossier)[0]}
    for source in (source for source in watch["sources"] if source["competitor"] in kept):
        last = source.get("last_checked")
        if last is None or (today - date.fromisoformat(last)).days >= watch["every_days"]:
            due.append(source)
    return due


def _words(text: str) -> set[str]:
    """Significant words of a text, without accents, case or a plural s."""
    plain = unicodedata.normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()
    return {word.removesuffix("s") for word in re.findall(r"[a-z0-9]{3,}", plain) if word not in _COMMON_WORDS}


def relevance_note(dossier: dict, brief: str) -> str | None:
    """One line when the dossier's feature shares no word with the task brief: it may be about another function.

    A mention of the dossier itself, by its ID or its file name, says which dossier to use, not what the task is
    about, so it does not count as a shared word.
    """
    brief = re.sub(rf"(?<![\w-]){re.escape(dossier['id'])}(?:\.json)?(?![\w-])", " ", brief, flags=re.IGNORECASE)
    if dossier["feature"] == TO_DESCRIBE or _words(dossier["feature"]) & _words(brief):
        return None
    return (f"The dossier {dossier['id']} is about \"{dossier['feature']}\", which shares no word with the task brief: "
            "check that it is the right dossier before citing it, or describe its feature with market describe.")


def scope_entry(dossier: dict, research: str, today: date | None = None, brief: str | None = None) -> dict:
    """What a consultation carries: observations and verified changes with their age, the gaps, and a relevance note."""
    if "archived" in dossier:
        raise OgkError("OGK-MARKET-043", f"Market dossier {dossier['id']} is {archived_words(dossier['archived'])}: attach "
                                         "another dossier, or none.")
    today = today or clock.real_today()
    competitors, observations = active_entries(dossier)
    entry = {**{key: dossier[key] for key in ("id", "market", "audience", "feature")}, "competitors": competitors}
    entry["observations"] = [
        {**item, "age_days": (today - date.fromisoformat(item["source"]["date"])).days} for item in observations
    ]
    if dossier.get("watch", {}).get("changes"):
        entry["changes"] = [
            {**item, "age_days": (today - date.fromisoformat(item["date"])).days} for item in dossier["watch"]["changes"]
        ]
    entry["gaps"] = dossier_gaps(dossier, research, today)
    note = relevance_note(dossier, brief) if brief else None
    if note:
        entry["relevance"] = note
    return entry
