"""
DriveAtHome Bridge Configuration

All network parameters are configurable via:
1. This config.py file (defaults)
2. Environment variables (override config.py)
3. Command-line arguments (highest priority)

Network parameters follow RoboMaster SDK constraints:
- Video stream: TCP on port 40921 (FIXED by SDK)
- Command port: 20020 (FIXED by SDK)
- Command protocol: TCP or UDP (configurable)
"""

import os
from typing import Optional

DEV_MODE = True

# ===============================
# ROBOMASTER SDK CONFIGURATION
# ===============================

# Connection Type: "sta" (recommended), "ap", or "rndis"
# STA = Wi-Fi Station (robot and server on same network)
# AP = Access Point (robot creates network)
# RNDIS = USB connection
ROBOT_CONNECTION_TYPE = os.getenv("ROBOT_CONNECTION_TYPE", "sta")

# Command Protocol: "udp" (recommended for latency) or "tcp" (for reliability)
# Note: Video stream is ALWAYS TCP (fixed by SDK)
ROBOT_COMMAND_PROTOCOL = os.getenv("ROBOT_COMMAND_PROTOCOL", "udp")

# Robot IP Address (for STA mode)
# None = auto-discover via UDP broadcast
# Set to specific IP if auto-discovery fails
ROBOT_IP = "192.168.2.1"

# Local IP Address (server IP)
# None = auto-detect
# Set if auto-detection fails
LOCAL_IP = os.getenv("LOCAL_IP", None)  # e.g., "192.168.1.50"

# Robot Serial Number (optional, for discovery)
# None = discover any robot
# Set to specific SN to connect to specific robot
ROBOT_SN = os.getenv("ROBOT_SN", None)  # e.g., "3JKDH2T0011000"

# ===============================
# NETWORK PORTS (SDK CONSTRAINTS)
# ===============================

# These ports are FIXED by the SDK and cannot be changed:
# - Video stream port: 40921 (TCP, fixed)
# - Audio stream port: 40922 (TCP, fixed)
# - Command port: 20020 (TCP/UDP, fixed)
# - Proxy port: 30030 (UDP, fixed)
# - SDK local port: 10100-10500 (random, fixed range)

# Broadcast port for robot discovery (configurable)
ROBOT_BROADCAST_PORT = int(os.getenv("ROBOT_BROADCAST_PORT", "40927"))

# ===============================
# BRIDGE SERVER CONFIGURATION
# ===============================

# Flask HTTP server
HTTP_HOST = os.getenv("HTTP_HOST", "0.0.0.0")
HTTP_PORT = int(os.getenv("HTTP_PORT", "5000"))

# WebSocket server for commands
WS_HOST = os.getenv("WS_HOST", "0.0.0.0")
WS_PORT = int(os.getenv("WS_PORT", "8765"))

# WebSocket server for video streaming
# Note: Video from SDK is TCP, we relay it via WebSocket to frontend
WS_VIDEO_HOST = os.getenv("WS_VIDEO_HOST", "0.0.0.0")
WS_VIDEO_PORT = int(os.getenv("WS_VIDEO_PORT", "8766"))

# ===============================
# SESSION CONFIGURATION
# ===============================

# Session types (minutes)
SESSION_TYPES = {
    "5": 5,
    "10": 10,
    "promo": None  # Promo codes have variable duration
}

# Session log directory
SESSION_LOG_DIR = os.getenv("SESSION_LOG_DIR", "session_logs")

# ===============================
# VIDEO STREAMING CONFIGURATION
# ===============================

# Video resolution: "360p", "540p", or "720p"
# Lower resolution = lower latency
VIDEO_RESOLUTION = os.getenv("VIDEO_RESOLUTION", "360p")

# Video frame rate (fps) - affects latency
# Lower FPS = lower latency but choppier video
VIDEO_FPS = int(os.getenv("VIDEO_FPS", "30"))

# ===============================
# LATENCY CONSTRAINTS (SDK LIMITATIONS)
# ===============================

# Expected latency ranges (documented for reference):
# - Command (UDP): ~1-5ms (local network)
# - Command (TCP): ~5-15ms (local network)
# - Video (TCP + H.264): ~50-200ms (includes encoding/decoding)
#   - Network transmission: ~10-50ms
#   - H.264 encoding (robot): ~20-50ms
#   - H.264 decoding (server): ~20-100ms
#
# Note: Video latency cannot be reduced below ~50ms due to:
# 1. TCP protocol (fixed by SDK, cannot use UDP)
# 2. H.264 encoding/decoding overhead (unavoidable)
# 3. Network transmission time

# ===============================
# LOGGING CONFIGURATION
# ===============================

# Log level: "DEBUG", "INFO", "WARNING", "ERROR"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Log file (optional)
LOG_FILE = os.getenv("LOG_FILE", None)

# ===============================
# VALIDATION
# ===============================

def validate_config():
    """Validate configuration parameters"""
    errors = []
    
    if ROBOT_CONNECTION_TYPE not in ["sta", "ap", "rndis"]:
        errors.append(f"Invalid ROBOT_CONNECTION_TYPE: {ROBOT_CONNECTION_TYPE}")
    
    if ROBOT_COMMAND_PROTOCOL not in ["tcp", "udp"]:
        errors.append(f"Invalid ROBOT_COMMAND_PROTOCOL: {ROBOT_COMMAND_PROTOCOL}")
    
    if VIDEO_RESOLUTION not in ["360p", "540p", "720p"]:
        errors.append(f"Invalid VIDEO_RESOLUTION: {VIDEO_RESOLUTION}")
    
    if ROBOT_IP and not _is_valid_ip(ROBOT_IP):
        errors.append(f"Invalid ROBOT_IP: {ROBOT_IP}")
    
    if LOCAL_IP and not _is_valid_ip(LOCAL_IP):
        errors.append(f"Invalid LOCAL_IP: {LOCAL_IP}")
    
    if errors:
        raise ValueError("Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors))
    
    return True


def _is_valid_ip(ip: str) -> bool:
    """Basic IP address validation"""
    try:
        parts = ip.split(".")
        if len(parts) != 4:
            return False
        for part in parts:
            num = int(part)
            if num < 0 or num > 255:
                return False
        return True
    except:
        return False


# Validate on import
try:
    validate_config()
except ValueError as e:
    print(f"WARNING: {e}")
    print("Using default values where possible.")

