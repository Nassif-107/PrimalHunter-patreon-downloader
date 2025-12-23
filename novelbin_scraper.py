#!/usr/bin/env python3

import re
import os
import sys
import json
import time
import argparse
import cloudscraper
from bs4 import BeautifulSoup
from ebooklib import epub
from urllib.parse import urljoin
from tqdm import tqdm


BASE_URL = "https://novelbin.com"
PROGRESS_FILE = "scrape_progress.json"


class NovelBinScraper:
    def __init__(self, start_url, delay=2.0):
        self.start_url = start_url
        self.delay = delay
        self.scraper = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows"}
        )
        self.scraper.headers.update({
            "User-Agent": "Mozilla/5.0",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": BASE_URL,
        })

    # ---------------- NETWORK ----------------

    def get_soup(self, url, max_retries=3):
        """Fetch a page with retry logic and exponential backoff"""
        for attempt in range(max_retries):
            try:
                r = self.scraper.get(url, timeout=30)
                r.raise_for_status()
                return BeautifulSoup(r.text, "lxml")
            except Exception as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                    print(f"\nRetry {attempt + 1}/{max_retries} for {url}")
                    print(f"Error: {str(e)[:100]}")
                    print(f"Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                else:
                    print(f"\nFailed to fetch {url} after {max_retries} attempts: {str(e)[:100]}")
                    return None
        return None

    # ---------------- DISCOVERY ----------------

    def extract_slug(self):
        m = re.search(r"/b/([^/]+)/", self.start_url)
        if not m:
            raise ValueError("Invalid NovelBin URL")
        return m.group(1)

    def get_all_chapters(self):
        """Discover all chapter URLs by paginating through the novel's chapter list"""
        slug = self.extract_slug()
        chapters = []
        page = 1

        print("Discovering chapters...")

        while True:
            url = f"{BASE_URL}/b/{slug}?page={page}"
            soup = self.get_soup(url)

            if not soup:
                print(f"Failed to fetch page {page}, stopping discovery")
                break

            links = soup.select('a[href*="chapter-"]')
            if not links:
                break

            for a in links:
                href = a.get("href")
                if href:
                    chapters.append(urljoin(BASE_URL, href))

            print(f"Found {len(chapters)} chapters so far (page {page})...", end='\r')
            page += 1

            # Small delay between pagination requests
            time.sleep(0.5)

        def chapter_num(u):
            m = re.search(r"chapter-(\d+)", u)
            return int(m.group(1)) if m else 0

        unique_chapters = sorted(set(chapters), key=chapter_num)
        print(f"\nDiscovered {len(unique_chapters)} total chapters")
        return unique_chapters

    # ---------------- METADATA ----------------

    def extract_info(self, soup):
        """Extract novel title and author from the page"""
        title_el = soup.find("h3", class_="title")
        title = title_el.get_text(strip=True) if title_el else "Unknown Novel"

        author_el = soup.find("a", href=re.compile("/authors/"))
        author = author_el.get_text(strip=True) if author_el else "Unknown Author"

        return title, author

    # ---------------- CONTENT ----------------

    def scrape_chapter(self, url):
        """Scrape a single chapter's content"""
        soup = self.get_soup(url)

        if not soup:
            return None

        title_el = soup.find("h2") or soup.find("h1")
        title = title_el.get_text(strip=True) if title_el else "Untitled Chapter"

        content = (
            soup.find("div", id="chr-content")
            or soup.find("div", class_="chr-c")
        )

        if not content:
            print(f"\nWarning: No content found for {url}")
            return None

        # Remove unwanted tags
        for tag in content.find_all([
            "script", "style", "iframe", "ins", "a", "img"
        ]):
            tag.decompose()

        # Extract clean text and convert to paragraphs
        text = content.get_text("\n")
        paragraphs = [
            f"<p>{line.strip()}</p>"
            for line in text.split("\n")
            if line.strip()
        ]

        return {
            "title": title,
            "body": "\n".join(paragraphs),
            "url": url
        }

    # ---------------- RESUME ----------------

    def load_progress(self):
        """Load progress from JSON file to resume interrupted scraping"""
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def save_progress(self, data):
        """Save progress to JSON file after each chapter"""
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # ---------------- EPUB ----------------

    def build_epub(self, chapters, title, author, output):
        """Create EPUB file from scraped chapters"""
        print(f"\nBuilding EPUB: {output}")

        book = epub.EpubBook()

        safe_id = re.sub(r"\W+", "_", title.lower())
        book.set_identifier("novelbin_" + safe_id)
        book.set_title(title)
        book.set_language("en")
        book.add_author(author)

        css = epub.EpubItem(
            uid="style",
            file_name="style.css",
            media_type="text/css",
            content="""
            body {
                font-family: serif;
                margin: 5%;
                line-height: 1.6;
            }
            h2 {
                text-align: center;
                margin-top: 2em;
            }
            p {
                text-indent: 1.5em;
                margin: 0.5em 0;
            }
            """
        )
        book.add_item(css)

        epub_chapters = []

        for i, ch in enumerate(tqdm(chapters, desc="Adding chapters to EPUB"), 1):
            c = epub.EpubHtml(
                title=ch["title"],
                file_name=f"chap_{i:04d}.xhtml",
                lang="en"
            )
            c.content = f"<h2>{ch['title']}</h2>{ch['body']}"
            c.add_item(css)
            book.add_item(c)
            epub_chapters.append(c)

        book.toc = (epub.Section(title), tuple(epub_chapters))
        book.spine = ["nav"] + epub_chapters

        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())

        epub.write_epub(output, book)

    # ---------------- MAIN ----------------

    def run(self, output):
        """Main scraping workflow with progress tracking"""
        print(f"Starting scrape of: {self.start_url}\n")

        # Discover all chapters
        chapter_links = self.get_all_chapters()
        if not chapter_links:
            raise RuntimeError("No chapters found")

        # Load any existing progress
        progress = self.load_progress()

        # Get novel metadata from first chapter
        first_soup = self.get_soup(chapter_links[0])
        if not first_soup:
            raise RuntimeError("Could not fetch first chapter")

        novel_title, author = self.extract_info(first_soup)

        print(f"\nNovel: {novel_title}")
        print(f"Author: {author}")
        print(f"Total chapters: {len(chapter_links)}\n")

        # Resume from saved progress if available
        scraped = progress.get("chapters", {})
        already_scraped = len([url for url in chapter_links if url in scraped])

        if already_scraped > 0:
            print(f"Resuming: {already_scraped} chapters already scraped\n")

        chapters = []

        # Scrape each chapter with progress bar
        for i, url in enumerate(tqdm(chapter_links, desc="Scraping chapters")):
            # Skip if already scraped
            if url in scraped:
                chapters.append(scraped[url])
                continue

            # Scrape the chapter
            data = self.scrape_chapter(url)
            if data:
                scraped[url] = data
                chapters.append(data)

                # Save progress after each successful scrape
                self.save_progress({
                    "title": novel_title,
                    "author": author,
                    "chapters": scraped
                })
            else:
                print(f"\nWarning: Failed to scrape {url}")

            # Respectful delay between requests (skip for last chapter)
            if i < len(chapter_links) - 1:
                time.sleep(self.delay)

        print(f"\nSuccessfully scraped {len(chapters)} out of {len(chapter_links)} chapters")

        # Build the EPUB
        self.build_epub(chapters, novel_title, author, output)

        print(f"\n✓ EPUB created successfully: {output}")
        print(f"\nYou can now delete '{PROGRESS_FILE}' if you want to start fresh next time.")


# ---------------- CLI ----------------

def main():
    parser = argparse.ArgumentParser(
        description="Scrape novels from novelbin.com and convert to EPUB"
    )
    parser.add_argument("url", help="First chapter URL")
    parser.add_argument("-o", "--output", default="novel.epub", help="Output EPUB filename")
    parser.add_argument("-d", "--delay", type=float, default=2.0,
                       help="Delay between requests in seconds (default: 2.0)")
    args = parser.parse_args()

    try:
        scraper = NovelBinScraper(args.url, delay=args.delay)
        scraper.run(args.output)
        return 0
    except KeyboardInterrupt:
        print("\n\nScraping interrupted by user")
        print(f"Progress saved to '{PROGRESS_FILE}' - you can resume by running the same command again")
        return 1
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
