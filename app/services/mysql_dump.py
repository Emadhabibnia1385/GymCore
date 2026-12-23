"""Read the rows of a phpMyAdmin / mysqldump file, without a MySQL server.

Only `INSERT INTO table (columns) VALUES (...), (...);` is understood, and nothing in the
file is ever executed: it is text someone else exported.
"""

from __future__ import annotations

import re

_INSERT = re.compile(r"^INSERT INTO `(\w+)` \(([^)]*)\) VALUES\s*", re.M)
_TOKEN = re.compile(r"\s*(?:'((?:[^'\\]|\\.|'')*)'|([^\s,()';]+))\s*", re.S)
_ESCAPE = re.compile(r"\\(.)|''", re.S)
_SPECIAL = {"n": "\n", "r": "\r", "t": "\t", "0": "\0", "b": "\b", "Z": "\x1a"}

Row = dict[str, str | None]


def _unescape(text: str) -> str:
    return _ESCAPE.sub(lambda m: "'" if m[1] is None else _SPECIAL.get(m[1], m[1]), text)


def rows(dump: str) -> dict[str, list[Row]]:
    """`{table: [{column: text or None}]}` for every table that has rows."""
    tables: dict[str, list[Row]] = {}
    for insert in _INSERT.finditer(dump):
        columns = re.findall(r"`(\w+)`", insert[2])
        table = tables.setdefault(insert[1], [])
        at = insert.end()
        while at < len(dump) and dump[at] == "(":
            values: list[str | None] = []
            at += 1
            while True:
                token = _TOKEN.match(dump, at)
                if token is None:
                    raise ValueError(f"unreadable value in `{insert[1]}` at offset {at}")
                quoted, bare = token[1], token[2]
                if quoted is not None:
                    values.append(_unescape(quoted))
                else:
                    values.append(None if bare.upper() == "NULL" else bare)
                at = token.end() + 1
                if dump[at - 1] == ")":
                    break
            if len(values) != len(columns):
                raise ValueError(f"wrong number of values in `{insert[1]}`")
            table.append(dict(zip(columns, values, strict=True)))
            while at < len(dump) and dump[at] in ", \r\n":
                at += 1
    return tables
