import sys
import time

from one_ai.config import get_ai_settings
from one_ai.llm.client import OllamaClient
from one_ai.llm.history import ConversationHistory
from one_ai.llm.recognizer import IntentRecognizer
from one_ai.executor.documents import write_document_text

PROBAK = (
    ("nyisd meg a spotify-t",                "app_open",       ""),
    ("inditsd el a szamologepet",            "app_open",       ""),
    ("nyisd meg a jegyzettombot",            "app_open",       ""),
    ("keresd meg a szakdolgozat nevu fajlt", "file_search",    ""),
    ("hol van a project one nevu mappa",     "file_search",    ""),
    ("zarold le a gepet",                    "system_command", "lock"),
    ("halkitsd le",                          "system_command", "volume_down"),
    ("hangositsd fel",                       "system_command", "volume_up"),
    ("nemitsd le",                           "system_command", "volume_mute"),
    ("mennyi ketto meg ketto",               "chat",           ""),
    ("vasarolj nekem kenyeret",              "chat",           ""),

    ("hol van a project one nevu mappa",     "file_search",    ""),
    ("es a dokumentumokat is",               "file_search",    ""),
  
    ("hangositsd fel",                       "system_command", "volume_up"),
    ("meg jobban",                           "system_command", "volume_up"),

    ("inditsd el a szamologepet",            "app_open",       ""),
    ("es a jegyzettombot is",                "app_open",       ""),

    ("irj egy bevasarlolistat: tej, kenyer, tojas, liszt", "document_create", ""),
    ("keresd meg a bevasarlolista nevu dokumentumot", "file_search", ""),
    ("csinalj egy jegyzetet txt-be a letoltesekbe a holnapi meetingrol delelott tizkor", "document_create", ""),
    ("irj egy dokumentumot",                 "document_create", ""),
    ("a szomszed szuletesnapjarol, szombaton, este hatkor", "document_create", ""),

    ("irj egy emailt a tanaromnak, hogy a jovo heti konzultacion nem tudok megjelenni", "document_create", ""),
    ("irj egy rovid osszefoglalot a heti munkamrol pdf-ben", "document_create", ""),
)

def main() -> int:
    settings = get_ai_settings()

    client = OllamaClient(
        base_url = settings.llm_base_url,
        model = settings.llm_model,
        keep_alive = settings.llm_keep_alive,
        temperature = settings.llm_temperature,
        num_predict = settings.llm_num_predict,
        disable_thinking = settings.llm_disable_thinking,
        timeout_sec = settings.llm_timeout_sec,
    )
    recognizer = IntentRecognizer(client, history = ConversationHistory(
        max_turns = settings.llm_history_turns,
        ttl_sec = settings.llm_history_ttl_sec,
    ))

    print(f"Modell      : {settings.llm_model} @ {settings.llm_base_url}")
    print(f"Elozmeny    : {settings.llm_history_turns} fordulo, {settings.llm_history_ttl_sec:.0f} mp"
          + (f"   (Kikapcsolva)" if settings.llm_history_turns == 0 else ""))
    print()

    talalat = 0
    idok = []

    try:
        for szoveg, vart_intent, vart_cmd in PROBAK:
            kezdet = time.monotonic()
            eredmeny = recognizer.recognize(szoveg)
            eltelt = time.monotonic() - kezdet
            idok.append(eltelt)

            intent = eredmeny.intent.value
            cmd = eredmeny.params.cmd
            jo = intent == vart_intent and (not vart_cmd or cmd == vart_cmd)
            talalat += 1 if jo else 0

            kapott = f"{intent} / {cmd}" if cmd else intent

            if eredmeny.intent.value == "document_create":
                kapott += f" {eredmeny.params.model_dump(include= {'name', 'topic', 'format', 'folder', 'response'})}"

            vart = f"{vart_intent} / {vart_cmd}" if vart_cmd else vart_intent

            print(f"    {'OK    ' if jo else 'ROSSZ'} {eltelt:5.2f} mp {szoveg:<40} -> {kapott}"
                  + ("" if jo else f"   (vart: {vart})"))

            if intent == "document_create" and eredmeny.params.topic:
                kezdet= time.monotonic()
                kesz= write_document_text(client, eredmeny.params.topic)
                print(f"    iras {time.monotonic() - kezdet:.2f} mp, {len(kesz)} karakter:\n{kesz}\n")

    finally:
        client.close()

    print(f"\n  {talalat}/{len(PROBAK)} helyes, atlag {sum(idok) / len(idok):.2f} mp, "
          f"leglassabb {max(idok):.2f} mp")
    print("  (a 12-17. sor harom par, minden masodik a visszautalo proba; az utolso ot a dokumentumkeszites)")
    return 0

if __name__ == "__main__":
    sys.exit(main())