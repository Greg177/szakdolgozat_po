import argparse
import sys
import time
from pathlib import Path

from one_ai.config import get_ai_settings
from one_ai.stt.transcriber import (
    DEVICE_CPU,
    load_model_class,
)

DOWNLOAD_COMPUTE_TYPE = "int8"

def directory_size_mb(path: Path) -> float:
    if not path.exists():
        return 0.0

    total = sum(item.stat().st_size for item in path.rglob("*") if item.is_file())
    return total / (1024 * 1024)

def fetch(model_size: str, data_dir: Path | None) -> bool:
    location = str(data_dir) if data_dir is not None else "a HuggingFace gyorsitotar"
    print(f"\n{model_size}")
    print(f"    cel: {location}")

    started_at = time.monotonic()

    try:
        load_model_class()(
            model_size,
            compute_type = DOWNLOAD_COMPUTE_TYPE,
            download_root = str(data_dir) if data_dir is not None else None,
            local_files_only = False,
        )
    except Exception as error:
        print(f"    !! nem sikerult: {error}")
        return False

    print(f"    kesz {time.monotonic() - started_at:.1f} mp alatt")
    return True

def main() -> int:
    settigns = get_ai_settings()

    parser = argparse.ArgumentParser(
        description = "A Whisper modellek egyszeri letoltese a helyi modellmappaba."
    )
    parser.add_argument(
        "--data-dir",
        default = settigns.stt_data_dir,
        help = "A modellmappa. Ures ertek eseten a Huggingface gyorsitotar."
    )
    parser.add_argument(
        "--models",
        nargs = "+",
        default = [settigns.stt_model, settigns.stt_cpu_fallback_model],
        help = "A letoltendo modellek. Alapbol a fo modell es a CPU tartalek"
    )
    args = parser.parse_args()

    data_dir = Path(args.data_dir) if args.data_dir else None

    if data_dir is not None:
        data_dir.mkdir(parents = True, exist_ok = True)

    models = list(dict.fromkeys(args.models))

    print("Whisper modellek letoltese")
    print(f"    modellmappa: {data_dir if data_dir is not None else 'HuggingFace gyorsitotar'}")
    print(f"    modellek:    {', '.join(models)}")
    print(
        f"\nA CPU tartalek modell azert kell, mert a rendszer CUDA-hiba eseten arra valt at.\n"
        f"Ha nincs letoltve, a tartalek is elbukik -> a szelid visszaesesbol kemeny hiba keletkezne be."
    )

    failed = [model for model in models if not fetch(model, data_dir)]

    if data_dir is not None:
        print(f"\nA mappa merete most: {directory_size_mb(data_dir):.1f} MB")

    if failed:
        print(f"\nNem sikerult: {', '.join(failed)}")
        print(f"Van halozat? Helyes a modell neve (large-v3, medium, small, base, tiny) ?")
        return 1

    print("\nMinden modell a helyen van. A rendszer innentol halozat nelkul is elindul.")
    return 0

if __name__ == "__main__":
    sys.exit(main())