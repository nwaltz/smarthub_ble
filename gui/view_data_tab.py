"""
View Data Tab - Frontend UI for viewing and analyzing recorded SmartHub data.

Clean separation: UI only, delegates data operations to backend modules.
"""
import tkinter as tk
from tkinter import font, Label, filedialog, ttk
import time
import bisect
import math
from typing import Tuple, Optional, Dict, Any

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MultipleLocator
from pymongo import MongoClient

from gui.tk_slider_widget import Slider
from backend.data.database_manager import DatabaseManager
from backend.processing.metrics_calculator import MetricsCalculator
from utils.csv_handler import CSVHandler


class ViewData:
    """
    Frontend UI for viewing and analyzing SmartHub test data.
    
    Pure UI layer - delegates all data operations to backend modules.
    """
    
    def __init__(self, tab: tk.Frame, record_data_tab, database: MongoClient, 
                 filepath: str, screen_size: Tuple[int, int]):
        """
        Initialize the view data tab.
        
        :param tab: Tkinter frame for this tab
        :param record_data_tab: Reference to RecordData tab for setting background
        :param database: MongoDB client
        :param filepath: Default filepath for saving exports
        :param screen_size: (width, height) of screen
        """
        self.tab = tab
        self.record_data_tab = record_data_tab
        self.filepath = filepath
        self.screen_width, self.screen_height = screen_size
        
        # Initialize backend database manager
        self.db_manager = DatabaseManager(database)
        
        # Graph state
        self.last_scale_update = time.time()
        self.overlay = tk.BooleanVar(value=False)
        self.prev_data = []
        self.dpi = 100
        
        # Initialize UI
        self.initialize_tab(auto=False)
    
    def find_test_runs(self, user_id: str, auto: bool = False):
        """
        Find and display test runs for a given user ID.
        
        :param user_id: User ID to search for
        :param auto: If True, automatically selects most recent test run
        """
        # Get test runs from database
        test_runs = self.db_manager.get_test_runs_by_user(user_id)
        
        if not test_runs:
            print(f"No test runs found for user {user_id}")
            return
        
        self.valid_ids = [run['_id'] for run in test_runs]
        self.display_names = [
            run.get('test_name', run['_id']) for run in test_runs
        ]
        
        # Create dropdown menu
        self.select_test_run = ttk.Combobox(
            self.tab, 
            values=self.display_names, 
            width=15, 
            font=font.Font(size=14)
        )
        self.select_test_run.grid(row=2, column=0, pady=10, columnspan=2, sticky='nsew')
        self.select_test_run.bind("<<ComboboxSelected>>", self.show_data)
        
        self.tab.columnconfigure(2, minsize=150)
        
        # Create overlay checkbox
        self.overlay_check = tk.Checkbutton(
            self.tab, 
            text='Overlay', 
            variable=self.overlay, 
            selectcolor='black'
        )
        self.overlay_check.grid(row=2, column=2, pady=10, columnspan=2, sticky='nsew')
        
        # Auto-select most recent if requested
        if auto and self.display_names:
            self.select_test_run.set(self.display_names[-1])
            self.show_data(auto)
    
    def zoom(self, direction: str):
        """
        Zoom in or out on graphs.
        
        :param direction: '+' to zoom in, '-' to zoom out
        """
        if direction == '+' and self.dpi < 150:
            self.dpi += 10
            self.show_data(None, dpi=self.dpi)
        elif direction == '-' and self.dpi > 50:
            self.dpi -= 10
            self.show_data(None, dpi=self.dpi)
    
    def download_metrics(self, data: Dict):
        """
        Export metrics data to CSV.
        
        :param data: Test run data to export
        """
        # Ask for save location
        filename = filedialog.asksaveasfilename(
            title='Save Metrics',
            filetypes=[('CSV files', '*.csv')]
        )
        
        if not filename:
            return
        
        if not filename.endswith('.csv'):
            filename += '.csv'
        
        # Use backend to calculate and export metrics
        success = MetricsCalculator.export_metrics_to_csv(data, filename)
        
        if success:
            print(f"✓ Metrics exported to {filename}")
        else:
            print(f"✗ Failed to export metrics")
    
    def download_raw_data(self, data: Dict):
        """
        Export raw data to CSV.
        
        :param data: Test run data to export
        """
        filename = filedialog.asksaveasfilename(
            title='Save Raw Data',
            filetypes=[('CSV files', '*.csv')]
        )
        
        if not filename:
            return
        
        if not filename.endswith('.csv'):
            filename += '.csv'
        
        # Use utility to export
        success = CSVHandler.export_raw_data(data, filename)
        
        if success:
            print(f"✓ Raw data exported to {filename}")
        else:
            print(f"✗ Failed to export raw data")
    
    def delete_test(self, data: Dict):
        """
        Delete a test run.
        
        :param data: Test run data to delete
        """
        # Delete from database
        success = self.db_manager.delete_test_run(data['_id'])
        
        if not success:
            print(f"✗ Failed to delete test run")
            return
        
        print(f"✓ Test run deleted: {data['_id']}")
        
        # Clear UI and reset
        for widget in self.tab.winfo_children():
            widget.destroy()
        
        # Reset state
        self.last_scale_update = time.time()
        self.overlay = tk.BooleanVar(value=False)
        self.prev_data = []
        
        # Reinitialize
        self.initialize_tab(auto=False)
    
    @staticmethod
    def set_subplot_labels(axs):
        """
        Set standard labels for subplots.
        
        :param axs: List of matplotlib axes
        """
        axs[0].set_xlabel('Time (sec)').set_color('white')
        axs[0].set_ylabel('Displacement (m)').set_color('white')
        axs[0].set_title('Displacement vs Time').set_color('white')
        
        axs[1].set_xlabel('X Trajectory (m)').set_color('white')
        axs[1].set_ylabel('Y Trajectory (m)').set_color('white')
        axs[1].set_title('Trajectory').set_color('white')
        axs[1].set_aspect('equal', adjustable='datalim')
        
        axs[2].set_xlabel('Time (sec)').set_color('white')
        axs[2].set_ylabel('Heading (deg)').set_color('white')
        axs[2].set_title('Heading vs Time').set_color('white')
        
        axs[3].set_xlabel('Time (sec)').set_color('white')
        axs[3].set_ylabel('Velocity (m/s)').set_color('white')
        axs[3].set_title('Velocity vs Time').set_color('white')
    
    def populate_metadata(self, data: Dict):
        """
        Create metadata input fields and action buttons.
        
        :param data: Test run data
        """
        def on_entry_change(var, key):
            """Enable save button when entry changes."""
            save_metadata_button.config(text='Save Metadata', state='enabled')
        
        def save_metadata():
            """Save metadata to database."""
            metadata_updates = {
                'test_name': test_name_entry.get(),
                'clinician_id': clinician_id_entry.get(),
                'location_id': location_id_entry.get(),
                'additional_notes': additional_notes_entry.get(1.0, 'end')
            }
            
            success = self.db_manager.update_test_metadata(data['_id'], metadata_updates)
            
            if success:
                save_metadata_button.config(text='Saved Metadata', state='disabled')
                print(f"✓ Metadata saved for {data['_id']}")
            else:
                print(f"✗ Failed to save metadata")
        
        # Separators and labels
        ttk.Separator(self.tab, orient='horizontal').grid(
            row=10, column=0, columnspan=3, sticky='new'
        )
        
        # Test name
        test_name_var = tk.StringVar()
        Label(self.tab, text='Test Name: ', font=font.Font(size=14)).grid(
            row=14, column=0, sticky='nsw'
        )
        test_name_entry = ttk.Entry(
            self.tab, textvariable=test_name_var, width=15, font=font.Font(size=12)
        )
        test_name_var.set(data.get('test_name', data.get('_id', '')))
        test_name_entry.grid(row=14, column=1, columnspan=2, sticky='nsew')
        test_name_var.trace_add(
            'write', 
            lambda *args: on_entry_change(test_name_var, 'test_name')
        )
        
        # Clinician ID
        clinician_id_var = tk.StringVar()
        Label(self.tab, text='Clinician ID: ', font=font.Font(size=14)).grid(
            row=18, column=0, sticky='nsw'
        )
        clinician_id_entry = ttk.Entry(
            self.tab, textvariable=clinician_id_var, width=15, font=font.Font(size=12)
        )
        clinician_id_var.set(data.get('clinician_id', ''))
        clinician_id_entry.grid(row=18, column=1, columnspan=2, sticky='nsew')
        clinician_id_var.trace_add(
            'write',
            lambda *args: on_entry_change(clinician_id_var, 'clinician_id')
        )
        
        # Location ID
        location_id_var = tk.StringVar()
        Label(self.tab, text='Location ID: ', font=font.Font(size=14)).grid(
            row=22, column=0, sticky='nsw'
        )
        location_id_entry = ttk.Entry(
            self.tab, textvariable=location_id_var, width=15, font=font.Font(size=12)
        )
        location_id_var.set(data.get('location_id', ''))
        location_id_entry.grid(row=22, column=1, columnspan=2, sticky='nsew')
        location_id_var.trace_add(
            'write',
            lambda *args: on_entry_change(location_id_var, 'location_id')
        )
        
        ttk.Separator(self.tab, orient='horizontal').grid(
            row=26, column=0, columnspan=3, sticky='new'
        )
        
        # Additional notes
        Label(self.tab, text='Additional Information: ', font=font.Font(size=14)).grid(
            row=30, column=0, columnspan=3, sticky='nsew'
        )
        additional_notes_entry = tk.Text(
            self.tab, width=30, height=10, font=font.Font(size=12),
            bg='whitesmoke', fg='black', insertbackground='black'
        )
        additional_notes_entry.insert(1.0, data.get('additional_notes', ''))
        additional_notes_entry.grid(row=34, column=0, columnspan=3, rowspan=30, sticky='nsew')
        additional_notes_entry.bind(
            '<KeyRelease>',
            lambda event: on_entry_change(additional_notes_entry, 'additional_notes')
        )
        
        ttk.Separator(self.tab, orient='horizontal').grid(
            row=68, column=0, columnspan=3, sticky='new'
        )
        
        # Save button
        save_metadata_button = ttk.Button(
            self.tab, text='Save Metadata', command=save_metadata
        )
        save_metadata_button.grid(row=72, column=0, columnspan=3, sticky='nsew')
        
        # Bind Enter key to save
        for entry in [test_name_entry, clinician_id_entry, location_id_entry, additional_notes_entry]:
            entry.bind('<Return>', lambda event: save_metadata())
        
        # Download buttons
        ttk.Button(
            self.tab, text='Download Metrics',
            command=lambda: self.download_metrics(data)
        ).grid(row=76, column=0, columnspan=3, sticky='nsew')
        
        ttk.Button(
            self.tab, text='Download Raw Data',
            command=lambda: self.download_raw_data(data)
        ).grid(row=80, column=0, columnspan=3, sticky='nsew')
        
        ttk.Separator(self.tab, orient='horizontal').grid(
            row=84, column=0, columnspan=3, sticky='new'
        )
        
        # Set background button
        ttk.Button(
            self.tab, text='Set Record Background',
            command=lambda: self.set_record_background(data)
        ).grid(row=88, column=0, columnspan=3, sticky='nsew')
        
        ttk.Separator(self.tab, orient='horizontal').grid(
            row=92, column=0, columnspan=3, sticky='new'
        )
        
        # Delete button (requires Ctrl+Click)
        delete_test_button = ttk.Button(
            self.tab, text='Delete Test Run (Ctrl + Click)'
        )
        delete_test_button.grid(row=96, column=0, columnspan=3, sticky='nsew')
        delete_test_button.bind(
            "<Control-Button-1>",
            lambda event: self.delete_test(data)
        )
    
    def set_record_background(self, data: Dict):
        """
        Set background on record tab.
        
        :param data: Data to set as background
        """
        self.record_data_tab.set_background(data)
        print(f"✓ Background set on record tab")
    
    def show_data(self, event=None, dpi: int = 100, gridlines: bool = False, 
                  data: Optional[Dict] = None):
        """
        Display data on graphs.
        
        :param event: Triggering event (unused)
        :param dpi: Dots per inch for graphs
        :param gridlines: Whether to show gridlines
        :param data: Data to plot (if None, gets from selected test run)
        """
        self.dpi = dpi
        
        # Get data if not provided
        if data is None:
            test_id = self.valid_ids[self.display_names.index(self.select_test_run.get())]
            data = self.db_manager.get_test_run(test_id)
            
            if not data:
                print(f"✗ Failed to load test run {test_id}")
                return
            
            # Ensure data consistency
            data = self.db_manager.normalize_data_lengths(data)
        
        # Create figure if needed
        if not hasattr(self, 'fig'):
            self._create_figure(dpi)
        
        # Scale figure
        border = dpi / 400
        self.fig.subplots_adjust(
            left=0.05, right=0.95, bottom=0.075, top=0.95,
            wspace=border, hspace=border
        )
        
        self.canvas_widgets = []
        self.tab.columnconfigure(2, minsize=150)
        
        # Operator ID label
        operator_id_label = Label(
            self.tab,
            text=f'Operator ID: {data["user_id"]}',
            font=font.Font(size=18)
        )
        operator_id_label.grid(row=0, column=3, columnspan=100, sticky='sew')
        self.canvas_widgets.append(operator_id_label)
        
        # Zoom buttons
        if not hasattr(self, 'zoom_in_button'):
            self.zoom_in_button = ttk.Button(
                self.tab, text='+', command=lambda: self.zoom('+')
            )
            self.zoom_in_button.grid(row=0, column=95, pady=10, columnspan=3, sticky='nsew')
            self.zoom_out_button = ttk.Button(
                self.tab, text='-', command=lambda: self.zoom('-')
            )
            self.zoom_out_button.grid(row=0, column=92, pady=10, columnspan=3, sticky='nsew')
        
        self.canvas_widgets.extend([self.zoom_in_button, self.zoom_out_button])
        
        # Gridlines checkbox
        self.trajectory_gridlines_check = tk.BooleanVar(self.tab, value=gridlines)
        show_trajectory_gridlines = tk.Checkbutton(
            self.tab, text='Show Gridlines', selectcolor='black',
            variable=self.trajectory_gridlines_check, font=font.Font(size=12),
            command=lambda: self.show_data(
                None, dpi=dpi, gridlines=self.trajectory_gridlines_check.get()
            )
        )
        show_trajectory_gridlines.grid(row=1, column=89, columnspan=10)
        self.canvas_widgets.append(show_trajectory_gridlines)
        
        # Ensure required fields exist (for legacy data)
        data = self.db_manager.ensure_calculated_fields(data)
        
        # Clear or overlay
        overlay = self.overlay.get()
        if not overlay:
            for ax in self.axs:
                ax.clear()
            self.prev_data = []
        
        self.prev_data.append(data)
        
        # Plot data
        self._plot_data(data, gridlines)
        
        # Populate metadata UI
        self.populate_metadata(data)
        
        # Create time range slider
        self._create_slider(data)
    
    def _create_figure(self, dpi: int):
        """Create matplotlib figure and axes."""
        screen_width = self.tab.winfo_screenwidth()
        screen_height = self.tab.winfo_screenheight()
        
        self.fig = Figure(
            figsize=((screen_width-400)/dpi, (screen_height-200)/dpi),
            dpi=dpi
        )
        self.fig.set_facecolor(str(ttk.Style().lookup('TFrame', 'background')))
        
        self.axs = []
        self.axs.append(self.fig.add_subplot(221))
        self.axs.append(self.fig.add_subplot(222))
        self.axs.append(self.fig.add_subplot(223))
        self.axs.append(self.fig.add_subplot(224))
        
        for ax in self.axs:
            ax.tick_params(colors='white')
            ax.set_facecolor('whitesmoke')
        
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab)
    
    def _plot_data(self, data: Dict, gridlines: bool):
        """Plot data on axes."""
        self.axs[0].plot(data['elapsed_time_s'], data['distance_m'])
        self.axs[1].plot(data['traj_x'], data['traj_y'])
        self.axs[1].set_aspect('equal', adjustable='datalim')
        
        if gridlines:
            self.axs[1].grid(True)
            x_range = max(data['traj_x']) - min(data['traj_x'])
            tick_spacing = max(1, math.ceil(x_range / 8))
            self.axs[1].xaxis.set_major_locator(MultipleLocator(tick_spacing))
            self.axs[1].yaxis.set_major_locator(MultipleLocator(tick_spacing))
        
        self.axs[2].plot(data['elapsed_time_s'], data['heading_deg'])
        self.axs[3].plot(data['elapsed_time_s'], data['velocity'])
        
        self.set_subplot_labels(self.axs)
        
        self.canvas.draw()
        self.canvas.flush_events()
        self.canvas.get_tk_widget().grid(
            row=1, column=3, columnspan=100, rowspan=100, padx=0, pady=0, sticky='nsew'
        )
    
    def _create_slider(self, data: Dict):
        """Create time range slider."""
        def scale(vals):
            """Scale graphs to slider values."""
            self.last_scale_update = time.time()
            
            for ax in self.axs:
                ax.clear()
            
            for data_list in self.prev_data:
                left_idx = bisect.bisect_left(data_list['elapsed_time_s'], vals[0])
                right_idx = bisect.bisect_right(data_list['elapsed_time_s'], vals[1])
                
                self.axs[0].plot(
                    data_list['elapsed_time_s'][left_idx:right_idx],
                    data_list['distance_m'][left_idx:right_idx]
                )
                self.axs[1].plot(
                    data_list['traj_x'][left_idx:right_idx],
                    data_list['traj_y'][left_idx:right_idx]
                )
                self.axs[2].plot(
                    data_list['elapsed_time_s'][left_idx:right_idx],
                    data_list['heading_deg'][left_idx:right_idx]
                )
                self.axs[3].plot(
                    data_list['elapsed_time_s'][left_idx:right_idx],
                    data_list['velocity'][left_idx:right_idx]
                )
                
                if self.trajectory_gridlines_check.get():
                    self.axs[1].grid(True)
                    x_range = max(data_list['traj_x']) - min(data_list['traj_x'])
                    tick_spacing = max(1, math.ceil(x_range / 8))
                    self.axs[1].xaxis.set_major_locator(MultipleLocator(tick_spacing))
                    self.axs[1].yaxis.set_major_locator(MultipleLocator(tick_spacing))
            
            self.set_subplot_labels(self.axs)
            
            for ax in self.axs:
                ax.relim()
                ax.autoscale()
            
            self.canvas.draw()
            self.canvas.flush_events()
        
        # Calculate time range
        max_time = max(d['elapsed_time_s'][-1] for d in self.prev_data)
        min_time = min(d['elapsed_time_s'][0] for d in self.prev_data)
        
        slider = Slider(
            self.tab,
            width=self.screen_width-350,
            height=40,
            min_val=min_time,
            max_val=max_time,
            init_lis=[min_time, max_time],
            show_value=True,
            removable=False,
            addable=False,
        )
        slider.setValueChangeCallback(scale)
        slider.grid(row=102, rowspan=3, column=3, columnspan=100, sticky='nsew')
        
        Label(
            self.tab, text='Time Range (sec)', font=font.Font(size=14)
        ).grid(row=101, column=3, columnspan=100, sticky='nsew')
        
        self.canvas_widgets.append(slider)
    
    def load_csv(self):
        """Load CSV file and display data."""
        filename = filedialog.askopenfilename(
            title='Select a CSV file',
            filetypes=[('CSV files', '*.csv')]
        )
        
        if not filename:
            return
        
        # Use utility to load CSV
        data = CSVHandler.load_csv(filename)
        
        if data:
            self.show_data(True, data=data)
            print(f"✓ CSV loaded: {filename}")
        else:
            print(f"✗ Failed to load CSV: {filename}")
    
    def initialize_tab(self, auto: bool = False):
        """
        Initialize tab with user ID entry and load CSV button.
        
        :param auto: If True, auto-loads user ID 654321 for debugging
        """
        ttk.Label(
            self.tab, text="Select User ID: ",
            justify='center', font=font.Font(size=14)
        ).grid(row=0, column=0, pady=10, columnspan=2)
        
        select_user_id = ttk.Entry(self.tab, width=10, font=font.Font(size=12))
        select_user_id.grid(row=1, column=0, pady=10, sticky='nsew')
        
        ttk.Button(
            self.tab, text='Enter',
            command=lambda: self.find_test_runs(select_user_id.get())
        ).grid(row=1, column=1, pady=10, sticky='nsew')
        
        select_user_id.bind(
            '<Return>',
            lambda event: self.find_test_runs(select_user_id.get())
        )
        
        ttk.Button(
            self.tab, text='Load CSV',
            command=lambda: self.load_csv()
        ).grid(row=1, column=2, pady=10, padx=10, sticky='nse')
        
        # Auto-load for debugging
        if auto:
            self.find_test_runs('654321', auto=True)
