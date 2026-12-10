import math
import numpy as np
from numpy.polynomial.polynomial import polyvander
import pandas as pd
import pathlib as pl
from enum import Enum, auto


class Feedback(Enum):
    """
    Enables to check for the type of feedback loop that was used to aquired the data
    """

    NONE = 0
    OPEN = auto()
    CLOSED = auto()


def return_path(path_str):
    """
    Checks if path_str is empty. If not, uses the corresponding path. If empty,
    uses the parent directory of the current working directory.

    Returns a tuple `(path, path / "paths")`.
    """

    if path_str.strip():
        path = pl.Path(path_str)
    else:
        path = pl.Path.cwd().parent

    return path, path / "paths"


def ask_user(len_data, peaks, measurement, filename):
    """
    Pop up window in case several peaks are found when looking for the
    transition from approach to retraction. Returns the chosen split index
    (first peak, last peak or the middle of the data) as a string, or None if
    the window is closed without a choice.

    tkinter is only imported here. If it is not installed or no display is
    available, a message is printed and the last peak is used without asking.
    """

    def last_peak(reason):
        print(
            f"Cannot show the dialog for {filename} in {measurement} ({reason}). "
            "Splitting at the last peak."
        )
        return f"{peaks[-1]}"

    def choose(option):
        nonlocal choice
        choice = option
        root.quit()
        root.destroy()

    try:
        import tkinter as tk
    except ImportError:
        return last_peak("tkinter is not installed")

    center = math.ceil(0.5 * len_data)
    choice = None
    try:
        root = tk.Tk()
    except tk.TclError as error:
        return last_peak(error)
    root.title("User input required!")
    root.lift()  # raise above other windows
    root.attributes("-topmost", True)  # make it "always on top"
    root.after_idle(
        root.attributes, "-topmost", False
    )  # then release "always on top"

    tk.Label(
        root,
        text=f"Multiple peaks found in curve {filename} in folder {measurement}!\nHow to proceed?",
        font=("Arial", 20, "bold"),
        padx=25,
        pady=10,
    ).pack()

    tk.Button(
        root,
        text="Split at first peak.",
        font=("Arial", 20),
        padx=25,
        pady=10,
        command=lambda: choose(f"{peaks[0]}"),
    ).pack()
    tk.Button(
        root,
        text="Split at last peak.",
        font=("Arial", 20),
        padx=25,
        pady=10,
        command=lambda: choose(f"{peaks[-1]}"),
    ).pack()
    tk.Button(
        root,
        text="Split exactly in the middle",
        font=("Arial", 20),
        padx=25,
        pady=10,
        command=lambda: choose(f"{center}"),
    ).pack()
    # tk.Button(root, text="Exit program", font=("Arial", 20), padx=25, pady=20, command=lambda: exit_program(root)).pack()   #Not necessary for JupyterLab

    root.mainloop()

    return choice


# def exit_program(root):           #Exits the program. Not necessary for JupyterLab
#
#    root.destroy()
#    print("Exiting program...")
#    #sys.exit(0)                  #0 = success, nonzero for errors


def linear_fit(xdata, ydata, start_idx, end_idx):
    """
    Fits a straight line to xdata[start_idx:end_idx] and ydata[start_idx:end_idx]
    (end_idx excluded).

    Returns (slope, intercept, slope_err, intercept_err, sigma), where sigma is
    the residual standard deviation. Returns five Nones if fewer than two
    points are selected.
    """

    if (
        end_idx - start_idx < 2
    ):  # Return 'None' if slice contains less than 2 values

        return None, None, None, None, None

    else:

        x_fit = xdata[start_idx:end_idx]
        y_fit = ydata[
            start_idx:end_idx
        ]  # Specifies fit ranges based on indices, excludes end_idx

        # --- Linear fit ---#
        p, (residuals, rank, sv, rcond) = np.polynomial.Polynomial.fit(
            x_fit, y_fit, deg=1, full=True
        )
        intercept, slope = (
            p.convert().coef
        )  # Convert polynomial object to coefficients

        # --- Calculate coefficient errors ---#
        residual_sum = (
            residuals[0]
            if len(residuals) > 0
            else np.sum((y_fit - p(x_fit)) ** 2)
        )
        dof = max(len(y_fit) - 2, 1)
        sigma = np.sqrt(residual_sum / dof)  # Calculate residual variance
        V = polyvander(x_fit, deg=1)
        cov_matrix = sigma**2 * np.linalg.inv(V.T @ V)
        intercept_err, slope_err = np.sqrt(np.diag(cov_matrix))

        return slope, intercept, slope_err, intercept_err, sigma


