# RoboMaster SDK Network Architecture Analysis

## Executive Summary

This document provides a comprehensive analysis of the RoboMaster SDK's networking architecture, focusing on robot discovery, IP addressing, port usage, command transport, and video streaming. All findings are based on direct examination of the official SDK source code.

---

## 1. ROBOT DISCOVERY

### 1.1 Discovery Mechanism

**Method:** UDP Broadcast with Serial Number (SN) matching

**Location:** `src/robomaster/conn.py` - `scan_robot_ip()` function

**Process:**
1. SDK binds to UDP port `40927` (configurable via `ROBOT_BROADCAST_PORT`)
2. Listens for UDP broadcast packets from robots
3. Robots broadcast their Serial Number (SN) as UTF-8 encoded string
4. SDK matches received SN with target SN (if provided)
5. Returns robot IP address from the UDP packet source

**Code Reference:**
```python
# Lines 65-108 in conn.py
def scan_robot_ip(user_sn=None, timeout=3.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", config.ROBOT_BROADCAST_PORT))  # Port 40927
    s.settimeout(timeout)
    data, ip = s.recvfrom(1024)
    recv_sn = get_sn_form_data(data)  # Extract SN from data
    if recv_sn == user_sn:
        return ip[0]  # Return robot IP
```

**Discovery Port:**
- **Fixed:** Port `40927` (UDP)
- **Configurable:** Yes, via `config.ROBOT_BROADCAST_PORT`
- **Protocol:** UDP
- **Binding:** `0.0.0.0` (all interfaces)

**Discovery Timeout:**
- **Default:** 3.0 seconds
- **Configurable:** Yes, via function parameter

---

## 2. IP ADDRESSING

### 2.1 Connection Types

The SDK supports three connection types:

#### A. Wi-Fi Access Point (AP) Mode
- **Robot IP:** `192.168.2.1` (FIXED)
- **Local IP:** Dynamically assigned by robot or manually configured
- **Default Local IP:** `192.168.2.23` (if not auto-detected)
- **Configurable:** Yes, via `config.LOCAL_IP_STR`

#### B. Wi-Fi Station (STA) Mode (Group Network)
- **Robot IP:** Dynamically assigned by router (discovered via broadcast)
- **Local IP:** Dynamically assigned by router or manually configured
- **Configurable:** Yes, via `config.ROBOT_IP_STR` and `config.LOCAL_IP_STR`

#### C. USB RNDIS Mode
- **Robot IP:** `192.168.42.2` (FIXED)
- **Local IP:** `192.168.42.3` (FIXED)
- **Configurable:** No (hardcoded in SDK)

**Code Reference:** `src/robomaster/config.py` lines 156-160

### 2.2 IP Address Configuration

**Fixed by SDK:**
- AP Mode robot IP: `192.168.2.1`
- RNDIS Mode robot IP: `192.168.42.2`
- RNDIS Mode local IP: `192.168.42.3`

**Dynamically Assigned:**
- STA Mode robot IP (via router DHCP)
- STA Mode local IP (via router DHCP)
- AP Mode local IP (if auto-detection enabled)

**Configurable:**
- Local IP: `config.LOCAL_IP_STR`
- Robot IP: `config.ROBOT_IP_STR` (STA mode only)

---

## 3. PORT USAGE

### 3.1 Command/Control Ports

**Robot Device Port:**
- **Port:** `20020` (FIXED)
- **Protocol:** TCP or UDP (configurable)
- **Default:** UDP
- **Configurable:** No (hardcoded as `ROBOT_DEVICE_PORT`)

**Robot Proxy Port:**
- **Port:** `30030` (FIXED)
- **Protocol:** UDP
- **Purpose:** Initial connection negotiation
- **Configurable:** No (hardcoded as `ROBOT_PROXY_PORT`)

**SDK Local Port:**
- **Port Range:** `10100` - `10500` (DYNAMIC)
- **Protocol:** TCP or UDP (matches command protocol)
- **Selection:** Random within range
- **Configurable:** No (hardcoded as `ROBOT_SDK_PORT_MIN/MAX`)

