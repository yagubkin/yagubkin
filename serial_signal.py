#!/usr/bin/env python3

import argparse
import sys
import time
import signal
from typing import List, Optional

try:
    import serial
    from serial.tools import list_ports
except Exception as exc:  # noqa: BLE001
    print("pyserial is required. Install with: pip install pyserial", file=sys.stderr)
    raise


def list_serial_ports() -> List[str]:
    ports = list_ports.comports()
    return [port.device for port in ports]


def prompt_user_to_select_port(available_ports: List[str]) -> str:
    if not available_ports:
        print("No serial ports found.")
        sys.exit(1)

    print("Available serial ports:")
    for idx, dev in enumerate(available_ports):
        print(f"  {idx}: {dev}")

    while True:
        selection = input("Select port index: ").strip()
        if selection.isdigit():
            index = int(selection)
            if 0 <= index < len(available_ports):
                return available_ports[index]
        print("Invalid selection. Try again.")


def prompt_user_for_baud_rate(default_baud: int = 9600) -> int:
    while True:
        selection = input(f"Enter baud rate [{default_baud}]: ").strip()
        if selection == "":
            return default_baud
        if selection.isdigit():
            return int(selection)
        print("Invalid baud rate. Enter a number like 9600, 115200, ...")


def open_serial(port: str, baud: int, timeout: float = 0.1) -> serial.Serial:
    try:
        ser = serial.Serial(port=port, baudrate=baud, timeout=timeout)
        return ser
    except Exception as exc:  # noqa: BLE001
        print(f"Failed to open {port} at {baud} baud: {exc}", file=sys.stderr)
        sys.exit(2)


def send_data(
    ser: serial.Serial,
    data: bytes,
    count: Optional[int] = 1,
    delay_s: float = 0.0,
) -> None:
    try:
        sent = 0
        while count is None or sent < count:
            ser.write(data)
            ser.flush()
            sent += 1
            if delay_s > 0:
                time.sleep(delay_s)
    except KeyboardInterrupt:
        pass


def send_pattern(
    ser: serial.Serial,
    pattern: bytes,
    duration_s: Optional[float] = None,
    packet_size: int = 256,
) -> None:
    start = time.monotonic()
    try:
        while True:
            if duration_s is not None and (time.monotonic() - start) >= duration_s:
                break
            # Fill a buffer with repeated pattern to reduce syscall overhead
            repeats = max(1, packet_size // max(1, len(pattern)))
            buf = pattern * repeats
            ser.write(buf)
            ser.flush()
    except KeyboardInterrupt:
        pass


def toggle_line(
    ser: serial.Serial,
    line: str,
    frequency_hz: float,
    duration_s: Optional[float],
) -> None:
    period = 1.0 / frequency_hz if frequency_hz > 0 else 0.0
    start = time.monotonic()

    def set_line(state: bool) -> None:
        if line == "dtr":
            ser.setDTR(state)
        elif line == "rts":
            ser.setRTS(state)
        else:
            raise ValueError("Unsupported line; expected 'dtr' or 'rts'")

    try:
        state = False
        set_line(state)
        while True:
            if duration_s is not None and (time.monotonic() - start) >= duration_s:
                break
            state = not state
            set_line(state)
            if period > 0:
                time.sleep(period / 2)
            else:
                # If frequency is 0, just toggle as fast as possible
                pass
    except KeyboardInterrupt:
        pass
    finally:
        # Leave line low for safety
        set_line(False)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Output a signal over a serial (COM) port: send data, patterns, or toggle DTR/RTS.\n"
            "You can specify --port/--baud or be prompted interactively."
        )
    )

    parser.add_argument("--port", help="Serial port device (e.g., /dev/ttyUSB0, COM3)")
    parser.add_argument("--baud", type=int, help="Baud rate (e.g., 9600, 115200)")

    subparsers = parser.add_subparsers(dest="mode", required=False)

    # write mode
    write_p = subparsers.add_parser("write", help="Send raw data once or repeatedly")
    write_p.add_argument("--text", help="UTF-8 text to send; if omitted, reads from stdin")
    write_p.add_argument(
        "--hex",
        help=(
            "Hex bytes to send (e.g., '55 aa 00 ff'); overrides --text if provided"
        ),
    )
    write_p.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of times to send the payload (use 0 for infinite)",
    )
    write_p.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Delay in seconds between sends",
    )

    # pattern mode
    patt_p = subparsers.add_parser(
        "pattern", help="Continuously send a repeated byte pattern"
    )
    patt_p.add_argument(
        "--pattern",
        default="55",
        help=("Hex pattern, e.g., '55' or '55aa'. Default: 55"),
    )
    patt_p.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Duration in seconds (omit for until Ctrl+C)",
    )
    patt_p.add_argument(
        "--packet-size",
        type=int,
        default=256,
        help="Chunk size per write for efficiency",
    )

    # toggle mode
    tog_p = subparsers.add_parser("toggle", help="Toggle DTR or RTS line")
    tog_p.add_argument(
        "--line",
        choices=["dtr", "rts"],
        default="dtr",
        help="Control line to toggle",
    )
    tog_p.add_argument(
        "--freq",
        type=float,
        default=10.0,
        help="Toggle frequency in Hz (approximate)",
    )
    tog_p.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Duration in seconds (omit for until Ctrl+C)",
    )

    return parser.parse_args(argv)


def parse_hex_string(hex_string: str) -> bytes:
    cleaned = hex_string.replace(" ", "").replace("_", "").replace(":", "")
    if len(cleaned) % 2 == 1:
        cleaned = "0" + cleaned
    try:
        return bytes.fromhex(cleaned)
    except ValueError as exc:
        raise SystemExit(f"Invalid hex string: {hex_string}") from exc


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)

    # Handle Ctrl+C gracefully for entire program
    signal.signal(signal.SIGINT, signal.default_int_handler)

    port = args.port
    baud = args.baud

    if port is None:
        ports = list_serial_ports()
        port = prompt_user_to_select_port(ports)

    if baud is None:
        baud = prompt_user_for_baud_rate(9600)

    ser = open_serial(port, baud)
    print(f"Opened {port} at {baud} baud")

    mode = args.mode or "write"

    if mode == "write":
        if args.hex:
            payload = parse_hex_string(args.hex)
        elif args.text is not None:
            payload = args.text.encode("utf-8")
        else:
            print("Reading data from STDIN... (Ctrl+D to end)")
            payload = sys.stdin.buffer.read()
        count = None if args.count == 0 else args.count
        send_data(ser, payload, count=count, delay_s=args.delay)

    elif mode == "pattern":
        pattern_bytes = parse_hex_string(args.pattern)
        send_pattern(
            ser,
            pattern=pattern_bytes,
            duration_s=args.duration,
            packet_size=args.packet_size,
        )

    elif mode == "toggle":
        toggle_line(
            ser,
            line=args.line,
            frequency_hz=args.freq,
            duration_s=args.duration,
        )

    else:
        print(f"Unknown mode: {mode}", file=sys.stderr)
        sys.exit(3)

    ser.close()
    print("Done.")


if __name__ == "__main__":
    main()