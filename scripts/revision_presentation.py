"""Regenerate compact manuscript views without changing the frozen analysis."""

import argparse
import csv
import importlib.metadata
from io import BytesIO
import json
from pathlib import Path
import textwrap

from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject

from prepare_selected_cross_sections import lossless_write
from revision_analysis import GROUPS, load_records, plotting_setup, sha256, summarize

ROOT = Path(__file__).resolve().parents[1]
SELECTED = (
    'sunburst_application-domain_ai-models-dl_reported-only.pdf',
    'sunburst_application-domain_data-type_reported-only.pdf',
    'sunburst_application-domain_supervision-type_reported-only.pdf',
    'sankey_groups_application-domain_data-type_ai-models-dl_reported-only.pdf',
    'sankey_groups_application-domain_data-type_ai-models-shallow_reported-only.pdf',
)
LABELS = {
    'Auto-encoder': 'Autoencoder', 'Attention-based': 'Attention',
    'Graph Neural Networks': 'GNN',
    'Diffusion Models': 'Diffusion', 'RNN/LSTM': 'RNN /\nLSTM',
    'Time series': 'Time\nseries', 'Spatio-temporal': 'Spatio-\ntemporal',
    'Multimodal': 'Multi-\nmodal',
    'Cloud computing': 'Cloud\ncomputing', 'Edge computing': 'Edge\ncomputing',
    'Data noise': 'Data\nnoise', 'Interpretability': 'Interpret-\nability',
    'Cyber-physical systems': 'Cyber-physical systems',
    'Instance-Based Learning': 'Instance-based', 'Rule-Based Learning': 'Rule-based',
    'Statistical Based': 'Statistical methods', 'Clustering Algorithms': 'Clustering',
    'Self-Supervised Learning': 'Self-supervised',
}
MODEL_ORDER = ['Auto-encoder', 'CNN', 'RNN/LSTM', 'Attention-based', 'GAN',
               'Graph Neural Networks', 'Diffusion Models']
HEATMAP_GROUPS = ('AI models - DL', 'Data type', 'Concerns')


def display_label(value, width=17):
    return LABELS.get(value, '\n'.join(textwrap.wrap(value, width=width, break_long_words=False)))


def heatmap_rows(group, result):
    """Keep record counts and derive composition over the displayed row assignments."""
    categories = result['categories'][group]
    if group == 'AI models - DL':
        categories = [category for category in MODEL_ORDER if category in categories]
    rows = [row for row in result['cross']
            if row['dimension'] == group and row['category'] in categories]
    totals = {}
    for row in rows:
        totals[row['domain']] = totals.get(row['domain'], 0) + row['count']
    return [{**row, 'row_assignment_total': totals[row['domain']],
             'row_assignment_share_pct': 100 * row['count'] / totals[row['domain']]
             if totals[row['domain']] else None} for row in rows]


def annual_figure(group, title, result):
    import numpy as np
    from matplotlib.ticker import MaxNLocator, PercentFormatter
    plt = plotting_setup()
    categories = result['categories'][group]
    years = sorted({row['year'] for row in result['annual'] if row['year'] != 'All'})
    rows = {(row['category'], row['year']): row for row in result['annual'] if row['dimension'] == group}
    fig, axes = plt.subplots(2, 1, figsize=(7.8, 6.25), sharex=True)
    fig.subplots_adjust(left=.12, right=.98, top=.94, bottom=.21, hspace=.42)
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis='y', color='#dedede', linewidth=.6)
        ax.set_xticks(years)
        ax.tick_params(axis='x', labelbottom=True, labelsize=10.5)
        ax.tick_params(axis='y', labelsize=10.5)
        ax.set_xlim(years[0] - .5, years[-1] + .5)
    axes[0].set_title(f'(a) {title}: record counts', loc='left', fontweight='bold', fontsize=12)
    axes[1].set_title('(b) Share of tag assignments', loc='left', fontweight='bold', fontsize=12)
    bottom = np.zeros(len(years))
    handles = []
    colors = [plt.get_cmap('tab10')(index) for index in range(len(categories))]
    for category, color in zip(categories, colors):
        counts = [rows[category, year]['count'] for year in years]
        shares = [rows[category, year]['assignment_share_pct'] or 0 for year in years]
        handle, = axes[0].plot(years, counts, color=color, marker='o', markersize=3.5,
                               linewidth=1.6, label=category)
        handles.append(handle)
        axes[1].bar(years, shares, bottom=bottom, width=.73, color=color,
                    edgecolor='white', linewidth=.5)
        for year, share, base in zip(years, shares, bottom):
            if share >= 10:
                luminance = .2126 * color[0] + .7152 * color[1] + .0722 * color[2]
                axes[1].text(year, base + share / 2, f'{share:.0f}', ha='center', va='center',
                             fontsize=8.5, color='white' if luminance < .58 else 'black')
        bottom += np.array(shares)
    axes[0].set_ylabel('Records', fontsize=11)
    axes[0].set_ylim(bottom=0)
    axes[0].yaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    axes[1].set_ylabel('Share of assignments (%)', fontsize=11)
    axes[1].set_ylim(0, 100)
    axes[1].yaxis.set_major_formatter(PercentFormatter())
    axes[1].set_xlabel('Publication year', fontsize=11)
    fig.legend(handles, [display_label(value, 22) for value in categories], loc='lower center',
               ncol=3, frameon=False, bbox_to_anchor=(.54, .01), fontsize=10,
               columnspacing=1.7, handlelength=2, labelspacing=.55)
    return fig, axes


