# tasks.py
"""
Celery Tasks for Network Device Monitoring
Runs periodically to poll all active devices.
"""

from celery import shared_task
from django.utils import timezone
from django.db import transaction
from decimal import Decimal
from datetime import timedelta

import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, autoretry_for=(Exception,), retry_backoff=10)
def poll_devices(self):
    """
    Main polling task.

    For each active NetworkDevice:
      - ping it
      - fetch optical/RF readings
      - if BOTH ping and HTTP fail: mark DEVICE_DOWN (offline)
      - if either ping OR HTTP success: mark ONLINE
      - raise/clear alerts per port based on thresholds
      - record history snapshots
    """
    from .models import NetworkDevice, DevicePort, Alert, DeviceStatusHistory, PortLevelHistory
    from .services import ping_device, read_optical, read_rf

    devices = NetworkDevice.objects.filter(is_active=True, is_monitored=True)
    total_count = devices.count()

    logger.info(f"Starting poll for {total_count} devices")

    results = {
        "total": total_count,
        "online": 0,
        "offline": 0,
        "alerts_created": 0,
        "alerts_resolved": 0,
        "errors": 0,
    }

    for device in devices:
        try:
            with transaction.atomic():
                device_result = poll_single_device(device)
                
                # Aggregate results
                if device_result['status'] == 'ONLINE':
                    results['online'] += 1
                elif device_result['status'] == 'OFFLINE':
                    results['offline'] += 1
                
                results['alerts_created'] += device_result.get('alerts_created', 0)
                results['alerts_resolved'] += device_result.get('alerts_resolved', 0)

        except Exception as e:
            results['errors'] += 1
            logger.error(f"Polling failed for {device.name} ({device.ip_address}): {e}", exc_info=True)
            continue

    logger.info(
        f"Poll complete: {results['online']}/{results['total']} online | "
        f"{results['offline']} offline | "
        f"+{results['alerts_created']} alerts created | "
        f"-{results['alerts_resolved']} alerts resolved | "
        f"{results['errors']} errors"
    )

    return results


def poll_single_device(device):
    """
    Poll a single device - ping, read data, update status, manage alerts.
    Returns dict with results.
    """
    from .models import Alert, DeviceStatusHistory, PortLevelHistory
    from .services import ping_device, read_optical, read_rf

    result = {
        'device_id': device.id,
        'device_name': device.name,
        'status': 'UNKNOWN',
        'alerts_created': 0,
        'alerts_resolved': 0,
    }

    # ------------------------------------------------------------------
    # 1) PING
    # ------------------------------------------------------------------
    latency = ping_device(device.ip_address)
    ping_success = latency is not None

    if ping_success:
        logger.debug(f"{device.name}: Ping OK ({latency:.2f}ms)")
    else:
        logger.debug(f"{device.name}: Ping FAILED")

    # ------------------------------------------------------------------
    # 2) HTTP/SNMP READINGS
    # ------------------------------------------------------------------
    readings = {}
    error_msg = ""

    try:
        if device.device_type.upper() == "optical_switch":
            readings = read_optical(device)
        elif device.device_type.upper() == "rf_switch":
            readings = read_rf(device)
        else:
            # Try optical first, then RF
            try:
                readings = read_optical(device)
            except Exception:
                try:
                    readings = read_rf(device)
                except Exception:
                    readings = {}

        if readings:
            logger.debug(f"{device.name}: Read {len(readings)} port values")

    except Exception as e:
        error_msg = str(e)
        readings = {}
        logger.warning(f"{device.name}: Read failed - {e}")

    http_success = bool(readings)

    # ------------------------------------------------------------------
    # 3) DETERMINE STATUS & UPDATE DEVICE
    # ------------------------------------------------------------------
    old_status = device.current_status

    if not ping_success and not http_success:
        # OFFLINE: both ping and HTTP failed
        result['status'] = 'OFFLINE'
        device.current_status = 'OFFLINE'
        device.last_ping_ms = None
        device.last_checked = timezone.now()
        try:
            device.save(update_fields=['current_status', 'last_ping_ms', 'last_checked'])
            print("ping lost ..device updated")
        except Exception as e:
            print(f"save failed , errroe : {e}")

        if old_status != 'OFFLINE':
            logger.warning(f"{device.name}: Status changed {old_status} -> OFFLINE")
        

        # Create DEVICE_OFFLINE alert
        alert, created = Alert.objects.get_or_create(
            device=device,
            port=None,
            alert_type='device_offline',
            is_active=True,
            defaults={
                'severity': 'critical',
                'message': error_msg or f"{device.name} ({device.ip_address}) is not reachable",
            },
        )
        if created:
            result['alerts_created'] += 1
            logger.info(f"ALERT CREATED: {device.name} - device_offline (CRITICAL)")

        # Record status history
        DeviceStatusHistory.objects.create(
            device=device,
            status='OFFLINE',
            ping_ms=None
        )

    else:
        # ONLINE: at least one of ping or HTTP succeeded
        result['status'] = 'ONLINE'
        device.current_status = 'ONLINE'
        device.last_ping_ms = Decimal(str(latency)) if latency else None
        device.last_checked = timezone.now()
        device.last_online = timezone.now()
        try:
            device.save(update_fields=['current_status', 'last_ping_ms', 'last_checked', 'last_online'])
            print("ping lost ..device updated")
        except Exception as e:
            print(f"save failed , errroe : {e}")

        if old_status == 'OFFLINE':
            logger.info(f"{device.name}: Status changed OFFLINE -> ONLINE")

        # Resolve DEVICE_OFFLINE alerts
        resolved_count = Alert.objects.filter(
            device=device,
            alert_type='device_offline',
            is_active=True,
        ).update(
            is_active=False,
            is_resolved=True,
            resolved_at=timezone.now(),
            resolved_by='system',
            resolution_notes='Device came back online'
        )
        
        if resolved_count:
            result['alerts_resolved'] += resolved_count
            logger.info(f"ALERT RESOLVED: {device.name} - device_offline ({resolved_count} alerts)")

        # Record status history
        DeviceStatusHistory.objects.create(
            device=device,
            status='ONLINE',
            ping_ms=Decimal(str(latency)) if latency else None
        )

        # ------------------------------------------------------------------
        # 4) PER-PORT SIGNAL LEVEL CHECKS
        # ------------------------------------------------------------------
        for port in device.ports.filter(is_enabled=True):
            port_result = check_port_health(device, port, readings)
            result['alerts_created'] += port_result.get('alerts_created', 0)
            result['alerts_resolved'] += port_result.get('alerts_resolved', 0)

    return result


