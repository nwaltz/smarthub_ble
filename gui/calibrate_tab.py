"""
New Calibrate Tab - Frontend UI for SmartHub calibration.

Clean separation: UI only, delegates data operations to backend modules.
"""
import tkinter as tk
from tkinter import font, ttk
from typing import Tuple
from pymongo import MongoClient

from backend.ble.calibration_manager import CalibrationManager

class NewCalibrate:
    """
    Frontend UI for SmartHub calibration.
    
    Pure UI layer - delegates all operations to backend modules.
    """
    
    def __init__(self, tab: tk.Frame, database: MongoClient, filepath: str, 
                 screen_size: Tuple[int, int]):
        """
        Initialize calibration tab.
        
        :param tab: Tkinter frame for this tab
        :param database: MongoDB client
        :param filepath: Default filepath for saving data
        :param screen_size: (width, height) of screen
        """
        self.tab = tab
        self.filepath = filepath
        self.screen_width, self.screen_height = screen_size
        
        # Initialize backend calibration manager
        self.calibration_manager = CalibrationManager(database)
        
        # UI state
        self.smarthub_id = None
        
        # Create UI
        self.create_widgets()
    
    def on_connection_status_changed(self, side: str, connected: bool):
        """
        Callback when connection status changes.
        
        :param side: 'left' or 'right'
        :param connected: True if connected, False if disconnected
        """
        if side == 'left':
            label = self.left_smarthub_connection
        else:
            label = self.right_smarthub_connection
        
        if connected:
            label['text'] = 'Connected'
            label['foreground'] = '#217346'
        else:
            label['text'] = 'Disconnected'
            label['foreground'] = '#a92222'
        
        # Enable start button only when both connected
        if (self.calibration_manager.left_connected and 
            self.calibration_manager.right_connected):
            self.start_recording_button['state'] = 'normal'
            self.calibration_title['text'] = 'Ready to Calibrate'
        else:
            self.start_recording_button['state'] = 'disabled'
            self.calibration_title['text'] = 'Connect SmartHubs to Start Calibration'
    
    def on_calibration_complete(self, results: dict):
        """
        Callback when calibration is complete.
        
        :param results: Dictionary with left_gain, right_gain, wheel_dist
        """
        print(f"✓ Calibration complete: {results}")
        self.show_calibration_results(results)
    
    def on_calibration_error(self, error: str):
        """
        Callback when calibration fails.
        
        :param error: Error message
        """
        print(f"✗ Calibration error: {error}")
        self._show_error_popup(error)
        self.start_recording_button['text'] = 'Start Calibration'
        self.start_recording_button['state'] = 'normal'
    
    def connect_smarthubs(self, smarthub_id: str):
        """
        Connect to SmartHubs.
        
        :param smarthub_id: SmartHub ID to connect to
        """
        if not smarthub_id:
            print("✗ No SmartHub ID provided")
            return
        
        self.smarthub_id = smarthub_id
        
        # Reset connection status
        self.on_connection_status_changed('left', False)
        self.on_connection_status_changed('right', False)
        
        # Start connection in backend
        self.calibration_manager.connect_to_smarthubs(
            smarthub_id=smarthub_id,
            on_connection_status=self.on_connection_status_changed,
            on_missing_smarthub=self._show_missing_smarthub_popup
        )
    
    def start_calibration(self):
        """Start or stop calibration."""
        if self.start_recording_button['text'] == 'Start Calibration':
            print('Starting calibration...')
            self.start_recording_button['text'] = 'End Calibration'
            
            # Start recording in backend
            self.calibration_manager.start_recording()
            
        elif self.start_recording_button['text'] == 'End Calibration':
            print('Ending calibration...')
            self.start_recording_button['text'] = 'Calibrating...'
            self.start_recording_button['state'] = 'disabled'
            
            # Stop recording and perform calibration
            self.calibration_manager.stop_recording_and_calibrate(
                on_complete=self.on_calibration_complete,
                on_error=self.on_calibration_error
            )
    
    def show_calibration_results(self, results: dict):
        """
        Display calibration results.
        
        :param results: Dictionary with left_gain, right_gain, wheel_dist
        """
        ttk.Separator(self.tab, orient='horizontal').grid(
            row=11, column=0, pady=10, columnspan=3, sticky='sew'
        )
        
        ttk.Label(
            self.tab,
            text=f"Left Gain: {results['left_gain']:.2f}",
            justify='center',
            font=font.Font(size=14)
        ).grid(row=13, column=2, pady=10, columnspan=2)
        
        ttk.Label(
            self.tab,
            text=f"Right Gain: {results['right_gain']:.2f}",
            justify='center',
            font=font.Font(size=14)
        ).grid(row=14, column=2, pady=10, columnspan=2)
        
        ttk.Label(
            self.tab,
            text=f"Wheel Distance: {results['wheel_dist']:.2f}",
            justify='center',
            font=font.Font(size=14)
        ).grid(row=15, column=2, pady=10, columnspan=2)
        
        ttk.Label(
            self.tab,
            text="Enter Calibration Name: ",
            justify='center',
            font=font.Font(size=14)
        ).grid(row=16, column=0, pady=10, columnspan=3)
        
        calibration_name = ttk.Entry(self.tab, width=15, font=font.Font(size=12))
        calibration_name.grid(row=17, column=0, pady=10, columnspan=3, sticky='nsew')
        
        save_calibration_button = ttk.Button(
            self.tab,
            text='Save Calibration',
            command=lambda: self.save_calibration(
                save_calibration_button,
                results,
                calibration_name.get()
            ),
            style='Custom.TButton'
        )
        save_calibration_button.grid(row=18, column=0, pady=10, columnspan=3, sticky='nsew')
        
        self.start_recording_button['text'] = 'Start Calibration'
        self.start_recording_button['state'] = 'normal'
    
    def save_calibration(self, button: ttk.Button, results: dict, calibration_name: str):
        """
        Save calibration to database.
        
        :param button: Save button to update state
        :param results: Calibration results
        :param calibration_name: Name for this calibration
        """
        if not calibration_name:
            print("✗ No calibration name provided")
            return
        
        success = self.calibration_manager.save_calibration(
            smarthub_id=self.smarthub_id,
            calibration_name=calibration_name,
            results=results
        )
        
        if success:
            button['state'] = 'disabled'
            button['text'] = 'Calibration Saved'
            print(f"✓ Calibration saved: {calibration_name}")
        else:
            print("✗ Failed to save calibration")
    
    def _show_missing_smarthub_popup(self, left: bool = False, right: bool = False):
        """
        Show popup for missing SmartHubs.
        
        :param left: True if left SmartHub is missing
        :param right: True if right SmartHub is missing
        """
        popup = tk.Toplevel()
        
        screen_width = self.tab.winfo_screenwidth()
        screen_height = self.tab.winfo_screenheight()
        popup.geometry(f"+{int(screen_width/2-250)}+{int(screen_height/2-250)}")
        
        if left:
            ttk.Label(
                popup,
                text="Left SmartHub not found",
                font=font.Font(size=14)
            ).grid(row=0, column=0, pady=10, padx=50, columnspan=3)
        
        if right:
            ttk.Label(
                popup,
                text="Right SmartHub not found",
                font=font.Font(size=14)
            ).grid(row=1, column=0, pady=10, padx=50, columnspan=3)
        
        ttk.Button(
            popup,
            text="Close",
            command=popup.destroy
        ).grid(row=2, column=0, pady=10, columnspan=3)
    
    def _show_error_popup(self, error: str):
        """
        Show error popup.
        
        :param error: Error message
        """
        popup = tk.Toplevel()
        
        screen_width = self.tab.winfo_screenwidth()
        screen_height = self.tab.winfo_screenheight()
        popup.geometry(f"+{int(screen_width/2-250)}+{int(screen_height/2-250)}")
        
        ttk.Label(
            popup,
            text=f"Error: {error}",
            font=font.Font(size=14)
        ).grid(row=0, column=0, pady=10, padx=50, columnspan=3)
        
        ttk.Button(
            popup,
            text="Close",
            command=popup.destroy
        ).grid(row=1, column=0, pady=10, columnspan=3)
    
    def create_widgets(self):
        """Create UI widgets."""
        style = ttk.Style()
        
        # SmartHub ID input
        ttk.Label(
            self.tab,
            text="Input SmartHub ID: ",
            justify='center',
            font=font.Font(size=14)
        ).grid(row=0, column=0, pady=10, columnspan=3)
        
        smarthub_id = ttk.Entry(self.tab, width=10, font=font.Font(size=12))
        smarthub_id.grid(row=1, column=0, pady=10, columnspan=2, sticky='nsew')
        
        ttk.Button(
            self.tab,
            text='Connect',
            command=lambda: self.connect_smarthubs(smarthub_id.get())
        ).grid(row=1, column=2, pady=10, sticky='nsew')
        
        smarthub_id.bind(
            '<Return>',
            lambda event: self.connect_smarthubs(smarthub_id.get())
        )
        
        # Connection status labels
        ttk.Label(
            self.tab,
            text="Left SmartHub: ",
            justify='center',
            font=font.Font(size=14)
        ).grid(row=2, column=0, pady=10, columnspan=2)
        
        ttk.Label(
            self.tab,
            text="Right SmartHub: ",
            justify='center',
            font=font.Font(size=14)
        ).grid(row=3, column=0, pady=10, columnspan=2)
        
        self.left_smarthub_connection = ttk.Label(
            self.tab,
            text="Disconnected",
            justify='center',
            font=font.Font(size=14),
            foreground='#a92222'
        )
        self.left_smarthub_connection.grid(row=2, column=2, pady=10, columnspan=1)
        
        self.right_smarthub_connection = ttk.Label(
            self.tab,
            text="Disconnected",
            justify='center',
            font=font.Font(size=14),
            foreground='#a92222'
        )
        self.right_smarthub_connection.grid(row=3, column=2, pady=10, columnspan=1)
        
        ttk.Separator(self.tab, orient='horizontal').grid(
            row=4, column=0, pady=10, columnspan=3, sticky='sew'
        )
        
        # Start calibration button
        style.configure(
            'Custom.TButton',
            font=('Helvetica', 14),
            background='#217346',
            foreground='whitesmoke'
        )
        style.map(
            'Custom.TButton',
            background=[('disabled', '#a9a9a9'), ('!disabled', '#217346')],
            foreground=[('disabled', 'gray'), ('!disabled', 'whitesmoke')]
        )
        
        self.start_recording_button = ttk.Button(
            self.tab,
            text='Start Calibration',
            command=lambda: self.start_calibration(),
            state='disabled',
            style='Custom.TButton'
        )
        self.start_recording_button.grid(row=9, column=0, pady=10, columnspan=3, sticky='nsew')
        
        # Column configuration
        self.tab.columnconfigure(0, minsize=50)
        self.tab.columnconfigure(1, minsize=100)
        self.tab.columnconfigure(2, minsize=100)
        
        # Create canvas for graphs
        self.create_graphs()
        
        # Title
        self.calibration_title = ttk.Label(
            self.tab,
            text="Connect SmartHubs to Start Calibration",
            justify='center',
            font=font.Font(size=14)
        )
        self.calibration_title.grid(row=0, column=4, pady=10, columnspan=100, rowspan=2)
    
    def create_graphs(self):
        """Create canvas for graphs."""
        self.image_width = self.tab.winfo_screenwidth() - 400
        self.image_height = self.tab.winfo_screenheight() - 200
        
        print(f'Canvas size: {self.image_width} x {self.image_height}')
        
        self.canvas = tk.Canvas(
            master=self.tab,
            width=self.image_width,
            height=self.image_height
        )
        
        self.tab.columnconfigure(3, minsize=100)
        
        self.canvas.grid(
            row=2, column=4, columnspan=100, rowspan=100,
            padx=0, pady=0, sticky='nsew'
        )
