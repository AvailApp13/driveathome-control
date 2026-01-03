"""
DriveAtHome Robot Bridge Server

Integrates RoboMaster SDK with WebSocket frontend for remote robot control.
Handles sessions, video streaming, and command translation.

Network constraints (from SDK analysis):
- Video stream: TCP on port 40921 (FIXED by SDK)
- Command port: 20020 (FIXED by SDK)
- Command protocol: TCP or UDP (configurable)
"""

import json
import os
import sys
import time
import threading
import asyncio
import logging
import queue
import traceback
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path

# RoboMaster SDK imports
try:
    import robomaster
    import robomaster.config
    from robomaster import robot
    from robomaster import camera
    from robomaster import blaster
    SDK_AVAILABLE = True
except ImportError:
    try:
        import robomaster
        import robomaster.config
        SDK_AVAILABLE = True
        print("INFO: RoboMaster SDK loaded via PYTHONPATH")
    except Exception:
        SDK_AVAILABLE = False
        print("WARNING: RoboMaster SDK not found (pip or local)")

# WebSocket imports
try:
    import websockets
    from websockets.server import serve
    WS_AVAILABLE = True
except ImportError:
    WS_AVAILABLE = False
    print("WARNING: websockets not found. Install with: pip install websockets")

# Flask imports
from flask import Flask, request, jsonify
from flask_cors import CORS

# Configuration
import config

# ===============================
# LOGGING SETUP
# ===============================

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        *([logging.FileHandler(config.LOG_FILE)] if config.LOG_FILE else [])
    ]
)
logger = logging.getLogger(__name__)

# ===============================
# SESSION MANAGEMENT
# ===============================

class Session:
    """Manages a single user session"""
    
    def __init__(self, username: str, session_type: str, duration_minutes: int):
        self.username = username
        self.session_type = session_type
        self.duration_seconds = duration_minutes * 60
        self.start_time = time.time()
        self.end_time = self.start_time + self.duration_seconds
        self.connected = True
        self.connection_lost = False
        self.connection_lost_time = None
        self.last_activity = time.time()
        
    @property
    def remaining_seconds(self) -> float:
        """Calculate remaining time (frozen if connection lost)"""
        if self.connection_lost:
            # Timer is frozen during connection loss
            return self.end_time - self.connection_lost_time
        return max(0, self.end_time - time.time())
    
    @property
    def is_active(self) -> bool:
        """Check if session is still active"""
        return self.remaining_seconds > 0
    
    def freeze_timer(self):
        """Freeze timer when connection is lost"""
        if not self.connection_lost:
            self.connection_lost = True
            self.connection_lost_time = time.time()
            logger.info(f"Session {self.username}: Timer frozen due to connection loss")
    
    def resume_timer(self):
        """Resume timer when connection is restored"""
        if self.connection_lost:
            # Adjust end_time to account for frozen time
            frozen_duration = time.time() - self.connection_lost_time
            self.end_time += frozen_duration
            self.connection_lost = False
            self.connection_lost_time = None
            logger.info(f"Session {self.username}: Timer resumed")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary for logging"""
        return {
            "username": self.username,
            "session_type": self.session_type,
            "start_time": datetime.fromtimestamp(self.start_time).isoformat(),
            "end_time": datetime.fromtimestamp(self.end_time).isoformat(),
            "duration_seconds": self.duration_seconds,
            "connection_lost": self.connection_lost,
            "unfinished_time": max(0, self.end_time - time.time()) if not self.is_active else 0
        }


class SessionManager:
    """Manages active sessions and robot availability"""
    
    def __init__(self):
        self.current_session: Optional[Session] = None
        self.lock = threading.Lock()
        self.session_log_dir = Path(config.SESSION_LOG_DIR)
        self.session_log_dir.mkdir(exist_ok=True)
    
    def start_session(self, username: str, session_type: str, duration_minutes: int) -> bool:
        """Start a new session if robot is available"""
        with self.lock:
            if self.current_session and self.current_session.is_active:
                return False
            self.current_session = Session(username, session_type, duration_minutes)
            logger.info(f"Session started: {self.current_session.to_dict()}")
            return True
    
    def get_session(self) -> Optional[Session]:
        """Get current active session"""
        with self.lock:
            if self.current_session and self.current_session.is_active:
                return self.current_session
            return None
    
    def is_busy(self) -> bool:
        """Check if robot is busy"""
        with self.lock:
            return self.current_session is not None and self.current_session.is_active
    
    def get_remaining_time(self) -> float:
        """Get remaining time for current session"""
        with self.lock:
            if self.current_session:
                return self.current_session.remaining_seconds
            return 0
    
    def end_session(self):
        """End current session and log it"""
        with self.lock:
            if self.current_session:
                session_data = self.current_session.to_dict()
                self._log_session(session_data)
                logger.info(f"Session ended: {session_data}")
                self.current_session = None
    
    def _log_session(self, session_data: Dict[str, Any]):
        """Log session to file"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            username = session_data["username"].replace(" ", "_").replace("/", "_")
            filename = f"{timestamp}_{username}.txt"
            filepath = self.session_log_dir / filename
            
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("DriveAtHome Session Log\n")
                f.write("=" * 50 + "\n\n")
                for key, value in session_data.items():
                    f.write(f"{key}: {value}\n")
            
            logger.info(f"Session logged to {filepath}")
        except Exception as e:
            logger.error(f"Failed to log session: {e}")

