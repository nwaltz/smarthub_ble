# SmartHub BLE - Refactored Architecture

## 📁 New Folder Structure

```
smarthub_ble/
├── backend/                    # Backend logic (NEW!)
│   ├── ble/                   # BLE communication
│   │   ├── __init__.py
│   │   └── connection_manager.py    # BLE device discovery & connection
│   ├── data/                  # Data management
│   │   ├── __init__.py
│   │   └── data_manager.py          # Main data coordinator
│   └── processing/            # Signal processing
│       ├── __init__.py
│       └── signal_processor.py      # FFT filtering & calculations
│
├── gui/                       # Frontend UI (cleaned up)
│   ├── record_data_tab.py           # Main recording UI (uses backend)
│   ├── record_data_tab_v2.py        # New cleaner version
│   ├── view_data_tab.py
│   ├── calibrate_tab.py
│   ├── new_calibrate_tab.py
│   └── tk_slider_widget.py
│
├── utils/                     # Utility functions (organized)
│   ├── decode_packet.py             # Raw packet decoding
│   ├── parse_packet.py              # Packet parsing with timestamps
│   └── smooth.py                    # Smoothing/filtering functions
│
├── base_ble/                  # Legacy calculation functions
│   ├── calc.py                      # Distance, velocity, heading, trajectory
│   ├── params.py                    # Default parameters
│   └── ... (other files)
│
├── arduino/                   # Arduino code
└── ... (other folders)
```

## 🎯 Key Improvements

### 1. **Separation of Concerns**

#### Backend (`backend/`)
- **`ble/connection_manager.py`**: Handles all BLE operations
  - Device discovery
  - Connection establishment
  - Notification management
  - Clean callback system

- **`data/data_manager.py`**: Central coordinator
  - Manages BLE connection manager
  - Collects and stores data
  - Database operations
  - Calibration management
  - Recording state

- **`processing/signal_processor.py`**: Pure processing
  - FFT filtering
  - Data validation
  - Calculations (uses base_ble/calc.py)

#### Utils (`utils/`)
- **`decode_packet.py`**: Convert raw bytes to sensor values
- **`parse_packet.py`**: Parse packets with timestamps
- **`smooth.py`**: Various smoothing algorithms
  - Lowpass filter (FFT-based)
  - Moving average
  - Savitzky-Golay filter
  - Gain application

#### Frontend (`gui/`)
- **`record_data_tab_v2.py`**: Pure UI
  - Widget creation
  - Graph rendering
  - User input handling
  - Delegates ALL backend work to DataManager

### 2. **Clean Module Responsibilities**

| Module | Responsibility | Dependencies |
|--------|---------------|--------------|
| `BLEConnectionManager` | BLE only | bleak |
| `DataManager` | Coordination | BLE manager, utils, params |
| `SignalProcessor` | Calculations | numpy, scipy, base_ble/calc |
| `RecordData` | UI only | matplotlib, tkinter, DataManager |
| `utils/*` | Pure functions | numpy, scipy |

### 3. **Better Data Flow**

```
┌─────────────────┐
│  SmartHub (BLE) │
└────────┬────────┘
         │ Raw bytes
         ▼
┌─────────────────────────┐
│ BLEConnectionManager    │  ← backend/ble/
│ - Find devices          │
│ - Connect                │
│ - Receive notifications │
└────────┬────────────────┘
         │ Raw data + side
         ▼
┌─────────────────────────┐
│ DataManager             │  ← backend/data/
│ - Parse packets         │  (uses utils/parse_packet)
│ - Synchronize L/R       │
│ - Store data            │
│ - Manage calibration    │
└────────┬────────────────┘
         │ Raw sensor data
         ▼
┌─────────────────────────┐
│ SignalProcessor         │  ← backend/processing/
│ - Filter (FFT)          │  (uses utils/smooth)
│ - Calculate derived     │  (uses base_ble/calc)
│ - Validate              │
└────────┬────────────────┘
         │ Processed data
         ▼
┌─────────────────────────┐
│ RecordData (UI)         │  ← gui/
│ - Render graphs         │
│ - Handle user input     │
│ - Display status        │
└─────────────────────────┘
```

## 🔄 Migration from Old Structure

### Old (`gui/smarthub_data_manager.py`)
```python
# Monolithic - BLE, data, DB all mixed
class SmartHubDataManager:
    async def connect_to_device(...)  # BLE stuff
    def parse_data(...)                # Data stuff
    def save_data(...)                 # DB stuff
```

