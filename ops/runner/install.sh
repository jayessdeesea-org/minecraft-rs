#!/usr/bin/env bash
# Registers this machine as the self-hosted runner for agent builds, under a user of its own, so an
# agent run can read and write only that user's home - never the operator's.
#
# Run it as yourself, not under sudo: it asks gh (signed in as an org admin) for a registration token,
# and calls sudo for the steps that need it. Needs git, gh, curl and build-essential already installed.
set -euo pipefail

ORG=jayessdeesea-org
GROUP=agents
LABELS=agent
RUNNER_USER=ghrunner
VERSION=2.339.0
SHA256=f0838d46be1acab720e7d01fdb60ff7b3b5b6c763c3de9d045aadfcbbb4a1599
TARBALL="actions-runner-linux-x64-${VERSION}.tar.gz"
HOME_DIR="/home/${RUNNER_USER}"
RUNNER_DIR="${HOME_DIR}/actions-runner"

if [ "$(id -u)" -eq 0 ]; then
  echo "Run this as yourself, not root: it needs your gh sign-in." >&2
  exit 1
fi

if ! id "$RUNNER_USER" >/dev/null 2>&1; then
  sudo useradd --create-home --shell /bin/bash "$RUNNER_USER"
fi

# The runner's own Rust toolchain; rust-toolchain.toml pins the channel per checkout.
sudo -u "$RUNNER_USER" -H bash -c \
  'command -v rustup >/dev/null 2>&1 || curl --proto =https --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal'

sudo -u "$RUNNER_USER" -H bash -c "
  set -euo pipefail
  mkdir -p '$RUNNER_DIR' && cd '$RUNNER_DIR'
  if [ ! -x ./config.sh ]; then
    curl -fsSLo '$TARBALL' 'https://github.com/actions/runner/releases/download/v${VERSION}/${TARBALL}'
    echo '${SHA256}  ${TARBALL}' | sha256sum -c -
    tar xzf '$TARBALL' && rm '$TARBALL'
  fi
"

TOKEN=$(gh api -X POST "orgs/${ORG}/actions/runners/registration-token" --jq .token)
sudo -u "$RUNNER_USER" -H bash -c "cd '$RUNNER_DIR' && ./config.sh --unattended --replace \
  --url 'https://github.com/${ORG}' --token '$TOKEN' \
  --runnergroup '$GROUP' --labels '$LABELS' --name \"\$(hostname)-agent\""
unset TOKEN

# The runner's home isn't readable by other users, so the service is installed from a root shell there.
sudo bash -c "cd '$RUNNER_DIR' && ./svc.sh install '$RUNNER_USER' && ./svc.sh start"
echo "Runner registered. Check it at https://github.com/organizations/${ORG}/settings/actions/runners"