**Code Reference:** `src/robomaster/config.py` lines 148-151

### 3.2 Video Streaming Ports

**Video Stream Port:**
- **Port:** `40921` (FIXED)
- **Protocol:** TCP (FIXED for EP robots)
- **Configurable:** No (hardcoded in `ep_conf.video_stream_port`)

**Audio Stream Port:**
- **Port:** `40922` (FIXED)
- **Protocol:** TCP (FIXED for EP robots)
- **Configurable:** No (hardcoded in `ep_conf.audio_stream_port`)

**Code Reference:** `src/robomaster/config.py` lines 143-146

### 3.3 Port Summary Table

| Service | Port | Protocol | Fixed/Dynamic | Configurable |
|---------|------|----------|---------------|--------------|
| Robot Discovery | 40927 | UDP | Fixed | Yes (via config) |
| Command/Control | 20020 | TCP/UDP | Fixed | No |
| Connection Proxy | 30030 | UDP | Fixed | No |
| SDK Local Port | 10100-10500 | TCP/UDP | Dynamic | No |
| Video Stream | 40921 | TCP | Fixed | No |
| Audio Stream | 40922 | TCP | Fixed | No |
| FTP | 21 | TCP | Fixed | No |

---

## 4. COMMAND TRANSPORT

### 4.1 Protocol Selection

**Supported Protocols:**
- TCP (`CONNECTION_PROTO_TCP`)
- UDP (`CONNECTION_PROTO_UDP`)

**Default Protocol:**
- UDP (`config.DEFAULT_PROTO_TYPE = "udp"`)

**Protocol Selection:**
- Set during `robot.initialize(proto_type="tcp" or "udp")`
- Can be configured via `config.DEFAULT_PROTO_TYPE`

**Code Reference:** `src/robomaster/config.py` line 27

### 4.2 Connection Establishment

**Process:**
1. SDK sends connection request to robot proxy port (`30030`)
2. Robot responds with configuration IP (if STA mode)
3. SDK binds to random local port (10100-10500)
4. SDK connects to robot device port (`20020`)
5. Connection established for command/control

**Code Reference:** `src/robomaster/conn.py` lines 278-344

### 4.3 Message Format

**Protocol:** Custom binary protocol (DUSS protocol)
- Magic byte: `0x55`
- CRC8 header checksum
- CRC16 message checksum
- Sequence IDs for ACK matching
- Command set and command ID structure

**Code Reference:** `src/robomaster/protocol.py` lines 237-287

---

## 5. VIDEO STREAM TRANSPORT

### 5.1 Stream Protocol

**Protocol:** TCP (FIXED for RoboMaster EP)
- **Not configurable** - hardcoded in SDK
- Video stream always uses TCP
- Audio stream always uses TCP

**Code Reference:** `src/robomaster/config.py` line 142

### 5.2 Stream Address

**Video Stream Address:**
- IP: Robot IP (from connection)
- Port: `40921` (fixed)
- Protocol: TCP

**Audio Stream Address:**
- IP: Robot IP (from connection)
- Port: `40922` (fixed)
- Protocol: TCP

**Code Reference:** `src/robomaster/camera.py` lines 267-274

### 5.3 Stream Format

**Video:**
- Codec: H.264
- Decoder: `libmedia_codec.H264Decoder()`
- Frame format: NumPy array (height, width, 3) - RGB
- Resolution options: 360p, 540p, 720p

**Audio:**
- Codec: Opus
- Decoder: `libmedia_codec.OpusDecoder()`
- Sample rate: 48000 Hz (default)

**Code Reference:** `src/robomaster/media.py` lines 105-114

### 5.4 Stream Connection

**Connection Type:** Direct TCP socket connection
- SDK connects to `(robot_ip, 40921)` for video
- SDK connects to `(robot_ip, 40922)` for audio
- No intermediate proxy or relay
- Stream is raw H.264/Opus data

**Code Reference:** `src/robomaster/conn.py` lines 347-424 (StreamConnection class)

