import pandas as pd


from afmPyTools.afm_plotting import *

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


def load_mastercurves(path):   #Imports master curves into dataframes

    #--- Filenames ---#
    savename_separation = 'separationMaster.txt'
    savename_force = 'forceMaster.txt'
    savename_FoR = 'forceMaster_FoR.txt' 

    #--- Load Data ---#
    separationMaster = load_data(path / savename_separation, Reverse=False)
    forceMaster = load_data(path / savename_force, Reverse=False)
    forceMaster_FoR = load_data(path / savename_FoR, Reverse=False)

    return separationMaster, forceMaster, forceMaster_FoR