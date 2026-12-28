#!/bin/bash
set -euo pipefail
base=/opt/listening-dream
exec 9>"$base/runtime/index-refresh.lock"
flock -n 9 || exit 0
out="$base/data/index-$(date -u +%Y%m%dT%H%M%SZ)"
published=0
cleanup() {
 result=$?
 if [[ "$published" != 1 ]]; then
  if [[ "$(readlink -f "$base/data/index" || true)" == "$out" && -n "${previous:-}" ]]; then
   ln -sfn "$previous" "$base/data/index-next"
   mv -Tf "$base/data/index-next" "$base/data/index"
   systemctl restart listening-dream-resolver listening-dream || true
  fi
  if [[ "$(readlink -f "$base/data/index" || true)" != "$out" && -d "$out" ]]; then rm -rf -- "$out"; fi
 fi
 return "$result"
}
trap cleanup EXIT
export HF_TOKEN_PATH="$CREDENTIALS_DIRECTORY/hf-token"
export HF_HOME="$base/cache/huggingface"
export HF_HUB_DISABLE_PROGRESS_BARS=1
"$base/refresh-venv/bin/python" "$base/runtime/current/scripts/refresh_collections.py" --base "$base/data/index" --output "$out" --cache "$base/cache/huggingface"
# Retain the old immutable generation for rollback; readers switch only after success.
chown -R listening-dream:listening-dream "$out"
if [[ ! -L "$base/data/index" ]]; then mv "$base/data/index" "$base/data/index-lyria-original"; fi
previous=$(readlink -f "$base/data/index" || true)
[[ -n "$previous" ]] || previous="$base/data/index-lyria-original"
ln -sfn "$out" "$base/data/index-next"
mv -Tf "$base/data/index-next" "$base/data/index"
systemctl restart listening-dream-resolver listening-dream
if ! curl --retry 5 --retry-connrefused --retry-delay 2 --fail --silent http://127.0.0.1:18921/api/health; then
 ln -sfn "$previous" "$base/data/index-next"; mv -Tf "$base/data/index-next" "$base/data/index"
 systemctl restart listening-dream-resolver listening-dream
 exit 1
fi
published=1
# Retain the original Lyria base and two most recent successful generations.
python3 - "$base/data" <<'PY'
import pathlib,shutil,sys
root=pathlib.Path(sys.argv[1]);current=(root/'index').resolve()
old=sorted((p for p in root.glob('index-20*') if p.is_dir()),reverse=True)
for path in old[2:]:
 if path.resolve()!=current:shutil.rmtree(path)
PY
