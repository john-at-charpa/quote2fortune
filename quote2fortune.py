#!/usr/bin/env python3
#
# quote2fortune
#
# Copyright (c) 2026 John Wood
# https://github.com/john-at-charpa/quote2fortune
# Licensed under the BSD 3-Clause License

import argparse
import re
import requests
import shutil
import subprocess
import sys
import textwrap
import time

from bs4 import BeautifulSoup, NavigableString
from dataclasses import dataclass
from langdetect import detect, LangDetectException
from pathlib import Path
from unidecode import unidecode
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

FORTUNE_SEPARATOR = "%\n"

UNICODE_REPLACEMENTS = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "--",
    "\u00a0": " ",
}

USER_AGENT = "quote2fortune/2.0 (github.com/john-at-charpa/quote2fortune)"

VALID_LANGS = {
    "af","ar","bg","bn","ca","cs","cy","da","de","el","en","es",
    "et","fa","fi","fr","gu","he","hi","hr","hu","id","it","ja",
    "kn","ko","lt","lv","mk","ml","mr","ne","nl","no","pa","pl",
    "pt","ro","ru","sk","sl","so","sq","sv","sw","ta","te","th",
    "tl","tr","uk","ur","vi","zh-cn","zh-tw"
}

VERSION = "2.0"

# ----------------------------------------------------------------------

@dataclass
class Quote:
    text: str
    author: str
    book: str | None = None

@dataclass
class ParseResult:
    quotes: list[Quote]
    total_pages: int

@dataclass
class Options:
    transliterate: bool
    ascii_punctuation: bool
    language: str | None

# ----------------------------------------------------------------------

def fatal(msg: str, code: int = 1) -> None:
    print(f"[error] {msg}", file=sys.stderr)
    sys.exit(code)

def parse_args() -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        description="Download quotes and convert them into a fortune database.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""
Usage pattern:
  quote2fortune.py [options] -u URL

Example workflows:


  English only dataset:
    quote2fortune.py -u URL -l en

  ASCII punctuation, French only dataset, starting on page 23
    quote2fortune.py -u URL -l fr -a -r 23

  ASCII-only output, build fortune database from output:
    quote2fortune.py -u URL -t ascii -b
