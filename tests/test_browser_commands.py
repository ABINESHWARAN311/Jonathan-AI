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


def test_wake_word_prefix_is_ignored():
    command = parse_browser_command("Hi Jonathan awake, open youtube")
    assert command is not None
    assert command.action == "youtube_open"


def test_open_gmail_in_chrome_is_routed_to_browser():
    command = parse_browser_command("open gmail in chrome")
    assert command is not None
    assert command.action == "gmail_open"


def test_switch_account_phrase_is_routed_before_generic_gmail():
    command = parse_browser_command("open gmail and switch to my another account")
    assert command is not None
    assert command.action == "gmail_open_account_menu"


def test_open_title_in_youtube_becomes_search():
    command = parse_browser_command("open love bite trailer in youtube")
    assert command is not None
    assert command.action == "youtube_search"
    assert command.argument == "love bite trailer"



def test_search_query_with_trailing_youtube_destination():
    command = parse_browser_command("search for pari erum perumal in youtube")
    assert command is not None
    assert command.action == "youtube_search"
    assert command.argument == "pari erum perumal"
