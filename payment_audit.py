import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

FIELDS = ("namespace", "payment_id", "booked_at", "kind", "currency", "amount", "reference")
LIMIT = 10_000
KINDS = {"payment", "refund"}
CURRENCIES = {"KGS", "USD", "EUR"}


def parse(raw, line, file):
    namespace, id_, time, kind, currency, amount, reference = (x.strip() for x in raw)
    if not namespace or len(namespace) > 80:
        raise ValueError("invalid namespace")
    if kind not in KINDS or currency not in CURRENCIES:
        raise ValueError("invalid kind or currency")
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", amount):
        raise ValueError("amount must be positive with at most two decimal places")
    units, _, fraction = amount.partition(".")
    cents = int(units) * 100 + int(fraction.ljust(2, "0"))
    if cents == 0:
        raise ValueError("zero amount")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-][0-9]{2}:[0-9]{2})", time):
        raise ValueError("timestamp must be ISO 8601 with explicit offset and seconds")
    if not time.endswith("Z"):
        hours = int(time[-5:-3])
        minutes = int(time[-2:])
        if hours > 23 or minutes > 59:
            raise ValueError("timestamp offset must have hours 00-23 and minutes 00-59")
    instant = datetime.fromisoformat(time.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    mark = {"file": file, "line": line}
    return (namespace, id_, instant, kind, currency, cents, reference, mark)


def read(path, name):
    rows, errors = [], []
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, strict=True)
        if tuple(next(reader, [])) != FIELDS:
            raise ValueError(f"{name}: incorrect CSV header")
        for number in range(LIMIT + 1):
            line = reader.line_num + 1
            raw = next(reader, None)
            if raw is None:
                break
            if number == LIMIT:
                raise ValueError(f"{name}: more than {LIMIT} records")
            if not raw:
                continue
            if len(raw) != len(FIELDS):
                errors.append({"file": name, "line": line, "reason": "wrong column count"})
                continue
            try:
                rows.append(parse(raw, line, name))
            except (ValueError, OverflowError) as error:
                errors.append({"file": name, "line": line, "reason": str(error)})
    return rows, errors


def inspect(rows):
    ids, hints = defaultdict(list), defaultdict(list)
    for index, row in enumerate(rows):
        namespace, id_, instant, kind, currency, cents, reference, _ = row
        if id_:
            ids[(namespace, id_)].append(index)
        if reference:
            hints[(namespace, instant, kind, currency, cents, reference)].append(index)
    used, same, conflicts, possible = set(), [], [], []
    for group in ids.values():
        if len(group) < 2:
            continue
        used.update(group)
        consistent = len({rows[i][2:7] for i in group}) == 1
        destination = same if consistent else conflicts
        destination.append([rows[i][-1] for i in group])
    for group in hints.values():
        if len(group) < 2 or any(i in used for i in group):
            continue
        if all(rows[i][1] for i in group):
            continue
        used.update(group)
        possible.append([rows[i][-1] for i in group])
    return {
        "repeated_identity": same,
        "conflicting_identity": conflicts,
        "review_missing_id": possible,
        "unmatched": [row[-1] for i, row in enumerate(rows) if i not in used],
    }


def main():
    arguments = argparse.ArgumentParser(description="Read-only CSV payment duplicate audit")
    arguments.add_argument("left", type=Path)
    arguments.add_argument("right", type=Path)
    args = arguments.parse_args()
    try:
        if args.left.samefile(args.right):
            raise ValueError("provide two different files")
        a, ea = read(args.left, "left")
        b, eb = read(args.right, "right")
        report = inspect(a + b)
        report["invalid"] = ea + eb
        report["valid_records"] = len(a) + len(b)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1 if ea or eb else 0
    except (OSError, ValueError, csv.Error) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
