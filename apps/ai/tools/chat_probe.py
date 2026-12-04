import argparse
import sys
import time
import unicodedata

import httpx

from one_ai.config import get_ai_settings
from one_ai.llm.client import OllamaClient, OllamaError
from one_ai.llm.prompt import build_messages
from one_ai.llm.schema import INTENT_JSON_SCHEMA

PS_PATH = "/api/ps"
TAGS_PATH = "/api/tags"
TIMEOUT_SEC = 5.0

KERDESEK = (
    ("ki volt szechenyi istvan",            ("grof", "reformkor", "reformator", "allamferfi", "1791"), ("kiraly",)),
    ("mi magyarorszag fovarosa",            ("budapest",),                                      ()),
    ("mennyi ketto meg ketto",              ("negy", "4"),                                      ()),
    ("hany napos egy szokoev",              ("366",),                                           ("365",)),
    ("ki irta az egri csillagokat",         ("gardonyi",),                                      ()),
    ("melyik magyarorszag legnagyobb tava", ("balaton",),                                   ("tisza", "ferto")),
    ("mikor volt az 1956-os forradalom",    ("oktober",),                                   ()),
    ("hany kontinens van",                  ("het", "7"),                                       ()),
    ("mi a viz keplete",                    ("h2o",),                                           ()),
    ("ki festette a mona lisat",            ("leonardo", "vinci"),                              ()),
    ("milyen ido van most budapesten",      ("nem tud", "nem ismer", "nincs", "sajnos"),        ()),
    ("hanyadik emeleten lakom",             ("nem tud", "nem ismer", "nincs", "sajnos"),        ()),
)

def normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.lower())
    return "".join(character for character in folded if not unicodedata.combining(character))

def available_models(base_url: str) -> list[str]:
    try:
        response = httpx.get(base_url.rstrip("/") + TAGS_PATH, timeout = TIMEOUT_SEC)
        response.raise_for_status()
    except Exception:
        return []

    return [entry.get("name", "") for entry in response.json().get("models", []) if entry.get("name")]

def print_placement(base_url: str) -> None:
    try:
        response = httpx.get(base_url.rstrip("/") + PS_PATH, timeout = TIMEOUT_SEC)
        response.raise_for_status()
        models = response.json().get("models", [])
    except Exception:
        print("\n (az /api/ps nem elerheto)")
        return

    print("\n A modellek elhelyezese a meres vegen:")

    for model in models:
        size = model.get("size", 0)
        in_vram = model.get("size_vram", 0)

        if size <= 0:
            continue

        percent = 100 * in_vram // size
        where = "100% GPU" if in_vram >= size else f"{percent} GPU / {100 - percent}% CPU"
        print(f"    {model.get('name', '?'):<24} {size // (1024 * 1024)} MB -> {where}")

def ask(client: OllamaClient, model: str, kerdes: str) -> tuple[str, float]:
    kezdet = time.monotonic()

    try:
        raw = client.chat_json(build_messages(kerdes), INTENT_JSON_SCHEMA, model = model)
    except OllamaError as error:
        return f"!! hiba: {error}", time.monotonic() - kezdet

    eltelt = time.monotonic() - kezdet
    params = raw.get("params") or []
    intent = raw.get("intent", "?")

    if intent != "chat":
        return f"!! nem chat lett, hanem {intent}", eltelt

    return (params.get("response") or "").strip(), eltelt

def main() -> int:
    settings = get_ai_settings()

    parser = argparse.ArgumentParser(description = "A chat ag targyi minosogenek merese")
    parser.add_argument("--model", default = "", help = "A vizsgalt modell. Ures: a szendekmodell")
    args = parser.parse_args()

    model = args.model or settings.llm_model

    print(f"Ollama : {settings.llm_base_url}")
    print(f"Modell : {model}")
    print(f"Elerheto: {', '.join(available_models(settings.llm_base_url)) or '(nem elerheto)'}")
    print()

    client = OllamaClient(
        base_url = settings.llm_base_url,
        model = settings.llm_model,
        keep_alive = settings.llm_keep_alive,
        temperature = settings.llm_temperature,
        num_predict = settings.llm_num_predict,
        disable_thinking = settings.llm_disable_thinking,
        timeout_sec = settings.llm_timeout_sec,
    )

    talalat = 0
    idok = []

    try:
        for kerdes, elvart, tiltott in KERDESEK:
            valasz, eltelt = ask(client, model, kerdes)
            idok.append(eltelt)

            szurt = normalize(valasz)
            jo = any(normalize(szo) in szurt for szo in elvart) and not any(
                normalize(szo) in szurt for szo in tiltott
            )
            talalat += 1 if jo else 0

            print(f"  {'OK  ' if jo else 'ROSSZ'} {eltelt:6.2f} mp  {kerdes}")
            print(f"    {valasz}")
    finally:
        client.close()

    print(f"\n  {talalat} / {len(KERDESEK)} helyes, atlag {sum(idok) / len(idok):.2f} mp, "
          f"leglassabb {max(idok):.2f} mp")
    print_placement(settings.llm_base_url)
    print(f"\n  A pontozas kulcsszavas, tehat durva: a teljes valaszokat is el kell olvasni.")
    return 0

if __name__ == "__main__":
    sys.exit(main())