def line_subtract(xdata, ydata, slope, intercept):
    """
    Subtracts line from data and returns corrected ydata
    """

    y_fit = slope * xdata + intercept
    ydata_corr = ydata.copy()
    ydata_corr -= y_fit

    return ydata_corr


def find_index(data, value):
    """
    Determines the index at which the data comes closest to value
    """

    return (data - value).abs().values.argmin()


def _get_optional_cc_value(cc_fitparams, names):
    """
    Return the first available, non-empty CC parameter from a Series/dict.
    """

    if cc_fitparams is None:
        return None

    for name in names:
        if name in cc_fitparams:
            value = cc_fitparams[name]
            if pd.notna(value):
                return value

    return None


def fixed_sensitivity_fit(zsnsr, DeflV_corr, cc_fitparams):
    """
    Build CC fit parameters from a fixed sensitivity value.

    The CC line has the given slope and passes through the point with the
    smallest zsnsr. Returns five Nones if no sensitivity is found in
    `cc_fitparams`.
    """

    slope_CC = _get_optional_cc_value(
        cc_fitparams,
        [
            "slope_CC",
            "slope cc",
            "sensitivity",
            r"sensitivity / \si{\volt\per\metre}",
        ],
    )
    if slope_CC is None:
        return None, None, None, None, None

    slope_CC = float(slope_CC)
    left_idx = zsnsr.idxmin()
    intercept_CC = float(
        DeflV_corr.loc[left_idx] - slope_CC * zsnsr.loc[left_idx]
    )

    slope_err_CC = _get_optional_cc_value(
        cc_fitparams,
        [
            "slope_err_CC",
            "slope error CC",
            "sensitivity_error",
            r"sensitivity error / \si{\volt\per\metre}",
        ],
    )
    intercept_err_CC = _get_optional_cc_value(
        cc_fitparams,
        [
            "intercept_err_CC",
            "intercept error CC",
            "constant_compliance_offset_error",
            r"constant compliance offset error / \si{\volt}",
        ],
    )
    sigma_CC = _get_optional_cc_value(
        cc_fitparams,
        [
            "sigma_CC",
            "constant_compliance_sigma",
            r"constant compliance residual standard deviation / \si{\volt}",
        ],
    )

    return slope_CC, intercept_CC, slope_err_CC, intercept_err_CC, sigma_CC


