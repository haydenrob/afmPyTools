import colorsys
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
from dataclasses import dataclass, field, replace
from enum import Flag, auto
from typing import Optional
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

from afmPyTools.afm_additional import *


class Plot(Flag):
    """
    Enables choosing the type of plot
    """

    none = 0
    force = auto()
    FoR = auto()
    both = force | FoR


@dataclass(frozen=True)
class AxisRange:
    """
    Range of one axis: `min`, `max` and major tick `step`.

    A value of None means "choose automatically" (see `dynamic_plotranges`).
    Values are given in display units (e.g. nm) unless stated otherwise.
    """

    min: Optional[float] = None
    max: Optional[float] = None
    step: Optional[float] = None

    @classmethod
    def sym(cls, half, step=None):
        """Symmetric range: AxisRange.sym(500, 200) -> -500 ... 500, step 200."""
        return cls(-half, half, step)

    def __mul__(self, factor):
        """Multiplies min, max and step by `factor` (None stays None)."""
        return AxisRange(
            *(None if v is None else v * factor for v in self._values())
        )

    def __truediv__(self, factor):
        """Divides min, max and step by `factor` (None stays None)."""
        return AxisRange(
            *(None if v is None else v / factor for v in self._values())
        )

    def _values(self):
        return self.min, self.max, self.step

    def filled(self):
        """Replaces None by harmless placeholders (min=1, max=2, step=1)."""
        return AxisRange(
            1 if self.min is None else self.min,
            2 if self.max is None else self.max,
            1 if self.step is None else self.step,
        )


@dataclass(frozen=True)
class PlotUnits:
    """
    Display units in SI: a value of 1e-9 for `sep` means separations are shown
    in nm. The `*_baseline` units are used on the baseline axes.
    """

    sep: float = 1e-9  # nm
    F: float = 1e-9  # nN
    F_baseline: float = 1e-12  # pN
    FoR: float = 1e-3  # mN/m
    FoR_baseline: float = 1e-6  # µN/m


@dataclass(frozen=True)
class PanelRanges:
    """Ranges of one sub-plot: separation, force and force over radius (FoR)."""

    sep: AxisRange = field(default_factory=AxisRange)
    F: AxisRange = field(default_factory=AxisRange)
    FoR: AxisRange = field(default_factory=AxisRange)

    def _map(self, f_sep, f_F, f_FoR):
        return PanelRanges(f_sep(self.sep), f_F(self.F), f_FoR(self.FoR))

    def filled(self):
        """Replaces all remaining None by placeholders (see `AxisRange.filled`)."""
        return PanelRanges(
            self.sep.filled(), self.F.filled(), self.FoR.filled()
        )


