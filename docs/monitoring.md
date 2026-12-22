# Monitoring Stack - Quick Guide

Prometheus + Grafana + thermal monitoring for performance tracking and thermal management.

**Note**: Monitoring is now included by default in the main setup process.

## Deployment

The monitoring stack is automatically deployed during standard setup:

```bash
# Standard setup (includes monitoring by default)
./scripts/setup.sh

# Separate monitoring setup (if needed)
./scripts/setup.sh monitoring

# Alternative via deploy script
./scripts/deploy-monitoring.sh

# Manual enable in .env then setup
echo "ENABLE_MONITORING=true" >> .env
./scripts/setup.sh
```

## Access Points

- **Prometheus**: http://localhost:9090 (metrics collection)
- **Grafana**: http://localhost:3000 (dashboards, admin/admin)
- **Thermal Exporter**: http://localhost:9200/metrics (Pi sensors)
- **Node Exporter**: http://localhost:9100/metrics (system stats)

## Management

```bash
# Start monitoring
./scripts/manage.sh monitoring-start

# Stop monitoring
./scripts/manage.sh monitoring-stop

# Check status
./scripts/manage.sh monitoring-status
```

## Key Metrics

- `rpi_cpu_temperature_celsius` - CPU temperature
- `rpi_throttling_active` - Throttling status, by reason (absent when the Pi gives no reading)
- `rpi_cpu_frequency_hz` - Current CPU frequency
- `rpi_voltage_volts` - Supply voltage

## Alerts

- **Warning**: >75°C (2min)
- **Critical**: >80°C (1min)
- **Throttling**: Any throttling detected
- **Under-voltage**: Power supply issues

## Alert webhook

Set `ALERT_WEBHOOK_URL` in `.env` to receive thermal alerts as a JSON POST. Empty disables them.

- Payload: `{"alert_type": "warning", "temperature": 78, "message": "High temp", "timestamp": "...", "hostname": "..."}`

## Troubleshooting

1. **Services not starting**: Check `docker logs homelab-prometheus`
2. **No thermal data**: Verify Pi platform detection
3. **High memory usage**: Monitoring uses ~768MB RAM on Pi
4. **Disk space**: 7-day retention configured for Pi constraints
