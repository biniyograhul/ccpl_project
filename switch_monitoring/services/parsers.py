"""
Network Monitoring System - Device Parsers and Fetchers
=======================================================
Handles HTTP communication with devices and HTML parsing.

Supports:
- Optical Switch (OFSW-2x1) HTML parsing
- RF Switch (HRS-201) HTML parsing
- JavaScript value extraction (setpra(), etc.)
- Robust error handling

Author: SITI Networks NMS Team
Version: 1.0.0
"""
# switch_monitoring/services/parsers.py



import re
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Optional, Dict, Any, Tuple
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

from django.utils import timezone
from django.conf import settings
from bs4 import BeautifulSoup




def parse_html_table(html):
    soup = BeautifulSoup(html, "html.parser")
    data = {}

    for row in soup.select("tr"):
        cols = row.find_all("td")
        if len(cols) >= 2:
            try:
                port = int(cols[0].text.strip())
                value = float(cols[1].text.strip())
                data[port] = value
            except:
                pass

    return data



# Configure logging
logger = logging.getLogger('nms.parsers')


# =============================================================================
# DATA CLASSES FOR PARSED RESULTS
# =============================================================================

@dataclass
class OpticalReadingData:
    """Parsed optical switch reading data."""
    input1_power: Optional[Decimal] = None
    input2_power: Optional[Decimal] = None
    output_power: Optional[Decimal] = None
    active_input: str = ''
    is_valid: bool = True
    error_message: str = ''
    raw_html: str = ''
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'input1_power': self.input1_power,
            'input2_power': self.input2_power,
            'output_power': self.output_power,
            'active_input': self.active_input,
            'is_valid': self.is_valid,
        }


@dataclass
class RFReadingData:
    """Parsed RF switch reading data."""
    input_a_level: Optional[Decimal] = None
    input_b_level: Optional[Decimal] = None
    output_level: Optional[Decimal] = None
    active_input: str = ''
    is_valid: bool = True
    error_message: str = ''
    raw_html: str = ''
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'input_a_level': self.input_a_level,
            'input_b_level': self.input_b_level,
            'output_level': self.output_level,
            'active_input': self.active_input,
            'is_valid': self.is_valid,
        }


@dataclass
class FetchResult:
    """Result of fetching device data."""
    success: bool
    html_content: str = ''
    status_code: int = 0
    error_message: str = ''
    response_time_ms: float = 0.0


# =============================================================================
# HTTP CLIENT WITH CONNECTION POOLING
# =============================================================================

class DeviceHTTPClient:
    """
    HTTP client for fetching device pages.
    
    Features:
    - Connection pooling for efficiency
    - Automatic retries with backoff
    - Configurable timeouts
    - HTTP Basic Authentication
    """
    
    # Singleton session for connection pooling
    _session: Optional[requests.Session] = None
    
    @classmethod
    def get_session(cls) -> requests.Session:
        """
        Get or create the shared session with connection pooling.
        
        Configured for:
        - 100 connections (for 100 devices)
        - Retry logic for transient failures
        - Keep-alive for efficiency
        """
        if cls._session is None:
            cls._session = requests.Session()
            
            # Configure retry strategy
            retry_strategy = Retry(
                total=2,  # Max 2 retries
                backoff_factor=0.5,  # 0.5s, 1s backoff
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["GET"],
            )
            
            # Configure adapter with connection pooling
            adapter = HTTPAdapter(
                pool_connections=50,  # Connection pool size
                pool_maxsize=100,     # Max connections per pool
                max_retries=retry_strategy,
                pool_block=False,
            )
            
            cls._session.mount('http://', adapter)
            cls._session.mount('https://', adapter)
            
            # Default headers
            cls._session.headers.update({
                'User-Agent': 'SITI-NMS/1.0',
                'Accept': 'text/html,application/xhtml+xml',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
            })
        
        return cls._session
    
    @classmethod
    def reset_session(cls):
        """Reset the session (useful for testing or after errors)."""
        if cls._session:
            cls._session.close()
            cls._session = None
    
    @classmethod
    def fetch_page(
        cls,
        url: str,
        username: str,
        password: str,
        timeout: int = 10
    ) -> FetchResult:
        """
        Fetch a page from a device.
        
        Args:
            url: Full URL to fetch
            username: HTTP Basic Auth username
            password: HTTP Basic Auth password
            timeout: Request timeout in seconds
            
        Returns:
            FetchResult with success status and content
        """
        session = cls.get_session()
        start_time = timezone.now()
        
        try:
            response = session.get(
                url,
                auth=(username, password),
                timeout=timeout,
                verify=False,  # Many devices use self-signed certs
                allow_redirects=True,
            )
            
            response_time_ms = (timezone.now() - start_time).total_seconds() * 1000
            
            if response.status_code == 200:
                return FetchResult(
                    success=True,
                    html_content=response.text,
                    status_code=response.status_code,
                    response_time_ms=response_time_ms,
                )
            else:
                return FetchResult(
                    success=False,
                    status_code=response.status_code,
                    error_message=f"HTTP {response.status_code}: {response.reason}",
                    response_time_ms=response_time_ms,
                )
                
        except requests.exceptions.Timeout:
            return FetchResult(
                success=False,
                error_message=f"Connection timeout after {timeout}s",
            )
        except requests.exceptions.ConnectionError as e:
            return FetchResult(
                success=False,
                error_message=f"Connection error: {str(e)}",
            )
        except requests.exceptions.RequestException as e:
            return FetchResult(
                success=False,
                error_message=f"Request error: {str(e)}",
            )


