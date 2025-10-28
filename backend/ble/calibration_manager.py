"""
Calibration Manager - Handles BLE connection and data collection for calibration.
"""
import asyncio
import threading
import time
from typing import Callable, Optional, Dict
from pymongo import MongoClient
from bleak import BleakScanner, BleakClient
from bleak.exc import BleakError

from backend.processing.calibration_processor import CalibrationProcessor
from utils.decode_packet import convert_from_raw
from base_ble.params import DATE_NOW


class CalibrationManager:
    """
    Manages BLE connection and data collection for SmartHub calibration.
    
    Handles device discovery, connection, data streaming, and calibration execution.
    """
    
    def __init__(self, database: MongoClient):
        """
        Initialize calibration manager.
        
        :param database: MongoDB client
        """
        self.test_config = database.Smarthub.test_config if database else None
        
        # Connection state
        self.left_connected = False
        self.right_connected = False
        
        # Recording state
        self.recording_started = False
        self.recording_stopped = True
        self.notifications_started = False
        
        # Data buffers
        self.data = {
            'gyro_right': [],
            'gyro_left': [],
            'time_from_start': [],
            'gyro_right_smoothed': [],
            'gyro_left_smoothed': [],
        }
        
        # Data synchronization
        self.new_data_left = None
        self.new_data_right = None
        self.last_left_message = None
        self.last_right_message = None
        
        # Timing
        self.start_time = None
        self.last_time = None
        
        # Processor
        self.processor = CalibrationProcessor()
    
    def connect_to_smarthubs(self, smarthub_id: str,
                            on_connection_status: Callable[[str, bool], None],
                            on_missing_smarthub: Callable[[bool, bool], None]):
        """
        Connect to SmartHubs.
        
        :param smarthub_id: SmartHub ID to connect to
        :param on_connection_status: Callback for connection status changes
        :param on_missing_smarthub: Callback when SmartHub not found
        """
        self.smarthub_id = smarthub_id
        self.on_connection_status = on_connection_status
        self.on_missing_smarthub = on_missing_smarthub
        
        def ble_task():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self._find_and_connect())
            loop.close()
        
        ble_thread = threading.Thread(target=ble_task, daemon=True)
        ble_thread.start()
    
    async def _find_and_connect(self):
        """Find and connect to SmartHubs."""
        # Reset connection status
        self.left_connected = False
        self.right_connected = False
        self.on_connection_status('left', False)
        self.on_connection_status('right', False)
        
        # Scan for devices
        print(f"Scanning for SmartHub {self.smarthub_id}...")
        devices = await BleakScanner.discover(timeout=5.0, return_adv=True)
        
        left_address = None
        right_address = None
        
        for d, val in devices.items():
            device, adv = val
            if adv.local_name is None:
                continue
            
            if f'Left Smarthub: {self.smarthub_id}' == adv.local_name:
                print(f"✓ Left SmartHub found: {d}")
                left_address = d
            if f'Right Smarthub: {self.smarthub_id}' == adv.local_name:
                print(f"✓ Right SmartHub found: {d}")
                right_address = d
        
        # Check if both found
        if left_address is None or right_address is None:
            self.on_missing_smarthub(
                left=left_address is None,
                right=right_address is None
            )
            if left_address is not None:
                self.on_connection_status('left', True)
            if right_address is not None:
                self.on_connection_status('right', True)
            return
        
        # Connect to both devices
        try:
            await self._connect_to_devices(left_address, right_address)
        except BleakError as e:
            print(f"✗ BLE error: {e}")
        except Exception as e:
            print(f"✗ Connection error: {e}")
    
    async def _connect_to_devices(self, left_address: str, right_address: str):
        """
        Connect to both SmartHub devices.
        
        :param left_address: BLE address of left SmartHub
        :param right_address: BLE address of right SmartHub
        """
        try:
            async with BleakClient(left_address) as left_client:
                self.left_connected = True
                self.on_connection_status('left', True)
                
                async with BleakClient(right_address) as right_client:
                    self.right_connected = True
                    self.on_connection_status('right', True)
                    
                    # Run data collection loop
                    await self._data_collection_loop(left_client, right_client)
        
        except BleakError as e:
            print(f"✗ Device went out of range: {e}")
            self.left_connected = False
            self.right_connected = False
            self.on_connection_status('left', False)
            self.on_connection_status('right', False)
        
        except OSError as e:
            print(f"✗ OS error (devices disconnected): {e}")
            self.left_connected = False
            self.right_connected = False
            self.on_connection_status('left', False)
            self.on_connection_status('right', False)
        
        finally:
            self.left_connected = False
            self.right_connected = False
            self.on_connection_status('left', False)
            self.on_connection_status('right', False)
    
    async def _data_collection_loop(self, left_client: BleakClient, right_client: BleakClient):
        """
        Main data collection loop.
        
        :param left_client: BleakClient for left SmartHub
        :param right_client: BleakClient for right SmartHub
        """
        ch = "00002a56-0000-1000-8000-00805f9b34fb"
        self.notifications_started = False
        
        # Reset data buffers
        self.new_data_left = None
        self.new_data_right = None
        self.last_left_message = None
        self.last_right_message = None
        
        while True:
            # Wait for recording to start
            if not self.recording_started:
                self.recording_stopped = False
                await asyncio.sleep(0.1)
                continue
            
            # Check if recording stopped
            if self.recording_stopped:
                self.recording_started = False
                await left_client.stop_notify(ch)
                await right_client.stop_notify(ch)
                self.notifications_started = False
                break
            
            # Start notifications if not started
            if not self.notifications_started:
                self.start_time = time.time()
                self.last_time = None
                await self._start_notifications(left_client, right_client, ch)
            
            # Check connection status
            await asyncio.sleep(1)
            
            if time.time() - self.start_time > 2:
                if not left_client.is_connected:
                    print('✗ Left SmartHub disconnected')
                    self.on_connection_status('left', False)
                    await right_client.disconnect()
                    break
                if not right_client.is_connected:
                    print('✗ Right SmartHub disconnected')
                    self.on_connection_status('right', False)
                    await left_client.disconnect()
                    break
    
    async def _start_notifications(self, left_client: BleakClient, 
                                   right_client: BleakClient, ch: str):
        """
        Start BLE notifications.
        
        :param left_client: BleakClient for left SmartHub
        :param right_client: BleakClient for right SmartHub
        :param ch: Characteristic UUID
        """
        self.notifications_started = True
        
        await left_client.start_notify(
            ch,
            lambda ch, data: self._update_data(ch, data, 'left')
        )
        await right_client.start_notify(
            ch,
            lambda ch, data: self._update_data(ch, data, 'right')
        )
    
    def _update_data(self, _, data: bytearray, side: str):
        """
        Update data from SmartHub.
        
        :param _: Unused (from callback)
        :param data: Raw data packet
        :param side: 'left' or 'right'
        """
        if side == 'left':
            if self.last_left_message != data:
                self.last_left_message = data
                self.new_data_left = data
                if self.new_data_right is not None:
                    self._parse_data(self.new_data_left, self.new_data_right)
                    self.new_data_left = None
                    self.new_data_right = None
        
        elif side == 'right':
            if self.last_right_message != data:
                self.last_right_message = data
                self.new_data_right = data
                if self.new_data_left is not None:
                    self._parse_data(self.new_data_left, self.new_data_right)
                    self.new_data_left = None
                    self.new_data_right = None
    
    def _parse_data(self, left_message: bytearray, right_message: bytearray):
        """
        Parse data from both SmartHubs.
        
        :param left_message: Left SmartHub data
        :param right_message: Right SmartHub data
        """
        time_curr = time.time() - self.start_time
        
        if self.last_time is None:
            self.last_time = time_curr
            return
        
        # Generate timestamps for 4 data points
        time_vals = []
        for i in range(1, 5):
            time_vals.append(i * (time_curr - self.last_time) / 4 + self.last_time)
        
        self.last_time = time_curr
        
        # Decode packets
        left_accel_data, left_gyro_data = convert_from_raw(left_message)
        right_accel_data, right_gyro_data = convert_from_raw(right_message)
        
        # Store data
        self.data['gyro_left'].extend(left_gyro_data)
        self.data['gyro_right'].extend(right_gyro_data)
        self.data['time_from_start'].extend(time_vals)
    
    def start_recording(self):
        """Start recording data."""
        self.recording_started = True
        self.recording_stopped = False
        
        # Clear data
        self.data = {
            'gyro_right': [],
            'gyro_left': [],
            'time_from_start': [],
            'gyro_right_smoothed': [],
            'gyro_left_smoothed': [],
        }
        
        print("✓ Recording started")
    
    def stop_recording_and_calibrate(self, on_complete: Callable[[dict], None],
                                    on_error: Callable[[str], None]):
        """
        Stop recording and perform calibration.
        
        :param on_complete: Callback with calibration results
        :param on_error: Callback with error message
        """
        self.recording_stopped = True
        print("✓ Recording stopped")
        
        # Run calibration in separate thread
        def calibrate_task():
            try:
                results = self.processor.perform_calibration(self.data)
                on_complete(results)
            except Exception as e:
                on_error(str(e))
        
        calibrate_thread = threading.Thread(target=calibrate_task, daemon=True)
        calibrate_thread.start()
    
    def save_calibration(self, smarthub_id: str, calibration_name: str,
                        results: dict) -> bool:
        """
        Save calibration to database.
        
        :param smarthub_id: SmartHub ID
        :param calibration_name: Name for calibration
        :param results: Calibration results
        :return: True if successful
        """
        if not self.test_config:
            print("✗ No database connection")
            return False
        
        try:
            post = {
                'smarthub_id': smarthub_id,
                'calibration_name': calibration_name,
                'wheel_dist': results['wheel_dist'],
                'left_gain': results['left_gain'],
                'right_gain': results['right_gain'],
                'date': DATE_NOW,
                'raw_data': self.data
            }
            
            inserted_id = self.test_config.insert_one(post).inserted_id
            print(f"✓ Calibration saved with ID: {inserted_id}")
            return True
        
        except Exception as e:
            print(f"✗ Failed to save calibration: {e}")
            return False
