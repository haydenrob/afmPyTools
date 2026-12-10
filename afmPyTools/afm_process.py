import math
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import igor
import igor.binarywave
from pprint import pprint
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d
import pathlib as pl

from afmPyTools.afm_plotting import *
from afmPyTools.afm_import import *

# split approach and retract data


def split_approach_retract(
    main_path, fitranges_df, plot_width=5, feedback=Feedback.NONE
):
    """
    Split raw .ibw approach/retract traces and save them as text files.

    This function scans each measurement directory under `main_path` (the
    measurement names are taken from the first column of `fitranges_df`),
    loads every `.ibw` file found and separates the recorded approach and
    retraction segments. The split point is determined automatically by
    finding peaks in the deflection channel, with a series of fallbacks for
    ambiguous cases and an interactive prompt when multiple candidate peaks
    exist.

    Behaviour and algorithm
    -----------------------
    - For each `.ibw` file the Igor binary wave is loaded and notes/metadata
        are parsed to extract parameters such as `InvOLS` and `ForceMode`.
    - Deflection values are converted back to volt units using `InvOLS`.
    - The function computes a threshold and prominence based on the range
        of the deflection signal and uses `scipy.signal.find_peaks` to locate
        candidate peaks.
    - If no peak is found the data are split at the midpoint. If one peak is
        found that index is used. If several peaks with exactly equal heights
        lying within 100 points of each other are detected, the last one is
        chosen. For any other multi-peak case the user is prompted (via
        `ask_user`) to choose between the first peak, the last peak and the
        midpoint.
    - Approach and retraction blocks are sorted by the z-sensor column and
        the sign convention applied to match the project's prior Igor
        processing. Only the deflection and z columns (columns 1 and 2 after
        sorting) are saved.

    Parameters
    ----------
    main_path : pathlib.Path or str
            Root directory containing measurement subfolders (one per experiment).
    fitranges_df: pd.DataFrame
            DataFrame whose first column lists the measurement folders to
            process. Only that column is used here; the fit ranges in the
            remaining columns are ignored by this function.
    plot_width : float, optional
            Width (in inches) used by plotting helpers when producing optional
            inspection figures. Defaults to 5.
    feedback : Enum
            Determines whether to check for open-loop (Feedback.OPEN),
            closed-loop (Feedback.CLOSED) feedback or not (Feedback.NONE) when
            processing the files.

    Returns
    -------
    None

    Side effects
    ------------
    - Creates `txt/trace` and `txt/retrace` directories under each
        measurement folder (if not already present).
    - Writes approach files named `TRACE_<origname>_RAW.txt` and retraction
        files named `RETRACE_<origname>_RAW.txt` with two columns (deflection,
        zsnsr) using `numpy.savetxt`.
    - Emits matplotlib inspection plots and may prompt the user to choose a
        split point for ambiguous files.
    - Prints a warning listing the files whose `ForceMode` metadata does not
        match the requested feedback type (`Feedback.OPEN` or
        `Feedback.CLOSED`). Nothing is checked for `Feedback.NONE`.

    Notes and edge cases
    --------------------
    - If no `.ibw` files are found in a measurement folder the function
        prints a notice and continues.
    - If metadata keys (e.g. `InvOLS` or `ForceMode`) are missing an
        exception may be raised; such errors are caught per-file and processing
        continues for other files.
    - The function attempts to be robust against differently shaped raw
        records (e.g. when the dataset length is not exactly twice the split
        index) by clipping the retraction segment appropriately.
    """

    scaling_factor = cal_scaling_factor(plot_width)

    print(f"Starting with directory {main_path.name}.")

    for directory in fitranges_df.itertuples(index=True):

        measurement = directory[1]

        try:

            print(f"Now starting with {measurement}.", flush=True)

            # --- If desired: Check type of feedback loop later ---#
            feedback_list = []
            feedback_flag = False

            # --- Create paths ---#
            measurement_path = main_path / measurement
            approach_path = measurement_path / "txt" / "trace"
            retraction_path = measurement_path / "txt" / "retrace"

            # --- Scan for .ibw files ---#
            rawfiles = [
                rawfile
                for rawfile in measurement_path.iterdir()
                if rawfile.is_file() and rawfile.name.endswith(".ibw")
            ]

            # --- Check if .ibw files were found ---#
            if len(rawfiles) == 0:
                print(
                    f"Attention! No suitable files found in folder {measurement}."
                )
            else:
                approach_path.mkdir(parents=True, exist_ok=True)
                retraction_path.mkdir(parents=True, exist_ok=True)

            # --- Loop over all files ---#
            for rawfile in rawfiles:

                filename = rawfile.name

                try:

                    # --- Load data from .ibw file ---#
                    data_dic = igor.binarywave.load(rawfile)
                    data_single_dic = data_dic["wave"]
                    data = data_single_dic["wData"].copy()

                    # zsnsr = data[:,2]   #Columns: [0]: RAW ('Real" zsnsr without smoothing), [2]: Zsnsr (Smoothed version of RAW -> What we always use)
                    # defl = data[:,1]   #Columns: [1]: Defl (DeflV times the InvOLS that was given at time of measurement), has to be extracted from metadata to convert it back to DeflV

                    # --- Read notes ---#
                    note = data_single_dic["note"].decode("ISO-8859-1")
                    entries = note.split("\r")
                    note_dict = {}
                    for entry in entries:
                        if ":" in entry:
                            key, value = entry.split(
                                ":", 1
                            )  # Split at the first occurrence of ':'
                            note_dict[key] = value.strip()

                    if (
                        feedback == Feedback.OPEN
                    ):  # Check for open feedback loop
                        if not note_dict["ForceMode"] == "Open Loop":
                            feedback_list.append(filename)
                            feedback_flag = True
                    elif (
                        feedback == Feedback.CLOSED
                    ):  # Check for closed feedback loop
                        if not note_dict["ForceMode"] == "Closed Loop":
                            feedback_list.append(filename)
                            feedback_flag = True
                    elif feedback == Feedback.NONE:  # Don't check for anything
                        pass
                    else:
                        raise ValueError("Invalid feedback option.")

                    # --- Convert deflection back to DeflV ---#
                    data[:, 1] = data[:, 1] / float(note_dict["InvOLS"])

                    # --- Calculate limits for peak finding ---#
                    n_min = np.argmin(data[:, 1])
                    n_max = np.argmax(data[:, 1])
                    DeflV_range = data[n_max, 1] - data[n_min, 1]
                    threshold_height = (
                        data[n_min, 1] + 0.9 * DeflV_range
                    )  # Minimum peak height: 90% of DeflV range above minimum DeflV value
                    prominence = (
                        0.5 * DeflV_range
                    )  # Minimum prominence: 50$ of DeflV range

                    # --- Find peaks ---#
                    peaks, properties = find_peaks(
                        data[:, 1],
                        height=threshold_height,
                        prominence=prominence,
                    )
                    len_data = len(data)
                    Point_numbers = np.arange(len_data)

                    # --- Check for number of peaks ---#
                    if len(peaks) == 0:

                        print(
                            f"No peaks found in {measurement} for {filename}. We split the data in the middle."
                        )
                        peak = math.ceil(0.5 * len_data)
                        # --- Optional: PLot for inspection ---#
                        plot_inspection(
                            data,
                            peaks,
                            Point_numbers,
                            peak,
                            plot_width,
                            scaling_factor,
                        )
                        plt.show()
                        plt.close()

                    elif len(peaks) == 1:

                        peak = peaks[0]

                    elif (
                        np.all(
                            properties["peak_heights"]
                            == properties["peak_heights"][0]
                        )
                        and np.max(peaks) - np.min(peaks) <= 100
                    ):

                        print(
                            f"{len(peaks)} equal peaks with separation < 100 in {measurement} for {filename}. Taking last one."
                        )
                        peak = peaks[-1]
                        # --- Optional: PLot for inspection ---#
                        plot_inspection(
                            data,
                            peaks,
                            Point_numbers,
                            peak,
                            plot_width,
                            scaling_factor,
                        )
                        plt.show()
                        plt.close()

                    else:

                        print(
                            f"Attention! {len(peaks)} peaks found in {measurement} for {filename}!\nPeaks: {peaks}"
                        )
                        peak = peaks[-1]

                        # --- Optional: PLot for inspection ---#
                        plot_inspection(
                            data,
                            peaks,
                            Point_numbers,
                            peak,
                            plot_width,
                            scaling_factor,
                        )
                        plt.show()
                        plt.close()

                        peak = int(
                            ask_user(len_data, peaks, measurement, filename)
                        )  # User can choose between splitting trace and retrace either at first peak, last peak or in the middle of all points
                        print(
                            f"The data were split at index {peak}. The result is shown below."
                        )
                        plot_inspection(
                            data,
                            peaks,
                            Point_numbers,
                            peak,
                            plot_width,
                            scaling_factor,
                        )
                        plt.show()
                        plt.close()

                    approach = data[: peak + 1]
                    retraction = (
                        data[peak + 1 :]
                        if len(data[:, 2]) < 2 * peak + 1
                        else data[peak + 1 : 2 * peak + 1]
                    )  # Approach is always one data point longer than retraction. Only in case that the whole dataset is not 2 times as long as the position of the maximum, retraction runs flexible to the end of the dataset

                    # --- Sort approach and retraction according to last column with zsnr data, while preserving the rows themselves ---#
                    sort_approach = np.argsort(approach[:, -1])[::-1]
                    approach_sorted = approach[sort_approach]
                    approach_sorted[
                        :, -1
                    ] *= -1  # Random, but we did it like this in Igor

                    sort_retraction = np.argsort(retraction[:, -1])[::-1]
                    retraction_sorted = retraction[sort_retraction]
                    retraction_sorted[
                        :, -1
                    ] *= -1  # Random, but we did it like this in Igor

                    approach_final = approach_sorted[
                        :, [1, 2]
                    ]  # Removes the third column. Columns 1 and 2 become 0 and 1, respectively
                    retraction_final = retraction_sorted[:, [1, 2]]

                    # --- Save as .txt file ---#
                    save_name = "TRACE_" + rawfile.name.replace(
                        ".ibw", "_RAW.txt"
                    )
                    with open(
                        approach_path / save_name, "w", newline="\r"
                    ) as f:
                        np.savetxt(
                            f,
                            approach_final,
                            header="wave1\twave2",
                            fmt=["%.7f", "%.7e"],
                            delimiter="\t",
                            comments="",
                        )

                    save_name = "RETRACE_" + rawfile.name.replace(
                        ".ibw", "_RAW.txt"
                    )
                    with open(
                        retraction_path / save_name, "w", newline="\r"
                    ) as f:
                        np.savetxt(
                            f,
                            retraction_final,
                            header="wave1\twave2",
                            fmt=["%.7f", "%.7e"],
                            delimiter="\t",
                            comments="",
                        )

                except Exception as e:
                    print(f"Error processing {rawfile} in {measurement}: {e}.")
                    continue

            # --- Trigger a warning if data was not captured with the desired feedback loop ---#
            if feedback_flag and feedback == Feedback.OPEN:
                print(
                    f"Attention! Some data in {measurement} was not captured with an open feedback loop. Was this by purpose? The corresponding files are:"
                )
                pprint(feedback_list, width=80)
            elif feedback_flag and feedback == Feedback.CLOSED:
                print(
                    f"Attention! Some data in {measurement} was not captured with a closed feedback loop. Was this by purpose? The corresponding files are:"
                )
                pprint(feedback_list, width=80)

            print(f"Done with {measurement}.", flush=True)

        except Exception as e:  # Handle errors
            print(f"Skipping {measurement} due to error: {e}.")
            continue

    print(f"Finished with directory {main_path.name}.")


