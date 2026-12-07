"""Compare a small proto3 scanner schema with its released field snapshot."""

import argparse
import json
from pathlib import Path
import re
import tempfile

IDENTIFIER = r"[A-Za-z_][A-Za-z_0-9]*"
SYNTAX = re.compile(r'\s*syntax\s*=\s*"proto3"\s*;')
MESSAGE = re.compile(rf"\s*message\s+({IDENTIFIER})\s*\{{([^{{}}]*)\}}")
FIELD = re.compile(rf"\s*(?:(optional|repeated)\s+)?({IDENTIFIER})\s+({IDENTIFIER})\s*=\s*([1-9][0-9]*)\s*;")
SCALARS = set("double float int32 int64 uint32 uint64 sint32 sint64 fixed32 fixed64 sfixed32 sfixed64 bool string bytes".split())


def fields(message, body):
    """Parse field declarations and validate unique names and legal tag numbers."""
    by_tag = {}
    names = set()
    while body.strip():
        match = FIELD.match(body)
        if not match:
            raise ValueError(f"{message}: unsupported field near {body.strip()[:40]}")
        label, scalar, name, tag = match.groups()
        number = int(tag)
        if scalar not in SCALARS or number > 536870911 or 19000 <= number <= 19999:
            raise ValueError(f"{message} tag {tag}: unsupported type or field number")
        if tag in by_tag or name in names:
            raise ValueError(f"{message} tag {tag}: duplicate field number or name {name}")
        names.add(name)
        by_tag[tag] = [name, scalar, label or "singular"]
        body = body[match.end():]
    return by_tag


def parse(text):
    """Read the entire supported schema into a normalized message-and-tag mapping."""
    text = re.sub(r"//[^\n]*", "", text)
    syntax = SYNTAX.match(text)
    if not syntax:
        raise ValueError('expected syntax = "proto3";')
    cursor = syntax.end()
    messages = {}
    while text[cursor:].strip():
        match = MESSAGE.match(text, cursor)
        if not match:
            raise ValueError(f"unsupported declaration near {text[cursor:].strip()[:40]}")
        name, body = match.groups()
        if name in messages:
            raise ValueError(f"duplicate message {name}")
        messages[name] = fields(name, body)
        cursor = match.end()
    return messages


def compare(released, candidate):
    """Require every released field to retain its name, type, and label."""
    for name, old_fields in released.items():
        new_fields = candidate.get(name)
        if new_fields is None:
            raise ValueError(f"{name}: removed released message")
        for tag, old in old_fields.items():
            if new_fields.get(tag) != old:
                raise ValueError(f"{name} tag {tag}: released assignment {old} became {new_fields.get(tag)}")


def update(path, candidate):
    """Replace the snapshot atomically after all compatibility checks pass."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            json.dump(candidate, output, sort_keys=True)
            output.write("\n")
            output.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    """Check or update a release snapshot using a compatible candidate."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "update"])
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        # A supplied snapshot must exist even when updating.
        released = json.loads(args.snapshot.read_text(encoding="utf-8"))
        if not isinstance(released, dict) or any(
            not isinstance(group, dict) for group in released.values()
        ):
            raise ValueError("invalid release snapshot")
        candidate = parse(args.candidate.read_text(encoding="utf-8"))
        compare(released, candidate)
        if args.command == "update":
            update(args.snapshot, candidate)
            print("snapshot updated")
        elif released != candidate:
            print("compatible changes; snapshot differs")
            return 1
        else:
            print("snapshot current")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
