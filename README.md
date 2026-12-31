# MEH: Most Elegant Helpers

Shared helpers to load, transform, and plot data.

## Installation

Add `meh` to the pip section of your project's `environment.yml`:

```yaml
dependencies:
  - pip
  - pip:
      - meh @ git+https://github.com/f-neri/meh.git
```

Or install it directly:

```bash
pip install "git+https://github.com/f-neri/meh.git"
```

This installs the latest commit on `main`. An existing install is not updated automatically; to pull the latest:

```bash
pip install --upgrade --force-reinstall --no-deps "git+https://github.com/f-neri/meh.git"
```

## Developing meh alongside a project

Keep the repositories side by side:

```text
projects/
  meh/
  project_repo/
```

From the activated project environment, install `meh` in editable mode on top of the GitHub install:

```bash
pip install -e ../meh
```

Changes to `meh` take effect after reloading imports or restarting the kernel. No push or reinstall is needed.

### Releasing a version

At a project milestone (results shared, paper submitted), tag a release so the analysis can be reproduced exactly:

```bash
uv version --bump minor        # or patch / major
git commit -am "Release vX.Y.Z"
git tag vX.Y.Z
git push && git push --tags
```

Then pin that tag in the project's `environment.yml`:

```yaml
      - meh @ git+https://github.com/f-neri/meh.git@vX.Y.Z
```

## Project setup

From the project root, create `data/` and `output/` and keep them out of git:

```bash
meh setup               # current folder
meh setup path/to/dir   # another project root
```

This creates the two folders if they don't exist, each with an empty `.gitkeep` file (so that fresh clones have the folders too), and adds `data/*` and `output/*` to `.gitignore` (keeping `.gitkeep` files trackable). Rules you already have are kept, and only what is missing is added: for example, plain `data/` also gets `!/data/`, `data/*` and `!data/.gitkeep`, because git skips exceptions inside a folder that is itself ignored. Add your own exceptions below those rules, e.g. `!data/README.md`.

If ignored files in these folders are already tracked, the command untracks them. They stay on your disk, and the removal is staged for you to commit. **They also remain in the git history**, so the command prints a warning with the steps to remove them from there before the repository is made public.

## Load

### Read a table from file

```python
from meh.read_data import read_file

df = read_file("data/samples.xlsx")
df = read_file("data/expr.txt", delimiter=",")  # override the default tab
```

Picks the pandas reader from the file extension: `.parquet`, `.csv`, `.tsv`/`.txt` (tab-delimited by default), or `.xlsx`/`.xls`. Extra keyword arguments are passed to the pandas reader.

## Transform

### Convert probe IDs to gene symbols

```python
from meh.expression import probes_to_genes

genes = probes_to_genes(expr, "annotation.tsv")
genes = probes_to_genes(expr, annot_df, collapse="maxvar")
```

Converts a samples × probes matrix (with an `RID` sample-ID column) into samples × gene symbols, using an annotation file or DataFrame with `ProbeName` and `GeneName` columns. Probes mapping to the same gene are averaged (`collapse="mean"`, default) or reduced to the most variable probe (`collapse="maxvar"`). Column names are configurable via `id_col`, `probe_col`, and `gene_col`.

## Grid analysis

Run a workflow across every combination of inputs. Each row of the `analysis` DataFrame is one combination; each column is an input or a step's output, and cells can hold any object, including DataFrames.

```python
from functools import partial
from meh.grid_analysis import add_input, add_step, failed

analysis = pd.DataFrame({"dataset": ["a", "b"], "expression_df": [expr_a, expr_b]})
analysis = add_input(analysis, "arm_keywords", [["pembro"], None])  # 2 x 2 = 4 rows

# filter_step is your own function: filter_step(expression, arm_keywords, safety)
analysis = add_step(
    analysis,
    ["filtered_df", "n_patients"],         # one column per returned item
    partial(filter_step, safety=safety),   # data shared by all rows
    expression="expression_df",            # function argument = column name
    arm_keywords="arm_keywords",
)

analysis[failed(analysis, "n_patients")]   # rows where the step failed
```

If a step raises, the exception is stored as that row's output and later steps that use it skip the row. Inspect one with `traceback.print_exception(err)`, or pass `raise_errors=True` to crash normally while developing a step.

## Visualize

### Tables

```python
from meh.tables import show_table

show_table(df)
show_table(df, options={"paging": True}, scrollX=False)
```

Precedence is shared defaults, then `options`, then keyword arguments.

### Plotnine

```python
from plotnine import ggplot, aes, geom_point
from meh.plotting import set_plot_theme, theme_meh

set_plot_theme()  # Once per notebook; explicit opt-in.
plot = ggplot(df, aes("x", "y")) + geom_point()
# Override one plot:
plot + theme_meh(base_size=14, figure_size=(8.5, 6))
```

## Quarto

`meh` ships two Quarto assets in `src/meh/quarto/`:

- `defaults.yml` owns HTML table-of-contents, folding, embedded resources, and figure defaults.
- `styles.css` owns report CSS.

Notebook headers keep titles, authors, citations, and other analysis-specific metadata.

### Copy the assets into a project

From the project root, with the analysis environment activated:

```bash
meh quarto              # copies into _meh/quarto/
meh quarto path/to/dir  # copies into another folder (use . for the project root)
meh quarto --force      # overwrites files that already exist
```

Existing files are skipped unless `--force` is given, so local edits are kept. Re-run with `--force` after updating `meh` to pull in new defaults.

### Point `_quarto.yml` at the assets

```yaml
metadata-files:
  - _meh/quarto/defaults.yml
format:
  html:
    css: _meh/quarto/styles.css
```

After copying, `meh quarto` checks the nearest `_quarto.yml` (in the destination folder or above it). If `metadata-files` or `format > html > css` don't include the copied files, or no `_quarto.yml` exists, it prints a warning with the exact settings to add. Paths are relative to `_quarto.yml`'s folder.

Then render as usual with `quarto render`.