# transform into force curve


def select_cc_fitparams(cc_fitparams_df, idx, measurement, rawfile):
    """
    Select optional fixed CC parameters for one raw curve.

    Rows of `cc_fitparams_df` are matched by file name (columns `filename`,
    `rawfile` or `file`; with or without extension), then by measurement
    folder (columns `measurement`, `folder` or `directory`), then by the row
    index. A `pd.Series` is returned unchanged. Returns None if nothing matches.
    """

    if cc_fitparams_df is None:
        return None
    if isinstance(cc_fitparams_df, pd.Series):
        return cc_fitparams_df

    columns = {
        column.strip().lower(): column for column in cc_fitparams_df.columns
    }

    filename_column = None
    for name in ["filename", "rawfile", "file"]:
        if name in columns:
            filename_column = columns[name]
            break
    if filename_column is not None:
        filenames = cc_fitparams_df[filename_column].astype(str)
        filename_mask = (filenames == rawfile.name) | (
            filenames == rawfile.stem
        )
        if filename_mask.any():
            return cc_fitparams_df.loc[filename_mask].iloc[0]

    measurement_column = None
    for name in ["measurement", "folder", "directory"]:
        if name in columns:
            measurement_column = columns[name]
            break
    if measurement_column is not None:
        measurement_mask = cc_fitparams_df[measurement_column].astype(
            str
        ) == str(measurement)
        if measurement_mask.any():
            return cc_fitparams_df.loc[measurement_mask].iloc[0]

    if idx in cc_fitparams_df.index:
        return cc_fitparams_df.loc[idx]
    if idx < len(cc_fitparams_df):
        return cc_fitparams_df.iloc[idx]

    return None


def fit_reference_cc_fitparams(
    main_path,
    fitranges_df,
    fitranges,
    k,
    R_eff,
    FoR_threshold_list,
    TrOrRe,
    cc_fitparams_source,
):
    """
    Return the mean constant-compliance sensitivity of a reference measurement
    for each run, as `{run: pd.Series({"slope_CC": ...})}`.

    If the reference folder already contains a `SavedData.txt` for a run, its
    mean sensitivity is reused and nothing is refitted (so results from an
    earlier `transform` call with different settings are picked up). Only if
    that file is missing are the raw curves converted and fitted normally.
    """

    measurement_column = fitranges_df.columns[0]
    measurement_mask = fitranges_df[measurement_column].astype(str) == str(
        cc_fitparams_source
    )
    source_idx = (
        list(measurement_mask).index(True) if measurement_mask.any() else None
    )
    source_path = main_path / cc_fitparams_source / "txt"
    source_params = {}
    sensitivity_column = r"sensitivity / \si{\volt\per\metre}"

    for run in TrOrRe:
        saveddata_path = (
            source_path / run / "Force_vs_Separation" / "SavedData.txt"
        )
        if saveddata_path.exists():
            fitparams = pd.read_csv(saveddata_path, sep="\t", header=0)
            slope_CC = pd.to_numeric(
                fitparams[sensitivity_column], errors="coerce"
            ).mean()
            if pd.isna(slope_CC):
                raise ValueError(
                    f"Could not read mean sensitivity from {saveddata_path}."
                )

            source_params[run] = pd.Series({"slope_CC": slope_CC})
            print(
                f"Using mean CC sensitivity from {cc_fitparams_source} - {run}: {slope_CC}"
            )
            continue
        if source_idx is None:
            raise ValueError(
                f"CC reference folder '{cc_fitparams_source}' is not in fitranges_df "
                f"and no SavedData.txt was found for run '{run}'."
            )

        run_path = source_path / run
        rawfiles = [
            rawfile
            for rawfile in run_path.iterdir()
            if rawfile.is_file() and rawfile.name.endswith("_RAW.txt")
        ]
        rawfiles.sort()

        fitparams_list = []
        for rawfile in rawfiles:
            rawfile_df = load_data(rawfile, Reverse=True)
            zsnsr = rawfile_df.iloc[:, 0]
            DeflV = rawfile_df.iloc[:, 1]

            _, _, fitparams_single, separation, force, FoR = conversion(
                zsnsr,
                DeflV,
                k,
                R_eff,
                source_idx,
                fitranges,
                True,
                FoR_threshold_list[source_idx],
            )
            if separation is None or force is None or FoR is None:
                continue
            fitparams_list.append(fitparams_single)

        if not fitparams_list:
            raise ValueError(
                f"No valid CC fits found in reference folder '{cc_fitparams_source}' for run '{run}'."
            )

        fitparams = pd.concat(fitparams_list, ignore_index=True)
        slope_CC = pd.to_numeric(
            fitparams[sensitivity_column], errors="coerce"
        ).mean()
        if pd.isna(slope_CC):
            raise ValueError(
                f"Could not calculate mean sensitivity from reference folder '{cc_fitparams_source}' for run '{run}'."
            )

        source_params[run] = pd.Series({"slope_CC": slope_CC})
        print(
            f"Using mean CC sensitivity from {cc_fitparams_source} - {run}: {slope_CC}"
        )

    return source_params


