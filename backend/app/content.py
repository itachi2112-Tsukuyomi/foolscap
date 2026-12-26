"""The document format: TipTap / ProseMirror JSON.

The browser sends document content as JSON, and we store it as sent. This module
is the gate: it accepts only the node types the editor can display, so a broken or
hostile client cannot store something that later fails to open for other people.
"""

import json

from .config import MAX_CONTENT_BYTES

BLOCKS = {
    "paragraph",
    "heading",
    "bulletList",
    "orderedList",
    "blockquote",
    "codeBlock",
    "horizontalRule",
}
INLINE = {"text", "hardBreak"}
MARKS = {"bold", "italic", "underline", "strike", "code", "link"}

ALLOWED_CHILDREN = {
    "doc": BLOCKS,
    "blockquote": BLOCKS,
    "listItem": BLOCKS,
    "bulletList": {"listItem"},
    "orderedList": {"listItem"},
    "paragraph": INLINE,
    "heading": INLINE,
    "codeBlock": {"text"},
    "horizontalRule": set(),
    "hardBreak": set(),
}
NEEDS_CHILDREN = {"doc", "blockquote", "listItem", "bulletList", "orderedList"}
MAX_DEPTH = 40
SAFE_LINK_PREFIXES = ("http://", "https://", "mailto:")


class InvalidContent(ValueError):
    pass


def empty_document() -> dict:
    return {"type": "doc", "content": [{"type": "paragraph"}]}


def is_safe_link(href: object) -> bool:
    return isinstance(href, str) and href.strip().lower().startswith(SAFE_LINK_PREFIXES)


def validate_content(content: object) -> None:
    """Raise InvalidContent unless `content` is a document the editor can open."""
    if not isinstance(content, dict) or content.get("type") != "doc":
        raise InvalidContent("Document content must be a 'doc' node.")
    if len(json.dumps(content).encode()) > MAX_CONTENT_BYTES:
        raise InvalidContent("This document is too large to save (limit 1 MB).")
    try:
        json.dumps(content, ensure_ascii=False).encode()
    except UnicodeEncodeError as error:
        # Half an emoji, for example. It could be stored but never sent back.
        raise InvalidContent("The text contains a damaged character.") from error

    # An explicit stack, so deep nesting cannot exhaust Python's call stack.
    stack: list[tuple[dict, int]] = [(content, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > MAX_DEPTH:
            raise InvalidContent("Document content is nested too deeply.")
        node_type = node["type"]

        if node_type == "text":
            if not isinstance(node.get("text"), str) or not node["text"]:
                raise InvalidContent("Text nodes must contain text.")
            _validate_marks(node.get("marks", []))
            continue

        if node_type == "heading":
            attrs = node.get("attrs")
            if not isinstance(attrs, dict) or attrs.get("level") not in (1, 2, 3):
                raise InvalidContent("Headings must be level 1, 2 or 3.")

        children = node.get("content", [])
        if not isinstance(children, list):
            raise InvalidContent("Node content must be a list.")
        if node_type in NEEDS_CHILDREN and not children:
            raise InvalidContent(f"'{node_type}' cannot be empty.")
        for child in children:
            child_type = child.get("type") if isinstance(child, dict) else None
            if not isinstance(child_type, str) or child_type not in ALLOWED_CHILDREN[node_type]:
                raise InvalidContent(f"'{child_type}' is not allowed inside '{node_type}'.")
            stack.append((child, depth + 1))
        if node_type == "listItem" and children[0]["type"] != "paragraph":
            raise InvalidContent("List items must start with a paragraph.")


def _validate_marks(marks: object) -> None:
    if not isinstance(marks, list):
        raise InvalidContent("Marks must be a list.")
    for mark in marks:
        mark_type = mark.get("type") if isinstance(mark, dict) else None
        if not isinstance(mark_type, str) or mark_type not in MARKS:
            raise InvalidContent(f"Unknown formatting '{mark_type}'.")
        if mark_type == "link":
            attrs = mark.get("attrs")
            if not isinstance(attrs, dict) or not is_safe_link(attrs.get("href")):
                raise InvalidContent("Links must start with http://, https:// or mailto:.")
