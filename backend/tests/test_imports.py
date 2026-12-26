import io

import docx
import pytest

from app.content import validate_content
from app.importer import html_to_content


def upload(client, name: str, data: bytes, path: str = "/api/imports/document"):
    return client.post(path, files={"file": (name, data)})


def outline(node: dict) -> list:
    """A short form that is easy to compare: ['heading', 'Plan'] and so on."""
    if node["type"] == "text":
        marks = "+".join(sorted(m["type"] for m in node.get("marks", [])))
        return f"{node['text']}<{marks}>" if marks else node["text"]
    return [node["type"], *(outline(child) for child in node.get("content", []))]


def body(response) -> list:
    return [outline(node) for node in response.json()["content"]["content"]]


def test_markdown_becomes_a_formatted_document_owned_by_the_uploader(asha):
    text = (
        "# Plan\n\nSome **bold** and *italic*\ntext with `code`.\n\n"
        "- one\n- two\n  1. nested\n\n> quote\n\n```\na\n  b\n```\n\n<script>x</script>\n"
    )
    response = upload(asha, "road map.md", text.encode())
    assert response.status_code == 201
    assert response.json()["title"] == "road map"
    assert response.json()["role"] == "owner"
    assert body(response) == [
        ["heading", "Plan"],
        ["paragraph", "Some ", "bold<bold>", " and ", "italic<italic>", " text with ",
         "code<code>", "."],
        ["bulletList",
         ["listItem", ["paragraph", "one"]],
         ["listItem", ["paragraph", "two"],
          ["orderedList", ["listItem", ["paragraph", "nested"]]]]],
        ["blockquote", ["paragraph", "quote"]],
        ["codeBlock", "a\n  b"],
        ["paragraph", "<script>x</script>"],
    ]


def test_word_document_keeps_its_structure(asha):
    word = docx.Document()
    word.add_heading("Quarterly review", 1)
    paragraph = word.add_paragraph("Sales were ")
    paragraph.add_run("strong").bold = True
    paragraph.add_run(" and ")
    paragraph.add_run("steady").underline = True
    word.add_paragraph("First", style="List Bullet")
    word.add_paragraph("Second", style="List Number")
    table = word.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "North", "42"
    file = io.BytesIO()
    word.save(file)

    response = upload(asha, "Review.DOCX", file.getvalue())
    assert response.status_code == 201
    assert body(response) == [
        ["heading", "Quarterly review"],
        ["paragraph", "Sales were ", "strong<bold>", " and ", "steady<underline>"],
        ["bulletList", ["listItem", ["paragraph", "First"]]],
        ["orderedList", ["listItem", ["paragraph", "Second"]]],
        ["paragraph", "North | 42"],
    ]
    assert response.json()["warnings"] == ["Tables were converted to plain text."]


def test_blocks_inside_a_table_cell_do_not_run_together():
    content, _warnings = html_to_content(
        "<table><tr><td><p>Alpha</p><p><b>Beta</b></p></td>"
        "<td><ul><li>one</li><li>two</li></ul></td></tr></table>"
    )
    assert outline(content) == [
        "doc", ["paragraph", "Alpha ", "Beta<bold>", " | one two"]
    ]


def test_plain_text_keeps_paragraphs_and_line_breaks(asha):
    response = upload(asha, "notes.txt", "Caf\u00e9\r\nline two\r\n\r\nNext".encode())
    assert body(response) == [["paragraph", "Caf\u00e9", ["hardBreak"], "line two"],
                              ["paragraph", "Next"]]


def test_converting_for_an_open_draft_saves_nothing(asha):
    before = len(asha.get("/api/documents").json())
    response = upload(asha, "a.txt", b"hello", "/api/imports/content")
    assert body(response) == [["paragraph", "hello"]]
    assert len(asha.get("/api/documents").json()) == before


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    [
        ("report.pdf", b"%PDF", "not supported"),
        ("empty.txt", b"  \n", "empty"),
        ("fake.docx", b"this is not a zip file", "not a valid Word document"),
        ("binary.txt", b"\x00\x01\x02", "does not look like text"),
        ("big.txt", b"x" * 2_000_001, "too large"),
    ],
)
def test_bad_files_are_refused_with_a_reason(asha, name, data, expected):
    response = upload(asha, name, data)
    assert response.status_code == 422
    assert expected in response.json()["detail"]


@pytest.mark.parametrize(
    "html",
    [
        "<ul></ul>",
        "<ul><li><h1>Title in a list</h1></li></ul>",
        "<blockquote></blockquote>text",
        "</p></ul>text<b>unclosed",
        "<table><tr><td><ul><li>a</li></ul></td><td>b</td></tr></table>",
        "<p><a href='javascript:x'>bad link</a><img src=''></p>",
    ],
)
def test_untidy_html_never_produces_a_document_we_would_refuse(html):
    content, _warnings = html_to_content(html)
    validate_content(content)
