# New Calibrate Tab Refactoring

## Overview
Refactored `new_calibrate_tab.py` following the same separation of concerns pattern as the other tabs.

## Changes Made

### New File Structure
```
gui/new_calibrate_tab_refactored.py           # Clean UI-only version
backend/ble/calibration_manager.py            # BLE connection & data collection
backend/processing/calibration_processor.py   # Signal processing & optimization
utils/decode_packet.py                        # Packet decoding (already exists)
```

### Separation of Concerns

#### Before (Original)
- `NewCalibrate` class contained 450+ lines mixing:
  - UI rendering (tkinter widgets)
  - BLE connection management (async/await)
  - Data parsing and buffering
  - Signal processing (FFT filtering)
  - Calibration optimization (scipy.fsolve)
  - Database operations (MongoDB)

#### After (Refactored)

**1. GUI Layer (`gui/new_calibrate_tab_refactored.py`)**
- Pure UI rendering (~300 lines)
- Event handlers delegate to backend
- Callback pattern for async updates
- Clean, focused methods

**2. BLE Layer (`backend/ble/calibration_manager.py`)**
- Device discovery and connection
- Data streaming and synchronization
- Connection state management
- Methods:
  - `connect_to_smarthubs()` - Find and connect
  - `start_recording()` - Begin data collection
  - `stop_recording_and_calibrate()` - End and process
  - `save_calibration()` - Save to database

**3. Processing Layer (`backend/processing/calibration_processor.py`)**
- Signal processing (low-pass filtering)
- Calibration optimization
- Methods:
  - `perform_calibration()` - Main calibration
  - `_smooth_data()` - FFT-based filtering

## Key Improvements

### 1. Async/Await Separation
```python
# Before: UI class had async methods
async def connect_to_device(self, left_address, right_address):
    # 200 lines of mixed BLE and UI logic

# After: Backend handles all async operations
# UI just calls synchronous methods with callbacks
self.calibration_manager.connect_to_smarthubs(
    smarthub_id=smarthub_id,
    on_connection_status=self.on_connection_status_changed,
    on_missing_smarthub=self._show_missing_smarthub_popup
)
```

### 2. Callback Pattern
```python
# UI registers callbacks for async events
def on_connection_status_changed(self, side: str, connected: bool):
    """Called when BLE connection status changes."""
    
def on_calibration_complete(self, results: dict):
    """Called when calibration finishes."""
    
def on_calibration_error(self, error: str):
    """Called when calibration fails."""
```

### 3. Data Flow Separation
```python
# Before: All in one class
# BLE → parse_data() → self.data → smooth_data() → perform_calibration()

# After: Clean pipeline
# BLE (CalibrationManager) → parse_data() → data buffer
# → CalibrationProcessor.perform_calibration() → results
# → callback to UI → show_calibration_results()
```

### 4. Error Handling
```python
# Before: Try-except mixed with UI code
except BleakError as e:
    popup = tk.Toplevel()  # UI in exception handler
    
# After: Backend handles errors, UI shows them
try:
    results = self.processor.perform_calibration(self.data)
    on_complete(results)
except Exception as e:
    on_error(str(e))
```

## Architecture Benefits

### Testability
```python
# Can test calibration without UI
processor = CalibrationProcessor()
results = processor.perform_calibration(test_data)
assert results['left_gain'] > 0
```

### Reusability
```python
# CalibrationManager can be used for CLI calibration
manager = CalibrationManager(database)
manager.connect_to_smarthubs(
    smarthub_id='12345',
    on_connection_status=lambda side, status: print(f"{side}: {status}"),
    on_missing_smarthub=lambda l, r: print(f"Missing: left={l}, right={r}")
)
```

### Maintainability
- **UI**: 300 lines of pure tkinter
- **BLE**: 350 lines of connection logic
- **Processing**: 100 lines of signal processing
- Each module has single responsibility

## Technical Details

