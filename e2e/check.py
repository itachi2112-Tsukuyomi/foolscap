"""Drives the running app in a real browser, with two people signed in at once.

Optional: needs `pip install playwright python-docx` and `playwright install chromium`.
Start the app with an empty database, then run:

    python e2e/check.py http://localhost:8000 [folder-for-screenshots]
"""

import io
import re
import sys
from pathlib import Path

import docx
from playwright.sync_api import Page, expect, sync_playwright

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None


def shot(page: Page, name: str) -> None:
    if SHOTS:
        page.screenshot(path=SHOTS / f"{name}.png")


def saved(page: Page) -> None:
    expect(page.locator(".save-status")).to_have_text("Saved")


def step(text: str) -> None:
    print("ok  ", text)


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        problems: list[str] = []

        def person(name: str) -> Page:
            page = browser.new_context(viewport={"width": 1280, "height": 800}).new_page()
            page.on("pageerror", lambda error: problems.append(f"{name}: {error}"))
            page.goto(BASE)
            if name == "Asha Rao":
                page.wait_for_selector(".demo-buttons")
                shot(page, "1-sign-in")
            page.get_by_role("button", name=name).click()
            expect(page.get_by_role("heading", name="Documents")).to_be_visible()
            return page

        asha, ben = person("Asha Rao"), person("Ben Carter")
        expect(asha.locator(".documents li")).to_have_count(2)
        shot(asha, "2-documents")
        asha.get_by_role("button", name=re.compile("Shared with me")).click()
        expect(asha.locator(".documents li")).to_have_count(1)
        step("list separates owned and shared documents")

        # Reading a document must not change it, even one that ends in a list.
        requests: list[str] = []
        ben.on("request", lambda r: requests.append(r.method))
        ben.get_by_role("link", name=re.compile("Team meeting")).click()
        expect(ben.locator(".tiptap h1")).to_have_text("Team meeting")
        ben.locator(".tiptap h1").click()
        ben.wait_for_timeout(1500)
        ben.get_by_role("button", name="Back to documents").click()
        expect(ben.get_by_role("heading", name="Documents")).to_be_visible()
        assert "PUT" not in requests, "reading a document saved it"
        step("opening and clicking in a document does not save it")

        # Create, rename, format.
        asha.get_by_role("button", name="New document").click()
        name = asha.get_by_label("Document name")
        name.click()
        name.fill("Hiring brief")
        name.press("Enter")
        text = asha.locator(".tiptap")
        text.click()
        asha.get_by_label("Text style").select_option("2")
        asha.keyboard.type("What we need")
        asha.keyboard.press("Enter")
        for label, word in [("Bold", "bold"), ("Italic", "italic"), ("Underline", "underlined")]:
            asha.get_by_role("button", name=label, exact=True).click()
            asha.keyboard.type(word)
            asha.get_by_role("button", name=label, exact=True).click()
            asha.keyboard.type(" ")
        asha.keyboard.press("Enter")
        asha.get_by_role("button", name="Bulleted list").click()
        asha.keyboard.type("first")
        asha.keyboard.press("Enter")
        asha.keyboard.type("second")
        asha.keyboard.press("Enter")
        asha.keyboard.press("Enter")
        asha.get_by_role("button", name="Numbered list").click()
        asha.keyboard.type("one")
        asha.keyboard.press("Enter")
        asha.keyboard.press("Enter")
        asha.keyboard.type("See https://example.com/a for more")
        saved(asha)
        asha.reload()

        def check_formatting(page: Page) -> None:
            expect(page.locator(".tiptap h2")).to_have_text("What we need")
            expect(page.locator(".tiptap strong")).to_have_text("bold")
            expect(page.locator(".tiptap em")).to_have_text("italic")
            expect(page.locator(".tiptap u")).to_have_text("underlined")
            expect(page.locator(".tiptap ul li")).to_have_count(2)
            expect(page.locator(".tiptap ol li")).to_have_count(1)
            expect(page.locator(".tiptap a")).to_have_attribute("href", "https://example.com/a")

        check_formatting(asha)
        expect(asha.get_by_label("Document name")).to_have_value("Hiring brief")
        step("name and formatting survive a reload")

        # Share as viewer, then change to editor.
        url = asha.url
        ben.goto(url)
        expect(ben.get_by_text("does not exist or is not shared")).to_be_visible()
        asha.get_by_role("button", name="Share").click()
        dialog = asha.get_by_role("dialog")
        dialog.get_by_label("Email address").fill("nobody@example.com")
        dialog.get_by_role("button", name="Share", exact=True).click()
        expect(dialog.get_by_role("alert")).to_contain_text("No account uses")
        dialog.get_by_role("button", name="ben@example.com").click()
        dialog.get_by_label("Access", exact=True).select_option("viewer")
        dialog.get_by_role("button", name="Share", exact=True).click()
        expect(dialog.get_by_text("Ben Carter")).to_be_visible()
        shot(asha, "4-share")
        ben.goto(BASE)
        ben.get_by_role("link", name=re.compile("Hiring brief.*you can view")).click()
        check_formatting(ben)
        expect(ben.get_by_text("View only")).to_be_visible()
        expect(ben.get_by_role("toolbar")).to_have_count(0)
        expect(ben.locator(".tiptap")).to_have_attribute("contenteditable", "false")
        shot(ben, "5-shared-view-only")
        step("a viewer can read but not edit")
        dialog.get_by_label("Access for Ben Carter").select_option("editor")
        expect(ben.get_by_role("toolbar")).to_be_visible(timeout=15_000)
        dialog.get_by_role("button", name="Close").click()
        step("a role change reaches the other person without a reload")

        # Ben edits; Asha sees it.
        ben.locator(".tiptap ol li").click()
        ben.keyboard.press("End")
        ben.keyboard.type(" (from Ben)")
        saved(ben)
        expect(asha.locator(".tiptap ol li")).to_have_text("one (from Ben)", timeout=15_000)
        asha.locator(".tiptap").click()
        expect(asha.get_by_role("button", name="Undo")).to_be_disabled()
        step("an editor's change appears for the owner, and Undo cannot remove it")

        # Both edit before either sees the other's change.
        def hold(route):
            return route.abort() if route.request.method == "PUT" else route.continue_()

        asha.route("**/content", hold)
        asha.locator(".tiptap h2").click()
        asha.keyboard.press("End")
        asha.keyboard.type(" ASHA")
        expect(asha.locator(".save-status")).to_have_text("Not saved, trying again")
        ben.locator(".tiptap h2").click()
        ben.keyboard.press("End")
        ben.keyboard.type(" BEN")
        saved(ben)
        asha.unroute("**/content", hold)
        expect(asha.get_by_role("alert")).to_contain_text("Ben Carter saved a newer version",
                                                          timeout=10_000)
        shot(asha, "6-conflict")
        questions: list[str] = []

        def stay(dialog):
            questions.append(dialog.message)
            dialog.dismiss()

        asha.once("dialog", stay)
        asha.go_back()
        asha.wait_for_timeout(500)
        assert len(questions) == 1, "the browser's Back button did not ask before leaving"
        expect(asha.locator(".tiptap h2")).to_have_text("What we need ASHA")
        asha.get_by_role("button", name="Save mine as a copy").click()
        expect(asha.get_by_label("Document name")).to_have_value("Hiring brief (my copy)")
        expect(asha.locator(".tiptap h2")).to_have_text("What we need ASHA")
        asha.goto(url)
        expect(asha.locator(".tiptap h2")).to_have_text("What we need BEN")
        step("lost connection, then a conflict: neither person's work is lost")

        # The save arrives but its answer does not. That is not a conflict.
        lost: list[bool] = []

        def lose_first_answer(route):
            if route.request.method == "PUT" and not lost:
                lost.append(True)
                route.fetch()
                return route.abort()
            return route.continue_()

        asha.route("**/content", lose_first_answer)
        asha.locator(".tiptap h2").click()
        asha.keyboard.press("End")
        asha.keyboard.type(" 1")
        expect(asha.locator(".save-status")).to_have_text("Not saved, trying again")
        asha.keyboard.type("2")
        saved(asha)
        expect(asha.get_by_role("alert")).to_have_count(0)
        asha.unroute("**/content", lose_first_answer)
        step("a save whose answer was lost does not conflict with itself")

        # The session ends while typing; signing in in another tab resumes saving.
        asha.context.clear_cookies()
        asha.keyboard.type("3")
        expect(asha.get_by_role("alert")).to_contain_text("You are signed out")
        with asha.context.expect_page() as opened:
            asha.get_by_role("link", name="Sign in").click()
        opened.value.get_by_role("button", name="Asha Rao").click()
        expect(opened.value.get_by_role("heading", name="Documents")).to_be_visible()
        opened.value.close()
        expect(asha.locator(".save-status")).to_have_text("Saved", timeout=10_000)
        expect(asha.get_by_role("alert")).to_have_count(0)
        asha.reload()
        expect(asha.locator(".tiptap h2")).to_have_text("What we need BEN 123")
        step("an ended session asks for sign-in and then saves the waiting edits")

        # Import.
        word = docx.Document()
        word.add_heading("Research notes", 1)
        paragraph = word.add_paragraph("People asked for ")
        paragraph.add_run("faster search").bold = True
        word.add_paragraph("Interview five teams", style="List Number")
        word.add_table(rows=1, cols=2).cell(0, 0).text = "cell"
        buffer = io.BytesIO()
        word.save(buffer)
        asha.goto(BASE)
        asha.locator("input[type=file]").set_input_files(
            {"name": "Research.docx", "mimeType": "application/octet-stream",
             "buffer": buffer.getvalue()}
        )
        expect(asha.locator(".tiptap h1")).to_have_text("Research notes")
        expect(asha.locator(".tiptap strong")).to_have_text("faster search")
        expect(asha.get_by_text("Tables were converted to plain text.")).to_be_visible()
        asha.get_by_role("button", name="Dismiss").click()
        asha.locator(".tiptap p").last.click()
        asha.keyboard.press("Control+End")
        asha.locator("input[type=file]").set_input_files(
            {"name": "more.md", "mimeType": "text/markdown", "buffer": b"## Added later\n\n- item"}
        )
        expect(asha.locator(".tiptap h2")).to_have_text("Added later")
        saved(asha)
        asha.reload()
        expect(asha.locator(".tiptap h2")).to_have_text("Added later")
        asha.locator("input[type=file]").set_input_files(
            {"name": "x.pdf", "mimeType": "application/pdf", "buffer": b"%PDF"}
        )
        expect(asha.get_by_text("not supported")).to_be_visible()
        step("Word import, Markdown inserted into a draft, unsupported file explained")

        # Leaving right after typing still saves.
        asha.locator(".tiptap h1").click()
        asha.keyboard.press("End")
        asha.keyboard.type("!")
        asha.get_by_role("button", name="Back to documents").click()
        asha.get_by_role("link", name=re.compile("^Research")).click()
        expect(asha.locator(".tiptap h1")).to_have_text("Research notes!")
        step("leaving straight after typing still saves")

        # Delete while the other person has it open.
        asha.goto(BASE)
        asha.get_by_role("button", name="Delete Hiring brief", exact=True).click()
        asha.get_by_role("dialog").get_by_role("button", name="Delete").click()
        expect(asha.get_by_role("link", name=re.compile("Hiring brief, |Hiring briefOwned"))
               ).to_have_count(0)
        expect(ben.get_by_text("does not exist or is not shared")).to_be_visible(timeout=15_000)
        step("deleting a shared document closes it for the other person")

        asha.get_by_role("link", name=re.compile("Launch plan")).click()
        expect(asha.locator(".tiptap h1")).to_be_visible()
        shot(asha, "3-editor")
        asha.set_viewport_size({"width": 390, "height": 844})
        overflow = asha.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert overflow <= 0, f"page is {overflow}px too wide on a phone"
        shot(asha, "7-phone")
        step("fits a phone screen")

        browser.close()
        assert not problems, problems
        print("All checks passed.")


if __name__ == "__main__":
    main()
