# Tailscale Setup

Tailscale gives private access to the Pi from your own devices and provides trusted TLS certificates through MagicDNS. The stack never uses Tailscale Funnel: nothing is published to the public internet (see `docs/adr/remove-n8n-and-ollama-from-the-stack.adr.md`).

## Join the tailnet

Either install Tailscale on the host:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

or run the container with an auth key in `.env` (`TAILSCALE_AUTH_KEY`):

```bash
docker compose --profile tailscale up -d
```

The container uses host networking and starts with no serve configuration.

## Certificates

1. Enable MagicDNS and HTTPS certificates in the [Tailscale admin console](https://login.tailscale.com/admin/dns).
2. Check the setup: `./scripts/setup.sh tailscale`
3. Create the certificate: `./scripts/setup.sh ssl`

The certificate is written to `config/ssl/` (git-ignored) and `HOMELAB_HOST` in `.env` is set to the machine's tailnet name. Without Tailscale, `setup.sh ssl` creates a self-signed certificate.

Tailscale certificates last 90 days. Renew with a monthly cron job:

```bash
0 1 1 * * /path/to/homelab-stack/scripts/setup.sh ssl
```

## Troubleshooting

| Problem | Solution |
| --- | --- |
| Not connected | `tailscale status`, then `sudo tailscale up` |
| Certificate fails | MagicDNS and HTTPS must be enabled in the admin console |
| Cannot reach the Pi | Both devices must be in the same tailnet: `tailscale ping <name>` |
