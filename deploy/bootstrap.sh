#!/bin/bash
# Run as root once, with reviewed deployment templates and the public deploy key.
set -euo pipefail
bundle=${1:?Path to uploaded deployment bundle}
base=/opt/listening-dream
getent group listening-dream >/dev/null || groupadd --system listening-dream
id listening-dream >/dev/null 2>&1 || useradd --system --gid listening-dream --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin listening-dream
id listening-dream-resolver >/dev/null 2>&1 || useradd --system --gid listening-dream --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin listening-dream-resolver
id listening-dream-deploy >/dev/null 2>&1 || useradd --system --gid listening-dream --home-dir /var/lib/listening-dream-deploy --shell /bin/bash listening-dream-deploy
install -d -o root -g root -m 755 "$base" /var/lib/listening-dream-deploy /var/lib/listening-dream-deploy/.ssh
install -d -o listening-dream-deploy -g listening-dream -m 750 "$base/runtime" "$base/releases" "$base/repo" "$base/cache" "$base/cache/pip"
install -d -o root -g listening-dream -m 750 "$base/data"
install -o root -g root -m 755 "$bundle/deploy.sh" "$base/deploy.sh"
install -o root -g root -m 644 "$bundle/resolver.py" "$base/resolver.py"
install -o root -g root -m 644 "$bundle/listening-dream.service" /etc/systemd/system/listening-dream.service
install -o root -g root -m 644 "$bundle/listening-dream-resolver.service" /etc/systemd/system/listening-dream-resolver.service
printf 'restrict,command="/opt/listening-dream/deploy.sh" %s\n' "$(cat "$bundle/deploy-key.pub")" > /var/lib/listening-dream-deploy/.ssh/authorized_keys
chmod 644 /var/lib/listening-dream-deploy/.ssh/authorized_keys
cat > /etc/ssh/sshd_config.d/61-listening-dream-deploy.conf <<'EOF'
Match User listening-dream-deploy
    AuthenticationMethods publickey
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    AllowTcpForwarding no
    X11Forwarding no
    PermitTTY no
    ForceCommand /opt/listening-dream/deploy.sh
Match all
EOF
printf 'listening-dream-deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart listening-dream.service\n' > /etc/sudoers.d/listening-dream-deploy
chmod 440 /etc/sudoers.d/listening-dream-deploy
visudo -cf /etc/sudoers.d/listening-dream-deploy
/usr/sbin/sshd -t
systemctl reload ssh
systemctl daemon-reload
cat > /etc/nginx/conf.d/listening-dream-limits.conf <<'EOF'
limit_req_zone $binary_remote_addr zone=listening-dream_api:10m rate=5r/s;
limit_conn_zone $binary_remote_addr zone=listening-dream_ip:10m;
limit_conn_zone $server_name zone=listening-dream_global:1m;
EOF
cat > /etc/nginx/sites-available/listening-dream <<'EOF'
server {
    listen 80;
    listen [::]:80;
    server_name listening-dream.sleeping-ai.com;
    location ^~ /.well-known/acme-challenge/ { root /var/www/letsencrypt; }
    location / { return 503; }
}
EOF
ln -sfn /etc/nginx/sites-available/listening-dream /etc/nginx/sites-enabled/listening-dream
nginx -t
systemctl reload nginx
echo 'Prepared isolated users, forced deployment command, unstarted services and HTTP certificate endpoint.'
