"""Exit 1 if the active venv does not match the pins in the given requirements files."""

import sys
from importlib.metadata import PackageNotFoundError, version

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def mismatches(paths):
    problems = []
    for path in paths:
        with open(path) as handle:
            for line in handle:
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                req = Requirement(line)
                if req.marker and not req.marker.evaluate():
                    continue
                pinned = [s.version for s in req.specifier if s.operator == "=="]
                try:
                    installed = version(canonicalize_name(req.name))
                except PackageNotFoundError:
                    problems.append(f"{req.name}: niet geinstalleerd ({path})")
                    continue
                if pinned and installed != pinned[0]:
                    problems.append(
                        f"{req.name}: {installed} geinstalleerd, {pinned[0]} in {path}"
                    )
    return problems


if __name__ == "__main__":
    found = mismatches(sys.argv[1:])
    for problem in found:
        print(f"  {problem}", file=sys.stderr)
    sys.exit(1 if found else 0)
