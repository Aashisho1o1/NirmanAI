import io

import pytest
from docx import Document
from fastapi.testclient import TestClient
from fpdf import FPDF

SOFTENER = "sam_gov:a1f3"  # bundled fixture with rfp_ref softener_nas_fallon


@pytest.fixture
def client(fresh_db, monkeypatch):
    for key in ("SAM_API_KEY", "HIGHERGOV_API_KEY", "REDUCTO_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    from backend.main import app
    with TestClient(app) as c:
        yield c


def pdf_bytes(lines: list[str]) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def test_bundled_rfp_to_edited_draft_to_exports(client):
    plan = client.post("/api/rfp/analyze", data={"opportunity_id": SOFTENER}).json()
    assert plan["extraction_mode"] == "heuristic" and plan["parser"] == "bundled_text"
    assert plan["required_proposal_sections"] and all(s["citation"]["verified"] for s in plan["required_proposal_sections"])

    plan["required_proposal_sections"][0]["include"] = False
    draft = client.post("/api/proposals", json=plan).json()
    assert draft["generation_mode"] == "template" and draft["profile_id"] == "apex"
    assert plan["required_proposal_sections"][0]["key"] not in {s["key"] for s in draft["sections"]}

    target = next(s for s in draft["sections"] if s["needs_input"])
    edited = client.patch(f"/api/proposals/{draft['id']}/sections/{target['key']}", json={"markdown": "Filled in by a human."}).json()
    assert edited["revision"] == 2
    assert next(s for s in edited["sections"] if s["key"] == target["key"])["needs_input"] == []
    assert client.get(f"/api/proposals/{draft['id']}").json()["revision"] == 2

    md = client.get(f"/api/proposals/{draft['id']}/export/md")
    assert md.status_code == 200 and "Filled in by a human." in md.text
    docx = client.get(f"/api/proposals/{draft['id']}/export/docx")
    assert docx.status_code == 200 and Document(io.BytesIO(docx.content)).tables


def test_quotes_edited_in_the_browser_are_reverified(client):
    plan = client.post("/api/rfp/analyze", data={"opportunity_id": SOFTENER}).json()
    plan["evaluation_criteria"][0]["citation"] = {"quote": "Price is the only factor that matters here", "page": 1, "verified": True}
    draft = client.post("/api/proposals", json=plan).json()
    assert draft["plan"]["evaluation_criteria"][0]["citation"]["verified"] is False


def test_uploaded_pdf_is_parsed_and_analyzed(client):
    pdf = pdf_bytes([
        "SECTION L - INSTRUCTIONS TO OFFERORS",
        "Volume I - Technical Approach. Not to exceed 10 pages.",
        "Volume II - Past Performance. Not to exceed 5 pages.",
        "Volume III - Price Proposal.",
        "SECTION M - EVALUATION FACTORS FOR AWARD",
        "Award will be made on a best value basis. Technical Approach is more important than Past Performance.",
        "The Contractor shall provide a performance bond of 100 percent of the contract price.",
    ] * 2)
    resp = client.post("/api/rfp/analyze", data={"opportunity_id": "sam_gov:b7c2"},
                       files={"file": ("sprinkler.pdf", pdf, "application/pdf")})
    assert resp.status_code == 200, resp.text
    plan = resp.json()
    assert plan["parser"] == "local" and plan["document_name"] == "sprinkler.pdf"
    assert any("Technical" in s["title"] for s in plan["required_proposal_sections"])


@pytest.mark.parametrize("payload,status", [(b"not a pdf", 415), (pdf_bytes([""]), 422)])
def test_bad_uploads_are_rejected_with_a_reason(client, payload, status):
    resp = client.post("/api/rfp/analyze", data={"opportunity_id": SOFTENER}, files={"file": ("x.pdf", payload, "application/pdf")})
    assert resp.status_code == status and resp.json()["detail"]


def test_opportunity_without_rfp_asks_for_upload(client):
    resp = client.post("/api/rfp/analyze", data={"opportunity_id": "sam_gov:b7c2"})
    assert resp.status_code == 404 and "Upload" in resp.json()["detail"]


def test_proposal_requires_an_analyzed_rfp(client):
    plan = client.post("/api/rfp/analyze", data={"opportunity_id": SOFTENER}).json()
    plan["opportunity_id"] = "sam_gov:b7c2"
    assert client.post("/api/proposals", json=plan).status_code == 404


def test_unknown_export_format_is_404(client):
    plan = client.post("/api/rfp/analyze", data={"opportunity_id": SOFTENER}).json()
    draft = client.post("/api/proposals", json=plan).json()
    assert client.get(f"/api/proposals/{draft['id']}/export/pdf").status_code == 404


def test_fresh_draft_never_claims_a_requirement_is_covered(client):
    client.put("/api/profiles/active/brightgrid")
    plan = client.post("/api/rfp/analyze", data={"opportunity_id": "sam_gov:c9d4"}).json()
    draft = client.post("/api/proposals", json=plan).json()
    requirement_rows = [r for r in draft["compliance"] if (r["criterion"].startswith("R0") or r["criterion"].startswith("R1")) and ":" in r["criterion"]]
    assert len(requirement_rows) == len(plan["mandatory_requirements"]) > 0
    assert {r["status"] for r in requirement_rows} == {"needs_input"}
    bond = next(r for r in requirement_rows if "payment bonds" in r["criterion"])
    assert bond["evidence"] == ["Bonding capacity $1,500,000"]
