import sys
import pathlib
import pandas as pd

sys.path.insert(0, "/path/to/afmPyTools")  # folder that contains the afmPyTools package

from afmPyTools.afm_additional import Feedback
from afmPyTools.afm_plotting import Plot, PlotRanges, PanelRanges, AxisRange
from afmPyTools.afm_process import (
    split_approach_retract,
    transform,
    merge_curves,
    smooth_mastercurve,
)

main_path = pathlib.Path("demos/test_dataset")  # contains one folder per measurement
TrOrRe = ["trace", "retrace"]  # runs to process
k = 0.26365  # spring constant in N/m
R_eff = 1e-6  # effective radius in m

# One row per measurement folder: its name, then the fit ranges (see below)
fitranges_df = pd.DataFrame(
    [["example1", 0, 0.13, 0.35, 1]],
    columns=["Folder", "CC_low", "CC_high", "BL_low", "BL_high"],
)

# Axis ranges of the plots (see "Plot ranges" below)
plotranges = PlotRanges(
    cc=PanelRanges(sep=AxisRange.sym(1, 1)),
    bl=PanelRanges(F=AxisRange.sym(500, 200), FoR=AxisRange.sym(150, 100)),
    bl_zoom=PanelRanges(F=AxisRange.sym(250, 100), FoR=AxisRange.sym(75, 50)),
    inset_lin=PanelRanges(
        sep=AxisRange(-1, 26, 5),
        F=AxisRange(-0.5, 2.5, 0.5),
        FoR=AxisRange(-0.1, 1, 0.25),
    ),
    inset_log=PanelRanges(F=AxisRange(0.01, 100), FoR=AxisRange(0.01, 10)),
)

# 1) Split the raw .ibw files into approach (trace) and retraction (retrace)
split_approach_retract(main_path, fitranges_df, plot_width=5, feedback=Feedback.NONE)

# 2) Transform deflection vs sensor position into force vs separation
transform(
    main_path, fitranges_df, k, R_eff,
    FoR_threshold=10e-3, plotranges=plotranges, singleplot_width=4, ncols=5,
    nth=10, TrOrRe=TrOrRe, scale_inset="lin", plot=Plot.FoR, save=True,
)

# 3) Merge the curves of each run into one master curve
merge_curves(
    main_path, fitranges_df, TrOrRe, k,
    singleplot_width=5, plotranges=plotranges, nth=10, num_markers=3,
    auto_pick=True, multiples=1, plot=Plot.FoR, save=True,
)

# 4) Smooth the master curves
smooth_mastercurve(
    main_path, fitranges_df, TrOrRe, k,
    singleplot_width=5, plotranges=plotranges, nth=10, sigma=30,
    plot=Plot.FoR, save=True,
)
