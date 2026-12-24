#!/usr/bin/env python3
"""Format UTF-8 C/C++ files while protecting multiline literals."""

import argparse
import codecs
import re
from bisect import bisect_right
from pathlib import Path

EXTENSIONS = {".c", ".cc", ".cpp", ".h", ".hpp"}
TAB_SIZE = 4
NEWLINE = re.compile(r"\r\n|\r|\n")
SPLICE = re.compile(r"\\(?:\r\n|\r|\n)")
EXTENDED_SPLICE = re.compile(r"\\[ \t\v\f]*(?:\r\n|\r|\n)")
AMBIGUOUS_SPLICE = re.compile(r"\\[ \t\v\f]+(?:\r\n|\r|\n)")
CONTINUATION = re.compile(r"\\[ \t\v\f]*\Z")
INDENT = re.compile(r"[ \t]*")
TRIGRAPH = re.compile(r"\?\?[=/'()!<>-]")

# Match a preprocessing number before interpreting apostrophes as quotes.
TOKEN = re.compile(
    r"(?P<line>//[^\r\n]*)|(?P<block>/\*)|"
    r'(?P<raw>(?:u8|u|U|L)?R")|(?P<quote>["\'])|'
    r"(?P<number>(?:[0-9]|\.[0-9])"
    r"(?:[eEpP][+-]|[\w.]|'[\w])*)|"
    r"(?P<ident>[^\W\d]\w*)|(?P<hash>\#|%:)"
)
# A raw delimiter has at most 16 characters; no spaces, parentheses or backslashes.
RAW_OPEN = re.compile(r"([^\s()\\\x00-\x1f\x7f-\U0010ffff]{0,16})\(")
# Header names use different quoting rules from ordinary C++ strings.
PP_SPACE = r"(?:[ \t\v\f]|/\*.*?\*/)*"
HEADER_NAME = r'(?:<[^>\r\n]+>|"[^"\r\n]+")'
HEADER = re.compile(
    PP_SPACE + r"(?:include_next|include|import|embed)\b" + PP_SPACE + HEADER_NAME,
    re.DOTALL,
)
HAS_HEADER = re.compile(PP_SPACE + r"\(" + PP_SPACE + HEADER_NAME, re.DOTALL)
IMPORT_HEADER = re.compile(PP_SPACE + HEADER_NAME + PP_SPACE + r";", re.DOTALL)


class FormatError(Exception):
    """The file cannot be formatted with sufficient confidence."""


class LogicalSource:
    """Remove line splices for lexing, but retain physical offset mapping."""

    def __init__(self, text, splice_pattern):
        parts = []
        self.cuts = []
        self.ends = []
        self.removed = [0]
        last = 0
        for match in splice_pattern.finditer(text):
            start, end = match.span()
            parts.append(text[last:start])
            self.cuts.append(start - self.removed[-1])
            self.ends.append(end)
            self.removed.append(self.removed[-1] + end - start)
            last = end
        parts.append(text[last:])
        self.text = "".join(parts)

    def physical(self, pos):
        return pos + self.removed[bisect_right(self.cuts, pos)]

    def logical(self, pos):
        return pos - self.removed[bisect_right(self.ends, pos)]


def protected_lines(text, starts, splice_pattern=SPLICE):
    """Return physical line numbers that must not be reformatted (zero-based)."""
    source = LogicalSource(text, splice_pattern)
    logical = source.text
    protected = set()

    def protect(start, end, multiline_only=False):
        first = bisect_right(starts, start) - 1
        last = bisect_right(starts, end - 1) - 1
        if not multiline_only or first != last:
            protected.update(range(first, last + 1))

    i = 0
    while True:
        token = TOKEN.search(logical, i)
        if token is None:
            break
        kind = token.lastgroup
        i = token.end()

        if kind == "block":
            end = logical.find("*/", i)
            if end == -1:
                raise FormatError("unterminated block comment")
            i = end + 2

        elif kind == "raw":
            # Raw string bodies use physical text: line splices inside them
            # are not removed. Match the delimiter just after the opening quote.
            quote = source.physical(i - 1)
            opening = RAW_OPEN.match(text, quote + 1)
            if opening is None:
                raise FormatError("invalid raw string delimiter")
            closing = ")" + opening.group(1) + '"'
            end = text.find(closing, opening.end())
            if end == -1:
                raise FormatError("unterminated raw string")
            end += len(closing)
            protect(source.physical(token.start()), end)
            i = source.logical(end)

        elif kind == "quote":
            quote = token.group()
            while i < len(logical):
                ch = logical[i]
                if ch in "\r\n":
                    raise FormatError("unterminated ordinary literal")
                if ch == "\\":
                    i += 2
                    continue
                i += 1
                if ch == quote:
                    break
            else:
                raise FormatError("unterminated ordinary literal")
            protect(
                source.physical(token.start()),
                source.physical(i - 1) + 1,
                multiline_only=True,
            )

        elif kind == "hash":
            header = HEADER.match(logical, i)
            if header:
                protect(
                    source.physical(token.start()),
                    source.physical(header.end() - 1) + 1,
                    multiline_only=True,
                )
                i = header.end()

        elif kind == "ident":
            name = token.group()
            header = None
            if name in ("__has_include", "__has_include_next", "__has_embed"):
                header = HAS_HEADER.match(logical, i)
            elif name == "import":
                # Header-unit imports. Only recognize the simple statement form.
                header = IMPORT_HEADER.match(logical, i)
            if header:
                protect(
                    source.physical(token.start()),
                    source.physical(header.end() - 1) + 1,
                    multiline_only=True,
                )
                i = header.end()

        # Line comments, identifiers and pp-numbers are consumed by TOKEN.

    return protected