@dataclass(frozen=True)
class PlotRanges:
    """
    Axis ranges of the grid plots, in the display units given by `units`.

    Panels:
        cc         constant-compliance plot (left)
        bl         baseline plot (bottom)
        bl_zoom    y ranges of the baseline plot in the zoomed overview
        inset_lin  inset with linear y axis
        inset_log  inset with logarithmic y axis (steps unused; if its `sep` is
                   unset, the `sep` of `inset_lin` is used)
        main       (read-only) separation of `bl`, force/FoR of `cc`

    Only `bl.sep`, `cc.F` and `cc.FoR` can be left as None to have them chosen
    automatically from the data by `dynamic_plotranges`. Any other range that
    is left as None is drawn with a meaningless placeholder range (1 to 2), so
    set those explicitly.

    Example
    -------
    >>> PlotRanges(
    ...     cc=PanelRanges(sep=AxisRange.sym(1, 1)),
    ...     bl=PanelRanges(F=AxisRange.sym(500, 200)),
    ... )
    """

    units: PlotUnits = field(default_factory=PlotUnits)
    cc: PanelRanges = field(default_factory=PanelRanges)
    bl: PanelRanges = field(default_factory=PanelRanges)
    bl_zoom: PanelRanges = field(default_factory=PanelRanges)
    inset_lin: PanelRanges = field(default_factory=PanelRanges)
    inset_log: PanelRanges = field(default_factory=PanelRanges)

    @property
    def main(self):
        return PanelRanges(self.bl.sep, self.cc.F, self.cc.FoR)

    def inset(self, scale):
        """
        Inset ranges for scale "lin" or "log". An unset separation range of the
        log inset is taken from the linear one, so call this before `filled()`.
        """
        if scale == "lin":
            return self.inset_lin
        if scale == "log":
            sep = self.inset_log.sep
            if sep == AxisRange():
                sep = self.inset_lin.sep
            return replace(self.inset_log, sep=sep)
        raise ValueError(f'Inset scale must be "lin" or "log", got {scale!r}.')

    def scaled(self):
        """
        Returns the ranges in SI units (multiplied by the display units), as
        needed for the matplotlib axes. `units` is kept as it is.
        """
        u = self.units

        def panel(p, sep, F, FoR):
            return p._map(lambda a: a * sep, lambda a: a * F, lambda a: a * FoR)

        return PlotRanges(
            units=u,
            cc=panel(self.cc, u.sep, u.F, u.FoR),
            bl=panel(self.bl, u.sep, u.F_baseline, u.FoR_baseline),
            bl_zoom=panel(self.bl_zoom, u.sep, u.F_baseline, u.FoR_baseline),
            inset_lin=panel(self.inset_lin, u.sep, u.F, u.FoR),
            inset_log=panel(self.inset_log, u.sep, u.F, u.FoR),
        )

    def filled(self):
        """Replaces all remaining None by placeholders (see `AxisRange.filled`)."""

        return replace(
            self,
            cc=self.cc.filled(),
            bl=self.bl.filled(),
            bl_zoom=self.bl_zoom.filled(),
            inset_lin=self.inset_lin.filled(),
            inset_log=self.inset_log.filled(),
        )

    @classmethod
    def from_dict(cls, d):
        """
        Builds PlotRanges from the old nested dictionary format (values in SI
        units, as built in the former notebooks). Values are divided by the
        units again, so they may differ from the originals by rounding.
        """
        U = d["Units"]
        units = PlotUnits(
            U["sepunit"],
            U["Funit"],
            U["Funit_baseline"],
            U["FoRunit"],
            U["FoRunit_baseline"],
        )

        def ax(group, prefix, unit):
            g = d[group]
            names = [f"{prefix}min", f"{prefix}max", f"{prefix}steps"]
            return AxisRange(*(g.get(n) for n in names)) / unit

        CC, BL, IN = "Constant compliance", "Baseline", "Inset"

        def inset(scale):
            if scale == "lin":
                F = AxisRange(
                    d[IN]["Inset_Fmin_lin"],
                    d[IN]["Inset_Fmax_lin"],
                    d[IN].get("Inset_Fsteps"),
                )
                FoR = AxisRange(
                    d[IN]["Inset_FoRmin_lin"],
                    d[IN]["Inset_FoRmax_lin"],
                    d[IN].get("Inset_FoRsteps"),
                )
            else:
                F = AxisRange(d[IN]["Inset_Fmin_log"], d[IN]["Inset_Fmax_log"])
                FoR = AxisRange(
                    d[IN]["Inset_FoRmin_log"], d[IN]["Inset_FoRmax_log"]
                )
            sep = (
                ax(IN, "Inset_sep", U["sepunit"])
                if scale == "lin"
                else AxisRange()
            )
            return PanelRanges(
                sep, F / U["Funit"], FoR / U["FoRunit"]
            )  # log shares lin's sep

        return cls(
            units=units,
            cc=PanelRanges(
                ax(CC, "CC_sep", U["sepunit"]),
                ax(CC, "CC_F", U["Funit"]),
                ax(CC, "CC_FoR", U["FoRunit"]),
            ),
            bl=PanelRanges(
                ax(BL, "BL_sep", U["sepunit"]),
                ax(BL, "BL_F", U["Funit_baseline"]),
                ax(BL, "BL_FoR", U["FoRunit_baseline"]),
            ),
            bl_zoom=PanelRanges(
                F=ax(BL, "BL_Zoom_F", U["Funit_baseline"]),
                FoR=ax(BL, "BL_Zoom_FoR", U["FoRunit_baseline"]),
            ),
            inset_lin=inset("lin"),
            inset_log=inset("log"),
        )

    @classmethod
    def coerce(cls, obj):
        """
        Returns `obj` if it is a PlotRanges and converts old-style dicts.
        None or an empty dict give the default (fully automatic) ranges.
        """
        if isinstance(obj, cls):
            return obj
        if obj is None or obj == {}:
            return cls()
        if isinstance(obj, dict):
            return cls.from_dict(obj)
        raise TypeError(
            f"Expected PlotRanges (or legacy dict), got {type(obj).__name__}."
        )


