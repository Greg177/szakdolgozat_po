from one_ai.executor.app_index import AppIndex

def build_index(tmp_path, shortcuts = (), executables = ()):
    shortcut_dir = tmp_path / "startmenu"
    executable_dir = tmp_path / "programs"
    shortcut_dir.mkdir()
    executable_dir.mkdir()

    for name in shortcuts:
        (shortcut_dir / f"{name}.lnk").write_text("")
    for name in executables:
        (executable_dir / f"{name}.exe").write_text("")

    index = AppIndex(
        shortcut_dirs = (str(shortcut_dir),),
        executable_dirs = (str(executable_dir),),
    )
    index.build()
    return index

def test_exact_name_resolves(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Spotify"])

    assert index.resolve("spotify").endswith("Spotify.lnk")

def test_accents_and_case_do_not_matter(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Számológép"])

    assert index.resolve("SZAMOLOGEP") is not None

def test_english_alias_finds_the_hungarian_entry(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Jegyzettömb"])

    assert index.resolve("notepad").endswith("Jegyzettömb.lnk")

def test_hungarian_alias_finds_the_english_entry(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Notepad"])

    assert index.resolve("jegyzettomb").endswith("Notepad.lnk")

def test_browser_alias_prefers_an_installed_browser(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Firefox"])

    assert index.resolve("browser").endswith("Firefox.lnk")

def test_prefix_match_when_there_is_no_exact_hit(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Visual Studio Code"])

    assert index.resolve("visual studio").endswith("Visual Studio Code.lnk")

def test_shortest_match_wins(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Steam", "Steam Uninstaller Helper"])

    assert index.resolve("steam").endswith("Steam.lnk")

def test_uninstallers_are_excluded(tmp_path):
    index = build_index(tmp_path, executables = ["Uninstall Spotify"])

    assert index.resolve("uninstall spotify") is None

def test_too_short_names_are_excluded(tmp_path):
    index = build_index(tmp_path, executables = ["ab"])

    assert index.resolve("ab") is None

def test_windows_terminal_stub_gets_a_human_name(tmp_path):
    index = build_index(tmp_path, executables = ["wt"])

    assert index.resolve("terminal").endswith("wt.exe")

def test_shortcut_wins_over_executable(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Spotify"], executables = ["Spotify"])

    assert index.resolve("spotify").endswith(".lnk")

def test_unknown_name_returns_none(tmp_path):
    index = build_index(tmp_path, shortcuts = ["Spotify"])

    assert index.resolve("nincs ilyen program") is None

def test_missing_directories_do_to_fail(tmp_path):
    index = AppIndex(
        shortcut_dirs = (str(tmp_path / "nincs"),),
        executable_dirs = (str(tmp_path / "ez sincs"),),
    )
    index.build()

    assert len(index) == 0
    assert index.is_ready is True