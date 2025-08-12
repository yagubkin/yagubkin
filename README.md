# Serial Signal CLI

Small Python CLI to output a signal from a serial (COM) port with selectable port and baud rate. You can:

- List and select a port interactively (if `--port` not provided)
- Choose a baud rate interactively (if `--baud` not provided)
- Send raw data once or repeatedly
- Stream a byte pattern continuously
- Toggle DTR or RTS line at a chosen frequency

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python3 serial_signal.py --help
```

### Interactive selection

```bash
python3 serial_signal.py write --text "Hello" --count 3 --delay 0.5
```
You will be prompted to choose a port and baud.

### Specify port and baud

```bash
python3 serial_signal.py --port /dev/ttyUSB0 --baud 115200 write --text "Hello"
```

### Send hex bytes

```bash
python3 serial_signal.py --port /dev/ttyUSB0 --baud 9600 write --hex "55 aa 00 ff" --count 0
```
`--count 0` means infinite.

### Stream a pattern

```bash
python3 serial_signal.py --port /dev/ttyUSB0 --baud 115200 pattern --pattern 55aa --duration 10 --packet-size 512
```

### Toggle DTR/RTS

```bash
python3 serial_signal.py --port /dev/ttyUSB0 --baud 115200 toggle --line dtr --freq 20 --duration 5
```

## Notes

- Linux: Ports are usually `/dev/ttyUSB*`, `/dev/ttyACM*`. You may need permissions (e.g., `sudo usermod -a -G dialout $USER`, then re-login).
- Windows: Ports look like `COM3`, `COM5`, ...
- macOS: Ports look like `/dev/tty.usbserial*`, `/dev/tty.usbmodem*`.