def transform(
    main_path,
    fitranges_df,
    k,
    R_eff,
    FoR_threshold,
    plotranges,
    singleplot_width,
    ncols,
    nth,
    TrOrRe,
    scale_inset,
    plot=Plot.both,
    save=True,
    cc_fitparams_df=None,
    cc_fitparams_source=None,
):
    """
    Transform raw AFM approach/retraction traces into force vs separation curves.

    For every measurement listed in `fitranges_df` this function iterates over
    the specified runs
    (e.g. trace/retrace), loads the raw txt trace files produced by
    `split_approach_retract`, converts deflection vs sensor-position data to
    physical force and separation using `conversion`, and saves the
    transformed data into a `Force_vs_Separation` folder. It also collects
    per-curve fit parameters and saves them as `SavedData.txt` for downstream
    processing (e.g. `merge_curves`).

    Key actions performed
    ---------------------
    - Takes the folder names (first column) and the relative fit ranges
        (remaining columns) from `fitranges_df`.
    - Deletes old `Force_vs_Separation*.txt` files of each run and any
        overview PNG that is not regenerated.
    - For each raw *_RAW.txt file in `txt/<run>`:
        - Loads the raw data using `load_data` (expects columns: zsnsr, DeflV).
        - Calls `conversion(zsnsr, DeflV, k, R_eff, idx, fitranges, True,
            FoR_threshold, cc_fitparams)`, which returns
            `(fitranges_temp, fitranges_single, fitparams_single, separation,
            force, FoR)`; the first three are DataFrames.
        - Saves successful transformed curves via `save_fvssep` and appends
            the fit ranges and fit parameters to in-memory lists.
    - After processing all curves for the run, concatenates the DataFrames and
        writes `fitranges.txt` and `SavedData.txt` to the run's
        `Force_vs_Separation` directory (both are needed by later steps).
    - Generates overview grid plots for both force and FoR using the
        project's plotting helpers; the plots are created but not returned.

    Parameters
    ----------
    main_path : pathlib.Path or str
            Path to the root directory containing measurement subfolders.
    fitranges_df: pd.DataFrame
            DataFrame containing the folders that should be processed and the
            corresponding fit ranges.
    k: float
            Spring constant in N/m.
    R_eff: float
            Effective radius in m.
    FoR_threshold : float or list of floats
            Threshold on FoR = F / R_eff (force over effective radius, N/m).
            `conversion` sets the upper limit of the constant-compliance fit
            to the point where FoR is closest to this value and refits. If
            float: uses identical threshold for all folders. If list: use
            separate threshold per folder.
    plotranges : PlotRanges
            Axis ranges of the plots, in display units (see `PlotRanges`).
            Old-style dictionaries are still accepted. Ranges left as None
            are chosen automatically from the data.
    singleplot_width : float
            Width used by plotting helpers to calculate figure/layout scaling.
    ncols : int
            Number of columns to use when arranging subplots in the grid.
    nth : int
            Downsampling step used for plotting (e.g. `series[::nth]`). Must be
            >= 1. This does not affect the saved transformed data.
    TrOrRe : iterable of str
            Iterable of run names to process (e.g. ("trace","retrace")).
    scale_inset : str
            Scale of the inset axes: "lin" or "log".
    plot: Flag
            Determines whether to plot nothing (Plot.none), the force (Plot.force),
            FoR (Plot.FoR) or both (Plot.both).
    save: boolean
            If True, the created plots are saved to disk.
    cc_fitparams_df: pd.DataFrame, optional
            Optional fixed constant-compliance parameters. If None, the
            sensitivity is fitted as before. If provided, each selected row must
            contain `slope_CC` (or `sensitivity`). Matching is done by
            `filename`, then by `measurement`/`folder`, then by row index.
    cc_fitparams_source: str, optional
            Optional reference measurement folder. Its mean sensitivity per
            run is used as a fixed `slope_CC` for all folders. The mean is
            taken from the folder's existing `SavedData.txt` if there is one
            (no refit); otherwise the folder is fitted normally first. Cannot
            be combined with `cc_fitparams_df`.

    Returns
    -------
    None

    Side effects
    ------------
    - Creates/updates `txt/<run>/Force_vs_Separation` directories and writes
        transformed curve files named `Force_vs_Separation<counter>.txt`,
        where <counter> is the last underscore-separated part of the original
        file name before `_RAW` (e.g. `0003` for `TRACE_Sample_0003_RAW.txt`).
        It must be unique per curve, and `merge_curves` relies on it as well.
    - Writes a `SavedData.txt` file containing per-curve fit parameters for
        later use.
    - Produces matplotlib figures (grid of single-curve plots) during the
        transformation; these are created in-process but not returned to the
        caller.

    Notes and edge cases
    --------------------
    - If `conversion` returns `None` for separation, force and FoR (invalid
        fit range or failed fit), that curve is skipped and not saved. Its
        (NaN-filled) rows are still written to `SavedData.txt` and
        `fitranges.txt`.
    - The function expects `load_data`, `conversion`, `save_fvssep`, and the
        various plotting helpers to follow the project's conventions (column
        ordering, return types). Mismatches may raise exceptions.
    - Long datasets may produce large figures; use `nth` to thin plotted
        data for faster rendering.
    """

    # Calculate the scaling factor depending on the single plot width
    scaling_factor = cal_scaling_factor(singleplot_width)
    plotranges = PlotRanges.coerce(plotranges)  # Also accepts old-style dicts

    # --- Extract fitranges ---#
    print(str(main_path))
    fitranges = fitranges_df.drop(fitranges_df.columns[0], axis=1).copy()

    # --- Convert FoR_threshold to list if it's a scalar ---#
    FoR_threshold_list = normalize_number(FoR_threshold, len(fitranges_df))

    if cc_fitparams_df is not None and cc_fitparams_source is not None:
        raise ValueError(
            "Please use either cc_fitparams_df or cc_fitparams_source, not both."
        )

    if cc_fitparams_source is None:
        cc_fitparams_by_run = None
    else:
        cc_fitparams_by_run = fit_reference_cc_fitparams(
            main_path,
            fitranges_df,
            fitranges,
            k,
            R_eff,
            FoR_threshold_list,
            TrOrRe,
            cc_fitparams_source,
        )

    for directory in fitranges_df.itertuples(index=True):

        # --- Extract measurement, spring contant and R_eff ---#
        idx = directory[0]
        measurement = directory[1]

        # --- Extract FoR_threshold ---#
        FoR_threshold_single = FoR_threshold_list[idx]

        txt_path = main_path / measurement / "txt"

        # --- Loop over approach and retraction ---#
        for run in TrOrRe:

            # --- List for fit ranges ---#
            fitranges_list = []

            # --- List for fitparameters ---#
            fitparams_list = []

            print(f"{measurement} - {run}")
            run_path = txt_path / run
            FvsSep_path = run_path / "Force_vs_Separation"
            FvsSep_path.mkdir(exist_ok=True)
            for old_curve_file in FvsSep_path.glob("Force_vs_Separation*.txt"):
                old_curve_file.unlink()

            force_file = FvsSep_path / "F_vs_Sep_Transformation.png"
            FoR_file = FvsSep_path / "FoR_vs_Sep_Transformation.png"

            rawfiles = [
                rawfile
                for rawfile in run_path.iterdir()
                if rawfile.is_file() and rawfile.name.endswith("_RAW.txt")
            ]
            rawfiles.sort()
            num_rawfiles = len(rawfiles)

            # --- Create plot area for grid ---#
            nrows = cal_rows(ncols, num_rawfiles)
            if Plot.force in plot:  # Force
                fig_force = plot_grid(singleplot_width, nrows, ncols)
            if Plot.FoR in plot:  # FoR
                fig_FoR = plot_grid(singleplot_width, nrows, ncols)

            # --- Loop over all force curves ---#
            for num, rawfile in enumerate(rawfiles):

                title = pl.Path(rawfile).name
                rawfile_df = load_data(
                    rawfile, Reverse=True
                )  # Returns raw data, rawfile_df.iloc[:, 0] = zsnsr and rawfile_df.iloc[:, 1] = DeflV
                zsnsr = rawfile_df.iloc[:, 0]
                DeflV = rawfile_df.iloc[:, 1]
                if cc_fitparams_by_run is None:
                    cc_fitparams_single = select_cc_fitparams(
                        cc_fitparams_df, idx, measurement, rawfile
                    )
                else:
                    cc_fitparams_single = cc_fitparams_by_run[run]

                # --- Conversion from DeflV vs zsnsr to force vs separation ---#
                (
                    fitranges_temp,
                    fitranges_single,
                    fitparams_single,
                    separation,
                    force,
                    FoR,
                ) = conversion(
                    zsnsr,
                    DeflV,
                    k,
                    R_eff,
                    idx,
                    fitranges,
                    True,
                    FoR_threshold_single,
                    cc_fitparams_single,
                )
                fitranges_single["filename"] = (
                    rawfile.name
                )  # Add filename to dataframe
                fitranges_list.append(
                    fitranges_single
                )  # Append dataframe to list
                fitparams_single["filename"] = (
                    rawfile.name
                )  # Add filename to dataframe
                fitparams_list.append(
                    fitparams_single
                )  # Append dataframe to list

                if (
                    separation is None or force is None or FoR is None
                ):  # Check for success
                    print(f"Skipping {title} due to invalid fit range.")
                    continue

                if plot != Plot.none:  # Check whether plotting is desired
                    # --- Calculate dynamic plotranges ---#
                    plotranges_temp = dynamic_plotranges(
                        separation, force, FoR, plotranges
                    )

                    # --- Calculate position and size of cell ---#
                    cell_rect = cal_cell(num, nrows, ncols)

                    # --- Thinning for plotting ---#
                    separation_thin, force_thin, FoR_thin = (
                        separation[::nth],
                        force[::nth],
                        FoR[::nth],
                    )

                    # --- Plot in cell ---#
                    if Plot.force in plot:  # Force
                        ax_force, ax_ins_force = plot_cell(
                            fig_force,
                            cell_rect,
                            scaling_factor,
                            plotranges_temp,
                            scale_inset,
                            "force",
                            title,
                        )
                        plot_data_in_cell(
                            ax_force,
                            ax_ins_force,
                            separation_thin,
                            force_thin,
                            idx,
                            fitranges_temp,
                            scaling_factor,
                        )
                    if Plot.FoR in plot:  # FoR
                        ax_FoR, ax_ins_FoR = plot_cell(
                            fig_FoR,
                            cell_rect,
                            scaling_factor,
                            plotranges_temp,
                            scale_inset,
                            "FoR",
                            title,
                        )
                        plot_data_in_cell(
                            ax_FoR,
                            ax_ins_FoR,
                            separation_thin,
                            FoR_thin,
                            idx,
                            fitranges_temp,
                            scaling_factor,
                        )

                # --- Save force and separation ---#
                counter = title.split("_")[-2]
                save_fvssep(counter, separation, force, FoR, FvsSep_path)

            if plot != Plot.none:  # Check whether plotting is desired
                # --- Save figures ---#
                if save and Plot.force in plot:  # force
                    fig_force.savefig(
                        force_file,
                        transparent=None,
                        dpi=100,
                        bbox_inches="tight",
                        pad_inches=0.1,
                        facecolor="auto",
                        edgecolor="auto",
                    )
                elif force_file.exists():
                    force_file.unlink()
                if save and Plot.FoR in plot:  # FoR
                    fig_FoR.savefig(
                        FoR_file,
                        transparent=None,
                        dpi=100,
                        bbox_inches="tight",
                        pad_inches=0.1,
                        facecolor="auto",
                        edgecolor="auto",
                    )
                elif FoR_file.exists():
                    FoR_file.unlink()

                # --- Display & close figures ---#
                plt.show(block=False)
                plt.pause(0.1)
                plt.close()

            else:  # Delete previous images if no plots are desired
                if force_file.exists():  # force
                    force_file.unlink()
                if FoR_file.exists():  # FoR
                    FoR_file.unlink()

            # --- Merge fitranges together and save them to text file ---#
            fitranges_save = pd.concat(fitranges_list, ignore_index=True)
            fitranges_save.to_csv(
                FvsSep_path / "fitranges.txt", sep="\t", index=False
            )

            # --- Merge fitparams together and save them to text file ---#
            fitparams = pd.concat(fitparams_list, ignore_index=True)
            fitparams.to_csv(
                FvsSep_path / "SavedData.txt", sep="\t", index=False
            )

    print(f"Finished with directory {main_path.name}.")


