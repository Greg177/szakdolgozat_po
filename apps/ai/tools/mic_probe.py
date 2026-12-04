import argparse
import logging
import time

import numpy as np
from openwakeword.model import Model as OpenWakeWordModel
from openwakeword.utils import download_models

from one_ai.audio.capture import MicrophoneStream
from one_ai.audio.constants import FRAME_DURATION_SEC, INT16_MAX
from one_ai.bootstrap import prepare_runtime
from one_ai.config import get_ai_settings

REPORT_INTERVAL_SEC = 0.5
FRAME_READ_TIMEOUT_SEC = 1.0


def parse_args() -> argparse.Namespace:
    settings = get_ai_settings()

    parser = argparse.ArgumentParser(description = "Mikrofon- es ebresztoszo-diagnosztika")
    parser.add_argument("--gain", type = float, default = settings.input_gain)
    parser.add_argument("--device-name", default = settings.input_device_name)
    parser.add_argument("--model", default = settings.wake_word_model)
    parser.add_argument("--threshold", type = float, default = settings.wake_word_threshold)
    parser.add_argument("--seconds", type = float, default = 60.0)

    return parser.parse_args()


def print_summary(best_score: float, best_run: int, threshold: float) -> None:
    print()
    print(f"Legmagasabb pontszam        : {best_score:.3f}   (kuszob: {threshold})")
    print(f"Leghosszabb sorozat a kuszob felett: {best_run} keret "
          f"({best_run * FRAME_DURATION_SEC:.2f} mp)")
    print()

    if best_run == 0:
        print("-> A kuszob felett egyetlen keret sem volt.")
        print("   Probald alacsonyabb ertekkel: --threshold 0.3")
        return

    print(f"-> A detektor {best_run} egymast koveto keretet lat a kuszob felett.")
    print(f"   A wake_word_patience ennel kisebb kell legyen, kulonben sosem tuzel.")


def main() -> None:
    logging.basicConfig(level = logging.INFO, format = "%(message)s")
    args = parse_args()
    prepare_runtime()

    download_models([args.model])
    model = OpenWakeWordModel(wakeword_models = [args.model], inference_framework = "onnx")
    model_name = next(iter(model.models))

    print(f"Modell : {model_name}")
    print(f"Eszkoz : {args.device_name or '(rendszer alapertelmezett)'}")
    print(f"Gain   : {args.gain}   |   Kuszob: {args.threshold}   |   Keret: {FRAME_DURATION_SEC * 1000:.0f} ms")
    print("Mondd ki az ebresztoszot tobbszor. Kilepes: Ctrl+C")
    print()
    print(f"{'hatra':>6} | {'szint':>7} | {'csucs':>7} | {'vagott':>6} | {'wake max':>9} | {'sorozat':>7}")

    best_score = 0.0
    best_run = 0
    current_run = 0

    levels: list[float] = []
    peaks: list[float] = []
    scores: list[float] = []
    runs: list[int] = []
    clipped = 0

    deadline = time.monotonic() + args.seconds
    next_report = time.monotonic() + REPORT_INTERVAL_SEC

    try:
        with MicrophoneStream(device_name = args.device_name, gain = args.gain) as microphone:
            while time.monotonic() < deadline:
                frame = microphone.read(timeout = FRAME_READ_TIMEOUT_SEC)
                if frame is None:
                    continue

                wide = frame.astype(np.int32)
                levels.append(float(np.sqrt(np.mean(wide.astype(np.float64) ** 2))) / INT16_MAX)
                peaks.append(float(np.max(np.abs(wide))) / INT16_MAX)
                clipped += int(np.sum(np.abs(wide) >= INT16_MAX))

                score = float(model.predict(frame)[model_name])
                scores.append(score)
                best_score = max(best_score, score)

                if score >= args.threshold:
                    current_run += 1
                    best_run = max(best_run, current_run)
                else:
                    current_run = 0
                runs.append(current_run)

                now = time.monotonic()
                if now < next_report:
                    continue

                print(
                    f"{deadline - now:6.1f} | {np.mean(levels) * 100:6.2f}% | {max(peaks) * 100:6.2f}% "
                    f"| {clipped:6d} | {max(scores):9.3f} | {max(runs):7d}"
                )

                levels.clear()
                peaks.clear()
                scores.clear()
                runs.clear()
                clipped = 0
                next_report = now + REPORT_INTERVAL_SEC
    except KeyboardInterrupt:
        print("\nMegszakitva.")

    print_summary(best_score, best_run, args.threshold)


if __name__ == "__main__":
    main()