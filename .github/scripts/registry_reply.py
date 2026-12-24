"""The file registry's reply to one call, as `icp canister call` prints it, on stdin: exits 1 and prints the error
when the reply holds one. The registry answers a call it refuses with the text {"error": ...}, and icp still exits 0.

    icp canister call <registry> store_file --args-file arg -n ic | python .github/scripts/registry_reply.py
"""

import json
import re
import sys

_TEXT = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S)
_ERROR_KEY = re.compile(r'\\*"error\\*"\s*:')


def _unescape(literal):
    """A Candid text literal's content as text."""
    literal = re.sub(r"\\u\{([0-9a-fA-F]+)\}", lambda m: chr(int(m.group(1), 16)), literal)
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "r": "\r", "t": "\t"}.get(m.group(1), m.group(1)), literal)


def error_of(output):
    """The error the reply holds, or "" when it holds none."""
    parsed = False
    for literal in _TEXT.findall(output):
        try:
            reply = json.loads(_unescape(literal))
        except ValueError:
            continue
        parsed = True
        if isinstance(reply, dict) and reply.get("error"):
            return str(reply["error"])
    if not parsed and _ERROR_KEY.search(output):
        return output.strip()[-300:]
    return ""


def main():
    error = error_of(sys.stdin.read())
    if error:
        print(f"the registry refused the call: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
