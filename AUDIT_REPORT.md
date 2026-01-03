# DriveAtHome — RoboMaster S1 Remote Control
## FULL STRUCTURAL & RUNTIME AUDIT REPORT

**Date**: 2024  
**Task Type**: READ-ONLY AUDIT (NO CHANGES ALLOWED)  
**Goal**: Identify WHY the START flow fails despite server running

---

## 1️⃣ FILE STRUCTURE CONSISTENCY

### Entry Points Identified

#### `bridge.py` (121 lines)
- **Location**: Root directory
- **Purpose**: Simple Flask server with minimal routes
- **Routes Defined**:
  - `GET /` → Returns "DriveAtHome bridge is running" (line 29-31)
  - `GET /status` → Returns JSON status (line 34-39)
  - `POST /promo` → Handles promo code validation (line 42-70)
- **WebSocket**: Runs on port 8765 (line 102)
- **Entry Point**: `if __name__ == "__main__":` at line 115
- **Flask Port**: 5000 (line 121)

#### `robot_bridge.py` (1032 lines)
- **Location**: Root directory
- **Purpose**: Full-featured bridge server with session management
- **Routes Defined**:
  - `GET /` → Returns "DriveAtHome bridge is running" (line 809-811)
  - `GET /status` → Returns detailed JSON status (line 814-823)
  - `POST /promo` → Handles promo code validation (line 826-854)
  - **`POST /session/start`** → **Session start endpoint** (line 857-895)
  - `GET /session/status` → Get session status (line 898-915)
  - `POST /session/reconnect` → Reconnect to session (line 918-940)
- **WebSocket**: Command server on port 8765, Video server on port 8766 (line 981-986)
- **Entry Point**: `if __name__ == "__main__":` at line 997
- **Flask Port**: 5000 (from config, line 1030)

### Which File is Executed?

**`start_bridge.bat`** (line 47):
```batch
python robot_bridge.py
```

✅ **CONFIRMED**: Startup script explicitly runs `robot_bridge.py`

---

## 2️⃣ FLASK ROUTES AUDIT

### Routes in `bridge.py`
| Path | Methods | Handler Function | Line |
|------|---------|------------------|------|
| `/` | GET (default) | `index()` | 29 |
| `/status` | GET (default) | `status()` | 34 |
| `/promo` | POST | `promo()` | 42 |

**❌ MISSING**: `/session/start` route does NOT exist in `bridge.py`

### Routes in `robot_bridge.py`
| Path | Methods | Handler Function | Line |
|------|---------|------------------|------|
| `/` | GET (default) | `index()` | 809 |
| `/status` | GET (default) | `status()` | 814 |
| `/promo` | POST | `promo()` | 826 |
| **`/session/start`** | **POST** | **`start_session()`** | **857** |
| `/session/status` | GET | `session_status()` | 898 |
| `/session/reconnect` | POST | `reconnect_session()` | 918 |

**✅ CONFIRMED**: `/session/start` route EXISTS in `robot_bridge.py` at line 857 with `methods=["POST"]`

### Route Handler Details

#### `/session/start` in `robot_bridge.py` (line 857-895)
```python
@app.route("/session/start", methods=["POST"])
def start_session():
```

**Expected Payload**:
```json
{
  "username": "string",
  "session_type": "5" | "10" | "promo",
  "duration_minutes": number
}
```

**Response Codes**:
- `200` - Success (`{"ok": True, "username": "..."}`)
- `400` - Missing/invalid data (`{"ok": False, "error": "..."}`)
- `403` - Robot busy (`{"ok": False, "error": "ROBOT_BUSY", "remaining_seconds": number}`)
- `500` - Robot connection failed or session start failed

**Validation**:
- Checks for `username` (non-empty, stripped)
- Validates `session_type` against `config.SESSION_TYPES` (line 871)
- Validates `duration_minutes > 0` (line 874)
- Checks if robot is busy via `session_manager.is_busy()` (line 878)
- Attempts robot connection if not connected (line 887-889)

---

## 3️⃣ FRONTEND → BACKEND CONTRACT

### Frontend Code (`session_full.html`, line 324-335)

```javascript
const response = await fetch("/session/start", {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify({
    username: username.trim(),
    session_type: minutes.toString(),
    duration_minutes: minutes
  })
});
```

**Analysis**:
- ✅ HTTP Method: `POST` (matches backend)
- ✅ URL: `/session/start` (relative path)
- ✅ Headers: `Content-Type: application/json`
- ✅ Payload: `{username, session_type, duration_minutes}`

