# views.py
from django.shortcuts import render
from django.http import JsonResponse
from django.db.models import Prefetch, Count, Q
from .models import NetworkDevice, DevicePort, Alert
import json
import traceback
from django.utils.safestring import mark_safe
from django.utils import timezone


def _port_is_healthy_for_display(port: DevicePort) -> bool:
    """
    Determine port health for topology display without writing to DB.
    This avoids "false alerts" when `is_healthy` is stale or thresholds changed.
    """
    current = getattr(port, "current_level", None)
    if current is None:
        return getattr(port, "is_healthy", True)

    min_level = getattr(port, "min_level", None)
    max_level = getattr(port, "max_level", None)

    try:
        current_val = float(current)
    except (TypeError, ValueError):
        return getattr(port, "is_healthy", True)

    if min_level is not None:
        try:
            if current_val < float(min_level):
                return False
        except (TypeError, ValueError):
            pass

    if max_level is not None:
        try:
            if current_val > float(max_level):
                return False
        except (TypeError, ValueError):
            pass

    return True


def network_topology_view(request):
    """
    Main view to display network topology diagram
    """
    try:
        devices = NetworkDevice.objects.filter(is_active=True).prefetch_related(
            'ports',
            Prefetch(
                'alerts',
                queryset=Alert.objects.filter(is_active=True, port__isnull=True),
                to_attr='active_device_alerts'
            ),
            Prefetch(
                'alerts',
                queryset=Alert.objects.filter(is_active=True, port__isnull=False),
                to_attr='active_port_alerts'
            ),
            'child_devices'
        ).annotate(
            device_alert_count=Count('alerts', filter=Q(alerts__is_active=True, alerts__port__isnull=True)),
            port_alert_count=Count('alerts', filter=Q(alerts__is_active=True, alerts__port__isnull=False)),
        )
        
        topology_data = build_topology_tree(devices)
        stats = get_network_stats_from_topology(topology_data)
        
        # Get unique network zones for dropdown
        zones = NetworkDevice.objects.filter(is_active=True).values_list(
            'network_zone', flat=True
        ).distinct().order_by('network_zone')
        
        # Build zone choices with labels
        zone_choices = []
        zone_dict = dict(NetworkDevice.NETWORK_ZONE_CHOICES)
        for zone in zones:
            if zone:
                zone_choices.append({
                    'value': zone,
                    'label': zone_dict.get(zone, zone)
                })
        
        context = {
            'devices': devices,
            'topology_data': topology_data,
            'stats': stats,
            'zones': zone_choices,
            'topology_json': mark_safe(json.dumps(topology_data)),
        }
        
        return render(request, 'topology.html', context)
    
    except Exception as e:
        print(f"Error in network_topology_view: {e}")
        traceback.print_exc()
        context = {
            'devices': [],
            'topology_data': [],
            'stats': {
                'total': 0, 'online': 0, 'offline': 0, 'unknown': 0,
                'with_alerts': 0, 'device_alerts': 0, 'port_alerts': 0
            },
            'zones': [],
            'topology_json': mark_safe('[]'),
            'error': str(e),
        }
        return render(request, 'topology.html', context)


def build_topology_tree(devices):
    """
    Build hierarchical tree structure from flat device list
    """
    device_dict = {}
    
    for device in devices:
        try:
            # Process ports
            ports_data = []
            has_port_alerts = False
            unhealthy_port_count = 0
            
            for port in device.ports.all():
                port_is_healthy = _port_is_healthy_for_display(port)
                
                port_info = {
                    'id': port.id,
                    'port_number': port.port_number,
                    'port_name': getattr(port, 'port_name', '') or f"Port {port.port_number}",
                    'is_healthy': port_is_healthy,
                    'current_level': None,
                    'min_level': None,
                    'max_level': None,
                }
                
                if hasattr(port, 'current_level') and port.current_level is not None:
                    try:
                        port_info['current_level'] = float(port.current_level)
                    except (ValueError, TypeError):
                        pass
                
                if hasattr(port, 'min_level') and port.min_level is not None:
                    try:
                        port_info['min_level'] = float(port.min_level)
                    except (ValueError, TypeError):
                        pass
                
                if hasattr(port, 'max_level') and port.max_level is not None:
                    try:
                        port_info['max_level'] = float(port.max_level)
                    except (ValueError, TypeError):
                        pass
                
                ports_data.append(port_info)
                
                if not port_is_healthy:
                    has_port_alerts = True
                    unhealthy_port_count += 1
            
            # Get device alert count
            device_alert_count = getattr(device, 'device_alert_count', 0)
            if hasattr(device, 'active_device_alerts'):
                device_alert_count = len(device.active_device_alerts)

            # Keep total active alerts count available (device + port)
            port_alert_count = getattr(device, 'port_alert_count', 0)
            if hasattr(device, 'active_port_alerts'):
                port_alert_count = len(device.active_port_alerts)
            total_alert_count = int(device_alert_count or 0) + int(port_alert_count or 0)
            
            # Calculate has_any_alert
            has_any_alert = (device_alert_count > 0) or has_port_alerts
            
            # Ping
            last_ping = None
            if hasattr(device, 'last_ping_ms') and device.last_ping_ms is not None:
                try:
                    last_ping = float(device.last_ping_ms)
                except (ValueError, TypeError):
                    pass
            
            # Get zone display name
            zone_dict = dict(NetworkDevice.NETWORK_ZONE_CHOICES)
            
            device_dict[device.id] = {
                'id': device.id,
                'name': device.name,
                'ip_address': device.ip_address,
                'device_type': device.device_type,
                'network_zone': device.network_zone,
                'network_zone_display': zone_dict.get(device.network_zone, device.network_zone),
                'current_status': device.current_status,
                'last_ping_ms': last_ping,
                # "device alerts" are alerts with port=None (true device-level issues like offline)
                'device_alert_count': device_alert_count,
                # total alerts (device + port) if you need it in JS later
                'alert_count': total_alert_count,
                'has_port_alerts': has_port_alerts,
                'unhealthy_port_count': unhealthy_port_count,
                'has_any_alert': has_any_alert,
                'ports': ports_data,
                'children': [],
                'parent_id': device.parent_device_id,
            }
            
        except Exception as e:
            print(f"Error processing device {device.id}: {e}")
            traceback.print_exc()
            continue
    
    # Build tree
    root_nodes = []
    for device in devices:
        if device.id not in device_dict:
            continue
        device_data = device_dict[device.id]
        parent_id = device.parent_device_id
        
        if parent_id and parent_id in device_dict:
            device_dict[parent_id]['children'].append(device_data)
        else:
            root_nodes.append(device_data)
    
    return root_nodes