# merge all curves


def merge_curves(
    main_path,
    fitranges_df,
    TrOrRe,
    k,
    singleplot_width,
    plotranges,
    nth,
    num_markers,
    auto_pick,
    multiples,
    plot=Plot.both,
    save=True,
):
    """
    Merge a set of transformed force-vs-separation curves into a single master curve.

    This routine reads the per-curve metadata saved by `transform` (the
    `SavedData.txt` file in each `txt/<run>/Force_vs_Separation` folder), loads
    each transformed curve (separation, force, FoR) and concatenates them,
    sorted by sensor coordinate, into one master curve (no averaging is
    done), plotting the process along the way.

    High-level behaviour
    --------------------
    - Loads `SavedData.txt` to obtain the list of raw files, from which the
        names of the transformed files are derived.
    - Optionally filters the list of curves using simple masks computed from
        fit statistics (baseline and constant-compliance residual std) when
        `auto_pick` is True.
    - Loads every selected transformed curve, converts separation -> zsnsr
        (sensor coordinate) for sorting/alignment, then merges and sorts the
        stack of curves with `mergeandsort`.
    - Converts the merged result back to separation, computes thin/downsampled
        versions for plotting and produces four-cell figures (single curves
        and merged master curve, each on a linear and a log inset), for force
        and for FoR = F / R_eff.
    - Saves the merged master curve trio (separationMaster, forceMaster,
        forceMaster_FoR) to the `extra` directory using `save_mastercurves` and
        writes a `wavelist.txt` listing the curves that were actually merged.

    Parameters
    ----------
    main_path : pathlib.Path or str
            Root directory containing measurement subfolders.
    fitranges_df: pd.DataFrame
            DataFrame whose first column lists the measurement folders to
            process (the remaining columns are not used here).
    TrOrRe : iterable of str
            Iterable of run names to process (e.g. ("trace", "retrace")). The
            function will loop over these to locate `txt/<run>/Force_vs_Separation`.
    k: float
            Spring constant in N/m.
    singleplot_width : float
            Width of one cell of the plot grid (inches). The merge figures have
            four cells in a row, so they are four times as wide.
    plotranges : PlotRanges
            Axis ranges of the plots, in display units (see `PlotRanges`).
            Old-style dictionaries are still accepted. Ranges left as None
            are chosen automatically from the data.
    nth : int
            Downsampling step used for plotting (e.g. `series[::nth]`). Must be a
            positive integer. This does not affect saved merged data.
    num_markers : int
            Number of markers to show in the inset legend; used to select a
            representative subset of curves for the legend.
    auto_pick : bool
            If True, automatically exclude curves whose baseline or constant-
            compliance residual standard deviation lies more than `multiples`
            standard deviations from the mean (see `create_mask`). Curves
            whose fits failed (NaN) are excluded as well.
    multiples : float
            If `auto_pick` is True, this value determines how many standard
            deviations from the mean are allowed when creating the masks for
            baseline and constant compliance residuals.
    plot: Flag
            Determines whether to plot nothing (Plot.none), the force (Plot.force),
            FoR (Plot.FoR) or both (Plot.both).
    save: boolean
            If True, the created plots are saved to disk.

    Returns
    -------
    None

    Side effects
    ------------
    - Reads `SavedData.txt` and multiple `Force_vs_Separation*.txt` files.
    - Writes `wavelist.txt` and the merged mastercurve files (via
        `save_mastercurves`) into the `extra` folder for each run.
    - Creates matplotlib figures (single-curves vs merged) but does not
        return them; calling code can display or save them via the plotting
        utilities invoked here.

    Notes and edge cases
    --------------------
    - If no valid curves are found for a run (all failed or were excluded),
        that run is skipped with a message and no master curve is written.
        `wavelist.txt` is still written (and is then empty).
    - The merging preserves the mechanical coupling by converting separation
        back to the (contact-referenced) sensor coordinate, z - z_contact,
        before sorting.
    - How strict `auto_pick` is depends on `multiples`: smaller values exclude
        more curves.
    """

    print(str(main_path))

    # Calculate the scaling factor depending on the single plot width
    scaling_factor = cal_scaling_factor(singleplot_width)
    plotranges = PlotRanges.coerce(plotranges)  # Also accepts old-style dicts

    for directory in fitranges_df.itertuples(index=True):

        # --- Extract measurement and spring contant ---#
        measurement = directory[1]

        txt_path = main_path / measurement / "txt"

        # --- Loop over approach and retraction ---#
        for run in TrOrRe:

            print(f"{measurement} - {run}")
            run_path = txt_path / run
            FvsSep_path = run_path / "Force_vs_Separation"
            extra_path = run_path / "extra"

            force_file = extra_path / "F_vs_Sep_Merging.png"
            FoR_file = extra_path / "FoR_vs_Sep_Merging.png"

            # --- Create list of force curves ---#
            SavedData = pd.read_csv(
                FvsSep_path / "SavedData.txt", sep="\t", header=0
            )
            num_fvssepfiles = SavedData.shape[0]  # Number of force curves

            if plot != Plot.none:  # Check whether plotting is desired
                # --- Create colormaps ---#
                colormap, colormap_dark = create_colormaps(num_fvssepfiles)

                # --- Create plot area for grid ---#
                if Plot.force in plot:  # Force
                    fig_force = plot_grid(singleplot_width, 1, 4)
                if Plot.FoR in plot:  # FoR
                    fig_FoR = plot_grid(singleplot_width, 1, 4)

                # --- Create leftmost cell ---#
                cell_rect = cal_cell(0, 1, 4)
                if Plot.force in plot:  # Force
                    ax1_force, ax1_ins_force = plot_cell(
                        fig_force,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "force",
                    )
                    fig_force.text(
                        0.125,
                        0.975,
                        "Single curves - Lin",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    ax1_FoR, ax1_ins_FoR = plot_cell(
                        fig_FoR,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "FoR",
                    )
                    fig_FoR.text(
                        0.125,
                        0.975,
                        "Single curves - Lin",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                # --- Create second cell ---#
                cell_rect = cal_cell(1, 1, 4)
                if Plot.force in plot:  # Force
                    ax2_force, ax2_ins_force = plot_cell(
                        fig_force,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "log",
                        "force",
                    )
                    fig_force.text(
                        0.375,
                        0.975,
                        "Single curves - Log",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    ax2_FoR, ax2_ins_FoR = plot_cell(
                        fig_FoR,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "log",
                        "FoR",
                    )
                    fig_FoR.text(
                        0.375,
                        0.975,
                        "Single curves - Log",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                # --- Create third cell ---#
                cell_rect = cal_cell(2, 1, 4)
                if Plot.force in plot:  # Force
                    ax3_force, ax3_ins_force = plot_cell(
                        fig_force,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "force",
                    )
                    fig_force.text(
                        0.625,
                        0.975,
                        "Merged data - Lin",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    ax3_FoR, ax3_ins_FoR = plot_cell(
                        fig_FoR,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "FoR",
                    )
                    fig_FoR.text(
                        0.625,
                        0.975,
                        "Merged data - Lin",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                # --- Create rightmost cell ---#
                cell_rect = cal_cell(3, 1, 4)
                if Plot.force in plot:  # Force
                    ax4_force, ax4_ins_force = plot_cell(
                        fig_force,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "log",
                        "force",
                    )
                    fig_force.text(
                        0.875,
                        0.975,
                        "Merged data - Log",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    ax4_FoR, ax4_ins_FoR = plot_cell(
                        fig_FoR,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "log",
                        "FoR",
                    )
                    fig_FoR.text(
                        0.875,
                        0.975,
                        "Merged data - Log",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )

            # --- Create empty list for dataframes ---#
            df_list = []
            merged_files = []  # Files that were actually merged

            # --- Prepare wavelist ---#
            wavelist = SavedData["filename"].copy()

            # --- Create & merge masks ---#
            mask_CC = create_mask(
                SavedData,
                r"constant compliance residual standard deviation / \si{\volt}",
                multiples,
            )
            mask_BL = create_mask(
                SavedData,
                r"baseline residual standard deviation / \si{\volt}",
                multiples,
            )
            mask = (
                mask_CC & mask_BL
            )  # Only leave entries for which constant compliance and baseline fits are both within multiples times standard deviation from the mean

            # --- Update wavelist ---#
            if auto_pick:
                wavelist = wavelist[mask]

            # --- Loop over all force curves ---#
            for num, rawfile in enumerate(SavedData["filename"]):

                # --- Loading single force curveinto dataframe ---#
                fvssepfile = (
                    "Force_vs_Separation" + rawfile.split("_")[-2] + ".txt"
                )  # Convert name of raw data file to transformed one
                fvssepfile_df = load_data(
                    FvsSep_path / fvssepfile, Reverse=False
                )  # Returns transformed data, fvssepfile_df.iloc[:, 0] = separation, fvssepfile_df.iloc[:, 1] = force and fvssepfile_df.iloc[:, 1] = FoR
                if fvssepfile_df is None or getattr(
                    fvssepfile_df, "empty", False
                ):
                    print(
                        f"Skipping {measurement} - {run} - {rawfile}: "
                        f"{fvssepfile} fehlt oder ist unlesbar."
                    )
                    continue

                # --- Extracting separation, force and FoR ---#
                separation = fvssepfile_df.iloc[:, 0].copy()
                force = fvssepfile_df.iloc[:, 1].copy()
                FoR = fvssepfile_df.iloc[:, 2].copy()

                if plot != Plot.none:  # Check whether plotting is desired
                    # --- Thinning for plotting ---#
                    separation_thin, force_thin, FoR_thin = (
                        separation[::nth],
                        force[::nth],
                        FoR[::nth],
                    )

                    # --- Check if file is in wavelist ---#
                    if auto_pick and rawfile not in wavelist.values:
                        if Plot.force in plot:  # Force
                            plot_merged(
                                ax1_force,
                                ax1_ins_force,
                                separation_thin[-2:],
                                force_thin[-2:],
                                colormap[num],
                                scaling_factor,
                                number=num,
                            )  # Dummy curve for legend
                            plot_merged(
                                ax2_force,
                                ax2_ins_force,
                                separation_thin[-2:],
                                force_thin[-2:],
                                colormap[num],
                                scaling_factor,
                                number=num,
                            )
                            plot_merged(
                                ax1_force,
                                ax1_ins_force,
                                separation_thin,
                                force_thin,
                                "darkgrey",
                                scaling_factor,
                            )  # Real curve
                            plot_merged(
                                ax2_force,
                                ax2_ins_force,
                                separation_thin,
                                force_thin,
                                "darkgrey",
                                scaling_factor,
                            )
                        if Plot.FoR in plot:  # FoR
                            plot_merged(
                                ax1_FoR,
                                ax1_ins_FoR,
                                separation_thin[-2:],
                                FoR_thin[-2:],
                                colormap[num],
                                scaling_factor,
                                number=num,
                            )  # Dummy curve for legend
                            plot_merged(
                                ax2_FoR,
                                ax2_ins_FoR,
                                separation_thin[-2:],
                                FoR_thin[-2:],
                                colormap[num],
                                scaling_factor,
                                number=num,
                            )
                            plot_merged(
                                ax1_FoR,
                                ax1_ins_FoR,
                                separation_thin,
                                FoR_thin,
                                "darkgrey",
                                scaling_factor,
                            )  # Real curve
                            plot_merged(
                                ax2_FoR,
                                ax2_ins_FoR,
                                separation_thin,
                                FoR_thin,
                                "darkgrey",
                                scaling_factor,
                            )
                        continue

                    # --- Plot in cell ---#
                    if Plot.force in plot:  # Force
                        plot_merged(
                            ax1_force,
                            ax1_ins_force,
                            separation_thin,
                            force_thin,
                            colormap[num],
                            scaling_factor,
                            number=num,
                        )
                        plot_merged(
                            ax2_force,
                            ax2_ins_force,
                            separation_thin,
                            force_thin,
                            colormap[num],
                            scaling_factor,
                            number=num,
                        )
                    if Plot.FoR in plot:  # FoR
                        plot_merged(
                            ax1_FoR,
                            ax1_ins_FoR,
                            separation_thin,
                            FoR_thin,
                            colormap[num],
                            scaling_factor,
                            number=num,
                        )
                        plot_merged(
                            ax2_FoR,
                            ax2_ins_FoR,
                            separation_thin,
                            FoR_thin,
                            colormap[num],
                            scaling_factor,
                            number=num,
                        )

                # --- Convert separation back to zsnsr for sorting ---#
                if auto_pick and rawfile not in wavelist.values:
                    continue
                fvssepfile_df.iloc[:, 0] -= fvssepfile_df.iloc[:, 1] / k
                fvssepfile_df.rename(
                    columns={fvssepfile_df.columns[0]: "zsnsr"}, inplace=True
                )  # Renaming to 'zsnsr'
                df_list.append(fvssepfile_df)
                merged_files.append(rawfile)

            # --- Save wavelist (only curves that were actually merged) ---#
            wavelist = pd.Series(merged_files, name="filename", dtype=object)
            len_wavelist = len(wavelist)
            extra_path.mkdir(
                parents=True, exist_ok=True
            )  # If necessary: Create 'extra' directory
            wavelist.to_csv(extra_path / "wavelist.txt", sep="\t", index=False)

            # --- Merge the force curves and sort them according to first column with zsnsr data ---#
            if not df_list:
                print(
                    f"Skipping {measurement} - {run}: no force curves selected for merging."
                )
                if plot != Plot.none:
                    plt.close("all")
                continue
            fvssepfile_df_sorted = mergeandsort(df_list)

            # --- Convert everything back to separation ---#
            fvssepfile_df_sorted.iloc[:, 0] += (
                fvssepfile_df_sorted.iloc[:, 1] / k
            )
            fvssepfile_df_sorted.rename(
                columns={fvssepfile_df_sorted.columns[0]: "separation"},
                inplace=True,
            )  # Renaming to 'separation'

            separationMaster = fvssepfile_df_sorted.iloc[:, 0].rename(
                "separationMaster"
            )
            forceMaster = fvssepfile_df_sorted.iloc[:, 1].rename("forceMaster")
            forceMaster_FoR = fvssepfile_df_sorted.iloc[:, 2].rename(
                "forceMaster_FoR"
            )

            if plot != Plot.none:  # Check whether plotting is desired
                # --- Thinning for plotting ---#
                (
                    separationMaster_thin,
                    forceMaster_thin,
                    forceMaster_thin_FoR,
                ) = (
                    separationMaster[::nth],
                    forceMaster[::nth],
                    forceMaster_FoR[::nth],
                )

                # --- Plot in cell ---#
                if Plot.force in plot:  # Force
                    plot_merged(
                        ax3_force,
                        ax3_ins_force,
                        separationMaster_thin,
                        forceMaster_thin,
                        "darkgrey",
                        scaling_factor,
                    )
                    plot_merged(
                        ax4_force,
                        ax4_ins_force,
                        separationMaster_thin,
                        forceMaster_thin,
                        "darkgrey",
                        scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    plot_merged(
                        ax3_FoR,
                        ax3_ins_FoR,
                        separationMaster_thin,
                        forceMaster_thin_FoR,
                        "darkgrey",
                        scaling_factor,
                    )
                    plot_merged(
                        ax4_FoR,
                        ax4_ins_FoR,
                        separationMaster_thin,
                        forceMaster_thin_FoR,
                        "darkgrey",
                        scaling_factor,
                    )

                # --- Rescale axes ---#
                plotranges_temp = dynamic_plotranges(
                    separationMaster, forceMaster, forceMaster_FoR, plotranges
                )
                if Plot.force in plot:  # Force
                    scale_axes(
                        ax1_force,
                        ax1_ins_force,
                        plotranges_temp,
                        "lin",
                        "force",
                    )
                    scale_axes(
                        ax2_force,
                        ax2_ins_force,
                        plotranges_temp,
                        "log",
                        "force",
                    )
                    scale_axes(
                        ax3_force,
                        ax3_ins_force,
                        plotranges_temp,
                        "lin",
                        "force",
                    )
                    scale_axes(
                        ax4_force,
                        ax4_ins_force,
                        plotranges_temp,
                        "log",
                        "force",
                    )
                if Plot.FoR in plot:  # FoR
                    scale_axes(
                        ax1_FoR, ax1_ins_FoR, plotranges_temp, "lin", "FoR"
                    )
                    scale_axes(
                        ax2_FoR, ax2_ins_FoR, plotranges_temp, "log", "FoR"
                    )
                    scale_axes(
                        ax3_FoR, ax3_ins_FoR, plotranges_temp, "lin", "FoR"
                    )
                    scale_axes(
                        ax4_FoR, ax4_ins_FoR, plotranges_temp, "log", "FoR"
                    )

                # --- Extract marker labels ---#
                if Plot.force in plot:  # Force
                    lines_force = (
                        ax1_ins_force.get_lines()
                    )  # Extract all lines and their labels from the inset
                    lines_force = [
                        line
                        for line in lines_force
                        if line.get_marker() != "None"
                        and not line.get_label().startswith("_")
                    ]  # Extract only the markers
                    labels_force = [line.get_label() for line in lines_force]
                if Plot.FoR in plot:  # FoR
                    lines_FoR = (
                        ax1_ins_FoR.get_lines()
                    )  # Extract all lines and their labels from the inset
                    lines_FoR = [
                        line
                        for line in lines_FoR
                        if line.get_marker() != "None"
                        and not line.get_label().startswith("_")
                    ]  # Extract only the markers
                    labels_FoR = [line.get_label() for line in lines_FoR]

                # --- Calculate indices ---#
                if Plot.force in plot:  # Force
                    num_curves_force = len(lines_force)
                    legend_indices_force = calculate_indices_for_legend(
                        num_curves_force, num_markers
                    )
                if Plot.FoR in plot:  # FoR
                    num_curves_FoR = len(lines_FoR)
                    legend_indices_FoR = calculate_indices_for_legend(
                        num_curves_FoR, num_markers
                    )

                # --- Pick handles and labels ---#
                if Plot.force in plot:  # Force
                    handles_force = [
                        lines_force[i] for i in legend_indices_force
                    ]
                    legend_labels_force = [
                        labels_force[i] for i in legend_indices_force
                    ]
                if Plot.FoR in plot:  # FoR
                    handles_FoR = [lines_FoR[i] for i in legend_indices_FoR]
                    legend_labels_FoR = [
                        labels_FoR[i] for i in legend_indices_FoR
                    ]

                # --- Pick handles and labels ---#
                if Plot.force in plot:  # Force
                    leg_force1 = ax1_ins_force.legend(
                        handles_force,
                        legend_labels_force,
                        title="Curve",
                        markerscale=3,
                        alignment="center",
                    )
                    leg_force1.get_frame().set_linewidth(2 * scaling_factor)
                    leg_force2 = ax2_ins_force.legend(
                        handles_force,
                        legend_labels_force,
                        title="Curve",
                        markerscale=3,
                        alignment="center",
                    )
                    leg_force2.get_frame().set_linewidth(2 * scaling_factor)
                if Plot.FoR in plot:  # FoR
                    leg_FoR1 = ax1_ins_FoR.legend(
                        handles_FoR,
                        legend_labels_FoR,
                        title="Curve",
                        markerscale=3,
                        alignment="center",
                    )
                    leg_FoR1.get_frame().set_linewidth(2 * scaling_factor)
                    leg_FoR2 = ax2_ins_FoR.legend(
                        handles_FoR,
                        legend_labels_FoR,
                        title="Curve",
                        markerscale=3,
                        alignment="center",
                    )
                    leg_FoR2.get_frame().set_linewidth(2 * scaling_factor)

                # --- Save figures ---#
                if save and Plot.force in plot:  # force
                    fig_force.savefig(
                        force_file,
                        transparent=None,
                        dpi=150,
                        bbox_inches="tight",
                        pad_inches=0.1,
                        facecolor="auto",
                        edgecolor="auto",
                    )
                elif force_file.exists():
                    force_file.unlink()
                if save and Plot.FoR in plot:  # FoR
                    fig_FoR.savefig(
                        FoR_file,
                        transparent=None,
                        dpi=150,
                        bbox_inches="tight",
                        pad_inches=0.1,
                        facecolor="auto",
                        edgecolor="auto",
                    )
                elif FoR_file.exists():
                    FoR_file.unlink()

                # --- Display & close figures ---#
                plt.show(block=False)
                plt.pause(0.1)
                plt.close()

            else:  # Delete previous images if no plots are desired
                if force_file.exists():  # force
                    force_file.unlink()
                if FoR_file.exists():  # FoR
                    FoR_file.unlink()

            # --- Save mastercurves ---#
            save_mastercurves(
                separationMaster, forceMaster, forceMaster_FoR, extra_path
            )

            # --- Information for user---#
            print(
                f"{len_wavelist} out of {num_fvssepfiles} curves merged. Moving on to the next folder."
            )

    print(f"Finished with directory {main_path.name}.")


# smooth master curve


def plot_smoothed_overlay(ax, ax_ins, x, y, scaling_factor, color, label):
    """
    Plot one smoothed trace/retrace curve into all smoothing subpanels.
    """

    markersize = 2 * scaling_factor
    for subplot in (ax[0, 0], ax[1, 1], ax[0, 1]):
        subplot.plot(
            x,
            y,
            marker=".",
            markersize=markersize,
            color=color,
            linewidth=0,
            label=label,
        )
    ax_ins.plot(
        x,
        y,
        marker=".",
        markersize=markersize,
        color=color,
        linewidth=0,
        label=label,
    )


def save_trace_retrace_smoothing_overlay(
    measurement,
    txt_path,
    smoothed_runs,
    singleplot_width,
    scaling_factor,
    plotranges,
    nth,
    plot,
    save,
):
    """
    Save additional smoothing plots with trace and retrace overlaid.

    `smoothed_runs` maps run names to the dictionaries built in
    `smooth_mastercurve` (keys "separation", "force", "FoR", "fitranges");
    both "trace" and "retrace" are required, otherwise nothing is done.
    Writes `F_vs_Sep_Smoothing_Trace_Retrace_Overlay.png` and/or
    `FoR_vs_Sep_Smoothing_Trace_Retrace_Overlay.png` to `<txt_path>/extra`
    (one level above the per-run `extra` folders).
    """

    if "trace" not in smoothed_runs or "retrace" not in smoothed_runs:
        print(
            f"Skipping trace/retrace overlay for {measurement}: trace or retrace data missing."
        )
        return

    overlay_path = txt_path / "extra"
    overlay_path.mkdir(exist_ok=True)
    force_file = overlay_path / "F_vs_Sep_Smoothing_Trace_Retrace_Overlay.png"
    FoR_file = overlay_path / "FoR_vs_Sep_Smoothing_Trace_Retrace_Overlay.png"

    trace_data = smoothed_runs["trace"]
    retrace_data = smoothed_runs["retrace"]

    bl_zoom = plotranges.scaled().bl_zoom  # y ranges of the zoom (SI units)
    plotranges_temp = dynamic_plotranges(
        trace_data["separation"],
        trace_data["force"],
        trace_data["FoR"],
        plotranges,
    )
    fitranges_save = pd.concat(
        [trace_data["fitranges"], retrace_data["fitranges"]],
        ignore_index=True,
    )

    if Plot.force in plot:
        fig_force = plot_grid(singleplot_width, 1, 3)
        ax_force = []
        ax_ins_force = []
    if Plot.FoR in plot:
        fig_FoR = plot_grid(singleplot_width, 1, 3)
        ax_FoR = []
        ax_ins_FoR = []

    titles = ["Overview - Lin", "Overview - Log", "Zoom"]
    scale_insets = ["lin", "log", "lin"]
    x_positions = [0.167, 0.5, 0.833]
    for cell, (title, scale_inset, x_position) in enumerate(
        zip(titles, scale_insets, x_positions)
    ):
        cell_rect = cal_cell(cell, 1, 3)
        if Plot.force in plot:
            ax_single, ax_ins_single = plot_cell(
                fig_force,
                cell_rect,
                scaling_factor,
                plotranges,
                scale_inset,
                "force",
            )
            ax_force.append(ax_single)
            ax_ins_force.append(ax_ins_single)
            fig_force.text(
                x_position,
                0.975,
                title,
                ha="center",
                va="top",
                fontweight="bold",
                fontsize=36 * scaling_factor,
            )
        if Plot.FoR in plot:
            ax_single, ax_ins_single = plot_cell(
                fig_FoR,
                cell_rect,
                scaling_factor,
                plotranges,
                scale_inset,
                "FoR",
            )
            ax_FoR.append(ax_single)
            ax_ins_FoR.append(ax_ins_single)
            fig_FoR.text(
                x_position,
                0.975,
                title,
                ha="center",
                va="top",
                fontweight="bold",
                fontsize=36 * scaling_factor,
            )

    colors = {"trace": "red", "retrace": "blue"}
    for run, run_data in smoothed_runs.items():
        separation_thin = run_data["separation"][::nth]
        force_thin = run_data["force"][::nth]
        FoR_thin = run_data["FoR"][::nth]

        if Plot.force in plot:
            for ax_idx, ax_single in enumerate(ax_force):
                plot_smoothed_overlay(
                    ax_single,
                    ax_ins_force[ax_idx],
                    separation_thin,
                    force_thin,
                    scaling_factor,
                    colors.get(run, "black"),
                    run,
                )
        if Plot.FoR in plot:
            for ax_idx, ax_single in enumerate(ax_FoR):
                plot_smoothed_overlay(
                    ax_single,
                    ax_ins_FoR[ax_idx],
                    separation_thin,
                    FoR_thin,
                    scaling_factor,
                    colors.get(run, "black"),
                    run,
                )

    if Plot.force in plot:
        scale_axes(
            ax_force[0], ax_ins_force[0], plotranges_temp, "lin", "force"
        )
        scale_axes(
            ax_force[1], ax_ins_force[1], plotranges_temp, "log", "force"
        )
        scale_axes(
            ax_force[2], ax_ins_force[2], plotranges_temp, "lin", "force"
        )
        zoom(
            ax_force[2][1, 1],
            bl_zoom.F.min,
            bl_zoom.F.max,
            bl_zoom.F.step,
        )
        highlight_fitranges(ax_force[0], fitranges_save, mode="force")
        highlight_fitranges(ax_force[1], fitranges_save, mode="force")
        for ax_single in ax_force:
            ax_single[0, 1].legend()
        if save:
            fig_force.savefig(
                force_file,
                transparent=None,
                dpi=150,
                bbox_inches="tight",
                pad_inches=0.1,
                facecolor="auto",
                edgecolor="auto",
            )
        elif force_file.exists():
            force_file.unlink()

    if Plot.FoR in plot:
        scale_axes(ax_FoR[0], ax_ins_FoR[0], plotranges_temp, "lin", "FoR")
        scale_axes(ax_FoR[1], ax_ins_FoR[1], plotranges_temp, "log", "FoR")
        scale_axes(ax_FoR[2], ax_ins_FoR[2], plotranges_temp, "lin", "FoR")
        zoom(
            ax_FoR[2][1, 1],
            bl_zoom.FoR.min,
            bl_zoom.FoR.max,
            bl_zoom.FoR.step,
        )
        highlight_fitranges(ax_FoR[0], fitranges_save, mode="FoR")
        highlight_fitranges(ax_FoR[1], fitranges_save, mode="FoR")
        for ax_single in ax_FoR:
            ax_single[0, 1].legend()
        if save:
            fig_FoR.savefig(
                FoR_file,
                transparent=None,
                dpi=150,
                bbox_inches="tight",
                pad_inches=0.1,
                facecolor="auto",
                edgecolor="auto",
            )
        elif FoR_file.exists():
            FoR_file.unlink()

    plt.show(block=False)
    plt.pause(0.1)
    plt.close()


def smooth_mastercurve(
    main_path,
    fitranges_df,
    TrOrRe,
    k,
    singleplot_width,
    plotranges,
    nth,
    sigma,
    plot=Plot.both,
    save=True,
    plot_trace_retrace_overlay=False,
):
    """
    Smooth the previously merged master curve(s) and save the smoothed result.

    This function loads the master curve trio (separationMaster, forceMaster,
    forceMaster_FoR) produced by `merge_curves` from each measurement's
    `extra` directory, converts separation to the original sensor coordinate
    (zsnsr) so smoothing does not distort the mechanical coupling, applies a
    Gaussian filter to the force and force over effective radius (FoR = F / R_eff) signals, then
    converts the smoothed data back to separation and saves the smoothed
    master curves using `save_mastercurves`.

    Parameters
    ----------
    main_path : pathlib.Path or str
            Root directory containing measurement subfolders.
    fitranges_df: pd.DataFrame
            DataFrame whose first column lists the measurement folders to
            process (the remaining columns are not used here).
    TrOrRe : iterable of str
            Iterable of run names to process (usually ["trace", "retrace"] or
            similar). The function will loop over these to locate `extra` folders.
    k: float
            Spring constant in N/m.
    singleplot_width : float
            Width of one cell of the plot grid (inches). The smoothing figures
            have three cells in a row, so they are three times as wide.
    plotranges : PlotRanges
            Axis ranges of the plots, in display units (see `PlotRanges`).
            Old-style dictionaries are still accepted. Ranges left as None
            are chosen automatically from the data.
    nth : int
            Downsampling step used for plotting (e.g. `series[::nth]`). Must be a
            positive integer. This does not affect the saved smoothed data.
    sigma : float
            Standard deviation (in number of samples) of the Gaussian kernel used
            by `scipy.ndimage.gaussian_filter1d` to smooth the `forceMaster` and
            `forceMaster_FoR` series. Must be >= 0. Larger values produce stronger
            smoothing; 0 disables smoothing (the data are copied unchanged).
    plot: Flag
            Determines whether to plot nothing (Plot.none), the force (Plot.force),
            FoR (Plot.FoR) or both (Plot.both).
    save: boolean
            If True, the created plots are saved to disk.
    plot_trace_retrace_overlay: boolean
            If True, an additional trace/retrace overlay plot is created per
            measurement (requires both "trace" and "retrace" in `TrOrRe`).
            The smoothed trace curve is plotted in red, retrace in blue, using
            the same lin/log/zoom layout as the regular smoothing plots.

    Returns
    -------
    None

    Side effects
    ------------
    - Loads master curve files from each measurement's `txt/<run>/extra`
        directory using `load_mastercurves`, and the fit ranges from
        `txt/<run>/Force_vs_Separation/fitranges.txt` (written by `transform`).
    - Writes smoothed master curve files back to the same `extra` directory
        via `save_mastercurves`.
    - Produces matplotlib figures (overview and zoom) using existing plotting
        utilities; the figures are created in-process but not explicitly returned.

    Notes and edge cases
    --------------------
    - If the master curve files or `fitranges.txt` are missing or unreadable,
        a message is printed and that run is skipped; the remaining runs and
        measurements are still processed.
    - A `sigma` of 0 results in no smoothing; the filter is bypassed because
        `gaussian_filter1d` itself fails for sigma=0.
    - `nth` must be >= 1; if it is larger than the series length the plotting
        helpers will receive heavily downsampled arrays (no impact on saved data).
    - The function assumes `save_mastercurves` accepts pandas Series with the
        same names used here (e.g. 'separationMaster_smth', 'forceMaster_smth').
    """

    print(str(main_path))

    # Calculate the scaling factor depending on the single plot width
    scaling_factor = cal_scaling_factor(singleplot_width)
    plotranges = PlotRanges.coerce(plotranges)  # Also accepts old-style dicts

    bl_zoom = plotranges.scaled().bl_zoom  # y ranges of the zoom (SI units)

    for directory in fitranges_df.itertuples(index=True):

        # --- Extract measurement ---#
        measurement = directory[1]

        txt_path = main_path / measurement / "txt"
        smoothed_runs = {}

        # --- Loop over approach and retraction ---#
        for run in TrOrRe:

            print(f"{measurement} - {run}")
            run_path = txt_path / run
            extra_path = run_path / "extra"
            FvsSep_path = run_path / "Force_vs_Separation"

            force_file = extra_path / "F_vs_Sep_Smoothing.png"
            FoR_file = extra_path / "FoR_vs_Sep_Smoothing.png"

            # --- Load master curves ---#
            separationMaster, forceMaster, forceMaster_FoR = load_mastercurves(
                extra_path
            )
            if (
                separationMaster is None
                or forceMaster is None
                or forceMaster_FoR is None
            ):
                print(
                    f"Skipping {measurement} - {run}: master curve files missing or unreadable in {extra_path}."
                )
                continue
            fitranges_path = FvsSep_path / "fitranges.txt"
            if not fitranges_path.exists():
                print(
                    f"Skipping {measurement} - {run}: {fitranges_path.name} not found. Run transform first."
                )
                continue

            # --- Convert separation to zsnsr for smoothing ---#
            zsnsr_smth = separationMaster.rename("zsnsr_smth")
            zsnsr_smth -= forceMaster / k

            # --- Smoothing ---#
            # (sigma = 0 means no smoothing; gaussian_filter1d fails for it)
            if sigma > 0:
                force_values = gaussian_filter1d(
                    forceMaster, sigma, mode="nearest"
                )  # Apply Gaussian filter to force
                FoR_values = gaussian_filter1d(
                    forceMaster_FoR, sigma, mode="nearest"
                )  # Apply Gaussian filter to FoR
            else:
                force_values = forceMaster.to_numpy(copy=True)
                FoR_values = forceMaster_FoR.to_numpy(copy=True)
            forceMaster_smth = pd.Series(force_values, name="forceMaster_smth")
            forceMaster_smth_FoR = pd.Series(
                FoR_values, name="forceMaster_smth_FoR"
            )

            # --- Convert zsnsr to separation after smoothing ---#
            separationMaster_smth = zsnsr_smth.rename("separationMaster_smth")
            separationMaster_smth += forceMaster_smth / k

            # --- Load fit ranges again ---#
            fitranges_save = pd.read_csv(
                FvsSep_path / "fitranges.txt", sep="\t", header=0
            )

            if plot != Plot.none:  # Check whether plotting is desired
                # --- Create plot area for grid ---#
                if Plot.force in plot:  # Force
                    fig_force = plot_grid(singleplot_width, 1, 3)
                if Plot.FoR in plot:  # FoR
                    fig_FoR = plot_grid(singleplot_width, 1, 3)

                # --- Create left cell ---#
                cell_rect = cal_cell(0, 1, 3)
                if Plot.force in plot:  # Force
                    ax1_force, ax1_ins_force = plot_cell(
                        fig_force,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "force",
                    )
                    fig_force.text(
                        0.167,
                        0.975,
                        "Overview - Lin",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    ax1_FoR, ax1_ins_FoR = plot_cell(
                        fig_FoR,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "FoR",
                    )
                    fig_FoR.text(
                        0.167,
                        0.975,
                        "Overview - Lin",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )

                # --- Create middle cell ---#
                cell_rect = cal_cell(1, 1, 3)
                if Plot.force in plot:  # Force
                    ax2_force, ax2_ins_force = plot_cell(
                        fig_force,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "log",
                        "force",
                    )
                    fig_force.text(
                        0.5,
                        0.975,
                        "Overview - Log",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    ax2_FoR, ax2_ins_FoR = plot_cell(
                        fig_FoR,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "log",
                        "FoR",
                    )
                    fig_FoR.text(
                        0.5,
                        0.975,
                        "Overview - Log",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )

                # --- Create right cell ---#
                cell_rect = cal_cell(2, 1, 3)
                if Plot.force in plot:  # Force
                    ax3_force, ax3_ins_force = plot_cell(
                        fig_force,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "force",
                    )
                    fig_force.text(
                        0.833,
                        0.975,
                        "Zoom",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    ax3_FoR, ax3_ins_FoR = plot_cell(
                        fig_FoR,
                        cell_rect,
                        scaling_factor,
                        plotranges,
                        "lin",
                        "FoR",
                    )
                    fig_FoR.text(
                        0.833,
                        0.975,
                        "Zoom",
                        ha="center",
                        va="top",
                        fontweight="bold",
                        fontsize=36 * scaling_factor,
                    )

                # --- Thinning for plotting ---#
                (
                    separationMaster_thin,
                    forceMaster_thin,
                    forceMaster_thin_FoR,
                ) = (
                    separationMaster[::nth],
                    forceMaster[::nth],
                    forceMaster_FoR[::nth],
                )
                (
                    separationMaster_smth_thin,
                    forceMaster_smth_thin,
                    forceMaster_smth_thin_FoR,
                ) = (
                    separationMaster_smth[::nth],
                    forceMaster_smth[::nth],
                    forceMaster_smth_FoR[::nth],
                )

                # --- Plot in cells ---#
                if Plot.force in plot:  # Force
                    plot_smoothed(
                        ax1_force,
                        ax1_ins_force,
                        separationMaster_thin,
                        separationMaster_smth_thin,
                        forceMaster_thin,
                        forceMaster_smth_thin,
                        scaling_factor,
                    )
                    plot_smoothed(
                        ax2_force,
                        ax2_ins_force,
                        separationMaster_thin,
                        separationMaster_smth_thin,
                        forceMaster_thin,
                        forceMaster_smth_thin,
                        scaling_factor,
                    )
                    plot_smoothed(
                        ax3_force,
                        ax3_ins_force,
                        separationMaster_thin,
                        separationMaster_smth_thin,
                        forceMaster_thin,
                        forceMaster_smth_thin,
                        scaling_factor,
                    )
                if Plot.FoR in plot:  # FoR
                    plot_smoothed(
                        ax1_FoR,
                        ax1_ins_FoR,
                        separationMaster_thin,
                        separationMaster_smth_thin,
                        forceMaster_thin_FoR,
                        forceMaster_smth_thin_FoR,
                        scaling_factor,
                    )
                    plot_smoothed(
                        ax2_FoR,
                        ax2_ins_FoR,
                        separationMaster_thin,
                        separationMaster_smth_thin,
                        forceMaster_thin_FoR,
                        forceMaster_smth_thin_FoR,
                        scaling_factor,
                    )
                    plot_smoothed(
                        ax3_FoR,
                        ax3_ins_FoR,
                        separationMaster_thin,
                        separationMaster_smth_thin,
                        forceMaster_thin_FoR,
                        forceMaster_smth_thin_FoR,
                        scaling_factor,
                    )

                # --- Rescale axes ---#
                plotranges_temp = dynamic_plotranges(
                    separationMaster, forceMaster, forceMaster_FoR, plotranges
                )
                if Plot.force in plot:  # Force
                    scale_axes(
                        ax1_force,
                        ax1_ins_force,
                        plotranges_temp,
                        "lin",
                        "force",
                    )
                    scale_axes(
                        ax2_force,
                        ax2_ins_force,
                        plotranges_temp,
                        "log",
                        "force",
                    )
                    scale_axes(
                        ax3_force,
                        ax3_ins_force,
                        plotranges_temp,
                        "lin",
                        "force",
                    )
                    zoom(
                        ax3_force[1, 1],
                        bl_zoom.F.min,
                        bl_zoom.F.max,
                        bl_zoom.F.step,
                    )
                    highlight_fitranges(ax1_force, fitranges_save, mode="force")
                    highlight_fitranges(ax2_force, fitranges_save, mode="force")
                if Plot.FoR in plot:  # FoR
                    scale_axes(
                        ax1_FoR, ax1_ins_FoR, plotranges_temp, "lin", "FoR"
                    )
                    scale_axes(
                        ax2_FoR, ax2_ins_FoR, plotranges_temp, "log", "FoR"
                    )
                    scale_axes(
                        ax3_FoR, ax3_ins_FoR, plotranges_temp, "lin", "FoR"
                    )
                    zoom(
                        ax3_FoR[1, 1],
                        bl_zoom.FoR.min,
                        bl_zoom.FoR.max,
                        bl_zoom.FoR.step,
                    )
                    highlight_fitranges(ax1_FoR, fitranges_save, mode="FoR")
                    highlight_fitranges(ax2_FoR, fitranges_save, mode="FoR")

                # --- Save figures ---#
                if save and Plot.force in plot:  # force
                    fig_force.savefig(
                        force_file,
                        transparent=None,
                        dpi=150,
                        bbox_inches="tight",
                        pad_inches=0.1,
                        facecolor="auto",
                        edgecolor="auto",
                    )
                elif force_file.exists():
                    force_file.unlink()
                if save and Plot.FoR in plot:  # FoR
                    fig_FoR.savefig(
                        FoR_file,
                        transparent=None,
                        dpi=150,
                        bbox_inches="tight",
                        pad_inches=0.1,
                        facecolor="auto",
                        edgecolor="auto",
                    )
                elif FoR_file.exists():
                    FoR_file.unlink()

                # --- Display & close figures ---#
                plt.show(block=False)
                plt.pause(0.1)
                plt.close()

            else:  # Delete previous images if no plots are desired
                if force_file.exists():  # force
                    force_file.unlink()
                if FoR_file.exists():  # FoR
                    FoR_file.unlink()

            # --- Save smoothed data ---#
            save_mastercurves(
                separationMaster_smth,
                forceMaster_smth,
                forceMaster_smth_FoR,
                extra_path,
            )

            smoothed_runs[run] = {
                "separation": separationMaster_smth,
                "force": forceMaster_smth,
                "FoR": forceMaster_smth_FoR,
                "fitranges": fitranges_save,
            }

        if plot_trace_retrace_overlay and plot != Plot.none:
            save_trace_retrace_smoothing_overlay(
                measurement,
                txt_path,
                smoothed_runs,
                singleplot_width,
                scaling_factor,
                plotranges,
                nth,
                plot,
                save,
            )

    print(f"Finished with directory {main_path.name}.")
