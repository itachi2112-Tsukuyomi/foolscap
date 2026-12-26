import json

import pytest

RICH = {
    "type": "doc",
    "content": [
        {
            "type": "heading",
            "attrs": {"level": 2},
            "content": [{"type": "text", "text": "Plan"}],
        },
        {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "Bold", "marks": [{"type": "bold"}]},
                {"type": "text", "text": " and "},
                {
                    "type": "text",
                    "text": "both",
                    "marks": [{"type": "italic"}, {"type": "underline"}],
                },
            ],
        },
        {
            "type": "orderedList",
            "attrs": {"start": 1},
            "content": [
                {
                    "type": "listItem",
                    "content": [
                        {"type": "paragraph", "content": [{"type": "text", "text": "One"}]}
                    ],
                }
            ],
        },
    ],
}


def new_document(client, **body) -> dict:
    response = client.post("/api/documents", json=body)
    assert response.status_code == 201
    return response.json()


def save(client, document: dict, content: dict, base_revision: int | None = None):
    # json.dumps, unlike the client's own encoder, can also send damaged characters.
    body = {"content": content, "base_revision": base_revision or document["revision"]}
    return client.put(
        f"/api/documents/{document['id']}/content",
        content=json.dumps(body),
        headers={"Content-Type": "application/json"},
    )


def share(client, document: dict, email: str, role: str):
    return client.put(f"/api/documents/{document['id']}/shares", json={"email": email, "role": role})


# Signing in


def test_wrong_password_and_missing_session_are_refused(anonymous):
    body = {"email": "asha@example.com", "password": "wrong"}
    assert anonymous.post("/api/auth/login", json=body).status_code == 401
    assert anonymous.get("/api/documents").status_code == 401


def test_a_forged_session_cookie_is_refused(anonymous):
    anonymous.cookies.set("foolscap_session", "some-user-id.fake.signature")
    assert anonymous.get("/api/auth/me").status_code == 401


# Create, rename, edit, reopen


def test_formatting_survives_save_and_reopen(asha):
    document = new_document(asha)
    assert save(asha, document, RICH).status_code == 200
    reopened = asha.get(f"/api/documents/{document['id']}").json()
    assert reopened["content"] == RICH
    assert reopened["revision"] == 2


def test_rename(asha):
    document = new_document(asha)
    url = f"/api/documents/{document['id']}/title"
    assert asha.put(url, json={"title": "  Budget  "}).json()["title"] == "Budget"
    for bad_title in ("   ", "x" * 201):
        assert asha.put(url, json={"title": bad_title}).status_code == 422


@pytest.mark.parametrize(
    "content",
    [
        {"type": "paragraph"},
        {"type": "doc", "content": []},
        {"type": "doc", "content": [{"type": "iframe"}]},
        {"type": "doc", "content": [{"type": "listItem", "content": [{"type": "paragraph"}]}]},
        {"type": "doc", "content": [{"type": "heading", "attrs": {"level": 9}}]},
        {"type": "doc", "content": [{"type": ["paragraph"]}]},
        {
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {
                            "type": "text",
                            "text": "click",
                            "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}],
                        }
                    ],
                }
            ],
        },
        {
            "type": "doc",
            "content": [{"type": "paragraph", "content": [{"type": "text", "text": "\ud83d"}]}],
        },
    ],
)
def test_content_the_editor_could_not_open_safely_is_refused(asha, content):
    document = new_document(asha)
    assert save(asha, document, content).status_code == 422
    assert asha.get(f"/api/documents/{document['id']}").json()["revision"] == 1


def test_a_stale_save_is_refused_instead_of_overwriting(asha, ben):
    document = new_document(asha)
    share(asha, document, "ben@example.com", "editor")
    assert save(ben, document, RICH, base_revision=1).status_code == 200

    refused = save(asha, document, {"type": "doc", "content": [{"type": "paragraph"}]}, 1)
    assert refused.status_code == 409
    assert "Ben Carter" in refused.json()["detail"]
    assert asha.get(f"/api/documents/{document['id']}").json()["content"] == RICH


def test_repeating_a_save_whose_answer_was_lost_is_not_a_conflict(asha):
    document = new_document(asha)
    assert save(asha, document, RICH, base_revision=1).json()["revision"] == 2
    repeated = save(asha, document, RICH, base_revision=1)
    assert repeated.status_code == 200
    assert repeated.json()["revision"] == 2


# Sharing


def test_sharing_walks_through_every_level_of_access(asha, ben):
    document = new_document(asha, title="Secret")
    url = f"/api/documents/{document['id']}"

    # No access: the document looks as if it does not exist.
    assert ben.get(url).status_code == 404
    assert save(ben, document, RICH).status_code == 404

    # Viewer: can read, cannot change.
    assert share(asha, document, "BEN@example.com ", "viewer").status_code == 200
    assert ben.get(url).json()["role"] == "viewer"
    assert save(ben, document, RICH).status_code == 403
    assert ben.put(f"{url}/title", json={"title": "Mine"}).status_code == 403

    # Editor: can change, cannot manage.
    assert share(asha, document, "ben@example.com", "editor").status_code == 200
    assert save(ben, document, RICH).status_code == 200
    assert share(ben, document, "chitra@example.com", "viewer").status_code == 403
    assert ben.get(f"{url}/shares").status_code == 403
    assert ben.delete(url).status_code == 403

    # Changing a role does not add a second entry.
    shares = asha.get(f"{url}/shares").json()
    assert [(s["user"]["email"], s["role"]) for s in shares] == [("ben@example.com", "editor")]

    # Removed: access ends at once.
    assert asha.delete(f"{url}/shares/{shares[0]['user']['id']}").status_code == 204
    assert ben.get(url).status_code == 404


def test_list_separates_owned_from_shared(asha, ben, chitra):
    def roles(client):
        return {d["title"]: d["role"] for d in client.get("/api/documents").json()}

    assert roles(asha) == {"Launch plan": "owner", "Team meeting": "viewer"}
    assert roles(ben) == {"Launch plan": "editor", "Team meeting": "owner"}
    assert roles(chitra) == {"Launch plan": "viewer"}


def test_sharing_mistakes_get_a_clear_answer(asha):
    document = new_document(asha)
    unknown = share(asha, document, "nobody@example.com", "viewer")
    assert unknown.status_code == 404
    assert "nobody@example.com" in unknown.json()["detail"]
    assert share(asha, document, "asha@example.com", "viewer").status_code == 422
    assert share(asha, document, "ben@example.com", "owner").status_code == 422
    assert share(asha, document, "not an email", "viewer").status_code == 422


def test_deleting_a_shared_document_removes_it_for_everyone(asha, ben):
    plan = next(d for d in asha.get("/api/documents").json() if d["title"] == "Launch plan")
    assert asha.delete(f"/api/documents/{plan['id']}").status_code == 204
    assert ben.get(f"/api/documents/{plan['id']}").status_code == 404
    assert "Launch plan" not in [d["title"] for d in ben.get("/api/documents").json()]