def check_port_health(device, port, readings):
    """
    Check a single port's health based on readings and thresholds.
    Creates or resolves alerts as needed.
    Returns dict with alert counts.
    """
    from .models import Alert, PortLevelHistory

    result = {
        'alerts_created': 0,
        'alerts_resolved': 0,
    }

    # Get reading for this port
    value = readings.get(port.port_number)
    
    if value is None:
        # No reading for this port, skip
        return result

    # Update port level
    old_healthy = port.is_healthy
    port.current_level = Decimal(str(value))

    # Determine health status
    is_healthy = True
    alert_type = None
    alert_message = None
    severity = 'warning'

    # Check minimum threshold (LOW_POWER)
    if port.min_level is not None and value < float(port.min_level):
        is_healthy = False
        alert_type = 'low_power'
        alert_message = f"Port {port.port_number} ({port.port_name or 'N/A'}) on {device.name}: Low power level {value:.2f} dBm (min: {float(port.min_level):.2f} dBm)"
        severity = 'major'

    # Check maximum threshold (HIGH_POWER)
    elif port.max_level is not None and value > float(port.max_level):
        is_healthy = False
        alert_type = 'high_power'
        alert_message = f"Port {port.port_number} ({port.port_name or 'N/A'}) on {device.name}: High power level {value:.2f} dBm (max: {float(port.max_level):.2f} dBm)"
        severity = 'warning'

    # Update port health status
    port.is_healthy = is_healthy
    port.save(update_fields=['current_level', 'is_healthy'])

    # Record port level history
    PortLevelHistory.objects.create(
        port=port,
        level=Decimal(str(value)),
        is_healthy=is_healthy
    )

    # Handle alerts based on health change
    if not is_healthy:
        # Port is unhealthy - create alert if not exists
        alert, created = Alert.objects.get_or_create(
            device=device,
            port=port,
            alert_type=alert_type,
            is_active=True,
            defaults={
                'severity': severity,
                'message': alert_message,
            },
        )
        if created:
            result['alerts_created'] += 1
            logger.info(f"ALERT CREATED: {device.name} Port {port.port_number} - {alert_type} ({severity.upper()})")

        if old_healthy:
            logger.warning(f"{device.name} Port {port.port_number}: HEALTHY -> UNHEALTHY (level: {value:.2f})")

    else:
        # Port is healthy - resolve any active alerts
        resolved_count = Alert.objects.filter(
            device=device,
            port=port,
            alert_type__in=['low_power', 'high_power', 'threshold_exceeded'],
            is_active=True,
        ).update(
            is_active=False,
            is_resolved=True,
            resolved_at=timezone.now(),
            resolved_by='system',
            resolution_notes=f'Port level restored to normal ({value:.2f} dBm)'
        )

        if resolved_count:
            result['alerts_resolved'] += resolved_count
            logger.info(f"ALERT RESOLVED: {device.name} Port {port.port_number} ({resolved_count} alerts)")

        if not old_healthy:
            logger.info(f"{device.name} Port {port.port_number}: UNHEALTHY -> HEALTHY (level: {value:.2f})")

    return result


