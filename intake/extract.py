"""Turns one uploaded file into Markdown, page by page. Uploaded files are untrusted."""

import hashlib
import io
import os
import stat
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

TYPES = {".pdf", ".md", ".txt"}
MAX_BYTES = 25_000_000
MAX_PAGES = 500
MAX_CHARS = 5_000_000


class IntakeError(Exception):
    """The file can't be taken in; the message is for the student."""


@dataclass(frozen=True)
class Document:
    name: str
    suffix: str
    data: bytes
    sha256: str
    pages: tuple[str, ...]
    hidden_pages: tuple[int, ...] = ()  # pages with text drawn invisible or nearly white

    @property
    def text(self) -> str:
        return "\n".join(self.pages)

    @property
    def markdown(self) -> str:
        """The stored text. Each page starts with a marker, so a quote can name its page."""
        parts = []
        for number, page in enumerate(self.pages, 1):
            # An upload must not be able to write its own page marker.
            body = page.replace("<!-- page", "&lt;!-- page").strip()
            parts.append(f"<!-- page {number} -->\n\n{body}\n")
        return "\n".join(parts)


def read_upload(path: Path) -> bytes:
    """Read a regular file once, so the bytes that are hashed are the bytes that are stored."""
    try:
        if path.is_symlink():
            raise IntakeError("The file is a symbolic link. Add the real file.")
        # O_NONBLOCK so a named pipe can't hang the open; O_NOFOLLOW closes the race after is_symlink.
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        with os.fdopen(os.open(path, flags), "rb") as file:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                raise IntakeError("That is not a regular file.")
            data = file.read(MAX_BYTES + 1)
    except OSError as error:
        raise IntakeError(f"The file can't be read: {error.strerror or error}.") from error
    if len(data) > MAX_BYTES:
        raise IntakeError(f"The file is larger than {MAX_BYTES // 1_000_000} MB.")
    return data


class _HiddenText:
    """Watches a page's drawing commands for text that a person can't see.

    It is a warning sign only: white text on a dark box is visible, and a scan's OCR layer is invisible on purpose.
    """

    def __init__(self) -> None:
        self.state = (0, False)  # render mode, nearly white fill
        self.stack: list[tuple[int, bool]] = []
        self.found = False

    def __call__(self, operator, operands, cm, tm) -> None:
        mode, white = self.state
        if operator == b"q":
            self.stack.append(self.state)
        elif operator == b"Q" and self.stack:
            self.state = self.stack.pop()
        elif operator == b"Tr" and operands:
            self.state = (int(operands[0]), white)
        elif operator in (b"g", b"rg") and operands:
            self.state = (mode, all(float(v) >= 0.95 for v in operands))
        elif operator == b"k" and operands:
            self.state = (mode, all(float(v) <= 0.05 for v in operands))
        elif operator in (b"Tj", b"TJ", b"'", b'"') and (mode in (3, 7) or white):
            self.found = True


def _pdf(data: bytes) -> tuple[list[str], list[int]]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise IntakeError("The PDF has a password.")
        if len(reader.pages) > MAX_PAGES:
            raise IntakeError(f"The PDF has more than {MAX_PAGES} pages.")
        pages, hidden, total = [], [], 0
        for number, page in enumerate(reader.pages, 1):
            watch = _HiddenText()
            text = page.extract_text(visitor_operand_before=watch) or ""
            total += len(text)
            if total > MAX_CHARS:
                raise IntakeError("The PDF holds too much text.")
            pages.append(text)
            if watch.found:
                hidden.append(number)
        return pages, hidden
    except IntakeError:
        raise
    except Exception as error:  # a malformed PDF can raise almost anything
        raise IntakeError(f"The PDF can't be read ({type(error).__name__}).") from error


def extract(path: Path) -> Document:
    suffix = path.suffix.lower()
    if suffix not in TYPES:
        raise IntakeError(f"Only {', '.join(sorted(TYPES))} files can be added.")
    data = read_upload(path)
    hidden: list[int] = []
    if suffix == ".pdf":
        pages, hidden = _pdf(data)
    else:
        text = data.decode("utf-8-sig", errors="replace")  # bad bytes become U+FFFD, which the checks report
        if len(text) > MAX_CHARS:
            raise IntakeError("The file holds too much text.")
        pages = [text]
    return Document(path.name, suffix, data, hashlib.sha256(data).hexdigest(), tuple(pages), tuple(hidden))
