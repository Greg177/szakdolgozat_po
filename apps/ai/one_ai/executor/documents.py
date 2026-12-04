import re
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_desktop_dir, user_documents_dir, user_downloads_dir

from one_ai.llm.client import OllamaError

TARGET_FOLDERS: dict[str, tuple[Callable[[], str], str]] = {
    "desktop": (user_desktop_dir, "az Asztalon"),
    "documents": (user_documents_dir, "a Dokumentumok mappában"),
    "downloads": (user_downloads_dir, "a Letöltések mappában"),
}

DEFAULT_FOLDER = "desktop"
DEFAULT_FORMAT = "docx"
DEFAULT_NAME = "dokumentum"
NAME_MAX_LENGTH = 60
PDF_FONT = Path(os.environ.get("WINDIR", r"C:\WINDOWS")) / "Fonts" / "arial.ttf"
WRITER_NUM_PREDICT = 1024

INVALID_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

WRITER_PROMPT = """You write the content of a document for the user of a Hungarian \
desktop assistant. Write in HUNGARIAN, as plain text: no markdown, no headings with #, \
no emoji. Use only the details the user gave; never invent names, dates or numbers. \
Put the whole document into the "text" field, with a new line between paragraphs or \
list items."""

TEXT_JSON_SCHEMA: dict = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
    "additionalProperties": False,
}

@dataclass(frozen = True)
class DocumentRequest:
    name: str
    format: str
    folder: str
    topic: str
    key: str = "document_create"

    @property
    def file_name(self) -> str:
        return f"{self.name}.{self.format}"

    @property
    def place(self) -> str:
        return TARGET_FOLDERS[self.folder][1]

def make_request(name: str, format: str, folder: str, topic: str) -> DocumentRequest:
    cleaned = INVALID_NAME_CHARS.sub("", name).strip(" .")[:NAME_MAX_LENGTH].strip(" .")

    return DocumentRequest(
        name= cleaned or DEFAULT_NAME,
        format= format if format in ("docx", "txt", "pdf") else DEFAULT_FORMAT,
        folder= folder if folder in TARGET_FOLDERS else DEFAULT_FOLDER,
        topic= topic.strip(),
    )

def target_folder(folder: str) -> Path:
    return Path(TARGET_FOLDERS[folder][0]())

def free_path(folder: Path, name: str, format: str) -> Path:
    path = folder / f"{name}.{format}"
    number = 2

    while path.exists():
        path= folder / f"{name} ({number}).{format}"
        number += 1

    return path

def save_document(folder: Path, request: DocumentRequest, text: str) -> Path:
    path = free_path(folder, request.name, request.format)

    if request.format == "docx":
        from docx import Document

        document= Document()
        for line in text.splitlines():
            document.add_paragraph(line)
        document.save(path)
    elif request.format == "pdf":
        from fpdf import FPDF

        pdf= FPDF()
        pdf.add_page()
        pdf.add_font("arial", fname= PDF_FONT)
        pdf.set_font("arial", size= 12)
        pdf.multi_cell(0, 8, text)
        pdf.output(str(path))
    else:
        with open(path, "x", encoding= "utf-8") as file:
            file.write(text)

    return path

def write_document_text(client, topic: str) -> str:
    messages = [
        {"role": "system", "content": WRITER_PROMPT},
        {"role": "user", "content": topic},
    ]

    text= client.chat_json(messages, TEXT_JSON_SCHEMA, num_predict= WRITER_NUM_PREDICT).get("text", "")

    if not text.strip():
        raise OllamaError("A modell ures dokumentumot irt.")

    return text.strip()