def conversion(
    zsnsr,
    DeflV,
    k,
    R_eff,
    idx,
    fitranges,
    Apply_FoR_threshold=False,
    FoR_threshold=None,
    cc_fitparams=None,
):
    """
    Converts DeflV vs zsnsr to force vs separation.

    Steps: (1) fit and subtract a baseline (BL fit range); (2) fit the
    constant-compliance (CC) line to get the sensitivity and contact point, or
    use the fixed sensitivity from `cc_fitparams` if given; (3) convert to
    separation and force (F = k * deflection) and FoR = F / R_eff; (4) if
    `Apply_FoR_threshold`, move the upper CC fit limit to where FoR is closest
    to `FoR_threshold` and redo steps 2 and 3.

    Fit ranges in row `idx` of `fitranges` are fractions of the curve length:
    columns 0-1 are the CC limits, columns 2-3 the baseline limits.

    Returns (fitranges_temp, fitranges_single, fitparams_single, separation,
    force, FoR). The first is a copy of `fitranges` (with the CC upper limit
    updated if the FoR threshold was applied); the next two are one-row
    DataFrames (NaN-filled if a fit failed). The last three are None if a fit
    failed.
    """

    # --- Convert relative fit ranges to indices ---#
    num_pnts = len(zsnsr)  # Length of force curve
    CC_lowlim_idx = round(fitranges.iloc[idx, 0] * num_pnts)
    CC_highlim_idx = round(fitranges.iloc[idx, 1] * num_pnts)
    BL_lowlim_idx = round(fitranges.iloc[idx, 2] * num_pnts)
    BL_highlim_idx = round(fitranges.iloc[idx, 3] * num_pnts)

    fitranges_temp = fitranges.copy()

    # --- Prepare dataframe to save the fit ranges ---#
    fitranges_single = pd.DataFrame(
        np.nan,
        index=[0],
        columns=[
            "filename",
            "length / points",
            "CC_lowlim_idx",
            "CC_lowlim_force / N",
            "CC_lowlim_FoR / N/m",
            "CC_highlim_idx",
            "CC_highlim_force / N",
            "CC_highlim_FoR / N/m",
            "BL_lowlim_idx",
            "BL_lowlim_separation / m",
            "BL_highlim_idx",
            "BL_highlim_separation / m",
        ],
    )

    # --- Prepare dataframe to save the fit parameters ---#
    fitparams_single = pd.DataFrame(
        np.nan,
        index=[0],
        columns=[
            "filename",
            r"sensitivity / \si{\volt\per\metre}",
            r"sensitivity error / \si{\volt\per\metre}",
            r"constant compliance offset / \si{\volt}",
            r"constant compliance offset error / \si{\volt}",
            r"constant compliance residual standard deviation / \si{\volt}",
            r"baseline slope / \si{\volt\per\metre}",
            r"baseline slope error / \si{\volt\per\metre}",
            r"baseline offset / \si{\volt}",
            r"baseline offset error / \si{\volt}",
            r"baseline residual standard deviation / \si{\volt}",
        ],
    )

    # --- Baseline fit and subtraction ---#
    slope_BL, intercept_BL, slope_err_BL, intercept_err_BL, sigma_BL = (
        linear_fit(zsnsr, DeflV, BL_lowlim_idx, BL_highlim_idx)
    )
    if slope_BL is None or intercept_BL is None:  # In case the fit didn't work
        return (
            fitranges_temp,
            fitranges_single,
            fitparams_single,
            None,
            None,
            None,
        )
    DeflV_corr = line_subtract(zsnsr, DeflV, slope_BL, intercept_BL)
    ####
    #
    #
    #
    #
    #
    #
    #
    #
    #
    # --- Sensitivity fit ---#
    if cc_fitparams is None:
        slope_CC, intercept_CC, slope_err_CC, intercept_err_CC, sigma_CC = (
            linear_fit(zsnsr, DeflV_corr, CC_lowlim_idx, CC_highlim_idx)
        )
    else:
        slope_CC, intercept_CC, slope_err_CC, intercept_err_CC, sigma_CC = (
            fixed_sensitivity_fit(zsnsr, DeflV_corr, cc_fitparams)
        )
    if slope_CC is None or intercept_CC is None:  # In case the fit didn't work
        return (
            fitranges_temp,
            fitranges_single,
            fitparams_single,
            None,
            None,
            None,
        )

    #
    #
    #
    #
    #
    sensitivity = (
        slope_CC  # Sensitivity, negative because our curves start from contact
    )
    contact = -intercept_CC / slope_CC  # Contact point

    # --- Create separation and force ---#
    separation = zsnsr.copy()
    force = DeflV_corr.copy()

    # --- First conversion ---#
    deflection = -DeflV_corr / sensitivity
    separation = zsnsr - contact + deflection
    force = deflection * k
    separation.rename("separation", inplace=True)
    force.rename("force", inplace=True)

    # --- Calculate FoR ---#
    FoR = force.rename("FoR")
    FoR /= R_eff

    # --- Optional: Second conversion according to given FoR_threshold ---#
    if Apply_FoR_threshold:

        # --- Find new limit for constant compliance fit ---#
        CC_highlim_idx = find_index(FoR, FoR_threshold)

        # --- Redo the conversion ---#
        ####
        #
        #
        # hier nochmal fit kan ersmal ignoriert werden
        #
        #
        # --- Sensitivity fit ---#
        if cc_fitparams is None:
            slope_CC, intercept_CC, slope_err_CC, intercept_err_CC, sigma_CC = (
                linear_fit(zsnsr, DeflV_corr, CC_lowlim_idx, CC_highlim_idx)
            )
        else:
            slope_CC, intercept_CC, slope_err_CC, intercept_err_CC, sigma_CC = (
                fixed_sensitivity_fit(zsnsr, DeflV_corr, cc_fitparams)
            )
        if (
            slope_CC is None or intercept_CC is None
        ):  # In case the fit didn't work
            return (
                fitranges_temp,
                fitranges_single,
                fitparams_single,
                None,
                None,
                None,
            )
        fitranges_temp.iloc[idx, 1] = CC_highlim_idx / num_pnts
        sensitivity = slope_CC  # Sensitivity, negative because our curves start from contact
        contact = -intercept_CC / slope_CC  # Contact point

        # --- Second conversion ---#
        deflection = -DeflV_corr / sensitivity
        separation = zsnsr - contact + deflection
        force = deflection * k
        FoR = force / R_eff

        # --- Rename again ---#
        separation.rename("separation", inplace=True)
        force.rename("force", inplace=True)
        FoR.rename("FoR", inplace=True)

    # --- Save fit ranges ---#
    CC_highlim_save_idx = max(CC_highlim_idx - 1, 0)
    BL_highlim_save_idx = max(BL_highlim_idx - 1, 0)

    fitranges_single["length / points"] = num_pnts  # Number of data points
    (
        fitranges_single["CC_lowlim_idx"],
        fitranges_single["CC_lowlim_force / N"],
        fitranges_single["CC_lowlim_FoR / N/m"],
    ) = (CC_lowlim_idx, force.iloc[CC_lowlim_idx], FoR.iloc[CC_lowlim_idx])
    (
        fitranges_single["CC_highlim_idx"],
        fitranges_single["CC_highlim_force / N"],
        fitranges_single["CC_highlim_FoR / N/m"],
    ) = (
        CC_highlim_idx,
        force.iloc[CC_highlim_save_idx],
        FoR.iloc[CC_highlim_save_idx],
    )  # Upper index is always excluded
    (
        fitranges_single["BL_lowlim_idx"],
        fitranges_single["BL_lowlim_separation / m"],
    ) = (BL_lowlim_idx, separation.iloc[BL_lowlim_idx])
    (
        fitranges_single["BL_highlim_idx"],
        fitranges_single["BL_highlim_separation / m"],
    ) = (
        BL_highlim_idx,
        separation.iloc[BL_highlim_save_idx],
    )  # Upper index is always excluded

    # --- Save fit results to dataframe---#
    (
        fitparams_single[r"baseline slope / \si{\volt\per\metre}"],
        fitparams_single[r"baseline slope error / \si{\volt\per\metre}"],
    ) = (slope_BL, slope_err_BL)
    (
        fitparams_single[r"baseline offset / \si{\volt}"],
        fitparams_single[r"baseline offset error / \si{\volt}"],
    ) = (intercept_BL, intercept_err_BL)
    fitparams_single[r"baseline residual standard deviation / \si{\volt}"] = (
        sigma_BL
    )
    (
        fitparams_single[r"sensitivity / \si{\volt\per\metre}"],
        fitparams_single[r"sensitivity error / \si{\volt\per\metre}"],
    ) = (slope_CC, slope_err_CC)
    (
        fitparams_single[r"constant compliance offset / \si{\volt}"],
        fitparams_single[r"constant compliance offset error / \si{\volt}"],
    ) = (intercept_CC, intercept_err_CC)
    fitparams_single[
        r"constant compliance residual standard deviation / \si{\volt}"
    ] = sigma_CC

    return (
        fitranges_temp,
        fitranges_single,
        fitparams_single,
        separation,
        force,
        FoR,
    )


