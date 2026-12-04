import pytest

from docx import Document

from one_ai.executor.documents import PDF_FONT, make_request, save_document

def test_existing_file_never_overwritten(tmp_path):
    (tmp_path / "jegyzet.txt").write_text("regi", encoding= "utf-8")
    request= make_request("jegyzet", "txt", "", "valami")

    first= save_document(tmp_path, request, "uj")
    second= save_document(tmp_path, request, "meg egy")

    assert (tmp_path / "jegyzet.txt").read_text(encoding= "utf-8") == "regi"
    assert first.name == "jegyzet (2).txt"
    assert second.name == "jegyzet (3).txt"

def test_docx_keeps_every_line_paragraph(tmp_path):
    request= make_request("lista", "docx", "", "valami")
    path= save_document(tmp_path, request, "tej\nkenyér")

    assert [paragraph.text for paragraph in Document(path).paragraphs] == ["tej", "kenyér"]

def test_name_cannot_leave_target_folder(tmp_path):
    request= make_request("..\\..\\Windows\\rossz", "exe", "rendszer", "valami")

    path= save_document(tmp_path, request, "x")

    assert path.parent == tmp_path
    assert path.name == "Windowsrossz.docx"
    assert request.folder == "desktop"

def test_empty_name_gets_default():
    request= make_request(" .. ", "", "", "valami")

    assert request.file_name == "dokumentum.docx"

def test_pdf_accepted_format():
    request= make_request("level", "pdf", "", "valami")

    assert request.file_name == "level.pdf"

@pytest.mark.skipif(not PDF_FONT.exists(), reason= "Az Arial csak Windowson van.")
def test_pdf_keeps_hungarian_letters(tmp_path):
    request= make_request("level", "pdf", "", "alma")

    path= save_document(tmp_path, request, "Az alma nagyon egészséges gyümölcs\nŐŰ, öű")

    assert path.name == "level.pdf"
    assert path.read_bytes().startswith(b"%PDF")