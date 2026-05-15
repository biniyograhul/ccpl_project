"""
Optical Switch Reader Service
Reads optical power levels from switch web interface.
"""

import re
from typing import Dict, Tuple, Optional

import requests
from requests.auth import HTTPBasicAuth


def parse_optical_values(html_content: str) -> Dict[int, float]:
    """
    Parse optical power values from HTML content.

    Tries, in order:
      1. setpra(ina|inb|inc, value, ...)
      2. setpra(in1|in2|..., value, ...)
      3. optical_inputX = value
      4. Port X: value dBm
    """
    readings: Dict[int, float] = {}

    # Pattern 1a: setpra(ina,-1.3,1); setpra(inb,-0.3,1); [optional inc]
    # Example:
    #   setpra(ina,-1.3,1);setpra(inb,-0.3,1);setpra(out,-1.3,1);
    pattern1_named = r"setpra\((in[abc]),\s*([+-]?\d+(?:\.\d+)?)"
    matches_named = re.findall(pattern1_named, html_content)

    for name, value in matches_named:
        # Map ina -> port 1, inb -> port 2, inc -> port 3
        port_num = ord(name[-1]) - ord("a") + 1  # a=1, b=2, c=3
        readings[port_num] = float(value)

    # Pattern 1b: fallback for devices that use in1, in2, ...
    if not readings:
        pattern1_numeric = r"setpra\(in(\d+),\s*([+-]?\d+(?:\.\d+)?)"
        matches_numeric = re.findall(pattern1_numeric, html_content)
        for port, value in matches_numeric:
            readings[int(port)] = float(value)

    # Pattern 2: optical_inputX = value format
    if not readings:
        pattern2 = r"optical_input(\d+)\s*=\s*([+-]?\d+(?:\.\d+)?)"
        matches = re.findall(pattern2, html_content)
        for port, value in matches:
            readings[int(port)] = float(value)

    # Pattern 3: Port X: value dBm format
    if not readings:
        pattern3 = r"Port\s*(\d+):\s*([+-]?\d+(?:\.\d+)?)\s*dBm"
        matches = re.findall(pattern3, html_content, re.IGNORECASE)
        for port, value in matches:
            readings[int(port)] = float(value)

    return readings


def read_optical(device) -> Dict[int, float]:
    """
    Read optical power levels from device.

    Args:
        device: NetworkDevice model instance

    Returns:
        Dictionary of {port_number: power_level_in_dBm}
    """
    try:
        response = requests.get(
            f"http://{device.ip_address}",  # adjust path if needed
            auth=HTTPBasicAuth(device.username, device.password),
            timeout=5,
            verify=False,  # many devices use self-signed certs
        )
        #print(response)
        response.raise_for_status()
    except requests.Timeout as e:
        print(f"Timeout reading optical device: {device.ip_address}: {e}")
        return {}
    except requests.RequestException as e:
        print(f"Error reading optical device {device.ip_address}: {e}")
        return {}
    except Exception as e:
        print(f"Unexpected error for {device.ip_address}: {e}")
        return {}

    html_content = response.text
    #print(html_content)
    readings = parse_optical_values(html_content)
    print(f"optical readings ({device.name}): {readings}")

    # Normalize to actual ports defined in DB (DevicePort with related_name="ports")
    if hasattr(device, "ports"):
        normalized: Dict[int, float] = {}
        for port in device.ports.all():
            normalized[port.port_number] = readings.get(port.port_number)
        return normalized

    return readings


def read_optical_safe(device) -> Tuple[Dict[int, float], Optional[str]]:
    """
    Safe version that returns (readings, error_message).
    Never raises.
    """
    try:
        readings = read_optical(device)
        return readings, None
    except Exception as e:
        return {}, str(e)