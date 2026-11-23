"""Regenerate the 45 supplied heatmaps from retained, property-only metadata."""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import tempfile

import numpy as np
import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / 'toolkit/visual/manual_heatmap_generation/heatmap_from_filtered_articles.py'


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare_articles(frame, config):
    required = {'is_article_relevant', 'year'}
    if not required.issubset(frame.columns):
        raise ValueError('Input must contain native Boolean eligibility flags and publication years')
    flags = frame['is_article_relevant']
    if not flags.map(lambda value: isinstance(value, (bool, np.bool_))).all():
        raise ValueError('Eligibility flags must be native Booleans, not strings or numbers')
    retained = frame.loc[flags].copy()
    years = pd.to_numeric(retained['year'], errors='raise')
    if not years.between(int(config['year_start']), int(config['year_end'])).all():
        raise ValueError('Retained publication year is outside the configured window')
    # Paper type is not one of the ten dimensions in the supplied 45-heatmap set.
    groups = [group['property_group'] for group in config['properties']
              if group['property_group'] != 'Paper type']
    missing = set(groups) - set(frame.columns)
    if missing:
        raise ValueError(f'Missing configured property columns: {sorted(missing)}')
    if len(groups) != len(set(groups)):
        raise ValueError('Repeated configured property-group names')
    return retained.loc[:, groups].reset_index(drop=True)


def verify_workbooks(actual, reference):
    generated = openpyxl.load_workbook(actual, read_only=True, data_only=True)
    supplied = openpyxl.load_workbook(reference, read_only=True, data_only=True)
    try:
        if generated.sheetnames != supplied.sheetnames:
            raise ValueError('Generated and supplied count-workbook sheet sets differ')
        checked = 0
        for name in supplied.sheetnames:
            new, old = list(generated[name].values), list(supplied[name].values)
            if new != old:
                raise ValueError(f'Generated values or labels differ in count-workbook sheet {name}')
            checked += sum(isinstance(value, (int, float)) for row in old for value in row)
        return {'sheets': len(supplied.sheetnames), 'numeric_cells': checked,
                'values_and_labels_match': True, 'reference_sha256': sha256(reference)}
    finally:
        generated.close()
        supplied.close()


def regenerate(source, config_path, output, reference, expected_records=11079, crop=True):
    output = Path(output)
    if output.resolve() == Path(reference).resolve().parent:
        raise ValueError('Refusing to overwrite the supplied heatmap assets')
    if output.exists() and any(output.iterdir()):
        raise ValueError('Choose an empty output directory to preserve existing assets')
    config = json.loads(Path(config_path).read_text())
    properties = prepare_articles(pd.read_excel(source), config)
    if len(properties) != expected_records:
        raise ValueError(f'Expected {expected_records} retained records, found {len(properties)}')
    spec = importlib.util.spec_from_file_location('upstream_direct_heatmaps', GENERATOR)
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    with tempfile.TemporaryDirectory(prefix='anomaly-heatmap-input-') as temporary:
        property_input = Path(temporary) / 'retained_properties.csv'
        properties.to_csv(property_input, index=False)
        figures, _, _ = generator.generate_heatmaps(
            str(property_input), str(output), str(config_path),
            save_matrices=True, crop_margins=5 if crop else None)
    comparison = verify_workbooks(output / 'heatmap_counts.xlsx', reference)
    manifest = {
        'upstream_revision': 'd0c6500d244929e5571b4cea00ccc94e825cb06e',
        'source_workbook': Path(source).name, 'source_sha256': sha256(source),
        'configuration': Path(config_path).name, 'configuration_sha256': sha256(config_path),
        'generator_sha256': sha256(GENERATOR), 'wrapper_sha256': sha256(__file__),
        'retained_records': len(properties), 'property_groups': list(properties.columns),
        'selection': 'Native Boolean is_article_relevant = True; configured property columns only, excluding Paper type.',
        'counting': 'One contribution per unordered pair of distinct (group, property) tags per retained record.',
        'comparison': comparison,
        'software_versions': {name: importlib.metadata.version(name)
                              for name in ('numpy', 'pandas', 'matplotlib', 'seaborn', 'openpyxl')},
        'files': [{'path': Path(path).name, 'sha256': sha256(path)}
                  for path in [*figures, output / 'heatmap_counts.xlsx']],
    }
    (output / 'regeneration-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / 'data/2026-03-09/filtered_articles.xlsx')
    parser.add_argument('--config', type=Path, default=ROOT / 'data/2026-03-09/search_data_original.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'reproduced_heatmaps')
    parser.add_argument('--reference', type=Path, default=ROOT / 'heatmaps_corrected/heatmap_counts.xlsx')
    parser.add_argument('--expected-records', type=int, default=11079)
    parser.add_argument('--no-crop', action='store_true')
    args = parser.parse_args()
    result = regenerate(args.input, args.config, args.output, args.reference, args.expected_records, not args.no_crop)
    print(json.dumps({'retained_records': result['retained_records'], 'figures': len(result['files']) - 1,
                      **result['comparison']}, indent=2))


if __name__ == '__main__':
    main()
