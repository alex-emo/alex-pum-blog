#!/usr/bin/env bash
# 一条命令把本地代码同步到服务器并重启。
# 用法：./deploy/deploy.sh root@blog.pum.org.cn
#       REMOTE=root@1.2.3.4 ./deploy/deploy.sh
set -euo pipefail

REMOTE="${1:-${REMOTE:-}}"
if [[ -z "$REMOTE" ]]; then
  echo "用法: $0 user@host" >&2
  exit 1
fi

APP_DIR="${APP_DIR:-/srv/blog}"
SERVICE="${SERVICE:-blog}"
APP_USER="${APP_USER:-blog}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> 同步代码到 $REMOTE:$APP_DIR"
rsync -avz --delete \
  --exclude venv --exclude __pycache__ --exclude '*.pyc' \
  --exclude .env --exclude blog.db --exclude 'blog.db-*' \
  --exclude media --exclude backups --exclude .git \
  --exclude 'app/static/css/palette.css' \
  --exclude 'app/static/css/tokens.css' \
  "$HERE/" "$REMOTE:$APP_DIR/"

# 运行时可写的目录（生成的 palette.css / tokens.css、上传的媒体）交还给应用用户
ssh "$REMOTE" "sudo chown -R $APP_USER:$APP_USER $APP_DIR/app/static/css $APP_DIR/media"

echo "==> 远程迁移 + 重启"
ssh "$REMOTE" "set -e
cd $APP_DIR
sudo -u $APP_USER venv/bin/python -m scripts.manage migrate
systemctl restart $SERVICE
sleep 2
systemctl is-active $SERVICE
curl -fsS http://127.0.0.1:8010/api/health
"

echo "==> 完成：https://blog.pum.org.cn"
