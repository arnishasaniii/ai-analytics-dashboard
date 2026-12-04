import pandas as pd

from reports.pdf import generate_pdf_report


def test_pdf_handles_albanian_and_euro_with_chart():
    ts = pd.Series([10.0, 12.0, 11.0, 15.0], index=pd.date_range("2026-01-05", periods=4, freq="W-MON"))
    pdf, warnings = generate_pdf_report(
        [("Total Revenue (€)", "€12.4K"), ("Llogaritë aktive", "10")],
        ["**Arbëria Market** leads with €4.2K — çmimi mesatar u rrit."],
        ts, "Të ardhurat",
    )
    assert pdf.startswith(b"%PDF")
    assert warnings == []
    assert b"DejaVu" in pdf          # Unicode font embedded, not a Latin-1 core font
    assert len(pdf) > 20_000         # chart image included


def test_pdf_without_chart():
    pdf, warnings = generate_pdf_report([("Rows", "3")], ["Nothing to see"], None, "Metric")
    assert pdf.startswith(b"%PDF") and warnings == []


def test_slides_deck_builds():
    import io

    import pandas as pd
    from pptx import Presentation

    from reports.pdf import ReportData
    from reports.slides import build_deck
    idx = pd.date_range("2026-01-05", periods=12, freq="W-MON")
    data = ReportData(title="Report", app_name="TesseraAnalysis", source_label="Shop", date_span="Jan – Mar 2026",
                      kpis=[("Revenue", "1.2M", 4.2, True), ("Orders", "900", -1.0, True)],
                      insights=[("risk", "Risk", "-6%", "**North** fell"), ("info", "Info", "15%", "Ok")],
                      trend=pd.Series(range(12), index=idx, dtype=float), trend_label="Revenue",
                      categories=pd.Series({"A": 5.0, "B": 3.0}), category_label="shop")
    deck, warnings = build_deck(data, summary=["Revenue went **up**."])
    assert not warnings
    prs = Presentation(io.BytesIO(deck))
    assert len(prs.slides) == 5                     # title, KPIs, findings, trend, top groups
    text = " ".join(sh.text_frame.text for sl in prs.slides for sh in sl.shapes if sh.has_text_frame)
    assert "North fell" in text and "**" not in text