# =============================================================================
# BASE PARSER CLASS
# =============================================================================

class BaseDeviceParser(ABC):
    """
    Abstract base class for device parsers.
    
    Provides common parsing utilities and defines the interface
    that all device parsers must implement.
    """
    
    # Common regex patterns
    NUMERIC_PATTERN = re.compile(r'[-+]?\d*\.?\d+')
    
    @staticmethod
    def extract_decimal(text: str) -> Optional[Decimal]:
        """
        Extract a decimal number from text.
        
        Args:
            text: Text that may contain a number
            
        Returns:
            Decimal value or None if not found/invalid
        """
        if not text:
            return None
            
        # Clean the text
        text = text.strip()
        
        # Try to find a number pattern
        match = re.search(r'[-+]?\d+\.?\d*', text)
        if match:
            try:
                return Decimal(match.group())
            except InvalidOperation:
                return None
        return None
    
    @staticmethod
    def is_valid_power_reading(value: Optional[Decimal]) -> bool:
        """
        Check if an optical power reading is within valid range.
        
        Valid range: -50 dBm to +10 dBm (typical for optical)
        """
        if value is None:
            return False
        return Decimal('-50') <= value <= Decimal('10')
    
    @staticmethod
    def is_valid_rf_reading(value: Optional[Decimal]) -> bool:
        """
        Check if an RF level reading is within valid range.
        
        Valid range: 0 dBuV to 130 dBuV (typical for RF)
        """
        if value is None:
            return False
        return Decimal('0') <= value <= Decimal('130')
    
    @abstractmethod
    def parse(self, html_content: str) -> Any:
        """Parse HTML content and return structured data."""
        pass


# =============================================================================
# OPTICAL SWITCH PARSER
# =============================================================================

