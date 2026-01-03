# DriveAtHome — Current State Audit (Read-Only)

**Date**: 2024  
**Mode**: READ-ONLY (No changes made)  
**Context**: Frontend on port 8080, Flask API on port 5000

---

## ✅ WHAT IS CONFIRMED WORKING

### 1. Backend Flask Routes (robot_bridge.py)

**File**: `robot_bridge.py`  
**Status**: ✅ Routes are correctly defined

**Registered Routes**:
- `GET /` (line 809-811) → Returns "DriveAtHome bridge is running"
- `GET /status` (line 814-823) → Returns JSON status
- `POST /promo` (line 826-854) → Handles promo code validation
- **`POST /session/start`** (line 857-895) → **Session start endpoint** ✅
- `GET /session/status` (line 898-915) → Get session status
- `POST /session/reconnect` (line 918-940) → Reconnect to session

**HTTP Methods**:
- `/session/start` accepts **POST** only (line 857: `methods=["POST"]`)
- All other routes use appropriate methods

**Route Handler Logic** (lines 857-895):
- Validates `username` (non-empty)
- Validates `session_type` against `config.SESSION_TYPES`
- Validates `duration_minutes > 0`
- Checks robot availability
- Returns JSON responses with proper status codes

### 2. Backend Port Configuration

**File**: `config.py`  
**Status**: ✅ Correctly configured

- **HTTP_PORT**: 5000 (line 69, default from `HTTP_PORT` env var or "5000")
- **WS_PORT**: 8765 (line 73, default from `WS_PORT` env var or "8765")
- **WS_VIDEO_PORT**: 8766 (line 78, default from `WS_VIDEO_PORT` env var or "8766")
- **HTTP_HOST**: "0.0.0.0" (line 68, binds to all interfaces)

**Flask Server Startup** (robot_bridge.py line 1029-1030):
```python
logger.info(f"Flask HTTP server starting on http://{config.HTTP_HOST}:{config.HTTP_PORT}")
app.run(host=config.HTTP_HOST, port=config.HTTP_PORT, debug=False)
```
- Uses `config.HTTP_HOST` and `config.HTTP_PORT` correctly
- Should bind to `0.0.0.0:5000` when started

### 3. WebSocket Server Configuration

**File**: `robot_bridge.py`  
**Status**: ✅ Correctly configured

**WebSocket Servers** (lines 978-989):
- Command server: `ws://0.0.0.0:8765` (line 981-982)
- Video server: `ws://0.0.0.0:8766` (line 985-986)

**Startup** (lines 1021-1026):
- Started in background thread (line 1022)
- Waits 1 second before starting Flask (line 1026)

### 4. RoboMaster SDK Availability Check

**File**: `robot_bridge.py`  
**Status**: ✅ Properly handled

**Import Check** (lines 26-39):
- Tries to import `robomaster`, `robot`, `camera`, `blaster`
- Sets `SDK_AVAILABLE` flag
- Handles ImportError gracefully

**Startup Validation** (lines 1009-1011):
- Exits with error if SDK not available
- Logs error message

### 5. Frontend Request Format

**File**: `session_full.html`  
**Status**: ✅ Correct format

**Request Code** (lines 325-335):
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
- ✅ URL Path: `/session/start` (matches backend route)
- ✅ Headers: `Content-Type: application/json` (required for Flask)
- ✅ Payload: Matches backend expectations exactly

---

## ❌ WHAT IS CONFIRMED NOT WORKING

### 1. Frontend Request Routing (CRITICAL)

**File**: `session_full.html` line 325  
**Issue**: Relative URL resolves to wrong server

**Problem**:
- Frontend uses **relative URL**: `fetch("/session/start", ...)`
- If frontend is served from `http://localhost:8080/session_full.html`
- Then `fetch("/session/start")` resolves to `http://localhost:8080/session/start`
- **This goes to the static HTTP server (port 8080), NOT Flask (port 5000)**

