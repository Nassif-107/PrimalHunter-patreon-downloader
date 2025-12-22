# NovelBin Scraper - Novel to EPUB Converter

A Python-based web scraper that downloads novel chapters from novelbin.com and converts them to EPUB format for offline reading.

## Features

- Bypasses Cloudflare protection using cloudscraper
- Automatically discovers all chapters in a novel
- Downloads all chapter content with progress tracking
- Generates a properly formatted EPUB file
- Handles errors with retry logic and exponential backoff
- Respectful scraping with configurable delays

## Installation

### Prerequisites

- Python 3.7 or higher
- pip (Python package manager)

### Setup

1. Install the required dependencies:

```bash
pip install -r requirements.txt
```

Or install individually:

```bash
pip install requests beautifulsoup4 ebooklib lxml cloudscraper tqdm
```

## Usage

### Basic Usage

To scrape a novel and create an EPUB, simply provide the URL to the first chapter:

```bash
python novelbin_scraper.py "https://novelbin.com/b/a-wall-street-geniuss-final-investment-playbook/chapter-1"
```

This will:
1. Discover all chapters in the novel
2. Download each chapter's content
3. Create an EPUB file with the novel's title (e.g., `A_Wall_Street_Geniuss_Final_Investment_Playbook.epub`)

### Advanced Options

**Custom output filename:**

```bash
python novelbin_scraper.py "https://novelbin.com/b/NOVEL-NAME/chapter-1" -o "MyNovel.epub"
```

**Custom delay between requests** (default is 1.0 seconds):

```bash
python novelbin_scraper.py "https://novelbin.com/b/NOVEL-NAME/chapter-1" -d 2.0
```

**Full options:**

```bash
python novelbin_scraper.py --help
```

Output:
```
usage: novelbin_scraper.py [-h] [-o OUTPUT] [-d DELAY] url

Scrape novels from novelbin.com and convert to EPUB

positional arguments:
  url                   URL of the first chapter or novel page

optional arguments:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        Output EPUB filename (default: auto-generated from novel title)
  -d DELAY, --delay DELAY
                        Delay between requests in seconds (default: 1.0)
```

## How It Works

1. **Chapter Discovery**: The scraper first tries to find a chapter list on the novel's main page. If not found, it follows "next chapter" links sequentially.

2. **Content Extraction**: For each chapter, it extracts:
   - Chapter title
   - Chapter content (preserving HTML formatting)
   - Removes ads, scripts, and other unwanted elements

3. **EPUB Generation**: Creates a properly formatted EPUB file with:
   - Table of contents
   - Proper metadata (title, author)
   - Clean CSS styling for comfortable reading
   - All chapters in order

4. **Error Handling**: Implements retry logic with exponential backoff for failed requests, and continues scraping even if some chapters fail.

## Example

For the novel "A Wall Street Genius's Final Investment Playbook":

```bash
python novelbin_scraper.py "https://novelbin.com/b/a-wall-street-geniuss-final-investment-playbook/chapter-1"
```

Expected output:
```
Starting scrape of: https://novelbin.com/b/a-wall-street-geniuss-final-investment-playbook/chapter-1

Discovering all chapters...
Found 150 chapters from chapter list

Novel: A Wall Street Genius's Final Investment Playbook
Author: John Doe
Total chapters: 150

Scraping chapters...
Progress: 100%|████████████████████| 150/150 [02:30<00:00,  1.00s/it]

Successfully scraped 150 out of 150 chapters

Creating EPUB: A_Wall_Street_Geniuss_Final_Investment_Playbook.epub
Adding chapters: 100%|████████████████| 150/150 [00:01<00:00, 120.45it/s]
EPUB created successfully: A_Wall_Street_Geniuss_Final_Investment_Playbook.epub

✓ Success! EPUB created: A_Wall_Street_Geniuss_Final_Investment_Playbook.epub
```

## Notes

- The scraper is designed to be respectful of the server. Default delay is 1 second between requests.
- Cloudflare protection is automatically handled by the cloudscraper library.
- If scraping fails, check your internet connection and try increasing the delay with `-d 2.0` or higher.
- The generated EPUB can be read on any e-reader device or app that supports the EPUB format (Calibre, Apple Books, Google Play Books, etc.).

## Troubleshooting

**503 Error or Cloudflare challenges:**
- The cloudscraper library should handle this automatically
- If issues persist, try increasing the delay: `-d 2.0`

**Missing chapters:**
- The script will warn you if any chapters fail to download
- You can check the output to see which chapters were skipped

**Connection timeouts:**
- Try increasing the delay between requests
- Check your internet connection

## Legal Notice

This tool is for personal use only. Please respect copyright laws and the terms of service of novelbin.com. Only download content you have the right to access.