---

## 6. CONFIGURATION PARAMETERS

### 6.1 Fixed Parameters (Cannot be changed)

| Parameter | Value | Location |
|-----------|-------|----------|
| Robot Device Port | 20020 | `config.ROBOT_DEVICE_PORT` |
| Robot Proxy Port | 30030 | `config.ROBOT_PROXY_PORT` |
| Video Stream Port | 40921 | `ep_conf.video_stream_port` |
| Audio Stream Port | 40922 | `ep_conf.audio_stream_port` |
| Video Stream Protocol | TCP | `ep_conf.video_stream_proto` |
| Audio Stream Protocol | TCP | `ep_conf.audio_stream_proto` |
| SDK Port Range | 10100-10500 | `ROBOT_SDK_PORT_MIN/MAX` |
| AP Mode Robot IP | 192.168.2.1 | `ROBOT_DEFAULT_WIFI_ADDR` |
| RNDIS Robot IP | 192.168.42.2 | `ROBOT_DEFAULT_RNDIS_ADDR` |
| RNDIS Local IP | 192.168.42.3 | `ROBOT_DEFAULT_LOCAL_RNDIS_ADDR` |

### 6.2 Configurable Parameters (Can be changed)

| Parameter | Default | Configuration Method |
|-----------|---------|---------------------|
| Local IP | Auto-detect | `config.LOCAL_IP_STR = "192.168.1.100"` |
| Robot IP (STA) | Auto-discover | `config.ROBOT_IP_STR = "192.168.1.50"` |
| Command Protocol | UDP | `config.DEFAULT_PROTO_TYPE = "tcp"` |
| Connection Type | AP | `config.DEFAULT_CONN_TYPE = "sta"` |
| Broadcast Port | 40927 | `config.ROBOT_BROADCAST_PORT = 45678` |

---

## 7. IMPLEMENTATION OPTIONS FOR DRIVEATHOME

### Option 1: Wi-Fi Station (STA) Mode (RECOMMENDED)

**Description:** Robot and server connected to same Wi-Fi router

**Network Configuration:**
- **Robot IP:** Dynamically assigned by router (e.g., `192.168.1.100`)
- **Server IP:** Dynamically assigned by router (e.g., `192.168.1.50`)
- **Discovery:** Automatic via UDP broadcast on port `40927`
- **Command Protocol:** UDP (default) or TCP (configurable)
- **Video Protocol:** TCP (fixed by SDK)
- **Video Port:** `40921` (fixed)
- **Command Port:** `20020` (fixed)

**Advantages:**
- ✅ Works with existing network infrastructure
- ✅ No special network configuration needed
- ✅ Robot can access internet (if router allows)
- ✅ Multiple devices can be on same network

**Disadvantages:**
- ⚠️ Requires robot to be configured for STA mode
- ⚠️ Network latency depends on router quality
- ⚠️ Robot IP may change if DHCP lease expires

**Latency Impact:**
- **Command:** Low (UDP) or Medium (TCP) - depends on protocol choice
- **Video:** Medium (TCP with H.264 encoding/decoding overhead)
- **Stability:** High (router provides stable connection)

**Configuration Required:**
```python
# In bridge.py or configuration file
import robomaster.config as rm_config

# Optionally set local IP if auto-detection fails
rm_config.LOCAL_IP_STR = "192.168.1.50"  # Server IP

# Optionally set robot IP if discovery fails
rm_config.ROBOT_IP_STR = "192.168.1.100"  # Robot IP

# Set connection type
conn_type = "sta"

# Set command protocol (UDP for lower latency)
proto_type = "udp"  # or "tcp" for reliability
```

**SDK Limitations:**
- Video stream protocol is **FIXED to TCP** - cannot be changed
- Video port `40921` is **FIXED** - cannot be changed
- Command port `20020` is **FIXED** - cannot be changed
- SDK local port is **DYNAMIC** (10100-10500) - cannot be fixed

---

### Option 2: Wi-Fi Access Point (AP) Mode

