"""Market Pulse Brief: multi-provider marketing intelligence summarizer."""
import asyncio
import json
from datetime import datetime
from typing import List, Dict, Any

from news_api import NewsAPI
from signals import SignalPacket
from llm_providers import LLMProviders
from cache import Cache
from config import Config
from schemas import ProcessedArticle, MarketingBrief


def parse_json_or_raise(text: str) -> dict:
    text = (text or "").strip()
    if not text:
        raise ValueError("Empty response (expected JSON).")
    return json.loads(text)


def llm_json(llm, prompt: str, *, primary: str, schema_name: str) -> dict:
    """
    Call LLM and return parsed JSON.
    If response is not valid JSON, re-ask OpenAI once with a strict fixer prompt.
    """
    result = llm.ask_with_fallback(prompt, primary=primary)
    text = (result.get("response") or "").strip()

    try:
        return parse_json_or_raise(text)
    except Exception:
        fixer = f"""
Return STRICT JSON ONLY for {schema_name}. No prose. No markdown. No backticks.
If fields are missing, infer them from context.

BROKEN OUTPUT:
{text}
""".strip()
        fixed = llm.ask_with_fallback(fixer, primary="openai")
        return parse_json_or_raise((fixed.get("response") or "").strip())


def basic_tags(article: Dict[str, Any]) -> List[str]:
    """Cheap deterministic tagging before LLM routing."""
    text = f"{article.get('title','')} {article.get('description','')} {article.get('content','')}".lower()
    tags = set()

    if any(k in text for k in ["eu ai act", "gdpr", "ftc", "regulation", "compliance", "lawsuit", "antitrust"]):
        tags.add("regulation")
        tags.add("legal")
    if any(k in text for k in ["misinformation", "deepfake", "hoax", "fake news"]):
        tags.add("misinfo")
    if any(k in text for k in ["boycott", "backlash", "controversy", "hate", "harassment"]):
        tags.add("brand_safety")
    if any(k in text for k in ["launch", "rollout", "product update", "pricing", "subscription"]):
        tags.add("product_move")
    if any(k in text for k in ["google", "amazon", "meta", "openai", "anthropic", "microsoft", "apple"]):
        tags.add("platforms")

    return sorted(tags)


def marketing_brief_prompt(article: Dict[str, Any]) -> str:
    article_text = f"""Title: {article['title']}
Source: {article['source']}
Published: {article['published_at']}
Description: {article['description']}
Content (excerpt): {article['content'][:700]}
URL: {article['url']}
"""
    return f"""
You are an AI Marketing Intelligence analyst. Create a concise executive brief for marketers.

Return STRICT JSON ONLY (no markdown, no extra text).
The JSON must match this schema:

{{
  "headline": string,
  "what_happened": [string, ...],
  "why_it_matters_for_marketers": [string, ...],
  "audiences_impacted": [string, ...],
  "channel_angles": [string, ...],
  "sentiment": "positive"|"negative"|"neutral"|"mixed",
  "confidence": integer 0-100,
  "risk_flags": [string, ...],
  "risk_score": integer 0-100,
  "risk_domains": [string, ...],
  "actionability_score": integer 1-5,
  "recommended_actions": [string, ...]
}}

Guidelines:
- Be specific and practical. Avoid vague advice.
- Risk flags should include items like: "regulatory", "brand safety", "misleading claims", "market volatility", "platform policy".
- Recommended actions should be concrete next steps a marketing team can do this week.
- Keep bullets short.
- risk_score: 0 = no meaningful risk, 100 = severe brand/legal/market risk.
- risk_domains: choose from ["regulatory", "brand_safety", "misleading_claims", "platform_dependency", "market_volatility", "privacy_security"].

ARTICLE:
{article_text}
""".strip()


def analysis_prompt_from_brief(brief_json: str) -> str:
    return f"""
You are a senior communications + brand strategist.

Given this marketing brief JSON, add:
- Any missing risk considerations
- A clearer emotional tone explanation
- A quick angle: "What would you tell a VP Marketing in 30 seconds?"

Return 2-4 short paragraphs. Be crisp.

BRIEF JSON:
{brief_json}
""".strip()

def executive_recommendation_prompt(brief_json: str) -> str:
    return f"""
You are a senior AI marketing strategist advising a CMO.

Based on this marketing brief JSON, write a short executive recommendation.

Rules:
- 3–5 sentences only
- Focus on decision priority, not explanation
- Assume limited executive attention
- Answer implicitly: "What should we do this week?"

Return plain text only.

BRIEF JSON:
{brief_json}
""".strip()


