"""pyflakes on the suite as it runs: tests/test_gps_logger.py's harness and
tests/suite/NN_*.py after it, as one source (a part alone uses what the
harness and the parts before it define: on its own every such name is
undefined). The messages name each part and its own line.

    python3 tests/suite_lint.py        -> exit 1 on any message

CI runs it next to pyflakes on the other files (tests/suite/ left out)."""
import os
import sys

from pyflakes import api, reporter

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(HERE, "test_gps_logger.py")
MARK = "\n# The checks themselves"


def sources():
    """[(path, first line in the joined source, its text)]: the harness,
    then the parts in the order the runner runs them."""
    with open(RUNNER, encoding="utf-8") as f:
        src = f.read()
    out = [(RUNNER, src[:src.index(MARK) + 1])]
    sd = os.path.join(HERE, "suite")
    for n in sorted(os.listdir(sd)):
        if n[:2].isdigit() and n.endswith(".py"):
            with open(os.path.join(sd, n), encoding="utf-8") as f:
                out.append((os.path.join(sd, n), f.read()))
    return out


class _Back(reporter.Reporter):
    """Each message at its own file and line, not the joined source's."""

    def __init__(self, spans):
        reporter.Reporter.__init__(self, sys.stdout, sys.stderr)
        self.spans = spans

    def _where(self, line):
        for path, a, b in self.spans:
            if a <= line <= b:
                return path, line - a + 1
        return "?", line

    def flake(self, message):
        path, line = self._where(message.lineno)
        message.filename, message.lineno = os.path.relpath(path), line
        reporter.Reporter.flake(self, message)

    def syntaxError(self, filename, msg, lineno, offset, text):
        path, line = self._where(lineno)
        reporter.Reporter.syntaxError(self, os.path.relpath(path), msg, line,
                                      offset, text)


def main():
    spans, joined, at = [], [], 1
    for path, text in sources():
        if not text.endswith("\n"):
            text += "\n"
        n = text.count("\n")
        spans.append((path, at, at + n - 1))
        joined.append(text)
        at += n
    n = api.check("".join(joined), "suite", _Back(spans))
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
