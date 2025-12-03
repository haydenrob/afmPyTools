import colorsys
import copy
import igor.binarywave
import IPython
import math
import sys
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
from numpy.polynomial.polynomial import polyvander
import pandas as pd
import pathlib as pl
import tkinter as tk
from matplotlib.gridspec import GridSpec
from mpl_toolkits.axes_grid1.inset_locator import inset_axes, mark_inset
from scipy import stats
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks
from IPython.display import display


def load_fitranges(paths_folder):   
    """
    Loads the pathname_wave and the relativeFit_wave
    """

    pathnames = pd.read_csv(paths_folder / 'pathName_wave.txt', sep="\t", skiprows = 1, names =['pathname', 'spring_constant', 'R_eff'])
    fitranges = pd.read_csv(paths_folder / 'relativeFit_wave.txt', sep="\t", skiprows = 1, names =['CC_lowlim', 'CC_highlim', 'BL_lowlim', 'BL_highlim'])

    return pathnames, fitranges



def load_data(path, Reverse=True):     
    """
    Imports data from text file into dataframe
    """
    
    try:
        df = pd.read_csv(path, sep='\t', header=0)   
        if Reverse:                                  #For raw data: DeflV from 'wave1' and zsnsr from 'wave2' 
            df = df[df.columns[[1, 0]]]              #Reverses the order to return zsnsr, DeflV
        #For transformed data the columns don't have to be reversed
        return df.squeeze()
        
    except:
        return None