def format_text(text, tab_size=TAB_SIZE):
    if "\x00" in text:
        raise FormatError("NUL byte found; possibly not a text file")
    # Legacy trigraphs can change tokenization before line splicing.
    # Skip conservatively rather than guessing the project's language mode.
    if TRIGRAPH.search(text):
        raise FormatError("possible legacy trigraph; skipped for safety")

    newlines = list(NEWLINE.finditer(text))
    starts = [0] + [m.end() for m in newlines]
    protected = protected_lines(text, starts)
    if AMBIGUOUS_SPLICE.search(text):
        # C++23 and some compilers accept whitespace before a spliced newline.
        # Protect literals under both interpretations, or skip if uncertain.
        protected.update(protected_lines(text, starts, EXTENDED_SPLICE))
    result = []

    for n, start in enumerate(starts):
        if n < len(newlines):
            end = newlines[n].start()
            # Normalize every existing line ending, including protected lines.
            newline = "\n"
        else:
            end = len(text)
            newline = ""
        line = text[start:end]

        if n not in protected and not CONTINUATION.search(line):
            line = line.rstrip(" \t")
            indent = INDENT.match(line).group()
            line = indent.expandtabs(tab_size) + line[len(indent) :]
        elif n not in protected:
            # Keep trailing whitespace after a backslash intact: removing it
            # may introduce a line splice in some language modes.
            indent = INDENT.match(line).group()
            line = indent.expandtabs(tab_size) + line[len(indent) :]

        result.extend((line, newline))

    return "".join(result)


def format_file(path, tab_size=TAB_SIZE, dry_run=False):
    original = path.read_bytes()
    text = original.decode("utf-8-sig")
    formatted = codecs.BOM_UTF8 + format_text(text, tab_size).encode("utf-8")
    if original == formatted:
        return False
    if not dry_run:
        path.write_bytes(formatted)
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Format UTF-8 C/C++ source files recursively."
    )
    parser.add_argument(
        "--tab-size", type=int, default=TAB_SIZE, help="Tab width (default: 4)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Report changes without writing files"
    )
    args = parser.parse_args()
    if args.tab_size <= 0:
        parser.error("--tab-size must be positive")

    root = Path.cwd()
    changed = unchanged = skipped = failed = 0
    print("扫描目录:", root)
    for path in root.rglob("*"):
        if (
            path.suffix.lower() not in EXTENSIONS
            or path.is_symlink()
            or not path.is_file()
        ):
            continue
        relative = path.relative_to(root)
        try:
            if format_file(path, args.tab_size, args.dry_run):
                changed += 1
                print("[待修改]" if args.dry_run else "[已修改]", relative)
            else:
                unchanged += 1
                print("[无变化]", relative)
        except (UnicodeDecodeError, FormatError) as exc:
            skipped += 1
            print("[已跳过]", relative, "-", exc)
        except OSError as exc:
            failed += 1
            print("[处理失败]", relative, "-", exc)

    print("-" * 60)
    print(
        f"总计: {changed + unchanged + skipped + failed}, "
        f"{'待修改' if args.dry_run else '已修改'}: {changed}, "
        f"无变化: {unchanged}, 跳过: {skipped}, 失败: {failed}"
    )
    return 1 if skipped or failed else 0


if __name__ == "__main__":
    main()
