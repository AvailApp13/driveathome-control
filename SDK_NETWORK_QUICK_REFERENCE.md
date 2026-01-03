# RoboMaster SDK Network Parameters - Quick Reference

## FIXED PARAMETERS (Cannot be changed)

| Parameter | Value | Notes |
|-----------|-------|-------|
| **Video Stream Protocol** | TCP | **FIXED** - SDK does not support UDP video |
| **Video Stream Port** | 40921 | **FIXED** - Cannot be changed |
| **Audio Stream Port** | 40922 | **FIXED** - Cannot be changed |
| **Command Port** | 20020 | **FIXED** - Cannot be changed |
| **Proxy Port** | 30030 | **FIXED** - Used for connection negotiation |
| **SDK Local Port Range** | 10100-10500 | **DYNAMIC** - Randomly selected by SDK |
| **AP Mode Robot IP** | 192.168.2.1 | **FIXED** - Cannot be changed |
| **RNDIS Robot IP** | 192.168.42.2 | **FIXED** - Cannot be changed |
| **RNDIS Local IP** | 192.168.42.3 | **FIXED** - Cannot be changed |

## CONFIGURABLE PARAMETERS

| Parameter | Default | How to Configure |
|-----------|---------|------------------|
| **Local IP** | Auto-detect | `config.LOCAL_IP_STR = "192.168.1.50"` |
| **Robot IP (STA)** | Auto-discover | `config.ROBOT_IP_STR = "192.168.1.100"` |
| **Command Protocol** | UDP | `config.DEFAULT_PROTO_TYPE = "tcp"` or `"udp"` |
| **Connection Type** | AP | `config.DEFAULT_CONN_TYPE = "sta"`, `"ap"`, or `"rndis"` |
| **Broadcast Port** | 40927 | `config.ROBOT_BROADCAST_PORT = 45678` |

## RECOMMENDED CONFIGURATION FOR DRIVEATHOME

### Network Setup: STA Mode (Wi-Fi Station)

```python
# Recommended configuration
import robomaster.config as rm_config

# Connection settings
CONNECTION_TYPE = "sta"  # Robot and server on same Wi-Fi
COMMAND_PROTOCOL = "udp"  # Lower latency for real-time control

# IP addresses (optional - auto-detection works)
rm_config.LOCAL_IP_STR = None  # Auto-detect, or set: "192.168.1.50"
rm_config.ROBOT_IP_STR = None   # Auto-discover, or set: "192.168.1.100"

# Initialize robot
robot.initialize(conn_type="sta", proto_type="udp")
```

### Network Ports Summary

```
Discovery:     UDP 40927  (robot discovery)
Commands:      UDP 20020  (control commands - UDP for low latency)
Video:         TCP 40921  (video stream - TCP is FIXED by SDK)
Audio:         TCP 40922  (audio stream - TCP is FIXED by SDK)
SDK Local:     TCP/UDP 10100-10500 (random, selected by SDK)
```

## PROTOCOL BREAKDOWN

### Commands (Control)
- **Protocol:** UDP (recommended) or TCP (configurable)
- **Port:** 20020 (fixed)
- **Latency:** UDP ~1-5ms, TCP ~5-15ms
- **SDK Limitation:** Port cannot be changed

### Video Stream
- **Protocol:** TCP (FIXED - cannot be changed)
- **Port:** 40921 (FIXED - cannot be changed)
- **Codec:** H.264
- **Latency:** ~50-200ms (includes encoding/decoding)
- **SDK Limitation:** Protocol and port are hardcoded

## CONNECTION MODES COMPARISON

| Mode | Robot IP | Server IP | Internet Access | Latency | Use Case |
|------|----------|-----------|-----------------|---------|----------|
| **STA** | DHCP | DHCP | ✅ Yes | Low | **Recommended** |
| **AP** | 192.168.2.1 | 192.168.2.x | ❌ No | Very Low | Direct connection |
| **RNDIS** | 192.168.42.2 | 192.168.42.3 | ❌ No | Very Low | USB cable |

## KEY FINDINGS

1. ✅ **Video streaming uses TCP on port 40921** - This is FIXED by the SDK and cannot be changed
2. ✅ **Command port 20020 is FIXED** - Cannot be changed
3. ✅ **Command protocol (TCP/UDP) is configurable** - Use UDP for lower latency
4. ✅ **IP addresses are configurable in STA mode** - Can be auto-discovered or manually set
5. ⚠️ **SDK local port is randomly selected** - Range 10100-10500, cannot be fixed

## IMPLEMENTATION CHECKLIST

- [ ] Configure connection type (STA recommended)
- [ ] Set command protocol to UDP for low latency
- [ ] Make robot IP configurable (with auto-discovery fallback)
- [ ] Make local IP configurable (with auto-detection fallback)
- [ ] Accept TCP video streaming (SDK limitation)
- [ ] Use port 40921 for video (SDK limitation)
- [ ] Use port 20020 for commands (SDK limitation)
- [ ] Implement robot discovery on port 40927

## LATENCY OPTIMIZATION

**Commands:**
- ✅ Use UDP protocol (configurable)
- ✅ Use STA mode (low network latency)

**Video:**
- ⚠️ TCP is fixed (cannot use UDP)
- ✅ Use lower resolution (360p) to reduce encoding time
- ⚠️ H.264 encoding/decoding adds ~50-150ms (unavoidable)

---

**For detailed analysis, see:** `SDK_NETWORK_ANALYSIS.md`

