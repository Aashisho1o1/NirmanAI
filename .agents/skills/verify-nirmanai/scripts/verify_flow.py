"""Drive NirmanAI like a user in headless Chromium. Exits non-zero on the first broken step."""
import sys
from pathlib import Path

from fpdf import FPDF
from playwright.sync_api import expect, sync_playwright

BASE, OUT = sys.argv[1], Path(sys.argv[2])
EXPECTED_HTTP_ERRORS = {415}  # the deliberate non-PDF upload
steps: list[str] = []


def step(page, name: str) -> None:
    page.screenshot(path=OUT / f"{len(steps) + 1:02d}-{name}.png", full_page=True)
    steps.append(name)
    print(f"ok  {name}")


def make_pdf(path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in [
        "SECTION L - INSTRUCTIONS TO OFFERORS",
        "Volume I - Technical Approach. Not to exceed 10 pages.",
        "Volume II - Past Performance. Not to exceed 5 pages.",
        "Volume III - Price Proposal.",
        "SECTION M - EVALUATION FACTORS FOR AWARD",
        "Award will be made on a best value basis. Technical Approach is more important than Past Performance.",
        "The Contractor shall provide a performance bond of 100 percent of the contract price.",
    ] * 2:
        pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def main() -> None:
    problems: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
        page.on("pageerror", lambda e: problems.append(f"page error: {e}"))
        page.on("response", lambda r: "/api/" in r.url and r.status >= 400 and r.status not in EXPECTED_HTTP_ERRORS
                and problems.append(f"HTTP {r.status} {r.url}"))
        page.set_default_timeout(15_000)

        # About Us: edit and save the active profile
        page.goto(BASE + "/#profile")
        expect(page.get_by_text("Apex Mechanical").first).to_be_visible()
        crew = page.get_by_test_id("crew-size")
        crew.fill("21")
        page.get_by_test_id("save-profile").click()
        expect(page.get_by_test_id("save-status")).to_contain_text("Saved")
        step(page, "profile-saved")

        # Step 1: ranked results, yield bar, sample-data labels
        page.get_by_test_id("tab-discover").click()
        page.get_by_test_id("search-button").click()
        rows = page.get_by_test_id("result-row")
        expect(rows.first).to_be_visible()
        expect(page.get_by_test_id("yield-card")).to_have_count(3)
        assert "Strong Fit" in page.get_by_test_id("tier-pill").first.inner_text()
        badges = set(page.get_by_test_id("origin-badge").all_inner_texts())
        assert badges == {"Sample data"}, badges
        apex_top = rows.first.get_attribute("data-opportunity-id")
        step(page, "discover-apex")

        # Switching company re-ranks
        page.get_by_test_id("profile-switcher-brightgrid").click()
        expect(rows.first).not_to_have_attribute("data-opportunity-id", apex_top)
        assert "LED" in rows.first.inner_text() or "Lighting" in rows.first.inner_text(), rows.first.inner_text()
        step(page, "discover-brightgrid")

        # Auto-fill narrows the search
        before = rows.count()
        page.get_by_test_id("autofill-button").click()
        expect(rows.first).to_be_visible()
        page.wait_for_load_state("networkidle")
        assert rows.count() <= before
        step(page, "autofill")

        # Fit breakdown and pick (VA LED retrofit has a bundled sample RFP)
        page.locator('[data-testid="result-row"][data-opportunity-id="sam_gov:c9d4"]').click()
        expect(page.get_by_test_id("fit-breakdown")).to_be_visible()
        step(page, "fit-breakdown")
        page.get_by_test_id("pick-bid").click()

        # Step 2: bundled sample RFP -> criteria review
        page.get_by_test_id("use-sample-rfp").click()
        expect(page.get_by_test_id("generate-proposal")).to_be_visible()
        assert page.get_by_test_id("quote-verified").count() > 0
        assert page.get_by_test_id("quote-unverified").count() == 0
        checkboxes = page.get_by_test_id("section-checkbox")
        assert checkboxes.count() >= 3
        total_sections = checkboxes.count()
        checkboxes.nth(1).uncheck()
        step(page, "criteria-review")

        # Generate, edit, export
        page.get_by_test_id("generate-proposal").click()
        expect(page.get_by_test_id("compliance-table")).to_be_visible()
        expect(page.get_by_test_id("generation-mode")).to_contain_text("Template")
        sections = page.get_by_test_id("draft-section")
        assert sections.count() == total_sections - 1, (sections.count(), total_sections)
        titles = [t.split("\n")[0].strip() for t in sections.all_inner_texts()]
        assert "Relevant Experience" not in titles, titles
        step(page, "draft")

        sections.first.get_by_test_id("edit-section").click()
        page.get_by_test_id("section-editor").fill("Edited in the browser check.")
        page.get_by_test_id("save-section").click()
        expect(page.get_by_test_id("draft-revision")).to_contain_text("2")
        expect(sections.first).to_contain_text("Edited in the browser check.")
        step(page, "edited")

        for testid, ext in (("export-md", ".md"), ("export-docx", ".docx")):
            with page.expect_download() as dl:
                page.get_by_test_id(testid).click()
            target = OUT / f"proposal{ext}"
            dl.value.save_as(target)
            data = target.read_bytes()
            assert (data[:2] == b"PK") if ext == ".docx" else (b"Edited in the browser check." in data), ext
        step(page, "exported")

        # Upload path: reject a non-PDF, accept a real PDF
        page.get_by_test_id("tab-discover").click()
        page.locator('[data-testid="result-row"][data-opportunity-id="sam_gov:i1d7"]').click()
        page.get_by_test_id("pick-bid").click()
        bad = OUT / "not-a-pdf.pdf"
        bad.write_text("plain text")
        page.get_by_test_id("rfp-file-input").set_input_files(str(bad))
        expect(page.get_by_test_id("analyze-error")).to_contain_text("PDF")
        good = OUT / "upload.pdf"
        make_pdf(good)
        page.get_by_test_id("rfp-file-input").set_input_files(str(good))
        expect(page.get_by_test_id("parser")).to_contain_text("Local")
        expect(page.get_by_test_id("generate-proposal")).to_be_visible()
        step(page, "uploaded-pdf")

        # Reload keeps the tab
        page.reload()
        expect(page.get_by_test_id("tab-proposal")).to_have_attribute("aria-current", "step")
        browser.close()

    (OUT / "result.txt").write_text("\n".join(["steps: " + ", ".join(steps), *problems]) + "\n")
    if problems:
        print("\n".join(problems))
        sys.exit(1)
    print(f"PASS: {len(steps)} steps")


if __name__ == "__main__":
    main()
