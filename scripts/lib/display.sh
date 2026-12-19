#!/bin/bash

# Display setup information and status

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

show_info() {
    log_success "Homelab Stack setup complete!"
    echo

    show_service_urls
    show_tailscale_info
    show_ssl_info
    show_next_steps
    show_management_commands

    log_success "Setup completed successfully! 🎉"
}

show_service_urls() {
    log_info "Services:"
    echo "  🐘 PostgreSQL: inside the homelab network (homelab-postgres:5432)"

    if [[ "${ENABLE_MONITORING:-false}" == "true" ]]; then
        echo "  🔍 Prometheus: http://localhost:9090"
        echo "  📈 Grafana: http://localhost:3000 (credentials in .env)"
        echo "  🌡️ Thermal Metrics: http://localhost:9200/metrics"
    fi
    echo
}

show_ssl_info() {
    if [[ -f "config/ssl/cert.pem" ]]; then
        log_info "SSL Certificate Info:"
        local cert_expiry
        cert_expiry=$(openssl x509 -enddate -noout -in config/ssl/cert.pem 2>/dev/null | cut -d= -f2 || echo 'Unknown')
        echo "  🔒 Certificate valid until: $cert_expiry"
        echo
    fi
}

show_next_steps() {
    log_info "Next Steps:"
    echo "  1. Fill in the API keys in the .env file"
    echo "  2. Install the Python project: uv sync"
    echo "  3. Check its settings: uv run homespeaker config"
    echo
}

show_management_commands() {
    log_info "Management Commands:"
    echo "  📊 Status: ./scripts/manage.sh status"
    echo "  📈 View logs: ./scripts/manage.sh logs"
    echo "  🔄 Restart: ./scripts/manage.sh restart"
    echo "  🗄️ Backup: ./scripts/backup.sh"
}

show_tailscale_info() {
    if ! command -v is_tailscale_installed &>/dev/null; then
        return 0
    fi

    if is_tailscale_installed && is_tailscale_connected; then
        log_info "Tailscale:"
        if get_tailscale_self_info 2>/dev/null; then
            echo "  🌍 Tailnet name: ${TAILSCALE_DNS_NAME} (reachable from your tailnet only)"
        else
            echo "  🔗 Connected to Tailscale"
        fi
        echo
    fi
}
