import pandas as pd
import igor
import igor.binarywave
from scipy.signal import find_peaks
import pathlib as pl



from afm_plotting import *
from afm_import import *


# split approach and retract data

def split_approach_retract(main_path, paths_folder, plot_width=10):
    """
    Splits approach and retract data from raw .ibw files and saves them as .txt files.
    The split point is determined by finding peaks in the deflection data.
    If multiple peaks are found, the user is prompted to choose the split point.
    """

    scaling_factor = cal_scaling_factor(plot_width)

    #--- Load pathnames and fitranges ---#
    print(f'Starting with directory {main_path.name}.')
    pathnames, fitranges = load_fitranges(paths_folder)

    for directory in pathnames.itertuples(index=True):

        measurement = directory[1]
        
        try:
            
            #--- Helpers to check if data was captured with closed feedback loop ---#
            feedback_list = []
            feedback_flag = False
        
            print(f'Now starting with {measurement}.', flush=True)
        
            #--- Create paths ---#
            measurement_path = main_path / measurement
            approach_path = measurement_path / 'txt' / 'trace'
            retraction_path = measurement_path / 'txt' / 'retrace'
        
            #--- Scan for .ibw files ---#
            rawfiles = [rawfile for rawfile in measurement_path.iterdir() if rawfile.is_file() and rawfile.name.endswith('.ibw')]
        
            #--- Check if .ibw files were found ---#
            if len(rawfiles) == 0:
                print(f'Attention! No suitable files found in folder {measurement}.')
            else:
                approach_path.mkdir(parents=True, exist_ok=True)
                retraction_path.mkdir(parents=True, exist_ok=True)
        
            #--- Loop over all files ---#
            for rawfile in rawfiles:
        
                filename = rawfile.name
                
                try:
        
                    #--- Load data from .ibw file ---#
                    data_dic = igor.binarywave.load(rawfile)
                    data_single_dic = data_dic['wave']
                    data = data_single_dic['wData'].copy()
        
                    #zsnsr = data[:,2]   #Columns: [0]: RAW ('Real" zsnsr without smoothing), [2]: Zsnsr (Smoothed version of RAW -> What we always use)
                    #defl = data[:,1]   #Columns: [1]: Defl (DeflV times the InvOLS that was given at time of measurement), has to be extracted from metadata to convert it back to DeflV
        
                    #--- Read notes ---#
                    note = data_single_dic['note'].decode('ISO-8859-1')
                    entries = note.split('\r')
                    note_dict = {}
                    for entry in entries:
                        if ':' in entry:
                            key, value = entry.split(':', 1)  #Split at the first occurrence of ':'
                            note_dict[key] = value
        
                    #--- Check if data was captured with closed feedback loop ---#
                    if not note_dict['ForceMode'] == 'Closed Loop':
                        feedback_list.append(filename)
                        feedback_flag = True
        
                    #--- Convert deflection back to DeflV ---#
                    data[:,1] = data[:,1]/float(note_dict['InvOLS'])       
                    
                    #--- Calculate limits for peak finding ---#
                    n_min = np.argmin(data[:,1])
                    n_max = np.argmax(data[:,1])
                    DeflV_range = data[n_max,1] - data[n_min,1]
                    threshold_height = data[n_min,1] + 0.9 * DeflV_range   #Minimum peak height: 90% of DeflV range above minimum DeflV value
                    prominence = 0.5 * DeflV_range                         #Minimum prominence: 50$ of DeflV range 
                    
                    #--- Find peaks ---#
                    peaks, properties = find_peaks(data[:,1], height=threshold_height, prominence=prominence)
                    len_data = len(data)
                    Point_numbers = np.arange(len_data)
                    
                    #--- Check for number of peaks ---#
                    if len(peaks) == 0:
                        
                        print(f"No peaks found in {measurement} for {filename}. We split the data in the middle.")
                        peak = math.ceil(0.5*len_data)
                        #--- Optional: PLot for inspection ---#
                        plot_inspection(data, peaks, Point_numbers, peak, plot_width, scaling_factor)
                        plt.show()
                        
                    elif len(peaks) == 1:
                        
                        peak = peaks[0]
                        
                    elif np.all(properties['peak_heights'] == properties['peak_heights'][0]) and np.max(peaks) - np.min(peaks) <= 100:
                        
                        print(f"{len(peaks)} equal peaks with separation < 100 in {measurement} for {filename}. Taking last one.")
                        peak = peaks[-1]
                        #--- Optional: PLot for inspection ---#
                        plot_inspection(data, peaks, Point_numbers, peak, plot_width, scaling_factor)
                        plt.show()
                        
                    else:
                        
                        print(f'Attention! {len(peaks)} peaks found in {measurement} for {filename}!\nPeaks: {peaks}')
                        peak = peaks[-1]
        
                        #--- Optional: PLot for inspection ---#
                        plot_inspection(data, peaks, Point_numbers, peak, plot_width, scaling_factor)
                        plt.show()
                
                        peak = int(ask_user(len_data, peaks, measurement, filename))   #User can choose between splitting trace and retrace either at first peak, last peak or in the middle of all points
                        print(f'The data were split at index {peak}. The result is shown below.')
                        plot_inspection(data, peaks, Point_numbers, peak, plot_width, scaling_factor)
                        plt.show()
                        
                    approach = data[:peak+1]
                    retraction = data[peak+1:] if len(data[:,2]) < 2*peak+1 else data[peak+1:2*peak+1]   #Approach is always one data point longer than retraction. Only in case that the whole dataset is not 2 times as long as the position of the maximum, retraction runs flexible to the end of the dataset
                    
                    #--- Sort approach and retraction according to last column with zsnr data, while preserving the rows themselves ---#   
                    sort_approach = np.argsort(approach[:, -1])[::-1]
                    approach_sorted = approach[sort_approach]
                    approach_sorted[:, -1] *= -1                            #Random, but we did it like this in Igor
                    
                    sort_retraction = np.argsort(retraction[:, -1])[::-1]   
                    retraction_sorted = retraction[sort_retraction]
                    retraction_sorted[:, -1] *= -1                          #Random, but we did it like this in Igor
                    
                    approach_final = approach_sorted[:, [1,2]]              #Removes the third column. Columns 1 and 2 become 0 and 1, respectively
                    retraction_final = retraction_sorted[:, [1,2]]   
                    
                    #--- Save as .txt file ---#                 
                    save_name = 'TRACE_' + rawfile.name.replace('.ibw', '_RAW.txt')        
                    with open(approach_path / save_name, 'w', newline='\r') as f:
                        np.savetxt(f, approach_final, header='wave1\twave2', fmt=['%.7f', '%.7e'], delimiter='\t', comments='')
                    
                    save_name = 'RETRACE_' + rawfile.name.replace('.ibw', '_RAW.txt')
                    with open(retraction_path / save_name, 'w', newline='\r') as f:
                        np.savetxt(f, retraction_final, header='wave1\twave2', fmt=['%.7f', '%.7e'], delimiter='\t', comments='')

                except Exception as e:
                        print(f'Error processing {rawfile} in {measurement}: {e}.')
                        continue

            #--- Trigger a warning if data was not captured with closed feefback loop ---#
            if feedback_flag:
                print(rf'Attention! Some data in {measurement} was not captured with a closed feedback loop. Was this by purpose? The corresponding files are:\n{feedback_list}')

            print(f'Done with {measurement}.', flush=True)

        except Exception as e:   #Handle errors
            print(f'Skipping {measurement} due to error: {e}.')
            continue

    print(f'Finished with directory {main_path.name}.')



    # transform into force curve

