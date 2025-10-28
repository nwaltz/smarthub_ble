import copy
import numpy as np
from scipy.fftpack import fftfreq, irfft, rfft
from typing import Dict, List

from utils.calc import (
    get_displacement_m, get_distance_m, get_velocity_m_s, 
    get_heading_deg, get_top_traj
)


class DataProcessor:
    """
    Handles signal processing and calculations for SmartHub data.
    
    Responsibilities:
    - FFT filtering for gyroscope data
    - Calculate distance, displacement, heading, velocity, trajectory
    - Data validation
    """

    @staticmethod
    def validate_data_lengths(data: Dict) -> bool:
        """
        Check if all data arrays have matching lengths.
        
        :param data: dictionary containing time_from_start, gyro_left, gyro_right
        :returns True if all lengths match, False otherwise
        """
        if len(data['time_from_start']) != len(data['gyro_left']):
            print('Data length mismatch: time vs gyro_left')
            return False
        if len(data['time_from_start']) != len(data['gyro_right']):
            print('Data length mismatch: time vs gyro_right')
            return False
        if len(data['gyro_left']) != len(data['gyro_right']):
            print('Data length mismatch: gyro_left vs gyro_right')
            return False
        return True

    @staticmethod
    def apply_lowpass_filter(gyro_data: List[float], time_data: List[float], cutoff_freq: float = 6.0) -> np.ndarray:
        """
        Apply FFT-based low-pass filter to gyroscope data.
        
        :param gyro_data: list of gyroscope values
               time_data: list of time values
               cutoff_freq: cutoff frequency in Hz (default 6 Hz)
        :returns filtered gyroscope data as numpy array
        """
        # Calculate frequency domain
        W = fftfreq(len(gyro_data), d=time_data[1] - time_data[0])
        f_gyro = rfft(gyro_data)
        
        # Filter out signal above cutoff frequency
        f_filtered = f_gyro.copy()
        f_filtered[np.abs(W) > cutoff_freq] = 0
        
        # Convert back to time domain
        gyro_smoothed = irfft(f_filtered)
        
        return gyro_smoothed

    @staticmethod
    def process_data(raw_data: Dict, left_gain: float, right_gain: float, 
                     diameter: float, dist_wheels: float) -> Dict:
        """
        Process raw sensor data to calculate all derived values.
        
        :param raw_data: dictionary with time_from_start, gyro_left, gyro_right
               left_gain: gain calibration for left wheel
               right_gain: gain calibration for right wheel
               diameter: wheel diameter in inches
               dist_wheels: distance between wheels in inches
        :returns dictionary with all processed data
        """
        # Make a safe copy to avoid race conditions
        data = {
            'time_from_start': copy.deepcopy(raw_data['time_from_start']),
            'gyro_left': copy.deepcopy(raw_data['gyro_left']),
            'gyro_right': copy.deepcopy(raw_data['gyro_right'])
        }
        
        # Validate data lengths
        if not DataProcessor.validate_data_lengths(data):
            return {}
        
        if len(data['time_from_start']) < 2:
            return {}
        
        try:
            # Apply low-pass filtering
            gyro_left_smoothed = DataProcessor.apply_lowpass_filter(
                data['gyro_left'], 
                data['time_from_start']
            )
            gyro_right_smoothed = DataProcessor.apply_lowpass_filter(
                data['gyro_right'], 
                data['time_from_start']
            )
            
            # Apply gain calibration
            gyro_left_smoothed = gyro_left_smoothed * left_gain
            gyro_right_smoothed = gyro_right_smoothed * right_gain
            
            # Calculate all derived values
            dist_m = get_distance_m(
                data['time_from_start'], 
                gyro_left_smoothed,
                gyro_right_smoothed, 
                diameter=diameter, 
                dist_wheels=dist_wheels
            )
            
            disp_m = get_displacement_m(
                data['time_from_start'], 
                gyro_left_smoothed,
                gyro_right_smoothed, 
                diameter=diameter, 
                dist_wheels=dist_wheels
            )
            
            heading_deg = get_heading_deg(
                data['time_from_start'], 
                gyro_left_smoothed,
                gyro_right_smoothed, 
                diameter=diameter, 
                dist_wheels=dist_wheels
            )
            
            velocity = get_velocity_m_s(
                data['time_from_start'], 
                gyro_left_smoothed,
                gyro_right_smoothed, 
                diameter=diameter, 
                dist_wheels=dist_wheels
            )
            
            trajectory = get_top_traj(
                disp_m, 
                velocity, 
                heading_deg,
                data['time_from_start'], 
                diameter=diameter, 
                dist_wheels=dist_wheels
            )
            
            return {
                'time_from_start': data['time_from_start'],
                'gyro_left_smoothed': gyro_left_smoothed,
                'gyro_right_smoothed': gyro_right_smoothed,
                'dist_m': dist_m,
                'disp_m': disp_m,
                'heading_deg': heading_deg,
                'velocity': velocity,
                'trajectory': trajectory
            }
            
        except ValueError as e:
            print(f'Value error in processing: {e}')
            return {}
