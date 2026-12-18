from jonathan.core.browser_commands import parse_browser_command


def test_youtube_search_command():
    command = parse_browser_command("search doomsday final trailer")
    assert command is not None
    assert command.action == "youtube_search"
    assert command.argument == "doomsday final trailer"


def test_play_first_video_command():
    command = parse_browser_command("play the first video")
    assert command is not None
    assert command.action == "youtube_play_first"


def test_gmail_account_request_opens_account_menu():
    command = parse_browser_command("open my gmail and switch to my 2nd account")
    assert command is not None
    assert command.action == "gmail_open_account_menu"


def test_unrelated_request_is_not_a_browser_command():
    assert parse_browser_command("what is the weather") is None

def test_youtube_search_for_command_removes_filler_word():
    command = parse_browser_command("search for doomsday")
    assert command is not None
    assert command.action == "youtube_search"
    assert command.argument == "doomsday"


def test_explicit_youtube_search_command():
    command = parse_browser_command("search youtube for final trailer")
    assert command is not None
    assert command.action == "youtube_search"
    assert command.argument == "final trailer"
