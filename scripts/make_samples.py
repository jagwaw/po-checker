"""Write the sample PDFs to samples/. Run: python -m scripts.make_samples"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from scripts.sample_data import JOB, SAMPLES, Sample

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "samples"


def write_pdf(sample: Sample, output_dir: Path = OUTPUT_DIR) -> Path:
    styles = getSampleStyleSheet()
    rows = [["Description", "Qty", "Unit", "Unit price", "Amount"]]
    for item in sample.lines:
        rows.append(
            [
                item.description,
                str(item.quantity),
                item.unit,
                f"${item.unit_price:,.2f}",
                f"${item.line_total:,.2f}",
            ]
        )
    rows += [
        ["", "", "", "Subtotal", f"${sample.subtotal:,.2f}"],
        ["", "", "", "Tax", f"${sample.tax:,.2f}"],
        ["", "", "", "Total", f"${sample.total:,.2f}"],
    ]
    table = Table(rows, colWidths=[220, 50, 50, 80, 80])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
                ("LINEABOVE", (3, -3), (-1, -3), 0.5, colors.black),
                ("FONTNAME", (3, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
            ]
        )
    )
    story = [
        Paragraph(sample.supplier, styles["Title"]),
        Paragraph(sample.address, styles["Normal"]),
        Spacer(1, 16),
        Paragraph(f"{sample.kind} {sample.doc_number}", styles["Heading2"]),
        Paragraph(f"Date: {sample.doc_date}", styles["Normal"]),
        Paragraph(f"Job: {JOB['name']}", styles["Normal"]),
        Spacer(1, 16),
        table,
    ]
    if sample.note:
        story += [Spacer(1, 24), Paragraph(f"Note: {sample.note}", styles["Normal"])]

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / sample.filename
    # invariant=1 leaves out timestamps, so the same data always gives the same file.
    SimpleDocTemplate(
        str(path),
        pagesize=LETTER,
        title=f"{sample.kind} {sample.doc_number}",
        author=sample.supplier,
        invariant=1,
    ).build(story)
    return path


if __name__ == "__main__":
    for sample in SAMPLES:
        print(write_pdf(sample).name)
