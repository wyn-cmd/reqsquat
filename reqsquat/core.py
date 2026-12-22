# Core logic for reqsquat: normalise requirement names, compare them against
# a bundled list of popular PyPI projects and report the ones that look like
# a typosquat. No network access and no third party dependency is used.

import re

from .popular import POPULAR_NAMES

# PEP 503: a run of dash, underscore or dot becomes a single dash, and the
# whole name is lowercased. "Django.Web_Tools" and "django-web-tools" are
# the same project to an installer, so they must be the same key here.
_SEPARATOR_RUN = re.compile(r"[-_.]+")

# Requirement lines that cannot name a project: blank lines, comments and
# pip options such as -r, --index-url or -e.
_SKIP_PREFIXES = ("#", "-", "http://", "https://", "git+", "hg+", "svn+", "file:", ".")

# Characters that read like a letter at a glance and are a classic way to
# register a lookalike project.
_LOOKALIKE_DIGITS = {
    "0": "o",
    "1": "l",
    "3": "e",
    "4": "a",
    "5": "s",
    "7": "t",
    "8": "b",
    "9": "g",
}

# Names shorter than this are skipped for edit distance checks, because a
# single edit on a two or three letter name matches half the index.
_MIN_TYPO_LENGTH = 4

# How many edits are tolerated before a name is considered unrelated.
_MAX_DISTANCE = 1


def normalize(name):
    # Lowercase and collapse separator runs, the same way pip does when it
    # builds the project key.
    return _SEPARATOR_RUN.sub("-", name.strip().lower())


def parse_requirement(line):
    # Return the project name on a requirement line, or None when the line
    # carries no name (comment, pip flag, URL, blank line).
    stripped = line.strip()
    if not stripped or stripped.startswith(_SKIP_PREFIXES):
        return None
    # A trailing comment is not part of the name.
    if stripped.endswith("\\"):
        return None
    if " #" in stripped:
        stripped = stripped.split(" #", 1)[0].strip()
    # Check again after stripping comments
    if stripped.endswith("\\"):
        return None
    # Environment markers come after a semicolon, extras after a bracket,
    # version specifiers after a comparison operator. Cut at whichever
    # comes first.
    cut = len(stripped)
    for marker in (";", "[", " ", "\t", "@", "=", "<", ">", "!", "~", "("):
        pos = stripped.find(marker)
        if pos != -1 and pos < cut:
            cut = pos
    name = stripped[:cut].strip()
    if not name or not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*$", name):
        return None
    return name


def fold_lookalikes(name):
    # Replace digit lookalikes with the letter they imitate so that
    # "requests" and "r3quests" land on the same string.
    return "".join(_LOOKALIKE_DIGITS.get(ch, ch) for ch in name)


def edit_distance(left, right, limit=_MAX_DISTANCE):
    # Optimal string alignment distance: insert, delete, substitute and
    # adjacent transposition each cost one. Stops as soon as every cell in
    # a row is worse than the limit, which keeps the scan linear-ish over a
    # hundred and fifty reference names.
    if left == right:
        return 0
    if abs(len(left) - len(right)) > limit:
        return limit + 1
    previous_previous = None
    previous = list(range(len(right) + 1))
    for i in range(1, len(left) + 1):
        current = [i] + [0] * len(right)
        for j in range(1, len(right) + 1):
            cost = 0 if left[i - 1] == right[j - 1] else 1
            current[j] = min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + cost,
            )
            if (
                previous_previous is not None
                and i > 1
                and j > 1
                and left[i - 1] == right[j - 2]
                and left[i - 2] == right[j - 1]
            ):
                current[j] = min(current[j], previous_previous[j - 2] + 1)
        if min(current) > limit:
            return limit + 1
        previous_previous, previous = previous, current
    return previous[len(right)]


def classify(name):
    # Decide whether a normalised project name looks like a typosquat.
    # Returns None for known names and for names too short or too distant
    # to judge, otherwise a (closest, distance, reason) tuple.
    if len(name) < 3:
        return None
    if name in POPULAR_NAMES:
        return None
    folded = fold_lookalikes(name)
    best = None
    for reference in POPULAR_NAMES:
        if len(reference) < _MIN_TYPO_LENGTH:
            continue
        if folded == fold_lookalikes(reference):
            return (reference, 0, "digit lookalike of %s" % reference)
        if abs(len(reference) - len(name)) > _MAX_DISTANCE:
            continue
        distance = edit_distance(name, reference)
        if distance <= _MAX_DISTANCE:
            if best is None or distance < best[1]:
                best = (reference, distance, "%d edit from %s" % (distance, reference))
    return best


def scan_text(text):
    # Walk a requirements file and return one finding per suspicious line.
    # Line numbers are one based so they match an editor and the report
    # reads the same as grep -n.
    findings = []
    for number, line in enumerate(text.splitlines(), start=1):
        raw = parse_requirement(line)
        if raw is None:
            continue
        name = normalize(raw)
        verdict = classify(name)
        if verdict is None:
            continue
        closest, distance, reason = verdict
        findings.append(
            {
                "line": number,
                "requirement": raw,
                "name": name,
                "closest": closest,
                "distance": distance,
                "reason": reason,
            }
        )
    return findings


def scan_file(path):
    # Read a file as text and scan it. Files are expected to be small and
    # UTF-8; a decode error is left to the caller to report.
    if path is None or (isinstance(path, str) and not path.strip()):
        raise ValueError("file path must not be empty")
    with open(path, "r", encoding="utf-8") as handle:
        return scan_text(handle.read())
