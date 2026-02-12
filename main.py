"""CLI entry point for Market Pulse Brief."""
import sys
import asyncio
from config import Config
from summarizer import MarketPulseBrief

def main():
    print("=" * 80)
    print("MARKET PULSE BRIEF — Multi-Provider Marketing Intelligence")
    print("=" * 80)

    mode = input("\nMode: (1) headlines  (2) search query  [default 2]: ").strip() or "2"
    use_async = (input("Use async concurrency? (y/n) [default y]: ").strip().lower() or "y") == "y"

    try:
        n = int(input("How many articles (1-10) [default 5]: ").strip() or "5")
        n = max(1, min(10, n))
    except Exception:
        n = 5

    app = MarketPulseBrief()

    if mode == "1":
        category = input(f"Category [default {Config.DEFAULT_CATEGORY}]: ").strip() or Config.DEFAULT_CATEGORY
        country = input(f"Country [default {Config.DEFAULT_COUNTRY}]: ").strip() or Config.DEFAULT_COUNTRY
        articles = app.news_api.fetch_top_headlines(category=category, country=country, max_articles=n)
    else:
        query = input(f"Query [default: {Config.DEFAULT_QUERY}]: ").strip() or Config.DEFAULT_QUERY
        articles = app.news_api.fetch_everything(query=query, max_articles=n)

    if not articles:
        print("No articles fetched — check your NewsAPI key or query.")
        return

    print(f"\nProcessing {len(articles)} articles...")
    if use_async:
        results = asyncio.run(app.process_many_async(articles, max_concurrent=Config.MAX_CONCURRENT))
    else:
        results = app.process_many(articles)

    paths = app.export(results)
    print("\n✓ Done.")
    print(f"- JSON: {paths['json']}")
    print(f"- MD:   {paths['md']}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(0)
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)
