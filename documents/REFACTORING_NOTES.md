# SmartHub BLE GUI Refactoring

## Overview
The GUI code has been refactored to separate concerns and improve maintainability. The monolithic `RecordData` class has been split into three focused modules:

## New Architecture

### 1. `smarthub_data_manager.py` - Backend Data Manager
**Responsibilities:**
- BLE device discovery and connection management
- Raw data parsing and synchronization between left/right sensors
- Data storage and database operations
- Calibration management
- Recording state management

**Key Features:**
- Event callbacks for UI updates (on_left_connected, on_right_connected, etc.)
- Async BLE communication handling
- Thread-safe data collection

### 2. `data_processor.py` - Signal Processing
**Responsibilities:**
- FFT-based low-pass filtering for gyroscope data
- Data validation and length checking
- Calculation of derived values (distance, displacement, heading, velocity, trajectory)

**Key Features:**
- Stateless processing functions
- Reusable across different contexts
- Clean separation of calculation logic

### 3. `record_data_tab.py` - Frontend UI
**Responsibilities:**
- UI widget creation and layout
- Graph rendering and updates
- User input handling
- Button states and visual feedback

**Key Features:**
- Cleaner, more focused code
- Uses callbacks from data manager for state updates
- Delegates all data operations to backend

## Benefits of This Refactoring

### ✅ **Separation of Concerns**
- Data logic is separate from UI rendering
- BLE communication is isolated from visualization
- Each module has a single, clear responsibility

### ✅ **Testability**
- Backend can be tested without GUI dependencies
- Signal processing can be validated independently
- Mock data managers can be created for UI testing

### ✅ **Maintainability**
- Easier to locate and fix bugs
- Changes to BLE logic don't affect UI code
- Graph updates can be modified without touching data collection

### ✅ **Reusability**
- `SmartHubDataManager` can be used in CLI tools
- `DataProcessor` can process offline data
- Backend logic can support multiple frontends

### ✅ **Thread Safety**
- Clearer boundaries between async BLE and main GUI thread
- Data synchronization is centralized
- Fewer race conditions

## Migration Notes

### Old Structure
```
RecordData class (~900 lines)
├── UI creation
├── BLE connection
├── Data parsing
├── Signal processing
├── Graph updates
├── Database operations
└── Everything mixed together
```

### New Structure
```
SmartHubDataManager (~400 lines)
├── BLE operations
├── Data collection
├── Database operations
└── Calibration management

DataProcessor (~150 lines)
├── FFT filtering
├── Data validation
└── Calculations

RecordData (~400 lines)
├── UI creation
├── Graph rendering
└── User interaction
```

## Usage Example

```python
# Initialize backend
data_manager = SmartHubDataManager(database)

# Set up callbacks for UI updates
data_manager.on_left_connected = lambda: update_status("Left connected")
data_manager.on_right_connected = lambda: update_status("Right connected")

# Find and connect to devices
left_addr, right_addr = await data_manager.find_smarthubs("ABC123")
await data_manager.connect_to_device(left_addr, right_addr)

# Start recording
data_manager.start_recording()

# Process data
processed = DataProcessor.process_data(
    data_manager.data,
    data_manager.left_gain,
    data_manager.right_gain,
    data_manager.diameter,
    data_manager.dist_wheels
)

# Save to database
data_manager.save_data(
    operator_id="12345",
    test_name="Test Run 1",
    additional_notes="Notes here"
)
```

## Backward Compatibility

The old file has been backed up as `record_data_tab_old_backup.py` in case you need to reference the original implementation.

The public interface of `RecordData` remains the same, so no changes are needed in code that creates the tab:

```python
# This still works exactly the same
record_tab = RecordData(notebook_frame, database, screen_size)
```

## Future Improvements

1. **Add unit tests** for `SmartHubDataManager` and `DataProcessor`
2. **Extract BLE logic** into a separate `BLEConnectionManager` class
3. **Add configuration file support** for default calibrations
4. **Implement data streaming** for real-time analysis
5. **Add logging framework** for better debugging

## Files Created

- `gui/smarthub_data_manager.py` - Backend data manager
- `gui/data_processor.py` - Signal processing module
- `gui/record_data_tab.py` - Refactored UI (replaces old version)
- `gui/record_data_tab_old_backup.py` - Backup of original file

## Questions or Issues?

If you encounter any problems with the refactored code, check:
1. The backup file for the original implementation
2. Import statements in files that use `RecordData`
3. Database connection initialization
