"""Check data/messages.csv for mistakes and show how balanced it is.

Usage:  python scripts/check_data.py            (checks data/messages.csv)
        python scripts/check_data.py data/test.csv
"""
import csv
import sys
from collections import Counter
from pathlib import Path

INTENTS = {"leave_balance", "leave_request", "sick_report", "payslip_request",
           "pay_query", "shift_query", "other"}
LANGUAGES = {"en", "zu", "mixed"}
COLUMNS = ["id", "text", "intent", "language", "source", "reviewed", "notes"]
SOURCES = {"human", "claude"}
TRAIN_FILE = Path("data/messages.csv")


def normalise(text):
    return " ".join(text.lower().split())


def main(path):
    rows = list(csv.DictReader(path.open(encoding="utf-8", newline="")))
    if not rows:
        sys.exit(f"{path} is empty")
    if list(rows[0].keys()) != COLUMNS:
        sys.exit(f"Columns must be {COLUMNS}, got {list(rows[0].keys())}")

    problems, seen_ids, seen_text = [], set(), {}
    for line, r in enumerate(rows, start=2):  # line 1 is the header
        if r["id"] in seen_ids:
            problems.append(f"line {line}: id {r['id']} used twice")
        seen_ids.add(r["id"])
        if not r["text"].strip():
            problems.append(f"line {line}: empty text")
        if r["intent"] not in INTENTS:
            problems.append(f"line {line}: unknown intent '{r['intent']}'")
        if r["language"] not in LANGUAGES:
            problems.append(f"line {line}: unknown language '{r['language']}'")
        if r["source"] not in SOURCES:
            problems.append(f"line {line}: source must be human/claude")
        if r["reviewed"] not in {"yes", "no"}:
            problems.append(f"line {line}: reviewed must be yes/no")
        key = normalise(r["text"])
        if key in seen_text:
            problems.append(f"line {line}: same text as line {seen_text[key]}")
        seen_text.setdefault(key, line)

    print(f"{path}: {len(rows)} messages\n")
    by_intent = Counter(r["intent"] for r in rows)
    by_pair = Counter((r["intent"], r["language"]) for r in rows)
    print(f"{'intent':<17}{'total':>6}{'en':>5}{'zu':>5}{'mixed':>7}")
    for intent in sorted(INTENTS):
        counts = [by_pair[(intent, lang)] for lang in ("en", "zu", "mixed")]
        print(f"{intent:<17}{by_intent[intent]:>6}{counts[0]:>5}{counts[1]:>5}{counts[2]:>7}")

    not_reviewed = sum(r["reviewed"] == "no" for r in rows)
    print(f"\nnot reviewed yet: {not_reviewed}")
    print("source: " + ", ".join(f"{k} {v}" for k, v in
                                 sorted(Counter(r["source"] for r in rows).items())))

    # A test message that also appears in training would inflate scores.
    if path.resolve() != TRAIN_FILE.resolve() and TRAIN_FILE.exists():
        train = {normalise(r["text"]) for r in
                 csv.DictReader(TRAIN_FILE.open(encoding="utf-8", newline=""))}
        for line, r in enumerate(rows, start=2):
            if normalise(r["text"]) in train:
                problems.append(f"line {line}: also in {TRAIN_FILE} (leakage)")
    smallest = min(INTENTS, key=lambda i: by_intent[i])
    print(f"smallest intent: {smallest} ({by_intent[smallest]})")

    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print("  " + p)
        sys.exit(1)
    print("\nno problems found")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/messages.csv"))