def heatmap_figure(group, title, result):
    import numpy as np
    plt = plotting_setup()
    cells = {(row['domain'], row['category']): row for row in heatmap_rows(group, result)}
    categories = result['categories'][group]
    if group == 'AI models - DL':
        categories = [category for category in MODEL_ORDER if category in categories]
    domains = sorted(result['categories']['Application Domain'],
                     key=lambda domain: (-cells[domain, categories[0]]['domain_records'], domain))
    values = np.array([[cells[domain, category]['row_assignment_share_pct']
                        for category in categories] for domain in domains], dtype=float)
    fig, ax = plt.subplots(figsize=(9.0, 6.3))
    fig.subplots_adjust(left=.285, right=.985, bottom=.18, top=.82)
    cmap = plt.get_cmap('Blues').copy()
    cmap.set_bad('#eeeeee')
    image = ax.imshow(np.ma.masked_invalid(values), cmap=cmap, vmin=0, vmax=100, aspect='auto')
    ax.set_xticks(range(len(categories)), [display_label(value, 15) for value in categories], fontsize=12)
    ax.xaxis.tick_top()
    ax.tick_params(axis='x', pad=10, length=0)
    ax.set_yticks(range(len(domains)), domains, fontsize=13.5)
    ax.tick_params(axis='y', pad=9, length=0)
    ax.set_xticks(np.arange(-.5, len(categories), 1), minor=True)
    ax.set_yticks(np.arange(-.5, len(domains), 1), minor=True)
    ax.grid(which='minor', color='white', linewidth=2)
    ax.tick_params(which='minor', length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.text(.285, .95, title, fontsize=15, fontweight='bold', ha='left')
    for i, domain in enumerate(domains):
        for j, category in enumerate(categories):
            cell = cells[domain, category]
            rgba = image.cmap(image.norm(values[i, j]))
            luminance = .2126 * rgba[0] + .7152 * rgba[1] + .0722 * rgba[2]
            color = 'white' if luminance < .53 else '#183344'
            ax.text(j, i - .18, f"{cell['count']:,}", ha='center', va='center',
                    fontsize=15, fontweight='semibold', color=color)
            share = cell['row_assignment_share_pct']
            label = f'{share:.1f}%' if share is not None else 'N/A'
            ax.text(j, i + .22, label, ha='center',
                    va='center', fontsize=12, color=color)
    bar = fig.add_axes([.285, .075, .70, .025])
    fig.colorbar(image, cax=bar, orientation='horizontal', label='Share of displayed tag assignments (%)')
    bar.tick_params(labelsize=11, length=3)
    bar.xaxis.label.set_size(12)
    return fig, ax


def crop_bounds(filename, page):
    right, top = float(page.mediabox.right), float(page.mediabox.top)
    if filename.startswith('sunburst_'):
        return (0, 35, right, top)
    if filename.startswith('sankey_'):
        return (0, 24, 875, top)
    raise ValueError(f'No reviewed crop profile for {filename}')


def crop_pdf(data, bounds):
    reader = PdfReader(BytesIO(data))
    if len(reader.pages) != 1:
        raise ValueError('Expected a single-page vector figure')
    page = reader.pages[0]
    left, bottom, right, top = map(float, bounds)
    source = list(map(float, page.mediabox))
    if not (source[0] <= left < right <= source[2] and source[1] <= bottom < top <= source[3]):
        raise ValueError('Crop rectangle must lie inside the source page')
    before = page.get_contents().operations if page.get_contents() is not None else []
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    writer.pages[0].mediabox = RectangleObject(bounds)
    writer.pages[0].cropbox = RectangleObject(bounds)
    output = lossless_write(writer)
    reopened = PdfReader(BytesIO(output)).pages[0]
    after = reopened.get_contents().operations if reopened.get_contents() is not None else []
    if before != after:
        raise ValueError('Cropping changed the vector content')
    return output, {'source_box': source, 'crop_box': list(bounds),
                    'content_operations_unchanged': True,
                    'operation': 'crop_visible_page_only; original content retained'}


def generate(root=ROOT, output=None):
    root = Path(root).resolve()
    output = Path(output).resolve() if output else root / 'figures_revision7'
    if output in {root / name for name in ('figures_revision2', 'figures_revision5', 'figures_revision6')}:
        raise ValueError('Refusing to overwrite earlier plot versions')
    if output.exists() and any(output.iterdir()):
        previous = output / 'manifest.json'
        if not previous.exists() or json.loads(previous.read_text()).get('heatmap_normalization') != 'row_assignment_share':
            raise ValueError('Output directory contains a different artifact set')
    data = root / 'revision_data/reviewer2'
    records = load_records(data / 'record_tags.csv')
    result = summarize(records, [*GROUPS, 'Sources'])
    output.mkdir(parents=True, exist_ok=True)
    plt = plotting_setup()
    for group, (slug, title) in [*GROUPS.items(), ('Sources', ('sources', 'Source attributions'))]:
        fig, _ = annual_figure(group, title, result)
        path = output / f'annual-{slug}.pdf'
        fig.savefig(path, metadata={'CreationDate': None, 'ModDate': None})
        fig.savefig(path.with_suffix('.png'), dpi=160)
        plt.close(fig)
    for group in HEATMAP_GROUPS:
        slug, title = GROUPS[group]
        fig, _ = heatmap_figure(group, title, result)
        path = output / f'cross-domain-{slug}.pdf'
        fig.savefig(path, metadata={'CreationDate': None, 'ModDate': None})
        fig.savefig(path.with_suffix('.png'), dpi=160)
        plt.close(fig)
    table = output / 'heatmap-row-composition.csv'
    rows = [row for group in HEATMAP_GROUPS for row in heatmap_rows(group, result)]
    fields = ['dimension', 'domain', 'category', 'count', 'domain_records', 'category_records',
              'within_domain_prevalence_pct', 'row_assignment_total', 'row_assignment_share_pct']
    with table.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    crops = []
    source_manifest = json.loads((root / 'figures_revision5/manifest.json').read_text())
    reviewed = {item['output']: item['output_sha256'] for item in source_manifest['files']}
    for name in SELECTED:
        source = root / 'figures_revision5' / name
        if sha256(source) != reviewed[name]:
            raise ValueError(f'Source figure changed; review the crop profile for {name}')
        page = PdfReader(source).pages[0]
        cropped, report = crop_pdf(source.read_bytes(), crop_bounds(name, page))
        (output / name).write_bytes(cropped)
        crops.append({'source': f'figures_revision5/{name}', 'output': name,
                      'source_sha256': sha256(source), 'output_sha256': sha256(output / name), **report})
    manifest = {
        'records': len(records), 'input_sha256': sha256(data / 'record_tags.csv'),
        'script_sha256': sha256(__file__),
        'analysis_script_sha256': sha256(root / 'scripts/revision_analysis.py'),
        'pdf_serializer_script_sha256': sha256(root / 'scripts/prepare_selected_cross_sections.py'),
        'software_versions': {name: importlib.metadata.version(name)
                              for name in ('matplotlib', 'numpy', 'openpyxl', 'pypdf')},
        'presentation': 'Annual counts and assignment composition; prior prevalence panel omitted. '
                        'Prevalence data remain in annual.csv and cross.csv. Heatmap percentages divide each count '
                        'by the sum of displayed counts in its row, with a common 0--100% scale and domain-only labels. '
                        'Selected PDF footers/margins are cropped, without changing vector content.',
        'annual_panels': ['record_counts', 'assignment_composition'],
        'heatmap_color_max_pct': 100,
        'heatmap_normalization': 'row_assignment_share',
        'heatmap_zero_row': 'N/A; percentages are undefined when the assignment total is zero',
        'derived_tables': [{'path': table.name, 'sha256': sha256(table)}],
        'crops': crops,
        'files': [{'path': path.name, 'sha256': sha256(path)} for path in sorted(output.glob('*.pdf'))],
        'numerical_tables': [{'path': path.name, 'sha256': sha256(path)} for path in sorted(data.iterdir())
                             if path.suffix in {'.csv', '.tex'}],
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'records': len(records), 'pdfs': len(manifest['files']),
                      'heatmap_color_max_pct': manifest['heatmap_color_max_pct']}, indent=2))
    return manifest


