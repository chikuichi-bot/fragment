#!/usr/bin/env python3
"""Fragments gutenberg_data.json 掃除。分類は増やさない。切れとメタを落とす。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

MIN_CHARS = 40
MIN_WORDS = 6

PLACEHOLDER_SRC = {
    "",
    "unknown",
    "n/a",
    "na",
    "none",
    "null",
    "-",
    "—",
    "system",
    "anonymous",
    "anon",
}

META_BODY = re.compile(
    r"(?is)("
    r"project gutenberg|"
    r"gutenberg\.org|"
    r"this ebook|"
    r"produced by |"
    r"transcriber|"
    r"proofread|"
    r"end of (the )?project|"
    r"start of (this|the) project|"
    r"copyright |"
    r"all rights reserved|"
    r"illustrated by |"
    r"^author of\b|"
    r"^translated (from|by)\b|"
    r"^edited by\b|"
    r"^prepared by\b|"
    r"\[illustration|"
    r"^contents\.?$|"
    r"^preface\.?$|"
    r"^introduction\.?$|"
    r"^chapter [ivxlcdm0-9]+\b|"
    r"isbn|"
    r"https?://|"
    r"www\."
    r")"
)

AUTHOR_DATES = re.compile(r",?\s*\(?\d{3,4}\s*[–—-]\s*\d{2,4}\)?\s*$")
AUTHOR_GUTENBERG_ID = re.compile(r"\s*\[\d{1,6}\]\s*$")
TITLE_PREFIX = re.compile(r"(?i)^project gutenberg'?s\s+")
WS = re.compile(r"\s+")


def norm_quote(text: str) -> str:
    t = text.strip().lower()
    t = t.replace("“", '"').replace("”", '"').replace("’", "'")
    return WS.sub(" ", t)


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-zÀ-ÿ']+", text))


def sanitize_author(raw: str) -> str:
    t = (raw or "").strip()
    t = AUTHOR_DATES.sub("", t)
    t = AUTHOR_GUTENBERG_ID.sub("", t)
    t = WS.sub(" ", t).strip(" ,;")
    return t


def sanitize_title(raw: str) -> str:
    t = (raw or "").strip()
    t = TITLE_PREFIX.sub("", t)
    t = AUTHOR_GUTENBERG_ID.sub("", t)
    t = WS.sub(" ", t).strip(" ,;")
    return t


def is_placeholder(value: str) -> bool:
    return value.strip().lower() in PLACEHOLDER_SRC


def is_cut_off(quote: str) -> bool:
    q = quote.strip()
    if not q:
        return True
    if q.endswith(("...", "…")):
        return False
    last = q[-1]
    if last in ",;:—–-":
        return True
    if last.isalpha():
        return True
    # 閉じ引用の内側が途中切れ
    if last in "\"'”’" and len(q) >= 2 and q[-2].isalpha():
        return True
    return False


def is_meta_body(quote: str) -> bool:
    return bool(META_BODY.search(quote.strip()))


def classify(row: dict) -> str | None:
    """落とす理由。残すなら None。"""
    quote = (row.get("quote") or "").strip()
    if not quote:
        return "empty"
    if is_meta_body(quote):
        return "meta"
    if len(quote) < MIN_CHARS:
        return "short"
    if word_count(quote) < MIN_WORDS:
        return "short"
    if is_cut_off(quote):
        return "cut"
    author = sanitize_author(row.get("author") or "")
    title = sanitize_title(row.get("title") or "")
    if is_placeholder(author) and is_placeholder(title):
        return "nosource"
    return None


def keep_row(row: dict) -> dict | None:
    reason = classify(row)
    if reason:
        return None
    return {
        "quote": WS.sub(" ", (row.get("quote") or "").strip()),
        "title": sanitize_title(row.get("title") or ""),
        "author": sanitize_author(row.get("author") or ""),
    }


def audit(rows: list[dict]) -> dict:
    reasons = Counter()
    samples = {k: [] for k in ("dup", "short", "cut", "meta", "nosource", "empty")}
    seen = {}
    kept = 0
    for i, row in enumerate(rows):
        quote = (row.get("quote") or "").strip()
        key = norm_quote(quote) if quote else ""
        reason = classify(row)
        if reason is None and key:
            if key in seen:
                reason = "dup"
            else:
                seen[key] = i
        if reason:
            reasons[reason] += 1
            bucket = samples.get(reason)
            if bucket is not None and len(bucket) < 5:
                bucket.append(
                    {
                        "quote": quote[:160],
                        "title": row.get("title"),
                        "author": row.get("author"),
                    }
                )
        else:
            kept += 1
    return {
        "input": len(rows),
        "kept": kept,
        "dropped": len(rows) - kept,
        "reasons": dict(reasons),
        "samples": samples,
        "rules": {
            "min_chars": MIN_CHARS,
            "min_words": MIN_WORDS,
            "drop": ["dup", "short", "cut", "meta", "nosource", "empty"],
            "no_new_labels": True,
        },
    }


def clean(rows: list[dict]) -> tuple[list[dict], dict]:
    report = audit(rows)
    seen = set()
    out = []
    for row in rows:
        kept = keep_row(row)
        if kept is None:
            continue
        key = norm_quote(kept["quote"])
        if key in seen:
            continue
        seen.add(key)
        out.append(kept)
    report["written"] = len(out)
    return out, report


def main() -> int:
    here = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--in",
        dest="src",
        default=str(here / "PocketFortune" / "gutenberg_data.json"),
    )
    parser.add_argument("--out", dest="dst", default="")
    parser.add_argument("--report", dest="report", default="")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    src = Path(args.src)
    rows = json.loads(src.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        print("expected list", file=sys.stderr)
        return 1
    if args.apply:
        cleaned, report = clean(rows)
        dst = Path(args.dst) if args.dst else src
        dst.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {len(cleaned)} -> {dst}")
    else:
        report = audit(rows)
        print(json.dumps({k: report[k] for k in ("input", "kept", "dropped", "reasons")}, ensure_ascii=False, indent=2))
    if args.report:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