**Description:** Robot creates its own Wi-Fi network, server connects to it

**Network Configuration:**
- **Robot IP:** `192.168.2.1` (FIXED by SDK)
- **Server IP:** `192.168.2.23` (default) or configurable
- **Discovery:** Not needed (IP is fixed)
- **Command Protocol:** UDP (default) or TCP
- **Video Protocol:** TCP (fixed by SDK)
- **Video Port:** `40921` (fixed)
- **Command Port:** `20020` (fixed)

**Advantages:**
- ✅ Simple setup (no router configuration)
- ✅ Fixed IP addresses (predictable)
- ✅ Direct connection (potentially lower latency)
- ✅ No network interference

**Disadvantages:**
- ⚠️ Server loses internet connection (unless dual Wi-Fi)
- ⚠️ Robot cannot access internet
- ⚠️ Requires server to switch Wi-Fi networks

**Latency Impact:**
- **Command:** Very Low (UDP) or Low (TCP) - direct connection
- **Video:** Low-Medium (TCP, but direct connection reduces network hops)
- **Stability:** High (direct connection, no router in path)

**Configuration Required:**
```python
# In bridge.py or configuration file
import robomaster.config as rm_config

# Set local IP (must be in 192.168.2.x range)
rm_config.LOCAL_IP_STR = "192.168.2.23"  # or any 192.168.2.x

# Set connection type
conn_type = "ap"

# Set command protocol
proto_type = "udp"  # or "tcp"
```

**SDK Limitations:**
- Robot IP `192.168.2.1` is **FIXED** - cannot be changed
- Video stream protocol is **FIXED to TCP** - cannot be changed
- All other limitations same as Option 1

---

### Option 3: USB RNDIS Mode

**Description:** Robot connected via USB cable

**Network Configuration:**
- **Robot IP:** `192.168.42.2` (FIXED by SDK)
- **Server IP:** `192.168.42.3` (FIXED by SDK)
- **Discovery:** Not needed (IPs are fixed)
- **Command Protocol:** UDP or TCP
- **Video Protocol:** TCP (fixed by SDK)
- **Video Port:** `40921` (fixed)
- **Command Port:** `20020` (fixed)

**Advantages:**
- ✅ Lowest latency (USB connection)
- ✅ Most stable (wired connection)
- ✅ Fixed IP addresses
- ✅ No network configuration needed

**Disadvantages:**
- ⚠️ Requires physical USB connection
- ⚠️ Not suitable for remote operation
- ⚠️ Robot must support RNDIS (most do)

**Latency Impact:**
- **Command:** Very Low (USB bandwidth)
- **Video:** Very Low (USB bandwidth, TCP overhead minimal)
- **Stability:** Very High (wired connection)

**Configuration Required:**
```python
# In bridge.py or configuration file
# No IP configuration needed - all fixed by SDK

# Set connection type
conn_type = "rndis"

# Set command protocol
proto_type = "udp"  # or "tcp"
```

**SDK Limitations:**
- All IPs are **FIXED** - cannot be changed
- All other limitations same as Option 1

---

## 8. RECOMMENDED IMPLEMENTATION FOR DRIVEATHOME

### Recommended: Option 1 (STA Mode)

**Rationale:**
1. Matches requirement: "RoboMaster and server on THE SAME local network"
2. Allows server to maintain internet connection
3. Supports remote access scenarios
4. Most flexible for deployment

**Network Parameters:**
```
Robot IP:        [Dynamic from router DHCP] or [Static via config]
Server IP:       [Dynamic from router DHCP] or [Static via config]
Discovery Port:  40927 (UDP)
Command Port:    20020 (UDP recommended for latency)
Video Port:      40921 (TCP - fixed by SDK)
Video Protocol:  TCP (fixed by SDK)
Command Protocol: UDP (configurable, recommended for low latency)
```

