# Bridge Server Implementation - Clarification Response

## 1. Frontend Compatibility

### Current State

**The existing DriveAtHome frontend CANNOT connect to the bridge server without modifications.**

After examining `session_full.html` and `script.js`:

#### What Exists:
- ✅ Command format is compatible: `{ action: "move", x: 0.5, y: 0.5 }`
- ✅ UI structure is ready (joysticks, buttons, video area)
- ❌ **No WebSocket connection code** - `sendCommand()` only logs to console
- ❌ **No video handling code** - Video area is just a placeholder `<span>`

#### What's Missing:
1. **WebSocket command connection** to `ws://hostname:8765`
2. **WebSocket video connection** to `ws://hostname:8766`
3. **Session start API call** to `/session/start`
4. **Video element** to display JPEG frames

### Required Frontend Changes

**Minimal changes needed (~50 lines of JavaScript):**

1. **Add WebSocket command connection:**
   ```javascript
   const wsCommand = new WebSocket(`ws://${location.hostname}:8765`);
   wsCommand.onopen = () => { /* ... */ };
   wsCommand.onmessage = (event) => { /* ... */ };
   ```

2. **Add WebSocket video connection:**
   ```javascript
   const wsVideo = new WebSocket(`ws://${location.hostname}:8766`);
   wsVideo.onmessage = (event) => {
     // Display JPEG frame from event.data
   };
   ```

3. **Replace `sendCommand()` function:**
   ```javascript
   function sendCommand(cmd) {
     wsCommand.send(JSON.stringify(cmd));
   }
   ```

4. **Add session start:**
   ```javascript
   fetch('/session/start', { method: 'POST', ... });
   ```

### Message Format Compatibility

**Commands (Fully Compatible):**
- ✅ `{ action: "move", x: 0.5, y: 0.5 }` - Matches frontend
- ✅ `{ action: "aim", yaw: 0.5, pitch: 0.5 }` - Matches frontend
- ✅ `{ action: "fire" }` - Compatible (frontend has fire button)

**Server Responses:**
- `{ "ok": true, "action": "move" }` - Success
- `{ "error": "No active session" }` - Error

### Recommendation

**Proposal:** I can create a modified version of `session_full.html` with WebSocket integration that:
- ✅ Maintains all existing UI/UX
- ✅ Adds only WebSocket connection code
- ✅ Preserves all existing functionality
- ✅ Adds session management integration

**Would you like me to:**
1. Create the modified frontend file?
2. Show a diff/patch of changes?
3. Wait for explicit approval before modifying frontend?

---

## 2. Video Delivery to Browser

### Video Format

**Format:** JPEG-encoded frames sent as **WebSocket binary messages**

**Technical Details:**
1. **Source:** Robot camera → SDK (TCP port 40921, H.264 stream)
2. **Decoding:** SDK decodes H.264 to numpy array (RGB, height×width×3)
3. **Encoding:** Server encodes to JPEG (quality 85) using OpenCV
4. **Transmission:** JPEG bytes sent as WebSocket binary frame
5. **Display:** Browser creates Blob URL and displays in `<img>` element

**Code Flow:**
```python
# Server side (robot_bridge.py)
frame = robot.camera.read_video_frame()  # numpy array (RGB)
frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
_, buffer = cv2.imencode('.jpg', frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
await websocket.send(buffer.tobytes())  # Binary WebSocket message
```

```javascript
// Client side (proposed)
wsVideo.onmessage = (event) => {
  const blob = new Blob([event.data], { type: 'image/jpeg' });
  const url = URL.createObjectURL(blob);
  imgElement.src = url;  // Display frame
};
```

### Buffering

**Server-Side Buffering:**
- **Frame queue:** `queue.Queue(maxsize=2)` - **Minimal buffering**
- **Strategy:** "newest" frame only (drops old frames)
- **Behavior:** If queue is full, oldest frame is discarded
- **Purpose:** Prevents frame accumulation, maintains low latency

**Code:**
```python
# robot_bridge.py line 446
self.frame_queue = queue.Queue(maxsize=2)  # Keep only latest frames

# When queue is full, drop oldest frame
try:
    self.frame_queue.put_nowait(frame)
except queue.Full:
    try:
        self.frame_queue.get_nowait()  # Remove old frame
    except queue.Empty:
        pass
    self.frame_queue.put_nowait(frame)  # Add new frame
```

**Client-Side Buffering:**
- **No buffering** - Each frame replaces the previous one immediately
- **Blob URL cleanup** - Previous blob URLs are revoked to prevent memory leaks

### Expected FPS Range

**Server-Side Frame Rate:**
- **Configurable:** `VIDEO_FPS` in config.py (default: 30)
- **Actual rate:** Limited by:
  1. Robot H.264 encoding speed (~20-50ms per frame)
  2. Network transmission (TCP, ~10-50ms)
  3. Server decoding speed (~20-100ms)
  4. JPEG encoding speed (~5-10ms)

**Expected Browser FPS:**
- **Target:** 15-30 FPS (depending on network and processing)
- **Minimum:** ~10 FPS (under poor network conditions)
- **Maximum:** ~30 FPS (optimal conditions)

**Factors Affecting FPS:**
1. **Network latency** - Higher latency = lower effective FPS
2. **Network bandwidth** - JPEG frames ~50-200KB each
3. **Browser performance** - Image decoding and rendering
4. **Robot encoding** - H.264 encoding speed (fixed by robot)

**Optimization Options:**
- Lower resolution (360p) → Faster encoding → Higher FPS
- Lower JPEG quality → Smaller frames → Higher FPS
- Adjust `VIDEO_FPS` in config → Control frame rate

---

## 3. Connection Safety

### Concurrent WebSocket Access

**Current Implementation:**

#### Command WebSocket (`ws://hostname:8765`)

**Protection Level:** ✅ **Session-based enforcement**

```python
async def _process_command(self, websocket, data):
    session = self.session_manager.get_session()
    
    if not session:
        await websocket.send(json.dumps({"error": "No active session"}))
        return
    # ... process command
```

**Behavior:**
- ✅ Multiple clients can connect to command WebSocket
- ✅ Commands are **rejected** if no active session exists
- ✅ Commands are **rejected** if session expired
- ⚠️ **Issue:** Multiple clients with active session can send commands simultaneously

**Current Gap:** If two clients connect during an active session, **both can send commands** (no per-connection session validation).

#### Video WebSocket (`ws://hostname:8766`)

**Protection Level:** ⚠️ **No session validation**

```python
async def handle_video(self, websocket, path):
    self.active_connections.add(websocket)
    # No session check - any client can connect
```

**Behavior:**
- ⚠️ **Any client can connect** to video WebSocket
- ⚠️ **No session validation**
- ⚠️ Multiple clients can receive video stream simultaneously

### Single-Session / Busy-State Enforcement

**Session Management Level:** ✅ **Enforced at HTTP API level**

```python
@app.route("/session/start", methods=["POST"])
def start_session():
    if session_manager.is_busy():
        return jsonify({
            "ok": False,
            "error": "ROBOT_BUSY",
            "remaining_seconds": remaining
        }), 403
    # ... start session
```

**Enforcement Points:**
- ✅ **HTTP `/session/start`** - Prevents starting new session if busy
- ✅ **Session timer** - Automatically ends expired sessions
- ⚠️ **WebSocket level** - Not fully enforced (see gaps above)

### Identified Gaps

1. **Command WebSocket:** Multiple clients can send commands if session exists
2. **Video WebSocket:** No session validation at all
3. **No username verification** at WebSocket connection level

### Recommended Fixes

**Option 1: Add Session Validation to WebSocket Handlers**

```python
async def handle_command(self, websocket, path):
    # Wait for session info in first message
    first_message = await websocket.recv()
    data = json.loads(first_message)
    
    if data.get("type") == "auth":
        username = data.get("username")
        session = self.session_manager.get_session()
        
        if not session or session.username != username:
            await websocket.send(json.dumps({"error": "Unauthorized"}))
            await websocket.close()
            return
    
    # Continue with normal command handling
    async for message in websocket:
        # ... process commands
```

**Option 2: Token-Based Authentication**

- Generate session token on `/session/start`
- Require token in WebSocket connection
- Validate token before processing commands/video

**Option 3: Single WebSocket Connection Per Session**

- Track active WebSocket connections per session
- Reject new connections if session already has active connection
- Allow reconnection with same username

### Current Safety Status

| Protection | HTTP API | Command WS | Video WS |
|------------|----------|------------|----------|
| **Session Start** | ✅ Enforced | N/A | N/A |
| **Busy State** | ✅ Enforced | ⚠️ Partial | ❌ Not enforced |
| **Username Check** | ✅ Enforced | ❌ Not enforced | ❌ Not enforced |
| **Concurrent Access** | ✅ Prevented | ⚠️ Allowed | ⚠️ Allowed |

### Recommendation

**Before physical testing, I recommend:**

1. **Add session validation to video WebSocket:**
   - Check for active session before streaming
   - Reject connections if no session or session expired

2. **Add username verification to command WebSocket:**
   - Require username in connection handshake
   - Verify username matches active session

3. **Add connection tracking:**
   - Track active WebSocket connections per session
   - Optionally limit to one connection per session type

**Would you like me to:**
1. Implement these safety improvements before testing?
2. Create a patch with the fixes?
3. Proceed with testing and fix issues as they arise?

---

## Summary

### 1. Frontend Compatibility
- ❌ **Frontend needs modifications** (~50 lines of JavaScript)
- ✅ **Command format is compatible**
- ✅ **Changes are minimal and non-invasive**

### 2. Video Delivery
- ✅ **Format:** JPEG frames via WebSocket binary
- ✅ **Buffering:** Minimal (queue of 2 frames, drops old frames)
- ✅ **FPS:** 15-30 FPS expected in browser

### 3. Connection Safety
- ✅ **Session start:** Enforced at HTTP level
- ⚠️ **WebSocket level:** Needs improvement
- ⚠️ **Concurrent access:** Partially protected

---

## Next Steps

**Option A: Implement Safety Improvements First**
- Add session validation to WebSocket handlers
- Add username verification
- Test with improved safety

**Option B: Proceed to Testing**
- Test current implementation
- Fix issues as they arise
- Iterate based on findings

**Option C: Frontend Integration First**
- Create modified frontend with WebSocket code
- Test end-to-end
- Add safety improvements based on testing

**Which approach would you prefer?**

