# reqsquat

A small offline checker that reads a requirements file and flags project names that look like typosquats of well known PyPI packages. Supply chain attacks increasingly rely on a name that is one keystroke away from something popular, and a mistyped or copy-pasted pin is exactly how a malicious package gets pulled into a build. reqsquat looks at the names only, so it runs in a fraction of a second, needs no network access and does not resolve or download anything.

## What it catches

- Transpositions and single-character typos, so `reqeusts` is reported against `requests` and `djanga` against `django`.
- Digit lookalikes, where `0`, `1`, `3` or `5` stand in for a letter, so `r3quests` is reported at distance zero against `requests`.
- Separator tricks, because every name is normalised the way pip normalises it, so `python_dotenv`, `python.dotenv` and `python-dotenv` are all treated as the same project key.

## What it does not do

- It does not check whether a package exists, whether a version is real or whether a wheel is safe. It compares names against a bundled reference list and nothing else.
- It is a heuristic. A legitimate but unlisted package that happens to sit one edit away from a popular name will be reported. The report always names the closest popular project so a false alarm is easy to recognise, and the reference list is a plain set in `reqsquat/popular.py` that you can extend for your own stack.

## Usage

```bash
python3 -m reqsquat                     # scans requirements.txt in the current directory
python3 -m reqsquat requirements-dev.txt other.txt
python3 -m reqsquat --json              # machine readable output
```

Output is one line per suspicious requirement, in `path:line: name -> closest (reason)` form, followed by a count:

```
requirements.txt:3: reqeusts -> requests (1 edit from requests)
requirements.txt:4: r3quests -> requests (digit lookalike of requests)
2 suspicious requirements in requirements.txt
```

Exit codes are `0` when every name is clean, `1` when at least one name looks like a typosquat, and `2` when a file could not be read, which makes the tool usable as a pre-install gate:

```bash
python3 -m reqsquat requirements.txt && pip install -r requirements.txt
```

## Library use

```python
from reqsquat import scan_file, scan_text, classify

findings = scan_file("requirements.txt")
verdict = classify("reqeusts")
```

`scan_text` takes the file contents as a string, which is handy for tests or for checking a requirements file generated in memory.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite covers normalisation, requirement line parsing, the edit distance, the digit fold, line numbering, the three CLI exit codes and the JSON output.

## Requirements

Python 3.8 or newer and the standard library only. Nothing to install.

## License

MIT, see `LICENSE`.