def cal_rows(ncols, num_of_plots):
    """
    Calculates the number of rows necessary for a given number of columns to display all curves
    """

    nrows = math.ceil(num_of_plots / ncols)

    return nrows


def save_fvssep(counter, separation, force, FoR, save_path):
    """
    Saves separation, force and FoR as three tab-separated columns to
    `<save_path>/Force_vs_Separation<counter>.txt`.
    """

    savename = "Force_vs_Separation" + counter + ".txt"
    save_path = save_path / savename
    converted_data = pd.concat([separation, force, FoR], axis=1)
    converted_data.to_csv(save_path, sep="\t", index=False)


def mergeandsort(list_of_df):
    """
    Sort df according to first column, while preserving the rows themselves
    """

    df_merged = pd.concat(list_of_df, ignore_index=True)
    df_sorted = df_merged.sort_values(
        by=df_merged.columns[0], ascending=True, ignore_index=True
    )

    return df_sorted


def calculate_indices_for_legend(num_curves, num_markers):
    """
    Takes the number of curves and the desired number of markers and returns a
    list of (approximately) equidistant indices. The result always contains
    the last index and can be shorter than num_markers after rounding.
    """

    # --- Fix the limiting cases ---#
    if num_markers < 1:
        num_markers = 1
        print("At least one marker is required. Automatically fixed that.")
    if (
        num_markers > num_curves
    ):  # Prevent that more markers than curves are requested.
        num_markers = num_curves
        print("More markers than curves requested. Automatically fixed that.")

    # --- Calculate indices ---#
    positions = np.linspace(0, num_curves - 1, num_markers)
    indices = np.round(positions).astype(int)

    # --- Ensure uniqueness ---#
    indices[0] = 0
    indices[-1] = num_curves - 1
    indices = np.unique(indices)

    return indices.tolist()


