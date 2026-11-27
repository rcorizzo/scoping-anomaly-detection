# Evidence Guide

## 1. Approved Analysis

The manuscript uses **11,079 retained records** with publication-year eligibility from **1 January 2016 through 31 December 2025**. The approved deposit is [data/2026-03-09](../data/2026-03-09/). Its identifier denotes the logged processing date, 9 March 2026. Publication-year eligibility, processing dates, and source-query timestamps are distinct provenance fields.

| Evidence | Location and interpretation |
| --- | --- |
| Record-level eligibility and tags | [filtered_articles.xlsx](../data/2026-03-09/filtered_articles.xlsx); native Boolean `is_article_relevant = True` selects the retained cohort. |
| Identified metadata | [articles.xlsx](../data/2026-03-09/articles.xlsx). |
| Vocabulary and configuration | [search_data_original.json](../data/2026-03-09/search_data_original.json), [searched_data.json](../data/2026-03-09/searched_data.json), and `search_data_simple.txt`. |
| Processing logs | [status.txt](../data/2026-03-09/status.txt) and `status_long.txt`. |
| Aggregate outputs | The `aggr_*.xlsx` workbooks and original 75 PDF figures in the approved deposit. |
| Frozen analysis input | [record_tags.csv](../revision_data/reviewer2/record_tags.csv), with input manifest and contact-free tags. |
| Core figure workflow | [revision_analysis.py](../scripts/revision_analysis.py), pinned requirements, and [analysis documentation](../revision_data/reviewer2/README.md). |
| Manuscript asset comparison | [manuscript-reconciliation.json](manuscript-reconciliation.json), identifying exact checked paths and hashes. |

The deposited implementation applies rule-based matching to title and abstract text. Mandatory Main topics and Application Domain matches, a minimum canonical-property count, and configured exclusion phrases determine eligibility. The exported Boolean decisions and category fields are inspectable; they are not a separate human annotation record.

## 2. Available Result Versions

The approved analysis above remains the manuscript input. Other supplied versions are deposited separately for version identification and inspection; their configured year windows and retained totals differ.

| Logged processing date | Configured publication years | Retained records | Deposit |
| --- | --- | ---: | --- |
| 30 April 2025 | 2015--2025 | 5,733 | [2025-04-30](../data/2025-04-30/) |
| 18 July 2025 | 2015--2025 | 8,170 | [2025-07-18](../data/available-versions/2025-07-18/) |
| 7--8 August 2025 | 2015--2025 | 12,900 | [2025-08-07](../data/available-versions/2025-08-07/) |
| 15--16 August 2025 | 2015--2024 | 19,884 | [2025-08-15](../data/available-versions/2025-08-15/) |
| 25 February 2026 | 2015--2025 | 12,144 | [2026-02-25](../data/available-versions/2026-02-25/) |
| **9 March 2026** | **2016--2025** | **11,079** | **[Approved results](../data/2026-03-09/)** |

Each version has a manifest identifying its source archive, configuration, transformations, and public file hashes. Archive basenames are not processing dates: the supplied July-named archive with suffix `-5` contains the approved March 2026 results.

## 3. Source and Query Evidence

[toolkit/](../toolkit/) contains the supplied source archive identified by revision `65087b32ca5001c41726a67f00c3e5cee9ee47fe`, with source manifest, dependency specifications, and Dockerfile. The source archive revision, result processing date, and revision-stage figure workflow are documented separately.

Two targeted heatmap files are imported verbatim from the newer supplied archive revision `d0c6500d244929e5571b4cea00ccc94e825cb06e`. The [source-update record](heatmap-source-update.md) identifies them and the approved-cohort regeneration command. The [verification report](heatmap-regeneration-verification.json) records agreement of all 45 generated count matrices with the supplied workbook.

[historical_query_urls/](../historical_query_urls/) contains deduplicated anomaly-review query URLs recovered from supplied cached link tables, with source-file provenance. These URLs describe those cached versions; the approved configuration and processing logs identify the current analytical input. Raw cache bodies, unrelated review datasets, and contact lists are not part of the public deposit.

## 4. Visualizations

| Directory | Contents |
| --- | --- |
| [figures_revision2](../figures_revision2/) | Seven annual category figures, source attribution, and three domain-normalized heatmaps. |
| [figures_revision7](../figures_revision7/) | Current compact annual figures, row-normalized heatmaps and their derived CSV, and cropped selected sunburst/Sankey views. |
| [figures_revision6](../figures_revision6/) | Preserved compact annual figures, publication-prevalence heatmaps, and cropped selected sunburst/Sankey views. |
| [figures_revision4](../figures_revision4/) | Automated record-flow diagram source. |
| [figures_revision5](../figures_revision5/) | Five selected manuscript Sankey/sunburst presentation files and provenance manifest. |
| [heatmaps_corrected](../heatmaps_corrected/) | 45 supplied pairwise count heatmaps and workbook. |
| [taxonomy](../taxonomy/) | 25 supplied taxonomy/sunburst PDFs, including unchanged source sunbursts. |
| [sankey_property_groups](../sankey_property_groups/) | 14 supplied property-group Sankey PDFs. |
| [sankey_property_year](../sankey_property_year/) | 20 supplied annual Sankey PDFs. |
| [chord](../chord/) | 12 supplied chord PDFs. |
| [cooccurrence_network](../cooccurrence_network/) | Two supplied network PDFs and workbook. |
| [lift_heatmaps](../lift_heatmaps/) | 45 supplied lift PDFs and workbook. |
| [top_paths](../top_paths/) | Four supplied path PDFs. |
| [upset](../upset/) | Nine supplied intersection PDFs. |

The supplemental manifests identify the author-supplied manuscript source commit. The 45 count heatmaps have a deposited direct-record generator and verified workflow; they remain distinct from the three row-normalized manuscript heatmaps. The current [presentation workflow](presentation-revision.md) preserves counts and annual plots and derives heatmap percentages as shares of the displayed row assignments. Selected vector PDFs retain tighter page bounds. Center-label-free sunbursts and uncropped Sankeys remain in `figures_revision5`; all earlier versions, including the publication-prevalence heatmaps in `figures_revision6`, are preserved.

Annual prevalence uses all retained records in a year. Current heatmap shares use the sum of displayed counts in the corresponding row; the derived table is `figures_revision7/heatmap-row-composition.csv`. Publication-based domain prevalences remain in `revision_data/reviewer2/cross.csv`. Sunbursts condition on tags in both displayed dimensions and divide a record's unit weight across its tags. Sankey band weights and raw node labels are distinguished in the manuscript captions. These measures should not be interchanged.

## 5. Verification and Reuse

Run `python3 scripts/verify_snapshot.py` to check result-version and toolkit inventories, hashes, workbook integrity, and contact-email removal. For a supplied supplemental directory, use `python3 scripts/verify_snapshot.py --snapshot DIRECTORY`. Core numerical verification is available through `python3 scripts/revision_analysis.py --verify-only`; regression tests run with `python3 -m unittest discover -s scripts -p 'test_*.py' -v` after installing the three pinned requirement files listed in the README. The selected presentation derivatives are checked by their dedicated regression tests and provenance manifest.

Public copies omit standalone contact lists and remove contact-email values. Manifests record these transformations while retaining source hashes. Cite the manuscript, approved result identifier, and exact repository commit when reusing the package. Source attribution and the original publications' rights remain applicable.