def get_network_stats_from_topology(topology_data):
    """
    Calculate stats by traversing the entire topology tree
    """
    stats = {
        'total': 0,
        'online': 0,
        'offline': 0,
        'unknown': 0,
        'with_alerts': 0,
        'device_alerts': 0,
        'port_alerts': 0,
        'zones': {},  # Count per zone
    }
    
    def count_device(device):
        stats['total'] += 1
        
        # Count by zone
        zone = device.get('network_zone', 'other')
        if zone not in stats['zones']:
            stats['zones'][zone] = {'total': 0, 'online': 0, 'offline': 0}
        stats['zones'][zone]['total'] += 1
        
        status = device.get('current_status', 'UNKNOWN').upper()
        if status == 'ONLINE':
            stats['online'] += 1
            stats['zones'][zone]['online'] += 1
        elif status == 'OFFLINE':
            stats['offline'] += 1
            stats['zones'][zone]['offline'] += 1
        else:
            stats['unknown'] += 1
        
        has_device_alert = device.get('alert_count', 0) > 0
        has_port_alert = device.get('has_port_alerts', False)
        
        if has_device_alert:
            stats['device_alerts'] += 1
        
        if has_port_alert:
            stats['port_alerts'] += 1
        
        if has_device_alert or has_port_alert:
            stats['with_alerts'] += 1
        
        for child in device.get('children', []):
            count_device(child)
    
    for device in topology_data:
        count_device(device)
    
    return stats


def network_topology_api(request):
    """
    JSON API endpoint for AJAX updates
    """
    try:
        # Get zone filter from query params
        zone_filter = request.GET.get('zone', None)
        
        devices = NetworkDevice.objects.filter(is_active=True)
        
        # Apply zone filter if provided
        if zone_filter and zone_filter != 'all':
            devices = devices.filter(network_zone=zone_filter)
        
        devices = devices.prefetch_related(
            'ports',
            Prefetch(
                'alerts',
                queryset=Alert.objects.filter(is_active=True, port__isnull=True),
                to_attr='active_device_alerts'
            ),
            Prefetch(
                'alerts',
                queryset=Alert.objects.filter(is_active=True, port__isnull=False),
                to_attr='active_port_alerts'
            ),
            'child_devices'
        ).annotate(
            device_alert_count=Count('alerts', filter=Q(alerts__is_active=True, alerts__port__isnull=True)),
            port_alert_count=Count('alerts', filter=Q(alerts__is_active=True, alerts__port__isnull=False)),
        )
        
        topology_data = build_topology_tree(devices)
        stats = get_network_stats_from_topology(topology_data)
        
        # Get all zones for dropdown
        all_zones = NetworkDevice.objects.filter(is_active=True).values_list(
            'network_zone', flat=True
        ).distinct().order_by('network_zone')
        
        zone_dict = dict(NetworkDevice.NETWORK_ZONE_CHOICES)
        zones = [{'value': z, 'label': zone_dict.get(z, z)} for z in all_zones if z]
        
        return JsonResponse({
            'topology': topology_data,
            'stats': stats,
            'zones': zones,
            'current_zone': zone_filter or 'all',
            'timestamp': timezone.now().isoformat(),
            'success': True,
        })
    
    except Exception as e:
        print(f"Error in network_topology_api: {e}")
        traceback.print_exc()
        return JsonResponse({
            'topology': [],
            'stats': {
                'total': 0, 'online': 0, 'offline': 0, 'unknown': 0,
                'with_alerts': 0, 'device_alerts': 0, 'port_alerts': 0
            },
            'zones': [],
            'timestamp': timezone.now().isoformat(),
            'success': False,
            'error': str(e),
        }, status=500)