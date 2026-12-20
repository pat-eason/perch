#!/usr/bin/env bash
# Install or update Perch on a Raspberry Pi running Raspberry Pi OS Lite (64-bit).
#
# Run it on the Pi from a copy of this repository:
#     sudo ./deploy/install.sh [--with-wittypi]
# or from your computer with deploy/push.sh, which copies the repository over and runs it.
#
# It is safe to run again: that is how Perch is updated. It
#   - installs the apt packages Perch needs (Picamera2, GPIO, I2C tools),
#   - turns on I2C and the serial port's hardware (the Witty Pi watches its TX pin),
#   - creates the `perch` user and /var/lib/perch,
#   - copies the code to /opt/perch and installs it in a venv there,
#   - installs the systemd services, the polkit rule and the captive-portal DNS file,
#   - restarts the services and checks that the dashboard answers.
# With --with-wittypi it also runs UUGear's Witty Pi 4 installer, once.
#
# Not yet tried on hardware.

set -euo pipefail

APP_DIR=/opt/perch
DATA_DIR=/var/lib/perch
SERVICES=(perch-capture perch-uploader perch-web)
WITTYPI_URL=https://www.uugear.com/repo/WittyPi4/install.sh

with_wittypi=0
for arg in "$@"; do
    case "$arg" in
        --with-wittypi) with_wittypi=1 ;;
        -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $arg (try --help)" >&2; exit 2 ;;
    esac
done

step() { printf '\n==> %s\n' "$*"; }

if [[ $EUID -ne 0 ]]; then
    echo "Run this with sudo: sudo $0 $*" >&2
    exit 1
fi
if ! grep -qiE 'raspbian|debian' /etc/os-release; then
    echo "This installer is for Raspberry Pi OS. Stopping." >&2
    exit 1
fi

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
if [[ ! -f "$repo/pyproject.toml" || ! -d "$repo/src/perch" ]]; then
    echo "Can't find the Perch repository around $0." >&2
    exit 1
fi

step "Installing packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
    python3-picamera2 python3-venv python3-pip python3-gpiozero python3-lgpio \
    i2c-tools rsync curl network-manager

if command -v raspi-config >/dev/null; then
    step "Turning on I2C and the serial port's hardware"
    raspi-config nonint do_i2c 0          # 0 means on: the BME280 and the Witty Pi
    raspi-config nonint do_serial_hw 0    # the Witty Pi watches TX to tell when the Pi is off
    raspi-config nonint do_serial_cons 1  # 1 means off: no login shell on the serial port
fi

step "Creating the perch user and $DATA_DIR"
if ! id perch >/dev/null 2>&1; then
    useradd --system --home-dir "$DATA_DIR" --shell /usr/sbin/nologin perch
fi
for group in video gpio i2c; do
    if getent group "$group" >/dev/null; then
        usermod -aG "$group" perch
    fi
done
install -d -o perch -g perch -m 750 "$DATA_DIR"

step "Copying Perch to $APP_DIR"
install -d "$APP_DIR"
if [[ "$repo" != "$APP_DIR" ]]; then
    rsync -a --delete \
        --exclude .venv --exclude var --exclude .git --exclude __pycache__ \
        --exclude .pytest_cache --exclude .DS_Store --exclude '*.egg-info' \
        "$repo/" "$APP_DIR/"
fi

step "Installing Perch into $APP_DIR/.venv"
if [[ ! -x "$APP_DIR/.venv/bin/python" ]]; then
    # --system-site-packages so Picamera2, numpy and gpiozero come from apt.
    python3 -m venv --system-site-packages "$APP_DIR/.venv"
fi
"$APP_DIR/.venv/bin/pip" install --quiet --disable-pip-version-check --upgrade "$APP_DIR"

step "Installing the services, polkit rule and captive-portal DNS"
install -m 644 "$APP_DIR"/deploy/systemd/*.service /etc/systemd/system/
install -d /etc/polkit-1/rules.d
install -m 644 "$APP_DIR/deploy/polkit/50-perch.rules" /etc/polkit-1/rules.d/
install -d /etc/NetworkManager/dnsmasq-shared.d
install -m 644 "$APP_DIR/deploy/NetworkManager/dnsmasq-shared.d/perch-captive.conf" \
    /etc/NetworkManager/dnsmasq-shared.d/
systemctl daemon-reload
systemctl enable --quiet "${SERVICES[@]}"
systemctl restart "${SERVICES[@]}"

if [[ $with_wittypi -eq 1 ]]; then
    home=$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)
    if [[ -d "$home/wittypi" ]]; then
        step "The Witty Pi software is already in $home/wittypi"
    else
        step "Installing the Witty Pi 4 software (UUGear's installer)"
        (cd "$home" && curl -fsSL -o wittypi-install.sh "$WITTYPI_URL" && sh wittypi-install.sh)
        echo "Reboot when it's done, then set the Witty Pi up as in ASSEMBLY.md stage 2."
    fi
fi

step "Checking the dashboard"
for _ in $(seq 30); do
    if curl -fsS -o /dev/null http://localhost/login; then
        echo "The dashboard is up: http://$(hostname).local/"
        echo "Log in as perchAdmin / perchPassword, then change the password."
        exit 0
    fi
    sleep 1
done
echo "The dashboard didn't answer within 30 s. See: journalctl -u perch-web -n 50" >&2
systemctl --no-pager --lines=0 status "${SERVICES[@]}" >&2 || true
exit 1
