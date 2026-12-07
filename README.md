# Scanner Protobuf Compatibility

A warehouse software developer checks a small synthetic scanner schema against its released field assignments. The demo accepts a new field after an explicit snapshot update and rejects reassignment of tag 1.

[Run and verify the demo](#run-and-verify-the-demo).

## Run and verify the demo

Use CPython 3.12.x and a POSIX shell with `mktemp` and `diff`. Verified on Linux with CPython 3.12.3. In a Bash shell, start in the repository root.
The zipapp is installed as an executable in a temporary directory, and the
demo calls it from that directory.

```bash
set -euo pipefail
project=$(pwd)
demo_dir=$(mktemp -d)
trap 'rm -rf -- "$demo_dir"' EXIT
tool="$demo_dir/scanner-proto-compat"
python3.12 -B -m zipapp src -p '/usr/bin/env python3.12' -o "$tool"
cd "$demo_dir"
cp "$project/examples/released.json" scanner.lock
if "$tool" check scanner.lock "$project/examples/added.proto"; then exit 1; else test "$?" -eq 1; fi
if "$tool" update scanner.lock "$project/examples/reassigned.proto" 2> error.txt; then exit 1; else test "$?" -eq 2; fi
grep -F 'Scan tag 1' error.txt
cmp scanner.lock "$project/examples/released.json"
"$tool" update scanner.lock "$project/examples/added.proto"
"$tool" check scanner.lock "$project/examples/added.proto"
cd "$project"
python3.12 -B -m unittest discover -s tests -v
```

Check first reports a compatible snapshot difference, reassignment names `Scan tag 1`, and the final check reports a current snapshot.

## Why the snapshot preserves tags and names

Keeping only names misses tag reassignment. The [checker](src/__main__.py) preserves name, scalar type, and field label for every released tag. It accepts new scalar fields and messages in the supported subset of proto3. Declarations may use `optional` or `repeated`, with line comments. Packages, imports, reserved declarations, nested types, maps, and oneofs are unsupported. The [tests](tests/test_cli.py) verify that a rejected update leaves the original bytes intact.
