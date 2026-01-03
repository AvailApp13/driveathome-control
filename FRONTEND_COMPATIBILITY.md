# Frontend Compatibility Analysis

## Current Frontend State

After examining `session_full.html` and `script.js`, the frontend currently has:

1. **Command sending placeholder:**
   ```javascript
   function sendCommand(cmd) {
     console.log("SEND:", cmd);
   }
   ```
   - Currently only logs to console
   - **No WebSocket connection implemented yet**

2. **Video placeholder:**
   ```html
   <div class="video">
     <span>Live video stream</span>
   </div>
   ```
   - No video element or WebSocket connection
   - **No video handling code**

3. **Expected command format:**
   ```javascript
   // Movement
   { action: "move", x: 0.5, y: 0.5 }
   
   // Aiming
   { action: "aim", yaw: 0.5, pitch: 0.5 }
   
   // Fire (not yet implemented in frontend)
   { action: "fire" }
   ```

## Required Frontend Changes

The frontend **needs modifications** to connect to the bridge server. Here's what needs to be added:

### 1. WebSocket Command Connection

Add to `session_full.html`:

```javascript
let wsCommand = null;

function connectCommandWebSocket() {
  const wsUrl = `ws://${window.location.hostname}:8765`;
  wsCommand = new WebSocket(wsUrl);
  
  wsCommand.onopen = () => {
    console.log("Command WebSocket connected");
    setLiveState("green");
  };
  
  wsCommand.onerror = (error) => {
    console.error("Command WebSocket error:", error);
    setLiveState("red");
  };
  
  wsCommand.onclose = () => {
    console.log("Command WebSocket closed");
    setLiveState("red");
    // Attempt reconnect after 2 seconds
    setTimeout(connectCommandWebSocket, 2000);
  };
  
  wsCommand.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.error) {
      console.error("Server error:", data.error);
    }
  };
}

// Replace sendCommand function
function sendCommand(cmd) {
  if (wsCommand && wsCommand.readyState === WebSocket.OPEN) {
    wsCommand.send(JSON.stringify(cmd));
  } else {
    console.warn("WebSocket not connected");
  }
}

// Connect on page load
connectCommandWebSocket();
```

### 2. WebSocket Video Connection

Add to `session_full.html`:

```javascript
let wsVideo = null;
let videoElement = null;

function connectVideoWebSocket() {
  const wsUrl = `ws://${window.location.hostname}:8766`;
  wsVideo = new WebSocket(wsUrl);
  
  wsVideo.onopen = () => {
    console.log("Video WebSocket connected");
  };
  
  wsVideo.onmessage = (event) => {
    // Receive JPEG binary frame
    const blob = new Blob([event.data], { type: 'image/jpeg' });
    const url = URL.createObjectURL(blob);
    
    if (!videoElement) {
      // Create img element on first frame
      const videoDiv = document.querySelector('.video');
      videoDiv.innerHTML = '';
      videoElement = document.createElement('img');
      videoElement.style.width = '100%';
      videoElement.style.height = '100%';
      videoElement.style.objectFit = 'contain';
      videoDiv.appendChild(videoElement);
    }
    
    videoElement.src = url;
    // Clean up old blob URL
    if (videoElement.previousUrl) {
      URL.revokeObjectURL(videoElement.previousUrl);
    }
    videoElement.previousUrl = url;
  };
  
  wsVideo.onerror = (error) => {
    console.error("Video WebSocket error:", error);
  };
  
  wsVideo.onclose = () => {
    console.log("Video WebSocket closed");
    // Attempt reconnect after 2 seconds
    setTimeout(connectVideoWebSocket, 2000);
  };
}

// Connect on page load
connectVideoWebSocket();
```

### 3. Session Start Integration

Add session start before connecting WebSockets:

```javascript
async function startSession() {
  const username = prompt("Enter your name:");
  if (!username) return;
  
  const response = await fetch('/session/start', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      username: username,
      session_type: minutes.toString(),
      duration_minutes: minutes
    })
  });
  
  const data = await response.json();
  if (data.ok) {
    // Connect WebSockets after session starts
    connectCommandWebSocket();
    connectVideoWebSocket();
  } else {
    alert(data.error || "Failed to start session");
  }
}

// Call on page load
startSession();
```

## Compatibility Summary

| Component | Current State | Required Changes |
|-----------|---------------|------------------|
| **Command WebSocket** | ❌ Not implemented | ✅ Add WebSocket connection code |
| **Video WebSocket** | ❌ Not implemented | ✅ Add WebSocket connection + img element |
| **Command Format** | ✅ Compatible | ✅ No changes needed |
| **Session Start** | ❌ Not implemented | ✅ Add HTTP API call |

## Recommendation

**The frontend requires modifications** to connect to the bridge server. However, these changes are:
- ✅ **Non-invasive** - Only adding WebSocket connection code
- ✅ **Backward compatible** - Existing UI/UX remains unchanged
- ✅ **Minimal** - ~50 lines of JavaScript code

Would you like me to:
1. **Propose the exact frontend changes** as a patch/diff?
2. **Create a modified version** of `session_full.html` with WebSocket integration?
3. **Wait for approval** before making any frontend changes?

