import argparse
import subprocess
import sys
import time

import httpx

from one_ai.config import get_ai_settings

PS_PATH = "/api/ps"
PS_TIMEOUT_SEC = 5.0

NVIDIA_SMI = [
    "nvidia-smi",
    "--query-gpu=memory.used,memory.total",
    "--format=csv,noheader,nounits",
]

PROBA_MONDAT = "nyisd meg a jegyzettombot"

def gpu_memory_mb() -> tuple[int, int] | None:
    try:
        output = subprocess.run(
            NVIDIA_SMI, capture_output = True, text = True, timeout = 10.0, check = True
        ).stdout.strip()
    except Exception:
        return None

    first_line = output.splitlines()[0]
    used, total = (int(part.strip()) for part in first_line.split(","))
    return used, total

def ollama_models(base_url: str) -> list[dict] | None:
    try:
        response = httpx.get(base_url.rstrip("/") + PS_PATH, timeout = PS_TIMEOUT_SEC)
        response.raise_for_status()
    except Exception:
        return None

    return response.json().get("models", [])

def print_snapshot(label: str, base_url: str) -> None:
    print(f"\n\/=== {label} ===\/")

    memory = gpu_memory_mb()

    if memory is None:
        print(f"  GPU   : nincs nvidia-smi (csak CPU?)")
    else:
        used, total = memory
        print(f"  GPU   : {used} / {total} MB ({100 * used // total}%)")

    models = ollama_models(base_url)

    if models is None:
        print(f"  Ollama    : nem elerheto ({base_url})")
        return

    if not models:
        print(f"  Ollama    : nincs betoltott modell")
        return

    for model in models:
        name = model.get("name", "?")
        size = model.get("size", 0)
        in_vram = model.get("size_vram", 0)

        if size <= 0:
            print(f"  {name}: ismeretlen meret")
            continue

        percent = 100 * in_vram // size
        where = "100% GPU" if in_vram >= size else f"{percent}% GPU / {100 - percent}% CPU"
        print(f"  {name:<22}: {size // (1024 * 1024)} MB, ebbol a VRAM-ban {in_vram // (1024 * 1024)} MB -> {where}")

        if in_vram < size:
            print("  FIGYELEM --> a modell reszben a CPU-n fur, ez lassulast okoz.")

def warm_up_ollama(settings) -> float:
    from one_ai.llm.client import OllamaClient
    from one_ai.llm.recognizer import IntentRecognizer

    client = OllamaClient(
        base_url = settings.llm_base_url,
        model = settings.llm_model,
        keep_alive = settings.llm_keep_alive,
        temperature = settings.llm_temperature,
        num_predict = settings.llm_num_predict,
        disable_thinking = settings.llm_disable_thinking,
        timeout_sec = settings.llm_timeout_sec,
    )
    recognizer = IntentRecognizer(client)

    started_at = time.monotonic()
    result = recognizer.recognize(PROBA_MONDAT)
    elapsed = time.monotonic() - started_at

    print(f"  szandek: {result.intent.value} ({elapsed:.2f} mp)")
    client.close()
    return elapsed

def load_whisper(settings):
    from one_ai.stt.transcriber import WhisperTranscriber

    transcriber = WhisperTranscriber(
        model_size = settings.stt_model,
        compute_type = settings.stt_compute_type,
        language = settings.stt_language,
        data_dir = settings.stt_data_dir,
    )

    started_at = time.monotonic()
    transcriber.load()
    elapsed = time.monotonic() - started_at

    print(f"  eszkoz: {transcriber.device}, betoltes: {elapsed:.2f} mp")
    return transcriber, elapsed

def run_scenario(settings) -> None:
    base_url = settings.llm_base_url

    print("\n" + "=" * 65)
    print("FORGATOKONYV: a ket modell egyuttfutasa")
    print("=" * 65)
    print(
        "\nA lepesek szandekosan ebben a sorrendben vannak: elosszor LLM foglalja el helyet,\n"
        "aztan jon a Whisper melle. Ebbol latszik, hogy a masik betoltes az ami kiszoritja az elsot a VRAM-bol."
    )

    print_snapshot("1. Kiindulas (csak az asztal)", base_url)

    print("\n=== 2. Az Ollama bemelegitese ===")
    first_intent = warm_up_ollama(settings)
    print_snapshot("2. Utana (LLM a VRAM-ban)", base_url)

    print("\n=== 3. A Whisper betoltese ===")
    transcriber, whisper_load = load_whisper(settings)
    print_snapshot("3. Utana (LLM + Whisper)", base_url)

    print("\n=== 4. Ujabb szandekfelismeres a Whisper MELLETT ===")
    second_intent = warm_up_ollama(settings)
    print_snapshot("4. Vegallapot", base_url)
    print(f"\n (a Whisper betoltve: {transcriber.is_loaded})")

    print("\n" + "=" * 65)
    print("OSSZEGZES")
    print("=" * 65)
    print(f"  elso szandekfelismeres (hideg modell)   : {first_intent:.2f} mp")
    print(f"  Whisper betoltese (mar foglalt VRAM)    : {whisper_load:.2f} mp")
    print(f"  szandekfelismeres a Whisper mellett     : {second_intent:.2f} mp")

    print(
        "\n Ami kiderul a meresbol:\n"
        " - ha a 4. lepesben minden modell '100% GPU', a lassulas NEM VRAM-szoritas,"
        " hanem a modellbetoltes egyszeri koltsege."
        " - ha barmelyik modell reszben a CPU-n van akkor meg is van mi okozza a lassusagot."
    )

def main() -> int:
    settings = get_ai_settings()

    parser = argparse.ArgumentParser(
        description = "A hangreteg VRAM-hasznalatanak merese egyuttfuto modellekkel."
    )
    parser.add_argument(
        "--forgatokonyv",
        action = "store_true",
        help = "A teljes meres lefuttatasa (betolti az LLM-et es a Whispert is).",
    )
    args = parser.parse_args()

    print("VRAM - meres")
    print(f"  Ollama: {settings.llm_base_url} ({settings.llm_model})")
    print(f"  Whisper: {settings.stt_model} ({settings.stt_compute_type})")

    if args.forgatokonyv:
        run_scenario(settings)
        return 0

    print_snapshot("Pillanatfelvetel", settings.llm_base_url)
    print(
        "Felhivnam figyelmet ez csak mostani allapot a teljes mereshez ez kell --> "
        "python -m tools.vram_proba --forgatokonyv"
    )
    return 0

if __name__ == "__main__":
    sys.exit(main())