"""Offline regressions for the author-supplied heatmap correction."""

import ast
from collections import Counter
import importlib.util
import json
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
from typing import List, Tuple
import unittest
from unittest.mock import patch, MagicMock

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
DIRECT = ROOT / 'toolkit/visual/manual_heatmap_generation/heatmap_from_filtered_articles.py'


def load_file(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pipeline_function(source=None):
    # Execute the real rendering function without importing retrieval/credential modules.
    path = ROOT / 'toolkit/visual/heatmap.py'
    tree = ast.parse(source if source is not None else path.read_text())
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name == 'heatmap_graph_data')
    namespace = {'List': List, 'Tuple': Tuple, 'SearchConfig': object,
                 'pd': pd, 'np': np, 'plt': plt, 'sns': sns, 'os': __import__('os'),
                 'Const': SimpleNamespace(heatmap_dest_filename='heatmap'),
                 'log_line': lambda *args: None}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), 'exec'), namespace)
    return namespace['heatmap_graph_data'], namespace


class ToolkitHeatmapTests(unittest.TestCase):
    def test_toolkit_inventory_count_matches_deposit(self):
        manifest = json.loads((ROOT / 'toolkit/manifest.json').read_text())
        self.assertEqual(manifest['published_archive_file_count'], len(manifest['files']))

    def direct(self):
        self.assertTrue(DIRECT.exists(), 'Corrected direct-record heatmap generator is not deposited')
        return load_file(DIRECT, 'upstream_heatmap_test')

    def test_direct_counter_counts_each_unordered_pair_once_per_article(self):
        module = self.direct()
        a, b, c = ('Domain', 'D'), ('Data', 'Image'), ('Data', 'Graph')
        counts, pairs = module.count_cooccurrences([{a, b, c}, {a, b}, {a}])
        self.assertEqual(counts[a], 3)
        self.assertEqual(counts[b], 2)
        self.assertEqual(pairs[tuple(sorted((a, b)))], 2)
        self.assertEqual(pairs[tuple(sorted((b, c)))], 1)
        matrix = module.build_matrix('Domain', 'Data', counts, pairs, {})
        self.assertEqual(matrix.loc['D', 'Image'], 2)
        self.assertEqual(matrix.loc['Image', 'D'], 2)
        self.assertTrue(math.isnan(matrix.loc['D', 'D']))
        self.assertTrue(matrix.loc[''].isna().all())
        self.assertLessEqual(matrix.loc['D', 'Image'], min(counts[a], counts[b]))

    def test_repeated_tags_and_missing_values_do_not_inflate_counts(self):
        module = self.direct()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.csv'
            pd.DataFrame({'Domain': ['D; D', 'D', None],
                          'Data': ['Image; Image; Graph', None, 'Graph'],
                          'id': ['r1', 'r2', 'r3']}).to_csv(path, index=False)
            groups, articles = module.load_articles(str(path), ';', ['id'])
        self.assertEqual(groups, ['Domain', 'Data'])
        counts, pairs = module.count_cooccurrences(articles)
        self.assertEqual(counts[('Domain', 'D')], 2)
        self.assertEqual(counts[('Data', 'Image')], 1)
        self.assertEqual(pairs[(('Data', 'Image'), ('Domain', 'D'))], 1)
        self.assertTrue(all(group != 'id' for group, _ in counts))

    def test_reciprocal_pipeline_edges_are_not_added_together(self):
        function, namespace = pipeline_function()
        a, b = ('Domain', 'D'), ('Data', 'Image')
        properties = {a: 3, b: 2}
        namespace['load_graph_counts'] = lambda path: (properties, {}, {'Domain', 'Data'})
        namespace['prepare_property_group_combinations'] = lambda *args: None
        namespace['prepare_property_group_combination_counts'] = lambda *args: [
            ([(a, b, 2), (b, a, 2)], [2, 2], 'domain_data')]
        search = SimpleNamespace(file_filtered_graph_properties='edges.csv', folder_results='.',
                                 properties=[{'property_group': g, 'synonyms': [[p]]} for g, p in (a, b)])
        with patch.object(sns, 'heatmap', return_value=MagicMock()) as plot, patch.object(plt, 'savefig'):
            function('edges.csv', search, [('Domain', 'Data')])
        self.addCleanup(plt.close, 'all')
        self.assertEqual(plot.call_count, 1)
        matrix = plot.call_args.args[0]
        self.assertEqual(matrix.loc['D', 'Image'], 2)
        self.assertEqual(matrix.loc['Image', 'D'], 2)

    def test_wrapper_selects_only_retained_configured_property_columns(self):
        path = ROOT / 'scripts/regenerate_toolkit_heatmaps.py'
        self.assertTrue(path.exists(), 'Eligibility-safe regeneration wrapper is not deposited')
        wrapper = load_file(path, 'heatmap_wrapper_test')
        config = {'year_start': 2016, 'year_end': 2025, 'properties': [
            {'property_group': 'Domain'}, {'property_group': 'Data'}, {'property_group': 'Paper type'}]}
        frame = pd.DataFrame({'year': [2020, 2021], 'is_article_relevant': [True, False],
                              'Domain': ['D', 'Excluded'], 'Data': ['Image', 'Graph'],
                              'Paper type': ['', 'Review'], 'emails': ['private@example.org', 'other@example.org']})
        result = wrapper.prepare_articles(frame, config)
        self.assertEqual(list(result.columns), ['Domain', 'Data'])
        self.assertEqual(result.to_dict('records'), [{'Domain': 'D', 'Data': 'Image'}])
        for invalid in ['True', 1, None]:
            bad = frame.copy()
            bad['is_article_relevant'] = pd.Series([invalid, False], dtype=object)
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                wrapper.prepare_articles(bad, config)
        bad = frame.copy()
        bad.loc[0, 'year'] = 2015
        with self.assertRaises(ValueError):
            wrapper.prepare_articles(bad, config)

    def test_workbook_comparison_checks_labels_and_values(self):
        wrapper = load_file(ROOT / 'scripts/regenerate_toolkit_heatmaps.py', 'heatmap_compare_test')
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / 'a.xlsx', Path(directory) / 'b.xlsx'
            original = pd.DataFrame([[np.nan, 2], [2, np.nan]], index=['D', 'Image'], columns=['D', 'Image'])
            original.to_excel(a, sheet_name='01_domain_data')
            original.to_excel(b, sheet_name='01_domain_data')
            self.assertEqual(wrapper.verify_workbooks(a, b)['numeric_cells'], 2)
            changed = original.copy()
            changed.iloc[0, 1] = 4
            changed.to_excel(a, sheet_name='01_domain_data')
            with self.assertRaises(ValueError):
                wrapper.verify_workbooks(a, b)
            original.rename(index={'D': 'Different'}).to_excel(a, sheet_name='01_domain_data')
            with self.assertRaises(ValueError):
                wrapper.verify_workbooks(a, b)

    def test_regeneration_does_not_overwrite_existing_assets(self):
        wrapper = load_file(ROOT / 'scripts/regenerate_toolkit_heatmaps.py', 'heatmap_overwrite_test')
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            marker = output / 'keep.txt'
            marker.write_text('untouched')
            with self.assertRaises(ValueError):
                wrapper.regenerate('absent.xlsx', 'absent.json', output, output / 'counts.xlsx')
            with self.assertRaises(ValueError):
                wrapper.regenerate('absent.xlsx', 'absent.json', output, output.parent / 'counts.xlsx')
            self.assertEqual(marker.read_text(), 'untouched')


if __name__ == '__main__':
    unittest.main()
