import argparse
import subprocess
import sys
import time

import httpx

from one_ai.config import get_ai_settings
from one_ai.llm.client import OllamaClient, OllamaError
from one_ai.llm.prompt import build_messages
from one_ai.llm.schema import INTENT_JSON_SCHEMA

PS_PATH = "/api/ps"
TIMEOUT_SEC = 5.0

NVIDIA_SMI = [
    "nvidia-smi",
    "--query-gpu=memory.used,memory.total",
    "--format=csv,noheader,nounits",
]

MONDATOK = (
    ("nyisd meg a jegyzettombot", False),
    ("mennyi ketto meg ketto",    True),
    ("halkitsd le",               False),
    ("ki festette a mona lisat",  True),
    ("zarold le a gepet",         False),
    ("hany kontinens van",        True),
    ("hangositsd fel",            False),
)

def gpu_use_mb() -> str:
    try:
        output = subprocess.run(
            NVIDIA_SMI, capture_output = True, text = True, timeout = 10.0, check = True
        ).stdout.strip()
    except Exception:
        return "?"

    return output.splitlines()[0].split(",")[0].strip()

def load_models(base_url: str) -> str:
    try:
        response = httpx.get(base_url.rstrip("/") + PS_PATH, timeout = TIMEOUT_SEC)
        response.raise_for_status()
        models = response.json().get("models", [])
    except Exception:
        return "?"

    return ", ".join(model.get("name", "?") for model in models) or "(nincs)"

def call(client: OllamaClient, model: str, szoveg: str) -> float:
    kezdet = time.monotonic()

    try:
        client.chat_json(build_messages(szoveg), INTENT_JSON_SCHEMA, model = model)
    except OllamaError as error:
        print(f"!!  {error}")

    return time.monotonic() - kezdet

def main() -> int:
    settings = get_ai_settings()

    parser = argparse.ArgumentParser(description = "A ket modell kozti valtas aranak merese")
    parser.add_argument("--nagy", required = True, help = "A csevego modell neve")
    parser.add_argument("--kicsi", default = "", help = "A szandekmodell. Ures: a configbol")
    args = parser.parse_args()

    kicsi = args.kicsi or settings.llm_model
    nagy = args.nagy

    print(f"Ollama  :   {settings.llm_base_url}")
    print(f"kicsi   :   {kicsi} (szandek - MINDIG lefut)")
    print(f"nagy   :   {nagy} (csak a csevego valaszra)")
    print(f"\nKiindulas: {gpu_use_mb()} MiB, betoltve: {load_models(settings.llm_base_url)}\n")

    client = OllamaClient(
            base_url = settings.llm_base_url,
            model = settings.llm_model,
            keep_alive = settings.llm_keep_alive,
            temperature = settings.llm_temperature,
            num_predict = settings.llm_num_predict,
            disable_thinking = settings.llm_disable_thinking,
            timeout_sec = settings.llm_timeout_sec,
    )

    parancs_idok: list[float] = []
    parancs_valtas_utan: list[float] = []
    csevego_idok: list[float] = []
    elozo_csevego = False

    try:
        for szoveg, csevego in MONDATOK:
            szandek_ido = call(client, kicsi, szoveg)

            if elozo_csevego:
                parancs_valtas_utan.append(szandek_ido)
                jel = "<- VISSZAVALTAS"
            else:
                parancs_idok.append(szandek_ido)
                jel = ""

            print(f"    {szoveg}")
            print(f"    szandek ({kicsi}): {szandek_ido:6.2f} mp {jel}")

            if csevego:
                valasz_ido = call(client, nagy, szoveg)
                csevego_idok.append(valasz_ido)
                print(f"    valasz ({nagy}): {valasz_ido:6.2f} mp <- VALTAS")
                print(f"    A FORDULO OSSZESEN: {szandek_ido + valasz_ido:6.2f} mp")

            print(f"    [{gpu_use_mb()} MiB | {load_models(settings.llm_base_url)}]")
            elozo_csevego = csevego
    finally:
        client.close()


    def osszegzes(cimke: str, meresek: list[float]) -> None:
        if not meresek:
            return
        print(f"    {cimke:<34} {', '.join(f'{ido:.2f}' for ido in meresek)} mp")

    print()
    osszegzes("parancs, valtas nelkul:", parancs_idok)
    osszegzes("parancs csevego UTAN (visszavaltas):", parancs_valtas_utan)
    osszegzes("csevego valasz (valtas utan):", csevego_idok)

    print("\n  Amit el kell dontenie ennek a meresnek:")
    print("    -> ha a VISSZAVALTAS is draga, a lassulas a parancsokat is erinti majd")
    print("    -> ha csak az ELSO valtas draga, a lemez-gyorsitotar elviszi, es a terv all.")
    return 0

if __name__ == "__main__":
    sys.exit(main())