import pandas as pd


from afmPyTools.afm_plotting import *


def load_data(path, Reverse=True):
    """
    Imports tab-separated data from a text file.

    Returns a DataFrame (or a Series if the file has a single column) or None
    if the file cannot be read (any error is swallowed). If Reverse is True
    (raw data), the two columns are swapped so that the result is
    (zsnsr, DeflV).
    """

    try:
        df = pd.read_csv(path, sep="\t", header=0)
        if Reverse:  # For raw data: DeflV from 'wave1' and zsnsr from 'wave2'
            df = df[
                df.columns[[1, 0]]
            ]  # Reverses the order to return zsnsr, DeflV
        # For transformed data the columns don't have to be reversed
        return df.squeeze()

    except:
        return None


def load_mastercurves(path):
    """
    Imports separationMaster, forceMaster and forceMaster_FoR from `path`.

    Returns three Series; an entry is None if its file is missing or unreadable.
    """

    # --- Filenames ---#
    savename_separation = "separationMaster.txt"
    savename_force = "forceMaster.txt"
    savename_FoR = "forceMaster_FoR.txt"

    # --- Load Data ---#
    separationMaster = load_data(path / savename_separation, Reverse=False)
    forceMaster = load_data(path / savename_force, Reverse=False)
    forceMaster_FoR = load_data(path / savename_FoR, Reverse=False)

    return separationMaster, forceMaster, forceMaster_FoR
