#!/usr/bin/env bash
# Pull-based deployment: only deploy the exact production commit after successful CI.
set -Eeuo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MALLOC_ARENA_MAX=2
export GIT_TERMINAL_PROMPT=0
cd /home/ec2-user/MovieML
exec 9>/home/ec2-user/.movieml-deploy.lock
flock -n 9 || exit 0
git fetch --no-tags origin production
old=$(git rev-parse HEAD)
target=$(git rev-parse refs/remotes/origin/production)
[[ "$old" != "$target" ]] || exit 0
[[ "$(git branch --show-current)" == production ]]
git diff --quiet && git diff --cached --quiet || { echo "Local tracked changes; deployment skipped"; exit 1; }
git merge-base --is-ancestor "$old" "$target" || { echo "Non-fast-forward; deployment skipped"; exit 1; }
# Public API; no GitHub credentials. A missing, failed or pending CI run never deploys.
if ! curl -fsS --max-time 15 "https://api.github.com/repos/kalinpetrovbg/MovieML/actions/workflows/ci.yml/runs?branch=production&event=push&head_sha=$target&per_page=5" |
  /usr/bin/python3 -c 'import json,sys; sha=sys.argv[1]; runs=json.load(sys.stdin)["workflow_runs"]; sys.exit(0 if any(r["head_sha"]==sha and r["head_branch"]=="production" and r["event"]=="push" and r["conclusion"]=="success" for r in runs) else 1)' "$target"; then
  echo "No verified successful CI for $target; leaving current deployment unchanged"
  exit 0
fi
# Deliberate safety gate: model/data/dependency updates need operator-reviewed migration.
if ! git diff --quiet "$old" "$target" -- data/ requirements.txt requirements-transformers.txt pyproject.toml app/engine.py app/store.py app/train.py app/evaluation.py; then
  echo "Manual deployment required: model, data, or dependency changes in $target"
  exit 1
fi
restart=0
if ! git diff --quiet "$old" "$target" -- app/; then restart=1; fi
if [[ -f "$HOME/.movieml-deploy-failed" ]] && [[ "$(cat "$HOME/.movieml-deploy-failed")" == "$target" ]]; then
  echo "Revision previously failed health checks; operator review required"
  exit 0
fi
rollback() {
  local rc=$?
  trap - ERR
  echo "Deployment failed; restoring $old" >&2
  printf '%s\n' "$target" > "$HOME/.movieml-deploy-failed"
  git reset --keep "$old" || { echo "Rollback requires manual intervention"; exit "$rc"; }
  if (( restart )); then sudo -n systemctl restart movieml.service || true; fi
  exit "$rc"
}
trap rollback ERR
git merge --ff-only "$target"
if (( restart )); then sudo -n systemctl restart movieml.service; fi
healthy=0
for i in $(seq 1 30); do
  if curl -fsS --max-time 5 http://127.0.0.1:8002/health >/dev/null &&
     curl -fsS --max-time 10 'http://127.0.0.1:8002/api/v1/recommend?q=space&limit=1' >/dev/null; then
    healthy=1
    break
  fi
  sleep 2
done
[[ "$healthy" == 1 ]]
curl -fsS --max-time 15 https://movieml.kalin-petrov.com/health
trap - ERR
echo "Deployed $target"
