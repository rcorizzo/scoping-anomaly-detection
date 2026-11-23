"""
Standalone heatmap generator that works directly on a filtered-articles spreadsheet.

Input: an Excel/CSV file where the first row holds the property group names (one column per group)
and every following row is one article. A cell lists the properties of that group found in the
article, separated by `;` (e.g. "Image;Time series").

For every pair of property groups (A, B) it renders the same square heatmap as
`visual.heatmap.heatmap_graph_data`: the properties of A followed by the properties of B on both axes,
separated by an empty row/column, where each cell is the number of articles in which both properties
occur together. Unlike the graph-file based pipeline, the counts are computed directly from the
articles, so every unordered property pair is counted exactly once per article.

Example:
    python visual/manual_heatmap_generation/heatmap_from_filtered_articles.py \
        --input results/filtered_articles_relevant.xlsx \
        --config results/search_data_original.json \
        --output-dir results/heatmaps_corrected
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from collections import Counter, OrderedDict
from itertools import combinations
from typing import Dict, List, Optional, Set, Tuple

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

HEATMAP_PREFIX = 'heatmap'


def slugify(text: str) -> str:
    """Same identifiers as python-slugify for the group names used here ('AI models - DL' -> 'ai-models-dl')."""
    return re.sub(r'[^a-z0-9]+', '-', str(text).lower()).strip('-')


def split_properties(value, separator: str) -> List[str]:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    return [p.strip() for p in str(value).split(separator) if p.strip()]


def load_articles(input_filename: str, separator: str, exclude_columns: List[str]):
    """Return the property groups (in column order) and, per article, its set of (group, property) pairs."""
    if input_filename.lower().endswith(('.xlsx', '.xls')):
        df = pd.read_excel(input_filename)
    else:
        df = pd.read_csv(input_filename)
    groups = [str(c).strip() for c in df.columns if str(c).strip() not in exclude_columns]
    df.columns = [str(c).strip() for c in df.columns]

    articles = []
    for _, row in df.iterrows():
        props = set()
        for group in groups:
            for prop in split_properties(row[group], separator):
                props.add((group, prop))
        articles.append(props)
    return groups, articles


def count_cooccurrences(articles: List[Set[Tuple[str, str]]]):
    """Each unordered pair of distinct (group, property) items is counted once per article."""
    prop_counts = Counter()
    pair_counts = Counter()
    for props in articles:
        prop_counts.update(props)
        for a, b in combinations(sorted(props), 2):
            pair_counts[(a, b)] += 1
    return prop_counts, pair_counts


def property_order(config_filename: Optional[str]) -> Dict[str, List[str]]:
    """Property order per group, taken from the search configuration (first synonym of each property)."""
    if not config_filename:
        return {}
    with open(config_filename, encoding='utf-8') as f:
        config = json.load(f)
    order = OrderedDict()
    for prop_group in config.get('properties', []):
        order[str(prop_group['property_group']).strip()] = [str(s[0]).strip() for s in prop_group['synonyms']]
    return order


def group_labels(group: str, present: Set[str], order: Dict[str, List[str]]) -> List[str]:
    configured = [p for p in order.get(group, []) if p in present]
    extra = sorted(present - set(configured))
    return configured + extra


def build_matrix(row_group: str, col_group: str, prop_counts: Counter, pair_counts: Counter,
                 order: Dict[str, List[str]]):
    present = {g: {p for (pg, p) in prop_counts if pg == g} for g in (row_group, col_group)}
    keys = [(row_group, p) for p in group_labels(row_group, present[row_group], order)]
    keys.append(('', ''))  # separator between the two groups
    keys += [(col_group, p) for p in group_labels(col_group, present[col_group], order)]
    labels = [p for (_, p) in keys]

    n = len(keys)
    values = np.zeros((n, n), dtype=float)
    for r, kr in enumerate(keys):
        for c, kc in enumerate(keys):
            if r == c or ('', '') in (kr, kc):
                values[r, c] = np.nan
            else:
                a, b = sorted((kr, kc))
                values[r, c] = pair_counts.get((a, b), 0)
    return pd.DataFrame(values, index=labels, columns=labels)


def apply_pipeline_style(base_font: int = 18):
    """
    In the full pipeline (visual.output_results.plot_all) the heatmaps are drawn after
    plot_property_group_percentage, which leaves this seaborn theme active (thicker/longer ticks, font size
    used for layout padding). Re-create it so the output looks the same as the pipeline heatmaps.
    """
    sns.set_theme(context="talk")
    plt.rcParams.update({
        'font.size': base_font,
        'axes.titlesize': int(base_font * 1.6),
        'axes.labelsize': int(base_font * 1.4),
        'xtick.labelsize': int(base_font * 1.4),
        'ytick.labelsize': int(base_font * 1.2),
    })


def plot_heatmap(df_edges: pd.DataFrame, final_path: str, plot_type: str = 'pdf', font: str = 'DejaVu Sans'):
    """Rendering identical to visual.heatmap.heatmap_graph_data."""
    plt.clf()
    mask = df_edges.isnull()
    cmap = 'YlOrRd'
    annot_np = df_edges.to_numpy().astype(float)
    all_labels = list(df_edges.index)

    annot_font_size = 12
    tick_font_size = 12
    CHAR_W = 0.6

    longest_annot_len = len(str(np.nanmax(annot_np)))
    cell_pts = (annot_font_size * CHAR_W * longest_annot_len)
    longest_tick_len = max([len(l) for l in all_labels])
    tick_pts = (tick_font_size * CHAR_W * longest_tick_len)
    fig_x = fig_y = (tick_pts + (cell_pts * len(all_labels)) + 10) / 72.0

    plt.figure(figsize=(fig_x, fig_y))
    sns.set_style("ticks", {"xtick.major.length": tick_font_size, "ytick.major.length": tick_font_size})
    if font:
        # seaborn prefers Arial; the original heatmaps were rendered where it falls back to DejaVu Sans
        plt.rcParams['font.sans-serif'] = [font] + [f for f in plt.rcParams['font.sans-serif'] if f != font]

    h = sns.heatmap(
        df_edges,
        mask=mask,
        square=True,
        cmap=cmap,
        annot=annot_np,
        linewidths=.2,
        cbar=False,
        fmt=".0f",
        annot_kws={"size": annot_font_size}
    )
    h.set_xticklabels(h.get_xmajorticklabels(), fontsize=tick_font_size, rotation=90)
    h.set_yticklabels(h.get_ymajorticklabels(), fontsize=tick_font_size, rotation=0)

    dpi = 300 if plot_type == 'png' else None
    plt.tight_layout(pad=0.5)
    plt.savefig(final_path, dpi=dpi)
    plt.close('all')


def crop_pdf(path: str, margins: float):
    """Trim the white border like the published heatmaps (`pdfcrop --margins 5`)."""
    tmp = path + '.crop.pdf'
    subprocess.run(['pdfcrop', '--margins', str(margins), path, tmp], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.replace(tmp, path)


def generate_heatmaps(input_filename: str, output_dir: str, config_filename: Optional[str] = None,
                      separator: str = ';', plot_type: str = 'pdf', exclude_columns: List[str] = None,
                      save_matrices: bool = False, font: str = 'DejaVu Sans',
                      crop_margins: Optional[float] = 5):
    apply_pipeline_style()
    if crop_margins is not None and plot_type == 'pdf' and not shutil.which('pdfcrop'):
        print('pdfcrop not found, the PDFs are left uncropped')
        crop_margins = None
    groups, articles = load_articles(input_filename, separator, exclude_columns or [])
    prop_counts, pair_counts = count_cooccurrences(articles)
    order = property_order(config_filename)

    # Only groups with at least one value; pairs in the same canonical order as heatmap_graph_data
    used_groups = sorted({g for (g, _) in prop_counts})
    skipped = [g for g in groups if g not in used_groups]
    if skipped:
        print(f'Skipping property groups without any values: {skipped}')
    os.makedirs(output_dir, exist_ok=True)

    written = []
    matrices = OrderedDict()
    for i, row_group in enumerate(used_groups):
        for col_group in used_groups[i + 1:]:
            df_edges = build_matrix(row_group, col_group, prop_counts, pair_counts, order)
            suffix = f'{slugify(row_group)}_{slugify(col_group)}'
            final_path = os.path.join(output_dir, f'{HEATMAP_PREFIX}_{suffix}.{plot_type}')
            plot_heatmap(df_edges, final_path, plot_type, font)
            if crop_margins is not None and plot_type == 'pdf':
                crop_pdf(final_path, crop_margins)
            matrices[f'{len(matrices) + 1:02d}_{suffix}'[:31]] = df_edges
            written.append(final_path)

    if save_matrices:
        with pd.ExcelWriter(os.path.join(output_dir, f'{HEATMAP_PREFIX}_counts.xlsx')) as writer:
            for sheet, df in matrices.items():
                df.to_excel(writer, sheet_name=sheet)
    return written, prop_counts, pair_counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--input', required=True, help='filtered articles file (.xlsx or .csv)')
    parser.add_argument('--output-dir', required=True, help='folder where the heatmaps are written')
    parser.add_argument('--config', default=None, help='search json used for property ordering (optional)')
    parser.add_argument('--separator', default=';', help='separator between properties in a cell')
    parser.add_argument('--plot-type', default='pdf')
    parser.add_argument('--exclude', nargs='*', default=[], help='columns that are not property groups')
    parser.add_argument('--save-matrices', action='store_true', help='also write all count matrices to xlsx')
    parser.add_argument('--font', default='DejaVu Sans', help='font family for labels and annotations')
    parser.add_argument('--crop-margins', type=float, default=5,
                        help='pdfcrop margins in pt applied to PDF output (default 5)')
    parser.add_argument('--no-crop', action='store_true', help='do not run pdfcrop on the PDFs')
    args = parser.parse_args()

    written, _, _ = generate_heatmaps(args.input, args.output_dir, args.config, args.separator,
                                      args.plot_type, args.exclude, args.save_matrices, args.font,
                                      None if args.no_crop else args.crop_margins)
    print(f'Wrote {len(written)} heatmaps to {args.output_dir}')


if __name__ == '__main__':
    main()