class OpticalSwitchParser(BaseDeviceParser):
    """
    Parser for Optical Switch (OFSW-2x1) monitor page.
    
    Handles multiple HTML formats:
    1. JavaScript-based values (setpra(), setprb(), setpro())
    2. Table-based layouts
    3. Direct element values
    
    Example JavaScript format:
        function setpra(){document.getElementById("pra").innerHTML="-12.5";}
        function setprb(){document.getElementById("prb").innerHTML="-15.2";}
        function setpro(){document.getElementById("pro").innerHTML="-10.8";}
    
    Example Table format:
        <tr><td>Input 1 Power</td><td>-12.5 dBm</td></tr>
    """
    
    # Regex patterns for JavaScript value extraction
    JS_PATTERNS = {
        # Pattern for: setpra(){document.getElementById("pra").innerHTML="-12.5";}
        'input1': [
            re.compile(r'setpra\s*\(\s*\)\s*\{[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)["\']?', re.IGNORECASE),
            re.compile(r'getElementById\s*\(\s*["\']pra["\']\s*\)[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
            re.compile(r'pra["\'\s]*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        ],
        'input2': [
            re.compile(r'setprb\s*\(\s*\)\s*\{[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)["\']?', re.IGNORECASE),
            re.compile(r'getElementById\s*\(\s*["\']prb["\']\s*\)[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
            re.compile(r'prb["\'\s]*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        ],
        'output': [
            re.compile(r'setpro\s*\(\s*\)\s*\{[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)["\']?', re.IGNORECASE),
            re.compile(r'getElementById\s*\(\s*["\']pro["\']\s*\)[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
            re.compile(r'pro["\'\s]*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        ],
    }
    
    # Alternative patterns for direct variable assignments
    VAR_PATTERNS = {
        'input1': re.compile(r'(?:input1|in1|power1|pwr1)\s*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        'input2': re.compile(r'(?:input2|in2|power2|pwr2)\s*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        'output': re.compile(r'(?:output|out|pout|pwrout)\s*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
    }
    
    # Pattern for active input detection
    ACTIVE_INPUT_PATTERNS = [
        re.compile(r'active\s*(?:input|channel)\s*[=:]\s*["\']?(\d)["\']?', re.IGNORECASE),
        re.compile(r'selected\s*[=:]\s*["\']?(\d)["\']?', re.IGNORECASE),
        re.compile(r'input\s*(\d)\s*(?:is\s+)?active', re.IGNORECASE),
    ]
    
    def parse(self, html_content: str) -> OpticalReadingData:
        """
        Parse optical switch HTML and extract power readings.
        
        Args:
            html_content: Raw HTML from /monitor.htm
            
        Returns:
            OpticalReadingData with extracted values
        """
        result = OpticalReadingData(raw_html=html_content[:5000])  # Store first 5KB for debugging
        
        if not html_content:
            result.is_valid = False
            result.error_message = "Empty HTML content"
            return result
        
        try:
            # Try JavaScript-based parsing first
            result.input1_power = self._extract_js_value(html_content, 'input1')
            result.input2_power = self._extract_js_value(html_content, 'input2')
            result.output_power = self._extract_js_value(html_content, 'output')
            
            # If JS parsing didn't work, try BeautifulSoup table parsing
            if all(v is None for v in [result.input1_power, result.input2_power, result.output_power]):
                self._parse_table_format(html_content, result)
            
            # Try to extract active input
            result.active_input = self._extract_active_input(html_content)
            
            # Validate readings
            readings = [result.input1_power, result.input2_power, result.output_power]
            valid_readings = [r for r in readings if r is not None]
            
            if not valid_readings:
                result.is_valid = False
                result.error_message = "No valid power readings found"
            elif not all(self.is_valid_power_reading(r) for r in valid_readings):
                # Some readings out of range - flag but don't fail
                logger.warning(f"Some optical readings out of expected range: {readings}")
                # Still mark as valid - device might have unusual conditions
            
        except Exception as e:
            logger.exception("Error parsing optical switch HTML")
            result.is_valid = False
            result.error_message = f"Parse error: {str(e)}"
        
        return result
    
    def _extract_js_value(self, html: str, field: str) -> Optional[Decimal]:
        """Extract value using JavaScript patterns."""
        patterns = self.JS_PATTERNS.get(field, [])
        
        for pattern in patterns:
            match = pattern.search(html)
            if match:
                try:
                    return Decimal(match.group(1))
                except (InvalidOperation, IndexError):
                    continue
        
        # Try variable pattern as fallback
        var_pattern = self.VAR_PATTERNS.get(field)
        if var_pattern:
            match = var_pattern.search(html)
            if match:
                try:
                    return Decimal(match.group(1))
                except (InvalidOperation, IndexError):
                    pass
        
        return None
    
    def _parse_table_format(self, html: str, result: OpticalReadingData):
        """Parse table-based HTML format using BeautifulSoup."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # Look for table cells with power values
        for row in soup.find_all('tr'):
            cells = row.find_all(['td', 'th'])
            if len(cells) >= 2:
                label = cells[0].get_text().strip().lower()
                value_text = cells[1].get_text().strip()
                
                # Match input/output labels
                if 'input' in label and '1' in label:
                    result.input1_power = self.extract_decimal(value_text)
                elif 'input' in label and '2' in label:
                    result.input2_power = self.extract_decimal(value_text)
                elif 'output' in label:
                    result.output_power = self.extract_decimal(value_text)
        
        # Also try span/div with specific IDs
        for elem_id, attr in [('pra', 'input1_power'), ('prb', 'input2_power'), ('pro', 'output_power')]:
            elem = soup.find(id=elem_id)
            if elem:
                value = self.extract_decimal(elem.get_text())
                if value is not None:
                    setattr(result, attr, value)
    
    def _extract_active_input(self, html: str) -> str:
        """Extract which input is currently active/selected."""
        for pattern in self.ACTIVE_INPUT_PATTERNS:
            match = pattern.search(html)
            if match:
                return match.group(1)
        
        # Check for visual indicators in HTML (class names, etc.)
        soup = BeautifulSoup(html, 'html.parser')
        
        # Look for elements with 'active' class
        active_elem = soup.find(class_=re.compile(r'active', re.IGNORECASE))
        if active_elem:
            text = active_elem.get_text().lower()
            if '1' in text or 'a' in text:
                return '1'
            elif '2' in text or 'b' in text:
                return '2'
        
        return ''


# =============================================================================
# RF SWITCH PARSER
# =============================================================================

class RFSwitchParser(BaseDeviceParser):
    """
    Parser for RF Switch (HRS-201) monitor page.
    
    Handles RF level readings in dBuV format.
    Similar structure to optical parser but with RF-specific patterns.
    
    Example HTML format:
        <td>Input A Level</td><td id="leva">85.5 dBuV</td>
        <td>Input B Level</td><td id="levb">82.3 dBuV</td>
        <td>Output Level</td><td id="levo">84.0 dBuV</td>
    
    Example JavaScript format:
        function setleva(){document.getElementById("leva").innerHTML="85.5";}
    """
    
    # Regex patterns for JavaScript value extraction
    JS_PATTERNS = {
        'input_a': [
            re.compile(r'setleva\s*\(\s*\)\s*\{[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)["\']?', re.IGNORECASE),
            re.compile(r'getElementById\s*\(\s*["\']leva["\']\s*\)[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
            re.compile(r'leva["\'\s]*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        ],
        'input_b': [
            re.compile(r'setlevb\s*\(\s*\)\s*\{[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)["\']?', re.IGNORECASE),
            re.compile(r'getElementById\s*\(\s*["\']levb["\']\s*\)[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
            re.compile(r'levb["\'\s]*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        ],
        'output': [
            re.compile(r'setlevo\s*\(\s*\)\s*\{[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)["\']?', re.IGNORECASE),
            re.compile(r'getElementById\s*\(\s*["\']levo["\']\s*\)[^}]*innerHTML\s*=\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
            re.compile(r'levo["\'\s]*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        ],
    }
    
    # Alternative patterns for direct variable assignments
    VAR_PATTERNS = {
        'input_a': re.compile(r'(?:inputa|ina|rfa|levela)\s*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        'input_b': re.compile(r'(?:inputb|inb|rfb|levelb)\s*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
        'output': re.compile(r'(?:output|out|rfout|levelout)\s*[=:]\s*["\']?([-+]?\d+\.?\d*)', re.IGNORECASE),
    }
    
    # Pattern for active input detection
    ACTIVE_INPUT_PATTERNS = [
        re.compile(r'active\s*(?:input|channel)\s*[=:]\s*["\']?([AB])["\']?', re.IGNORECASE),
        re.compile(r'selected\s*[=:]\s*["\']?([AB])["\']?', re.IGNORECASE),
        re.compile(r'input\s*([AB])\s*(?:is\s+)?active', re.IGNORECASE),
    ]
    
    def parse(self, html_content: str) -> RFReadingData:
        """
        Parse RF switch HTML and extract level readings.
        
        Args:
            html_content: Raw HTML from /monitor.htm
            
        Returns:
            RFReadingData with extracted values
        """
        result = RFReadingData(raw_html=html_content[:5000])
        
        if not html_content:
            result.is_valid = False
            result.error_message = "Empty HTML content"
            return result
        
        try:
            # Try JavaScript-based parsing first
            result.input_a_level = self._extract_js_value(html_content, 'input_a')
            result.input_b_level = self._extract_js_value(html_content, 'input_b')
            result.output_level = self._extract_js_value(html_content, 'output')
            
            # If JS parsing didn't work, try BeautifulSoup table parsing
            if all(v is None for v in [result.input_a_level, result.input_b_level, result.output_level]):
                self._parse_table_format(html_content, result)
            
            # Try to extract active input
            result.active_input = self._extract_active_input(html_content)
            
            # Validate readings
            readings = [result.input_a_level, result.input_b_level, result.output_level]
            valid_readings = [r for r in readings if r is not None]
            
            if not valid_readings:
                result.is_valid = False
                result.error_message = "No valid RF readings found"
            elif not all(self.is_valid_rf_reading(r) for r in valid_readings):
                logger.warning(f"Some RF readings out of expected range: {readings}")
            
        except Exception as e:
            logger.exception("Error parsing RF switch HTML")
            result.is_valid = False
            result.error_message = f"Parse error: {str(e)}"
        
        return result
    
    def _extract_js_value(self, html: str, field: str) -> Optional[Decimal]:
        """Extract value using JavaScript patterns."""
        patterns = self.JS_PATTERNS.get(field, [])
        
        for pattern in patterns:
            match = pattern.search(html)
            if match:
                try:
                    return Decimal(match.group(1))
                except (InvalidOperation, IndexError):
                    continue
        
        # Try variable pattern as fallback
        var_pattern = self.VAR_PATTERNS.get(field)
        if var_pattern:
            match = var_pattern.search(html)
            if match:
                try:
                    return Decimal(match.group(1))
                except (InvalidOperation, IndexError):
                    pass
        
        return None
    
    def _parse_table_format(self, html: str, result: RFReadingData):
        """Parse table-based HTML format using BeautifulSoup."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # Look for table cells with RF level values
        for row in soup.find_all('tr'):
            cells = row.find_all(['td', 'th'])
            if len(cells) >= 2:
                label = cells[0].get_text().strip().lower()
                value_text = cells[1].get_text().strip()
                
                # Match input/output labels
                if 'input' in label and ('a' in label or '1' in label):
                    result.input_a_level = self.extract_decimal(value_text)
                elif 'input' in label and ('b' in label or '2' in label):
                    result.input_b_level = self.extract_decimal(value_text)
                elif 'output' in label:
                    result.output_level = self.extract_decimal(value_text)
        
        # Also try span/div with specific IDs
        for elem_id, attr in [('leva', 'input_a_level'), ('levb', 'input_b_level'), ('levo', 'output_level')]:
            elem = soup.find(id=elem_id)
            if elem:
                value = self.extract_decimal(elem.get_text())
                if value is not None:
                    setattr(result, attr, value)
    
    def _extract_active_input(self, html: str) -> str:
        """Extract which input is currently active/selected."""
        for pattern in self.ACTIVE_INPUT_PATTERNS:
            match = pattern.search(html)
            if match:
                return match.group(1).upper()
        
        # Check for visual indicators in HTML
        soup = BeautifulSoup(html, 'html.parser')
        
        active_elem = soup.find(class_=re.compile(r'active', re.IGNORECASE))
        if active_elem:
            text = active_elem.get_text().upper()
            if 'A' in text or '1' in text:
                return 'A'
            elif 'B' in text or '2' in text:
                return 'B'
        
        return ''


# =============================================================================
# ALERT MANAGER SERVICE
# =============================================================================

class AlertManager:
    """
    Manages alert lifecycle: creation, updates, and closure.
    
    Features:
    - Creates alerts when values cross thresholds
    - Updates existing alerts with new values
    - Closes alerts when values recover
    - Maintains alert history
    """
    
    def __init__(self):
        # Import here to avoid circular imports
        from .models import Alert, AlertHistory, IssueType, DevicePort
        self.Alert = Alert
        self.AlertHistory = AlertHistory
        self.IssueType = IssueType
        self.DevicePort = DevicePort
    
    def evaluate_optical_readings(
        self,
        device,
        reading_data: OpticalReadingData
    ) -> Tuple[int, int]:
        """
        Evaluate optical readings and manage alerts.
        
        Args:
            device: NetworkDevice instance
            reading_data: Parsed optical reading data
            
        Returns:
            Tuple of (alerts_created, alerts_closed)
        """
        from .models import DevicePort, IssueType
        
        alerts_created = 0
        alerts_closed = 0
        
        # Map of port names to reading values
        port_readings = {
            'Input1': reading_data.input1_power,
            'Input2': reading_data.input2_power,
        }
        
        # Get monitored input ports for this device
        input_ports = DevicePort.objects.filter(
            device=device,
            port_type='INPUT',
            is_monitored=True,
        ).select_related('device')
        
        for port in input_ports:
            value = port_readings.get(port.port_name)
            
            if value is None:
                continue  # Skip if no reading
            
            # Update port's current value
            port.update_reading(value)
            
            # Check threshold
            if port.threshold_min is not None:
                is_below = value < port.threshold_min
                
                if is_below:
                    # Value is below threshold - create or update alert
                    created = self._create_or_update_alert(
                        device=device,
                        port=port,
                        issue_type=IssueType.LOW_OPTICAL_POWER,
                        current_value=value,
                        threshold_value=port.threshold_min,
                    )
                    if created:
                        alerts_created += 1
                else:
                    # Value recovered - close any active alert
                    closed = self._close_alert_if_exists(
                        device=device,
                        port=port,
                        issue_type=IssueType.LOW_OPTICAL_POWER,
                    )
                    if closed:
                        alerts_closed += 1
        
        return alerts_created, alerts_closed
    
    def evaluate_rf_readings(
        self,
        device,
        reading_data: RFReadingData
    ) -> Tuple[int, int]:
        """
        Evaluate RF readings and manage alerts.
        
        Args:
            device: NetworkDevice instance
            reading_data: Parsed RF reading data
            
        Returns:
            Tuple of (alerts_created, alerts_closed)
        """
        from .models import DevicePort, IssueType
        
        alerts_created = 0
        alerts_closed = 0
        
        # Map of port names to reading values
        port_readings = {
            'InputA': reading_data.input_a_level,
            'InputB': reading_data.input_b_level,
        }
        
        # Get monitored input ports for this device
        input_ports = DevicePort.objects.filter(
            device=device,
            port_type='INPUT',
            is_monitored=True,
        ).select_related('device')
        
        for port in input_ports:
            value = port_readings.get(port.port_name)
            
            if value is None:
                continue
            
            # Update port's current value
            port.update_reading(value)
            
            # Check threshold
            if port.threshold_min is not None:
                is_below = value < port.threshold_min
                
                if is_below:
                    created = self._create_or_update_alert(
                        device=device,
                        port=port,
                        issue_type=IssueType.LOW_RF_LEVEL,
                        current_value=value,
                        threshold_value=port.threshold_min,
                    )
                    if created:
                        alerts_created += 1
                else:
                    closed = self._close_alert_if_exists(
                        device=device,
                        port=port,
                        issue_type=IssueType.LOW_RF_LEVEL,
                    )
                    if closed:
                        alerts_closed += 1
        
        return alerts_created, alerts_closed
    
    def create_device_unreachable_alert(self, device, error_message: str) -> bool:
        """
        Create an alert when device is unreachable.
        
        Returns True if new alert was created.
        """
        from .models import Alert, IssueType
        
        # Check for existing active alert
        existing = Alert.objects.filter(
            device=device,
            port__isnull=True,
            issue_type=IssueType.DEVICE_UNREACHABLE,
            is_active=True,
        ).first()
        
        if existing:
            # Just update the message
            existing.message = error_message
            existing.save(update_fields=['message', 'updated_at'])
            return False
        
        # Create new alert
        Alert.objects.create(
            device=device,
            port=None,
            issue_type=IssueType.DEVICE_UNREACHABLE,
            severity='CRITICAL',
            message=error_message,
        )
        
        return True
    
    def close_device_unreachable_alert(self, device) -> bool:
        """
        Close device unreachable alert when device comes back online.
        
        Returns True if an alert was closed.
        """
        from .models import Alert, IssueType
        
        alert = Alert.objects.filter(
            device=device,
            port__isnull=True,
            issue_type=IssueType.DEVICE_UNREACHABLE,
            is_active=True,
        ).first()
        
        if alert:
            alert.close_alert()
            return True
        
        return False
    
    def _create_or_update_alert(
        self,
        device,
        port,
        issue_type: str,
        current_value: Decimal,
        threshold_value: Decimal,
    ) -> bool:
        """
        Create a new alert or update existing one.
        
        Returns True if new alert was created.
        """
        from .models import Alert
        
        # Check for existing active alert
        existing = Alert.objects.filter(
            device=device,
            port=port,
            issue_type=issue_type,
            is_active=True,
        ).first()
        
        if existing:
            # Update existing alert
            existing.update_value(current_value)
            return False
        
        # Create new alert
        unit = port.unit
        message = (
            f"{port.port_name} on {device.name}: "
            f"Value {current_value} {unit} is below threshold {threshold_value} {unit}"
        )
        
        Alert.objects.create(
            device=device,
            port=port,
            issue_type=issue_type,
            severity='WARNING',
            threshold_value=threshold_value,
            triggered_value=current_value,
            current_value=current_value,
            min_value_during_alert=current_value,
            max_value_during_alert=current_value,
            message=message,
        )
        
        logger.info(f"Created alert: {message}")
        return True
    
    def _close_alert_if_exists(
        self,
        device,
        port,
        issue_type: str,
    ) -> bool:
        """
        Close an active alert if it exists.
        
        Returns True if an alert was closed.
        """
        from .models import Alert
        
        alert = Alert.objects.filter(
            device=device,
            port=port,
            issue_type=issue_type,
            is_active=True,
        ).first()
        
        if alert:
            history = alert.close_alert()
            logger.info(
                f"Closed alert for {device.name} - {port.port_name}: "
                f"Rectification time: {history.rectification_minutes} minutes"
            )
            return True
        
        return False













latency = None
try:
    if device.device_type == "OPTICAL":
        readings = read_optical(device)
    else:
        readings = read_rf(device)
except Exception as e:
    readings = {}

if not readings:
    device.current_status = "OFFLINE"
    results["offline"] += 1
    # create DEVICE_DOWN alert
else:
    device.current_status = "ONLINE"
    results["online"] += 1
    # clear DEVICE_DOWN alerts, update ports, etc.

# =============================================================================
# DEVICE POLLING SERVICE
# =============================================================================

class DevicePollingService:
    """
    High-level service for polling devices and processing results.
    
    Orchestrates:
    - Fetching HTML from devices
    - Parsing the response
    - Storing readings
    - Evaluating alerts
    """
    
    def __init__(self):
        self.http_client = DeviceHTTPClient
        self.optical_parser = OpticalSwitchParser()
        self.rf_parser = RFSwitchParser()
        self.alert_manager = AlertManager()
    
    def poll_device(self, device) -> Dict[str, Any]:
        """
        Poll a single device and process the results.
        
        Args:
            device: NetworkDevice instance
            
        Returns:
            Dict with polling results
        """
        from .models import OpticalReading, RFReading, DeviceType
        
        result = {
            'device_id': device.id,
            'device_name': device.name,
            'success': False,
            'readings': None,
            'alerts_created': 0,
            'alerts_closed': 0,
            'error': None,
        }
        
        # Fetch the monitor page
        fetch_result = self.http_client.fetch_page(
            url=device.monitor_url,
            username=device.username,
            password=device.password,
            timeout=device.http_timeout_seconds,
        )
        
        if not fetch_result.success:
            # Handle fetch failure
            device.mark_poll_failure(fetch_result.error_message)
            self.alert_manager.create_device_unreachable_alert(
                device, 
                fetch_result.error_message
            )
            result['error'] = fetch_result.error_message
            return result
        
        # Device is reachable - close any unreachable alerts
        self.alert_manager.close_device_unreachable_alert(device)
        
        # Parse based on device type
        if device.device_type == DeviceType.OPTICAL:
            reading_data = self.optical_parser.parse(fetch_result.html_content)
            
            if reading_data.is_valid:
                # Store the reading
                reading = OpticalReading.objects.create(
                    device=device,
                    input1_power=reading_data.input1_power,
                    input2_power=reading_data.input2_power,
                    output_power=reading_data.output_power,
                    active_input=reading_data.active_input,
                    is_valid=True,
                )
                
                # Evaluate alerts
                created, closed = self.alert_manager.evaluate_optical_readings(
                    device,
                    reading_data,
                )
                
                result['success'] = True
                result['readings'] = reading_data.to_dict()
                result['alerts_created'] = created
                result['alerts_closed'] = closed
                
                device.mark_poll_success()
            else:
                device.mark_poll_failure(reading_data.error_message)
                result['error'] = reading_data.error_message
                
        elif device.device_type == DeviceType.RF:
            reading_data = self.rf_parser.parse(fetch_result.html_content)
            
            if reading_data.is_valid:
                # Store the reading
                reading = RFReading.objects.create(
                    device=device,
                    input_a_level=reading_data.input_a_level,
                    input_b_level=reading_data.input_b_level,
                    output_level=reading_data.output_level,
                    active_input=reading_data.active_input,
                    is_valid=True,
                )
                
                # Evaluate alerts
                created, closed = self.alert_manager.evaluate_rf_readings(
                    device,
                    reading_data,
                )
                
                result['success'] = True
                result['readings'] = reading_data.to_dict()
                result['alerts_created'] = created
                result['alerts_closed'] = closed
                
                device.mark_poll_success()
            else:
                device.mark_poll_failure(reading_data.error_message)
                result['error'] = reading_data.error_message
        
        return result