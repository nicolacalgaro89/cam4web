#!/bin/bash
# Install the optional colour filter on a Raspberry with an existing cam4web service.
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo 'Run with sudo: sudo bash scripts/install_pi_filter.sh' >&2
  exit 1
fi
bundle_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
for file in cam4web_agent.py color_filter.py; do
  test -f "$bundle_dir/agent/$file"
done
test -f /etc/cam4web-agent.env
test -d /opt/cam4web/agent
if ! /usr/bin/python3 -c 'from PIL import Image' >/dev/null 2>&1; then
  apt-get update
  apt-get install -y python3-pil
fi
# Check the actual system interpreter before touching the running installation.
/usr/bin/python3 - "$bundle_dir/agent" <<'PY'
import io
import sys
from PIL import Image
sys.path.insert(0, sys.argv[1])
from color_filter import filter_jpeg
image = Image.new('RGB', (32, 24), (140, 70, 130))
source = io.BytesIO()
image.save(source, 'JPEG')
with Image.open(io.BytesIO(filter_jpeg(source.getvalue(), 0.85))) as result:
    assert result.size == (32, 24)
print('Colour filter test: OK')
PY
backup_dir=$(mktemp -d /var/backups/cam4web-filter.XXXXXX)
cp -a /opt/cam4web/agent/cam4web_agent.py "$backup_dir/"
if [ -f /opt/cam4web/agent/color_filter.py ]; then
  cp -a /opt/cam4web/agent/color_filter.py "$backup_dir/"
fi
if [ -f /etc/cam4web-filter.env ]; then
  cp -a /etc/cam4web-filter.env "$backup_dir/"
fi
if [ -f /etc/systemd/system/cam4web-agent.service.d/color-filter.conf ]; then
  cp -a /etc/systemd/system/cam4web-agent.service.d/color-filter.conf "$backup_dir/"
fi
systemctl stop cam4web-agent
trap 'systemctl start cam4web-agent' EXIT
install -o root -g root -m 644 "$bundle_dir/agent/cam4web_agent.py" /opt/cam4web/agent/cam4web_agent.py
install -o root -g root -m 644 "$bundle_dir/agent/color_filter.py" /opt/cam4web/agent/color_filter.py
printf 'CAM4WEB_MAGENTA_REDUCTION=0.85\n' > /etc/cam4web-filter.env
chmod 644 /etc/cam4web-filter.env
mkdir -p /etc/systemd/system/cam4web-agent.service.d
cat > /etc/systemd/system/cam4web-agent.service.d/color-filter.conf <<'CONF'
[Service]
EnvironmentFile=/etc/cam4web-filter.env
CONF
systemctl daemon-reload
systemctl start cam4web-agent
trap - EXIT
systemctl is-active cam4web-agent
printf 'Filter enabled at 85%%. Backup: %s\n' "$backup_dir"
journalctl -u cam4web-agent -n 8 --no-pager
