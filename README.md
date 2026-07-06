## Quote2Fortune

![Python](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white)
[![License](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](https://opensource.org/license/BSD-3-Clause)

*A Goodreads quotes -> Unix fortune converter.*

`quote2fortune` downloads author quotes from Goodreads and converts them into a
standard Unix `fortune` database. Version 2 is a complete rewrite in Python,
replacing the original, incredibly buggy, Perl implementation.

## Features

- Download quotes from Goodreads author pages
- Automatically follow multi-page quote collections
- Resume or stop at arbitrary page numbers
- Optional: quote language filtering
            ASCII transliteration 
            Unicode punctuation normalization
- If `strfile` is available, automatic fortune database generation
- Configurable delay between page requests (default: 5 seconds)

## Requirements

Install the Python dependencies:

```bash
pip install -r requirements.txt
```

Required Python packages:

- requests
- beautifulsoup4
- unidecode
- langdetect

If you use `-b`, the Unix `strfile` utility must also be installed and available
in your `PATH`. If the Unix `strfile` utility is not available then an alternative python version is available here: https://github.com/HubTou/strfile/

## Usage

```text
quote2fortune.py [options] -u URL
```

Common options:

```text
  -h, --help            show this help message and exit
  -a, --ascii-punctuation
                        Replace Unicode punctuation with ASCII equivalents
  -b, --buildstr        Build the fortune .dat file after downloading
  -d, --delay DELAY     Delay between page requests (seconds)
  -f, --file FILE       Output fortune file
  -l, --language LANGUAGE
                        Filter quotes by detected language
  -r, --resume PAGE     Resume downloading from PAGE; output is appended
  -s, --stop PAGE       Stop downloading at PAGE
  -t, --transliterate   Transliterate UTF-8 text to ASCII
  -u, --url URL         Goodreads author quotes URL
  -v, --version         show program's version number and exit
```

Example author quote URLs:

```
https://www.goodreads.com/author/quotes/1654.Terry_Pratchett
https://www.goodreads.com/author/quotes/1244.Mark_Twain
```

Or simply ask Google:

```
goodreads frank herbert quotes
```

In an attempt to be a reasonable net citizen there is a configurable delay
between each page request. The default is 5 seconds.

## Quote2Fortune uses

* Python 3
* requests
* Beautiful Soup 4
* langdetect
* Unidecode
* strfile (optional)

## Sample output

```text
$ ./quote2fortune.py -f tolkien -t -b \
  -u https://www.goodreads.com/author/quotes/656983.J_R_R_Tolkien

Page 1/103: 30 quotes
Page 2/103: 30 quotes
...
Page 103/103: 18 quotes

Building fortune dat file: tolkien.dat
```

## Sample fortune

```text
$ fortune tolkien

“Elves seldom give unguarded advice, for advice is a dangerous gift,
even from the wise to the wise, and all courses may run ill.”
    -- J.R.R. Tolkien, The Fellowship of the Ring
```

## A note on transliteration

The `-t` option transliterates Unicode text to ASCII using Unidecode. This is
primarily intended for users of non-UTF-8 environments or for compatibility with
older software.

Because transliteration is an approximation, the UTF-8 output will almost always
produce the highest quality results. Quotes written in non-Latin scripts may
lose detail when transliterated.

Previous versions used GNU `iconv` to generate fortune files in alternate
encodings. That functionality has been removed to keep Quote2Fortune focused on
its primary task of downloading and formatting quotes.

If you require a specific character encoding, the recommended workflow is to
generate a UTF-8 fortune file (omit the `-b` option), convert it using `iconv`,
and then run `strfile` on the converted file.

