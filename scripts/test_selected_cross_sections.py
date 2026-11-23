"""Guarded PDF presentation edits, using synthetic and original vector figures."""

import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject, FloatObject, _base

try:
    import prepare_selected_cross_sections as selected
except ModuleNotFoundError:
    selected = None


ROOT = Path(__file__).resolve().parents[1]


def synthetic_pdf(path, total="2,627", *, font="/F1 16", word="articles",
                  x=334, duplicate=False, pages=1, split=False):
    writer = PdfWriter()
    for _ in range(pages):
        page = writer.add_blank_page(width=718, height=811)
        fonts = DictionaryObject()
        for key, base in (("/F1", "/DejaVuSans-Bold"), ("/F2", "/DejaVuSans")):
            fonts[NameObject(key)] = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject(base),
            })
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        array = f"[({total})]" if not split else "[(2,) 0 (627)]"
        center = f"q 1 0 0 1 {x} 464.5 cm BT {font} Tf 0 0 Td {array} TJ ET Q\n"
        content = (
            "0 0 1 rg 10 10 100 100 re f\n"
            "q 1 0 0 1 20 780 cm BT /F2 10 Tf 0 0 Td [(articles)] TJ ET Q\n"
            + center + (center if duplicate else "")
            + f"q 1 0 0 1 341 442.2 cm BT /F2 10 Tf 0 0 Td [({word})] TJ ET Q\n"
            + "q 1 0 0 1 20 20 cm BT /F2 10 Tf 0 0 Td [(articles)] TJ ET Q\n"
        )
        stream = DecodedStreamObject()
        stream.set_data(content.encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(path)


class SelectedCrossSectionTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(selected, "The guarded presentation implementation is missing")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def test_exact_requested_sankey_selection(self):
        self.assertEqual(selected.SANKEYS, (
            "sankey_property_groups/sankey_groups_application-domain_data-type_ai-models-dl_reported-only.pdf",
            "sankey_property_groups/sankey_groups_application-domain_data-type_ai-models-shallow_reported-only.pdf",
        ))

    def test_float17_preserves_geometry_and_restores_serializer_precision(self):
        width, height = 718.2748690844, 811.4702345422
        writer = PdfWriter()
        writer.add_blank_page(width=FloatObject(width), height=FloatObject(height))
        original_precision = _base.FLOAT_WRITE_PRECISION
        data = selected.lossless_write(writer)
        page = PdfReader(BytesIO(data)).pages[0]
        self.assertEqual(float(page.mediabox.width), width)
        self.assertEqual(float(page.mediabox.height), height)
        self.assertEqual(_base.FLOAT_WRITE_PRECISION, original_precision)

    def test_only_two_center_tj_operators_removed_and_source_unchanged(self):
        source, target = self.directory / "source.pdf", self.directory / "target.pdf"
        synthetic_pdf(source)
        before_bytes = source.read_bytes()
        report = selected.remove_center_labels(source, target, "2,627")
        before, after = PdfReader(source).pages[0], PdfReader(target).pages[0]
        indices = [item["operator_index"] for item in report["removed"]]
        expected = [op for i, op in enumerate(before.get_contents().operations) if i not in indices]
        self.assertEqual(after.get_contents().operations, expected)
        self.assertEqual([item["text"] for item in report["removed"]], ["2,627", "articles"])
        self.assertEqual(list(after.mediabox), list(before.mediabox))
        self.assertEqual(list(after.cropbox), list(before.cropbox))
        self.assertEqual(source.read_bytes(), before_bytes)
        self.assertEqual(after.extract_text().count("articles"), 2)

    def test_mismatch_guards_do_not_create_output(self):
        cases = (
            {"total": "9,999"}, {"word": "article"}, {"font": "/F1 15"},
            {"font": "/F2 16"}, {"x": 20}, {"duplicate": True},
            {"pages": 2}, {"split": True},
        )
        for i, arguments in enumerate(cases):
            with self.subTest(arguments=arguments):
                source, target = self.directory / f"s{i}.pdf", self.directory / f"t{i}.pdf"
                synthetic_pdf(source, **arguments)
                with self.assertRaises(ValueError):
                    selected.remove_center_labels(source, target, "2,627")
                self.assertFalse(target.exists())

    def test_source_cannot_be_overwritten(self):
        source = self.directory / "source.pdf"
        synthetic_pdf(source)
        original = source.read_bytes()
        with self.assertRaises(ValueError):
            selected.remove_center_labels(source, source, "2,627")
        self.assertEqual(source.read_bytes(), original)

    def test_manifest_copies_provenance_contact_status_and_determinism(self):
        root = self.directory / "repo"
        for name, total in selected.SUNBURSTS.items():
            source = root / "taxonomy" / name
            source.parent.mkdir(parents=True, exist_ok=True)
            synthetic_pdf(source, total)
        for relative in selected.SANKEYS:
            source = root / relative
            source.parent.mkdir(parents=True, exist_ok=True)
            synthetic_pdf(source)
        first = selected.prepare(root)
        output = root / "figures_revision5"
        first_bytes = {p.name: p.read_bytes() for p in output.iterdir()}
        self.assertEqual(len(first["files"]), 5)
        self.assertEqual(first["pypdf_version"], "6.21.4")
        for entry in first["files"]:
            source, target = root / entry["source"], output / entry["output"]
            self.assertEqual(entry["source_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(entry["output_sha256"], hashlib.sha256(target.read_bytes()).hexdigest())
            self.assertEqual(entry["contact_free"]["status"], "no_email_addresses_detected")
            if entry["operation"] == "byte_copy":
                self.assertEqual(source.read_bytes(), target.read_bytes())
        self.assertEqual(selected.prepare(root), first)
        self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, first_bytes)
        self.assertEqual(json.loads((output / "manifest.json").read_text()), first)

    def test_batch_preflight_rejects_mismatch_before_writing(self):
        root = self.directory / "repo"
        for name, total in selected.SUNBURSTS.items():
            source = root / "taxonomy" / name
            source.parent.mkdir(parents=True, exist_ok=True)
            synthetic_pdf(source, total)
        for relative in selected.SANKEYS:
            source = root / relative
            source.parent.mkdir(parents=True, exist_ok=True)
            synthetic_pdf(source)
        last = list(selected.SUNBURSTS)[-1]
        synthetic_pdf(root / "taxonomy" / last, "9,999")
        with self.assertRaises(ValueError):
            selected.prepare(root)
        self.assertFalse((root / "figures_revision5").exists())

    def test_real_derivatives_preserve_all_other_operators_and_geometry(self):
        for name, total in selected.SUNBURSTS.items():
            with self.subTest(name=name):
                source, target = ROOT / "taxonomy" / name, self.directory / name
                original = source.read_bytes()
                report = selected.remove_center_labels(source, target, total)
                before_reader, after_reader = PdfReader(source), PdfReader(target)
                self.assertEqual(len(after_reader.pages), 1)
                before, after = before_reader.pages[0], after_reader.pages[0]
                removed = {item["operator_index"] for item in report["removed"]}
                self.assertEqual(len(removed), 2)
                self.assertEqual(after.get_contents().operations, [
                    op for i, op in enumerate(before.get_contents().operations) if i not in removed
                ])
                self.assertEqual(list(after.mediabox), list(before.mediabox))
                self.assertEqual(list(after.cropbox), list(before.cropbox))
                self.assertEqual(after.get("/Rotate", 0), before.get("/Rotate", 0))
                self.assertEqual(after_reader.metadata, before_reader.metadata)
                self.assertEqual(source.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
