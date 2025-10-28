"""
Utility functions for smoothing and filtering SmartHub sensor data.
"""
import numpy as np
from scipy.fftpack import fftfreq, irfft, rfft
from typing import List, Union


def lowpass_filter(data: Union[List[float], np.ndarray], 
                   time_data: Union[List[float], np.ndarray], 
                   cutoff_freq: float = 6.0) -> np.ndarray:
    """
    Apply FFT-based low-pass filter to sensor data.
    
    :param data: list or array of sensor values (gyro or accel)
           time_data: list or array of corresponding time values
           cutoff_freq: cutoff frequency in Hz (default 6 Hz)
    :returns: filtered data as numpy array
    
    This uses Fast Fourier Transform to convert to frequency domain,
    filters out high frequencies, then converts back to time domain.
    """
    if len(data) < 2:
        return np.array(data)
    
    # Calculate time step (assuming uniform sampling)
    dt = time_data[1] - time_data[0]
    
    # Transform to frequency domain
    frequencies = fftfreq(len(data), d=dt)
    fft_data = rfft(data)
    
    # Filter out frequencies above cutoff
    fft_filtered = fft_data.copy()
    fft_filtered[np.abs(frequencies) > cutoff_freq] = 0
    
    # Transform back to time domain
    filtered_data = irfft(fft_filtered)
    
    return filtered_data


def moving_average(data: Union[List[float], np.ndarray], 
                   window_size: int = 5) -> np.ndarray:
    """
    Apply simple moving average smoothing.
    
    :param data: list or array of values to smooth
           window_size: number of points to average (must be odd)
    :returns: smoothed data as numpy array
    """
    if window_size % 2 == 0:
        window_size += 1  # Ensure window size is odd
    
    data_array = np.array(data)
    smoothed = np.convolve(data_array, np.ones(window_size)/window_size, mode='same')
    
    return smoothed


def savitzky_golay_filter(data: Union[List[float], np.ndarray],
                           window_size: int = 5,
                           poly_order: int = 2) -> np.ndarray:
    """
    Apply Savitzky-Golay filter for smoothing while preserving peaks.
    
    :param data: list or array of values to smooth
           window_size: size of the smoothing window (must be odd)
           poly_order: order of polynomial to fit
    :returns: smoothed data as numpy array
    
    This filter fits successive sub-sets of adjacent data points with a 
    low-degree polynomial by the method of linear least squares.
    """
    from scipy.signal import savgol_filter
    
    if window_size % 2 == 0:
        window_size += 1
    
    if window_size <= poly_order:
        poly_order = window_size - 1
    
    data_array = np.array(data)
    smoothed = savgol_filter(data_array, window_size, poly_order)
    
    return smoothed


def apply_gain(data: Union[List[float], np.ndarray], 
               gain: float) -> np.ndarray:
    """
    Apply gain calibration to sensor data.
    
    :param data: list or array of sensor values
           gain: gain multiplier from calibration
    :returns: data with gain applied as numpy array
    """
    return np.array(data) * gain
