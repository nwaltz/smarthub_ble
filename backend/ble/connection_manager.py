"""
BLE connection manager for SmartHub devices.

Handles discovering, connecting to, and managing communication with
left and right SmartHub sensors via Bluetooth Low Energy.
"""
import asyncio
from typing import Tuple, Callable, Optional
from bleak import BleakScanner, BleakClient
from bleak.exc import BleakError

# SmartHub BLE characteristic UUID
SMARTHUB_CHAR_UUID = "00002a56-0000-1000-8000-00805f9b34fb"


class BLEConnectionManager:
    """
    Manages BLE connections to SmartHub devices.
    
    Handles device discovery, connection establishment, notification setup,
    and connection monitoring for both left and right SmartHub sensors.
    """
    
    def __init__(self):
        """Initialize the BLE connection manager."""
        self.left_client: Optional[BleakClient] = None
        self.right_client: Optional[BleakClient] = None
        self.notifications_started = False
        
        # Callbacks
        self.on_left_connected: Optional[Callable] = None
        self.on_right_connected: Optional[Callable] = None
        self.on_left_disconnected: Optional[Callable] = None
        self.on_right_disconnected: Optional[Callable] = None
        self.on_connection_error: Optional[Callable] = None
        self.on_data_received: Optional[Callable] = None  # callback(side, data)
    
    async def find_smarthubs(self, smarthub_id: str, 
                            timeout: float = 5.0) -> Tuple[Optional[str], Optional[str]]:
        """
        Scan for SmartHub devices with the given ID.
        
        :param smarthub_id: ID of the SmartHub pair to find
               timeout: scan timeout in seconds
        :returns: tuple of (left_address, right_address) or (None, None) if not found
        """
        devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
        
        left_address = None
        right_address = None
        
        for address, (device, adv) in devices.items():
            if adv.local_name is None:
                continue
            
            print(f"Found device: {address} - {adv.local_name}")
            
            if isinstance(adv.local_name, str):
                if f'Left Smarthub: {smarthub_id}' == adv.local_name:
                    print(f"✓ Left SmartHub identified: {address}")
                    left_address = address
                elif f'Right Smarthub: {smarthub_id}' == adv.local_name:
                    print(f"✓ Right SmartHub identified: {address}")
                    right_address = address
        
        return left_address, right_address
    
    async def connect(self, left_address: str, right_address: str) -> bool:
        """
        Connect to both SmartHub devices.
        
        :param left_address: BLE address of left SmartHub
               right_address: BLE address of right SmartHub
        :returns: True if both connections successful, False otherwise
        """
        try:
            # Connect to left SmartHub
            self.left_client = BleakClient(left_address)
            await self.left_client.connect()
            
            if self.on_left_connected:
                self.on_left_connected()
            
            # Connect to right SmartHub
            self.right_client = BleakClient(right_address)
            await self.right_client.connect()
            
            if self.on_right_connected:
                self.on_right_connected()
            
            print("✓ Both SmartHubs connected successfully")
            return True
            
        except BleakError as e:
            print(f"✗ BLE connection error: {e}")
            if self.on_connection_error:
                self.on_connection_error(f"BleakError: {e}")
            return False
        except OSError as e:
            print(f"✗ OS error during connection: {e}")
            if self.on_connection_error:
                self.on_connection_error(f"OSError: {e}")
            return False
    
    async def start_notifications(self) -> bool:
        """
        Start receiving data notifications from both SmartHubs.
        
        :returns: True if notifications started successfully
        """
        if not self.left_client or not self.right_client:
            print("✗ Cannot start notifications: clients not connected")
            return False
        
        if not self.left_client.is_connected or not self.right_client.is_connected:
            print("✗ Cannot start notifications: clients disconnected")
            return False
        
        try:
            # Set up notification handlers
            await self.left_client.start_notify(
                SMARTHUB_CHAR_UUID,
                lambda _, data: self._handle_data(data, 'left')
            )
            
            await self.right_client.start_notify(
                SMARTHUB_CHAR_UUID,
                lambda _, data: self._handle_data(data, 'right')
            )
            
            self.notifications_started = True
            print("✓ Notifications started successfully")
            return True
            
        except Exception as e:
            print(f"✗ Error starting notifications: {e}")
            return False
    
    async def stop_notifications(self) -> None:
        """Stop receiving data notifications from both SmartHubs."""
        if self.left_client and self.left_client.is_connected:
            try:
                await self.left_client.stop_notify(SMARTHUB_CHAR_UUID)
            except Exception as e:
                print(f"Error stopping left notifications: {e}")
        
        if self.right_client and self.right_client.is_connected:
            try:
                await self.right_client.stop_notify(SMARTHUB_CHAR_UUID)
            except Exception as e:
                print(f"Error stopping right notifications: {e}")
        
        self.notifications_started = False
        print("✓ Notifications stopped")
    
    async def disconnect(self) -> None:
        """Disconnect from both SmartHub devices."""
        if self.notifications_started:
            await self.stop_notifications()
        
        if self.left_client and self.left_client.is_connected:
            await self.left_client.disconnect()
            if self.on_left_disconnected:
                self.on_left_disconnected()
        
        if self.right_client and self.right_client.is_connected:
            await self.right_client.disconnect()
            if self.on_right_disconnected:
                self.on_right_disconnected()
        
        print("✓ Disconnected from SmartHubs")
    
    def is_connected(self) -> bool:
        """Check if both SmartHubs are connected."""
        if not self.left_client or not self.right_client:
            return False
        return self.left_client.is_connected and self.right_client.is_connected
    
    def _handle_data(self, data: bytearray, side: str) -> None:
        """
        Internal handler for incoming data.
        
        :param data: raw data from SmartHub
               side: 'left' or 'right'
        """
        if self.on_data_received:
            self.on_data_received(side, data)
