# Scoping Review of Applied Anomaly Detection

Code, data, and figures supporting *A Scoping Review of Applied Anomaly Detection: Trends, Insights, and Open Challenges*.

The approved results cover the full publication period **1 January 2016 through 31 December 2025**, including the complete 2025 calendar year. The quantitative map contains **11,079 retained bibliographic records** across application domains, data types, model families, learning settings, supervision terminology, and deployment-related topics.

## 1. Results

The results are available in **[data/2026-03-09/](data/2026-03-09/)**. The directory identifier records the processing date, 9 March 2026.

| Processing stage | Records |
| --- | ---: |
| Identified | 36,377 |
| Duplicates removed | 3,477 |
| After duplicate removal | 32,900 |
| Outside the publication period | 1,015 |
| Other preprocessing exclusions | 15 |
| Assessed by the automated eligibility filter | 31,870 |
| Excluded by the eligibility filter | 20,791 |
| **Retained for descriptive mapping** | **11,079** |

The results directory includes record-level exports, search configurations, processing logs, 18 XLSX workbooks, 75 PDF outputs, and a BibTeX export. Dedicated contact lists are excluded and contact-email fields are removed from the public data.

### Main Files

| File | Contents |
| --- | --- |
| [`articles.xlsx`](data/2026-03-09/articles.xlsx) | Identified bibliographic records. |
| [`filtered_articles.xlsx`](data/2026-03-09/filtered_articles.xlsx) | Eligibility-stage records; select native Boolean `is_article_relevant = True` for the 11,079 retained records. |
| [`search_data_original.json`](data/2026-03-09/search_data_original.json) | Search vocabulary, category dictionaries, and processing configuration. |
| [`searched_data.json`](data/2026-03-09/searched_data.json) | Exported search configuration. |
| [`status.txt`](data/2026-03-09/status.txt) | Processing-stage log. |
| `aggr_*.xlsx` | Aggregate counts, annual summaries, property tables, and record-flow counters. |
| [`articles.bib`](data/2026-03-09/articles.bib) | Exported bibliographic records. |

## 2. Figures and Analysis Tables

The manuscript analysis is available in:

- **[figures_revision7/](figures_revision7/)**: the current 16 manuscript views: eight compact annual plots, three row-normalized heatmaps, three cropped sunbursts, and two cropped Sankeys; `heatmap-row-composition.csv` supplies the displayed row totals and shares.
- **[figures_revision6/](figures_revision6/)**: the preserved compact views with publication-prevalence heatmaps.
- **[figures_revision2/](figures_revision2/)**: the preserved three-panel annual plots and original domain-normalized heatmaps.
- **[revision_data/reviewer2/](revision_data/reviewer2/)**: the retained-record tag table, numerical CSV tables, generated LaTeX summaries, and analysis manifests.
- **[heatmaps_corrected/](heatmaps_corrected/)**: 45 additional pairwise co-occurrence heatmaps and their count workbook.
- **[figures_revision4/](figures_revision4/)**: the manuscript's automated record-flow diagram source.
- **[figures_revision5/](figures_revision5/)**: uncropped selected Sankeys and center-label-free sunbursts, retained as the sources of the cropped views.

The [evidence guide](docs/evidence-guide.md) provides a single index to result versions, configuration files, logs, source code, and supplemental visualizations.

Current annual figures show record counts and assignment composition. The separate publication-prevalence panel is omitted, but all prevalence values remain in `annual.csv`. Each heatmap percentage is its unchanged count divided by the sum of displayed counts in that row, multiplied by 100. Nonempty rows sum to 100% before rounding; the common color scale is 0--100%. These are shares of tag assignments, not percentages of distinct records. Publication-based heatmap prevalences remain in `cross.csv`. The sunburst/Sankey crops remove embedded gray footnotes and surplus margins without changing vector content; the manuscript captions retain the counting definitions.

