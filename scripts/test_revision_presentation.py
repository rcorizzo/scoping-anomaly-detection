"""Presentation-only changes must preserve the underlying descriptive counts."""

from io import BytesIO
from pathlib import Path
import tempfile
import unittest

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from pypdf import PdfReader, PdfWriter

try:
    import revision_presentation as presentation
except ModuleNotFoundError:
    presentation = None

from revision_analysis import summarize


class RevisionPresentationTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(presentation, 'Presentation-only regeneration script is missing')
        self.addCleanup(plt.close, 'all')
        self.records = [
            {'id': 'r1', 'year': 2016, 'tags': {'Application Domain': {'D', 'E'}, 'Models': {'A', 'B'}}},
            {'id': 'r2', 'year': 2016, 'tags': {'Application Domain': {'D'}, 'Models': {'A'}}},
            {'id': 'r3', 'year': 2017, 'tags': {'Application Domain': {'E'}, 'Models': set()}},
        ]
        self.result = summarize(self.records, ['Application Domain', 'Models'])

    def test_annual_view_keeps_counts_and_assignment_shares_only(self):
        fig, axes = presentation.annual_figure('Models', 'Models', self.result)
        self.assertEqual(len(axes), 2)
        self.assertEqual(axes[0].get_ylabel(), 'Records')
        self.assertEqual(axes[1].get_ylabel(), 'Share of assignments (%)')
        self.assertNotIn('Prevalence', ' '.join(ax.get_title(loc='left') for ax in axes))
        line = axes[0].lines[0]
        self.assertEqual(list(line.get_ydata()), [2, 0])
        self.assertEqual(len(axes[1].patches), 4)
        self.assertAlmostEqual(axes[1].patches[0].get_height(), 200 / 3)
        self.assertEqual(fig.axes, list(axes))

    def test_heatmap_annotations_keep_counts_and_use_row_assignment_totals(self):
        fig, ax = presentation.heatmap_figure('Models', 'Models', self.result)
        counts = {(row['domain'], row['category']): row for row in self.result['cross']}
        self.assertEqual(len(ax.texts), 8)
        for text in ax.texts:
            self.assertNotIn('nan', text.get_text().lower())
        strings = [text.get_text() for text in ax.texts]
        self.assertIn('2', strings)
        self.assertIn('66.7%', strings)
        self.assertIn('33.3%', strings)
        self.assertIn('50.0%', strings)
        self.assertEqual(ax.images[0].get_clim(), (0, 100))
        self.assertEqual(sum(row['count'] for row in counts.values()), 5)

    def test_heatmap_scale_excludes_source_attributions(self):
        result = dict(self.result)
        result['cross'] = [{**row, 'within_domain_prevalence_pct': row['within_domain_prevalence_pct'] / 4}
                           for row in self.result['cross']]
        result['cross'].append({'dimension': 'Sources', 'within_domain_prevalence_pct': 100})
        _, ax = presentation.heatmap_figure('Models', 'Models', result)
        self.assertEqual(ax.images[0].get_clim(), (0, 100))

    def test_heatmap_row_shares_sum_to_100_without_changing_counts(self):
        rows = presentation.heatmap_rows('Models', self.result)
        for domain in ['D', 'E']:
            cells = [row for row in rows if row['domain'] == domain]
            self.assertAlmostEqual(sum(row['row_assignment_share_pct'] for row in cells), 100)
            self.assertEqual({row['row_assignment_total'] for row in cells},
                             {sum(row['count'] for row in cells)})
        cell = next(row for row in rows if row['domain'] == 'D' and row['category'] == 'A')
        self.assertEqual(cell['count'], 2)
        self.assertEqual(cell['domain_records'], 2)
        self.assertEqual(cell['within_domain_prevalence_pct'], 100)
        self.assertAlmostEqual(cell['row_assignment_share_pct'], 200 / 3)

    def test_heatmap_empty_row_has_no_percentage_denominator(self):
        records = [
            {'id': 'one', 'year': 2016, 'tags': {'Application Domain': {'D'}, 'Models': {'A'}}},
            {'id': 'empty', 'year': 2016, 'tags': {'Application Domain': {'Z'}, 'Models': set()}},
        ]
        result = summarize(records, ['Application Domain', 'Models'])
        cell = next(row for row in presentation.heatmap_rows('Models', result) if row['domain'] == 'Z')
        self.assertEqual(cell['row_assignment_total'], 0)
        self.assertIsNone(cell['row_assignment_share_pct'])
        _, ax = presentation.heatmap_figure('Models', 'Models', result)
        self.assertIn('N/A', [text.get_text() for text in ax.texts])

    def test_heatmap_row_labels_contain_only_domain_names(self):
        _, ax = presentation.heatmap_figure('Models', 'Models', self.result)
        self.assertEqual([label.get_text() for label in ax.get_yticklabels()], ['D', 'E'])

    def test_long_domain_labels_fit_inside_canvas(self):
        records = [{'id': 'long', 'year': 2016,
                    'tags': {'Application Domain': {'Cyber-physical systems'}, 'Models': {'A'}}}]
        result = summarize(records, ['Application Domain', 'Models'])
        fig, ax = presentation.heatmap_figure('Models', 'Models', result)
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        for text in [*ax.get_yticklabels(), *ax.get_xticklabels(), *ax.texts]:
            box = text.get_window_extent(renderer)
            self.assertGreaterEqual(box.x0, 0)
            self.assertLessEqual(box.x1, fig.bbox.width)

    def test_heatmap_column_labels_do_not_overlap(self):
        categories = {
            'AI models - DL': presentation.MODEL_ORDER,
            'Data type': ['Graph', 'Image', 'Multimodal', 'Spatio-temporal', 'Text', 'Time series', 'Video'],
            'Concerns': ['Cloud computing', 'Data noise', 'Edge computing', 'Interpretability',
                         'Privacy', 'Safety', 'Scalability'],
        }
        record = {'id': 'labels', 'year': 2016,
                  'tags': {'Application Domain': {'D'}, **{g: set(v) for g, v in categories.items()}}}
        result = summarize([record], ['Application Domain', *categories])
        for group in categories:
            with self.subTest(group=group):
                fig, ax = presentation.heatmap_figure(group, group, result)
                fig.canvas.draw()
                renderer = fig.canvas.get_renderer()
                boxes = [label.get_window_extent(renderer) for label in ax.get_xticklabels()]
                for left, right in zip(boxes, boxes[1:]):
                    self.assertGreaterEqual(right.x0 - left.x1, 4)

    def test_crop_changes_boxes_not_vector_content(self):
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        stream = BytesIO()
        writer.write(stream)
        before = stream.getvalue()
        output, report = presentation.crop_pdf(before, (0, 20, 90, 100))
        page = PdfReader(BytesIO(output)).pages[0]
        self.assertEqual(list(page.mediabox), [0, 20, 90, 100])
        self.assertEqual(list(page.cropbox), [0, 20, 90, 100])
        self.assertTrue(report['content_operations_unchanged'])
        self.assertEqual(list(PdfReader(BytesIO(before)).pages[0].mediabox), [0, 0, 100, 100])
        for box in [(0, -1, 90, 100), (0, 20, 110, 100), (90, 20, 0, 100)]:
            with self.subTest(box=box), self.assertRaises(ValueError):
                presentation.crop_pdf(before, box)

    def test_selected_crop_profiles_retain_legend_space(self):
        root = Path(__file__).resolve().parents[1]
        for filename in presentation.SELECTED:
            source = root / 'figures_revision5' / filename
            page = PdfReader(source).pages[0]
            box = presentation.crop_bounds(filename, page)
            self.assertGreater(box[1], 20)
            self.assertLess(box[1], 40)
            if filename.startswith('sunburst'):
                self.assertEqual(box[2], float(page.mediabox.right))
            else:
                self.assertLess(box[2], float(page.mediabox.right))


if __name__ == '__main__':
    unittest.main()
