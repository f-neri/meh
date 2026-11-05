import unittest
from unittest.mock import patch

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from plotnine import aes, geom_point, ggplot, theme_get, theme_set

from ae_toolkit.plotting import set_plot_theme, theme_ae
from ae_toolkit.tables import TABLE_DEFAULTS, show_table


class PresentationTests(unittest.TestCase):
    def test_table_overrides_do_not_leak(self):
        data = pd.DataFrame({"value": [1]})
        options = {"paging": True, "scrollX": True}
        before = TABLE_DEFAULTS.copy()
        with patch("ae_toolkit.tables._show") as show:
            show_table(data, options=options, scrollX=False)
            show.assert_called_once_with(data, paging=True, scrollX=False)
            show.reset_mock()
            show_table(data)
            show.assert_called_once_with(data, **before)
        self.assertEqual(TABLE_DEFAULTS, before)
        self.assertEqual(options, {"paging": True, "scrollX": True})

    def test_theme_draws_and_can_be_overridden(self):
        previous = theme_get()
        try:
            set_plot_theme()
            plot = (
                ggplot(pd.DataFrame({"x": [1, 2], "y": [3, 4]}), aes("x", "y"))
                + geom_point()
            )
            figure = plot.draw()
            self.assertEqual(tuple(figure.get_size_inches()), (8.5, 5))
            figure = (plot + theme_ae(figure_size=(6, 4))).draw()
            self.assertEqual(tuple(figure.get_size_inches()), (6, 4))
        finally:
            theme_set(previous)
            plt.close("all")


if __name__ == "__main__":
    unittest.main()