### New (Separated)
```python
# backend/ble/connection_manager.py
class BLEConnectionManager:
    async def connect(...)
    async def start_notifications(...)

# backend/data/data_manager.py
class DataManager:
    def __init__(self):
        self.ble_manager = BLEConnectionManager()
    
    async def find_and_connect(...)
    def save_data(...)

# utils/parse_packet.py
def parse_packet_data(left, right, start_time):
    # Pure function
```

## 📝 Usage Examples

### Basic Recording Flow

```python
# 1. Create data manager
data_manager = DataManager(database)

# 2. Set up callbacks
data_manager.on_left_connected = lambda: print("Left connected!")
data_manager.on_right_connected = lambda: print("Right connected!")

# 3. Find and connect
success, error = await data_manager.find_and_connect("ABC123")

# 4. Start recording management loop (in background)
asyncio.create_task(data_manager.manage_recording_loop())

# 5. Start/stop recording
data_manager.start_recording()
# ... collect data ...
data_manager.stop_recording()

# 6. Save data
data_manager.save_data(operator_id="12345", test_name="Test 1")
```

### Using Utility Functions

```python
from utils.decode_packet import convert_from_raw
from utils.parse_packet import parse_packet_data
from utils.smooth import lowpass_filter, moving_average

# Decode raw packet
accel, gyro = convert_from_raw(raw_bytes)

# Parse with timestamps
parsed = parse_packet_data(left_bytes, right_bytes, start_time)

# Apply smoothing
smoothed = lowpass_filter(gyro_data, time_data, cutoff_freq=6.0)
averaged = moving_average(data, window_size=5)
```

### BLE Connection Management

```python
from backend.ble.connection_manager import BLEConnectionManager

# Create manager
ble = BLEConnectionManager()

# Set up callbacks
ble.on_data_received = lambda side, data: handle_data(side, data)
ble.on_left_connected = lambda: print("Left connected")

# Find and connect
left, right = await ble.find_smarthubs("ABC123")
await ble.connect(left, right)

# Start receiving data
await ble.start_notifications()

# Later...
await ble.disconnect()
```

## 🧪 Testing Strategy

### Unit Tests (Recommended)

```python
# Test utils (pure functions - easy!)
def test_decode_packet():
    raw = bytearray([...])
    accel, gyro = convert_from_raw(raw)
    assert len(accel) == 4
    assert len(gyro) == 4

# Test signal processor
def test_lowpass_filter():
    data = [1, 2, 3, 4, 5]
    time = [0, 0.1, 0.2, 0.3, 0.4]
    filtered = lowpass_filter(data, time)
    assert len(filtered) == len(data)

# Test data manager (with mocks)
def test_data_manager_save():
    mock_db = MagicMock()
    dm = DataManager(mock_db)
    dm.data['time_from_start'] = [0, 1, 2]
    result = dm.save_data("OP123")
    assert result == True
```

## 📦 Files to Remove/Archive

Once you're confident with the new structure:

- `gui/smarthub_data_manager.py` → Replaced by `backend/data/data_manager.py`
- `gui/data_processor.py` → Moved to `backend/processing/signal_processor.py`
- `gui/record_data_tab_old_backup.py` → Archive

## 🚀 Next Steps

1. **Test the new structure** with your SmartHub devices
2. **Update imports** in any other files that use these modules
3. **Add unit tests** for utils and backend modules
4. **Consider migrating** base_ble/calc.py into backend/processing/
5. **Document** calibration process and database schema

## ⚡ Quick Reference

### Import Paths

```python
# OLD
from gui.smarthub_data_manager import SmartHubDataManager
from gui.data_processor import DataProcessor

# NEW
from backend.data.data_manager import DataManager
from backend.processing.signal_processor import DataProcessor
from backend.ble.connection_manager import BLEConnectionManager
from utils.decode_packet import convert_from_raw
from utils.parse_packet import parse_packet_data
from utils.smooth import lowpass_filter, moving_average
```

### Key Classes

- `BLEConnectionManager`: BLE operations only
- `DataManager`: Main coordinator (uses BLE manager)
- `DataProcessor`: Signal processing (static methods)
- `RecordData`: UI only (uses DataManager)

---

**Note**: The new `record_data_tab_v2.py` is the recommended version. Once tested, rename it to `record_data_tab.py` to replace the current version.
