"""Short-lived, mono microphone capture. Never opens an input on startup."""

import audioop
import time
import threading
import math
import wave
import numpy as np
import sounddevice as sd

LIMIT = 30


def microphone_list():
    devices = sd.query_devices()
    hosts = sd.query_hostapis()
    rows = []
    for i, d in enumerate(devices):
        if d["max_input_channels"] < 1:
            continue
        host = hosts[d["hostapi"]]["name"]
        label = d["name"]
        if len(hosts) > 1:
            label += " · " + host
        rows.append((i, label))
    return rows


def to_16k(data, rate, channels=1):
    """PCM16 in, PCM16-equivalent floating point samples out."""
    if not 8000 <= rate <= 384000 or channels not in (1, 2):
        raise ValueError("录音格式不受支持")
    if channels == 2:
        data = audioop.tomono(data, 2, 0.5, 0.5)
    if rate != 16000 and data:
        # Band-limit before the standard library's rate conversion.
        if rate > 16000 and len(data) >= 160:
            vals = np.frombuffer(data, dtype="<i2").astype(np.float32)
            width = min(80, int(rate / 16000 * 10))
            n = np.arange(-width, width + 1)
            filt = np.sinc(14400 * n / rate) * np.hamming(2 * width + 1)
            vals = np.convolve(
                vals, (filt / filt.sum()).astype(np.float32), mode="same"
            )
            data = np.clip(vals, -32768, 32767).astype("<i2").tobytes()
        data = audioop.ratecv(data, 2, 1, rate, 16000, None)[0]
    return np.frombuffer(data, dtype="<i2").astype(np.float32)


def read_wav(file):
    with wave.open(str(file), "rb") as w:
        if (
            w.getsampwidth() != 2
            or w.getnchannels() not in (1, 2)
            or w.getnframes() > w.getframerate() * LIMIT
        ):
            raise ValueError("请选择 30 秒以内的 16 位单声道或双声道 WAV")
        return to_16k(w.readframes(w.getnframes()), w.getframerate(), w.getnchannels())


class Recording:
    """UI owns the stop Event. Only the capture worker touches PortAudio."""

    def __init__(self):
        self.end = threading.Event()
        self.level = 0.0
        self.started = 0.0
        self.cancelled = False
        self.limit = False
        self.loss = False

    def stop(self, cancel=False):
        self.cancelled |= cancel
        self.end.set()

    def read(self, preferred="", ready=lambda: None):
        device = None
        if preferred:
            device = next(
                (i for i, label in microphone_list() if label == preferred), None
            )
            if device is None:
                raise ValueError("已选麦克风未连接，请到设置里重选。")
        desc = sd.query_devices(device, "input")
        rate = int(desc["default_samplerate"])
        ch = 1
        try:
            sd.check_input_settings(
                device=device, channels=1, dtype="int16", samplerate=rate
            )
        except sd.PortAudioError:
            if desc["max_input_channels"] < 2:
                raise
            ch = 2
        buf = bytearray()
        size = rate * LIMIT * 2 * ch
        updated = [time.monotonic()]

        def ondata(chunk, frames, stamp, status):
            if self.end.is_set():
                return
            updated[0] = time.monotonic()
            if status.input_overflow:
                self.loss = True
            piece = bytes(chunk)[: size - len(buf)]
            buf.extend(piece)
            self.level = (
                min(1.0, math.sqrt(audioop.rms(piece, 2) / 7000)) if piece else 0
            )
            if len(buf) >= size:
                self.limit = True
                self.end.set()

        if self.end.is_set():
            return np.empty(0, np.float32)
        with sd.RawInputStream(
            device=device,
            samplerate=rate,
            channels=ch,
            dtype="int16",
            blocksize=0,
            callback=ondata,
        ) as stream:
            self.started = updated[0] = time.monotonic()
            ready()
            while not self.end.wait(0.04):
                if not stream.active or time.monotonic() - updated[0] > 3:
                    raise ValueError("麦克风已断开，录音已取消。")
                if time.monotonic() - self.started > LIMIT + 0.1:
                    self.limit = True
                    self.end.set()
        if self.cancelled:
            return np.empty(0, np.float32)
        if self.loss:
            raise ValueError("声音有中断，没有自动输入。请再试一次。")
        return to_16k(bytes(buf), rate, ch)
