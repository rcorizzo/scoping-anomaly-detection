# Manuscript Figure Presentation

## 1. Current Views

The presentation revision, updated on 27 November 2026, uses the unchanged 11,079-record tag table and original numerical CSVs. It writes 16 vector PDFs, annual/heatmap PNG previews and a derived row-composition table to [figures_revision7](../figures_revision7/).

1. Eight annual plots show counts and tag-assignment composition. The former publication-prevalence panel is omitted; its calculations remain in `revision_data/reviewer2/annual.csv`. Assignment shares sum to 100% over tags, not distinct records.
2. Three heatmaps retain the domain/category counts in `cross.csv` and normalize percentages by the sum of displayed counts in each row. Every nonempty row sums to 100% before rounding; zero-assignment rows are N/A. The derived `heatmap-row-composition.csv` records counts, domain totals, original publication prevalences, row-assignment totals and row shares. Rows show domain names only, and the color scale is 0--100%. For example, healthcare autoencoders account for 232/878 = 26.4% of displayed deep-model assignments; the original 232/4,969 publication prevalence remains in `cross.csv`.
3. Three selected sunbursts are cropped 35 PDF points above the original lower edge, removing gray footnotes below their legends. Their existing center-label removal is retained.
4. Two selected Sankeys are cropped 24 points above the original lower edge and at 875 points on the right. All node labels remain visible. Only page boxes change; vector operations, node/band geometry, and values are unchanged.

Footnote definitions remain in manuscript captions and methods. Original assets in `taxonomy`, `sankey_property_groups`, `figures_revision2`, `figures_revision5` and `figures_revision6` are preserved. The last of these retains the earlier publication-prevalence heatmaps. Cropped content remains in the underlying PDF stream outside its visible page bounds; it is not silently removed from the source archive.

## 2. Reproduction

Use the pinned analysis and PDF requirements listed in the README:

```bash
.venv-revision/bin/python scripts/revision_presentation.py
.venv-revision/bin/python scripts/revision_presentation.py --verify-only
.venv-revision/bin/python -m unittest discover -s scripts -p 'test_*.py' -v
```

The script checks the frozen input and the hashes of reviewed crop sources, then records dependency hashes, package versions, output hashes, crop rectangles, and numerical-table hashes in the presentation manifest. Existing original plot directories cannot be used as output targets. It does not crawl sources, alter eligibility or tags, or overwrite numerical tables.

The original three-panel analysis remains reproducible with `scripts/revision_analysis.py`. Generated top-three-tag text summaries remain audit outputs, although the manuscript now uses a thematic interpretation of domain/model, domain/data, and domain/concern relationships instead of repeating the lists.