def transform(main_path, paths_folder, plotranges, FoR_threshold, singleplot_width, ncols, nth, TrOrRe, scale_inset):

    scaling_factor = cal_scaling_factor(singleplot_width)

    #--- Load pathnames and fitranges ---#
    print(str(main_path))
    pathnames, fitranges = load_fitranges(paths_folder)

    for directory in pathnames.itertuples(index=True):

        #--- Extract measurement, spring contant and R_eff ---#
        idx = directory[0]
        measurement = directory[1]
        k = directory[2]
        R_eff = directory[3]

        txt_path = main_path / measurement / 'txt'
        
        #--- Loop over approach and retraction ---#
        for run in TrOrRe:   

            #--- List for fitparameters ---#
            fitparams_list = []

            print(f'{measurement} - {run}')
            run_path = txt_path / run
            FvsSep_path = run_path / 'Force_vs_Separation'
            FvsSep_path.mkdir(exist_ok=True)
            extra_path = run_path / 'extra'

            rawfiles = [rawfile for rawfile in run_path.iterdir() if rawfile.is_file() and rawfile.name.endswith ('_RAW.txt')]
            rawfiles.sort()
            num_rawfiles = len(rawfiles)

            #--- Create plot area for grid ---#
            nrows = cal_rows(ncols, num_rawfiles)
            fig_force = plot_grid(singleplot_width, nrows, ncols)   #Force
            fig_FoR = plot_grid(singleplot_width, nrows, ncols)     #FoR
            
            #--- Loop over all force curves ---#
            for num, rawfile in enumerate(rawfiles):

                title = pl.Path(rawfile).name
                rawfile_df = load_data(rawfile, Reverse=True)   #Returns raw data, rawfile_df.iloc[:, 0] = zsnsr and rawfile_df.iloc[:, 1] = DeflV
                zsnsr = rawfile_df.iloc[:, 0]
                DeflV = rawfile_df.iloc[:, 1]

                #--- Conversion from DeflV vs zsnsr to force vs separation ---#
                fitranges_temp, fitparams_single, separation, force, FoR = conversion(zsnsr, DeflV, k, R_eff, idx, fitranges, True, FoR_threshold)
                fitparams_single['filename'] = rawfile.name   #Add filename to dataframe
                fitparams_list.append(fitparams_single)       #Append dataframe to list
                
                if separation is None or force is None or FoR is None:   #Check for success
                    print(f"Skipping {title} due to invalid fit range.")
                    continue
                
                #--- Calculate dynamic plotranges ---#
                plotranges_temp = copy.deepcopy(plotranges)
                plotranges_temp = dynamic_plotranges(separation, force, FoR, plotranges)
                
                #--- Calculate position and size of cell ---#
                cell_rect = cal_cell(num, nrows, ncols)

                #--- Thinning for plotting ---#
                separation_thin, force_thin, FoR_thin = separation[::nth], force[::nth], FoR[::nth]
                
                #--- Plot in cell ---#
                ax_force, ax_ins_force = plot_cell(fig_force, cell_rect, scaling_factor, plotranges_temp, scale_inset, 'force', title)   #Force
                plot_data_in_cell(ax_force, ax_ins_force, separation_thin, force_thin, idx, fitranges_temp, scaling_factor)                                      #Force
                ax_FoR, ax_ins_FoR = plot_cell(fig_FoR, cell_rect, scaling_factor, plotranges_temp, scale_inset, 'FoR', title)           #FoR
                plot_data_in_cell(ax_FoR, ax_ins_FoR, separation_thin, FoR_thin, idx, fitranges_temp,scaling_factor)                                            #FoR

                #--- Save force and separation ---#
                counter = title.split('_')[-2]
                save_fvssep(counter, separation, force, FoR, FvsSep_path)

            #--- Merge fitparams together and save them to text file ---#
            fitparams = pd.concat(fitparams_list, ignore_index=True)
            fitparams.to_csv(FvsSep_path / 'SavedData.txt', sep='\t', index=False)

            #--- Display the plots ---#
            display(fig_force)
            plt.close(fig_force)
            display(fig_FoR)
            plt.close(fig_FoR)

    print(f'Finished with directory {main_path.name}.')