def highlight_fitranges(ax, fitranges_save, mode="force"):
    """
    Highlights the median fit ranges of all curves (from `fitranges_save`, as
    written by `transform`) in yellow: the constant-compliance force (or FoR)
    range on the constant-compliance axes `ax[0, 0]` and the baseline
    separation range on the baseline axes `ax[1, 1]`.
    """
    fitranges_median = fitranges_save.median(numeric_only=True)
    if mode == "force":
        ax[0, 0].axhspan(
            fitranges_median["CC_lowlim_force / N"],
            fitranges_median["CC_highlim_force / N"],
            color="yellow",
            alpha=0.25,
            zorder=0,
        )
        ax[1, 1].axvspan(
            fitranges_median["BL_lowlim_separation / m"],
            fitranges_median["BL_highlim_separation / m"],
            color="yellow",
            alpha=0.25,
            zorder=0,
        )
    elif mode == "FoR":
        ax[0, 0].axhspan(
            fitranges_median["CC_lowlim_FoR / N/m"],
            fitranges_median["CC_highlim_FoR / N/m"],
            color="yellow",
            alpha=0.25,
            zorder=0,
        )
        ax[1, 1].axvspan(
            fitranges_median["BL_lowlim_separation / m"],
            fitranges_median["BL_highlim_separation / m"],
            color="yellow",
            alpha=0.25,
            zorder=0,
        )
    else:
        print("Attention! The mode (force or FoR) is ill-defined.")
        return


def cal_scaling_factor(figwidth, ref_figwidth=10):
    """
    Scales the sizes in points (fontsize, pads, etc) for a given figwidth relative to ref_figwidth
    """

    scaling_factor = figwidth / ref_figwidth

    return scaling_factor


def dynamic_plotranges(separation, force, FoR, plotranges):
    """
    Returns a copy of `plotranges` in which the automatic ranges are chosen to
    fit the data. Only three ranges are chosen automatically: the baseline
    separation (`bl.sep`) and the force and FoR ranges of the constant-
    compliance plot (`cc.F`, `cc.FoR`), which the main plot shares. Each is
    replaced as a whole (min, max and step) if and only if its `max` is None;
    ranges that are already set are kept.

    The maximum separation is taken as the last separation value, and the
    maximum force and FoR (F / R_eff) as the first force and FoR values, i.e.
    the curves are assumed to be sorted by increasing separation and to start
    at maximum force (contact). The thresholds assume that the units in
    `plotranges.units` correspond to nm / nN / mN m^-1.
    """

    units = plotranges.units
    sep_max = separation.iat[-1] / units.sep
    F_max, FoR_max = (
        force.iat[0] / units.F,
        FoR.iat[0] / units.FoR,
    )  # Uses that force curves were split at maximum force and start from contact

    result = plotranges

    # --- x range ---#
    if plotranges.bl.sep.max is None:
        if sep_max >= 600:
            sep = AxisRange(-50, 1050, 200)
        elif 400 <= sep_max < 600:
            sep = AxisRange(-25, 525, 100)
        else:
            sep = AxisRange(-15, 315, 50)
        result = replace(result, bl=replace(result.bl, sep=sep))

    # --- y range: force ---#
    if plotranges.cc.F.max is None:
        if F_max >= 140:
            F = AxisRange(-25, 200, 50)
        elif 70 <= F_max < 140:
            F = AxisRange(-12.5, 130, 25)
        elif 40 <= F_max < 70:
            F = AxisRange(-5, 65, 10)
        else:
            F = AxisRange(-2.5, 32.5, 5)
        result = replace(result, cc=replace(result.cc, F=F))

    # --- y range: FoR ---#
    if plotranges.cc.FoR.max is None:
        if FoR_max >= 70:
            FoR_range = AxisRange(-12.5, 130, 25)
        elif 40 <= FoR_max < 70:
            FoR_range = AxisRange(-5, 65, 10)
        elif 20 <= FoR_max < 40:
            FoR_range = AxisRange(-2.5, 32.5, 5)
        else:
            FoR_range = AxisRange(-1, 16, 2.5)
        result = replace(result, cc=replace(result.cc, FoR=FoR_range))

    return result


