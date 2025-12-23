#!/usr/bin/env python3
"""
NovelBin.com Scraper - Downloads novel chapters and converts to EPUB
"""

import re
import time
import cloudscraper
from bs4 import BeautifulSoup
from ebooklib import epub
from tqdm import tqdm
import sys
import argparse
from urllib.parse import urljoin, urlparse


class NovelBinScraper:
    """Scraper for novelbin.com that handles Cloudflare protection"""

    def __init__(self, novel_url, delay=1.0):
        """
        Initialize the scraper

        Args:
            novel_url: URL to the first chapter or novel page
            delay: Delay between requests in seconds (default: 1.0)
        """
        self.novel_url = novel_url
        self.delay = delay
        self.scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'windows',
                'mobile': False
            }
        )
        # Add realistic headers
        self.scraper.headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0',
        })
        self.base_url = "https://novelbin.com"

    def get_page(self, url, max_retries=3):
        """
        Fetch a page with retry logic

        Args:
            url: URL to fetch
            max_retries: Maximum number of retry attempts

        Returns:
            BeautifulSoup object or None if failed
        """
        for attempt in range(max_retries):
            try:
                response = self.scraper.get(url, timeout=30)
                response.raise_for_status()
                return BeautifulSoup(response.text, 'lxml')
            except Exception as e:
                print(f"Attempt {attempt + 1}/{max_retries} failed for {url}: {str(e)}")
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # Exponential backoff
                    print(f"Waiting {wait_time} seconds before retry...")
                    time.sleep(wait_time)
                else:
                    print(f"Failed to fetch {url} after {max_retries} attempts")
                    return None
        return None

    def extract_novel_info(self, soup):
        """
        Extract novel title and author from the page

        Args:
            soup: BeautifulSoup object of the page

        Returns:
            Tuple of (title, author)
        """
        title = "Unknown Novel"
        author = "Unknown Author"

        # Try to find the novel title
        title_elem = soup.find('h3', class_='title')
        if not title_elem:
            title_elem = soup.find('h1')
        if title_elem:
            title = title_elem.get_text(strip=True)

        # Try to find the author
        author_elem = soup.find('a', href=re.compile(r'/authors/'))
        if author_elem:
            author = author_elem.get_text(strip=True)

        return title, author

    def get_all_chapter_links(self, first_chapter_url):
        """
        Discover all chapter links from the novel

        Args:
            first_chapter_url: URL of the first chapter

        Returns:
            List of chapter URLs
        """
        print("Discovering all chapters...")

        # Extract the novel slug from the URL
        # URL format: https://novelbin.com/b/NOVEL-SLUG/chapter-X
        match = re.search(r'/b/([^/]+)/', first_chapter_url)
        if not match:
            print("Could not extract novel slug from URL")
            return None

        novel_slug = match.group(1)

        # Try to access the novel's main page to get chapter list
        novel_page_url = f"{self.base_url}/b/{novel_slug}"
        print(f"Fetching novel page: {novel_page_url}")

        soup = self.get_page(novel_page_url)
        if not soup:
            print("Failed to fetch novel page, will try sequential chapter discovery")
            return self.discover_chapters_sequentially(first_chapter_url)

        # First, try to find the last chapter number from metadata
        last_chapter_meta = soup.find('meta', property='og:novel:lastest_chapter_url')
        if not last_chapter_meta:
            last_chapter_meta = soup.find('meta', property='og:novel:lastest_chapter_name')

        last_chapter_num = None
        if last_chapter_meta:
            content = last_chapter_meta.get('content', '')
            # Extract chapter number from URL or name (e.g., "chapter-293" or "Chapter 293")
            match = re.search(r'chapter[- ](\d+)', content, re.IGNORECASE)
            if match:
                last_chapter_num = int(match.group(1))
                print(f"Detected last chapter: {last_chapter_num}")

        # If we found the last chapter number, generate all chapter URLs
        if last_chapter_num:
            print(f"Generating URLs for chapters 1 to {last_chapter_num}...")
            chapter_links = []
            for i in range(1, last_chapter_num + 1):
                chapter_url = f"{self.base_url}/b/{novel_slug}/chapter-{i}"
                chapter_links.append(chapter_url)
            print(f"Generated {len(chapter_links)} chapter URLs")
            return chapter_links

        # Fallback: Look for chapter list in the page
        chapter_links = []

        # Try to find the chapter list container
        chapter_list = soup.find('div', id='list-chapter')
        if not chapter_list:
            chapter_list = soup.find('ul', class_='list-chapter')

        if chapter_list:
            links = chapter_list.find_all('a', href=re.compile(r'/chapter-\d+'))
            for link in links:
                href = link.get('href')
                if href:
                    full_url = urljoin(self.base_url, href)
                    chapter_links.append(full_url)

            print(f"Found {len(chapter_links)} chapters from chapter list")
            return chapter_links

        # If no chapter list found, try sequential discovery
        print("No chapter list found, trying sequential discovery...")
        return self.discover_chapters_sequentially(first_chapter_url)

    def discover_chapters_sequentially(self, first_chapter_url):
        """
        Discover chapters by following 'next' links

        Args:
            first_chapter_url: URL of the first chapter

        Returns:
            List of chapter URLs
        """
        chapters = []
        current_url = first_chapter_url

        print("Discovering chapters by following 'next' links...")

        while current_url:
            chapters.append(current_url)

            soup = self.get_page(current_url)
            if not soup:
                break

            # Find the 'next' link
            next_link = None

            # Try different selectors for next button
            next_btn = soup.find('a', id='next_chap')
            if not next_btn:
                next_btn = soup.find('a', class_='next')
            if not next_btn:
                next_btn = soup.find('a', string=re.compile(r'Next Chapter', re.I))

            if next_btn and next_btn.get('href'):
                href = next_btn.get('href')
                if href != '#' and 'javascript:' not in href:
                    next_link = urljoin(self.base_url, href)

            if not next_link or next_link in chapters:
                break

            current_url = next_link
            print(f"Discovered {len(chapters)} chapters...", end='\r')
            time.sleep(self.delay)

        print(f"\nFound {len(chapters)} chapters total")
        return chapters

    def scrape_chapter(self, chapter_url):
        """
        Scrape a single chapter

        Args:
            chapter_url: URL of the chapter

        Returns:
            Dictionary with 'title' and 'content' or None if failed
        """
        soup = self.get_page(chapter_url)
        if not soup:
            return None

        # Extract chapter title
        title = "Untitled Chapter"
        title_elem = soup.find('h2')
        if not title_elem:
            title_elem = soup.find('h1')
        if title_elem:
            title = title_elem.get_text(strip=True)

        # Extract chapter content
        content_div = soup.find('div', id='chr-content')
        if not content_div:
            content_div = soup.find('div', class_='chr-c')
        if not content_div:
            content_div = soup.find('div', class_='chapter-content')

        if not content_div:
            print(f"Warning: Could not find content for {chapter_url}")
            return None

        # Clean up the content
        # Remove script tags, ads, etc.
        for tag in content_div.find_all(['script', 'style', 'iframe', 'ins']):
            tag.decompose()

        # Get the content as HTML (preserving paragraphs)
        content = str(content_div)

        return {
            'title': title,
            'content': content,
            'url': chapter_url
        }

    def create_epub(self, chapters, novel_title, author, output_filename):
        """
        Create an EPUB file from scraped chapters

        Args:
            chapters: List of chapter dictionaries
            novel_title: Title of the novel
            author: Author name
            output_filename: Output EPUB filename
        """
        print(f"\nCreating EPUB: {output_filename}")

        book = epub.EpubBook()

        # Set metadata
        book.set_identifier(f'novelbin_{novel_title.replace(" ", "_")}')
        book.set_title(novel_title)
        book.set_language('en')
        book.add_author(author)

        # Create chapters
        epub_chapters = []

        for i, chapter in enumerate(tqdm(chapters, desc="Adding chapters")):
            # Create chapter
            c = epub.EpubHtml(
                title=chapter['title'],
                file_name=f'chap_{i+1:04d}.xhtml',
                lang='en'
            )
            c.content = f'<h2>{chapter["title"]}</h2>\n{chapter["content"]}'

            book.add_item(c)
            epub_chapters.append(c)

        # Define Table of Contents
        book.toc = epub_chapters

        # Add default NCX and Nav files
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())

        # Define CSS style
        style = '''
        @namespace epub "http://www.idpf.org/2007/ops";
        body {
            font-family: Georgia, serif;
            margin: 5%;
        }
        h2 {
            text-align: center;
            margin-top: 2em;
            margin-bottom: 1em;
        }
        p {
            text-indent: 1.5em;
            margin-top: 0.5em;
            margin-bottom: 0.5em;
            line-height: 1.6;
        }
        '''

        nav_css = epub.EpubItem(
            uid="style_nav",
            file_name="style/nav.css",
            media_type="text/css",
            content=style
        )
        book.add_item(nav_css)

        # Create spine
        book.spine = ['nav'] + epub_chapters

        # Write EPUB file
        epub.write_epub(output_filename, book, {})
        print(f"EPUB created successfully: {output_filename}")

    def scrape_novel(self, output_filename=None):
        """
        Main method to scrape the entire novel and create EPUB

        Args:
            output_filename: Optional custom output filename

        Returns:
            Path to the created EPUB file
        """
        print(f"Starting scrape of: {self.novel_url}\n")

        # Get all chapter links
        chapter_links = self.get_all_chapter_links(self.novel_url)

        if not chapter_links:
            print("Error: Could not discover any chapters")
            return None

        # Get novel info from first chapter
        first_soup = self.get_page(chapter_links[0])
        if not first_soup:
            print("Error: Could not fetch first chapter")
            return None

        novel_title, author = self.extract_novel_info(first_soup)
        print(f"\nNovel: {novel_title}")
        print(f"Author: {author}")
        print(f"Total chapters: {len(chapter_links)}\n")

        # Scrape all chapters
        chapters = []
        print("Scraping chapters...")

        for i, chapter_url in enumerate(tqdm(chapter_links, desc="Progress")):
            chapter_data = self.scrape_chapter(chapter_url)
            if chapter_data:
                chapters.append(chapter_data)
            else:
                print(f"\nWarning: Failed to scrape chapter {i+1}: {chapter_url}")

            # Respectful delay between requests
            if i < len(chapter_links) - 1:
                time.sleep(self.delay)

        if not chapters:
            print("Error: No chapters were successfully scraped")
            return None

        print(f"\nSuccessfully scraped {len(chapters)} out of {len(chapter_links)} chapters")

        # Generate output filename if not provided
        if not output_filename:
            safe_title = re.sub(r'[^\w\s-]', '', novel_title).strip().replace(' ', '_')
            output_filename = f"{safe_title}.epub"

        # Create EPUB
        self.create_epub(chapters, novel_title, author, output_filename)

        return output_filename


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description='Scrape novels from novelbin.com and convert to EPUB'
    )
    parser.add_argument(
        'url',
        help='URL of the first chapter or novel page'
    )
    parser.add_argument(
        '-o', '--output',
        help='Output EPUB filename (default: auto-generated from novel title)',
        default=None
    )
    parser.add_argument(
        '-d', '--delay',
        help='Delay between requests in seconds (default: 1.0)',
        type=float,
        default=1.0
    )

    args = parser.parse_args()

    try:
        scraper = NovelBinScraper(args.url, delay=args.delay)
        output_file = scraper.scrape_novel(args.output)

        if output_file:
            print(f"\n✓ Success! EPUB created: {output_file}")
            return 0
        else:
            print("\n✗ Failed to create EPUB")
            return 1
    except KeyboardInterrupt:
        print("\n\nScraping interrupted by user")
        return 1
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
