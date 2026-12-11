from app.models.literature import Literature
from app.models.monitoring import Study
from app.models.writing import DocumentType, DocumentVersion, Protocol, ReviewStatus
from conftest import auth


def test_study_search_and_dashboard_trend_respect_scope(environment):
    client, factory, tokens, _ = environment
    with factory() as db:
        db.get(Study, 1).protocol_id = "SEARCH-101"
        db.get(Study, 2).protocol_id = "SEARCH-102"
        db.commit()

    result = client.get("/api/studies", params={"search": "SEARCH-10"}, headers=auth(tokens))
    assert result.status_code == 200
    assert [row["protocol_id"] for row in result.json()] == ["SEARCH-101"]

    result = client.get("/api/dashboard/trend", params={"days": 30}, headers=auth(tokens))
    assert result.status_code == 200
    assert len(result.json()) == 30
    assert sum(row["studies"] for row in result.json()) == 1


def test_original_literature_is_scoped_to_its_notebook(environment):
    client, factory, tokens, directory = environment
    path = directory / "literature.pdf"
    path.write_bytes(b"%PDF-1.7\n")
    with factory() as db:
        db.add(Literature(id=4, notebook_id=1, title="Reference", file_path=str(path)))
        db.commit()

    result = client.get("/api/notebooks/1/literature/4/file", headers=auth(tokens))
    assert result.status_code == 200
    assert result.content == b"%PDF-1.7\n"
    assert client.get("/api/notebooks/1/literature/4/file", headers=auth(tokens, 3)).status_code == 403


def test_editing_draft_respects_review_and_notebook_scope(environment):
    client, factory, tokens, _ = environment
    with factory() as db:
        db.add(Protocol(id=1, notebook_id=2, title="Protocol"))
        db.add(DocumentVersion(id=1, document_type=DocumentType.protocol, document_id=1, version_number=1, content="# Draft"))
        db.commit()

    path = "/api/writing/drafts/protocol/1"
    writer = auth(tokens, 3)
    assert client.get(path, headers=writer).json() == {"id": 1, "content": "# Draft", "editable": True}
    result = client.put(path, json={"content": "# Revised"}, headers=writer)
    assert result.status_code == 200
    assert client.get(path, headers=writer).json()["content"] == "# Revised"
    assert client.get("/api/dashboard/work-queue", headers=writer).json()["recent_draft_count"] == 1

    with factory() as db:
        db.get(DocumentVersion, 1).review_status = ReviewStatus.approved
        db.commit()
    assert client.put(path, json={"content": "# Changed"}, headers=writer).status_code == 409
    assert client.get(path, headers=writer).json()["editable"] is False


def test_generated_protocol_is_available_as_an_editable_draft(environment, monkeypatch):
    from docx import Document
    from app.services import virtual_sources
    from app.services.protocol_writer import protocol_writer

    client, _, tokens, directory = environment
    template = directory / "template.docx"
    Document().save(template)
    monkeypatch.setattr(virtual_sources, "ensure_virtual_word_template", lambda kind: str(template))
    monkeypatch.setattr(protocol_writer, "generate_protocol", lambda **kwargs: {
        "notebook_id": kwargs["notebook_id"],
        "synopsis": kwargs["synopsis_text"],
        "chapters": [{"title": "目的", "content": "预先定义研究目的。"}],
        "status": "completed",
    })
    writer = auth(tokens, 3)
    result = client.post("/api/writing/protocol/generate", headers=writer,
                         json={"notebook_id": 2, "synopsis_text": "研究概要"})
    assert result.status_code == 200
    draft_id = result.json()["id"]
    path = f"/api/writing/drafts/protocol/{draft_id}"
    assert client.get(path, headers=writer).json()["content"] == "## 目的\n\n预先定义研究目的。"
    exported = client.get(path + "/word", headers=writer)
    assert exported.status_code == 200
    assert exported.content.startswith(b"PK")


def test_global_search_returns_wiki_notebook_and_page(environment, monkeypatch):
    from app.models.wiki import WikiPage
    from app.services.rag_service import rag_service

    client, factory, tokens, _ = environment
    with factory() as db:
        db.add(WikiPage(id=7, notebook_id=1, slug="outcomes", title="Outcome criteria", content="预设终点"))
        db.commit()
    monkeypatch.setattr(rag_service, "search", lambda *args, **kwargs: [])
    result = client.get("/api/search/global", headers=auth(tokens), params={"query": "Outcome", "modules": "wiki"})
    assert result.status_code == 200
    assert result.json()["results"][0]["metadata"] == {"notebook_id": 1, "page_id": 7}
