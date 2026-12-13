# Scientific artwork

Use one visual question per display. Choose the closest example in [papers.md](papers.md). Inspect the actual source diagram when available. Extract a composition principle, then draw original objects from the project. Keep method illustrations distinct from measured results.

## Method

Start with a concrete input and the operation a reader must understand. Make the operation visible in the marks. A vision figure can carry one selected pixel across input views, depth and reconstructed points. A sequence figure can line up the same token positions before masking and after reconstruction. A geometry figure can show the query, its neighborhood, the actual matrix row and the decoded feature. For a training-only loss, mark the supervision and show inference separately. Avoid box-and-arrow flowcharts, generic module lanes, decorative icons and screenshots of text. A block label cannot substitute for showing what changes.

Deliver native draw.io objects or PowerPoint shapes, vector PDF, PNG inspection copy and a short caption. Use the author's preferred editor for manual refinements. If the editable file is hand-edited, re-export the print copy there and register both as external evidence. Rerendering a recipe regenerates the original layout.

Use [examples/method.json](../examples/method.json) as a worked example. Run `python3 "$SKILL_DIR/artwork.py" recipe.json --out figures`. Add `--pptx` or set `"pptx": true` for PowerPoint. Matplotlib 3.6+ renders figures and python-pptx 1.0+ enables PPTX. In TeX drafts include a recipe object in artwork and refer to its name with \ref{fig:name}. Image paths are relative to the project root in jobs and the recipe directory for standalone rendering unless --root is supplied.

- Use kind method, a unique alphanumeric or hyphenated name, width single (252 pt) or double (516 pt), height in **points**, caption and parts in back-to-front order. Coordinates start at the top left. Numerical dimensions are points. Keep text about 8–10 pt at print size. The optional font names a local Matplotlib font. Editable labels default to Arial and may need local font substitution.
- A text part has text, center at [x,y], width and optional size, bold, color. Use a separate part per line. Check margins, intersections and cropped labels after rendering.
- An image has a project-relative path, upper left at [x,y] and width. Preserve aspect ratio and identical crops across comparisons. Use genuine examples with source IDs. Label synthetic diagrams as schematic when ambiguity is possible.
- A path has points [[x,y],...] and optional weight. Use for trajectories, axes, edges and leader lines. A points part has points and radius for spatial samples, joints or landmarks. A matrix has upper left at, cell pitch, optional gap, equal-length rows of symbols and colors mapping symbols to named tones. Map real values to documented bins or use a discrete mask. Use at least one image, spatial point set or nonuniform matrix. Check semantic correctness yourself.
- Reuse blue, orange, green, purple, gold, sky and ink for recurring roles. Use muted, light, pale and paper for context. Keep focus legible in grayscale with position, labels, boundary or marker shape.

## Data figures and tables

Use the study's established primary measure with familiar name, denominator, direction, units and source definition. For accuracy changes use percentage points where appropriate. Avoid invented composite scores. If an original metric is itself the contribution, show its definition, limiting cases, validation and a familiar reference result beside it. Avoid unexplained abbreviations and arbitrary units where a natural scale exists.

- Match the visual to the question. Use [lines](../examples/line.json) for ordered budgets, [scatter](../examples/scatter.json) for trade-offs, and [tables](../examples/table.json) for precise values. A [panel table](../examples/panels.json) ranks only within comparable conditions at displayed precision. Put direction on numeric columns. Use colored false for monochrome ranking. Keep explicit missing cells or gaps. Include a row with blank y for each missing x on an expected line grid.
- Use the same series_order array of group names in every plot, including filtered plots, to lock colors and markers. Limit a crowded plot to distinguishable series or split panels. Colors derive from [Okabe and Ito](https://jfly.uni-koeln.de/color/). Avoid encoding by color alone. Use common axes for direct comparison and inspect the final size.
- For line and scatter, set lower and upper to CSV columns containing actual interval endpoints. Supply both, with units matching y. State interval type, replication unit, aggregation and sample size in the caption or adjacent text. Never simulate uncertainty to fill a gap. Plot height is in inches.
- Write one takeaway plus the minimum decoding information. A caption can be plain text or an object with summary, description and an optional conclusion. Place details already clear from axes in the methods if needed. Explain missingness, baselines and nonstandard symbols. Remove duplicate conclusions. Check each figure claim against the source rows, including reversals and exceptions.

Render the figure, inspect labels and contrast at the target width, and check the PDF in its template. Inspect editable objects separately if the host provides an editor. For a post-approval layout revision, use revise-draft with the updated recipe. Use polish for caption and TeX presentation edits.