# ===============================
# ROBOT CONTROLLER
# ===============================

class RobotController:
    """Manages RoboMaster SDK connection and control"""
    
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager
        self.robot: Optional[robot.Robot] = None
        self.connected = False
        self.lock = threading.Lock()
        
        # Configure SDK
        if SDK_AVAILABLE:
            if config.LOCAL_IP:
#                robomaster.config.LOCAL_IP_STR = config.LOCAL_IP
#            if config.ROBOT_IP:
#                robomaster.config.ROBOT_IP_STR = config.ROBOT_IP
#            if config.ROBOT_SN:
                # SN would be used in initialize() if SDK supports it
                pass
#            robomaster.config.DEFAULT_CONN_TYPE = config.ROBOT_CONNECTION_TYPE
#            robomaster.config.DEFAULT_PROTO_TYPE = config.ROBOT_COMMAND_PROTOCOL
    
    def connect(self) -> bool:
        """Connect to robot using fixed IP address, bypassing auto-discovery.
        
        Follows official RoboMaster SDK initialization sequence:
        1. Set fixed IP in config (before Robot creation)
        2. Create Robot instance
        3. Initialize robot (starts recv_task)
        4. Verify initialization status
        5. Wait for recv_task to be running
        """
        
        with self.lock:
            if self.connected:
                return True
            
            if not SDK_AVAILABLE:
                raise Exception("RoboMaster SDK not available")
            
            try:
                logger.info(f"Connecting to robot at 192.168.100.127 (type={config.ROBOT_CONNECTION_TYPE}, proto={config.ROBOT_COMMAND_PROTOCOL})")
                
                # Step 1: Set fixed IP to bypass auto-discovery completely
                # MUST be set before creating Robot instance (official SDK requirement)
                robomaster.config.ROBOT_IP_STR = "192.168.100.127"
                
                # Step 2: Create Robot instance (will use fixed IP from config)
                self.robot = robot.Robot()
                
                if not self.robot:
                    raise Exception("Failed to create Robot instance")
                
                # Step 3: Initialize connection with explicit parameters
                # This starts the SDK client and recv_task thread
                self.robot.initialize(
                    conn_type=config.ROBOT_CONNECTION_TYPE,
                    proto_type=config.ROBOT_COMMAND_PROTOCOL,
                    sn=config.ROBOT_SN if config.ROBOT_SN else None
                )
                
                # Step 4: Verify robot is initialized (official SDK check)
                if not self.robot.is_initialized():
                    raise Exception("Robot initialization failed: is_initialized() returned False")
                
                # Step 5: Verify recv_task is running (CRITICAL - prevents RECV TimeOut errors)
                # The SDK starts recv_task in a thread during initialize()
                # We MUST ensure it's running before allowing any commands
                # Wait up to 2 seconds for recv_task thread to start
                max_wait = 20  # 20 * 0.1s = 2 seconds
                wait_count = 0
                recv_task_running = False
                
                while wait_count < max_wait:
                    # Check if client and recv_task thread exist and are running
                    # Using hasattr checks to avoid AttributeError if SDK structure differs
                    try:
                        if hasattr(self.robot, '_client') and self.robot._client:
                            if hasattr(self.robot._client, '_thread') and self.robot._client._thread:
                                if self.robot._client._thread.is_alive():
                                    recv_task_running = True
                                    logger.info("Robot recv_task thread is running")
                                    break
                    except Exception:
                        # If we can't check thread status, continue waiting
                        pass
                    
                    time.sleep(0.1)
                    wait_count += 1
                
                # If we couldn't verify recv_task is running, this is a critical error
                # The SDK initialize() should have started it, so this indicates a problem
                if not recv_task_running:
                    raise Exception("Robot recv_task thread is not running after initialization. Cannot proceed - commands would fail with RECV TimeOut.")
                
                # Verify we can get robot IP (confirms connection is established)
                robot_ip = getattr(self.robot, 'ip', None)
                if not robot_ip:
                    raise Exception("Robot IP is not available after initialization")
                
                self.connected = True
                logger.info(f"Robot connected successfully: IP={robot_ip}")
                return True
                
            except Exception as e:
                # Log full error details for debugging
                logger.error(f"Failed to connect to robot: {e}", exc_info=True)
                self.connected = False
                
                # Cleanup: close robot if partially initialized
                if self.robot:
                    try:
                        self.robot.close()
                    except Exception as cleanup_error:
                        logger.warning(f"Error during robot cleanup: {cleanup_error}")
                    finally:
                        self.robot = None
                
                # Re-raise exception so route handler can catch and return proper JSON
                raise
    
    def disconnect(self):
        """Disconnect from robot"""
        with self.lock:
            if self.robot and self.connected:
                try:
                    # Stop all movement
                    self.robot.chassis.drive_speed(x=0, y=0, z=0)
                    self.robot.gimbal.drive_speed(pitch_speed=0, yaw_speed=0)
                    
                    # Stop video stream
                    if hasattr(self.robot, 'camera'):
                        self.robot.camera.stop_video_stream()
                    
                    # Close connection
                    self.robot.close()
                    logger.info("Robot disconnected")
                except Exception as e:
                    logger.error(f"Error disconnecting robot: {e}")
                finally:
                    self.robot = None
                    self.connected = False
    
    def move(self, x: float, y: float, z: float):
        """Control robot movement (x, y, z speeds)"""
        if not self.connected or not self.robot:
            return False
        
        try:
            # Clamp values to reasonable ranges
            x = max(-0.5, min(0.5, x))
            y = max(-0.5, min(0.5, y))
            z = max(-90, min(90, z))
            
            self.robot.chassis.drive_speed(x=x, y=y, z=z, timeout=5)
            return True
        except Exception as e:
            logger.error(f"Move command failed: {e}")
            return False
    
    def aim(self, pitch_speed: float, yaw_speed: float):
        """Control gimbal aiming (pitch and yaw speeds)"""
        if not self.connected or not self.robot:
            return False
        
        try:
            # Clamp values to reasonable ranges
            pitch_speed = max(-540, min(540, pitch_speed))
            yaw_speed = max(-540, min(540, yaw_speed))
            
            self.robot.gimbal.drive_speed(pitch_speed=pitch_speed, yaw_speed=yaw_speed)
            return True
        except Exception as e:
            logger.error(f"Aim command failed: {e}")
            return False
    
    def fire(self, times: int = 1):
        """Fire blaster"""
        if not self.connected or not self.robot:
            return False
        
        try:
            self.robot.blaster.fire(times=times)
            return True
        except Exception as e:
            logger.error(f"Fire command failed: {e}")
            return False
    
    def start_video_stream(self) -> bool:
        """Start video stream from robot"""
        if not self.connected or not self.robot:
            return False
        
        try:
            # Start video stream (TCP on port 40921 - fixed by SDK)
            self.robot.camera.start_video_stream(
                display=False,  # Don't display locally
                resolution=config.VIDEO_RESOLUTION
            )
            logger.info("Video stream started (TCP port 40921 - SDK constraint)")
            return True
        except Exception as e:
            logger.error(f"Failed to start video stream: {e}")
            return False
    
    def stop_video_stream(self):
        """Stop video stream"""
        if self.robot and self.connected:
            try:
                self.robot.camera.stop_video_stream()
                logger.info("Video stream stopped")
            except Exception as e:
                logger.error(f"Error stopping video stream: {e}")
    
    def read_video_frame(self, timeout: float = 0.1):
        """Read a video frame from robot"""
        if not self.connected or not self.robot:
            return None
        
        try:
            # Read frame (strategy="newest" for lowest latency)
            # Returns numpy array (height, width, 3) in RGB format
            frame = self.robot.camera.read_video_frame(timeout=timeout, strategy="newest")
            return frame
        except Exception as e:
            logger.debug(f"Error reading video frame: {e}")
            return None

