"""
Ping Service - Check if device is reachable
"""
import subprocess
import platform
import subprocess





def ping_device(ip):
    try:
        result = subprocess.run(
            ["ping", "-c", "1", "-W", "1", ip],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        return 1 if result.returncode == 0 else None
    except Exception:
        return None







def ping_device(ip_address: str, timeout: int = 2) -> float | None:
    """
    Ping a device and return latency in milliseconds.
    
    Args:
        ip_address: IP address to ping
        timeout: Timeout in seconds
        
    Returns:
        Latency in ms if successful, None if failed
    """
    try:
        # Determine OS-specific ping command
        system = platform.system().lower()
        
        if system == "windows":
            # Windows: -n count, -w timeout in ms
            cmd = ["ping", "-n", "1", "-w", str(timeout * 1000), ip_address]
        else:
            # Linux/Mac: -c count, -W timeout in seconds
            cmd = ["ping", "-c", "1", "-W", str(timeout), ip_address]
        
        # Execute ping
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 2
        )
        
        if result.returncode == 0:
            # Parse latency from output
            output = result.stdout
            
            if system == "windows":
                # Windows output: "time=XXms" or "time<1ms"
                if "time=" in output:
                    import re
                    match = re.search(r"time[=<](\d+)", output)
                    if match:
                        return float(match.group(1))
                elif "time<1ms" in output:
                    return 0.5
            else:
                # Linux/Mac output: "time=XX.XX ms"
                import re
                match = re.search(r"time=(\d+\.?\d*)", output)
                if match:
                    return float(match.group(1))
            
            # Ping succeeded but couldn't parse time
            return 1.0
        
        return None
        
    except subprocess.TimeoutExpired:
        return None
    except Exception as e:
        print(f"Ping error for {ip_address}: {e}")
        return None


def ping_device_simple(ip_address: str) -> bool:
    """
    Simple ping check - just returns True/False
    """
    return ping_device(ip_address) is not None