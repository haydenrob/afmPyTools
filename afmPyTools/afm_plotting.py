import colorsys
import copy
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
from enum import Flag, auto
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


def highlight_fitranges(ax, fitranges_save, mode="force"):
    """
    Calculates median of the fit ranges and highlights them in the plots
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


def replace_nones(obj, replacement, parent_key=None):
    """
    Scans object for 'Nones' and replaces them by 'replacement'
    """

    if isinstance(obj, dict):  # In case of dictionary
        return {
            k: replace_nones(v, replacement, parent_key=k)
            for k, v in obj.items()
        }
    elif isinstance(obj, list):  # In case of list
        return [replace_nones(i, replacement, parent_key=k) for i in obj]
    elif isinstance(obj, tuple):  # In case of tuple
        return tuple(replace_nones(i, replacement, parent_key=k) for i in obj)
    elif obj is None:  # In case object itself is 'None'
        if (
            "max" in parent_key
        ):  # Double the 'max' values to avoid problems with the plotting
            return 2 * replacement
        else:
            return replacement
    else:
        return obj


def cal_scaling_factor(figwidth, ref_figwidth=10):
    """
    Scales the sizes in points (fontsize, pads, etc) for a given figwidth relative to ref_figwidth
    """

    scaling_factor = figwidth / ref_figwidth

    return scaling_factor


def dynamic_plotranges(separation, force, FoR, plotranges):
    """
    Takes the maximum separation, force and normalized force from the data and calculates appropriate axes ranges
    """

    # --- Extract units ---#
    sepunit = plotranges["Units"]["sepunit"]
    Funit, Funit_baseline = (
        plotranges["Units"]["Funit"],
        plotranges["Units"]["Funit_baseline"],
    )
    FoRunit, FoRunit_baseline = (
        plotranges["Units"]["FoRunit"],
        plotranges["Units"]["FoRunit_baseline"],
    )

    # --- Extract maxima for dynamic plotting ---#
    sep_max = separation.iat[-1] / sepunit
    F_max, FoR_max = (
        force.iat[0] / Funit,
        FoR.iat[0] / FoRunit,
    )  # Uses that force curves were split at maximum force and start from contact

    plotranges_temp = copy.deepcopy(plotranges)  # Copy dictionary

    # --- x range ---#
    if plotranges["Baseline"]["BL_sepmax"] is None:
        if sep_max >= 600:
            BL_sepmax = 1050
            BL_sepmin = -50
            BL_sepsteps = 200
        elif 400 <= sep_max < 600:
            BL_sepmax = 525
            BL_sepmin = -25
            BL_sepsteps = 100
        elif sep_max < 400:
            BL_sepmax = 315
            BL_sepmin = -15
            BL_sepsteps = 50

        plotranges_temp["Baseline"]["BL_sepmax"] = BL_sepmax * sepunit
        plotranges_temp["Baseline"]["BL_sepmin"] = BL_sepmin * sepunit
        plotranges_temp["Baseline"]["BL_sepsteps"] = BL_sepsteps * sepunit
        plotranges_temp["Main"]["Main_sepmax"] = BL_sepmax * sepunit
        plotranges_temp["Main"]["Main_sepmin"] = BL_sepmin * sepunit
        plotranges_temp["Main"]["Main_sepsteps"] = BL_sepsteps * sepunit

    # --- y range ---#
    # Force
    if plotranges["Constant compliance"]["CC_Fmax"] is None:
        if F_max >= 140:
            CC_Fmax = 200
            CC_Fmin = -25
            CC_Fsteps = 50
        elif 70 <= F_max < 140:
            CC_Fmax = 130
            CC_Fmin = -12.5
            CC_Fsteps = 25
        elif 40 <= F_max < 70:
            CC_Fmax = 65
            CC_Fmin = -5
            CC_Fsteps = 10
        elif F_max < 40:
            CC_Fmax = 32.5
            CC_Fmin = -2.5
            CC_Fsteps = 5

        plotranges_temp["Constant compliance"]["CC_Fmax"] = CC_Fmax * Funit
        plotranges_temp["Constant compliance"]["CC_Fmin"] = CC_Fmin * Funit
        plotranges_temp["Constant compliance"]["CC_Fsteps"] = CC_Fsteps * Funit
        plotranges_temp["Main"]["Main_Fmax"] = CC_Fmax * Funit
        plotranges_temp["Main"]["Main_Fmin"] = CC_Fmin * Funit
        plotranges_temp["Main"]["Main_Fsteps"] = CC_Fsteps * Funit

    # FoR
    if plotranges["Constant compliance"]["CC_FoRmax"] is None:
        if FoR_max >= 70:
            CC_FoRmax = 130
            CC_FoRmin = -12.5
            CC_FoRsteps = 25
        elif 40 <= FoR_max < 70:
            CC_FoRmax = 65
            CC_FoRmin = -5
            CC_FoRsteps = 10
        elif 20 <= FoR_max < 40:
            CC_FoRmax = 32.5
            CC_FoRmin = -2.5
            CC_FoRsteps = 5
        elif FoR_max < 20:
            CC_FoRmax = 16
            CC_FoRmin = -1
            CC_FoRsteps = 2.5

        plotranges_temp["Constant compliance"]["CC_FoRmax"] = (
            CC_FoRmax * FoRunit
        )
        plotranges_temp["Constant compliance"]["CC_FoRmin"] = (
            CC_FoRmin * FoRunit
        )
        plotranges_temp["Constant compliance"]["CC_FoRsteps"] = (
            CC_FoRsteps * FoRunit
        )
        plotranges_temp["Main"]["Main_FoRmax"] = CC_FoRmax * FoRunit
        plotranges_temp["Main"]["Main_FoRmin"] = CC_FoRmin * FoRunit
        plotranges_temp["Main"]["Main_FoRsteps"] = CC_FoRsteps * FoRunit

    return plotranges_temp


def scale_axes(ax, ax_ins, plotranges, scale_inset, mode="force"):

    # --- Replace 'Nones' by default values ---#
    plotranges_temp = copy.deepcopy(plotranges)
    plotranges_temp = replace_nones(
        plotranges_temp, 1
    )  # Necessary in case the automatic fit ranges haven't been set yet, so 'plotranges' still contains 'Nones'

    # --- Plot ranges ---#
    # Units
    Units = plotranges_temp["Units"]
    sepunit = Units["sepunit"]
    Funit, Funit_baseline = Units["Funit"], Units["Funit_baseline"]
    FoRunit, FoRunit_baseline = Units["FoRunit"], Units["FoRunit_baseline"]

    # Constant compliance
    Constant_compliance = plotranges_temp["Constant compliance"]
    CC_sepsteps, CC_Fsteps, CC_FoRsteps = (
        Constant_compliance["CC_sepsteps"],
        Constant_compliance["CC_Fsteps"],
        Constant_compliance["CC_FoRsteps"],
    )
    CC_sepmin, CC_sepmax, CC_Fmin, CC_Fmax, CC_FoRmin, CC_FoRmax = (
        Constant_compliance["CC_sepmin"],
        Constant_compliance["CC_sepmax"],
        Constant_compliance["CC_Fmin"],
        Constant_compliance["CC_Fmax"],
        Constant_compliance["CC_FoRmin"],
        Constant_compliance["CC_FoRmax"],
    )

    # Baseline
    Baseline = plotranges_temp["Baseline"]
    BL_sepsteps, BL_Fsteps, BL_FoRsteps = (
        Baseline["BL_sepsteps"],
        Baseline["BL_Fsteps"],
        Baseline["BL_FoRsteps"],
    )
    BL_sepmin, BL_sepmax, BL_Fmin, BL_Fmax, BL_FoRmin, BL_FoRmax = (
        Baseline["BL_sepmin"],
        Baseline["BL_sepmax"],
        Baseline["BL_Fmin"],
        Baseline["BL_Fmax"],
        Baseline["BL_FoRmin"],
        Baseline["BL_FoRmax"],
    )

    # Inset
    Inset = plotranges_temp["Inset"]
    Inset_sepsteps, Inset_sepmin, Inset_sepmax = (
        Inset["Inset_sepsteps"],
        Inset["Inset_sepmin"],
        Inset["Inset_sepmax"],
    )
    if scale_inset == "lin":
        Inset_Fsteps, Inset_FoRsteps = (
            Inset["Inset_Fsteps"],
            Inset["Inset_FoRsteps"],
        )
        Inset_Fmin, Inset_Fmax, Inset_FoRmin, Inset_FoRmax = (
            Inset["Inset_Fmin_lin"],
            Inset["Inset_Fmax_lin"],
            Inset["Inset_FoRmin_lin"],
            Inset["Inset_FoRmax_lin"],
        )
    elif scale_inset == "log":
        Inset_Fmin, Inset_Fmax, Inset_FoRmin, Inset_FoRmax = (
            Inset["Inset_Fmin_log"],
            Inset["Inset_Fmax_log"],
            Inset["Inset_FoRmin_log"],
            Inset["Inset_FoRmax_log"],
        )
    else:
        print("Attention! The scale of the inset is ill-defined.")
        return

    # Main
    Main = plotranges_temp["Main"]
    Main_sepsteps, Main_Fsteps, Main_FoRsteps = (
        Main["Main_sepsteps"],
        Main["Main_Fsteps"],
        Main["Main_FoRsteps"],
    )
    Main_sepmin, Main_sepmax, Main_Fmin, Main_Fmax, Main_FoRmin, Main_FoRmax = (
        Main["Main_sepmin"],
        Main["Main_sepmax"],
        Main["Main_Fmin"],
        Main["Main_Fmax"],
        Main["Main_FoRmin"],
        Main["Main_FoRmax"],
    )

    # Ticks
    ticks_x = ticker.FuncFormatter(lambda x, pos: "{0:g}".format(x / sepunit))
    if mode == "force":
        ticks_y = ticker.FuncFormatter(lambda y, pos: "{0:g}".format(y / Funit))
        ticks_y_baseline = ticker.FuncFormatter(
            lambda y, pos: "{0:g}".format(y / Funit_baseline)
        )
    elif mode == "FoR":
        ticks_y = ticker.FuncFormatter(
            lambda y, pos: "{0:g}".format(y / FoRunit)
        )
        ticks_y_baseline = ticker.FuncFormatter(
            lambda y, pos: "{0:g}".format(y / FoRunit_baseline)
        )
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        ticks_y = ticker.FuncFormatter(lambda y, pos: "{0:g}".format(y / Funit))
        ticks_y_baseline = ticker.FuncFormatter(
            lambda y, pos: "{0:g}".format(y / Funit_baseline)
        )

    # Constant compliance
    ax[0, 0].set_xlim(CC_sepmin, CC_sepmax)
    ax[0, 0].xaxis.set_major_formatter(ticks_x)
    ax[0, 0].xaxis.set_major_locator(ticker.MultipleLocator(CC_sepsteps))
    ax[0, 0].xaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    if mode == "force":
        ax[0, 0].set_ylim(CC_Fmin, CC_Fmax)
        ax[0, 0].yaxis.set_major_locator(ticker.MultipleLocator(CC_Fsteps))
    elif mode == "FoR":
        ax[0, 0].set_ylim(CC_FoRmin, CC_FoRmax)
        ax[0, 0].yaxis.set_major_locator(ticker.MultipleLocator(CC_FoRsteps))
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        ax[0, 0].set_ylim(CC_Fmin, CC_Fmax)
        ax[0, 0].yaxis.set_major_locator(ticker.MultipleLocator(CC_Fsteps))
    ax[0, 0].yaxis.set_major_formatter(ticks_y)
    ax[0, 0].yaxis.set_minor_locator(ticker.AutoMinorLocator(2))

    # Baseline
    ax[1, 1].set_xlim(BL_sepmin, BL_sepmax)
    ax[1, 1].xaxis.set_major_formatter(ticks_x)
    ax[1, 1].xaxis.set_major_locator(ticker.MultipleLocator(BL_sepsteps))
    ax[1, 1].xaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    if mode == "force":
        ax[1, 1].set_ylim(BL_Fmin, BL_Fmax)
        ax[1, 1].yaxis.set_major_locator(ticker.MultipleLocator(BL_Fsteps))
    elif mode == "FoR":
        ax[1, 1].set_ylim(BL_FoRmin, BL_FoRmax)
        ax[1, 1].yaxis.set_major_locator(ticker.MultipleLocator(BL_FoRsteps))
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        ax[1, 1].set_ylim(BL_Fmin, BL_Fmax)
        ax[1, 1].yaxis.set_major_locator(ticker.MultipleLocator(BL_Fsteps))
    ax[1, 1].yaxis.set_major_formatter(ticks_y_baseline)
    ax[1, 1].yaxis.set_minor_locator(ticker.AutoMinorLocator(2))

    # Main
    ax[0, 1].set_xlim(Main_sepmin, Main_sepmax)
    ax[0, 1].xaxis.set_major_formatter(ticks_x)
    ax[0, 1].xaxis.set_major_locator(ticker.MultipleLocator(Main_sepsteps))
    ax[0, 1].xaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    if mode == "force":
        ax[0, 1].set_ylim(Main_Fmin, Main_Fmax)
        ax[0, 1].yaxis.set_major_locator(ticker.MultipleLocator(Main_Fsteps))
    elif mode == "FoR":
        ax[0, 1].set_ylim(Main_FoRmin, Main_FoRmax)
        ax[0, 1].yaxis.set_major_locator(ticker.MultipleLocator(Main_FoRsteps))
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        ax[0, 1].set_ylim(Main_Fmin, Main_Fmax)
        ax[0, 1].yaxis.set_major_locator(ticker.MultipleLocator(Main_Fsteps))
    ax[0, 1].yaxis.set_major_formatter(ticks_y)
    ax[0, 1].yaxis.set_minor_locator(ticker.AutoMinorLocator(2))

    # Inset
    ax_ins.set_xlim(Inset_sepmin, Inset_sepmax)
    ax_ins.xaxis.set_major_formatter(ticks_x)
    ax_ins.xaxis.set_major_locator(ticker.MultipleLocator(Inset_sepsteps))
    ax_ins.xaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    if mode == "force":
        ax_ins.set_ylim(Inset_Fmin, Inset_Fmax)
        if (
            scale_inset == "log"
        ):  # Either log scale or lin scale with defined step size
            ax_ins.set_yscale("log")
        else:
            ax_ins.yaxis.set_major_locator(ticker.MultipleLocator(Inset_Fsteps))
            ax_ins.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    elif mode == "FoR":
        ax_ins.set_ylim(Inset_FoRmin, Inset_FoRmax)
        if (
            scale_inset == "log"
        ):  # Either log scale or lin scale with defined step size
            ax_ins.set_yscale("log")
        else:
            ax_ins.yaxis.set_major_locator(
                ticker.MultipleLocator(Inset_FoRsteps)
            )
            ax_ins.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    else:
        print(
            "Attention! The mode ('force' or 'FoR') is ill-defined. Falling back to 'force' as default."
        )
        ax_ins.set_ylim(Inset_Fmin, Inset_Fmax)
        if (
            scale_inset == "log"
        ):  # Either log scale or lin scale with defined step size
            ax_ins.set_yscale("log")
        else:
            ax_ins.yaxis.set_major_locator(ticker.MultipleLocator(Inset_Fsteps))
            ax_ins.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    ax_ins.yaxis.set_major_formatter(ticks_y)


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
    Single plot from DeflV vs zsnsr to force vs separation transformation in a grid cell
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
    Display the curve in question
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
    Single plot from DeflV vs zsnsr to force vs separation transformation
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
    Darkens the given color
    """
    r, g, b, a = color
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = max(0, min(1, l * amount))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return r, g, b, a


def create_colormaps(n):
    """
    Creates equidistant colormap with n entries
    """

    white = (1, 1, 1, 1)
    cmap = matplotlib.colormaps["viridis_r"]
    colormap = [cmap(i / (n - 1)) for i in range(n)]
    colormap_dark = [darken_color(color) for color in colormap]

    return colormap, colormap_dark


def plot_merged(ax, ax_ins, x, y, color, scaling_factor, number=None):
    """
    Single plot for the merging of the force cuves to a master curve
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
    Single plot for the smoothed master curves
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