def create_mask(df, column, multiples):
    """
    Returns a boolean mask that is True for rows of `df[column]` within
    `multiples` standard deviations of the column mean (inclusive). Entries
    that are NaN or non-numeric are False. If no entry is numeric, all rows
    are True; if exactly one is, only that row is True.
    """

    values = pd.to_numeric(df[f"{column}"], errors="coerce")
    if values.notna().sum() == 0:
        return pd.Series(True, index=df.index)
    if values.notna().sum() == 1:
        return values.notna()

    mean, stddev = values.mean(), values.std()
    mask = values.between(mean - multiples * stddev, mean + multiples * stddev)

    return mask


def normalize_number(number, counts):
    """
    Normalize `number` into a list of length `counts`.

    This function accepts either a scalar (int or float) or a sequence (list or tuple)
    and returns a list with exactly `counts` elements.

    Behaviour and algorithm
    -----------------------
    - If `number` is an int or float, a list repeating that value `counts` times is returned.
    - If `number` is a list or tuple, its length must equal `counts`; the input is
      returned as a `list` after validation.
    - `Counts` must be a positive integer.

    Parameters
    ----------
    number : int | float | list | tuple
        The value(s) to normalize.
    counts : int
        Desired length of the output list; must be a positive integer.

    Returns
    -------
    list
        A list of numbers with length `counts`.

    Raises
    ------
    ValueError
        If `counts` is not a positive integer or if a provided sequence has the wrong length.
    TypeError
        If `number` is not an int/float or a list/tuple of numbers.

    Notes and edge cases
    --------------------
    - Elements of input sequences are not further type-checked beyond the sequence type.
    - Passing a tuple will return a new list with the same values.
    """

    if not isinstance(counts, int) or counts <= 0:
        raise ValueError('"Counts" has to be a positive integer.')

    if isinstance(number, (int, float)):
        return [number] * counts
    elif isinstance(number, (list, tuple)):
        if len(number) != counts:
            raise ValueError(
                f"Length of input list ({len(number)}) is not correct. Expected length: {counts}."
            )
        return list(number)
    raise TypeError(
        "Please provide a number (int or float) or a list/tuple of numbers."
    )
