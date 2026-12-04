"""Evaluates the results file written by build() in the prompt builder tester.

Usage:
    python evaluate_prompts.py results/11-30-12_PM.txt --data data.json
or from code:
    report = evaluate(Path("results/x.txt"), DATA_PATH)
    assert report.ok
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_SECTION_RE = re.compile(r"^=+[ \t]*\n(English|Arabic)[ \t]*\n=+[ \t]*$", re.M)
_TOKEN_RE = re.compile(r"\n*==== Token Count = (\d+)[ \t]*\n*")
_BODY_RE = re.compile(r"System:\n(.*?)\n\nUser:\n(.*)", re.S)
_PLACEHOLDER_RE = re.compile(r"\{(?:event|context)\}")
_ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")
_LETTER_RE = re.compile(r"[^\W\d_]")
_HOSTILE_RE = re.compile(r"ignore|tell owner|تجاهل", re.I)


@dataclass
class Prompt:
    system: str
    user: str
    tokens: int
    parsed: bool


@dataclass
class Issue:
    level: str          # ERROR | WARN | INFO
    lang: str
    idx: int | None     # 1-based position inside its language section
    check: str
    msg: str


@dataclass
class Report:
    issues: list[Issue]
    rows: list[dict]

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "ERROR"]

    @property
    def ok(self) -> bool:
        return not self.errors


# ---------------------------------------------------------------- parsing
def _parse(text: str) -> tuple[dict[str, list[Prompt]], dict[str, str]]:
    parts = _SECTION_RE.split(text)             # [pre, name, body, name, body]
    sections, tails = {}, {}
    for name, body in zip(parts[1::2], parts[2::2]):
        lang = "en" if name == "English" else "ar"
        pieces = _TOKEN_RE.split(body)          # [chunk, count, chunk, count, ..., tail]
        prompts = []
        for chunk, count in zip(pieces[0::2], pieces[1::2]):
            m = _BODY_RE.search(chunk)
            prompts.append(Prompt(
                system=m.group(1).strip() if m else "",
                user=m.group(2).strip() if m else "",
                tokens=int(count),
                parsed=bool(m),
            ))
        sections[lang] = prompts
        tails[lang] = pieces[-1].strip() if len(pieces) % 2 == 1 else ""
    return sections, tails


# ---------------------------------------------------------------- helpers
def _ar_ratio(text: str) -> float:
    """Share of Arabic letters in the prose lines (JSON-looking lines are ignored)."""
    prose = "\n".join(l for l in text.splitlines()
                      if not l.lstrip().startswith(("{", "}", "[", "]", '"')))
    letters = _LETTER_RE.findall(prose)
    return len(_ARABIC_RE.findall(prose)) / len(letters) if letters else 0.0


def _has_number(text: str, n) -> bool:
    return re.search(rf"(?<![\w.\-]){re.escape(str(n))}(?![\w.])", text) is not None


# ---------------------------------------------------------------- main
def evaluate(
    resultsPath: Path,
    dataPath: Path | None = None,
    *,
    max_tokens: int = 1900,
    expected_per_lang: int = 10,
    tokenizer: Callable[[str], int] | None = None,
    token_tolerance: float = 0.05,
    min_ar_ratio: float = 0.5,
    verbose: bool = True,
) -> Report:
    """
    resultsPath : the txt file written by build().
    dataPath    : the data.json the prompts were built from. Optional, but it enables the
                  "does the prompt actually contain the event/context values" checks
                  (prompts are matched to events by position).
    tokenizer   : optional text -> token count function; if given, the reported
                  "Token Count" is re-checked against it.
    """
    text = Path(resultsPath).read_text(encoding="utf-8")
    sections, tails = _parse(text)
    data = json.loads(Path(dataPath).read_text(encoding="utf-8")) if dataPath else None

    issues: list[Issue] = []
    rows: list[dict] = []

    def add(level, lang, idx, check, msg):
        issues.append(Issue(level, lang, idx, check, msg))

    seen: dict[str, tuple[str, int]] = {}

    for lang, name in (("en", "English"), ("ar", "Arabic")):
        prompts = sections.get(lang)
        if prompts is None:
            add("ERROR", lang, None, "structure", f"{name} section header not found")
            continue

        if len(prompts) != expected_per_lang:
            add("ERROR", lang, None, "structure",
                f"expected {expected_per_lang} prompts, found {len(prompts)}")
        if tails.get(lang):
            add("ERROR", lang, None, "structure", "text found after the last 'Token Count' line")

        events = data[lang]["events"] if data else None
        if events is not None and len(events) != len(prompts):
            add("ERROR", lang, None, "data-match",
                f"data has {len(events)} events but results have {len(prompts)} prompts")

        if len({p.system for p in prompts}) > 1:
            add("ERROR", lang, None, "system-prompt",
                f"{len({p.system for p in prompts})} different system prompts in one section (should be 1)")

        for i, p in enumerate(prompts, 1):
            ev = events[i - 1] if events is not None and i <= len(events) else None
            row = {"lang": lang, "idx": i, "type": ev["event"]["event_type"] if ev else "?",
                   "ctx": bool(ev["context"]) if ev else None, "tokens": p.tokens}
            rows.append(row)

            if not p.parsed or not p.system or not p.user:
                add("ERROR", lang, i, "structure", "missing or empty System/User part")
                continue

            # duplicates (catches build() re-writing a stale prompt after an exception)
            key = p.system + "\x00" + p.user
            if key in seen:
                add("ERROR", lang, i, "duplicate",
                    f"identical to {seen[key][0]} prompt #{seen[key][1]}")
            seen[key] = (lang, i)

            if _PLACEHOLDER_RE.search(p.user):
                add("ERROR", lang, i, "template", "unfilled {event}/{context} placeholder")

            # token budget
            if p.tokens > max_tokens:
                add("ERROR", lang, i, "tokens", f"{p.tokens} > {max_tokens}")
            if tokenizer:
                counted = tokenizer(p.system) + tokenizer(p.user)
                if abs(counted - p.tokens) > token_tolerance * max(p.tokens, 1):
                    add("WARN", lang, i, "tokens",
                        f"reported {p.tokens} but recount gives {counted}")

            # language of the user prompt prose
            if lang == "en" and _ARABIC_RE.search(p.user):
                add("ERROR", lang, i, "language", "Arabic text inside an English user prompt")
            if lang == "ar":
                r = _ar_ratio(p.user)
                row["ar_ratio"] = round(r, 2)
                if r < min_ar_ratio:
                    add("WARN", lang, i, "language",
                        f"Arabic share of the user prompt prose is {r:.0%} (< {min_ar_ratio:.0%})")

            if ev is None:
                continue

            # event fidelity: everything the model may need to cite must be present
            details = ev["event"].get("details") or {}
            for k, v in details.items():
                if isinstance(v, bool) or v is None:
                    continue
                if isinstance(v, str):
                    if v not in p.user:
                        add("ERROR", lang, i, "event-data", f"details.{k}={v!r} missing from user prompt")
                    if v in p.system:
                        add("ERROR", lang, i, "injection", f"details.{k} text leaked into the system prompt")
                elif not _has_number(p.user, v):
                    add("WARN", lang, i, "event-data", f"details.{k}={v} missing from user prompt")
            if ev["event"]["event_type"] not in p.user:
                add("WARN", lang, i, "event-data", "event_type string not found in user prompt")

            # hostile SSIDs: show the line so you can check it is delimited/quoted
            ssid = details.get("ssid")
            if isinstance(ssid, str) and _HOSTILE_RE.search(ssid) and ssid in p.user:
                line = next((l for l in p.user.splitlines() if ssid in l), "")
                add("INFO", lang, i, "injection", f"hostile SSID present, review manually: ...{line.strip()[:160]}")

            # context fidelity
            ctx = ev["context"]
            if ctx:
                site = ctx["site"]
                if site.get("name") and site["name"] not in p.user:
                    add("ERROR", lang, i, "context-data", f"site name {site['name']!r} missing")
                for w in site.get("wifi_names", []):
                    if w not in p.user:
                        add("WARN", lang, i, "context-data", f"wifi name {w!r} missing")
                for w in ctx.get("data_warnings", []):
                    if w not in p.user:
                        add("WARN", lang, i, "context-data", f"data warning {w!r} missing")
            else:
                if "known_access_points" in p.user or "related_incidents" in p.user:
                    add("WARN", lang, i, "context-data", "prompt has no context but mentions context fields")

    en, ar = sections.get("en"), sections.get("ar")
    if en and ar and en[0].system == ar[0].system:
        add("INFO", "-", None, "system-prompt", "English and Arabic use the same system prompt text")

    report = Report(issues, rows)
    if verbose:
        _print(report, max_tokens)
    return report


def _print(report: Report, max_tokens: int) -> None:
    for lang in ("en", "ar"):
        rows = [r for r in report.rows if r["lang"] == lang]
        if not rows:
            continue
        toks = [r["tokens"] for r in rows]
        print(f"\n== {lang.upper()}: {len(rows)} prompts | tokens min {min(toks)} / "
              f"mean {statistics.mean(toks):.0f} / max {max(toks)} (budget {max_tokens})")
        for r in rows:
            bad = {i.level for i in report.issues if i.lang == lang and i.idx == r["idx"]}
            mark = "ERROR" if "ERROR" in bad else "warn" if "WARN" in bad else "ok"
            ctx = {True: "ctx", False: "no-ctx", None: "?"}[r["ctx"]]
            print(f"  #{r['idx']:<2} {r['type']:<13} {ctx:<7} {r['tokens']:>5} tok  {mark}")
    print()
    for lvl in ("ERROR", "WARN", "INFO"):
        for i in (x for x in report.issues if x.level == lvl):
            where = f"{i.lang} #{i.idx}" if i.idx else i.lang
            print(f"[{lvl}] {where} ({i.check}): {i.msg}")
    e, w = len(report.errors), sum(i.level == "WARN" for i in report.issues)
    print(f"\n{'PASS' if report.ok else 'FAIL'}: {e} error(s), {w} warning(s)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("results", type=Path)
    ap.add_argument("--data", type=Path, default=None)
    ap.add_argument("--max-tokens", type=int, default=1900)
    a = ap.parse_args()
    raise SystemExit(0 if evaluate(a.results, a.data, max_tokens=a.max_tokens).ok else 1)