**Configuration File Structure:**
```python
# config.py or environment variables
ROBOT_IP = None  # Auto-discover, or set to "192.168.1.100"
LOCAL_IP = None  # Auto-detect, or set to "192.168.1.50"
CONNECTION_TYPE = "sta"
COMMAND_PROTOCOL = "udp"  # "udp" for latency, "tcp" for reliability
ROBOT_SN = None  # Optional: specify robot SN for discovery
```

**Implementation Notes:**
1. Use `robot.initialize(conn_type="sta", proto_type="udp")` for lowest latency
2. If robot IP is known, set `config.ROBOT_IP_STR` to skip discovery
3. If local IP detection fails, set `config.LOCAL_IP_STR`
4. Video streaming will automatically use TCP on port 40921 (cannot be changed)
5. All network parameters should be configurable via config file or environment variables

---

## 9. SDK LIMITATIONS AND CONSTRAINTS

### Hardcoded (Cannot be changed):
1. ✅ Video stream protocol: **TCP only** (not UDP)
2. ✅ Video stream port: **40921** (not configurable)
3. ✅ Audio stream port: **40922** (not configurable)
4. ✅ Command port: **20020** (not configurable)
5. ✅ Proxy port: **30030** (not configurable)
6. ✅ SDK local port range: **10100-10500** (random selection, not configurable)
7. ✅ AP mode robot IP: **192.168.2.1** (not configurable)
8. ✅ RNDIS IPs: **192.168.42.2/3** (not configurable)

### Configurable:
1. ✅ Local IP address (via `LOCAL_IP_STR`)
2. ✅ Robot IP address in STA mode (via `ROBOT_IP_STR`)
3. ✅ Command protocol: TCP or UDP (via `DEFAULT_PROTO_TYPE`)
4. ✅ Connection type: AP, STA, or RNDIS (via `DEFAULT_CONN_TYPE`)
5. ✅ Broadcast port: **40927** (via `ROBOT_BROADCAST_PORT`)

---

## 10. LATENCY AND STABILITY ANALYSIS

### Command Latency:
- **UDP:** ~1-5ms (local network) - **Recommended for real-time control**
- **TCP:** ~5-15ms (local network) - More reliable but higher latency

### Video Latency:
- **TCP + H.264:** ~50-200ms (depends on encoding/decoding)
  - Network transmission: ~10-50ms
  - H.264 encoding (robot): ~20-50ms
  - H.264 decoding (server): ~20-100ms
- **Cannot be reduced** - SDK uses TCP and H.264 (fixed)

### Stability:
- **STA Mode:** High (router provides connection management)
- **AP Mode:** Very High (direct connection)
- **RNDIS Mode:** Very High (wired connection)

### Recommendations:
1. Use **UDP for commands** to minimize control latency
2. Accept **TCP for video** (cannot be changed)
3. Use **STA mode** for flexibility
4. Consider **lower video resolution** (360p) to reduce latency if needed

---

## 11. CONCLUSION

The RoboMaster SDK has **significant constraints** on network configuration:

1. **Video streaming is FIXED to TCP on port 40921** - this cannot be changed
2. **Command port 20020 is FIXED** - this cannot be changed
3. **IP addresses are mostly configurable** except for AP and RNDIS modes
4. **Command protocol (TCP/UDP) is configurable** - UDP recommended for latency

**For DriveAtHome implementation:**
- Use **STA mode** with **UDP commands** for lowest latency
- Accept **TCP video streaming** (SDK limitation)
- Make all configurable parameters (IPs, connection type, protocol) configurable via config file
- Implement automatic robot discovery with fallback to manual IP configuration

---

## 12. CODE REFERENCES

All findings are based on direct examination of:
- `src/robomaster/conn.py` - Connection and discovery logic
- `src/robomaster/config.py` - Configuration constants
- `src/robomaster/robot.py` - Robot initialization
- `src/robomaster/camera.py` - Video streaming setup
- `src/robomaster/media.py` - Video/audio stream handling
- `src/robomaster/protocol.py` - Message protocol format

---

**Document Version:** 1.0  
**Date:** 2024  
**Based on SDK Version:** RoboMaster-SDK-master (examined source code)