@shared_task
def poll_single_device_task(device_id: int):
    """
    Task to poll a single device by ID.
    Useful for manual/on-demand polling.
    """
    from .models import NetworkDevice

    try:
        device = NetworkDevice.objects.get(id=device_id, is_active=True)
        logger.info(f"Manual poll triggered for: {device.name}")

        with transaction.atomic():
            result = poll_single_device(device)

        logger.info(f"Manual poll complete: {device.name} - {result['status']}")
        return result

    except NetworkDevice.DoesNotExist:
        logger.error(f"Device not found or inactive: ID {device_id}")
        return {'error': 'Device not found', 'device_id': device_id}
    except Exception as e:
        logger.error(f"Manual poll failed for device {device_id}: {e}", exc_info=True)
        return {'error': str(e), 'device_id': device_id}


@shared_task
def cleanup_old_history(days: int = 30):
    """
    Cleanup task - remove old status/port history records.
    Default: remove records older than 7 days.
    """
    from .models import DeviceStatusHistory, PortLevelHistory

    cutoff = timezone.now() - timedelta(days=days)

    # Cleanup device status history
    status_deleted, _ = DeviceStatusHistory.objects.filter(recorded_at__lt=cutoff).delete()

    # Cleanup port level history
    port_deleted, _ = PortLevelHistory.objects.filter(recorded_at__lt=cutoff).delete()

    total_deleted = status_deleted + port_deleted

    logger.info(f"Cleanup complete: Removed {status_deleted} status records and {port_deleted} port level records (older than {days} days)")

    return {
        'status_records_deleted': status_deleted,
        'port_records_deleted': port_deleted,
        'total_deleted': total_deleted
    }


@shared_task
def cleanup_old_alerts(days: int = 30):
    """
    Cleanup resolved/inactive alerts older than X days.
    """
    from .models import Alert

    cutoff = timezone.now() - timedelta(days=days)

    deleted, _ = Alert.objects.filter(
        is_active=False,
        is_resolved=True,
        resolved_at__lt=cutoff
    ).delete()

    logger.info(f"Cleanup complete: Removed {deleted} resolved alerts older than {days} days")

    return {'alerts_deleted': deleted}


@shared_task
def generate_status_report():
    """
    Generate a status report of all devices and alerts.
    Useful for daily summaries.
    """
    from .models import NetworkDevice, DevicePort, Alert

    # Device stats
    total_devices = NetworkDevice.objects.filter(is_active=True).count()
    online_devices = NetworkDevice.objects.filter(is_active=True, current_status='ONLINE').count()
    offline_devices = NetworkDevice.objects.filter(is_active=True, current_status='OFFLINE').count()

    # Port stats
    total_ports = DevicePort.objects.filter(device__is_active=True, is_enabled=True).count()
    healthy_ports = DevicePort.objects.filter(device__is_active=True, is_enabled=True, is_healthy=True).count()
    unhealthy_ports = DevicePort.objects.filter(device__is_active=True, is_enabled=True, is_healthy=False).count()

    # Alert stats
    active_alerts = Alert.objects.filter(is_active=True).count()
    critical_alerts = Alert.objects.filter(is_active=True, severity='critical').count()
    
    # Alerts created in last 24 hours
    last_24h = timezone.now() - timedelta(hours=24)
    new_alerts = Alert.objects.filter(created_at__gte=last_24h).count()
    resolved_alerts = Alert.objects.filter(resolved_at__gte=last_24h, is_resolved=True).count()

    report = {
        'timestamp': timezone.now().isoformat(),
        'devices': {
            'total': total_devices,
            'online': online_devices,
            'offline': offline_devices,
            'uptime_percent': round((online_devices / total_devices * 100) if total_devices > 0 else 0, 2)
        },
        'ports': {
            'total': total_ports,
            'healthy': healthy_ports,
            'unhealthy': unhealthy_ports,
            'health_percent': round((healthy_ports / total_ports * 100) if total_ports > 0 else 0, 2)
        },
        'alerts': {
            'active': active_alerts,
            'critical': critical_alerts,
            'new_24h': new_alerts,
            'resolved_24h': resolved_alerts
        }
    }

    logger.info(
        f"Status Report: {online_devices}/{total_devices} devices online | "
        f"{healthy_ports}/{total_ports} ports healthy | "
        f"{active_alerts} active alerts ({critical_alerts} critical)"
    )

    return report


@shared_task
def test_celery():
    """Simple test task to verify Celery is working."""
    logger.info("Celery test task executed successfully!")
    return {
        'status': 'Celery is working!',
        'timestamp': timezone.now().isoformat()
    }