**Evidence**:
- No absolute URL in frontend code
- No port specification in fetch() call
- Relative URLs resolve against the page's origin (browser standard behavior)

**Result**: POST request goes to wrong port → HTTP 501 "Unsupported method" (static server doesn't handle POST)

### 2. HTTP 501 Error Source

**Error**: HTTP 501 "Unsupported method (POST)"

**Cause**: Static HTTP server (port 8080) receiving POST request

**Explanation**:
- Static HTTP servers (e.g., `python -m http.server 8080`) typically only handle GET/HEAD requests
- POST requests to static servers return HTTP 501 "Not Implemented" or HTTP 405 "Method Not Allowed"
- Frontend request `POST /session/start` goes to port 8080 (static server) instead of port 5000 (Flask API)

**Technical Details**:
- Browser resolves relative URLs against current page origin
- Page origin = `http://localhost:8080`
- Request URL = `http://localhost:8080/session/start`
- Static server cannot handle POST → 501 error

### 3. Error Handling Masks Real Issue

**File**: `session_full.html` line 355-358  
**Issue**: Generic error message hides actual problem

**Code**:
```javascript
} catch (error) {
  errorDiv.textContent = "Connection error. Please try again.";
  startBtn.disabled = false;
}
```

**Problem**:
- Catches all errors (network, parse, etc.)
- Doesn't log error details
- Doesn't check HTTP status code
- User sees generic message instead of "501 Unsupported method" or "Wrong server"

---

## ⚠️ WHAT IS MISCONFIGURED (But Exists)

### 1. Port Separation Not Reflected in Frontend

**Architecture**:
- Port 8080 = Static frontend server
- Port 5000 = Flask API server

**Frontend Code**: Uses relative URLs, assumes same origin

**Impact**: Frontend cannot reach Flask API on different port without absolute URLs or proxy

### 2. No CORS Configuration

**File**: `robot_bridge.py`  
**Status**: ⚠️ Missing CORS headers

**Current State**: No CORS middleware or headers configured

**Impact**: 
- If frontend (port 8080) tries to use absolute URL `http://localhost:5000/session/start`
- Browser will block request due to CORS policy (cross-origin request)
- Would need CORS headers in Flask response

**Note**: Currently not relevant because frontend uses relative URL (goes to wrong server anyway)

### 3. No Flask Static File Serving

**File**: `robot_bridge.py`  
**Status**: ⚠️ No routes to serve HTML files

**Current State**: Flask app has no routes for `index.html`, `session_full.html`, etc.

**Impact**: 
- Frontend must be served by external HTTP server (port 8080)
- This is intentional based on architecture, but creates cross-origin issue

---

## ⛔ WHAT IS NOT USED OR IGNORED

### 1. bridge.py File

**File**: `bridge.py`  
**Status**: ⛔ NOT USED (should not be executed)

**Routes**: Only `/`, `/status`, `/promo` (no `/session/start`)

**Risk**: If accidentally executed, Flask would run but `/session/start` would return 404

**Startup Script**: `start_bridge.bat` correctly runs `robot_bridge.py`, not `bridge.py`

### 2. Absolute URLs in Frontend

**Status**: ⛔ NOT USED

**Impact**: Frontend cannot target Flask API on different port

### 3. CORS Headers

**Status**: ⛔ NOT CONFIGURED

**Impact**: Cross-origin requests from port 8080 to port 5000 would be blocked (if absolute URLs used)

---

## ERROR ANALYSIS

### Error #1: HTTP 501 "Unsupported method (POST)"

**Type**: Deployment / Serving Issue

**Root Cause**: Request routing mismatch

**Flow**:
1. User opens `http://localhost:8080/session_full.html` (static server)
2. Clicks START button
3. JavaScript executes: `fetch("/session/start", {method: "POST", ...})`
4. Browser resolves relative URL: `http://localhost:8080/session/start`
5. Request goes to static HTTP server on port 8080
6. Static server doesn't support POST method
7. Server returns HTTP 501 "Not Implemented" or HTTP 405 "Method Not Allowed"
8. Frontend catch block shows generic "Connection error" message

**Technical Details**:
- Browser standard: Relative URLs resolve against current page origin
- Page origin = `http://localhost:8080`
- Request target = `http://localhost:8080/session/start` (wrong server)
- Should be = `http://localhost:5000/session/start` (Flask API)

**Is it Backend Logic?**: ❌ No, backend route is correct
**Is it Frontend Logic?**: ⚠️ Partially, relative URL is the issue
**Is it Deployment?**: ✅ Yes, port separation not handled
**Is it Browser Security?**: ❌ No, standard URL resolution

### Error #2: "Connection error. Please try again."

**Type**: Frontend Logic (Error Handling)

**Root Cause**: Generic catch-all error handler

**Flow**:
1. `fetch()` request fails (HTTP 501, network error, CORS, etc.)
2. Exception thrown (could be TypeError, Response error, etc.)
3. Catch block catches all exceptions
4. Shows generic message: "Connection error. Please try again."
5. Doesn't reveal actual HTTP status or error type

**Is it Backend Logic?**: ❌ No
**Is it Frontend Logic?**: ✅ Yes, poor error handling
**Is it Deployment?**: ⚠️ Partially, error is deployment-related but handling is frontend
**Is it Browser Security?**: ❌ No

---

## NETWORK / PORT LOGIC ANALYSIS

### Separation of Responsibilities

**Intended Architecture**:
- Port 8080 = Static frontend server (HTML/CSS/JS files)
- Port 5000 = Flask API server (JSON endpoints)

**Current Implementation**:
- ✅ Flask API correctly bound to port 5000 (config.py line 69, robot_bridge.py line 1030)
- ✅ Static server runs on port 8080 (external, not in codebase)
- ❌ Frontend code doesn't account for port separation (uses relative URLs)

### Incorrect Routing Detection

**Problem**: POST request goes to static server instead of Flask API

**Evidence**:
- Frontend: `fetch("/session/start")` (relative URL)
- If page = `http://localhost:8080/session_full.html`
- Then request = `http://localhost:8080/session/start` (static server)
- Should be = `http://localhost:5000/session/start` (Flask API)

**Result**: Static server receives POST → HTTP 501 error

---

## FINAL VERDICT

### SINGLE MAIN BLOCKING ISSUE

**Frontend Request Routing Mismatch**

The frontend uses a relative URL (`/session/start`) which resolves to the same origin as the page. Since the frontend is served from port 8080 (static HTTP server) but the Flask API runs on port 5000, the POST request goes to the wrong server.

**Specific Issue**:
- **File**: `session_full.html` line 325
- **Code**: `fetch("/session/start", {method: "POST", ...})`
- **Problem**: Relative URL resolves to `http://localhost:8080/session/start` instead of `http://localhost:5000/session/start`
- **Result**: Static HTTP server (port 8080) receives POST request → HTTP 501 "Unsupported method"

**Why This Blocks the System**:
1. POST request never reaches Flask API (port 5000)
2. Static server cannot handle POST requests
3. User sees generic error message
4. Session cannot start

**What Needs to Change** (for reference, not implementation):
- Option A: Use absolute URL in frontend: `fetch("http://localhost:5000/session/start", ...)` (requires CORS)
- Option B: Add reverse proxy to route `/session/*` from port 8080 to port 5000
- Option C: Serve frontend from Flask (same origin, no CORS needed)
- Option D: Use relative URLs but ensure frontend and API are on same port

**All Other Components**: ✅ Working correctly
- Backend routes are properly defined
- Ports are correctly configured
- Request format matches backend expectations
- SDK handling is correct
- WebSocket servers are configured correctly

---

**END OF AUDIT REPORT**


