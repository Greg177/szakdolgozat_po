import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path
 
CHILD_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
 
PROBAK = (
    "Lezárom a képernyőt, ahogy kérte.",
    "Rendben, indítom: Spotify.",
    "Négy. Milyen más számításban segíthetek?",
)

DRAIN_IDLE_SEC = 0.35
READ_CHUNK = 4096
FIRST_BYTE_TIMEOUT_SEC = 60.0
 
def voice_sample_rate(data_dir: Path, voice: str) -> int | None:
    config_path = data_dir / f"{voice}.onnx.json"
 
    if not config_path.exists():
        print(f"  !! nincs config: {config_path}")
        return None
 
    config = json.loads(config_path.read_text(encoding = "utf-8"))
    return config.get("audio", {}).get("sample_rate")
 
def piper_argv(data_dir: Path, voice: str) -> list[str]:
    return [
        sys.executable, "-m", "piper",
        "-m", voice,
        "--data-dir", str(data_dir),
        "--output-raw",
    ]
 
def measure_per_utterance(data_dir: Path, voice: str) -> None:
    print("\n=== 2. Utasitasonkenti uj folyamat (a dolgozat 2. kodja) ===")
 
    for text in PROBAK:
        started = time.perf_counter()
        process = subprocess.Popen(
            piper_argv(data_dir, voice),
            stdin = subprocess.PIPE,
            stdout = subprocess.PIPE,
            stderr = subprocess.DEVNULL,
            env = CHILD_ENV,
        )
        audio, _ = process.communicate(text.encode("utf-8") + b"\n", timeout = FIRST_BYTE_TIMEOUT_SEC)
        elapsed = time.perf_counter() - started
 
        print(f"  {elapsed:6.2f} mp | {len(audio):8d} bajt | {text[:40]}")
 
def start_reader(stream, sink: queue.Queue) -> threading.Thread:
    def loop() -> None:
        while True:
            data = stream.read1(READ_CHUNK) if hasattr(stream, "read1") else stream.read(READ_CHUNK)
            if not data:
                break
            sink.put(data)
        sink.put(None)
 
    thread = threading.Thread(target = loop, name = "piper-reader", daemon = True)
    thread.start()
    return thread
 
def read_one_utterance(sink: queue.Queue) -> tuple[float, bytes]:
    """Elso bajt ideje es a teljes PCM, drain-alapu mondathatarral."""
    started = time.perf_counter()
    first_byte_at: float | None = None
    parts: list[bytes] = []
 
    while True:
        timeout = FIRST_BYTE_TIMEOUT_SEC if first_byte_at is None else DRAIN_IDLE_SEC
 
        try:
            data = sink.get(timeout = timeout)
        except queue.Empty:
            break
 
        if data is None:
            break
 
        if first_byte_at is None:
            first_byte_at = time.perf_counter() - started
 
        parts.append(data)
 
    return (first_byte_at if first_byte_at is not None else -1.0), b"".join(parts)
 
def measure_persistent(data_dir: Path, voice: str, sample_rate: int | None) -> None:
    print("\n=== 3. Tartosan futo folyamat (--output-raw, stdin soronkent) ===")
 
    load_started = time.perf_counter()
    process = subprocess.Popen(
        piper_argv(data_dir, voice),
        stdin = subprocess.PIPE,
        stdout = subprocess.PIPE,
        stderr = subprocess.DEVNULL,
        bufsize = 0,
        env = CHILD_ENV,
    )
    sink: queue.Queue = queue.Queue()
    start_reader(process.stdout, sink)
 
    try:
        for index, text in enumerate(PROBAK):
            process.stdin.write(text.encode("utf-8") + b"\n")
            process.stdin.flush()
 
            first_byte, audio = read_one_utterance(sink)
            total = len(audio)
 
            if sample_rate:
                wav_path = Path(f"piper_proba_{voice}_{index + 1}.wav")
                with wave.open(str(wav_path), "wb") as wav_file:
                    wav_file.setnchannels(1)
                    wav_file.setsampwidth(2)
                    wav_file.setframerate(sample_rate)
                    wav_file.writeframes(audio)
 
            if index == 0:
                print(f"  (az elso mondat a modell betoltesét is tartalmazza: "
                      f"{time.perf_counter() - load_started:.2f} mp osszesen)")
 
            hossz = f"{total / (sample_rate * 2):.2f} mp hang" if sample_rate else "? mp hang"
            print(f"  elso bajt: {first_byte:5.2f} mp | {total:8d} bajt = {hossz} | {text[:40]}")
    finally:
        try:
            process.stdin.close()
        except OSError:
            pass
        process.terminate()
        try:
            process.wait(timeout = 5)
        except subprocess.TimeoutExpired:
            process.kill()
 
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required = True, help="A hangmodellt tartalmazo mappa")
    parser.add_argument("--voice", default = "hu_HU-anna-medium",
                        help="Pl. hu_HU-anna-medium, hu_HU-berta-medium, hu_HU-imre-medium")
    args = parser.parse_args()
 
    data_dir = Path(args.data_dir)
 
    print(f"Hangmodell mappa: {data_dir}")
    print(f"Hang: {args.voice}")
    print("\n=== 1. Mintavételi frekvencia ===")
    sample_rate = voice_sample_rate(data_dir, args.voice)
    print(f"  {args.voice}: {sample_rate} Hz")
 
    if sample_rate and sample_rate != 16_000:
        print(f"  FIGYELEM: a bemeneti lancunk 16 000 Hz-es, a Piper kimenete {sample_rate} Hz.")
        print("  A lejatszasnak a Piper sajat frekvenciajat kell hasznalnia, nem a SAMPLE_RATE-et.")
 
    measure_per_utterance(data_dir, args.voice)
    measure_persistent(data_dir, args.voice, sample_rate)
 
    print("\n=== HALLGASD MEG ===")
    print(f"  A tartos meres kiirta a piper_proba_{args.voice}_1..3.wav fajlokat.")
    print("  Ha ezek erthetoen magyarul szolnak es kb. 2 masodpercesek, a kodolas rendben van.")
    print("  Ha hosszabbak es karakterneveket mond bennuk, akkor a PYTHONIOENCODING nem ert celt.")
 
if __name__ == "__main__":
    main()