# ===============================
# WEBSOCKET HANDLERS
# ===============================

class WebSocketHandler:
    """Handles WebSocket connections for commands"""
    
    def __init__(self, robot_controller: RobotController, session_manager: SessionManager):
        self.robot_controller = robot_controller
        self.session_manager = session_manager
        self.active_connections = set()
        self.connection_usernames = {}  # Track username per connection
        self.lock = threading.Lock()  # Thread-safe access
    
    async def handle_command(self, websocket, path):
        """Handle WebSocket command connections with session validation"""
        logger.info(f"WebSocket command client connecting: {websocket.remote_address}")
        
        # Wait for authentication message (first message must contain username)
        try:
            # Set timeout for initial authentication
            first_message = await asyncio.wait_for(websocket.recv(), timeout=10.0)
            data = json.loads(first_message)
            
            # Check if this is an authentication message
            if data.get("type") != "auth" or "username" not in data:
                await websocket.send(json.dumps({
                    "error": "Authentication required",
                    "message": "First message must be: {\"type\": \"auth\", \"username\": \"your_name\"}"
                }))
                await websocket.close(code=1008, reason="Authentication required")
                return
            
            username = data.get("username", "").strip()
            if not username:
                await websocket.send(json.dumps({"error": "Username cannot be empty"}))
                await websocket.close(code=1008, reason="Invalid username")
                return
            
            # Verify session exists and username matches
            session = self.session_manager.get_session()
            if not session:
                await websocket.send(json.dumps({
                    "error": "No active session",
                    "message": "Session must be started via /session/start before connecting"
                }))
                await websocket.close(code=1008, reason="No active session")
                return
            
            if session.username != username:
                await websocket.send(json.dumps({
                    "error": "Username mismatch",
                    "message": f"Active session belongs to '{session.username}', not '{username}'"
                }))
                await websocket.close(code=1008, reason="Username mismatch")
                return
            
            # Check if another connection already exists for this session
            with self.lock:
                if len(self.active_connections) > 0:
                    # Another connection exists - check if it's for the same username
                    existing_username = None
                    for conn in self.active_connections:
                        if conn in self.connection_usernames:
                            existing_username = self.connection_usernames[conn]
                            break
                    
                    if existing_username == username:
                        # Same username reconnecting - allow it (replace old connection)
                        logger.info(f"Replacing existing connection for {username}")
                    else:
                        # Different connection exists - reject
                        await websocket.send(json.dumps({
                            "error": "Session already in use",
                            "message": "Another client is already connected to this session"
                        }))
                        await websocket.close(code=1008, reason="Session in use")
                        return
                
                # Add connection
                self.active_connections.add(websocket)
                self.connection_usernames[websocket] = username
            
            logger.info(f"WebSocket command client authenticated: {username} from {websocket.remote_address}")
            await websocket.send(json.dumps({
                "ok": True,
                "type": "auth_success",
                "username": username,
                "message": "Authenticated successfully"
            }))
            
        except asyncio.TimeoutError:
            logger.warning(f"WebSocket command client timeout during authentication: {websocket.remote_address}")
            await websocket.close(code=1008, reason="Authentication timeout")
            return
        except json.JSONDecodeError:
            await websocket.send(json.dumps({"error": "Invalid JSON in authentication message"}))
            await websocket.close(code=1008, reason="Invalid JSON")
            return
        except Exception as e:
            logger.error(f"Error during WebSocket authentication: {e}")
            await websocket.close(code=1011, reason="Internal error")
            return
        
        # Process commands after authentication
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    # Skip auth messages after initial authentication
                    if data.get("type") == "auth":
                        await websocket.send(json.dumps({"error": "Already authenticated"}))
                        continue
                    await self._process_command(websocket, data)
                except json.JSONDecodeError:
                    await websocket.send(json.dumps({"error": "Invalid JSON"}))
                except Exception as e:
                    logger.error(f"Error processing command: {e}")
                    await websocket.send(json.dumps({"error": str(e)}))
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"WebSocket command client disconnected: {websocket.remote_address}")
        finally:
            with self.lock:
                self.active_connections.discard(websocket)
                self.connection_usernames.pop(websocket, None)
    
    async def _process_command(self, websocket, data: Dict[str, Any]):
        """Process a command from client with additional validation"""
        # Verify connection is still authenticated
        with self.lock:
            if websocket not in self.active_connections:
                await websocket.send(json.dumps({"error": "Connection not authenticated"}))
                return
            username = self.connection_usernames.get(websocket)
        
        action = data.get("action")
        session = self.session_manager.get_session()
        
        # Validate session exists
        if not session:
            await websocket.send(json.dumps({"error": "No active session"}))
            return
        
        # Verify username still matches (session might have changed)
        if session.username != username:
            await websocket.send(json.dumps({
                "error": "Session username mismatch",
                "message": "Session belongs to different user"
            }))
            # Close connection as security measure
            await websocket.close(code=1008, reason="Session mismatch")
            return
        
        # Verify session is still active
        if not session.is_active:
            await websocket.send(json.dumps({"error": "Session expired"}))
            return
        
        # Update session activity
        session.last_activity = time.time()
        
        if action == "move":
            x = float(data.get("x", 0))
            y = float(data.get("y", 0))
            z = float(data.get("z", 0))
            self.robot_controller.move(x, y, z)
            await websocket.send(json.dumps({"ok": True, "action": "move"}))
        
        elif action == "aim":
            pitch = float(data.get("pitch", 0))
            yaw = float(data.get("yaw", 0))
            # Convert angles to speeds (degrees per second)
            # Assuming client sends desired speed, not angle
            self.robot_controller.aim(pitch, yaw)
            await websocket.send(json.dumps({"ok": True, "action": "aim"}))
        
        elif action == "fire":
            times = int(data.get("times", 1))
            self.robot_controller.fire(times)
            await websocket.send(json.dumps({"ok": True, "action": "fire"}))
        
        elif action == "status":
            remaining = self.session_manager.get_remaining_time()
            await websocket.send(json.dumps({
                "ok": True,
                "remaining_seconds": remaining,
                "username": session.username
            }))
        
        else:
            await websocket.send(json.dumps({"error": f"Unknown action: {action}"}))
    
    async def broadcast_status(self, status: Dict[str, Any]):
        """Broadcast status to all connected clients"""
        message = json.dumps(status)
        disconnected = set()
        for ws in self.active_connections:
            try:
                await ws.send(message)
            except:
                disconnected.add(ws)
        self.active_connections -= disconnected


