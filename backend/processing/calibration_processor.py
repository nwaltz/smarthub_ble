"""
Calibration Processor - Handles signal processing and calibration calculations.
"""
import copy
import json
from typing import Dict
from scipy.optimize import fsolve
from scipy.fftpack import fftfreq, irfft, rfft
import numpy as np

from utils.calibration_functions import minimize_turnaround

class CalibrationProcessor:
    """
    Processes calibration data and calculates gains and wheel distance.
    """
    
    @staticmethod
    def perform_calibration(data: Dict) -> Dict:
        """
        Perform calibration calculation.
        
        :param data: Raw calibration data
        :return: Dictionary with left_gain, right_gain, wheel_dist
        """
        # Smooth the data
        smoothed_data = CalibrationProcessor._smooth_data(data)
        
        # Save raw data for debugging
        with open("data.json", "w") as json_file:
            json.dump(smoothed_data, json_file, indent=4)
        
        # Perform optimization
        left_gain, right_gain, wheel_dist = fsolve(
            minimize_turnaround,
            [20, 20, 20],
            args=smoothed_data
        )
        
        return {
            'left_gain': float(left_gain),
            'right_gain': float(right_gain),
            'wheel_dist': float(wheel_dist)
        }
    
    @staticmethod
    def _smooth_data(data: Dict) -> Dict:
        """
        Apply low-pass filter to gyroscope data.
        
        :param data: Raw data dictionary
        :return: Data with smoothed gyro values
        """
        # Deep copy to avoid modifying original
        smoothed_data = {
            'time_from_start': copy.deepcopy(data['time_from_start']),
            'gyro_left': copy.deepcopy(data['gyro_left']),
            'gyro_right': copy.deepcopy(data['gyro_right'])
        }
        
        # Find shortest array
        min_len = min(
            len(smoothed_data['gyro_left']),
            len(smoothed_data['gyro_right']),
            len(smoothed_data['time_from_start'])
        )
        
        # Truncate to same length
        smoothed_data['gyro_left'] = smoothed_data['gyro_left'][:min_len]
        smoothed_data['gyro_right'] = smoothed_data['gyro_right'][:min_len]
        smoothed_data['time_from_start'] = smoothed_data['time_from_start'][:min_len]
        
        # Apply low-pass filter (6 Hz cutoff)
        filter_freq = 6
        
        # Smooth right gyro
        W_right = fftfreq(
            len(smoothed_data['gyro_right']),
            d=smoothed_data['time_from_start'][1] - smoothed_data['time_from_start'][0]
        )
        f_gyro_right = rfft(smoothed_data['gyro_right'])
        f_right_filtered = f_gyro_right.copy()
        f_right_filtered[np.abs(W_right) > filter_freq] = 0
        gyro_right_smoothed = irfft(f_right_filtered)
        
        smoothed_data['gyro_right_smoothed'] = list(gyro_right_smoothed)
        
        # Smooth left gyro
        W_left = fftfreq(
            len(smoothed_data['gyro_left']),
            d=smoothed_data['time_from_start'][1] - smoothed_data['time_from_start'][0]
        )
        f_gyro_left = rfft(smoothed_data['gyro_left'])
        f_left_filtered = f_gyro_left.copy()
        f_left_filtered[np.abs(W_left) > filter_freq] = 0
        gyro_left_smoothed = irfft(f_left_filtered)
        
        smoothed_data['gyro_left_smoothed'] = list(gyro_left_smoothed)
        
        return smoothed_data