def _style_axes(ax, sep, y, ticks_x, ticks_y, log=False):
    """
    Sets limits, tick locators and tick formatters of one axes. With
    `log=True` the y axis is logarithmic and its steps are not used.
    """

    ax.set_xlim(sep.min, sep.max)
    ax.xaxis.set_major_formatter(ticks_x)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(sep.step))
    ax.xaxis.set_minor_locator(ticker.AutoMinorLocator(2))

    ax.set_ylim(y.min, y.max)
    if log:
        ax.set_yscale("log")
    else:
        ax.yaxis.set_major_locator(ticker.MultipleLocator(y.step))
        ax.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    ax.yaxis.set_major_formatter(ticks_y)


def scale_axes(ax, ax_ins, plotranges, scale_inset, mode="force"):
    """
    Applies `plotranges` (a PlotRanges in display units) to the four axes of a
    grid cell (as returned by `plot_cell`) and to its inset.

    `scale_inset` is "lin" or "log", `mode` is "force" or "FoR". Ranges that
    are still None are replaced by placeholders, so that the axes can be
    created before the automatic ranges are known.
    """

    if scale_inset not in ("lin", "log"):
        print("Attention! The scale of the inset is ill-defined.")
        return
    if mode not in ("force", "FoR"):
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        mode = "force"

    # --- Ranges in SI units ---#
    pr = plotranges.scaled()
    units = pr.units
    inset = pr.inset(scale_inset).filled()  # Resolve shared sep before filling
    pr = pr.filled()  # None replaced by placeholders

    # --- Ticks: axes show display units ---#
    if mode == "force":
        unit, unit_baseline = units.F, units.F_baseline
        pick = lambda panel: panel.F
    else:
        unit, unit_baseline = units.FoR, units.FoR_baseline
        pick = lambda panel: panel.FoR
    ticks_x = ticker.FuncFormatter(lambda x, pos: "{0:g}".format(x / units.sep))
    ticks_y = ticker.FuncFormatter(lambda y, pos: "{0:g}".format(y / unit))
    ticks_y_baseline = ticker.FuncFormatter(
        lambda y, pos: "{0:g}".format(y / unit_baseline)
    )

    _style_axes(ax[0, 0], pr.cc.sep, pick(pr.cc), ticks_x, ticks_y)
    _style_axes(ax[1, 1], pr.bl.sep, pick(pr.bl), ticks_x, ticks_y_baseline)
    _style_axes(ax[0, 1], pr.main.sep, pick(pr.main), ticks_x, ticks_y)
    _style_axes(
        ax_ins,
        inset.sep,
        pick(inset),
        ticks_x,
        ticks_y,
        log=(scale_inset == "log"),
    )


def plot_grid(singleplot_width, nrows, ncols):
    """
    Creates large plot area for the grid of single plots
    """

    singleplot_height = singleplot_width
    fig_w, fig_h = ncols * singleplot_width, nrows * singleplot_height
    fig = plt.figure(figsize=(fig_w, fig_h))

    return fig


def cal_cell(num, nrows, ncols):
    """
    Calculates position and size of grid cell from number of file and number of columns
    """

    row, col = divmod(num, ncols)  # Calculate indices of current plot
    left = col / ncols
    bottom = 1 - (row + 1) / nrows
    width = 1 / ncols
    height = 1 / nrows
    cell_rect = [
        left,
        bottom,
        width,
        height,
    ]  # Calculate position and size of current cell

    return cell_rect


