from typing import List, Tuple

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import os
import numpy as np
matplotlib.use('Agg')


from configuration.const import Const
from visual.chart_helpers import prepare_property_group_combinations, prepare_property_group_combination_counts, \
    load_graph_counts

from core.search_config import SearchConfig
from help_tools.helpers import log_line


def heatmap_graph_data(input_filename: str,
                       search: SearchConfig = None,
                       property_group_combinations: List[Tuple[str]] = None,
                       plot_type='pdf', color_map='log', **kwargs):
    """
    Render rectangular heatmaps per (row_group, col_group) pair.
    - property_group_combinations is normalized to a list of pairs.
    - For each pair, build a directed (row->col) matrix (no diagonal, no symmetry).
    - String normalization applied to all property names.
    - Duplicate (row->col) edges (the same pair seen in both directions) are counted once.

    :param input_filename: The file with edge information, typically `filtered_graph_properties.csv`
    :param search:
    :param property_group_combinations: Can be:
        * list of pairs: [(row_group, col_group), ...]
        * a single list/tuple of >2 items: ['Sensors','Features','Methods'] -> [('Sensors','Features'), ('Features','Methods')]
        * a flat list: ['Sensors','Features'] -> [('Sensors','Features')]
        * mixed (we normalize each element)
    :param plot_type:
    :param color_map:
    :param kwargs:
    :return:
    """

    # -------------------------
    # Helpers
    # -------------------------
    def _norm(s: str) -> str:
        """Normalize a property name for consistent matching."""
        if s is None:
            return ''
        return str(s).strip()

    def _normalize_pairs(pgc: List[Tuple[str]]):
        """
        Ensure we end up with a list of 2-tuples (row_group, col_group).
        - If an element is a list/tuple of length == 2: keep as-is.
        - If length > 2: split into adjacent pairs: (g0,g1), (g1,g2), ...
        - If it's a flat list like ['A','B']: becomes [('A','B')].
        - If it's a single string: ignore (cannot pair alone).
        """
        if pgc is None:
            return []

        out = []
        for item in pgc:
            if isinstance(item, (list, tuple)):
                if len(item) == 2:
                    out.append((item[0], item[1]))
                elif len(item) > 2:
                    for i in range(len(item) - 1):
                        out.append((item[i], item[i + 1]))
                # len == 1: cannot pair; ignore
            # lone string ignored to keep logic minimal
        # normalize group names themselves (trim)
        return [(_norm(a), _norm(b)) for (a, b) in out]

    # -------------------------
    # Load and prepare
    # -------------------------
    manual_run = input_filename != search.file_filtered_graph_properties
    properties, properties_edges, property_groups = load_graph_counts(input_filename)

    # Normalize to a list of (row_group, col_group) pairs
    normalized_pairs = _normalize_pairs(property_group_combinations or [])
    # normalized_pairs = None
    if not normalized_pairs:
        # Derive all canonical unordered pairs from the available groups
        # – excludes self-pairs and inverse duplicates by construction
        groups = sorted(_norm(g) for g in property_groups if _norm(g))
        normalized_pairs = [(ga, gb) for i, ga in enumerate(groups) for gb in groups[i + 1:]]

    # Compute counts per combination once, preserving order with list()
    combo_results = list(
        prepare_property_group_combination_counts(
            properties, properties_edges, property_groups, normalized_pairs
        )
    )

    # Safety: iterate across the shortest if there is any mismatch
    for (row_group, col_group), combo in zip(normalized_pairs, combo_results):
        edges, edge_weights, file_suffix = combo

        if len(edges) == 0:
            # Skip plotting if there are no edges for this pair
            continue
        if row_group == col_group:
            continue

        # -----------------------------------------
        # Build directed (row_group -> col_group) map
        # -----------------------------------------
        property_pairs = dict()  # ( (row_group, row_prop), (col_group, col_prop) ) -> weight
        valid_properties = set()
        valid_prop_groups = {row_group: set(), col_group: set()}

        for property_1, property_2, weight in edges:
            # Expect property_i as (group, name). Normalize names.
            g1, n1 = property_1[0], _norm(property_1[1])
            g2, n2 = property_2[0], _norm(property_2[1])

            # Orient the edge to (row_group -> col_group)
            if g1 == row_group and g2 == col_group:
                row_prop = (row_group, n1)
                col_prop = (col_group, n2)
            elif g1 == col_group and g2 == row_group:
                row_prop = (row_group, n2)
                col_prop = (col_group, n1)
            elif g1 == g2 and (g1 == row_group or g1 == col_group):
                # intra-group edge within one of the selected groups
                row_prop = (g1, n1)
                col_prop = (g1, n2)
            else:
                continue  # ignore edges outside the chosen pair of groups

            if n1 == '' or n2 == '':
                continue

            key = (row_prop, col_prop)  # DIRECTED: (row -> col)
            # `edges` holds most pairs in both directions, (a, b) and (b, a), each already carrying the
            # full co-occurrence count. Cross-group edges are oriented to the same key, so summing them
            # doubled the value. Assign instead of summing.
            property_pairs[key] = 0 if weight is None else weight

            valid_properties.add(row_prop)
            valid_properties.add(col_prop)
            valid_prop_groups[row_prop[0]].add(row_prop[1])
            valid_prop_groups[col_prop[0]].add(col_prop[1])

        # -----------------------------------------
        # Build labels using search.properties order for both groups
        # -----------------------------------------
        all_props_full, all_labels = [], []
        printed_properties = set()

        def _append_group(group_name: str):
            had_any = False
            for prop_group in search.properties:
                if _norm(prop_group['property_group']) != group_name:
                    continue
                for property_synonyms in prop_group['synonyms']:
                    pname = _norm(property_synonyms[0])
                    prop_key = (group_name, pname)
                    if prop_key not in valid_properties:
                        continue
                    had_any = True
                    all_props_full.append(prop_key)
                    all_labels.append(pname)
                    printed_properties.add(prop_key)
            if had_any:
                all_props_full.append(('', ''))
                all_labels.append('')

        _append_group(row_group)
        _append_group(col_group)

        # Include any new props (manual rerun scenario)
        if manual_run:
            for group in (row_group, col_group):
                cnt_new = 0
                for prop in sorted(valid_prop_groups[group]):
                    prop_key = (group, prop)
                    if prop_key not in printed_properties:
                        all_props_full.append(prop_key)
                        all_labels.append(prop)
                        printed_properties.add(prop_key)
                        cnt_new += 1
                if cnt_new > 0:
                    all_props_full.append(('',''))
                    all_labels.append('')
        # -----------------------------------------
        # Rectangular matrix (rows x cols)
        # -----------------------------------------
        all_props_full = all_props_full[:-1]
        all_labels = all_labels[:-1]
        edge_values = []
        for r in range(len(all_props_full)):
            edge_value = []
            for c in range(len(all_props_full)):
                key = (all_props_full[r], all_props_full[c])  # DIRECTED lookup
                reversed_key = (all_props_full[c], all_props_full[r])
                if key in property_pairs:
                    edge_value.append(property_pairs.get(key, 0))
                elif reversed_key in property_pairs:
                    edge_value.append(property_pairs.get(reversed_key, 0))
                elif ('','') in (all_props_full[r], all_props_full[c]):
                    edge_value.append(np.nan)
                else:
                    edge_value.append(0)
            edge_values.append(edge_value)
        # -----------------------------------------
        # Plot (keep your styling/sizing logic)
        # -----------------------------------------
        plt.clf()
        df_edges = pd.DataFrame(data=edge_values, columns=all_labels, index=all_labels)

        # Make self pairs of specific property values empty (NaN) rather than zero.
        # This affects only cells where the row property name equals the column property name
        # (specific property self-pairs), irrespective of the property group semantics.
        common_labels = set(all_labels).intersection(all_labels)
        for lbl in common_labels:
            df_edges.loc[lbl, lbl] = np.nan

        # Mask NaNs so they render as empty cells on the heatmap
        mask = df_edges.isnull()

        n_rows, n_cols = len(all_labels), len(all_labels)

        cmap = 'YlOrRd'

        data_np = df_edges.to_numpy()
        annot_np = data_np.copy()
        annot_np = annot_np.astype(float)  # ensure numeric

        # fixed, consistent fonts
        annot_font_size = 12
        tick_font_size = 12

        # crude text sizing constants (points)
        CHAR_W = 0.6
        # LINE_H = 1.2

        longest_annot_len = len(str(np.nanmax(annot_np)))
        cell_pts = (annot_font_size * CHAR_W * longest_annot_len)
        longest_tick_len = max([len(l) for l in all_labels])
        tick_pts = (tick_font_size * CHAR_W * longest_tick_len)

        # Convert figure inches to points (1 inch = 72 points)
        fig_x = fig_y = (tick_pts + (cell_pts * len(all_labels)) + 10) / 72.0

        plt.figure(figsize=(fig_x, fig_y))

        sns.set_style("ticks", {"xtick.major.length": tick_font_size, "ytick.major.length": tick_font_size})

        try:
            fmt = ".0f"
            h = sns.heatmap(
                df_edges,
                mask=mask,
                square=True,  # enforce square cells
                cmap=cmap,
                annot=annot_np,
                linewidths=.2,
                cbar=False,
                fmt=fmt,
                annot_kws={"size": annot_font_size}
            )
            h.set_xticklabels(h.get_xmajorticklabels(), fontsize=tick_font_size, rotation=90)
            h.set_yticklabels(h.get_ymajorticklabels(), fontsize=tick_font_size, rotation=0)


            # Disambiguate the saved filename with explicit groups
            final_path = os.path.join(search.folder_results, f'{Const.heatmap_dest_filename}_{file_suffix}.{plot_type}')
            dpi = 300 if plot_type == 'png' else None
            # Reduce outer padding to minimize whitespace around the heatmap
            plt.tight_layout(pad=0.5)
            plt.savefig(final_path, dpi=dpi)
        except Exception as e:
            log_line(f"Error in heatmap_graph_data ({row_group}->{col_group}): {e}")

