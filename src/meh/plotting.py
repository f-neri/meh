"""Opt-in plotnine styling shared by the analysis projects."""

from plotnine import element_blank, element_text, theme, theme_minimal, theme_set


def theme_meh(base_size=12, base_family="DejaVu Sans", figure_size=(8.5, 5)):
    """Return a minimal theme; add to one plot with ``+ theme_meh()``."""
    return theme_minimal(base_size=base_size, base_family=base_family) + theme(
        figure_size=figure_size,
        panel_grid_minor=element_blank(),
        plot_title=element_text(weight="bold"),
        legend_position="bottom",
    )


def set_plot_theme(**kwargs):
    """Set notebook-wide plotnine defaults and return the previous theme."""
    return theme_set(theme_meh(**kwargs))