import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from one_ai.executor.app_index import AppIndex, launch
from one_ai.executor.documents import DocumentRequest, make_request, save_document, target_folder
from one_ai.executor.files import FileHit, search_files
from one_ai.executor.whitelist import SystemCommand, SystemCommandError, lookup, run_command
from one_ai.llm.client import OllamaError
from one_ai.llm.schema import IntentName, IntentParams, IntentResult
from one_ai.text import normalize

logger = logging.getLogger(__name__)

APP_INDEX_WAIT_SEC = 10.0
SPOKEN_HIT_LIMIT = 3
CONFIRM_TIMEOUT_SEC = 30.0

CONFIRM_WORDS = frozenset({"igen", "megerositem", "megerosites", "csinald", "hajtsd", "rendben", "persze", "jo"})
CANCEL_WORDS = frozenset({"nem", "megse", "megsem", "hagyd", "allj", "semmi", "felejtsd"})

TEXT_APP_MISSING_NAME = "Nem értettem, melyik programot indítsam."
TEXT_APP_NOT_FOUND = "Nem találom a(z) {name} nevű alkalmazást."
TEXT_APP_LAUNCHED = "Rendben, indítom: {name}."
TEXT_APP_FAILED = "A(z) {name} indítása nem sikerült."
TEXT_SEARCH_MISSING_QUERY = "Nem értettem, mit keressek."
TEXT_SEARCH_EMPTY = "Nem találtam ilyen fájlt: {query}."
TEXT_SEARCH_ONE = "Egy találat: {names}."
TEXT_SEARCH_MANY = "{count} találat, például: {names}."
TEXT_SYSTEM_NOT_ALLOWED = "Ezt a rendszerparancsot nem hajthatom végre: {command}."
TEXT_SYSTEM_FAILED = "A parancs végrehajtása nem sikerült."
TEXT_CONFIRM_CANCELLED = "Rendben, mégsem hajtom végre."
TEXT_DOCUMENT_MISSING_TOPIC = "Nem értettem, mire akar utalni, miről szóljon a kért fájl."
TEXT_DOCUMENT_CONFIRM = "Létrehozzam a(z) {file_name} nevű fájlt {place}?"
TEXT_DOCUMENT_DONE = "A kért fájl {file_name} elkészült, {place} találja meg."
TEXT_DOCUMENTUM_FAILED = "A kért fájlt nem sikerült létrehozni."
TEXT_CHAT_EMPTY = "Erre most nem tudok válaszolni."
TEXT_UNKNOWN = "Ezt nem értettem."

SearchFunction = Callable[..., list[FileHit]]
LaunchFunction = Callable[[str], None]
RunCommandFunction = Callable[[SystemCommand], None]
WriteTextFunction = Callable[[str], str]

@dataclass(frozen = True)
class ExecutionResult:
    text: str
    ok: bool
    intent: IntentName

