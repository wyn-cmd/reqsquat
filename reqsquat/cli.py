# Command line front end for reqsquat. Prints one line per suspicious
# requirement and exits non zero when anything is found, so it can gate a
# build step without extra glue.

import argparse
import json
import os
import sys

from .core import scan_file

# Exit codes are documented in the README and used by the tests.
EXIT_CLEAN = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2


def build_parser():
    # The default target is requirements.txt in the working directory,
    # which is what the tool is run against most of the time.
    parser = argparse.ArgumentParser(
        prog="reqsquat",
        description="Flag requirement names that look like typosquats of popular PyPI projects.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="requirements files to scan (default: requirements.txt)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="write the findings as a JSON array",
    )
    return parser


def format_text(path, findings):
    # One line per finding plus a one line summary, kept close to the
    # compiler and grep style output developers already read.
    lines = []
    for finding in findings:
        lines.append(
            "%s:%d: %s -> %s (%s)"
            % (
                path,
                finding["line"],
                finding["name"],
                finding["closest"],
                finding["reason"],
            )
        )
    if findings:
        lines.append(
            "%d suspicious requirement%s in %s"
            % (
                len(findings),
                "" if len(findings) == 1 else "s",
                path,
            )
        )
    else:
        lines.append("%s: no suspicious requirement names" % path)
    return "\n".join(lines)


def main(argv=None):
    args = build_parser().parse_args(argv)
    paths = args.paths or ["requirements.txt"]
    all_findings = []
    found = False
    errored = False
    for path in paths:
        if os.path.isdir(path):
            print("%s: is a directory, expected a requirements file" % path, file=sys.stderr)
            errored = True
            continue
        try:
            findings = scan_file(path)
        except OSError as error:
            print("%s: %s" % (path, error.strerror or error), file=sys.stderr)
            errored = True
            continue
        if args.json:
            all_findings.append({"path": path, "findings": findings})
        else:
            print(format_text(path, findings))
        if findings:
            found = True
    if args.json:
        print(json.dumps(all_findings, indent=2))
    # A read error outranks a finding: the run did not cover what was asked.
    if errored:
        return EXIT_ERROR
    if found:
        return EXIT_FINDINGS
    return EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())