"""
    )

    parser.add_argument(
        "-a", "--ascii-punctuation",
        action="store_true",
        help="Replace Unicode punctuation with ASCII equivalents"
    )

    parser.add_argument(
        "-b", "--buildstr",
        action="store_true",
        help="Build the fortune .dat file after downloading"
    )

    parser.add_argument(
        "-d", "--delay",
        type=int,
        default=5,
        help="Delay between page requests (seconds)"
    )

    parser.add_argument(
        "-f", "--file",
        type=Path,
        default=Path("quotes"),
        help="Output fortune file"
    )

    parser.add_argument(
        "-l", "--language",
        choices=sorted(VALID_LANGS),
        metavar="LANGUAGE",
        help="Filter quotes by detected language"
    )

    parser.add_argument(
        "-r", "--resume",
        type=int,
        default=1,
        metavar="PAGE",
        help="Resume downloading from PAGE; output is appended"
    )

    parser.add_argument(
        "-s", "--stop",
        type=int,
        default=None,
        metavar="PAGE",
        help="Stop downloading at PAGE"
    )

    parser.add_argument(
        "-t", "--transliterate",
        action="store_true",
        help="Transliterate UTF-8 text to ASCII"
    )

    parser.add_argument(
        "-u", "--url",
        required=True,
        help="Goodreads author quotes URL"
    )

    parser.add_argument(
        "-v", "--version",
        action="version",
        version=f"quote2fortune {VERSION}",
    )

    return parser.parse_args()

# Handle the goodreads url rewrite
def make_goodreads_url(url: str, page: int) -> str:

    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    query["page"] = [str(page)]
    new_query = urlencode(query, doseq=True)

    return urlunparse(
        parsed._replace(query=new_query)
    )

# Download a page
def download_page(url: str) -> str:

    response = requests.get(
        url,
        timeout=30,
        headers={
            "User-Agent": USER_AGENT,
        },
    )

    response.raise_for_status()
    return response.text

# Find the total number of pages of quotes (goodreads)
def parse_total_pages(soup: BeautifulSoup) -> int:

    pages = set()
    for a in soup.select("a[href*='page=']"):
        match = re.search(r"page=(\d+)", a["href"])
        if match:
            pages.add(int(match.group(1)))

    current = soup.select_one("em.current")
    if current:
        try:
            pages.add(int(current.text.strip()))
        except ValueError:
            pass

    return max(pages) if pages else 1

# Guess the language used in a quote (best effort)
def guess_language(text: str) -> str | None:
    try:
        return detect(text)
    except LangDetectException:
        return None

# Text transformations (transliterate, decode unicode)
def transform(s: str, options: Options) -> str:

    # Transliterate
    if options.transliterate:
        s = unidecode(s)

    # Normalize punctuation
    if options.ascii_punctuation:
        for src, dst in UNICODE_REPLACEMENTS.items():
            s = s.replace(src, dst)

    return s

# Filter quotes based on detected language
def filter_quote(quote: Quote, options: Options) -> bool:
    if options.language:
        detected = guess_language(quote.text)
        if detected and detected != options.language:
            return False

    return True

def format_text(text: str) -> str:
    if not text:
        return ""

    if "\n" not in text:
        return "\n".join(textwrap.wrap(text, 72))

    lines = []

    for line in text.split("\n"):
        if line.strip():
            wrapped = textwrap.wrap(line, 72)
            lines.extend(wrapped)
        else:
            lines.append("")

    return "\n".join(lines)

# Format each quote
def format_quote(
    quote: Quote,
    options: Options,
) -> Quote | None:

    text = format_text(transform(quote.text, options))
    author = transform(quote.author, options)
    book = transform(quote.book, options) if quote.book else None

    return Quote(
        text=text,
        author=author,
        book=book,
    )

# Parse goodreads HTML and extract quotes for formatting
def parse_goodreads(html: str, options: Options) -> ParseResult:

    soup = BeautifulSoup(html, "html.parser")
    quotes = []

    for quote_div in soup.find_all("div", class_="quoteText"):
        parts = []

        for child in quote_div.children:
            if (
                getattr(child, "name", None) in ["span", "a"]
                and "authorOrTitle" in child.get("class", [])
            ):
                break

            if isinstance(child, NavigableString):
                text = str(child)
                if text.strip():
                    parts.append(text)

            elif getattr(child, "name", None) == "br":
                parts.append("\n")

        quote_text = "".join(parts)
        quote_text = quote_text.strip()
        quote_text = re.sub(r"\s*[\-–—―]+\s*$", "", quote_text)

        author_span = quote_div.find(
            "span",
            class_="authorOrTitle",
        )

        author = (
            author_span.get_text(strip=True).rstrip(",")
            if author_span
            else "Unknown"
        )

        book_link = quote_div.find(
            "a",
            class_="authorOrTitle",
        )

        book = (
            book_link.get_text(strip=True)
            if book_link
            else None
        )

        quotes.append(
            Quote(
                text=quote_text,
                author=author,
                book=book,
            )
        )

    total_pages = parse_total_pages(soup)

    return ParseResult(
        quotes=quotes,
        total_pages=total_pages,
    )

# Write a quote to a file in fortune format
def write_fortune(
    quotes: list[Quote],
    filename: Path,
    mode: str,
    options: Options,
) -> None:

    with filename.open(mode, encoding="utf-8") as f:

        for quote in quotes:
            if not filter_quote(quote, options):
                continue

            quote = format_quote(quote, options)
            if quote is None:
                continue
            f.write(quote.text.rstrip("\n"))
            f.write("\n")
            f.write(f"\t-- {quote.author}")

            if quote.book:
                f.write(f", {quote.book}")

            f.write("\n")
            f.write(FORTUNE_SEPARATOR)

# Run strfile on a finished fortune file
def build_strfile(filename: Path) -> None:
    print(f"Building fortune dat file: {filename}.dat")

    subprocess.run(
        ["strfile", str(filename)],
        check=True,
    )

def build_fortune(args, options):
    page = args.resume
    lastpage = args.stop
    mode = "a" if args.resume > 1 else "w"

    while True:
        url = make_goodreads_url(args.url, page)
        html = download_page(url)
        result = parse_goodreads(html, options)

        print(f"Page {page}/{result.total_pages}: {len(result.quotes)} quotes")
        write_fortune(result.quotes, args.file, mode, options)
        max_page = result.total_pages

        if lastpage is not None:
            max_page = min(max_page, lastpage)

        if page >= max_page:
            break

        page +=1
        mode="a"
        time.sleep(args.delay)

# ----------------------------------------------------------------------

def main():
    args = parse_args()

    args.language = (
        args.language.strip().lower()
        if args.language
        else None
    )

    options = Options(
        transliterate=args.transliterate,
        ascii_punctuation=args.ascii_punctuation,
        language=args.language,
    )

    if args.buildstr and shutil.which("strfile") is None:
        raise RuntimeError("stfile not found in PATH")

    try:
        build_fortune(args, options)

        if args. buildstr:
            build_strfile(args.file)

    except requests.exceptions.Timeout:
        fatal("Request timed out after 30 seconds")

    except requests.exceptions.HTTPError as e:
        fatal(f"HTTP error: {e}")

    except requests.exceptions.RequestException as e:
        fatal(f"Network error: {e}")

    except KeyboardInterrupt:
        fatal("Interrupted", code=130)

if __name__ == "__main__":
    main()
