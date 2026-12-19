#!/bin/bash

# Homelab Stack Management Script - Refactored Version
# Provides common management operations using modular libraries

set -e

# Get script directory and source library modules
MANAGE_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_DIR="$MANAGE_SCRIPT_DIR"
LIB_DIR="${SCRIPT_DIR}/lib"

# Source all required library modules
source "${LIB_DIR}/common.sh"
source "${LIB_DIR}/docker.sh"
source "${LIB_DIR}/backup.sh"
source "${LIB_DIR}/monitoring.sh"
source "${LIB_DIR}/wifi.sh"

# Restore SCRIPT_DIR after sourcing libraries (wifi.sh overwrites it)
SCRIPT_DIR="$MANAGE_SCRIPT_DIR"

# Show help
show_help() {
    cat << EOF
🏠 Homelab Stack Management

Usage: $0 <command> [options]

Commands:
  status               Show service status and health
  logs [service]       Show logs (all services or specific service)
  restart              Restart all services
  stop                 Stop all services
  start                Start all services
  update               Update all container images
  backup               Create a backup
  restore <file>       Restore from backup
  clean                Clean up unused Docker resources
  health               Check service health status
  reset                Reset all data (destructive!)

  Monitoring:
  monitoring-deploy          Deploy Prometheus + Grafana monitoring stack
  monitoring-start           Start monitoring services
  monitoring-stop            Stop monitoring services
  monitoring-status          Show monitoring service status

  WiFi Management:
  wifi-status                Show current WiFi connection status
  wifi-scan                  Scan for available WiFi networks
  wifi-connect               Interactive WiFi connection setup
  wifi-recovery              Perform WiFi connectivity recovery
  wifi-monitor-start         Start WiFi monitoring daemon
  wifi-monitor-stop          Stop WiFi monitoring daemon
  wifi-monitor-status        Show WiFi monitor daemon status
  wifi-backup                Backup WiFi configurations
  wifi-diagnostics           Run comprehensive WiFi diagnostics


Examples:
  $0 status                          # Show service status
  $0 logs postgres                   # Show PostgreSQL logs
  $0 update                          # Update all services
  $0 wifi-status                     # Show WiFi connection status
  $0 wifi-recovery                   # Fix WiFi connectivity issues
EOF
}

# Show service status
show_status() {
    get_service_status
    echo
    get_docker_resource_usage
    echo
    list_homelab_volumes
}

# Show logs
show_logs() {
    local service="${1:-}"
    compose_logs "$service" "${2:-50}"
}

# Restart services
restart_services() {
    compose_restart
}

# Stop services
stop_services() {
    compose_down
}

# Start services
start_services() {
    compose_up
}

# Update services
update_services() {
    update_docker_images

    log_info "Recreating containers with new images..."
    docker compose up -d --force-recreate

    log_success "Update complete"
}

# Check health
check_health() {
    get_service_health
}

# Clean up Docker resources
clean_docker() {
    cleanup_docker_resources
}

# Reset all data (destructive)
reset_stack() {
    log_warning "This will destroy ALL data and reset the stack!"
    read -p "Are you absolutely sure? Type 'RESET' to confirm: " -r

    if [[ "$REPLY" != "RESET" ]]; then
        log_info "Reset cancelled"
        exit 0
    fi

    log_info "Stopping and removing all containers..."
    docker compose down -v --remove-orphans

    log_info "Removing Docker volumes..."
    remove_volume "homelab_postgres_data"

    log_info "Removing environment file..."
    rm -f .env

    log_success "Stack reset complete. Run setup.sh to reinitialize."
}

# Create backup
create_backup() {
    create_full_backup
}

# Restore from backup
restore_backup() {
    local backup_file="$1"

    if [[ -z "$backup_file" ]]; then
        log_error "Backup file required"
        list_available_backups
        exit 1
    fi

    restore_full_backup "$backup_file"
}

# Main command handler
case "${1:-}" in
    "status")
        show_status
        ;;
    "logs")
        show_logs "$2"
        ;;
    "restart")
        restart_services
        ;;
    "stop")
        stop_services
        ;;
    "start")
        start_services
        ;;
    "update")
        update_services
        ;;
    "backup")
        create_backup
        ;;
    "restore")
        restore_backup "$2"
        ;;
    "clean")
        clean_docker
        ;;
    "health")
        check_health
        ;;
    "reset")
        reset_stack
        ;;
    "monitoring-deploy")
        exec "${SCRIPT_DIR}/deploy-monitoring.sh"
        ;;
    "monitoring-start")
        start_monitoring_stack
        ;;
    "monitoring-stop")
        stop_monitoring_stack
        ;;
    "monitoring-status")
        show_monitoring_status
        ;;
    "wifi-status")
        get_wifi_status
        ;;
    "wifi-scan")
        scan_wifi_networks
        ;;
    "wifi-connect")
        exec "${SCRIPT_DIR}/wifi-recovery.sh" connect
        ;;
    "wifi-recovery")
        exec "${SCRIPT_DIR}/wifi-recovery.sh" recovery
        ;;
    "wifi-monitor-start")
        exec "${SCRIPT_DIR}/wifi-monitor.sh" start
        ;;
    "wifi-monitor-stop")
        exec "${SCRIPT_DIR}/wifi-monitor.sh" stop
        ;;
    "wifi-monitor-status")
        exec "${SCRIPT_DIR}/wifi-monitor.sh" status
        ;;
    "wifi-backup")
        exec "${SCRIPT_DIR}/wifi-recovery.sh" backup
        ;;
    "wifi-diagnostics")
        exec "${SCRIPT_DIR}/wifi-recovery.sh" diagnostics
        ;;
    "help"|"-h"|"--help")
        show_help
        ;;
    *)
        log_error "Unknown command: ${1:-}"
        echo
        show_help
        exit 1
        ;;
esac