class TaskExecutor:
    def __init__(
            self,
            app_index: AppIndex,
            search_roots: list[str],
            max_results: int = 10,
            search_timeout_sec: float = 5.0,
            max_depth: int = 6,
            confirm_timeout_sec: float = CONFIRM_TIMEOUT_SEC,
            search: SearchFunction = search_files,
            launch_app: LaunchFunction = launch,
            run_system_command: RunCommandFunction = run_command,
            write_text: WriteTextFunction | None = None,
            document_folder: Callable[[str], Path] = target_folder,
            clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._app_index = app_index
        self._search_roots = search_roots
        self._max_results = max_results
        self._search_timeout_sec = search_timeout_sec
        self._max_depth = max_depth
        self._confirm_timeout_sec = confirm_timeout_sec
        self._search = search
        self._launch = launch_app
        self._run_system_command = run_system_command
        self._write_text = write_text
        self._document_folder = document_folder
        self._clock = clock

        self._pending: SystemCommand | DocumentRequest | None = None
        self._pending_at = 0.0

    @property
    def pending_command(self) -> str | None:
        return self._pending.key if self._pending is not None else None

    def consume_confirmation(self, text: str) -> ExecutionResult | None:
        if self._pending is None:
            return None

        if self._clock() - self._pending_at > self._confirm_timeout_sec:
            logger.info("A megerosites ideje lejart: '%s'", self._pending.key)
            self._pending = None
            return None

        tokens = set(normalize(text).split())

        if tokens & CANCEL_WORDS:
            logger.info("A felhasznalo elvetette a parancsot: '%s'", self._pending.key)
            self._pending = None
            return self._result(TEXT_CONFIRM_CANCELLED, False, IntentName.SYSTEM_COMMAND)

        if tokens & CONFIRM_WORDS:
            command = self._pending
            self._pending = None
            logger.info("A parancs megerositve: '%s'", command.key)

            if isinstance(command, DocumentRequest):
                return self._save_documentum(command)

            return self._run(command)

        return None

    def execute(self, result: IntentResult) -> ExecutionResult:
        if self._pending is not None:
            logger.info(
                "Uj parancs erkezett -> a fuggoben levo megerosites elvetve: '%s'", self._pending.key
            )
            self._pending = None

        match result.intent:
            case IntentName.APP_OPEN:
                return self._open_app(result.params.name)
            case IntentName.FILE_SEARCH:
                return self._search_files(result.params.query)
            case IntentName.SYSTEM_COMMAND:
                return self._system_command(result.params.cmd)
            case IntentName.CHAT:
                return self._chat(result.params.response)
            case IntentName.DOCUMENT_CREATE:
                return self._create_documentum(result.params)
            case _:
                return ExecutionResult(text = TEXT_UNKNOWN, ok = False, intent = IntentName.UNKNOWN)

    def _open_app(self, name: str) -> ExecutionResult:
        cleaned = name.strip()

        if not cleaned:
            return self._result(TEXT_APP_MISSING_NAME, False, IntentName.APP_OPEN)

        if not self._app_index.wait_until_ready(APP_INDEX_WAIT_SEC):
            logger.warning("Az alkalmazas-index meg nem allt ossze -> a kerest igy is megprobaljuk.")

        path = self._app_index.resolve(cleaned)

        if path is None:
            logger.info("Nincs talalat az app-indexben: '%s'", cleaned)
            return self._result(TEXT_APP_NOT_FOUND.format(name = cleaned), False, IntentName.APP_OPEN)

        try:
            self._launch(path)
        except OSError:
            logger.exception("Az alkalmazas inditasa hibara futott: %s", path)
            return self._result(TEXT_APP_FAILED.format(name = cleaned), False, IntentName.APP_OPEN)

        logger.info("Alkalmazas inditva: '%s' -> %s", cleaned, path)
        return self._result(
            TEXT_APP_LAUNCHED.format(name = Path(path).stem), True, IntentName.APP_OPEN
        )

    def _search_files(self, query: str) -> ExecutionResult:
        cleaned = query.strip()

        if not cleaned:
            return self._result(TEXT_SEARCH_MISSING_QUERY, False, IntentName.FILE_SEARCH)

        hits = self._search(
            cleaned,
            self._search_roots,
            max_results = self._max_results,
            timeout_sec = self._search_timeout_sec,
            max_depth = self._max_depth,
        )

        if not hits:
            return self._result(
                TEXT_SEARCH_EMPTY.format(query = cleaned), False, IntentName.FILE_SEARCH
            )

        names = ", ".join(hit.name for hit in hits[:SPOKEN_HIT_LIMIT])

        if len(hits) == 1:
            text = TEXT_SEARCH_ONE.format(names = names)
        else:
            text = TEXT_SEARCH_MANY.format(count = len(hits), names = names)

        logger.info("Fajlkereses: '%s' -> %d talalat", cleaned, len(hits))
        return self._result(text, True, IntentName.FILE_SEARCH)

    def _system_command(self, command_key: str) -> ExecutionResult:
        command = lookup(command_key)

        if command is None:
            logger.warning("A kert rendszerparancs nincs a feherlistan: '%s'", command_key)
            return self._result(
                TEXT_SYSTEM_NOT_ALLOWED.format(command = command_key), False, IntentName.SYSTEM_COMMAND
            )

        if command.destructive:
            self._pending = command
            self._pending_at = self._clock()
            logger.info("Destruktiv parancs megerositesre var: '%s'", command.key)
            return self._result(command.confirm_question, False, IntentName.SYSTEM_COMMAND)

        return self._run(command)

    def _run(self, command: SystemCommand) -> ExecutionResult:
        try:
            self._run_system_command(command)
        except SystemCommandError:
            logger.exception("A rendszerparancs vegrehajtas hibara futott: '%s'", command.key)
            return self._result(TEXT_SYSTEM_FAILED, False, IntentName.SYSTEM_COMMAND)
        
        return self._result(command.done_text, True, IntentName.SYSTEM_COMMAND)

    def _create_documentum(self, params: IntentParams) -> ExecutionResult:
        if not params.topic.strip():
            question= params.response.strip() or TEXT_DOCUMENT_MISSING_TOPIC
            return self._result(question, False, IntentName.DOCUMENT_CREATE)

        request= make_request(params.name, params.format, params.folder, params.topic)
        self._pending= request
        self._pending_at = self._clock()

        logger.info("Dokumentum megerositesre var: '%s' (%s)", request.file_name, request.folder)

        return self._result(
            TEXT_DOCUMENT_CONFIRM.format(file_name= request.file_name, place= request.place),
            False,
            IntentName.DOCUMENT_CREATE,
        )

    def _save_documentum(self, request: DocumentRequest) -> ExecutionResult:
        if self._write_text is None:
            logger.error("Nincs bekotve a dokumentum iro --> a dokumentum igy nem fog elkoszeulni.")
            return self._result(TEXT_DOCUMENTUM_FAILED, False, IntentName.DOCUMENT_CREATE)

        try:
            text= self._write_text(request.topic)
            path= save_document(self._document_folder(request.folder), request, text)
        except (OllamaError, OSError, ImportError):
            logger.exception("A dokumentum elkeszitese hibara futott: '%s'", request.file_name)
            return self._result(TEXT_DOCUMENTUM_FAILED, False, IntentName.DOCUMENT_CREATE)

        logger.info("Dokumentum elmentve: %s", path)

        try:
            self._launch(str(path))
        except OSError:
            logger.exception("A dokumentum megnyitasa nem sikerült: %s", path)

        return self._result(
            TEXT_DOCUMENT_DONE.format(file_name= path.name, place= request.place),
            True,
            IntentName.DOCUMENT_CREATE,
        )

    def _chat(self, response: str) -> ExecutionResult:
        cleaned = response.strip()

        if not cleaned:
            return self._result(TEXT_CHAT_EMPTY, False, IntentName.CHAT)

        return self._result(cleaned, True, IntentName.CHAT)

    @staticmethod
    def _result(text: str, ok: bool, intent: IntentName) -> ExecutionResult:
        return ExecutionResult(text = text, ok = ok, intent = intent)