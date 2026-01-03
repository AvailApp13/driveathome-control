# DriveAtHome — Focused Read-Only Audit Report

**Date**: 2024  
**Mode**: READ-ONLY (No changes made)  
**Goal**: Identify exact errors preventing POST /session/start from working

---

## A) WHAT IS CORRECT vs WHAT IS BROKEN

### ✅ WHAT IS CORRECT

1. **Route Definition in `robot_bridge.py`**
   - `/session/start` route exists at line 857
   - Uses `methods=["POST"]` correctly
   - Handler function `start_session()` properly validates input
   - Returns appropriate JSON responses

2. **Startup Script (`start_bridge.bat`)**
   - Correctly executes `python robot_bridge.py` (line 47)
   - Activates virtual environment if present
   - Checks for dependencies

3. **Frontend Request Format (`session_full.html`)**
   - Uses POST method (line 326)
   - Sends JSON payload with correct structure (line 330-334)
   - Includes `Content-Type: application/json` header (line 327-329)
   - URL path `/session/start` matches backend route

4. **Dependencies in `requirements.txt`**
   - Lists `Flask>=2.3.0` (required, used in robot_bridge.py line 51)
   - Lists `websockets>=11.0.0` (required, used in robot_bridge.py line 43)
   - Lists `opencv-python>=4.8.0` (required for video encoding, used conditionally at line 712)
   - Lists `numpy>=1.24.0` (required for video processing, used at line 713)

### ❌ WHAT IS BROKEN

1. **CRITICAL: Missing Route in `bridge.py`**
   - `bridge.py` does NOT define `/session/start` route
   - Only defines: `/`, `/status`, `/promo`
   - If `bridge.py` runs instead of `robot_bridge.py`, POST /session/start returns 404 Not Found

2. **Port 5000 Collision Risk**
   - Both `bridge.py` (line 121) and `robot_bridge.py` (line 1030 via config) use port 5000
   - If `bridge.py` starts first, it occupies port 5000
   - `robot_bridge.py` would then fail to bind (or run on different port if user manually specifies)

3. **Frontend Delivery Mode**
   - No Flask route serves HTML files
   - Frontend must be opened via `file://` or external HTTP server
   - `fetch("/session/start")` from `file://` protocol **CANNOT** make HTTP requests (browser security restriction)

4. **Error Message Location**
   - "Connection error. Please try again." appears at `session_full.html` line 356
   - This is a generic catch-all error handler
   - Doesn't reveal actual HTTP status code or error details

5. **Missing Dependency Check**
   - `requirements.txt` does NOT list `robomaster` package (SDK must be installed separately)
   - `robot_bridge.py` handles missing SDK gracefully (lines 26-39), but it's not in requirements.txt
   - `requirements.txt` comment says "Install from official DJI SDK package" but doesn't enforce it

---

## B) BACKEND FILE REQUIREMENTS

### ✅ MUST BE RUN: `robot_bridge.py`

**Reason**: Only this file defines the `/session/start` route.

**Route Definition**: Line 857
```python
@app.route("/session/start", methods=["POST"])
def start_session():
```

**Startup Command**: 
- Use `start_bridge.bat` (recommended)
- Or manually: `python robot_bridge.py`

**Entry Point**: Line 997 (`if __name__ == "__main__":`)

### ❌ MUST NOT BE RUN: `bridge.py`

**Reason**: Does NOT define `/session/start` route.

**Routes It Defines** (lines 29, 34, 42):
- `GET /`
- `GET /status`
- `POST /promo`

