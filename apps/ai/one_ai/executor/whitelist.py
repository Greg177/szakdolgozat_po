import ctypes
import logging
import os
import subprocess
from dataclasses import dataclass

from one_ai.llm.schema import SYSTEM_COMMAND_KEYS

logger = logging.getLogger(__name__)

VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
KEYEVENTF_KEYUP = 0x0002

CREATE_NO_WINDOW = 0x08000000

class SystemCommandError(RuntimeError):
    pass

@dataclass(frozen = True)
class SystemCommand:
    key: str
    done_text: str
    argv: tuple[str, ...] = ()
    key_code: int = 0
    destructive: bool = False
    confirm_question: str = ""

WHITELIST: dict[str, SystemCommand] = {
    "lock": SystemCommand(
        key = "lock",
        argv = ("rundll32.exe", "user32.dll,LockWorkStation"),
        done_text = "Lezárom a képernyőt.",
    ),
    "sleep": SystemCommand(
        key = "sleep",
        argv = ("rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"),
        destructive = True,
        confirm_question = "Biztos alvó módba küldjem a gépet?",
        done_text = "Alvó módba küldöm a gépet.",
    ),
    "shutdown": SystemCommand(
        key = "shutdown",
        argv = ("shutdown.exe", "/s", "/t", "0"),
        destructive = True,
        confirm_question = "Biztos leállítsam a gépet?",
        done_text = "Leállítom a gépet.",
    ),
    "restart": SystemCommand(
        key = "restart",
        argv = ("shutdown.exe", "/r", "/t", "0"),
        destructive = True,
        confirm_question = "Biztos újraindítsam a gépet?",
        done_text = "Újraindítom a gépet.",
    ),
    "volume_up": SystemCommand(
        key = "volume_up",
        key_code = VK_VOLUME_UP,
        done_text = "Hangosítok.",
    ),
    "volume_down": SystemCommand(
        key = "volume_down",
        key_code = VK_VOLUME_DOWN,
        done_text = "Halkítok.",
    ),
    "volume_mute": SystemCommand(
        key = "volume_mute",
        key_code = VK_VOLUME_MUTE,
        done_text = "Némítom a hangot.",
    ),
}

DESTRUCTIVE_KEYS = frozenset(key for key, command in WHITELIST.items() if command.destructive)

def lookup(command_key: str) -> SystemCommand | None:
    return WHITELIST.get(command_key.strip().lower())

def is_supported_platform() -> bool:
    return os.name == "nt"

def run_command(command: SystemCommand) -> None:
    if not is_supported_platform():
        raise SystemCommandError(
            f"A(z) '{command.key}' parancs csak Windowson tamogatott (os.name = {os.name})."
        )

    if command.key_code:
        _press_media_key(command.key_code)
        logger.info("Media billentyu kuldve: %s (0x%02X)", command.key, command.key_code)
        return

    try:
        subprocess.run(
            command.argv,
            shell = False,
            check = True,
            creationflags = CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise SystemCommandError(
            f"A(z) '{command.key}' parancs futtatasa sikertelen: {error}"
        ) from error

    logger.info("Rendszerparancs vegrehajtva: %s -> %s", command.key, " ".join(command.argv))

def _press_media_key(key_code: int) -> None:
    user32 = ctypes.windll.user32
    user32.keybd_event(key_code, 0, 0, 0)
    user32.keybd_event(key_code, 0, KEYEVENTF_KEYUP, 0)