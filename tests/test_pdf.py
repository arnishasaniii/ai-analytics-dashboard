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