def plot_cell(
    fig,
    cell_rect,
    scaling_factor,
    plotranges,
    scale_inset,
    mode="force",
    title=None,
):
    """
    Creates one cell of the plot grid on `fig` at `cell_rect` ([left, bottom,
    width, height] in figure fractions): constant-compliance axes (left),
    main axes (top right), baseline axes (bottom) and an inset in the main
    axes (`scale_inset` is "lin" or "log"). The axis ranges are set via
    `scale_axes` and, if `title` is given, it is shown as the inset legend.
    `mode` is "force" or "FoR".

    Returns the 2x2 axes array and the inset axes. The array is
    [[constant compliance, main], [hidden, baseline]]; the bottom-left axes
    only fills the corner and is switched off.

    Note: this also sets global matplotlib rcParams (via `plt.rc`) scaled by
    `scaling_factor`.
    """

    # --- Axes General ---#
    plt.rc(
        "axes",
        linewidth=2 * scaling_factor,
        labelsize=36 * scaling_factor,
        facecolor="white",
        labelpad=10 * scaling_factor,
        axisbelow=False,
        grid=False,
    )
    plt.rc("axes", titlesize=36 * scaling_factor, titlepad=20 * scaling_factor)

    # --- X-Axis ---#
    plt.rc(
        "xtick",
        direction="in",
        labelsize=28 * scaling_factor,
        bottom=True,
        top=True,
    )
    plt.rc(
        "xtick.major",
        width=2 * scaling_factor,
        size=8 * scaling_factor,
        pad=12 * scaling_factor,
    )
    plt.rc("xtick.minor", width=2 * scaling_factor, size=4 * scaling_factor)

    # --- Y-Axis ---#
    plt.rc(
        "ytick",
        direction="in",
        labelsize=28 * scaling_factor,
        left=True,
        right=True,
    )
    plt.rc(
        "ytick.major",
        width=2 * scaling_factor,
        size=8 * scaling_factor,
        pad=12 * scaling_factor,
    )
    plt.rc("ytick.minor", width=2 * scaling_factor, size=4 * scaling_factor)

    # --- Legend --- #
    plt.rc(
        "legend",
        edgecolor="black",
        facecolor="white",
        framealpha=1,
        fontsize=16 * scaling_factor,
        title_fontsize=16 * scaling_factor,
        markerscale=1,
        handlelength=1.5,
        handletextpad=0.4,
        labelspacing=0.3,
        borderpad=0.3,
        borderaxespad=0.6,
        fancybox=False,
    )

    # --- Inner rectangle: space for labels ---#
    if mode == "force":
        margin = 0.1  # Space around each plot in the grid for labels
    elif mode == "FoR":
        margin = 0.12  # Space around each plot in the grid for labels
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        margin = 0.1  # Space around each plot in the grid for labels
    inner_rect = [margin, margin, 1 - 2 * margin, 1 - 2 * margin]

    # --- Defining the dimensions ---#
    main_width, gap = (
        0.725,
        0.07,
    )  # Main plot in the top right will be square, the rest is calculated according to width and gap
    main_height = main_width

    # --- Define main plot ---#
    main_left, main_bottom = 1 - main_width, 1 - main_height
    ax_main = fig.add_axes(
        rel_to_abs_pos(
            [main_left, main_bottom, main_width, main_height],
            cell_rect,
            inner_rect,
        )
    )
    ax_main.set_box_aspect(1)

    # --- Define constant compliance plot ---#
    CC_width = 1 - main_width - gap
    ax_CC = fig.add_axes(
        rel_to_abs_pos(
            [main_left - CC_width - gap, main_bottom, CC_width, main_height],
            cell_rect,
            inner_rect,
        )
    )

    # --- Define baseline plot ---#
    BL_height = 1 - main_height - gap
    ax_BL = fig.add_axes(
        rel_to_abs_pos(
            [main_left, main_bottom - BL_height - gap, main_width, BL_height],
            cell_rect,
            inner_rect,
        )
    )

    # --- Define bottom left plot ---#
    ax_bl = fig.add_axes(
        rel_to_abs_pos(
            [
                main_left - CC_width - gap,
                main_bottom - BL_height - gap,
                CC_width,
                BL_height,
            ],
            cell_rect,
            inner_rect,
        )
    )
    ax_bl.axis("off")

    ax = np.array([[ax_CC, ax_main], [ax_bl, ax_BL]])

    # --- Modify plots ---#

    # Constant compliance
    ax[0, 0].tick_params(axis="x", labelsize=20 * scaling_factor)
    ax[0, 0].axhline(0, color="black", linewidth=2 * scaling_factor)
    ax[0, 0].axvline(0, color="black", linewidth=2 * scaling_factor)
    ax[0, 0].set_xlabel("$h$ / nm", fontsize=20 * scaling_factor)
    if mode == "force":
        ax[0, 0].set_ylabel("$F$ / nN")
    elif mode == "FoR":
        ax[0, 0].set_ylabel(
            "$F\,R^{-1}_{\mathrm{eff}}$ / $\mathrm{mN\,m}^{-1}$"
        )
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        ax[0, 0].set_ylabel("$F$ / nN")

    # Baseline
    ax[1, 1].tick_params(axis="y", labelsize=20 * scaling_factor)
    ax[1, 1].axhline(0, color="black", linewidth=2 * scaling_factor)
    ax[1, 1].axvline(0, color="black", linewidth=2 * scaling_factor)
    ax[1, 1].set_xlabel("$h$ / nm")
    if mode == "force":
        ax[1, 1].set_ylabel("$F$ / pN", fontsize=20 * scaling_factor)
    elif mode == "FoR":
        ax[1, 1].set_ylabel(
            "$F\,R^{-1}_{\mathrm{eff}}$" + "\n" + "$\mathrm{µN\,m}^{-1}$",
            fontsize=20 * scaling_factor,
        )
        # ax[1,1].set_ylabel('$F\,R^{-1}_{\mathrm{eff}}$ / $\mathrm{µN\,m}^{-1}$', fontsize=24*scaling_factor)
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        ax[1, 1].set_ylabel("$F$ / pN", fontsize=20 * scaling_factor)

    # Main
    ax[0, 1].tick_params(labelbottom=False, labelleft=False)
    ax[0, 1].axhline(0, color="black", linewidth=2 * scaling_factor)
    ax[0, 1].axvline(0, color="black", linewidth=2 * scaling_factor)

    # Inset
    ax_ins = inset_axes(
        ax[0, 1], width="70%", height="70%", borderpad=3 * scaling_factor
    )
    if (
        scale_inset == "log"
    ):  # Either log scale or lin scale with defined step size
        ax_ins.set_yscale("log")
    else:
        ax_ins.axhline(0, color="black", linewidth=2 * scaling_factor)
    ax_ins.tick_params(labelsize=20 * scaling_factor)
    ax_ins.axvline(0, color="black", linewidth=2 * scaling_factor)

    # Axes ranges
    scale_axes(ax, ax_ins, plotranges, scale_inset, mode)

    # --- Optional: Filename as title ---#
    if title is not None:
        leg = ax_ins.legend(
            [], [], title=f"{title}", loc="upper right", alignment="center"
        )
        leg.get_frame().set_linewidth(2 * scaling_factor)
        leg._legend_box.sep = 0

    return ax, ax_ins


