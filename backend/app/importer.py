"""Turns uploaded .txt, .md and .docx files into editor content.

Markdown and Word both go through HTML, so there is one converter to maintain
instead of two.
"""

import io
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import PurePath

import mammoth
from markdown_it import MarkdownIt

from .config import MAX_TITLE_LENGTH, MAX_UPLOAD_BYTES
from .content import InvalidContent, empty_document, is_safe_link, validate_content

SUPPORTED_EXTENSIONS = (".txt", ".md", ".docx")
MAX_UNZIPPED_BYTES = 30_000_000


class ImportFailed(ValueError):
    """The message is shown to the user as is."""


@dataclass
class ImportedFile:
    title: str
    content: dict
    warnings: list[str] = field(default_factory=list)


def import_file(filename: str, data: bytes) -> ImportedFile:
    path = PurePath((filename or "").replace("\\", "/"))
    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ImportFailed("That file type is not supported. Choose a .txt, .md or .docx file.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImportFailed("That file is too large. The limit is 2 MB.")
    if not data.strip():
        raise ImportFailed("That file is empty.")

    warnings: list[str] = []
    if extension == ".txt":
        content = _plain_text_to_content(_decode(data))
    else:
        if extension == ".md":
            html = _markdown.render(_decode(data))
        else:
            html = _docx_to_html(data)
        content, warnings = html_to_content(html)

    try:
        validate_content(content)
    except InvalidContent as error:
        raise ImportFailed(f"That file could not be imported. {error}") from error
    title = path.stem.strip()[:MAX_TITLE_LENGTH] or "Imported document"
    return ImportedFile(title=title, content=content, warnings=warnings)


def _decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ["utf-16"]
    elif b"\x00" in data:
        raise ImportFailed("That file does not look like text.")
    else:
        encodings = ["utf-8-sig", "cp1252"]
    for encoding in encodings:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ImportFailed("The text in that file could not be read. Save it as UTF-8 and try again.")


def _plain_text_to_content(text: str) -> dict:
    """Blank lines separate paragraphs; single line breaks are kept."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    paragraphs = []
    for block in re.split(r"\n\s*\n", text):
        inline: list[dict] = []
        for index, line in enumerate(block.split("\n")):
            if index:
                inline.append({"type": "hardBreak"})
            if line:
                inline.append({"type": "text", "text": line})
        paragraphs.append({"type": "paragraph", "content": inline})
    return {"type": "doc", "content": paragraphs}


# html=False: raw HTML inside a Markdown file is treated as plain text.
_markdown = MarkdownIt("commonmark", {"html": False}).enable(["strikethrough", "table"])

_DOCX_STYLES = """
u => u
p[style-name='Title'] => h1:fresh
p[style-name='Subtitle'] => h2:fresh
"""


def _docx_to_html(data: bytes) -> str:
    not_word = ImportFailed("That file is not a valid Word document (.docx).")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED_BYTES:
                raise ImportFailed("That Word document is too large to import.")
            if "word/document.xml" not in archive.namelist():
                raise not_word
        return mammoth.convert_to_html(
            io.BytesIO(data),
            style_map=_DOCX_STYLES,
            # Leave the picture data out; the <img> tag still tells us one was there.
            convert_image=mammoth.images.img_element(lambda _image: {"src": ""}),
        ).value
    except ImportFailed:
        raise
    except Exception as error:  # damaged files fail in many ways inside the library
        raise not_word from error


_MARK_TAGS = {
    "strong": "bold",
    "b": "bold",
    "em": "italic",
    "i": "italic",
    "u": "underline",
    "s": "strike",
    "del": "strike",
    "code": "code",
}
_TEXTBLOCKS = {"paragraph", "heading", "codeBlock"}


def html_to_content(html: str) -> tuple[dict, list[str]]:
    converter = _HtmlToContent()
    converter.feed(html)
    converter.close()
    return converter.result()


class _HtmlToContent(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.doc: dict = {"type": "doc", "content": []}
        self.open: list[dict] = [self.doc]  # innermost open node is last
        self.marks: list[dict] = []
        self.table_depth = 0
        self.cells_in_row = 0
        self.cell_has_text = False
        self.cell_needs_space = False
        self.found: set[str] = set()

    # Opening and closing nodes

    def _push(self, node: dict) -> None:
        self._close_textblock()
        self.open[-1].setdefault("content", []).append(node)
        self.open.append(node)

    def _close_textblock(self) -> None:
        if self.open[-1]["type"] in _TEXTBLOCKS:
            _tidy_text(self.open.pop())

    def _close(self, *types: str) -> None:
        """Close the nearest open node of one of these types, and all inside it."""
        if not any(node["type"] in types for node in self.open[1:]):
            return
        while True:
            node = self.open.pop()
            if node["type"] in _TEXTBLOCKS:
                _tidy_text(node)
            if node["type"] in types:
                return

    def _add_inline(self, node: dict) -> None:
        if self.open[-1]["type"] not in _TEXTBLOCKS:
            self._push({"type": "paragraph"})
        self.open[-1].setdefault("content", []).append(node)

    # HTMLParser events

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.table_depth += 1
            self.found.add("table")
        elif tag == "tr":
            self._push({"type": "paragraph"})
            self.cells_in_row = 0
        elif tag in ("td", "th"):
            if self.cells_in_row:
                self._add_inline({"type": "text", "text": " | "})
            self.cells_in_row += 1
            self.cell_has_text = self.cell_needs_space = False
        elif tag in _MARK_TAGS and self.open[-1]["type"] != "codeBlock":
            self.marks.append({"type": _MARK_TAGS[tag]})
        elif tag == "a":
            href = dict(attrs).get("href")
            if is_safe_link(href):
                self.marks.append({"type": "link", "attrs": {"href": href}})
        elif tag == "img":
            self.found.add("image")
        elif tag == "br":
            if self.open[-1]["type"] == "codeBlock":
                self._add_inline({"type": "text", "text": "\n"})
            else:
                self._add_inline({"type": "hardBreak"})
        elif self.table_depth:
            # A table row becomes one line, so a new block in a cell is only a space.
            self.cell_needs_space = self.cell_has_text
        elif re.fullmatch(r"h[1-6]", tag):
            self._push({"type": "heading", "attrs": {"level": min(int(tag[1]), 3)}})
        elif tag == "p":
            self._push({"type": "paragraph"})
        elif tag == "ul":
            self._push({"type": "bulletList"})
        elif tag == "ol":
            start = dict(attrs).get("start") or ""
            self._push(
                {"type": "orderedList", "attrs": {"start": int(start) if start.isdigit() else 1}}
            )
        elif tag == "li":
            self._push({"type": "listItem"})
        elif tag == "blockquote":
            self._push({"type": "blockquote"})
        elif tag == "pre":
            self._push({"type": "codeBlock"})
        elif tag == "hr":
            self._close_textblock()
            self.open[-1].setdefault("content", []).append({"type": "horizontalRule"})

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self.table_depth = max(0, self.table_depth - 1)
        elif tag == "tr":
            self._close("paragraph")
        elif tag in _MARK_TAGS or tag == "a":
            wanted = _MARK_TAGS.get(tag, "link")
            for index in range(len(self.marks) - 1, -1, -1):
                if self.marks[index]["type"] == wanted:
                    del self.marks[index]
                    break
        elif self.table_depth:
            pass
        elif tag == "p" or re.fullmatch(r"h[1-6]", tag) or tag == "pre":
            self._close_textblock()
        elif tag == "ul":
            self._close("bulletList")
        elif tag == "ol":
            self._close("orderedList")
        elif tag == "li":
            self._close("listItem")
        elif tag == "blockquote":
            self._close("blockquote")

    def handle_data(self, data: str) -> None:
        in_textblock = self.open[-1]["type"] in _TEXTBLOCKS
        if self.open[-1]["type"] == "codeBlock":
            self._add_inline({"type": "text", "text": data})
            return
        data = re.sub(r"[ \t\r\n]+", " ", data)
        if not data or (data == " " and not in_textblock):
            return
        if self.table_depth and data != " ":
            if self.cell_needs_space:
                self._add_inline({"type": "text", "text": " "})
                self.cell_needs_space = False
            self.cell_has_text = True
        node: dict = {"type": "text", "text": data}
        marks = {mark["type"]: mark for mark in self.marks}
        if "code" in marks:  # the editor does not combine code with other formatting
            marks = {"code": marks["code"]}
        if marks:
            node["marks"] = list(marks.values())
        self._add_inline(node)

    # Finishing up

    def result(self) -> tuple[dict, list[str]]:
        self._close_textblock()
        _repair(self.doc)
        warnings = []
        if "table" in self.found:
            warnings.append("Tables were converted to plain text.")
        if "image" in self.found:
            warnings.append("Images were left out.")
        return (self.doc if self.doc.get("content") else empty_document()), warnings


def _tidy_text(block: dict) -> None:
    """Join neighbouring runs with the same marks and trim the ends."""
    joined: list[dict] = []
    for node in block.get("content", []):
        previous = joined[-1] if joined else None
        if (
            previous
            and node["type"] == previous["type"] == "text"
            and node.get("marks") == previous.get("marks")
        ):
            previous["text"] += node["text"]
        else:
            joined.append(node)
    if joined and joined[0]["type"] == "text" and block["type"] != "codeBlock":
        joined[0]["text"] = joined[0]["text"].lstrip()
    if joined and joined[-1]["type"] == "text":
        joined[-1]["text"] = joined[-1]["text"].rstrip()
    block["content"] = [n for n in joined if n["type"] != "text" or n["text"]]


def _repair(node: dict) -> None:
    """Drop empty containers and give every list item its leading paragraph."""
    kept = []
    for child in node.get("content", []):
        if child["type"] in ("bulletList", "orderedList", "listItem", "blockquote"):
            _repair(child)
            if child["type"] == "listItem":
                items = child["content"]
                if not items or items[0]["type"] != "paragraph":
                    items.insert(0, {"type": "paragraph"})
            elif not child["content"]:
                continue
        kept.append(child)
    node["content"] = kept
