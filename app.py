"""
Optimized SmartHub Application Entry Point

KEY OPTIMIZATIONS:
1. Async MongoDB connection (doesn't block GUI)
2. Lazy tab loading (tabs load on-demand)
3. Immediate GUI display with loading state
"""
from tkinter import *
import tkinter as tk
from tkinter import ttk
import sys
import os
import glob
import threading
import time
from typing import Optional
from pymongo.mongo_client import MongoClient

class SmarthubApp:
    def __init__(self):
        if getattr(sys, 'frozen', False):
            self.data_path = os.path.join(self.base_path, 'data')
            self.file_path = os.path.dirname(sys.executable)
            self.theme_file_path = os.path.join(self.base_path, 'data', 'forest-dark.tcl')
        else:
            self.base_path = os.path.dirname(os.path.abspath(__file__))
            self.file_path = self.base_path 
            self.data_path = self.file_path
            self.theme_file_path = os.path.join(self.base_path, 'gui/theme/forest-dark.tcl')
        
        # Track loaded tabs
        self.tabs_loaded = set()
        self.tab_frames = {}
        self.db: Optional[MongoClient] = None
        self.client: Optional[MongoClient] = None
        self.root = None  # Initialize root to None
        self.gui_ready = False  # Flag to track if GUI is ready
        
        # Start app - show GUI immediately, connect DB in background
        self.start_app()
    
    def start_app(self):
        """Start application with immediate GUI display."""
        print("🚀 START_APP CALLED")
        
        # Create GUI and start mainloop (this blocks)
        self.initialize_gui_fast()
        
        # Add timeout warning after 10 seconds
        def check_connection_timeout():
            if not self.db:
                print("⚠️  Database connection is taking longer than expected...")
                self.root.after(5000, show_timeout_warning)
        
        def show_timeout_warning():
            if not self.db:
                # Update loading message
                for widget in self.tab_frames['view_data'].winfo_children():
                    widget.destroy()
                self.show_loading_message(
                    self.tab_frames['view_data'],
                    "Still connecting to database...\nThis is taking longer than usual.\nCheck your internet connection."
                )
        
        self.root.after(10000, check_connection_timeout)
    
    def initialize_gui_fast(self):
        """Initialize GUI immediately with placeholder content."""
        self.root = Tk()
        style = ttk.Style(self.root)

        self.root.attributes("-fullscreen", True)
        self.root.bind("<Escape>", lambda event: self.end_fullscreen())
        self.root.bind("<Control-Key-q>", lambda event: self.on_exit())
        self.root.bind("<Command-q>", lambda event: self.on_exit())
        self.root.protocol("WM_DELETE_WINDOW", self.on_exit)

        self.root.tk.call('source', self.theme_file_path)
        style.theme_use('forest-dark')
        self.root.title('SmartHub Data Visualization')

        # Get screen dimensions
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.screen_size = (screen_width, screen_height)

        self.root.geometry(f"{screen_width-5}x{screen_height}")
        self.root.geometry(f"+0+0")

        # Create notebook
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(sticky='NESW')

        # Create empty tab frames
        self.tab_frames['view_data'] = tk.Frame(self.notebook)
        self.tab_frames['record_data'] = tk.Frame(self.notebook)
        self.tab_frames['calibrate'] = tk.Frame(self.notebook)

        self.notebook.add(self.tab_frames['view_data'], text="View Data")
        self.notebook.add(self.tab_frames['record_data'], text="Record Data")
        self.notebook.add(self.tab_frames['calibrate'], text="Calibrate")

        # Show loading message in first tab
        self.show_loading_message(self.tab_frames['view_data'], "Connecting to database...")
        
        # Bind tab change event for lazy loading
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)
        
        # Force window update to display immediately
        self.root.update()
        
        # Mark GUI as ready and start database connection thread BEFORE mainloop
        self.gui_ready = True
        print("✓ GUI marked as ready, starting database connection thread...")
        db_thread = threading.Thread(target=self.validate_pem_file_async, daemon=True)
        db_thread.start()
        print(f"   Thread started: {db_thread}")
        
        print("✓ GUI initialization complete, mainloop starting...")
        
        # Start main loop (this blocks)
        self.root.mainloop()
    
    def show_loading_message(self, frame: tk.Frame, message: str):
        """Show loading message in a frame."""
        ttk.Label(
            frame,
            text=message,
            font=("Helvetica", 16)
        ).pack(expand=True)
    
    def validate_pem_file_async(self):
        """Validate PEM file and connect to MongoDB in background."""
        print("� DATABASE THREAD STARTED")
        print(f"   gui_ready = {self.gui_ready}")
        print(f"   file_path = {self.file_path}")
        print("�🔍 Looking for PEM files...")
        pem_files = glob.glob(self.file_path + '/*.pem')
        
        if not pem_files:
            print(f"✗ No PEM files found in {self.file_path}")
            if self.root:
                self.root.after(0, lambda: self.show_error("No PEM file found"))
            return
        
        print(f"✓ Found {len(pem_files)} PEM file(s)")
        
        for file in pem_files:
            try:
                print(f"🔌 Attempting connection with {os.path.basename(file)}...")
                # Attempt connection
                self.connect_to_db_certificate(file)
                self.db = self.client
                
                # Connection successful - wait for GUI to be ready
                print("✓ Database connection successful!")
                print(f"   GUI ready: {self.gui_ready}")
                
                # Wait for GUI to be ready before scheduling callback
                max_wait = 50  # Wait up to 5 seconds
                wait_count = 0
                while not self.gui_ready and wait_count < max_wait:
                    print(f"   Waiting for GUI to be ready... ({wait_count}/{max_wait})")
                    time.sleep(0.1)
                    wait_count += 1
                
                if not self.gui_ready:
                    print("✗ ERROR: GUI never became ready!")
                    return
                
                if not self.root:
                    print("✗ ERROR: root is None after GUI ready!")
                    return
                
                print("   Scheduling callback on main thread...")
                self.root.after(0, self.on_database_connected)
                print("   Callback scheduled")
                return
                
            except Exception as e:
                print(f"✗ Failed to connect with {os.path.basename(file)}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        # No valid PEM file found
        print("✗ All connection attempts failed")
        if self.root:
            self.root.after(0, lambda: self.show_error("Failed to connect to database.\nCheck your internet connection and PEM certificate."))
    
    def on_database_connected(self):
        """Called on main thread when database connection succeeds."""
        print("✓ on_database_connected() called")
        print(f"   GUI ready: {self.gui_ready}")
        print(f"   Root exists: {self.root is not None}")
        print(f"   DB exists: {self.db is not None}")
        
        if not self.root:
            print("✗ ERROR: root is None!")
            return
        
        # Clear loading message
        print("   Clearing loading message...")
        for widget in self.tab_frames['view_data'].winfo_children():
            widget.destroy()
        
        # Load the first tab now that DB is ready
        print("   Loading first tab...")
        self.load_tab(0)
        print("✓ First tab loaded successfully")
    
    def show_error(self, message: str):
        """Show error message and exit."""
        popup = tk.Toplevel(self.root)
        popup.title("Error")
        
        ttk.Label(
            popup,
            text=message,
            font=("Helvetica", 14),
            padding=20
        ).pack()
        
        ttk.Button(
            popup,
            text="Exit",
            command=self.on_exit
        ).pack(pady=10)
    
    def on_tab_changed(self, event):
        """Load tab content when tab is selected."""
        if not self.db:
            # Database not ready yet
            return
        
        current_tab = self.notebook.index(self.notebook.select())
        self.load_tab(current_tab)
    
    def load_tab(self, tab_index: int):
        """Load tab content if not already loaded."""
        if tab_index in self.tabs_loaded:
            return  # Already loaded
        
        print(f"Loading tab {tab_index}...")
        
        if tab_index == 0:  # View Data
            # Lazy import
            from gui.view_data_tab import ViewData
            
            self.view_data_class = ViewData(
                self.tab_frames['view_data'],
                None,  # record_data_tab will be loaded later
                database=self.db,
                filepath=self.data_path,
                screen_size=self.screen_size
            )
            
        elif tab_index == 1:  # Record Data
            # Lazy import
            from gui.record_data_tab import RecordData
            
            self.record_data_class = RecordData(
                self.tab_frames['record_data'],
                database=self.db,
                screen_size=self.screen_size
            )
            
            # Update ViewData reference if already loaded
            if hasattr(self, 'view_data_class'):
                self.view_data_class.record_data_tab = self.record_data_class
            
        elif tab_index == 2:  # New Calibrate
            # Lazy import
            from gui.calibrate_tab import NewCalibrate
            
            self.new_calibrate_data_class = NewCalibrate(
                self.tab_frames['calibrate'],
                database=self.db,
                filepath=self.data_path,
                screen_size=self.screen_size
            )
        
        self.tabs_loaded.add(tab_index)
        print(f"✓ Tab {tab_index} loaded")

    def end_fullscreen(self):
        """Exit fullscreen mode."""
        self.root.attributes("-fullscreen", False)

    def connect_to_db_certificate(self, path_to_cert: str):
        """Connect to MongoDB using PEM certificate."""
        print(f"📡 Connecting to MongoDB with certificate...")
        uri = "mongodb+srv://smarthub.gbdlpxs.mongodb.net/?authSource=$external&authMechanism=MONGODB-X509"
        
        try:
            self.client = MongoClient(
                uri,
                tls=True,
                tlsCertificateKeyFile=path_to_cert,
                serverSelectionTimeoutMS=10000,  # 10 second timeout (increased)
                connectTimeoutMS=10000,
                socketTimeoutMS=10000
            )
            
            print("📡 Testing connection with ping...")
            # Test connection
            result = self.client.admin.command('ping')
            print(f"✓ Ping successful: {result}")
            
        except Exception as e:
            print(f"✗ Connection failed: {type(e).__name__}: {e}")
            raise
    
    def on_exit(self):
        """Close application gracefully."""
        if self.client:
            self.client.close()
        self.root.destroy()