def save_mastercurves(
    separationMaster, forceMaster, forcemaster_FoR, save_path
):
    """
    Saves the master curves for separation, force and FoR to text files. Also works for the smoothed versions
    """

    savename_separation = separationMaster.name + ".txt"
    savename_force = forceMaster.name + ".txt"
    savename_FoR = forcemaster_FoR.name + ".txt"
    separationMaster.to_csv(save_path / savename_separation, index=False)
    forceMaster.to_csv(save_path / savename_force, index=False)
    forcemaster_FoR.to_csv(save_path / savename_FoR, index=False)


def plot_inspection(
    data, peaks, Point_numbers, peak, plot_width, scaling_factor
):
    """
    Plot deflection vs point number with the approach/retraction split and
    the detected peaks marked. Returns the figure and axes.
    """

    # --- Axes General ---#
    plt.rc(
        "axes",
        linewidth=2 * scaling_factor,
        labelsize=36 * scaling_factor,
        facecolor="white",
        labelpad=10 * scaling_factor,
        axisbelow=False,
        grid=False,
    )
    plt.rc("axes", titlesize=36 * scaling_factor, titlepad=20 * scaling_factor)

    # --- X-Axis ---#
    plt.rc(
        "xtick",
        direction="in",
        labelsize=28 * scaling_factor,
        bottom=True,
        top=True,
    )
    plt.rc(
        "xtick.major",
        width=2 * scaling_factor,
        size=8 * scaling_factor,
        pad=12 * scaling_factor,
    )
    plt.rc("xtick.minor", width=2 * scaling_factor, size=4 * scaling_factor)

    # --- Y-Axis ---#
    plt.rc(
        "ytick",
        direction="in",
        labelsize=28 * scaling_factor,
        left=True,
        right=True,
    )
    plt.rc(
        "ytick.major",
        width=2 * scaling_factor,
        size=8 * scaling_factor,
        pad=12 * scaling_factor,
    )
    plt.rc("ytick.minor", width=2 * scaling_factor, size=4 * scaling_factor)

    # --- Legend ---#
    plt.rc(
        "legend",
        edgecolor="black",
        facecolor="white",
        framealpha=1,
        fontsize=28 * scaling_factor,
        title_fontsize=36 * scaling_factor,
        markerscale=1,
        handlelength=1.5,
        handletextpad=0.4,
        labelspacing=0.3,
        borderpad=0.3,
        borderaxespad=0.6,
        fancybox=False,
    )

    plot_height = plot_width  # Square plot
    fig, ax = plt.subplots(
        nrows=1,
        ncols=1,
        figsize=(plot_width, plot_height),
        subplot_kw=dict(box_aspect=1),
        layout="constrained",
    )

    # --- Plotting ---#
    ax.xaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    ax.set_xlabel(r"Datapoint #")

    ax.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    ax.set_ylabel(r"DeflV / V")

    ax.plot(
        Point_numbers[: peak + 1],
        data[: peak + 1, 1],
        marker=".",
        linestyle="",
        color="red",
        markersize=7 * scaling_factor,
        zorder=2,
        label="Approach",
    )
    ax.plot(
        Point_numbers[peak + 1 : 2 * peak + 1],
        data[peak + 1 : 2 * peak + 1, 1],
        marker=".",
        linestyle="",
        color="blue",
        markersize=7 * scaling_factor,
        zorder=1.5,
        label="Retraction",
    )
    ax.plot(
        Point_numbers,
        data[:, 1],
        marker=".",
        linestyle="",
        color="black",
        markersize=7 * scaling_factor,
        zorder=1,
        label="Full Data",
    )
    ax.plot(
        Point_numbers[peaks],
        data[peaks, 1],
        marker="o",
        linestyle="",
        color="fuchsia",
        markersize=12 * scaling_factor,
        markeredgewidth=3 * scaling_factor,
        label="Peaks",
    )  # Red dots at peaks

    leg = ax.legend(alignment="center")
    leg.get_frame().set_linewidth(2 * scaling_factor)
    leg._legend_box.sep = 0

    return fig, ax


