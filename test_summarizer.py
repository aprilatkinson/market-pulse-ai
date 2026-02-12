import pytest
from unittest.mock import Mock, patch

from schemas import MarketingBrief
from cache import Cache
from llm_providers import LLMProviders
from summarizer import basic_tags, MarketPulseBrief

class TestSchemas:
    def test_marketing_brief_validation(self):
        brief = MarketingBrief.model_validate({
            "headline": "Test headline",
            "what_happened": ["A happened"],
            "why_it_matters_for_marketers": ["It matters"],
            "audiences_impacted": ["B2C"],
            "channel_angles": ["LinkedIn post"],
            "sentiment": "neutral",
            "confidence": 80,
            "risk_flags": ["regulatory"],
            "risk_score": 25,
            "risk_domains": ["regulatory"],
            "actionability_score": 4,
            "recommended_actions": ["Update messaging"]
        })
        assert brief.actionability_score == 4

class TestTagging:
    def test_basic_tags_regulation(self):
        article = {
            "title": "EU AI Act enforcement changes",
            "description": "Compliance updates",
            "content": "",
            "url": "https://example.com",
            "source": "Test",
            "published_at": "2026-01-01",
        }
        tags = basic_tags(article)
        assert "regulation" in tags

class TestRoutingPolicy:
    def test_route_high_risk(self):
        providers = LLMProviders()
        r = providers.route(["regulation", "legal"])
        assert r["summary"] == "anthropic"
        assert r["analysis"] == "anthropic"

    def test_route_normal(self):
        providers = LLMProviders()
        r = providers.route(["product_move"])
        assert r["summary"] == "openai"
        assert r["analysis"] == "anthropic"

class TestCache:
    def test_cache_set_get(self, tmp_path, monkeypatch):
        # Use temp db for test
        db = tmp_path / "test_cache.sqlite"
        monkeypatch.setenv("CACHE_DB_PATH", str(db))
        monkeypatch.setenv("CACHE_ENABLED", "true")

        c = Cache(db_path=str(db))
        payload = {"hello": "world"}
        c.set("https://example.com", "2026-01-01", payload)
        got = c.get("https://example.com", "2026-01-01")
        assert got == payload

class TestPipeline:
    @patch.object(LLMProviders, "ask_with_fallback")
    def test_process_one_cached_or_valid(self, mock_ask, tmp_path, monkeypatch):
        # isolate cache
        db = tmp_path / "pipe_cache.sqlite"
        monkeypatch.setenv("CACHE_DB_PATH", str(db))
        monkeypatch.setenv("CACHE_ENABLED", "true")

        app = MarketPulseBrief()

        # LLM mock returns strict JSON for brief, then analysis text
        mock_ask.side_effect = [
            {"provider": "openai", "response": """{
              "headline":"Test headline",
              "what_happened":["A happened"],
              "why_it_matters_for_marketers":["It matters"],
              "audiences_impacted":["B2C"],
              "channel_angles":["LinkedIn"],
              "sentiment":"neutral",
              "confidence":80,
              "risk_flags":["regulatory"],
              "actionability_score":4,
              "recommended_actions":["Do X"]
            }"""},
            {"provider": "anthropic", "response": "Short analysis."}
        ]

        article = {
            "title": "Test Article",
            "description": "Test description",
            "content": "Test content",
            "url": "https://example.com",
            "source": "Test Source",
            "published_at": "2026-01-19"
        }

        payload1 = app.process_one(article)
        assert payload1["brief"]["headline"] == "Test headline"

        # second call should hit cache (no extra LLM calls)
        payload2 = app.process_one(article)
        assert payload2["brief"]["headline"] == "Test headline"
