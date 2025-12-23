#!/usr/bin/env python3
"""
Direct scraper for Wall Street Genius novel - bypasses main page
"""

import sys
from novelbin_scraper import NovelBinScraper

# We know this novel has 293 chapters from the metadata
# Manually generate the chapter URLs
class DirectNovelBinScraper(NovelBinScraper):
    def get_all_chapter_links(self, first_chapter_url):
        """Generate all 293 chapter links directly"""
        print("Generating all 293 chapter links...")

        novel_slug = "a-wall-street-geniuss-final-investment-playbook"
        chapter_links = []

        for i in range(1, 294):  # Chapters 1-293
            chapter_url = f"{self.base_url}/b/{novel_slug}/chapter-{i}"
            chapter_links.append(chapter_url)

        print(f"Generated {len(chapter_links)} chapter URLs")
        return chapter_links

if __name__ == '__main__':
    try:
        print("Starting Wall Street Genius novel scrape (293 chapters)...")
        print("This will take approximately 7-8 minutes with 1.5s delay...\n")

        scraper = DirectNovelBinScraper(
            "https://novelbin.com/b/a-wall-street-geniuss-final-investment-playbook/chapter-1",
            delay=1.5
        )

        output_file = scraper.scrape_novel("A_Wall_Street_Geniuss_Final_Investment_Playbook.epub")

        if output_file:
            print(f"\n✓ Success! EPUB created: {output_file}")
            sys.exit(0)
        else:
            print("\n✗ Failed to create EPUB")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nScraping interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
