"""News API integration module (NewsAPI.org)."""
import requests
import time
from typing import List, Dict, Any, Optional
from config import Config

class NewsAPI:
    """Fetch news articles from NewsAPI with rate limiting."""

    def __init__(self):
        self.api_key = Config.NEWS_API_KEY
        self.base_url = "https://newsapi.org/v2"
        self.last_call_time = 0.0
        self.min_interval = 60.0 / max(Config.NEWS_API_RPM, 1)

    def _wait_if_needed(self):
        elapsed = time.time() - self.last_call_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_call_time = time.time()

    def _get(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        self._wait_if_needed()
        url = f"{self.base_url}/{endpoint}"
        params = dict(params)
        params["apiKey"] = self.api_key

        resp = requests.get(url, params=params, timeout=Config.REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        if data.get("status") != "ok":
            raise RuntimeError(f"News API error: {data.get('message')}")
        return data

    def _normalize(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out = []
        for a in articles:
            out.append({
                "title": a.get("title") or "",
                "description": a.get("description") or "",
                "content": a.get("content") or "",
                "url": a.get("url") or "",
                "source": (a.get("source") or {}).get("name", "Unknown"),
                "published_at": a.get("publishedAt") or "",
            })
        return out

    def fetch_top_headlines(self, category: str = None, country: str = None, max_articles: int = 5) -> List[Dict[str, Any]]:
        data = self._get("top-headlines", {
            "category": category or Config.DEFAULT_CATEGORY,
            "country": country or Config.DEFAULT_COUNTRY,
            "pageSize": max_articles,
        })
        articles = self._normalize(data.get("articles", []))
        print(f"✓ Fetched {len(articles)} headlines")
        return articles

    def fetch_everything(
        self,
        query: str,
        language: str = "en",
        sort_by: str = "publishedAt",
        max_articles: int = 10,
        domains: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search broader news coverage using /everything.
        domains: optional comma-separated domain list (e.g., "reuters.com,bbc.co.uk")
        """
        params = {
            "q": query,
            "language": language,
            "sortBy": sort_by,
            "pageSize": max_articles,
        }
        if domains:
            params["domains"] = domains

        data = self._get("everything", params)
        articles = self._normalize(data.get("articles", []))
        print(f"✓ Fetched {len(articles)} articles for query: {query}")
        return articles

if __name__ == "__main__":
    api = NewsAPI()
    articles = api.fetch_everything(query=Config.DEFAULT_QUERY, max_articles=3)
    for i, a in enumerate(articles, 1):
        print(f"\n{i}. {a['title']}\n   {a['source']} | {a['published_at']}\n   {a['url']}")
