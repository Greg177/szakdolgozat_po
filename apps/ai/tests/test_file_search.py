from one_ai.executor.files import default_search_roots, search_files

def build_tree(tmp_path):
    (tmp_path / "Dokumentumok").mkdir()
    (tmp_path / "Dokumentumok" / "szakdolgozat.docx").write_text("")
    (tmp_path / "Dokumentumok" / "melyebb").mkdir()
    (tmp_path / "Dokumentumok" / "melyebb" / "szakdolgozat_v2.docx").write_text("")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "szakdolgozat.js").write_text("")
    return [str(tmp_path)]

def test_finds_a_file_by_name_fragment(tmp_path):
    roots = build_tree(tmp_path)

    hits = search_files("szakdolgozat", roots)

    assert {hit.name for hit in hits} == {"szakdolgozat.docx", "szakdolgozat_v2.docx"}

def test_skipped_directories_are_not_walked(tmp_path):
    roots = build_tree(tmp_path)

    hits = search_files("szakdolgozat", roots)

    assert all("node_modules" not in str(hit.path) for hit in hits)

def test_max_results_is_respected(tmp_path):
    for index in range(10):
        (tmp_path / f"jegyzet_{index}.md").write_text("")

    hits = search_files("jegyzet", [str(tmp_path)], max_results = 3)

    assert len(hits) == 3

def test_depth_limit_stops_the_walk(tmp_path):
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents = True)
    (deep / "jegyzet.md").write_text("")

    assert search_files("jegyzet", [str(tmp_path)], max_depth = 1) == []
    assert len(search_files("jegyzet", [str(tmp_path)], max_depth = 3)) == 1

def test_directories_are_found_too(tmp_path):
    (tmp_path / "beadando").mkdir()

    hits = search_files("beadando", [str(tmp_path)])

    assert hits[0].is_dir is True

def test_timeout_returns_a_partial_result(tmp_path):
    (tmp_path / "jegyzet.md").write_text("")
    ticks = iter([0.0, 99.0, 99.0])

    hits = search_files("jegyzet", [str(tmp_path)], clock = lambda: next(ticks))

    assert hits == []

def test_empty_query_never_walks(tmp_path):
    assert search_files("   ", [str(tmp_path)]) == []

def test_missing_root_is_skipped(tmp_path):
    assert search_files("barmi", [str(tmp_path / "nincs")]) == []

def test_extra_roots_are_split_on_semicolons(tmp_path):
    first = tmp_path / "egy"
    second = tmp_path / "ketto"
    first.mkdir()
    second.mkdir()

    roots = default_search_roots(f"{first}; {second}")

    assert str(first) in roots
    assert str(second) in roots