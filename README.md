[![Test](https://github.com/haydenrob/afmPyTools/actions/workflows/tests.yml/badge.svg)](https://github.com/haydenrob/afmPyTools/actions/workflows/tests.yml)


# afmPyTools

Python tools for processing atomic force microscopy (AFM) force curves. Starting
from raw Igor `.ibw` files, the pipeline

1. **splits** every file into an approach (trace) and a retraction (retrace)
   curve,
2. **transforms** deflection vs. sensor position into force vs. separation
   (baseline subtraction, constant-compliance fit, contact point),
3. **merges** the curves of one measurement into a master curve, optionally
   excluding curves with poor fits, and
4. **smooths** the master curve with a Gaussian filter,

and writes the results (text files and overview figures) next to the raw data.
The code is file based: every step reads the files written by the previous one,
so intermediate results can be inspected or re-run individually.

The `.ibw` files have been tested with:
- Cypher ES AFM
- Bruker MFP-3D BIO AFM

## Installation

afmPyTools is not a pip-installable package (there is no `setup.py` or
`pyproject.toml`). Clone the repository and make the folder that contains the
`afmPyTools` directory importable, e.g. with `sys.path.insert(0, "/path/to/afmPyTools")`
or by working from the repository root.

Requirements:

- Python 3.10 or 3.11 (3.11 is used by the CI, 3.10 by the author)
- numpy, pandas, scipy, matplotlib
- the `igor` package (`pip install igor`) for reading `.ibw` files. It is imported
  unconditionally, so it is required even if you only want to use the plotting
  helpers.
- `tkinter` (optional; part of most Python installations, and included with conda).
  It is only used for the dialog that asks where to split a curve with several
  peaks. Without it (or without a display), the last peak is used and a message is
  printed.

`igor` uses `np.complex`, which was removed in NumPy 1.24, so **use NumPy < 1.24**
(the CI pins `numpy==1.23.5`). For example:

```bash
conda create -n afm python=3.10
conda activate afm
pip install numpy==1.23.5 pandas scipy matplotlib igor jupyter
```

## Quick start

Each measurement lives in its own folder below `main_path` and contains the raw
`.ibw` files directly (not in sub-folders). The example data in
`demos/test_dataset/example1` follows this layout.

```
main_path/
└── example1/
    ├── NaCl_1mM_B2C1_0000.ibw
    ├── NaCl_1mM_B2C1_0001.ibw
    └── ...
```

The file name must end with a number or ID that is unique within the folder,
separated by an underscore (`<name>_<id>.ibw`): the part after the last
underscore is used to name and match the intermediate files.

```python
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
```

A complete, commented version of this workflow is in the notebook
`demos/evaluation.ipynb` (run it from the `demos` folder);
`demos/Light_Force-evaluation-Template.ipynb` is a template of the same workflow
with plot ranges for lower forces.

### Units and conventions

All data are in SI units: deflection in V, separation in m, force in N,
sensitivity in V/m, spring constant `k` in N/m and effective radius `R_eff` in m.
**FoR** is the force divided by the effective radius, `F / R_eff`, in N/m. The
plots show nm, nN, mN/m and so on, controlled by `PlotUnits` (see below).

### Fit ranges

`fitranges_df` has one row per measurement. Its **first column** is the folder
name; the next four columns are used by position (the column names do not
matter) and are fractions of the number of points of a curve. After sorting,
point 0 is the point of highest force (in contact) and point 1 is the end of the
curve far from the surface:

| column | meaning |
| --- | --- |
| 2 | start of the constant-compliance fit |
| 3 | end of the constant-compliance fit (initial value, see below) |
| 4 | start of the baseline fit |
| 5 | end of the baseline fit |

The baseline is fitted first and subtracted. The constant-compliance line gives
the sensitivity and the contact point. `transform` then moves the end of the
constant-compliance range to the point where FoR is closest to `FoR_threshold`
and fits again, so the value in column 3 only determines the first fit. Use
`FoR_threshold` to choose the force above which the tip is assumed to be in hard
contact.

`split_approach_retract`, `merge_curves` and `smooth_mastercurve` only use the
folder names from `fitranges_df`.

### Fixed sensitivity (optional)

By default the sensitivity is fitted for every curve. `transform` can instead use a
fixed one:

- `cc_fitparams_df`: a DataFrame with a `slope_CC` (or `sensitivity`) column. Rows are
  matched by file name (`filename` column), then by measurement folder
  (`measurement`/`folder` column), then by row position.
- `cc_fitparams_source`: the name of a reference measurement folder. Its mean
  sensitivity (per run) is used for all folders. If that folder already has a
  `SavedData.txt`, it is reused without refitting; otherwise it is fitted first.

Use at most one of the two.

### Plot ranges

`plotranges` is a `PlotRanges` object. It holds the axis ranges of the overview
plots as `AxisRange(min, max, step)` values in display units (`AxisRange.sym(500, 200)`
is the range -500 to 500 with step 200), grouped by panel:

| field | panel |
| --- | --- |
| `cc` | constant-compliance plot (left) |
| `bl` | baseline plot (bottom) |
| `bl_zoom` | y ranges of the baseline plot in the zoomed smoothing plot |
| `inset_lin`, `inset_log` | inset with linear / logarithmic y axis (the log inset uses the separation range of the linear one unless it has its own; steps are only used for the linear inset) |
| `main` | read-only: separation of `bl`, force and FoR of `cc` |

Each panel (`PanelRanges`) has the axes `sep`, `F` (force) and `FoR`. The display
units are set with `PlotUnits` (defaults: nm for separation, nN for force and
mN/m for FoR, and pN and µN/m for force and FoR on the baseline axes); pass
`units=PlotUnits(...)` to change them.

Only three ranges can be left unset (`None`) to be chosen automatically from the
data: `bl.sep`, `cc.F` and `cc.FoR`. All others must be given. The old nested
dictionary format is still accepted by `transform`, `merge_curves` and
`smooth_mastercurve` and is converted with `PlotRanges.from_dict`.

## What each step does

| step | function | reads | writes |
| --- | --- | --- | --- |
| 1 | `split_approach_retract` | `*.ibw` | `txt/trace/TRACE_<name>_RAW.txt`, `txt/retrace/RETRACE_<name>_RAW.txt` |
| 2 | `transform` | `*_RAW.txt` | `Force_vs_Separation<id>.txt`, `SavedData.txt`, `fitranges.txt`, overview PNGs |
| 3 | `merge_curves` | the files of step 2 | `extra/separationMaster.txt`, `forceMaster.txt`, `forceMaster_FoR.txt`, `wavelist.txt`, PNGs |
| 4 | `smooth_mastercurve` | the master curves and `fitranges.txt` | `extra/*_smth*.txt`, PNGs |

- **Split:** the turning point between approach and retraction is found with
  `scipy.signal.find_peaks` on the deflection (peaks at least 90 % of the way up the
  deflection range with a prominence of at least 50 %). No peak: the data are split in
  the middle. One peak: split there. Several peaks of exactly equal height within
  100 points: the last one. Any other multiple-peak case opens a dialog where you
  choose the first peak, the last peak or the middle. The deflection is converted back to
  volts with the `InvOLS` stored in the file's notes. With `feedback=Feedback.OPEN` or
  `Feedback.CLOSED`, files whose `ForceMode` metadata does not match are listed
  in a warning (they are still processed).
- **Transform:** see "Fit ranges". Curves for which the fits fail are skipped (their
  rows in `SavedData.txt` are NaN). Old `Force_vs_Separation*.txt` files of the run are
  deleted first.
- **Merge:** all curves are converted from separation back to the (contact-referenced)
  sensor coordinate, concatenated and sorted, which preserves the mechanical coupling
  between force and separation. Nothing is averaged. With `auto_pick=True`, curves
  whose baseline or constant-compliance residual standard deviation is more than
  `multiples` standard deviations from the mean (and curves with failed fits) are
  excluded.
- **Smooth:** the force and FoR of the master curve are smoothed with
  `scipy.ndimage.gaussian_filter1d` (`sigma` is in data points; `0` disables smoothing)
  along the sensor coordinate and converted back to separation. With
  `plot_trace_retrace_overlay=True` an additional figure overlays trace and retrace.

The `plot` argument selects what is drawn: `Plot.none`, `Plot.force`, `Plot.FoR` or
`Plot.both`. `save=True` writes the figures as PNG files. `nth` only thins the plotted
points; it does not affect saved data. `singleplot_width` is the width of one cell of
the plot grid in inches.

## Output structure

Everything is written below `<main_path>/<measurement>/txt/`, once for each run
(`trace`, `retrace`):

```
txt/
├── <run>/
│   ├── TRACE_<name>_RAW.txt or RETRACE_<name>_RAW.txt   # step 1: two tab-separated
│   │                                                    #   columns, deflection (V) and zsnsr
│   ├── Force_vs_Separation/
│   │   ├── Force_vs_Separation<id>.txt   # step 2: separation, force, FoR
│   │   ├── SavedData.txt                 # fit parameters of every curve
│   │   ├── fitranges.txt                 # fit ranges actually used
│   │   └── F_vs_Sep_Transformation.png, FoR_vs_Sep_Transformation.png
│   └── extra/
│       ├── separationMaster.txt, forceMaster.txt, forceMaster_FoR.txt   # step 3
│       ├── wavelist.txt                  # curves that were merged
│       ├── separationMaster_smth.txt, forceMaster_smth.txt,
│       │   forceMaster_smth_FoR.txt      # step 4
│       └── F_vs_Sep_Merging.png, F_vs_Sep_Smoothing.png (and FoR_...)
└── extra/                                # only with plot_trace_retrace_overlay=True
    └── F_vs_Sep_Smoothing_Trace_Retrace_Overlay.png (and FoR_...)
```

The `F_vs_Sep_*` figures are only written with `Plot.force` or `Plot.both` and the
`FoR_vs_Sep_*` figures with `Plot.FoR` or `Plot.both`.

## File layout

- `afmPyTools/afm_process.py`: the four processing steps (`split_approach_retract`,
  `transform`, `merge_curves`, `smooth_mastercurve`) and helpers for the optional fixed
  sensitivity
- `afmPyTools/afm_additional.py`: `conversion` (deflection vs. zsnsr to force vs.
  separation), linear fits, curve masks, the `Feedback` enum and other utilities
- `afmPyTools/afm_plotting.py`: the `Plot` flag, the `PlotRanges` classes and the
  plotting helpers (grid layout, axes scaling, per-step plots)
- `afmPyTools/afm_import.py`: loaders for the text files written by the pipeline
  (`.ibw` files are read in `afm_process.py`)
- `demos/`: example notebooks and the example dataset `test_dataset/example1`
- `.github/workflows/tests.yml`: CI

## Notes

- Many functions print progress and create matplotlib figures, and
  `split_approach_retract` shows inspection plots (and may open a dialog) when a curve
  has no or several peaks. For batch processing use `plot=Plot.none` and a
  non-interactive backend (e.g. `MPLBACKEND=Agg`); the dialog is a tkinter window and
  is independent of the matplotlib backend. On a machine without tkinter or a display
  it is skipped and the last peak is used.
- The code expects the `InvOLS` (and, with a feedback check, `ForceMode`) entries in the
  `.ibw` notes. If your files use other keys, adapt the parsing in
  `split_approach_retract`. Files that raise an error are reported and skipped.
- Re-running a step overwrites its previous output.

## Development and tests

The CI (`.github/workflows/tests.yml`) runs two checks:

```bash
black --check -l80 afmPyTools
pytest --nbmake ./demos/evaluation.ipynb      # needs: pip install pytest nbmake nbclient nbformat
```

The second one executes `demos/evaluation.ipynb` on the example dataset; there are no
other unit tests. The notebook writes its results into `demos/test_dataset/example1/txt`,
which is checked in, so check `git status` after running it.

Contributions are welcome. Please open an issue for bugs or feature requests and
keep pull requests small. Document any change to the on-disk formats (`SavedData.txt`,
file names) so that downstream users stay compatible.

## License

BSD 3-Clause License, see the `LICENSE` file.

## Contact

For questions about the code or its intended use, open an issue or contact the
repository owner.
