"""
RF Switch Reader Service
Reads RF signal levels from switch web interface.
"""

import re
from typing import Dict, Tuple, Optional

import requests
from requests.auth import HTTPBasicAuth


def parse_rf_values(html_content: str) -> Dict[int, float]:
    """
    Parse RF/Optical signal values from HTML content.

    Handles formats like:
      - setpra(ina, 90.0, 1)
      - setpra(inb, 92.0, 1)
      - setpra(out1, 90.0, 1)
      - setpra(rf1, 85.5, 1)
      - rf_inputX = value
      - RF Port X: value dBuV
    """
    readings: Dict[int, float] = {}

    # Port name to number mapping
    port_mapping = {
        # Input ports (ina, inb, inc, ind -> 1, 2, 3, 4)
        'ina': 1, 'in_a': 1, 'input_a': 1, 'in1': 1, 'input1': 1,
        'inb': 2, 'in_b': 2, 'input_b': 2, 'in2': 2, 'input2': 2,
        'inc': 3, 'in_c': 3, 'input_c': 3, 'in3': 3, 'input3': 3,
        'ind': 4, 'in_d': 4, 'input_d': 4, 'in4': 4, 'input4': 4,
        
        # Output ports (out1, out2 -> 5, 6, 7, 8)
        'out1': 5, 'output1': 5, 'outa': 5, 'out_a': 5,
        'out2': 6, 'output2': 6, 'outb': 6, 'out_b': 6,
        'out3': 7, 'output3': 7, 'outc': 7, 'out_c': 7,
        'out4': 8, 'output4': 8, 'outd': 8, 'out_d': 8,
        
        # RF ports
        'rf1': 1, 'rf2': 2, 'rf3': 3, 'rf4': 4,
        'rf5': 5, 'rf6': 6, 'rf7': 7, 'rf8': 8,
    }
    
    # Names to skip (non-port values like voltage, temperature)
    skip_names = {'unt', 'v1', 'v2', 'v3', 'v4', 'temp', 'temperature', 'voltage', 'unit'}

    # ============================================================
    # Pattern 1: setpra(name, value, flag) format
    # Examples: setpra(ina,90.0,1); setpra(inb,92.0,1); setpra(out1,90.0,1);
    # ============================================================
    pattern1 = r"setpra\s*\(\s*(\w+)\s*,\s*([-\d.]+)\s*(?:,\s*\d+\s*)?\)"
    matches = re.findall(pattern1, html_content, re.IGNORECASE)
    
    for name, value in matches:
        name_lower = name.lower().strip()
        
        # Skip non-port values
        if name_lower in skip_names:
            continue
        
        try:
            float_value = float(value)
            
            # Get port number from mapping
            if name_lower in port_mapping:
                port_num = port_mapping[name_lower]
                readings[port_num] = float_value
            else:
                # Try to extract number from name (e.g., rf1, port2)
                num_match = re.search(r'(\d+)', name)
                if num_match:
                    port_num = int(num_match.group(1))
                    readings[port_num] = float_value
                    
        except (ValueError, TypeError):
            pass

    # ============================================================
    # Pattern 2: setpra(rfX, value) format (if Pattern 1 didn't find RF ports)
    # ============================================================
    if not readings:
        pattern2 = r"setpra\s*\(\s*rf(\d+)\s*,\s*([-\d.]+)"
        matches = re.findall(pattern2, html_content, re.IGNORECASE)
        for port, value in matches:
            try:
                readings[int(port)] = float(value)
            except (ValueError, TypeError):
                pass

    # ============================================================
    # Pattern 3: rf_inputX = value format
    # ============================================================
    if not readings:
        pattern3 = r"rf_input(\d+)\s*=\s*([-\d.]+)"
        matches = re.findall(pattern3, html_content, re.IGNORECASE)
        for port, value in matches:
            try:
                readings[int(port)] = float(value)
            except (ValueError, TypeError):
                pass

    # ============================================================
    # Pattern 4: RF Port X: value dBuV format
    # ============================================================
    if not readings:
        pattern4 = r"RF\s*Port\s*(\d+)\s*[:\s]+\s*([-\d.]+)\s*(?:dBuV|dBm)?"
        matches = re.findall(pattern4, html_content, re.IGNORECASE)
        for port, value in matches:
            try:
                readings[int(port)] = float(value)
            except (ValueError, TypeError):
                pass

    return readings

def read_rf(device) -> Dict[int, float]:
    """
    Read RF signal levels from device.

    Args:
        device: NetworkDevice model instance

    Returns:
        Dictionary of {port_number: signal_level_in_dBuV}
    """
    try:
        response = requests.get(
            f"http://{device.ip_address}",  # adjust path if needed
            auth=HTTPBasicAuth(device.username, device.password),
            timeout=5,
            verify=False,  # many devices use self-signed certs
        )
        #print(f"rf response: {response}")
        response.raise_for_status()
    except requests.Timeout as e:
        print(f"Timeout reading RF device: {device.ip_address}: {e}")
        return {}
    except requests.RequestException as e:
        print(f"Error reading RF device {device.ip_address}: {e}")
        return {}
    except Exception as e:
        print(f"Unexpected error for {device.ip_address}: {e}")
        return {}

    html_content = response.text
    #print(html_content)

    # Normalize to actual ports defined in DB
    readings = parse_rf_values(html_content)
    print(f"rf readings ({device.name}): {readings}")

    # Normalize to actual ports defined in DB
    if hasattr(device, "ports"):
        normalized: Dict[int, float] = {}
        for port in device.ports.all():
            normalized[port.port_number] = readings.get(port.port_number)
        return normalized

    return readings


def read_rf_safe(device) -> Tuple[Dict[int, float], Optional[str]]:
    """
    Safe version that returns (readings, error_message).
    Never raises.
    """
    try:
        readings = read_rf(device)
        return readings, None
    except Exception as e:
        return {}, str(e)