class VideoStreamHandler:
    """Handles video streaming via WebSocket with session validation"""
    
    def __init__(self, robot_controller: RobotController, session_manager: SessionManager):
        self.robot_controller = robot_controller
        self.session_manager = session_manager
        self.active_connections = set()
        self.connection_usernames = {}  # Track username per connection
        self.streaming = False
        self.frame_queue = queue.Queue(maxsize=2)  # Keep only latest frames
        self.lock = threading.Lock()  # Thread-safe access
    
    async def handle_video(self, websocket, path):
        """Handle WebSocket video stream connections with session validation"""
        logger.info(f"WebSocket video client connecting: {websocket.remote_address}")
        
        # Wait for authentication message (first message must contain username)
        try:
            # Set timeout for initial authentication
            first_message = await asyncio.wait_for(websocket.recv(), timeout=10.0)
            data = json.loads(first_message)
            
            # Check if this is an authentication message
            if data.get("type") != "auth" or "username" not in data:
                await websocket.send(json.dumps({
                    "error": "Authentication required",
                    "message": "First message must be: {\"type\": \"auth\", \"username\": \"your_name\"}"
                }))
                await websocket.close(code=1008, reason="Authentication required")
                return
            
            username = data.get("username", "").strip()
            if not username:
                await websocket.send(json.dumps({"error": "Username cannot be empty"}))
                await websocket.close(code=1008, reason="Invalid username")
                return
            
            # Verify session exists and username matches
            session = self.session_manager.get_session()
            if not session:
                await websocket.send(json.dumps({
                    "error": "No active session",
                    "message": "Session must be started via /session/start before connecting"
                }))
                await websocket.close(code=1008, reason="No active session")
                return
            
            if session.username != username:
                await websocket.send(json.dumps({
                    "error": "Username mismatch",
                    "message": f"Active session belongs to '{session.username}', not '{username}'"
                }))
                await websocket.close(code=1008, reason="Username mismatch")
                return
            
            # Check if another video connection already exists for this session
            with self.lock:
                if len(self.active_connections) > 0:
                    # Another connection exists - check if it's for the same username
                    existing_username = None
                    for conn in self.active_connections:
                        if conn in self.connection_usernames:
                            existing_username = self.connection_usernames[conn]
                            break
                    
                    if existing_username == username:
                        # Same username reconnecting - allow it (replace old connection)
                        logger.info(f"Replacing existing video connection for {username}")
                    else:
                        # Different connection exists - reject
                        await websocket.send(json.dumps({
                            "error": "Session already in use",
                            "message": "Another client is already receiving video from this session"
                        }))
                        await websocket.close(code=1008, reason="Session in use")
                        return
                
                # Add connection
                self.active_connections.add(websocket)
                self.connection_usernames[websocket] = username
            
            logger.info(f"WebSocket video client authenticated: {username} from {websocket.remote_address}")
            await websocket.send(json.dumps({
                "ok": True,
                "type": "auth_success",
                "username": username,
                "message": "Authenticated successfully"
            }))
            
            # Verify connection is still valid before streaming
            with self.lock:
                if websocket not in self.active_connections:
                    logger.warning("Connection removed during authentication, stopping stream")
                    return
                authenticated_username = self.connection_usernames.get(websocket)
            
            # Verify session is still active
            session = self.session_manager.get_session()
            if not session or session.username != authenticated_username or not session.is_active:
                logger.info(f"Session invalid for {authenticated_username}, closing video connection")
                await websocket.close(code=1008, reason="Session invalid")
                return
            
        except asyncio.TimeoutError:
            logger.warning(f"WebSocket video client timeout during authentication: {websocket.remote_address}")
            await websocket.close(code=1008, reason="Authentication timeout")
            return
        except json.JSONDecodeError:
            await websocket.send(json.dumps({"error": "Invalid JSON in authentication message"}))
            await websocket.close(code=1008, reason="Invalid JSON")
            return
        except Exception as e:
            logger.error(f"Error during WebSocket authentication: {e}")
            await websocket.close(code=1011, reason="Internal error")
            return
        
        try:
            # Start video stream if not already started
            with self.lock:
                if not self.streaming:
                    if self.robot_controller.start_video_stream():
                        self.streaming = True
                        # Start frame reading thread
                        threading.Thread(target=self._read_frames, daemon=True).start()
                        logger.info("Video stream started")
                    else:
                        await websocket.send(json.dumps({"error": "Failed to start video stream"}))
                        await websocket.close(code=1011, reason="Video stream failed")
                        return
            
            # Send frames to client
            while True:
                # Periodically verify session is still valid
                session = self.session_manager.get_session()
                with self.lock:
                    if websocket not in self.active_connections:
                        logger.info("Connection removed, stopping video stream")
                        break
                    authenticated_username = self.connection_usernames.get(websocket)
                
                if not session or session.username != authenticated_username or not session.is_active:
                    logger.info(f"Session expired for {authenticated_username}, closing video connection")
                    break
                
                try:
                    frame = self.frame_queue.get(timeout=1.0)
                    if frame is None:  # Shutdown signal
                        break
                    
                    # Convert frame to JPEG
                    try:
                        import cv2
                        import numpy as np
                        
                        # Frame is numpy array (height, width, 3) - RGB
                        # Convert to BGR for OpenCV
                        if frame is not None and isinstance(frame, np.ndarray):
                            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                            
                            # Encode as JPEG
                            _, buffer = cv2.imencode('.jpg', frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
                            frame_bytes = buffer.tobytes()
                        else:
                            continue  # Skip invalid frames
                    except ImportError:
                        logger.error("OpenCV not available for video encoding")
                        break
                    except Exception as e:
                        logger.error(f"Error encoding video frame: {e}")
                        continue
                    
                    # Send via WebSocket
                    await websocket.send(frame_bytes)
                    
                except queue.Empty:
                    continue
                except Exception as e:
                    logger.error(f"Error sending video frame: {e}")
                    break
                    
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"WebSocket video client disconnected: {websocket.remote_address}")
        finally:
            with self.lock:
                self.active_connections.discard(websocket)
                self.connection_usernames.pop(websocket, None)
                # Stop streaming if no clients
                if len(self.active_connections) == 0:
                    self.streaming = False
                    self.robot_controller.stop_video_stream()
                    logger.info("Video stream stopped (no clients)")
    
    def _read_frames(self):
        """Read frames from robot in background thread"""
        while self.streaming:
            try:
                # Verify session is still active before reading frames
                session = self.session_manager.get_session()
                if not session or not session.is_active:
                    logger.info("Session expired or ended, stopping video stream")
                    with self.lock:
                        self.streaming = False
                    break
                
                frame = self.robot_controller.read_video_frame(timeout=0.1)
                if frame is not None:
                    # Keep only latest frame (drop old ones)
                    try:
                        self.frame_queue.put_nowait(frame)
                    except queue.Full:
                        # Remove old frame, add new one
                        try:
                            self.frame_queue.get_nowait()
                        except queue.Empty:
                            pass
                        self.frame_queue.put_nowait(frame)
                time.sleep(1.0 / config.VIDEO_FPS)  # Control frame rate
            except Exception as e:
                logger.error(f"Error reading video frame: {e}")
                time.sleep(0.1)

