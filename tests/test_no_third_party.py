"""The promise, checked mechanically.

Three things this repository claims are not documentation: no explorer API, no
hosted RPC provider, no request to anywhere but a configured endpoint. These
tests read the code and fail if any of that stops being true.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "explorerlab"
WEB = ROOT / "web" / "src"

FORBIDDEN = (
    "infura",
    "alchemy",
    "quicknode",
    "quiknode",
    "moralis",
    "chainstack",
    "publicnode",
    "llamarpc",
    "etherscan",
    "bscscan",
    "polygonscan",
    "solscan",
    "solana.fm",
    "blockchair",
    "mempool.space",
    "blockstream.info",
    "blockscout",
    "helius",
    "coingecko",
    "coinmarketcap",
    "googleapis",
    "gstatic",
    "cdn.jsdelivr",
    "unpkg.com",
    "cloudflare",
)


def python_files() -> list[Path]:
    return sorted(PACKAGE.rglob("*.py"))


def web_files() -> list[Path]:
    return sorted(path for path in WEB.rglob("*") if path.suffix in {".ts", ".tsx", ".css", ".html"})


def test_no_hosted_provider_or_explorer_is_named_in_the_package() -> None:
    offenders = []
    for path in python_files():
        text = path.read_text(encoding="utf-8").lower()
        for name in FORBIDDEN:
            if name in text:
                offenders.append(f"{path.name}: {name}")
    assert offenders == []


def test_no_hosted_provider_or_explorer_appears_in_a_url_in_the_front_end() -> None:
    """Naming an explorer in prose ("not Etherscan") is the point; calling one is not."""
    offenders = []
    for path in web_files():
        text = path.read_text(encoding="utf-8").lower()
        for name in FORBIDDEN:
            if re.search(r"https?://[^\s\"'`)]*" + re.escape(name), text):
                offenders.append(f"{path.name}: {name}")
    assert offenders == []


def test_the_front_end_fetches_nothing_but_its_own_origin() -> None:
    """Every URL the browser can build is a path on the page's own origin."""
    offenders = []
    for path in web_files():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith(("//", "*", "/*")):
                continue
            if re.search(r"https?://", stripped):
                offenders.append(f"{path.name}:{number}: {stripped}")
    assert offenders == []


def test_the_front_end_never_talks_to_a_chain_directly() -> None:
    """RPC goes through this process, so the policy applies to every call."""
    fetches = []
    for path in web_files():
        text = path.read_text(encoding="utf-8")
        fetches.extend(re.findall(r"fetch\((.*?)\)", text))
    assert fetches, "expected the front end to fetch its own API"
    for call in fetches:
        assert "api" in call or "path" in call or "url" in call, call


def test_the_http_server_is_chainlabs_so_there_is_one_hardened_one() -> None:
    server = (PACKAGE / "server.py").read_text(encoding="utf-8")
    assert "from chainlab.api.server import" in server
    assert "BaseHTTPRequestHandler" not in server