**Manuscript reconciliation covers the retained total, publication window, and named analytical assets.** The manuscript and response letter use 11,079 retained records and 2016--2025. The 11 core plot PDFs, five selected cross-sectional PDFs, frozen analysis input, generated analysis tables, and record-flow source match the manuscript checkout by SHA-256. The verification inventory identifies the checked files in [docs/manuscript-reconciliation.json](docs/manuscript-reconciliation.json).

## 3. Reproduce the Analysis Figures

Use Python 3.12 and the pinned scientific packages:

```bash
git clone https://github.com/rcorizzo/scoping-anomaly-detection.git
cd scoping-anomaly-detection
python3 -m venv .venv-revision
.venv-revision/bin/python -m pip install -r scripts/requirements-revision.txt -r scripts/requirements-selected-figures.txt -r scripts/requirements-toolkit-heatmaps.txt
.venv-revision/bin/python scripts/revision_presentation.py
.venv-revision/bin/python scripts/revision_presentation.py --verify-only
.venv-revision/bin/python scripts/revision_analysis.py --verify-only
.venv-revision/bin/python -m unittest discover -s scripts -p 'test_*.py' -v
```

The presentation workflow reads the same frozen, contact-free record/tag table without rewriting the numerical tables. The original analysis workflow remains available through `scripts/revision_analysis.py`. See the [analysis documentation](revision_data/reviewer2/README.md) for reconstruction and counting rules and the [presentation record](docs/presentation-revision.md) for the current layout.

To reproduce the uncropped intermediate files, run `python scripts/prepare_selected_cross_sections.py`. This preserves the source sunbursts and creates derivatives without their central labels; sectors, percentages, and legend values are retained. Selected Sankeys are copied unchanged at that stage. The current presentation script then applies the documented page crops.

## 4. Toolkit Source

The **[toolkit/](toolkit/)** directory contains the literature-analysis source: retrieval implementations, metadata filtering, duplicate handling, category extraction, aggregation, and visualization. Unrelated review datasets are excluded.

The supplied source revision is `65087b32ca5001c41726a67f00c3e5cee9ee47fe`. The [toolkit documentation](toolkit/README.md) describes its configuration, entry point, and output formats. Original dependency specifications and the Dockerfile are included.

The heatmap generator and direct-record heatmap script are updated from the supplied source revision `d0c6500d244929e5571b4cea00ccc94e825cb06e`. Their exact source hashes and import scope are recorded in the toolkit manifest. See the [heatmap reproduction instructions](docs/heatmap-source-update.md). To regenerate the 45 count heatmaps in a separate directory:

```bash
.venv-revision/bin/python scripts/regenerate_toolkit_heatmaps.py --no-crop
```

The wrapper selects the 11,079 retained records and configured property columns, then checks every generated workbook value and label against the supplied count workbook. The original published figures are preserved.

## 5. Integrity and Data Handling

Verify the approved results:

```bash
python3 scripts/verify_snapshot.py --snapshot data/2026-03-09
python3 scripts/verify_snapshot.py --snapshot heatmaps_corrected
```

The verifier checks file inventories, sizes, SHA-256 checksums, workbook integrity, and contact-email removal. Each deposit includes a manifest and `SHA256SUMS`; the analytical outputs also have input and output manifests. [Results documentation](docs/snapshot-2026-03-09.md) describes the exported counts and manuscript correspondence.

## 6. Citation and Attribution

When referencing these artifacts, cite the associated manuscript, this repository, the results identifier `2026-03-09`, and the exact repository commit used. Commit permalinks identify a fixed version of the code, data, and figures.

For the retrieval methodology, see Zdravevski et al. (2019), [*Automation in Systematic, Scoping and Rapid Reviews by an NLP Toolkit: A Case Study in Enhanced Living Environments*](https://link.springer.com/chapter/10.1007/978-3-030-10752-9_1).

Bibliographic records retain publication and source attribution. Reuse is subject to the applicable source terms and original authors' rights.
