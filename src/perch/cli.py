"""The `perch` command."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
from contextlib import closing
from pathlib import Path

from .clips import Storage
from .db import connect, db_path
from .settings import (
    CAPTURE_RESTART_FIELDS,
    SECRET_FIELDS,
    WEB_RESTART_FIELDS,
    default_data_dir,
    load_settings,
    parse_cli_value,
    save_settings,
    setting_names,
)

SIM_DATA_DIR = Path("var/sim")


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    for noisy in ("botocore", "boto3", "s3transfer", "urllib3", "werkzeug", "moto", "PIL"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def _stop_on_signals() -> threading.Event:
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    return stop


def _data_dir(args: argparse.Namespace) -> Path:
    path = args.data_dir or (SIM_DATA_DIR if args.command == "sim" else default_data_dir())
    try:
        path.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        sys.exit(f"Can't write to {path}. Pass --data-dir (e.g. --data-dir ./var/dev) or set PERCH_DATA_DIR.")
    return path


def _when_it_applies(name: str) -> str:
    """What `perch set` says after changing a setting: whether a service must be restarted."""
    for service, names in (("perch-capture", CAPTURE_RESTART_FIELDS), ("perch-web", WEB_RESTART_FIELDS)):
        if name in names:
            return f"Restart {service} for it to take effect (sudo systemctl restart {service} on the Pi)."
    return "No restart needed: Perch picks it up within a few seconds (the camera waits for a clip in progress to finish)."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="perch", description="Perch: a DIY smart bird-feeder camera.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="where clips, the database and settings live "
        "(default: $PERCH_DATA_DIR or /var/lib/perch; ./var/sim for `perch sim`)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="more detailed logs")
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    p = sub.add_parser("sim", help="run everything on this computer: simulated camera, local S3 stand-in, dashboard")
    p.add_argument("--host", default="127.0.0.1", help="dashboard address (default 127.0.0.1)")
    p.add_argument("--port", type=int, default=8080, help="dashboard port (default 8080)")
    p.add_argument("--s3-port", type=int, default=9000, help="S3 stand-in port (default 9000)")
    p.add_argument(
        "--bird-interval", type=float, default=45, help="average seconds between random birds; 0 for on demand only"
    )
    p.add_argument("--video", type=Path, help="loop this video as the camera feed instead of the drawn scene")
    p.add_argument("--fresh", action="store_true", help="delete the simulator's data folder first")
    p.add_argument(
        "--wifi-setup", action="store_true", help="start like a new device with no saved Wi-Fi, in setup mode"
    )

    p = sub.add_parser("capture", help="run the capture service")
    p.add_argument("--camera", choices=("pi", "sim"), default="pi", help="camera to use (default pi)")
    p.add_argument("--bird-interval", type=float, default=45, help="with --camera sim: seconds between birds")

    p = sub.add_parser("web", help="run the dashboard")
    p.add_argument("--host", default="0.0.0.0", help="address to listen on (default all)")
    p.add_argument("--port", type=int, default=80, help="port (default 80)")
    p.add_argument(
        "--network",
        choices=("none", "nm"),
        default="none",
        help="manage Wi-Fi and setup mode through NetworkManager (nm), as on the Pi; default none",
    )
    p.add_argument("--wifi-interface", default="wlan0", help="with --network nm: the Wi-Fi device (default wlan0)")

    sub.add_parser("uploader", help="run the uploader")
    sub.add_parser("settings", help="show the current settings")

    p = sub.add_parser("set", help="change a setting, e.g. `perch set post_roll_s 4`")
    p.add_argument("name", choices=setting_names(), metavar="NAME")
    p.add_argument("value", help="text for text settings; numbers, null or JSON lists otherwise")

    sub.add_parser("reset-password", help="restore the default dashboard login (perchAdmin / perchPassword)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _setup_logging(args.verbose)
    data_dir = _data_dir(args)
    db_file = db_path(data_dir)

    if args.command == "sim":
        from .sim import run_sim

        run_sim(
            data_dir=data_dir,
            host=args.host,
            port=args.port,
            s3_port=args.s3_port,
            bird_interval_s=args.bird_interval,
            video=args.video,
            fresh=args.fresh,
            wifi_setup=args.wifi_setup,
        )
        return 0

    if args.command == "capture":
        from .capture.camera import open_camera
        from .capture.service import CaptureService

        with closing(connect(db_file)) as conn:
            settings = load_settings(conn)
        options = {"bird_interval_s": args.bird_interval} if args.camera == "sim" else {}
        camera = open_camera(args.camera, settings, **options)
        CaptureService(
            settings=settings, storage=Storage(data_dir), db_file=db_file, camera=camera, stop=_stop_on_signals()
        ).run()
        return 0

    if args.command == "uploader":
        from .uploader import Uploader

        Uploader(storage=Storage(data_dir), db_file=db_file, stop=_stop_on_signals()).run()
        return 0

    if args.command == "web":
        import uvicorn

        from .web.app import create_app

        network = None
        if args.network == "nm":
            from .network import NetworkService
            from .network.button import watch_setup_button
            from .network.nm import NmWifi

            net_conn = connect(db_file)
            network = NetworkService(NmWifi(args.wifi_interface), load_settings=lambda: load_settings(net_conn))
            threading.Thread(target=network.run, name="wifi", daemon=True).start()
            button = watch_setup_button(  # noqa: F841 - kept alive for the button's callbacks
                network.settings.setup_button_gpio, lambda: network.request_setup("Setup button held for 5 s")
            )
            from .status_light import CAPTURE_STATUS_FILE, start_status_light

            start_status_light(
                network.settings.status_led_gpio,
                data_dir / CAPTURE_STATUS_FILE,
                lambda: network.status().mode,
                network.stop,
            )
        try:
            uvicorn.run(create_app(data_dir, network=network), host=args.host, port=args.port, log_level="warning")
        finally:
            if network:
                network.stop.set()
        return 0

    with closing(connect(db_file)) as conn:
        if args.command == "settings":
            values = load_settings(conn).public_dict()
            width = max(map(len, values))
            for name, value in values.items():
                print(f"{name:<{width}}  {value!r}" if value not in ("", None) else f"{name:<{width}}  -")
            return 0
        if args.command == "set":
            try:
                value = parse_cli_value(args.name, args.value)
                save_settings(conn, {args.name: value})
            except ValueError as exc:
                print(exc, file=sys.stderr)
                return 2
            shown = "********" if args.name in SECRET_FIELDS else repr(value)
            print(f"Set {args.name} = {shown}. {_when_it_applies(args.name)}")
            return 0
        if args.command == "reset-password":
            from .web.auth import DEFAULT_PASSWORD, DEFAULT_USERNAME, reset_to_default

            reset_to_default(conn)
            print(f"Dashboard login reset to {DEFAULT_USERNAME} / {DEFAULT_PASSWORD}.")
            return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
