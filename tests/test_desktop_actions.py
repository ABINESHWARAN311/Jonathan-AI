import pytest

from jonathan.tools.desktop_actions import DesktopActionError, DesktopActions


@pytest.mark.asyncio
async def test_open_youtube_uses_default_browser():
    opened = []
    actions = DesktopActions(url_opener=opened.append)

    result = await actions.execute("open youtube")

    assert result.success is True
    assert result.target == "https://www.youtube.com/"
    assert opened == ["https://www.youtube.com/"]


@pytest.mark.asyncio
async def test_open_plain_domain_normalizes_to_https():
    opened = []
    actions = DesktopActions(url_opener=opened.append)

    result = await actions.execute("open example.com/path")

    assert result.target == "https://example.com/path"
    assert opened == ["https://example.com/path"]


@pytest.mark.asyncio
async def test_open_rejects_non_http_protocols():
    actions = DesktopActions(url_opener=lambda _: None)

    with pytest.raises(DesktopActionError, match="valid http and https"):
        await actions.execute("open javascript://alert(1)")


@pytest.mark.asyncio
async def test_open_rejects_embedded_credentials():
    actions = DesktopActions(url_opener=lambda _: None)

    with pytest.raises(DesktopActionError, match="embedded credentials"):
        await actions.execute("open https://user:pass@example.com")


@pytest.mark.asyncio
async def test_open_rejects_unknown_application():
    actions = DesktopActions()

    with pytest.raises(DesktopActionError, match="don't have permission"):
        await actions.execute("open powershell")


@pytest.mark.asyncio
async def test_open_allowlisted_app_launches_resolved_executable(monkeypatch):
    launched = []
    monkeypatch.setattr("jonathan.tools.desktop_actions.shutil.which", lambda _: "C:/Windows/notepad.exe")
    actions = DesktopActions(app_launcher=launched.append)

    result = await actions.execute("open notepad")

    assert result.success is True
    assert launched == ["C:/Windows/notepad.exe"]
