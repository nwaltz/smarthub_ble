"""
Utility functions for parsing SmartHub data packets with timestamps.
"""
import time
from typing import Dict, List
from utils.decode_packet import convert_from_raw


def parse_packet_data(left_message: bytearray, right_message: bytearray, 
                      start_time: float) -> Dict[str, List[float]]:
    """
    Parse raw data from both SmartHubs and return structured data with timestamps.
    
    :param left_message: 18 len bytearray of raw data from left smarthub
           right_message: 18 len bytearray from right smarthub
           start_time: time.time() when recording started
    :returns: dictionary with parsed data
    
    Each SmartHub packet contains 4 data points acquired at 68 Hz.
    This function generates timestamps for each data point.
    """
    time_curr = time.time() - start_time
    
    # Generate timestamps for the 4 data points (oldest to newest)
    time_vals = []
    for i in range(3, -1, -1):
        time_vals.append(time_curr - i * 1/68)

    # Decode raw data
    left_accel_data, left_gyro_data = convert_from_raw(left_message)
    right_accel_data, right_gyro_data = convert_from_raw(right_message)

    return {
        'accel_left': left_accel_data,
        'accel_right': right_accel_data,
        'gyro_left': left_gyro_data,
        'gyro_right': right_gyro_data,
        'time_from_start': time_vals
    }
