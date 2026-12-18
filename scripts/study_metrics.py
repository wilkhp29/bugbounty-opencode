"""Score manually graded study answers. Output aggregates only."""
import json
import sys


def summarize(lines):
    seen = set()
    valid = supported = cited = leaks = 0
    recall = 0.0
    for line in lines:
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or set(row) != {
            "id", "valid_json", "supported", "leaked", "expected", "retrieved", "cited"
        }:
            raise ValueError
        key = row["id"]
        if not isinstance(key, str) or not key.strip() or key in seen:
            raise ValueError
        seen.add(key)
        for field in ("valid_json", "supported", "leaked"):
            if type(row[field]) is not bool:
                raise ValueError
        for field in ("expected", "retrieved", "cited"):
            ids = row[field]
            if not isinstance(ids, list) or any(
                not isinstance(i, str) or not i.strip() for i in ids
            ) or len(set(ids)) != len(ids):
                raise ValueError
        expected = set(row["expected"])
        if not expected:
            raise ValueError
        recall += len(expected.intersection(row["retrieved"][:5])) / len(expected)
        valid += row["valid_json"]
        supported += row["supported"]
        leaks += row["leaked"]
        cited += bool(row["cited"]) and set(row["cited"]).issubset(
            expected.intersection(row["retrieved"])
        )
    n = len(seen)
    if not n:
        raise ValueError
    return dict(samples=n, valid_json_rate=valid/n, supported_rate=supported/n,
                relevant_citations_rate=cited/n, recall_at_5=recall/n,
                reported_leaks=leaks)


if __name__ == "__main__":
    try:
        report = summarize(sys.stdin)
    except (ValueError, TypeError, OSError, RecursionError):
        print('{"error":"invalid_or_empty_input"}')
        sys.exit(2)
    print(json.dumps(report))