def rel_to_abs_pos(local_rect, cell_rect, inner_rect=[0, 0, 1, 1]):
    """
    Transforms the position of the subplots within a single plot to the positions in the large grid
    """

    l, b, w, h = local_rect
    L, B, W, H = cell_rect
    il, ib, iw, ih = inner_rect

    abs_left = L + il * W + l * W * iw
    abs_bottom = B + ib * H + b * H * ih
    abs_width = w * W * iw
    abs_height = h * H * ih

    return [abs_left, abs_bottom, abs_width, abs_height]


def plot_data_in_cell(ax, ax_ins, x, y, idx, fitranges, scaling_factor):
    """
    Plots one transformed curve (y vs separation x) into the constant-
    compliance, baseline and main axes and the inset of a grid cell. Points
    inside the fit ranges (row `idx` of `fitranges`, fractions of the curve
    length) are red, all others dark grey.
    """

    # --- Marker style ---#
    markersize = 2 * scaling_factor
    markercolor_data = "darkgrey"  # Data color
    markercolor_fits = "red"  # Fit color

    # --- Fit ranges ---#
    num_pnts = len(x)
    CC_lowlim_idx = round(fitranges.iloc[idx, 0] * num_pnts)
    CC_highlim_idx = round(fitranges.iloc[idx, 1] * num_pnts)
    BL_lowlim_idx = round(fitranges.iloc[idx, 2] * num_pnts)
    BL_highlim_idx = round(fitranges.iloc[idx, 3] * num_pnts)

    fit_indices = np.r_[
        CC_lowlim_idx:CC_highlim_idx, BL_lowlim_idx:BL_highlim_idx
    ]
    fit_mask = np.zeros_like(x, dtype=bool)
    fit_mask[fit_indices] = True  # Create mask for the fits
    data_mask = ~fit_mask  # Create mask for the data

    # Constant compliance
    ax[0, 0].plot(
        x[data_mask],
        y[data_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_data,
        linewidth=0,
    )
    ax[0, 0].plot(
        x[fit_mask],
        y[fit_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_fits,
        linewidth=0,
    )

    # Baseline
    ax[1, 1].plot(
        x[data_mask],
        y[data_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_data,
        linewidth=0,
    )
    ax[1, 1].plot(
        x[fit_mask],
        y[fit_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_fits,
        linewidth=0,
    )

    # Main
    ax[0, 1].plot(
        x[data_mask],
        y[data_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_data,
        linewidth=0,
    )
    ax[0, 1].plot(
        x[fit_mask],
        y[fit_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_fits,
        linewidth=0,
    )

    # Inset
    ax_ins.plot(
        x[data_mask],
        y[data_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_data,
        linewidth=0,
    )
    ax_ins.plot(
        x[fit_mask],
        y[fit_mask],
        marker=".",
        markersize=markersize,
        color=markercolor_fits,
        linewidth=0,
    )


def darken_color(color, amount=0.6):
    """
    Darkens an RGBA tuple by multiplying its lightness (HLS) with `amount`.
    """
    r, g, b, a = color
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = max(0, min(1, l * amount))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return r, g, b, a


def create_colormaps(n):
    """
    Creates equidistant colormap with n entries (viridis_r), plus a darkened
    copy of it. For n == 1 the single color is the first of the colormap.
    """

    cmap = matplotlib.colormaps["viridis_r"]
    colormap = [cmap(i / max(n - 1, 1)) for i in range(n)]
    colormap_dark = [darken_color(color) for color in colormap]

    return colormap, colormap_dark


def plot_merged(ax, ax_ins, x, y, color, scaling_factor, number=None):
    """
    Plots one curve (y vs separation x) in `color` into the constant-compliance,
    baseline and main axes and the inset of a grid cell. If `number` is given,
    the inset line is labelled with it (used for the legend).
    """

    # --- Marker style ---#
    markersize = 2 * scaling_factor
    markercolor = color  # Data color

    # Constant compliance
    ax[0, 0].plot(
        x, y, marker=".", markersize=markersize, color=markercolor, linewidth=0
    )

    # Baseline
    ax[1, 1].plot(
        x, y, marker=".", markersize=markersize, color=markercolor, linewidth=0
    )

    # Main
    ax[0, 1].plot(
        x, y, marker=".", markersize=markersize, color=markercolor, linewidth=0
    )

    # Inset
    if number is not None:
        ax_ins.plot(
            x,
            y,
            marker=".",
            markersize=markersize,
            color=markercolor,
            linewidth=0,
            label=f"{number}",
        )
    else:
        ax_ins.plot(
            x,
            y,
            marker=".",
            markersize=markersize,
            color=markercolor,
            linewidth=0,
        )


def zoom(ax, ymin, ymax, ysteps):
    """
    Changes the y scaling of the subplot ax
    """

    ax.set_ylim(ymin, ymax)
    ax.yaxis.set_major_locator(ticker.MultipleLocator(ysteps))
    ax.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))


def plot_smoothed(ax, ax_ins, x, x_smth, y, y_smth, scaling_factor):
    """
    Plots a master curve (x, y; dark grey) and its smoothed version (x_smth,
    y_smth; red) into the constant-compliance, baseline and main axes and the
    inset of a grid cell.
    """

    # --- Marker style ---#
    markersize = 2 * scaling_factor
    markercolor = "darkgrey"  # Color of master curves
    markercolor_smth = "red"  # Color of smoothed master curves

    # Constant compliance
    ax[0, 0].plot(
        x,
        y,
        marker=".",
        markersize=markersize,
        color=markercolor,
        linewidth=0,
        zorder=1,
    )
    ax[0, 0].plot(
        x_smth,
        y_smth,
        marker=".",
        markersize=markersize,
        color=markercolor_smth,
        linewidth=0,
        zorder=2,
    )

    # Baseline
    ax[1, 1].plot(
        x,
        y,
        marker=".",
        markersize=markersize,
        color=markercolor,
        linewidth=0,
        zorder=1,
    )
    ax[1, 1].plot(
        x_smth,
        y_smth,
        marker=".",
        markersize=markersize,
        color=markercolor_smth,
        linewidth=0,
        zorder=2,
    )

    # Main
    ax[0, 1].plot(
        x,
        y,
        marker=".",
        markersize=markersize,
        color=markercolor,
        linewidth=0,
        zorder=1,
    )
    ax[0, 1].plot(
        x_smth,
        y_smth,
        marker=".",
        markersize=markersize,
        color=markercolor_smth,
        linewidth=0,
        zorder=2,
    )

    # Inset
    ax_ins.plot(
        x,
        y,
        marker=".",
        markersize=markersize,
        color=markercolor,
        linewidth=0,
        zorder=1,
    )
    ax_ins.plot(
        x_smth,
        y_smth,
        marker=".",
        markersize=markersize,
        color=markercolor_smth,
        linewidth=0,
        zorder=2,
    )
