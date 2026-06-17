#!/bin/bash
# Vendor Risk Center — VPS Setup Script
# Tested on Ubuntu 22.04 / Debian 12
# Run as root or with sudo: bash deploy/setup.sh

set -e

echo "=== Vendor Risk Center Setup ==="

# 1. System dependencies
apt-get update -qq
apt-get install -y -qq curl git nginx certbot python3-certbot-nginx ufw

# 2. Docker
if ! command -v docker &>/dev/null; then
  echo "Installing Docker..."
  curl -fsSL https://get.docker.com | sh
  systemctl enable docker
  systemctl start docker
fi

if ! command -v docker-compose &>/dev/null; then
  apt-get install -y docker-compose-plugin
fi

# 3. Firewall
ufw allow 22/tcp   # SSH
ufw allow 80/tcp   # HTTP
ufw allow 443/tcp  # HTTPS
ufw --force enable
echo "Firewall configured"

# 4. App directory
APP_DIR="/opt/vrc"
mkdir -p $APP_DIR
echo "App directory: $APP_DIR"

# 5. Environment file
ENV_FILE="$APP_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
  echo "Creating .env file..."
  cat > "$ENV_FILE" <<EOF
# Vendor Risk Center — Environment
ANTHROPIC_API_KEY=your_key_here

# Optional: set your domain for HTTPS
VRC_DOMAIN=your-domain.com
EOF
  echo ""
  echo "!!! IMPORTANT: Edit $ENV_FILE and set your ANTHROPIC_API_KEY"
  echo ""
fi

# 6. Systemd service (keeps the app running across reboots)
cat > /etc/systemd/system/vrc.service <<EOF
[Unit]
Description=Vendor Risk Center
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=$APP_DIR
EnvironmentFile=$APP_DIR/.env
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable vrc

echo ""
echo "=== Setup complete ==="
echo ""
echo "Next steps:"
echo "  1. Copy your project files to $APP_DIR"
echo "  2. Edit $APP_DIR/.env and set ANTHROPIC_API_KEY"
echo "  3. Run: cd $APP_DIR && docker compose up -d"
echo "  4. Seed initial data: docker exec vrc-backend python -m core.seed"
echo "  5. App available at http://your-server-ip"
echo ""
echo "For HTTPS (recommended):"
echo "  certbot --nginx -d your-domain.com"
