"""
Data manager for SmartHub sensor data collection and storage.

Coordinates between BLE connection manager, data processing, and database storage.
"""
import asyncio
import time
from datetime import datetime
from typing import Optional, Callable, Tuple
from pymongo import MongoClient

from backend.ble.connection_manager import BLEConnectionManager
from utils.parse_packet import parse_packet_data
from base_ble.params import (left_gain, right_gain, WHEEL_DIAM_IN, DIST_WHEELS_IN)


class DataManager:
    """
    Central data manager for SmartHub system.
    
    Coordinates BLE connections, data collection, and storage.
    Manages calibration parameters and recording state.
    """
    
    def __init__(self, database: Optional[MongoClient] = None):
        """
        Initialize the data manager.
        
        :param database: MongoDB client for data storage (optional)
        """
        # Database connections
        self.test_collection = database.Smarthub.test_collection if database else None
        self.test_config = database.Smarthub.test_config if database else None
        
        # BLE connection manager
        self.ble_manager = BLEConnectionManager()
        self._setup_ble_callbacks()
        
        # Calibration parameters (defaults)
        self.diameter = WHEEL_DIAM_IN
        self.dist_wheels = DIST_WHEELS_IN
        self.left_gain = left_gain
        self.right_gain = right_gain
        self.smarthub_id = None
        
        # Recording state
        self.recording_started = False
        self.recording_stopped = True
        self.start_time = 0
        
        # Data buffers for synchronization
        self.data_left = None
        self.data_right = None
        
        # Collected data
        self.reset_data()
        
        # UI callbacks
        self.on_left_connected: Optional[Callable] = None
        self.on_right_connected: Optional[Callable] = None
        self.on_left_disconnected: Optional[Callable] = None
        self.on_right_disconnected: Optional[Callable] = None
        self.on_connection_complete: Optional[Callable] = None
        self.on_connection_error: Optional[Callable] = None
    
    def _setup_ble_callbacks(self):
        """Set up callbacks for BLE connection manager."""
        self.ble_manager.on_left_connected = lambda: self._on_ble_left_connected()
        self.ble_manager.on_right_connected = lambda: self._on_ble_right_connected()
        self.ble_manager.on_left_disconnected = lambda: self._on_ble_left_disconnected()
        self.ble_manager.on_right_disconnected = lambda: self._on_ble_right_disconnected()
        self.ble_manager.on_connection_error = lambda msg: self._on_ble_error(msg)
        self.ble_manager.on_data_received = lambda side, data: self._on_data_received(side, data)
    
    def _on_ble_left_connected(self):
        """BLE callback: left SmartHub connected."""
        if self.on_left_connected:
            self.on_left_connected()
    
    def _on_ble_right_connected(self):
        """BLE callback: right SmartHub connected."""
        if self.on_right_connected:
            self.on_right_connected()
        
        # Both connected
        if self.ble_manager.is_connected() and self.on_connection_complete:
            self.on_connection_complete()
    
    def _on_ble_left_disconnected(self):
        """BLE callback: left SmartHub disconnected."""
        if self.on_left_disconnected:
            self.on_left_disconnected()
    
    def _on_ble_right_disconnected(self):
        """BLE callback: right SmartHub disconnected."""
        if self.on_right_disconnected:
            self.on_right_disconnected()
    
    def _on_ble_error(self, error_msg: str):
        """BLE callback: connection error."""
        if self.on_connection_error:
            self.on_connection_error(error_msg)
    
    def _on_data_received(self, side: str, data: bytearray):
        """
        Handle incoming data from SmartHub sensors.
        
        Buffers data until we have both left and right, then parses together.
        
        :param side: 'left' or 'right'
               data: raw sensor data
        """
        if not self.recording_started or self.recording_stopped:
            return
        
        # Buffer data
        if side == 'left':
            self.data_left = data
        else:
            self.data_right = data
        
        # If we have both sides, parse and store
        if self.data_left is not None and self.data_right is not None:
            parsed = parse_packet_data(self.data_left, self.data_right, self.start_time)
            
            # Append to collected data
            self.data['accel_left'].extend(parsed['accel_left'])
            self.data['accel_right'].extend(parsed['accel_right'])
            self.data['gyro_left'].extend(parsed['gyro_left'])
            self.data['gyro_right'].extend(parsed['gyro_right'])
            self.data['time_from_start'].extend(parsed['time_from_start'])
            
            # Clear buffers
            self.data_left = None
            self.data_right = None
    
    def reset_data(self) -> None:
        """Reset collected data to empty."""
        self.data = {
            'accel_right': [],
            'accel_left': [],
            'gyro_right': [],
            'gyro_left': [],
            'time_from_start': [],
            'gyro_right_smoothed': [],
            'gyro_left_smoothed': [],
            'dist_m': [],
            'disp_m': [],
            'heading_deg': [],
            'velocity': [],
            'trajectory': [],
        }
    
    async def find_and_connect(self, smarthub_id: str) -> Tuple[bool, str]:
        """
        Find and connect to SmartHub devices.
        
        :param smarthub_id: ID of the SmartHub pair
        :returns: tuple of (success, error_message)
        """
        self.smarthub_id = smarthub_id
        
        # Find devices
        left_addr, right_addr = await self.ble_manager.find_smarthubs(smarthub_id)
        
        if left_addr is None or right_addr is None:
            missing = []
            if left_addr is None:
                missing.append("left")
            if right_addr is None:
                missing.append("right")
            return False, f"SmartHub(s) not found: {', '.join(missing)}"
        
        # Connect to devices
        success = await self.ble_manager.connect(left_addr, right_addr)
        
        if not success:
            return False, "Failed to establish connection"
        
        return True, ""
    
    async def manage_recording_loop(self):
        """
        Manage the recording loop.
        
        This should be called in an async context and will handle
        starting/stopping notifications based on recording state.
        """
        initial_loop = True
        
        while self.ble_manager.is_connected():
            # Wait for recording to start
            if not self.recording_started:
                self.recording_stopped = False
                initial_loop = True
                await asyncio.sleep(0.1)
                continue
            
            # Handle recording stop
            if self.recording_stopped:
                self.recording_started = False
                await self.ble_manager.stop_notifications()
                await asyncio.sleep(0.1)
                continue
            
            # Initialize recording
            if initial_loop:
                self.start_time = time.time()
                initial_loop = False
                self.reset_data()
                print("✓ Started recording")
            
            # Start notifications if not already started
            if not self.ble_manager.notifications_started:
                await self.ble_manager.start_notifications()
            
            await asyncio.sleep(1)
    
    def start_recording(self) -> None:
        """Start recording data."""
        print("Starting recording...")
        self.recording_started = True
        self.recording_stopped = False
    
    def stop_recording(self) -> None:
        """Stop recording data."""
        print("Stopping recording...")
        self.recording_stopped = True
        self.recording_started = False
    
    def get_calibrations(self) -> list:
        """
        Get list of available calibrations for current SmartHub.
        
        :returns: list of calibration names
        """
        if self.test_config is None or self.smarthub_id is None:
            return []
        
        all_ids = self.test_config.find({'smarthub_id': self.smarthub_id}, {'calibration_name': 1})
        return [item['calibration_name'] for item in all_ids]
    
    def update_calibration(self, calibration_name: str) -> dict:
        """
        Update calibration values based on calibration name.
        
        :param calibration_name: name of the calibration to load
        :returns: dictionary with calibration values
        """
        if self.test_config is None:
            print("Warning: No database connection. Cannot update calibration.")
            return {}
        
        calibration = self.test_config.find_one({
            'calibration_name': calibration_name,
            'smarthub_id': self.smarthub_id
        })
        
        if calibration:
            self.diameter = calibration.get('diameter', 1)
            self.dist_wheels = calibration['wheel_dist']
            self.left_gain = calibration['left_gain']
            self.right_gain = calibration['right_gain']
            
            return {
                'diameter': self.diameter,
                'wheel_dist': self.dist_wheels,
                'left_gain': self.left_gain,
                'right_gain': self.right_gain
            }
        return {}
    
    def save_data(self, operator_id: str, test_name: str = '', 
                  additional_notes: str = '') -> bool:
        """
        Save collected data to database.
        
        :param operator_id: ID of the operator conducting the test
               test_name: optional name for the test
               additional_notes: optional additional information
        :returns: True if save successful, False otherwise
        """
        if len(self.data['time_from_start']) < 1:
            print("No data recorded")
            return False
        
        if self.test_collection is None:
            print("Warning: No database connection. Cannot save data.")
            return False
        
        test_datetime = datetime.now()
        datetime_str = f"{test_datetime.month}/{test_datetime.day}/{test_datetime.year}_{test_datetime.hour}:{test_datetime.minute}:{test_datetime.second}"
        
        # Find shortest length of data
        min_len = min(len(v) for v in self.data.values() if isinstance(v, list) and v)
        
        post = {
            '_id': datetime_str,
            'elapsed_time_s': self.data['time_from_start'][:min_len],
            'gyro_right': self.data['gyro_right'][:min_len],
            'gyro_left': self.data['gyro_left'][:min_len],
            'gyro_right_smoothed': list(self.data.get('gyro_right_smoothed', [])[:min_len]),
            'gyro_left_smoothed': list(self.data.get('gyro_left_smoothed', [])[:min_len]),
            'accel_right': self.data['accel_right'][:min_len],
            'accel_left': self.data['accel_left'][:min_len],
            'distance_m': self.data.get('dist_m', [])[:min_len],
            'heading_deg': self.data.get('heading_deg', [])[:min_len],
            'displacement_m': self.data.get('disp_m', [])[:min_len],
            'velocity': self.data.get('velocity', [])[:min_len],
            'traj_x': [i[0] for i in self.data.get('trajectory', [])][:min_len] if self.data.get('trajectory') else [],
            'traj_y': [i[1] for i in self.data.get('trajectory', [])][:min_len] if self.data.get('trajectory') else [],
            'user_id': operator_id,
            'additional_notes': additional_notes
        }
        
        if test_name.strip():
            post['test_name'] = test_name.strip()
        
        try:
            self.test_collection.insert_one(post)
            print(f"✓ Data saved successfully: {datetime_str}")
            return True
        except Exception as e:
            print(f"✗ Error saving data: {e}")
            return False
