"""TouchMic Bluetooth SPP receiver. PCM stays in memory on this computer."""
import languages
from languages import tr
import struct
import sys
import time

HELLO = b"TMC1MIC!"
TEXT = b"TMC1TXT!"
READY = b"TMC1RDY!"
FRAME = b"PCM!"
SAMPLES = struct.Struct("<320h")
STEREO = struct.Struct("<1920h")


def stereo(frame, previous):
    """Interpolate 16 kHz mono to 48 kHz stereo for a standard loopback output."""
    values = []
    for sample in SAMPLES.unpack(frame):
        a = (previous * 2 + sample) // 3
        b = (previous + sample * 2) // 3
        values.extend((a, a, b, b, sample, sample))
        previous = sample
    return STEREO.pack(*values), previous


def receive_text(port, stage):
    if stage is None:
        return
    port.write(b"TMC1INP!")
    header = port.read(4)
    if len(header) != 4:
        return
    size = int.from_bytes(header, "big")
    if not 1 <= size <= 16384:
        return
    data = port.read(size)
    if len(data) != size or 0 in data:
        return
    try:
        stage(data.decode("utf-8"))
    except Exception:
        print(tr("clipboard_failed"), flush=True)
        return
    port.write(b"TMC1PST!")


def receive(port, make_stream, stage=None, switcher=None, mono=False):
    prefix = bytearray()
    while prefix not in (HELLO, TEXT):
        part = port.read(1)
        if not part:
            prefix.clear()
            continue
        prefix.extend(part)
        del prefix[:-len(HELLO)]
    # The incoming COM port can remain open across successive connections.
    while prefix == HELLO:
        with make_stream() as out:
            if switcher:
                switcher.signal("start")
            try:
                port.write(READY)
                print(tr("receiving"), flush=True)
                previous = frames = 0
                heard = False
                while True:
                    header = port.read(4)
                    if header == HELLO[:4]:
                        prefix = header + port.read(4)
                        break
                    if header != FRAME:
                        return
                    data = port.read(SAMPLES.size)
                    if len(data) != SAMPLES.size:
                        return
                    if mono:
                        samples = data
                    else:
                        samples, previous = stereo(data, previous)
                    out.write(samples)
                    if switcher and not heard and any(data):
                        heard = True
                        switcher.signal("sound")
                    frames += 1
                    if frames % 10 == 0:
                        port.write(b"\x06")
            finally:
                if switcher:
                    switcher.signal("stop")
    if prefix == TEXT:
        receive_text(port, stage)


def choose_output(devices, requested):
    if requested is not None:
        if 0 <= requested < len(devices) and devices[requested]["max_output_channels"] >= 2:
            return requested
        raise SystemExit(tr("stereo"))
    for i, device in enumerate(devices):
        name = device["name"].lower()
        if device["max_output_channels"] >= 2 and (
            "blackhole 2ch" in name or "cable input" in name
        ):
            return i
    raise SystemExit(tr("missing_loopback"))


def main():
    import serial
    import serial.tools.list_ports
    import sounddevice as sd

    parser = languages.parser("windows_description")
    parser.add_argument("--list", action="store_true", help=tr("list_devices"))
    parser.add_argument("--port", help=tr("incoming"))
    parser.add_argument("--output", type=int, help=tr("output"))
    args = parser.parse_args()
    if args.list:
        for p in serial.tools.list_ports.comports():
            print(p.device, p.description)
        print(sd.query_devices())
        return
    port = args.port
    if not port and sys.platform == "darwin":
        port = "/dev/cu.Bluetooth-Incoming-Port"
    if not port:
        parser.error(tr("port_required"))
    stage = switcher = None
    if sys.platform == "win32":
        from windows_input import InputSwitch, stage_text
        stage = stage_text
        if args.output is None:
            switcher = InputSwitch()

    def stream():
        try:
            output = choose_output(sd.query_devices(), args.output)
        except SystemExit as err:
            raise OSError(str(err)) from err
        sd.check_output_settings(device=output, channels=2, dtype="int16", samplerate=48000)
        return sd.RawOutputStream(device=output, samplerate=48000, channels=2,
                                  dtype="int16", latency="low")

    print(port, tr("exit"), flush=True)
    while True:
        try:
            with serial.Serial(port, 115200, timeout=2, write_timeout=2) as link:
                print(tr("waiting"), flush=True)
                receive(link, stream, stage, switcher)
        except (OSError, serial.SerialException, sd.PortAudioError) as err:
            print(tr("retry"), err, flush=True)
            time.sleep(2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(tr("stopped"))