### BLE Connection Flow
1. UI calls `connect_to_smarthubs(smarthub_id, callbacks)`
2. CalibrationManager starts BLE thread
3. Scans for devices with matching ID
4. Connects to both left and right
5. Updates UI via `on_connection_status` callback
6. Waits for recording command

### Data Collection Flow
1. UI calls `start_recording()`
2. CalibrationManager clears buffers and starts notifications
3. BLE callbacks receive data
4. `_update_data()` synchronizes left/right packets
5. `_parse_data()` decodes and timestamps data
6. Stores in `self.data` buffer

### Calibration Flow
1. UI calls `stop_recording_and_calibrate(on_complete, on_error)`
2. Stops BLE notifications
3. Spawns calibration thread
4. CalibrationProcessor smooths data (FFT filter)
5. Runs `fsolve()` optimization
6. Calls `on_complete(results)` with gains
7. UI shows results and save button

### Database Flow
1. UI calls `save_calibration(smarthub_id, name, results)`
2. CalibrationManager formats document
3. Inserts into MongoDB test_config collection
4. Returns success/failure
5. UI updates button state

## Migration Path

### Option 1: Test Side-by-Side
```python
# In main.py
from gui.new_calibrate_tab_refactored import NewCalibrate
# Test thoroughly before replacing original
```

### Option 2: Gradual Migration
1. Keep original for production
2. Test refactored version separately
3. Validate with real SmartHub devices
4. Switch once stable

## Testing Checklist

- [ ] Connect to SmartHub by ID
- [ ] Display connection status (left/right)
- [ ] Handle missing SmartHub gracefully
- [ ] Start recording calibration data
- [ ] Stop recording
- [ ] Perform calibration calculation
- [ ] Display calibration results
- [ ] Save calibration to database
- [ ] Handle disconnection during recording
- [ ] Handle calibration errors

## Known Issues / Limitations

1. **Type hints**: Some linter errors with MongoDB and scipy types (cosmetic)
2. **Graph canvas**: Not yet integrated (original also just creates empty canvas)
3. **Calibration visualization**: Could add real-time plotting in future

## Benefits Summary

### For NewCalibrate Tab
- ✅ Cleaner, more focused UI code
- ✅ Easier to add features (e.g., real-time graphs)
- ✅ Better error handling with callbacks
- ✅ Type-safe operations

### For Backend Modules
- ✅ Reusable calibration logic
- ✅ Testable BLE operations
- ✅ Isolated signal processing
- ✅ Clear interfaces

### For Project
- ✅ Consistent architecture across all tabs
- ✅ Shared BLE infrastructure
- ✅ Reduced code duplication
- ✅ Better separation of concerns

## Next Steps

1. **Test with real devices:**
   ```python
   # Update main.py
   from gui.new_calibrate_tab_refactored import NewCalibrate
   ```

2. **Validate calibration:**
   - Test with known wheelchair
   - Verify gains are reasonable
   - Check database saves correctly

3. **Add visualization:**
   - Real-time gyro plot during recording
   - Trajectory visualization after calibration

4. **Replace original:**
   ```bash
   mv gui/new_calibrate_tab.py gui/new_calibrate_tab_old.py
   mv gui/new_calibrate_tab_refactored.py gui/new_calibrate_tab.py
   ```

## Files Modified/Created

- ✅ `gui/new_calibrate_tab_refactored.py` - Clean UI (new)
- ✅ `backend/ble/calibration_manager.py` - BLE & data collection (new)
- ✅ `backend/processing/calibration_processor.py` - Signal processing (new)
- ✅ Original `new_calibrate_tab.py` preserved for backup

## Dependencies

- **Existing**: bleak, scipy, numpy, pymongo, tkinter
- **New imports**: 
  - `from backend.ble.calibration_manager import CalibrationManager`
  - `from backend.processing.calibration_processor import CalibrationProcessor`
  - `from utils.decode_packet import convert_from_raw`
  - `from base_ble.minimize_traj import minimize_turnaround`