**Impact If Run**: 
- Server starts successfully on port 5000
- `/` and `/status` endpoints work
- POST `/session/start` returns **404 Not Found** (route doesn't exist)

**Entry Point**: Line 115 (`if __name__ == "__main__":`)

**Risk**: User might accidentally run `python bridge.py` manually, bypassing `start_bridge.bat`

---

## C) DETAILED FINDINGS BY TASK

### 1) BACKEND ROUTE VERIFICATION

**File**: `robot_bridge.py`  
**Line**: 857-895  
**Route**: `POST /session/start`  
**Status**: ✅ EXISTS

**Expected Payload**:
```json
{
  "username": "string (required, non-empty)",
  "session_type": "5" | "10" | "promo",
  "duration_minutes": number (required, > 0)
}
```

**Validation** (lines 860-875):
- Checks for `username` (non-empty after strip)
- Validates `session_type` against `config.SESSION_TYPES`
- Validates `duration_minutes > 0`
- Checks if robot is busy via `session_manager.is_busy()`
- Attempts robot connection if not connected

**Response Codes**:
- `200 OK`: `{"ok": True, "username": "..."}`
- `400 Bad Request`: Missing/invalid data
- `403 Forbidden`: Robot busy
- `500 Internal Server Error`: Robot connection failed

**File**: `bridge.py`  
**Route**: `POST /session/start`  
**Status**: ❌ DOES NOT EXIST

**Routes in bridge.py**:
- Line 29: `GET /`
- Line 34: `GET /status`
- Line 42: `POST /promo`

**Conclusion**: `bridge.py` cannot serve `/session/start` requests.

---

### 2) BACKEND STARTUP VALIDATION

**File**: `start_bridge.bat`  
**Line**: 47  
**Command**: `python robot_bridge.py`  
**Status**: ✅ CORRECT

**Verification Steps**:
1. Script activates venv if present (line 22-25)
2. Checks for robomaster SDK (line 28-33)
3. Installs dependencies if websockets missing (line 36-41)
4. **Executes `python robot_bridge.py`** (line 47)

**Port 5000 Binding**:
- `bridge.py` line 121: `app.run(host="0.0.0.0", port=5000)`
- `robot_bridge.py` line 1030: `app.run(host=config.HTTP_HOST, port=config.HTTP_PORT)`
- `config.py` line 69: `HTTP_PORT = int(os.getenv("HTTP_PORT", "5000"))`

**Collision Scenario**:
- If user runs `python bridge.py` manually, it binds to port 5000
- Then `start_bridge.bat` tries to run `robot_bridge.py` → Port 5000 already in use
- Result: `robot_bridge.py` fails to start OR user stops `bridge.py` and then `robot_bridge.py` works

**Conclusion**: Startup script is correct, but manual execution of `bridge.py` can interfere.

---

### 3) DEPENDENCY CHECK

**File**: `requirements.txt`

**Listed Dependencies**:
- `websockets>=11.0.0` ✅ (used in robot_bridge.py line 43)
- `Flask>=2.3.0` ✅ (used in robot_bridge.py line 51)
- `opencv-python>=4.8.0` ✅ (used conditionally in robot_bridge.py line 712)
- `numpy>=1.24.0` ✅ (used in robot_bridge.py line 713)

**Missing from requirements.txt**:
- `robomaster` SDK package (handled separately, see line 4-5 comment)
- Code handles missing SDK gracefully (robot_bridge.py lines 26-39)

**Imports in `robot_bridge.py`**:
- Line 13-23: Standard library (json, os, sys, time, threading, asyncio, logging, queue, datetime, typing, pathlib) ✅
- Line 27-30: `robomaster` (optional, checked via try/except) ⚠️
- Line 43-44: `websockets` (required, checked via try/except) ✅
- Line 51: `flask` (required) ✅
- Line 54: `config` (local module) ✅
- Line 712-713: `cv2`, `numpy` (imported conditionally inside function) ✅

**Is `pip install -r requirements.txt` sufficient?**

**Answer**: **PARTIALLY YES** for Flask/WebSocket/OpenCV dependencies.

**BUT**:
- `robomaster` SDK must be installed separately (from DJI package)
- If SDK missing, `robot_bridge.py` exits with error (line 1009-1011)
- Code checks `SDK_AVAILABLE` flag and exits if False

**Conclusion**: Running `pip install -r requirements.txt` installs all pip-installable dependencies. However, the RoboMaster SDK must be installed separately, and the code will exit if it's not found.

---

### 4) FRONTEND → BACKEND CONNECTION

**File**: `session_full.html`  
**Lines**: 324-335

**Request Code**:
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

1. **Request URL**: `/session/start` (relative path)
   - ✅ Matches backend route in `robot_bridge.py` line 857
   - ⚠️ Resolves relative to current page origin
   - ❌ If page opened via `file://`, resolves to `file:///session/start` → **FAILS**

2. **HTTP Method**: `POST`
   - ✅ Matches backend route `methods=["POST"]`

3. **Headers**: `Content-Type: application/json`
   - ✅ Required for Flask to parse `request.get_json()`

4. **Payload Format**:
   ```json
   {
     "username": "string",
     "session_type": "5" | "10",  // string representation of number
     "duration_minutes": number
   }
   ```
   - ✅ Backend expects exactly these fields (robot_bridge.py lines 864-866)
   - ✅ `username` must be non-empty (validated at line 868)
   - ✅ `session_type` must be in `config.SESSION_TYPES` (validated at line 871)
   - ✅ `duration_minutes` must be > 0 (validated at line 874)

**Additional Files**:

- `script.js`: Does NOT call `/session/start`
  - Only has `startSession(minutes)` function that redirects to `session_full.html`
  - Only has `applyPromoCode()` that calls `POST /promo` (line 52)

- `session.html`: Does NOT call `/session/start`
  - Only displays timer and placeholder UI
  - No fetch() calls present

**Conclusion**: Frontend request format matches backend exactly. The only issue is URL resolution when page is opened via `file://` protocol.

---

### 5) FRONTEND DELIVERY MODE

**Current State**:
- No Flask route serves HTML files
- No `static_folder` configured to serve root directory files
- Frontend files must be opened directly or via external HTTP server

**Browser + Fetch Rules**:

**Rule #1: `fetch()` with relative URL resolves against page origin**
- If page URL is `http://127.0.0.1:5000/session_full.html`, then `fetch("/session/start")` → `http://127.0.0.1:5000/session/start` ✅
- If page URL is `file:///C:/path/to/session_full.html`, then `fetch("/session/start")` → `file:///session/start` ❌ (not a valid HTTP URL)

**Rule #2: `file://` protocol cannot make HTTP requests**
- Browsers block cross-protocol requests for security
- `file://` → `http://` requests are blocked by browser
- Error: "TypeError: Failed to fetch" or network error

**Rule #3: CORS only applies to cross-origin HTTP requests**
- If page and API are same origin (both `http://127.0.0.1:5000`), CORS is not needed
- If page is `file://` and API is `http://`, browser blocks before CORS even matters

**Is file:// Breaking the System?**

**Answer**: **YES, if frontend is opened via `file://` protocol.**

**Evidence**:
- `fetch("/session/start")` is a relative URL
- From `file://` origin, it cannot resolve to `http://127.0.0.1:5000/session/start`
- Browser blocks the request
- User sees "Connection error. Please try again." (session_full.html line 356)

**Is HTTP Server Mandatory?**

**Answer**: **YES, for fetch() to work.**

**Options**:
1. **Serve via Flask** (recommended): Add routes to serve HTML files
2. **Serve via external HTTP server**: `python -m http.server 8000` (then access via `http://localhost:8000`)
3. **Use absolute URL in frontend**: Change `fetch("/session/start")` to `fetch("http://127.0.0.1:5000/session/start")` (only works if API server is always at that address)

**Current Workaround**:
- User must open frontend via HTTP (not `file://`)
- If using external HTTP server on different port, CORS headers needed
- If serving via Flask on same port, no CORS needed

---

### 6) ERROR SOURCE ANALYSIS

**Error Message**: "Connection error. Please try again."  
**Location**: `session_full.html` line 356  
**Context**: Generic catch-all error handler

**Code**:
```javascript
} catch (error) {
  errorDiv.textContent = "Connection error. Please try again.";
  startBtn.disabled = false;
}
```

**Possible Technical Causes**:

**Cause #1: Route Not Found (404)**
- **If**: `bridge.py` is running instead of `robot_bridge.py`
- **Then**: Flask returns 404 Not Found for `/session/start`
- **Result**: `fetch()` succeeds (HTTP request completes), but `response.ok` is false
- **Current Code**: Doesn't check `response.ok` before calling `response.json()`
- **Actual Error**: `response.json()` might succeed with error JSON, OR throw error if response is HTML 404 page
- **User Sees**: Generic "Connection error" message

**Cause #2: Network Error (file:// protocol)**
- **If**: Frontend opened via `file://`
- **Then**: Browser blocks `fetch("/session/start")` before request is sent
- **Result**: `fetch()` throws TypeError: Failed to fetch
- **Current Code**: Catch block catches this error
- **User Sees**: Generic "Connection error" message

**Cause #3: CORS Error (if cross-origin)**
- **If**: Frontend served from different origin (e.g., `http://localhost:8000`) and backend at `http://127.0.0.1:5000`
- **Then**: Browser blocks request (no CORS headers)
- **Result**: `fetch()` throws network error
- **Current Code**: Catch block catches this error
- **User Sees**: Generic "Connection error" message

**Cause #4: Server Not Running**
- **If**: Flask server not started or crashed
- **Then**: `fetch()` fails with network error (ECONNREFUSED)
- **Result**: `fetch()` throws network error
- **Current Code**: Catch block catches this error
- **User Sees**: Generic "Connection error" message

**Cause #5: Wrong HTTP Status (e.g., 501)**
- **If**: Proxy or web server returns 501 Not Implemented
- **Then**: `fetch()` succeeds (HTTP request completes), but status is 501
- **Result**: `response.ok` is false
- **Current Code**: Doesn't check `response.ok` before parsing JSON
- **Actual Error**: `response.json()` might fail if 501 response is HTML/text
- **User Sees**: Generic "Connection error" message

**Code-Based Conclusion**:

The error message "Connection error. Please try again." is a **generic catch-all** that hides the actual error. The code at `session_full.html` lines 337-343 checks `data.ok` but only for successful fetch() calls. If `fetch()` itself throws an exception, it falls into the catch block and shows the generic message.

**Most Likely Technical Causes** (in order of probability):

1. **Wrong backend file running** (`bridge.py` instead of `robot_bridge.py`) → 404 Not Found
2. **Frontend opened via `file://`** → Network error (browser blocks request)
3. **Server not running** → Network error (ECONNREFUSED)
4. **CORS issue** (if cross-origin) → Network error (browser blocks request)

---

## D) MINIMAL FIXES NEEDED (If Requested)

### FIX #1: Verify Running Process

**Action**: Check which Python process is using port 5000

**Windows Command**:
```powershell
netstat -ano | findstr :5000
```

**Then check Task Manager** for Python.exe processes to see which file is running.

---

### FIX #2: Add Route to bridge.py (If It Must Exist)

**File**: `bridge.py`  
**Location**: After line 70

**Code to Add**:
```python
@app.route("/session/start", methods=["POST"])
def start_session():
    # Copy entire implementation from robot_bridge.py lines 857-895
    # OR redirect users to use robot_bridge.py instead
```

**Recommendation**: **Do NOT fix this.** Instead, remove `bridge.py` or rename it to avoid confusion.

---

### FIX #3: Serve Frontend via Flask

**File**: `robot_bridge.py`  
**Location**: After line 811 (after `@app.route("/")` handler)

**Code to Add**:
```python
from flask import send_file

@app.route("/session_full.html")
def serve_session_full():
    return send_file("session_full.html")

@app.route("/index.html")
def serve_index():
    return send_file("index.html")
```

**Alternative**: Configure Flask static folder (line 786):
```python
app = Flask(__name__, static_folder=".", static_url_path="")
```

---

### FIX #4: Improve Error Handling in Frontend

**File**: `session_full.html`  
**Location**: Replace lines 324-358

**Improved Code**:
```javascript
try {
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
  
  // Check if response is ok
  if (!response.ok) {
    const errorText = await response.text();
    errorDiv.textContent = `Server error (${response.status}): ${errorText}`;
    startBtn.disabled = false;
    return;
  }
  
  const data = await response.json();
  
  if (!data.ok) {
    errorDiv.textContent = data.error || "Failed to start session";
    startBtn.disabled = false;
    return;
  }
  
  // Success - hide START screen, show control UI
  document.getElementById("start-screen").style.display = "none";
  document.getElementById("control-ui").style.display = "block";
  
  // Initialize joysticks
  if (!joysticksInitialized) {
    initializeJoysticks();
    joysticksInitialized = true;
  }
  
} catch (error) {
  console.error("Start session error:", error);
  errorDiv.textContent = `Connection error: ${error.message}. Make sure server is running and page is opened via HTTP (not file://).`;
  startBtn.disabled = false;
}
```

---

## FINAL VERDICT

**"After steps X and Y, POST /session/start must work."**

**STEP X: Ensure `robot_bridge.py` is Running**
- Use `start_bridge.bat` (recommended)
- OR manually run: `python robot_bridge.py`
- Verify server logs show "Flask HTTP server starting on http://0.0.0.0:5000"
- **DO NOT** run `python bridge.py` (it lacks `/session/start` route)

**STEP Y: Open Frontend via HTTP (Not file://)**
- Option A: Add Flask routes to serve HTML files (see FIX #3)
- Option B: Use external HTTP server: `python -m http.server 8000` (then access via `http://localhost:8000/index.html`)
- Option C: If using external server on different port, add CORS headers to backend

**After these steps, POST /session/start must work.**

**Verification**:
1. Server running: `curl http://127.0.0.1:5000/status` should return JSON
2. Route exists: Server logs should show route registration (Flask logs routes on startup)
3. Frontend accessible: Open `http://127.0.0.1:5000/session_full.html` (or via external server)
4. Request succeeds: Browser DevTools → Network tab → Click START → See POST /session/start → Status 200

---

**END OF AUDIT REPORT**


