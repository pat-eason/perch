#!/usr/bin/env bash
# From your computer: copy Perch to the Pi over SSH and run the installer there.
#
#     ./deploy/push.sh you@perch.local [--with-wittypi]
#
# Run it again after changing the code to update the Pi. The options after the
# address go to deploy/install.sh.

set -euo pipefail

if [[ $# -lt 1 || "$1" == -* ]]; then
    echo "Usage: $0 you@perch.local [--with-wittypi]" >&2
    exit 2
fi
target=$1
shift

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
echo "Copying $repo to $target:perch-src"
rsync -az --delete \
    --exclude .venv --exclude var --exclude .git --exclude __pycache__ \
    --exclude .pytest_cache --exclude .DS_Store --exclude '*.egg-info' \
    "$repo/" "$target:perch-src/"
# -t so sudo can ask for your password.
ssh -t "$target" sudo ./perch-src/deploy/install.sh "$@"