def verify(root=ROOT, output=None):
    root = Path(root).resolve()
    output = Path(output).resolve() if output else root / 'figures_revision7'
    manifest = json.loads((output / 'manifest.json').read_text())
    data = root / 'revision_data/reviewer2'
    expected = {
        'input_sha256': data / 'record_tags.csv', 'script_sha256': Path(__file__),
        'analysis_script_sha256': root / 'scripts/revision_analysis.py',
        'pdf_serializer_script_sha256': root / 'scripts/prepare_selected_cross_sections.py',
    }
    for key, path in expected.items():
        if manifest[key] != sha256(path):
            raise ValueError(f'Changed presentation dependency: {path.name}')
    for directory, key in [(output, 'files'), (output, 'derived_tables'), (data, 'numerical_tables')]:
        for item in manifest[key]:
            if Path(item['path']).name != item['path'] or sha256(directory / item['path']) != item['sha256']:
                raise ValueError(f'Changed presentation artifact: {item["path"]}')
    for item in manifest['crops']:
        if sha256(root / item['source']) != item['source_sha256']:
            raise ValueError(f'Changed crop source: {item["source"]}')
    print(f"Verified {len(manifest['files'])} presentation PDFs and unchanged numerical tables.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        verify(args.root, args.output)
    else:
        generate(args.root, args.output)


if __name__ == '__main__':
    main()
