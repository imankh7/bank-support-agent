import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

SITE = "https://www.canada.ca"
FCAC = "/en/financial-consumer-agency/services"
TFSA = "/en/revenue-agency/services/tax/individuals/topics/tax-free-savings-account/what.html"
START = [
    f"{FCAC}.html",
    f"{FCAC}/banking.html",
    f"{FCAC}/mortgages.html",
    f"{FCAC}/loans.html",
    f"{FCAC}/complaints.html",
    f"{FCAC}/credit-fraud.html",
    f"{FCAC}/debit-fraud.html",
    "/en/services/finance.html",
    "/en/services/finance/manage.html",
    "/en/services/finance/debt.html",
    TFSA,
]
OUT = Path("data/guides")
MIN_WORDS = 80
TEXT_TAGS = ["h2", "h3", "h4", "p", "li", "tr", "dt", "dd", "summary"]
STOP_AT = {"related links", "page details", "from:"}

client = httpx.Client(
    headers={"User-Agent": "bank-agent-learning-project/0.1"},
    timeout=30,
    follow_redirects=True,
    transport=httpx.HTTPTransport(retries=2),
)


def fetch(path: str) -> tuple[str, BeautifulSoup | None]:
    time.sleep(0.3)
    try:
        response = client.get(SITE + path)
        response.raise_for_status()
    except httpx.HTTPError as error:
        print(f"Skipped {path}: {error}")
        return path, None
    page = BeautifulSoup(response.text, "html.parser")
    return path, page.find("main") or page


def find_links(path: str, main: BeautifulSoup) -> set[str]:
    links = set()
    for tag in main.find_all("a", href=True):
        link = urljoin(SITE + path, tag["href"]).split("#")[0].split("?")[0]
        link = link.removeprefix(SITE)
        if (
            link.startswith(f"{FCAC}/")
            and link.endswith(".html")
            and not link.startswith(f"{FCAC}/industry")
        ):
            links.add(link)
    return links


def extract_text(main: BeautifulSoup) -> str:
    for tag in main.find_all(["script", "style", "nav", "form", "footer"]):
        tag.decompose()
    blocks = []
    in_page_menu = False
    for tag in main.find_all(TEXT_TAGS):
        if tag.find_parent(["li", "tr", "dd", "summary"]):
            continue
        text = re.sub(r"\s+", " ", tag.get_text(" ")).strip()
        if not text:
            continue
        if text.lower() in STOP_AT:
            break
        if text.lower() == "on this page":
            in_page_menu = True
            continue
        if in_page_menu and tag.name == "li":
            continue
        in_page_menu = False
        if tag.name.startswith("h"):
            text = f"## {text}"
        elif tag.name == "li":
            text = f"- {text}"
        blocks.append(text)
    return "\n\n".join(blocks)


def save(path: str, main: BeautifulSoup) -> bool:
    heading = main.find("h1")
    title = heading.get_text(" ", strip=True) if heading else path
    text = extract_text(main)
    if len(text.split()) < MIN_WORDS:
        return False
    if path.startswith(FCAC):
        name = (
            path.removeprefix(FCAC).removesuffix(".html").strip("/").replace("/", "--")
        )
    else:
        name = "cra-tfsa"
    (OUT / f"{name}.md").write_text(
        f"{title}\n{SITE}{path}\n\n{text}\n", encoding="utf-8"
    )
    return True


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    seen = set(START)
    to_visit = list(START)
    saved = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        while to_visit:
            found = set()
            for path, page in pool.map(fetch, to_visit):
                if page is None:
                    continue
                found |= find_links(path, page)
                if path.startswith(f"{FCAC}/") or path == TFSA:
                    saved += save(path, page)
            to_visit = sorted(found - seen)
            seen |= found
            print(f"Saved {saved} pages, {len(to_visit)} more to visit")


if __name__ == "__main__":
    main()
