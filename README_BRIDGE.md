# DriveAtHome Bridge Server

Remote control bridge for DJI RoboMaster S1 robot, connecting the DriveAtHome website to the physical robot via the official RoboMaster SDK.

## Table of Contents

- [System Requirements](#system-requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Launch Instructions](#launch-instructions)
- [Network Architecture](#network-architecture)
- [Latency Constraints](#latency-constraints)
- [Troubleshooting](#troubleshooting)

---

## System Requirements

### Python Version

- **Minimum:** Python 3.7
- **Maximum:** Python 3.9
- **Recommended:** Python 3.8 or 3.9

**Note:** The RoboMaster SDK has compatibility constraints. Python 3.10+ may not be fully supported.

### Operating Systems

- **Windows 10/11** (Primary, fully tested)
- **Linux** (Ubuntu 18.04+, Debian 10+)
- **macOS** (10.14+)

### Hardware Requirements

- Network connection to RoboMaster S1 robot (Wi-Fi or USB)
- Minimum 2GB RAM
- Network bandwidth: 5+ Mbps for video streaming

---

## Installation

### Step 1: Install Python

#### Windows

1. Download Python 3.9 from [python.org](https://www.python.org/downloads/)
2. Run installer
3. **Important:** Check "Add Python to PATH" during installation
4. Verify installation:
   ```cmd
   python --version
   ```
   Should show: `Python 3.9.x`

#### Linux

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3.9 python3.9-pip python3.9-venv

# Verify
python3.9 --version
```

#### macOS

```bash
# Using Homebrew
brew install python@3.9

# Verify
python3.9 --version
```

### Step 2: Install RoboMaster SDK

The RoboMaster SDK must be installed separately from the official DJI package.

#### Windows

1. Download SDK from [DJI RoboMaster SDK](https://www.dji.com/robomaster-s1/sdk)
2. Extract to a directory (e.g., `C:\RoboMaster-SDK`)
3. Install SDK:
   ```cmd
   cd C:\RoboMaster-SDK
   python setup.py install
   ```
4. Install media codec library (required for video):
   ```cmd
   cd lib\libmedia_codec
   python setup.py install
   ```

#### Linux

```bash
# Download and extract SDK
cd ~/Downloads
# Extract SDK archive
cd RoboMaster-SDK-master

# Install SDK
python3.9 setup.py install

# Install media codec
cd lib/libmedia_codec
python3.9 setup.py install
```

#### macOS

```bash
# Similar to Linux
cd ~/Downloads
# Extract SDK
cd RoboMaster-SDK-master
python3.9 setup.py install

cd lib/libmedia_codec
python3.9 setup.py install
```

### Step 3: Install Bridge Dependencies

Navigate to the DriveAtHome directory:

```bash
cd "C:\Users\user\test sovmestimosti\Driveathome-main"
```

#### Windows

```cmd
# Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

#### Linux/macOS

```bash
# Create virtual environment
python3.9 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 4: Verify Installation

```python
python -c "import robomaster; print('SDK OK')"
python -c "import websockets; print('WebSocket OK')"
python -c "import cv2; print('OpenCV OK')"
```

All should print "OK" without errors.

---

## Configuration

All network parameters are configurable via:

1. **Environment variables** (highest priority)
2. **config.py file** (defaults)

### Key Configuration Parameters

#### Robot Connection

```python
# config.py or environment variables
ROBOT_CONNECTION_TYPE = "sta"  # "sta", "ap", or "rndis"
ROBOT_COMMAND_PROTOCOL = "udp"  # "udp" (low latency) or "tcp" (reliable)
ROBOT_IP = None  # Auto-discover, or set to "192.168.1.100"
LOCAL_IP = None  # Auto-detect, or set to "192.168.1.50"
ROBOT_SN = None  # Optional: specific robot serial number
```

#### Server Ports

```python
HTTP_PORT = 5000  # Flask HTTP API
WS_PORT = 8765  # WebSocket commands
WS_VIDEO_PORT = 8766  # WebSocket video stream
```

#### Video Settings

```python
VIDEO_RESOLUTION = "360p"  # "360p", "540p", or "720p" (lower = lower latency)
VIDEO_FPS = 30  # Frames per second
```

### Environment Variables Example

**Windows (Command Prompt):**
```cmd
set ROBOT_CONNECTION_TYPE=sta
set ROBOT_COMMAND_PROTOCOL=udp
set ROBOT_IP=192.168.1.100
set LOCAL_IP=192.168.1.50
set VIDEO_RESOLUTION=360p
python robot_bridge.py
```

**Windows (PowerShell):**
```powershell
$env:ROBOT_CONNECTION_TYPE="sta"
$env:ROBOT_COMMAND_PROTOCOL="udp"
$env:ROBOT_IP="192.168.1.100"
python robot_bridge.py
```

**Linux/macOS:**
```bash
export ROBOT_CONNECTION_TYPE=sta
export ROBOT_COMMAND_PROTOCOL=udp
export ROBOT_IP=192.168.1.100
export LOCAL_IP=192.168.1.50
python3.9 robot_bridge.py
```

---

## Launch Instructions

### Windows (Primary)

#### Method 1: Direct Launch

1. Open Command Prompt or PowerShell
2. Navigate to project directory:
   ```cmd
   cd "C:\Users\user\test sovmestimosti\Driveathome-main"
   ```
3. Activate virtual environment (if used):
   ```cmd
   venv\Scripts\activate
   ```
4. Launch bridge server:
   ```cmd
   python robot_bridge.py
   ```

#### Method 2: Batch Script

Create `start_bridge.bat`:

```batch
@echo off
cd /d "%~dp0"
call venv\Scripts\activate
python robot_bridge.py
pause
```

Double-click to run.

#### Expected Output

```
============================================================
DriveAtHome Bridge Server Starting
============================================================
Python version: 3.9.x
SDK available: True
WebSocket available: True
Connection type: sta
Command protocol: udp
Video resolution: 360p
============================================================
INFO - WebSocket command server running on ws://0.0.0.0:8765
INFO - WebSocket video server running on ws://0.0.0.0:8766
INFO - Flask HTTP server starting on http://0.0.0.0:5000
```

### Linux

```bash
cd ~/Driveathome-main
source venv/bin/activate
python3.9 robot_bridge.py
```

### macOS

```bash
cd ~/Driveathome-main
source venv/bin/activate
python3.9 robot_bridge.py
```

---

## Network Architecture

### Connection Flow

```
[Frontend] <--WebSocket--> [Bridge Server] <--SDK--> [RoboMaster S1]
   Browser      (8765/8766)    Python         (TCP/UDP)    Robot
```

### Port Usage

| Service | Port | Protocol | Fixed/Configurable |
|---------|------|----------|-------------------|
| HTTP API | 5000 | HTTP | Configurable |
| WebSocket Commands | 8765 | WebSocket | Configurable |
| WebSocket Video | 8766 | WebSocket | Configurable |
| Robot Discovery | 40927 | UDP | Configurable |
| Robot Commands | 20020 | TCP/UDP | **FIXED by SDK** |
| Video Stream | 40921 | TCP | **FIXED by SDK** |
| Audio Stream | 40922 | TCP | **FIXED by SDK** |

### SDK Network Constraints

**Fixed by SDK (cannot be changed):**
- Video stream protocol: **TCP only** (not UDP)
- Video stream port: **40921**
- Command port: **20020**
- SDK local port range: **10100-10500** (randomly selected)

**Configurable:**
- Command protocol: TCP or UDP
- Connection type: STA, AP, or RNDIS
- IP addresses (in STA mode)

---

## Latency Constraints

### Expected Latency Ranges

| Operation | Protocol | Latency | Notes |
|-----------|----------|---------|-------|
| **Commands** | UDP | ~1-5ms | Local network |
| **Commands** | TCP | ~5-15ms | Local network |
| **Video Stream** | TCP + H.264 | ~50-200ms | **Cannot be reduced** |

### Video Latency Breakdown

1. **Network transmission:** ~10-50ms (TCP)
2. **H.264 encoding (robot):** ~20-50ms
3. **H.264 decoding (server):** ~20-100ms
4. **Total:** ~50-200ms

### Why Video Latency Cannot Be Reduced

1. **TCP protocol is fixed by SDK** - Cannot use UDP
2. **H.264 encoding/decoding overhead** - Unavoidable
3. **Network transmission time** - Depends on network quality

### Optimization Tips

1. Use **UDP for commands** (lower latency)
2. Use **360p video resolution** (faster encoding)
3. Use **STA mode** (direct network connection)
4. Ensure **stable Wi-Fi connection** (5GHz recommended)

---

## Troubleshooting

### Robot Connection Issues

**Problem:** "Failed to connect to robot"

**Solutions:**
1. Verify robot is powered on and in SDK mode
2. Check network connection:
   - STA mode: Robot and server on same Wi-Fi
   - AP mode: Server connected to robot's Wi-Fi network
3. Set robot IP manually:
   ```python
   ROBOT_IP = "192.168.1.100"  # Replace with actual robot IP
   ```
4. Check firewall settings (Windows)
5. Verify SDK installation:
   ```python
   python -c "import robomaster; print('OK')"
   ```

### Video Stream Issues

**Problem:** "Failed to start video stream"

**Solutions:**
1. Verify robot camera is functional
2. Check robot connection is stable
3. Try lower resolution (360p)
4. Check network bandwidth (minimum 5 Mbps)

### Port Already in Use

**Problem:** "Address already in use"

**Solutions:**
1. Change port in config.py:
   ```python
   HTTP_PORT = 5001
   WS_PORT = 8767
   ```
2. Or kill process using port:
   ```cmd
   # Windows
   netstat -ano | findstr :5000
   taskkill /PID <PID> /F
   ```

### Python Version Issues

**Problem:** "SDK not compatible with Python version"

**Solutions:**
1. Use Python 3.7, 3.8, or 3.9 only
2. Verify Python version:
   ```cmd
   python --version
   ```
3. Reinstall SDK for correct Python version

### Import Errors

**Problem:** "ModuleNotFoundError: No module named 'robomaster'"

**Solutions:**
1. Verify SDK installation:
   ```cmd
   python -c "import robomaster"
   ```
2. Reinstall SDK:
   ```cmd
   cd RoboMaster-SDK-master
   python setup.py install
   ```
3. Check virtual environment is activated

### Session Management Issues

**Problem:** "Robot is busy" when it shouldn't be

**Solutions:**
1. Check for stuck sessions:
   ```python
   # Check session_logs directory
   ```
2. Restart bridge server
3. Verify session timer is working (check logs)

---

## API Endpoints

### HTTP Endpoints

- `GET /` - Server status
- `GET /status` - Robot and session status
- `POST /promo` - Validate promo code
- `POST /session/start` - Start new session
- `GET /session/status` - Get session status
- `POST /session/reconnect` - Reconnect to session

### WebSocket Endpoints

- `ws://localhost:8765` - Command WebSocket
- `ws://localhost:8766` - Video stream WebSocket

### WebSocket Authentication

**IMPORTANT:** Both WebSocket endpoints require authentication on connection.

**First message must be:**
```json
{
  "type": "auth",
  "username": "your_username"
}
```

**Server response (success):**
```json
{
  "ok": true,
  "type": "auth_success",
  "username": "your_username",
  "message": "Authenticated successfully"
}
```

**Server response (error):**
```json
{
  "error": "No active session",
  "message": "Session must be started via /session/start before connecting"
}
```

**After authentication, send commands:**

```json
{
  "action": "move",
  "x": 0.5,
  "y": 0.0,
  "z": 0.0
}
```

```json
{
  "action": "aim",
  "pitch": 10.0,
  "yaw": 30.0
}
```

```json
{
  "action": "fire",
  "times": 1
}
```

**Note:** Username must match the active session username. Only one connection per WebSocket type is allowed per session.

---

## Session Logging

Sessions are automatically logged to `session_logs/` directory after completion.

Log format:
```
DriveAtHome Session Log
==================================================

username: JohnDoe
session_type: 10
start_time: 2024-01-15T10:30:00
end_time: 2024-01-15T10:40:00
duration_seconds: 600
connection_lost: False
unfinished_time: 0
```

---

## Security Features

### WebSocket Authentication

Both command and video WebSocket endpoints require authentication:
1. **Session must be started** via HTTP `/session/start` first
2. **First WebSocket message** must be authentication: `{"type": "auth", "username": "your_name"}`
3. **Username must match** the active session username
4. **Only one connection** allowed per WebSocket type per session

### Session Protection

- ✅ Single session enforcement at HTTP and WebSocket levels
- ✅ Username verification on every WebSocket connection
- ✅ Continuous session validation during active connections
- ✅ Automatic connection closure on session expiry
- ✅ Prevention of concurrent connections from different users

See `SAFETY_IMPROVEMENTS_SUMMARY.md` for detailed security implementation.

## Support

For issues related to:
- **RoboMaster SDK:** Consult [DJI SDK Documentation](https://www.dji.com/robomaster-s1/sdk)
- **Bridge Server:** Check logs and configuration
- **Network Issues:** Verify network settings and firewall
- **Authentication:** Ensure session is started before WebSocket connection

---

## License

This bridge server is part of the DriveAtHome project. RoboMaster SDK is provided by DJI.

---

**Last Updated:** 2024  
**Python Version:** 3.7-3.9  
**SDK Version:** RoboMaster SDK (official DJI package)