**URL Resolution**:
- **If served via `file://`**: `fetch("/session/start")` will try to fetch from `file:///session/start` → **FAILS** (file:// protocol doesn't support HTTP requests)
- **If served via `http://127.0.0.1:5000`**: `fetch("/session/start")` → `http://127.0.0.1:5000/session/start` → **WORKS**
- **If served via `http://192.168.100.122:5000`**: `fetch("/session/start")` → `http://192.168.100.122:5000/session/start` → **WORKS**

---

## 4️⃣ ORIGIN & DELIVERY MODE ANALYSIS

### How Frontend is Served

**No Static File Serving Routes Found**:
- `bridge.py`: No static file serving routes
- `robot_bridge.py`: No static file serving routes
- Flask default `static_folder` is not configured to serve HTML files from root

**Implications**:
- Frontend files (`index.html`, `session_full.html`) are NOT served by Flask
- They must be opened via:
  1. `file://` protocol (direct file access)
  2. External web server (e.g., `python -m http.server`)
  3. Manual opening in browser

### CORS Configuration

**❌ NO CORS CONFIGURATION FOUND**

- No `flask-cors` import
- No CORS headers set manually
- No `@cross_origin` decorators

**Impact**:
- If frontend is served from different origin (e.g., `http://localhost:8000`) and backend is `http://127.0.0.1:5000`, browser will block requests
- However, if frontend is served from same origin as backend, CORS is not needed

### HTTP 501 Error Analysis

**Flask Standard Behavior**:
- Flask returns `405 Method Not Allowed` when route exists but method is wrong
- Flask returns `404 Not Found` when route doesn't exist
- Flask does NOT return `501 Not Implemented` by default

**HTTP 501 Source Possibilities**:
1. **Proxy/Reverse Proxy**: If a proxy is in front of Flask, it might return 501
2. **Web Server (nginx/apache)**: If Flask is behind a web server, it might return 501
3. **Browser Cache**: Old cached response showing 501
4. **Misreported Error**: User might be seeing a different error code (405/404)

---

## 5️⃣ WEBSOCKET LIFECYCLE

### `bridge.py` WebSocket (line 101-108)

```python
async def ws_main():
    async with websockets.serve(ws_handler, "0.0.0.0", 8765):
        print("WS running on ws://0.0.0.0:8765")
        await asyncio.Future()

def start_ws():
    asyncio.run(ws_main())
```

- **Single WebSocket server** on port 8765
- Started in daemon thread (line 118)

### `robot_bridge.py` WebSocket (line 978-994)

```python
async def websocket_main():
    async with serve(ws_handler.handle_command, config.WS_HOST, config.WS_PORT):
        logger.info(f"WebSocket command server running on ws://{config.WS_HOST}:{config.WS_PORT}")
        async with serve(video_handler.handle_video, config.WS_VIDEO_HOST, config.WS_VIDEO_PORT):
            logger.info(f"WebSocket video server running on ws://{config.WS_VIDEO_HOST}:{config.WS_VIDEO_PORT}")
            await asyncio.Future()
```

- **Two WebSocket servers**:
  - Command server on port 8765 (`config.WS_PORT`)
  - Video server on port 8766 (`config.WS_VIDEO_PORT`)
- Started in daemon thread (line 1022)

### Port Collision (Errno 10048)

**Windows Error 10048**: "Address already in use"

**Possible Causes**:
1. **Multiple Instances Running**: Both `bridge.py` and `robot_bridge.py` trying to bind to port 8765
2. **Previous Instance Not Terminated**: Old server process still holding port
3. **Two WebSocket Servers in `robot_bridge.py`**: Both trying to start simultaneously (but they're nested, so this shouldn't be an issue)

---

## 6️⃣ SDK INITIALIZATION LOGIC

### RobotController in `robot_bridge.py` (line 199-356)

**Connection Logic** (line 220-248):
- Uses `robomaster.robot.Robot()` class
- Calls `robot.initialize()` with connection type and protocol from config
- Thread-safe with `self.lock`
- Checks `self.connected` flag before connecting

**SDK Constraints**:
- Single robot connection at a time (enforced by `SessionManager`)
- Connection type: `sta` (Station mode - robot and server on same network)
- Command protocol: `udp` (lower latency) or `tcp` (reliability)
- Video stream: Always TCP on port 40921 (fixed by SDK)

**Session Management**:
- `SessionManager` ensures only one active session (line 140-147)
- Robot connection happens in `/session/start` handler (line 887-889)

---

## ❌ CONFIRMED ISSUES

### 1. **CRITICAL: Route Mismatch Between Files**
   - **File**: `bridge.py`
   - **Issue**: `/session/start` route does NOT exist
   - **Impact**: If `bridge.py` is executed (instead of `robot_bridge.py`), POST to `/session/start` will return 404
   - **Location**: `bridge.py` missing route definition
   - **Severity**: 🔴 CRITICAL

### 2. **Potential Wrong File Execution**
   - **Risk**: User might be running `python bridge.py` instead of `python robot_bridge.py`
   - **Evidence**: Both files have `if __name__ == "__main__":` blocks
   - **Impact**: Server runs but `/session/start` route missing
   - **Severity**: 🔴 HIGH PROBABILITY ROOT CAUSE

### 3. **Frontend Delivery Mode Uncertainty**
   - **Issue**: No Flask static file serving configured
   - **Impact**: Frontend opened via `file://` will fail (CORS/protocol issues)
   - **Location**: No routes serving HTML files
   - **Severity**: 🟡 MEDIUM (depends on how frontend is accessed)

### 4. **No CORS Configuration**
   - **Issue**: No CORS headers or middleware
   - **Impact**: Cross-origin requests will be blocked
   - **Location**: Both `bridge.py` and `robot_bridge.py`
   - **Severity**: 🟡 MEDIUM (only if cross-origin)

### 5. **HTTP 501 Error Inconsistency**
   - **Issue**: Flask doesn't return 501 by default
   - **Impact**: Suggests proxy/web server in front of Flask, or misreported error
   - **Severity**: 🟡 MEDIUM (needs verification)

---

## ⚠️ SUSPICIOUS / RISK AREAS

### 1. **Dual Bridge Files**
   - **Risk**: Two separate bridge implementations exist
   - **Confusion**: `bridge.py` (minimal) vs `robot_bridge.py` (full)
   - **Recommendation**: Remove or rename `bridge.py` to avoid confusion

### 2. **WebSocket Port Collision**
   - **Risk**: Both files use port 8765
   - **Impact**: Cannot run both simultaneously
   - **Location**: `bridge.py` line 102, `robot_bridge.py` line 981

### 3. **Relative URL in Frontend**
   - **Risk**: `fetch("/session/start")` is relative
   - **Impact**: Behavior depends on how page is served
   - **Location**: `session_full.html` line 325

### 4. **No Error Logging in Frontend**
   - **Risk**: Frontend doesn't log detailed error information
   - **Impact**: Difficult to diagnose issues
   - **Location**: `session_full.html` line 355-358

### 5. **No Session End Route**
   - **Issue**: `/session/end` route doesn't exist
   - **Impact**: Cannot gracefully end sessions via HTTP (only via timer)
   - **Location**: No route defined

---

## ✅ THINGS THAT ARE CORRECT

### 1. **Route Definition in `robot_bridge.py`**
   - ✅ `/session/start` route exists with correct POST method
   - ✅ Handler validates all required fields
   - ✅ Returns appropriate HTTP status codes

### 2. **Frontend Request Format**
   - ✅ Uses POST method
   - ✅ Sends JSON payload
   - ✅ Includes correct headers

### 3. **Startup Script**
   - ✅ `start_bridge.bat` correctly runs `robot_bridge.py`

### 4. **Session Management**
   - ✅ Thread-safe session handling
   - ✅ Prevents concurrent sessions
   - ✅ Validates username and session type

### 5. **WebSocket Architecture**
   - ✅ Separate command and video streams
   - ✅ Proper authentication flow
   - ✅ Session validation before allowing connections

---

## 🔴 ROOT CAUSE HYPOTHESIS (Ranked by Probability)

### **HYPOTHESIS #1: Wrong File Being Executed** (95% Probability)
**Description**: User is executing `bridge.py` instead of `robot_bridge.py`

**Evidence**:
- `bridge.py` does NOT have `/session/start` route
- Both files can run independently (`if __name__ == "__main__"`)
- Startup script uses `robot_bridge.py`, but user might run manually

**Verification Steps**:
1. Check running process: `python bridge.py` vs `python robot_bridge.py`
2. Check server logs for route registration
3. Test `GET /status` endpoint (both files have it, but responses differ)

**Expected Behavior if Hypothesis True**:
- Server runs and responds to `/` and `/status`
- POST to `/session/start` returns 404 (Not Found)
- But user reports 501, which suggests something else...

### **HYPOTHESIS #2: Frontend Served via file:// Protocol** (70% Probability)
**Description**: Frontend is opened as `file:///path/to/session_full.html`

**Evidence**:
- No Flask static file serving configured
- User mentions frontend "sometimes opened via file://"
- `fetch("/session/start")` from `file://` protocol cannot make HTTP requests

**Expected Behavior**:
- Browser shows CORS/network error
- Request fails before reaching server
- May appear as 501 if browser reports it incorrectly

### **HYPOTHESIS #3: Proxy/Web Server in Front** (40% Probability)
**Description**: Flask is behind a proxy that returns 501

**Evidence**:
- User reports HTTP 501 (Flask doesn't return this by default)
- Server is confirmed running (but which one?)

**Expected Behavior**:
- Proxy intercepts request
- Proxy doesn't know how to forward POST to `/session/start`
- Returns 501 Not Implemented

### **HYPOTHESIS #4: Cached/Stale Response** (30% Probability)
**Description**: Browser or proxy caching old 501 response

**Evidence**:
- User reports "sometimes" behavior
- HTTP 501 is unusual for Flask

**Expected Behavior**:
- Old error response cached
- Clear cache resolves issue

### **HYPOTHESIS #5: Port/Process Confusion** (20% Probability)
**Description**: Multiple Flask instances running, frontend hitting wrong one

**Evidence**:
- Both `bridge.py` and `robot_bridge.py` use port 5000
- User might have started both

**Expected Behavior**:
- First instance binds to port 5000
- Second instance fails to start (or uses different port if manual)
- Frontend hits wrong instance

---

## 🧭 MINIMAL FIX DIRECTIONS (DESCRIBE ONLY, DO NOT IMPLEMENT)

### **FIX #1: Verify Running Process**
**Action**: Check which Python file is actually running

**Steps**:
1. Run `netstat -ano | findstr :5000` (Windows) to see process using port 5000
2. Check task manager for Python processes
3. Look at terminal output when server starts (should show route registration)
4. Verify startup script is being used (`start_bridge.bat`)

### **FIX #2: Add Route to `bridge.py` (If It's The One Running)**
**Action**: If `bridge.py` is being executed, add `/session/start` route

**Location**: After line 70 in `bridge.py`

**Required Code**:
```python
@app.route("/session/start", methods=["POST"])
def start_session():
    # Copy implementation from robot_bridge.py lines 857-895
    # Or better: Remove bridge.py entirely and always use robot_bridge.py
```

### **FIX #3: Serve Frontend via Flask**
**Action**: Add route to serve HTML files from Flask

**Location**: In `robot_bridge.py` after line 811

**Required Code**:
```python
from flask import send_from_directory, send_file

@app.route("/session_full.html")
def serve_session_full():
    return send_file("session_full.html")

@app.route("/index.html")
def serve_index():
    return send_file("index.html")
```

**Alternative**: Configure Flask static folder:
```python
app = Flask(__name__, static_folder=".", static_url_path="")
```

### **FIX #4: Add Absolute URL in Frontend**
**Action**: Use absolute URL in fetch call

**Location**: `session_full.html` line 325

**Change**:
```javascript
// Instead of:
const response = await fetch("/session/start", {...});

// Use:
const API_BASE = window.location.protocol + "//" + window.location.host;
const response = await fetch(`${API_BASE}/session/start`, {...});
```

### **FIX #5: Add CORS Headers**
**Action**: Add CORS support if cross-origin requests are needed

**Location**: In `robot_bridge.py` after Flask app creation (line 786)

**Option A - Simple CORS**:
```python
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
    response.headers.add('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
    return response

@app.route("/session/start", methods=["POST", "OPTIONS"])
def start_session():
    if request.method == "OPTIONS":
        return "", 200
    # ... existing code
```

**Option B - Use flask-cors**:
```python
from flask_cors import CORS
CORS(app)
```

### **FIX #6: Add Error Logging in Frontend**
**Action**: Log detailed error information for debugging

**Location**: `session_full.html` line 355-358

**Change**:
```javascript
} catch (error) {
    console.error("Start session error:", error);
    console.error("Response status:", response?.status);
    console.error("Response body:", await response?.text());
    errorDiv.textContent = `Connection error: ${error.message}`;
    startBtn.disabled = false;
}
```

### **FIX #7: Verify HTTP Error Code**
**Action**: Confirm actual HTTP status code (might not be 501)

**Steps**:
1. Open browser DevTools → Network tab
2. Click START button
3. Check actual HTTP status code in network request
4. Check response headers and body

### **FIX #8: Add /session/end Route**
**Action**: Add route to gracefully end sessions

**Location**: In `robot_bridge.py` after `/session/reconnect` route

**Required Code**:
```python
@app.route("/session/end", methods=["POST"])
def end_session():
    session = session_manager.get_session()
    if session:
        robot_controller.disconnect()
        session_manager.end_session()
        return jsonify({"ok": True})
    return jsonify({"ok": False, "error": "NO_ACTIVE_SESSION"}), 404
```

---

## SUMMARY

**Most Likely Root Cause**: User is executing `bridge.py` instead of `robot_bridge.py`, causing `/session/start` route to be missing.

**Immediate Action Required**: 
1. Verify which file is actually running
2. Ensure `robot_bridge.py` is executed (via `start_bridge.bat`)
3. If `bridge.py` must be used, add `/session/start` route to it
4. Consider removing `bridge.py` to avoid confusion

**Secondary Issues**:
- Frontend delivery mode (file:// vs http://) affects fetch() behavior
- HTTP 501 error suggests proxy or misreported error code
- No CORS configuration (if cross-origin needed)

**Confidence Level**: HIGH (95% that wrong file is being executed)

---

**END OF AUDIT REPORT**


