"""Prepare selected aggregate vector figures without changing their underlying data.

Run with the exactly pinned pypdf version in requirements-selected-figures.txt.
Only two central TJ operations are removed from each selected sunburst. All
other parsed content operations and page geometry must survive serialization.
The original PDFs are never written. Sankeys are copied byte-for-byte.
"""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re

import pypdf
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, TextStringObject
from pypdf.generic import _base


PINNED_PYPDF = "6.21.4"
SUNBURSTS = {
    "sunburst_application-domain_ai-models-dl_reported-only.pdf": "2,627",
    "sunburst_application-domain_data-type_reported-only.pdf": "3,414",
    "sunburst_application-domain_supervision-type_reported-only.pdf": "2,481",
}
SANKEYS = (
    "sankey_property_groups/sankey_groups_application-domain_data-type_ai-models-dl_reported-only.pdf",
    "sankey_property_groups/sankey_groups_application-domain_data-type_ai-models-shallow_reported-only.pdf",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def contact_status(reader):
    """Report a bounded check, not a forensic certification of embedded binaries."""
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    text += "\n" + "\n".join(str(value) for value in (reader.metadata or {}).values())
    if re.search(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text):
        raise ValueError("Contact-free check failed: email address in page text or metadata")
    return {
        "status": "no_email_addresses_detected",
        "scope": "Extracted page text and document metadata; not embedded-binary forensics.",
        "provenance": "Selected aggregate figures only; no record-level or contact fields added.",
    }


def geometry(page):
    return {
        "media_box": [float(value) for value in page.mediabox],
        "crop_box": [float(value) for value in page.cropbox],
        "rotation": page.get("/Rotate", 0),
    }


def lossless_write(writer):
    # The pinned serializer otherwise rounds geometry and path operands to eight-digit precision.
    precision = _base.FLOAT_WRITE_PRECISION
    try:
        _base.FLOAT_WRITE_PRECISION = 17
        output = BytesIO()
        writer.write(output)
        return output.getvalue()
    finally:
        _base.FLOAT_WRITE_PRECISION = precision


def center_operators(page, total):
    operations = page.get_contents().operations
    candidates = []
    for index, (operands, operator) in enumerate(operations):
        if operator != b"TJ" or index < 5:
            continue
        prefix = operations[index - 5:index]
        if [op for _, op in prefix] != [b"q", b"cm", b"BT", b"Tf", b"Td"]:
            continue
        matrix = [float(value) for value in prefix[1][0]]
        if len(matrix) != 6 or not (329 <= matrix[4] <= 343 and 441 <= matrix[5] <= 466):
            continue
        if matrix[:4] != [1, 0, 0, 1] or list(prefix[4][0]) != [0, 0]:
            raise ValueError("Unexpected central text transform")
        if (len(operands) != 1 or len(operands[0]) != 1
                or not isinstance(operands[0][0], TextStringObject)):
            raise ValueError("Central label must be a single exact text string in one TJ")
        text = str(operands[0][0])
        if text not in (total, "articles"):
            raise ValueError(f"Unexpected central label: {text!r}")
        font_key, size = prefix[3][0]
        expected_key, expected_size, expected_base = (
            ("/F1", 16, "DejaVuSans-Bold") if text == total else ("/F2", 10, "DejaVuSans")
        )
        font = page["/Resources"]["/Font"][font_key].get_object()
        base = str(font.get("/BaseFont", "")).removeprefix("/").rsplit("+", 1)[-1]
        if (str(font_key), float(size), base) != (expected_key, expected_size, expected_base):
            raise ValueError(f"Unexpected font for central label {text!r}")
        low_y, high_y = (463, 466) if text == total else (441, 444)
        if not low_y <= matrix[5] <= high_y:
            raise ValueError(f"Unexpected position for central label {text!r}")
        candidates.append({
            "operator_index": index, "operator": "TJ", "text": text,
            "font": str(font_key), "font_size": float(size), "base_font": base,
            "cm": matrix,
        })
    if len(candidates) != 2 or sorted(item["text"] for item in candidates) != sorted([total, "articles"]):
        raise ValueError("Expected exactly one central total TJ and one central articles TJ")
    return candidates


def edited_pdf(data, total):
    reader = PdfReader(BytesIO(data))
    if len(reader.pages) != 1:
        raise ValueError("Selected figures must be single-page PDFs")
    page = reader.pages[0]
    contact = contact_status(reader)
    removed = center_operators(page, total)
    before = page.get_contents().operations
    indices = {item["operator_index"] for item in removed}
    expected = [op for index, op in enumerate(before) if index not in indices]
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    content = ContentStream(writer.pages[0].get_contents(), writer)
    content.operations = expected
    writer.pages[0].replace_contents(content)
    result = lossless_write(writer)
    reopened = PdfReader(BytesIO(result))
    if len(reopened.pages) != 1 or geometry(reopened.pages[0]) != geometry(page):
        raise ValueError("Serialization changed page geometry")
    if reopened.pages[0].get_contents().operations != expected:
        raise ValueError("Serialization changed content operations other than the two labels")
    if reopened.metadata != reader.metadata:
        raise ValueError("Serialization changed document metadata")
    contact_status(reopened)
    return result, {
        "operation": "remove_only_two_central_TJ_operators", "removed": removed,
        "content_operators_before": len(before), "content_operators_after": len(expected),
        "pages": 1, "geometry": geometry(page), "contact_free": contact,
    }


def remove_center_labels(source, destination, total):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("Refusing to overwrite the original PDF")
    output, report = edited_pdf(source.read_bytes(), total)
    destination.write_bytes(output)
    return report


def prepare(root, output_dir=None):
    if pypdf.__version__ != PINNED_PYPDF:
        raise ValueError(f"Expected pypdf {PINNED_PYPDF}, got {pypdf.__version__}")
    root = Path(root).resolve()
    output_dir = Path(output_dir).resolve() if output_dir else root / "figures_revision5"
    relative_sources = [f"taxonomy/{name}" for name in SUNBURSTS] + list(SANKEYS)
    sources = {(root / relative).resolve() for relative in relative_sources}
    if any((output_dir / Path(relative).name).resolve() in sources for relative in relative_sources):
        raise ValueError("Output directory would overwrite source figures")
    entries, outputs = [], {}
    # Validate every input before writing any output, so a mismatch cannot publish a partial set.
    for relative in relative_sources:
        source = root / relative
        data = source.read_bytes()
        if relative.startswith("taxonomy/"):
            output, report = edited_pdf(data, SUNBURSTS[source.name])
        else:
            reader = PdfReader(BytesIO(data))
            if len(reader.pages) != 1:
                raise ValueError("Selected Sankeys must be single-page PDFs")
            output = data
            report = {"operation": "byte_copy", "pages": 1,
                      "geometry": geometry(reader.pages[0]), "contact_free": contact_status(reader)}
        outputs[source.name] = output
        entries.append({"source": relative, "output": source.name,
                        "source_sha256": sha256(data), "output_sha256": sha256(output), **report})
    manifest = {
        "schema_version": 1, "pypdf_version": pypdf.__version__,
        "float_write_precision": 17,
        "script_sha256": sha256(Path(__file__).read_bytes()),
        "provenance": "Presentation-only derivatives of selected aggregate taxonomy/Sankey PDFs. "
                      "No data, taxonomy, subset coverage, or article counts recomputed. "
                      "Original metadata retained; creation dates belong to the source PDFs.",
        "files": entries,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        (output_dir / name).write_bytes(data)
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path)
    arguments = parser.parse_args()
    manifest = prepare(arguments.root, arguments.output_dir)
    print(f"Prepared {len(manifest['files'])} selected PDFs with pypdf {pypdf.__version__}")


if __name__ == "__main__":
    main()
