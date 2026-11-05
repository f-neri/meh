# AE_toolkit

Shared presentation helpers for `expression_AE` and `AE_InformationCommons`.

## Development layout

Keep the three repositories alongside one another:

```text
projects/
  AE_toolkit/
  expression_AE/
  AE_InformationCommons/
```

Inside each activated analysis environment, install from that analysis project root:

```bash
python -m pip install -e ../AE_toolkit -e .
```

Both project environment files include these editable installations. Python changes take effect after reloading imports or restarting the kernel; Quarto reads current assets on each render. This is a local sibling-checkout workflow; the Python wheel includes the assets, but project Quarto configuration still expects the sibling checkout.

## Tables

```python
from ae_toolkit.tables import show_table

show_table(df)
show_table(df, options={"paging": True}, scrollX=False)
```

Precedence is shared defaults, then `options`, then keyword arguments.

## Plotnine

```python
from plotnine import ggplot, aes, geom_point
from ae_toolkit.plotting import set_plot_theme, theme_ae

set_plot_theme()  # Once per notebook; explicit opt-in.
plot = ggplot(df, aes("x", "y")) + geom_point()
# Override one plot:
plot + theme_ae(base_size=14, figure_size=(8.5, 6))
```

The minimal theme uses DejaVu Sans, a bottom legend, and 8.5 × 5 inch figures. It does not assign scientific color semantics or change matplotlib globally.

## Quarto

`src/ae_toolkit/quarto/defaults.yml` owns HTML table-of-contents, folding, embedded resources, and figure defaults. `styles.css` owns report CSS. Each project's `_quarto.yml` references these assets; notebook headers retain titles, authors, citations, and other analysis-specific metadata.

Use ordinary `quarto render` commands from the activated analysis environment. No asset-copying or generated configuration step is required.

## Validation

```bash
python -m unittest discover -s tests
```

Analysis-specific ingestion, cohort definitions, and models belong in the individual project packages.