def signal_extraction_prompt(article: Dict[str, Any]) -> str:
    article_text = f"""Title: {article['title']}
Source: {article['source']}
Published: {article['published_at']}
Description: {article['description']}
Content (excerpt): {article['content'][:700]}
URL: {article['url']}
"""
    return f"""
You are extracting objective, decision-relevant signals from news for a marketing intelligence system.

Return STRICT JSON ONLY, matching this schema:

{{
  "signals": [
    {{
      "signal_type": "platform_change"|"product_launch"|"regulation_policy"|"pricing_monetization"|"security_privacy"|"earnings_financial"|"partnership_mna"|"creator_media_trend"|"other",
      "summary_facts": [string, ...],
      "impacted_markets": [string, ...],
      "urgency": integer 1-5,
      "confidence": integer 0-100
    }}
  ]
}}

Rules:
- Only include factual signals supported by the article text.
- No marketing advice in this step.
- Keep summary_facts short bullets.

ARTICLE:
{article_text}
""".strip()


class MarketPulseBrief:
    def __init__(self):
        self.news_api = NewsAPI()
        self.llm = LLMProviders()
        self.cache = Cache()

    def process_one(self, article: Dict[str, Any]) -> Dict[str, Any]:
        # Cache check
        cached = self.cache.get(article["url"], article["published_at"])
        if cached:
            print(f"↩︎ Cache hit: {article['title'][:60]}")
            return cached

        tags = basic_tags(article)
        routing = self.llm.route(tags)

        print(f"\nProcessing: {article['title'][:70]}")
        print(f"Tags: {tags or ['(none)']} | Routing: {routing}")

        # Step 0: Extract objective signals (before marketing interpretation)
        sig_prompt = signal_extraction_prompt(article)
        sig_obj = llm_json(self.llm, sig_prompt, primary=routing["analysis"], schema_name="SignalPacket")
        signals = SignalPacket.model_validate(sig_obj).model_dump()

        # Step 1: brief generation (summary step)
        brief_prompt = marketing_brief_prompt(article)
        brief_obj = llm_json(self.llm, brief_prompt, primary=routing["summary"], schema_name="MarketingBrief")
        brief = MarketingBrief.model_validate(brief_obj)

        # Step 2: nuanced analysis (sentiment/strategy step)
        analysis_p = analysis_prompt_from_brief(brief.model_dump_json())
        analysis_result = self.llm.ask_with_fallback(analysis_p, primary=routing["analysis"])
        exec_prompt = executive_recommendation_prompt(brief.model_dump_json())
        exec_result = self.llm.ask_with_fallback(exec_prompt, primary="openai")
        executive_recommendation = exec_result["response"]
        analysis_provider = analysis_result["provider"]
        analysis_text = analysis_result["response"]  # kept for future extension

        payload = ProcessedArticle.model_validate({
            "title": article["title"],
            "source": article["source"],
            "url": article["url"],
            "published_at": article["published_at"],
            "provider_summary": routing["summary"],
            "provider_analysis": analysis_provider,
            "tags": tags,
            "signals": signals,
            "brief": brief.model_dump(),
            "executive_recommendation": executive_recommendation,
        }).model_dump()

        # Store in cache
        self.cache.set(article["url"], article["published_at"], payload)
        return payload
    def executive_recommendation_prompt(brief_json: str) -> str:
        return f"""
    You are a senior AI marketing strategist advising a CMO.

    Based on this marketing brief JSON, write a short executive recommendation.

    Rules:
    - 3–5 sentences only
    - Focus on decision priority, not explanation
    - Assume limited executive attention
    - Answer implicitly: "What should we do this week?"

    Return plain text only.

    BRIEF JSON:
    {brief_json}
    """.strip()

    def process_many(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        results = []
        for a in articles:
            try:
                results.append(self.process_one(a))
            except Exception as e:
                print(f"✗ Failed article: {a.get('title','(no title)')[:60]} -> {e}")
        # Sort by actionability descending
        results.sort(key=lambda r: r["brief"]["actionability_score"], reverse=True)
        return results

    async def process_many_async(self, articles: List[Dict[str, Any]], max_concurrent: int = None) -> List[Dict[str, Any]]:
        max_concurrent = max_concurrent or Config.MAX_CONCURRENT
        sem = asyncio.Semaphore(max_concurrent)

        async def run_one(a):
            async with sem:
                return await asyncio.to_thread(self.process_one, a)

        tasks = [run_one(a) for a in articles]
        out = await asyncio.gather(*tasks, return_exceptions=True)
        results = [r for r in out if not isinstance(r, Exception)]
        results.sort(key=lambda r: r["brief"]["actionability_score"], reverse=True)
        return results

    def export(self, results: List[Dict[str, Any]]) -> Dict[str, str]:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = f"{Config.OUTPUT_DIR}/market_pulse_{ts}.json"
        md_path = f"{Config.OUTPUT_DIR}/market_pulse_{ts}.md"

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        # Markdown executive briefing
        lines = []
        lines.append("# Market Pulse — AI Signal & Marketing Decision Engine\n")
        lines.append(f"_Generated: {datetime.now().isoformat(timespec='seconds')}_\n")
        lines.append(f"Articles processed: **{len(results)}**\n")

        # Executive summary (portfolio-grade addition)
        high_actionability = [r for r in results if r["brief"]["actionability_score"] >= 4]
        all_tags = []
        for r in results:
            all_tags.extend(r.get("tags", []))
        top_tags = sorted(set(all_tags))

        lines.append("\n## Executive Summary\n")
        lines.append(f"- High actionability items: **{len(high_actionability)}**\n")
        if top_tags:
            lines.append(f"- Main themes detected: **{', '.join(top_tags)}**\n")

        for i, r in enumerate(results, 1):
            b = r["brief"]
            lines.append(f"\n---\n## {i}) {b['headline']}\n")
            lines.append(f"- **Source:** {r['source']}  \n- **Published:** {r['published_at']}  \n- **Link:** {r['url']}\n")
            lines.append(f"- **Tags:** {', '.join(r.get('tags', [])) or '(none)'}\n")
            lines.append(f"- **Actionability:** {b['actionability_score']}/5  \n- **Sentiment:** {b['sentiment']} (confidence {b['confidence']}%)\n")

            # Risk display (PrismGrid-style)
            if b.get("risk_score") is not None:
                lines.append(f"\n**Risk score:** {b['risk_score']}/100\n")
            if b.get("risk_domains"):
                lines.append(f"**Risk domains:** {', '.join(b['risk_domains'])}\n")
            if b.get("risk_flags"):
                lines.append(f"**Risk flags:** {', '.join(b['risk_flags'])}\n")

            # Signals (objective layer)
            sigs = (r.get("signals") or {}).get("signals", [])
            if sigs:
                lines.append("\n### Signals detected (objective)\n")
                for s in sigs:
                    lines.append(
                        f"- **{s.get('signal_type','other')}** "
                        f"(urgency {s.get('urgency','?')}/5, conf {s.get('confidence','?')}%)\n"
                    )
                    for fact in s.get("summary_facts", [])[:4]:
                        lines.append(f"  - {fact}\n")

            lines.append("\n### What happened\n")
            for x in b["what_happened"]:
                lines.append(f"- {x}\n")

            lines.append("\n### Why it matters for marketers\n")

            for x in b["why_it_matters_for_marketers"]:
                lines.append(f"- {x}\n")
            if r.get("executive_recommendation"):
                lines.append("\n### Executive Recommendation (AI Analyst View)\n")
                lines.append(f"{r['executive_recommendation']}\n")

            lines.append("\n### Recommended actions (this week)\n")
            for x in b["recommended_actions"]:
                lines.append(f"- {x}\n")

            if b.get("channel_angles"):
                lines.append("\n### Channel angles\n")
                for x in b["channel_angles"]:
                    lines.append(f"- {x}\n")

        # Cost summary
        c = self.llm.cost_tracker.get_summary()
        lines.append("\n---\n## Cost Summary\n")
        lines.append(f"- Total requests: **{c['total_requests']}**\n")
        lines.append(f"- Total cost (est.): **${c['total_cost']:.4f}**\n")
        lines.append(
            f"- Tokens: **{(c['total_input_tokens'] + c['total_output_tokens']):,}** "
            f"(in {c['total_input_tokens']:,} / out {c['total_output_tokens']:,})\n"
        )
        lines.append(f"- Avg cost/request: **${c['average_cost']:.6f}**\n")

        with open(md_path, "w", encoding="utf-8") as f:
            f.write("".join(lines))

        return {"json": json_path, "md": md_path}


if __name__ == "__main__":
    app = MarketPulseBrief()
    articles = app.news_api.fetch_everything(query=Config.DEFAULT_QUERY, max_articles=5)
    results = app.process_many(articles)
    paths = app.export(results)
    print(f"\n✓ Exported:\n- {paths['json']}\n- {paths['md']}")