# ===============================
# FLASK HTTP API
# ===============================

app = Flask(__name__)
CORS(app)

# Global instances
session_manager = SessionManager()
robot_controller = RobotController(session_manager)
ws_handler = WebSocketHandler(robot_controller, session_manager)
video_handler = VideoStreamHandler(robot_controller, session_manager)

PROMO_FILE = os.path.join("promo", "promo_codes.json")


def load_promos():
    if not os.path.exists(PROMO_FILE):
        return {}
    with open(PROMO_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_promos(data):
    with open(PROMO_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


@app.route("/")
def index():
    return "DriveAtHome bridge is running"


@app.route("/status")
def status():
    session = session_manager.get_session()
    return jsonify({
        "status": "ok",
        "robot_connected": robot_controller.connected,
        "robot_busy": session_manager.is_busy(),
        "remaining_seconds": session_manager.get_remaining_time() if session else 0,
        "current_user": session.username if session else None
    })


@app.route("/promo", methods=["POST"])
def promo():
    data = request.get_json()
    if not data or "code" not in data:
        return jsonify({"ok": False, "error": "NO_CODE"}), 400
    
    code = data["code"].strip()
    promos = load_promos()
    
    if code not in promos:
        return jsonify({"ok": False, "error": "INVALID_CODE"}), 404
    
    promo = promos[code]
    
    if promo.get("used"):
        return jsonify({"ok": False, "error": "CODE_ALREADY_USED"}), 403
    
    minutes = promo.get("minutes", 0)
    
    if minutes <= 0:
        return jsonify({"ok": False, "error": "INVALID_MINUTES"}), 500
    
    promos[code]["used"] = True
    save_promos(promos)
    
    return jsonify({
        "ok": True,
        "minutes": minutes
    })


@app.route("/session/start", methods=["POST"])
def start_session():
    """Start a new session"""
    data = request.get_json()
    if not data:
        return jsonify({"ok": False, "error": "NO_DATA"}), 400
    
    username = data.get("username", "").strip()
    session_type = data.get("session_type", "")
    duration_minutes = data.get("duration_minutes", 0)
    
    if not username:
        return jsonify({"ok": False, "error": "NO_USERNAME"}), 400
    
    if session_type not in config.SESSION_TYPES:
        return jsonify({"ok": False, "error": "INVALID_SESSION_TYPE"}), 400
    
    if duration_minutes <= 0:
        return jsonify({"ok": False, "error": "INVALID_DURATION"}), 400
    
    # Check if robot is busy
    if session_manager.is_busy():
        remaining = session_manager.get_remaining_time()
        return jsonify({
            "ok": False,
            "error": "ROBOT_BUSY",
            "remaining_seconds": remaining
        }), 403
    
    # Connect robot if not connected
    try:
        if not robot_controller.connected:
            # connect() will raise exception on failure, which will be caught below
            robot_controller.connect()
        
        # Start session
        if session_manager.start_session(username, session_type, duration_minutes):
            return jsonify({"ok": True, "username": username})
        else:
            return jsonify({
                "ok": False,
                "status": "error",
                "code": "SESSION_START_FAILED",
                "details": "session_manager.start_session() returned False"
            }), 500
    except Exception as e:
        # Log full exception details for debugging
        traceback.print_exc()
        error_msg = str(e) if e else "Unknown error"
        logger.error(f"ROBOT CONNECTION ERROR: {error_msg}", exc_info=True)
        # Return detailed JSON error response
        return jsonify({
            "ok": False,
            "status": "error",
            "code": "ROBOT_CONNECTION_FAILED",
            "details": error_msg
        }), 500


@app.route("/session/status", methods=["GET"])
def session_status():
    """Get current session status"""
    session = session_manager.get_session()
    if session:
        return jsonify({
            "ok": True,
            "active": True,
            "username": session.username,
            "remaining_seconds": session.remaining_seconds,
            "connection_lost": session.connection_lost
        })
    else:
        return jsonify({
            "ok": True,
            "active": False,
            "remaining_seconds": 0
        })


@app.route("/session/reconnect", methods=["POST"])
def reconnect_session():
    """Reconnect to existing session with username verification"""
    data = request.get_json()
    if not data:
        return jsonify({"ok": False, "error": "NO_DATA"}), 400
    
    username = data.get("username", "").strip()
    if not username:
        return jsonify({"ok": False, "error": "NO_USERNAME"}), 400
    
    session = session_manager.get_session()
    if not session:
        return jsonify({"ok": False, "error": "NO_ACTIVE_SESSION"}), 404
    
    if session.username != username:
        return jsonify({"ok": False, "error": "USERNAME_MISMATCH"}), 403
    
    # Resume timer
    session.resume_timer()
    session.connected = True
    
    return jsonify({"ok": True, "username": username})


# ===============================
# SESSION TIMER
# ===============================

def session_timer_loop():
    """Background thread to monitor session timer"""
    while True:
        try:
            session = session_manager.get_session()
            if session:
                if not session.is_active:
                    # Session expired
                    logger.info(f"Session expired for {session.username}")
                    robot_controller.disconnect()
                    session_manager.end_session()
                else:
                    # Broadcast status update
                    asyncio.run_coroutine_threadsafe(
                        ws_handler.broadcast_status({
                            "type": "status",
                            "remaining_seconds": session.remaining_seconds,
                            "username": session.username
                        }),
                        asyncio.get_event_loop()
                    )
            time.sleep(1.0)  # Check every second
        except Exception as e:
            logger.error(f"Error in session timer: {e}")
            time.sleep(1.0)


# ===============================
# MAIN ENTRY POINT
# ===============================

async def websocket_main():
    """Start WebSocket servers"""
    # Command WebSocket
    async with serve(ws_handler.handle_command, config.WS_HOST, config.WS_PORT):
        logger.info(f"WebSocket command server running on ws://{config.WS_HOST}:{config.WS_PORT}")
        
        # Video WebSocket
        async with serve(video_handler.handle_video, config.WS_VIDEO_HOST, config.WS_VIDEO_PORT):
            logger.info(f"WebSocket video server running on ws://{config.WS_VIDEO_HOST}:{config.WS_VIDEO_PORT}")
            
            # Keep running
            await asyncio.Future()


def start_websockets():
    """Start WebSocket servers in background thread"""
    asyncio.run(websocket_main())


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("DriveAtHome Bridge Server Starting")
    logger.info("=" * 60)
    logger.info(f"Python version: {sys.version}")
    logger.info(f"SDK available: {SDK_AVAILABLE}")
    logger.info(f"WebSocket available: {WS_AVAILABLE}")
    logger.info(f"Connection type: {config.ROBOT_CONNECTION_TYPE}")
    logger.info(f"Command protocol: {config.ROBOT_COMMAND_PROTOCOL}")
    logger.info(f"Video resolution: {config.VIDEO_RESOLUTION}")
    logger.info("=" * 60)
    
    if not SDK_AVAILABLE:
        logger.error("RoboMaster SDK not available. Install with: pip install robomaster")
        sys.exit(1)
    
    if not WS_AVAILABLE:
        logger.error("websockets not available. Install with: pip install websockets")
        sys.exit(1)
    
    # Start session timer thread
    timer_thread = threading.Thread(target=session_timer_loop, daemon=True)
    timer_thread.start()
    
    # Start WebSocket servers in background
    ws_thread = threading.Thread(target=start_websockets, daemon=True)
    ws_thread.start()
    
    # Give WebSocket servers time to start
    time.sleep(1)
    
    # Start Flask HTTP server
    logger.info(f"Flask HTTP server starting on http://{config.HTTP_HOST}:{config.HTTP_PORT}")
    app.run(host=config.HTTP_HOST, port=config.HTTP_PORT, debug=False)

