"""LLM provider integration with routing, retry, fallback, and cost tracking."""
import time
import random
import tiktoken
from openai import OpenAI
from anthropic import Anthropic
from config import Config

# Pricing (per million tokens) — used for estimation/tracking
PRICING = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "claude-3-5-sonnet-20241022": {"input": 3.00, "output": 15.00},
}

def is_non_retryable_provider_error(provider: str, err: Exception) -> bool:
    msg = str(err).lower()

    # Anthropic: insufficient credits / billing -> non-retryable
    if provider == "anthropic" and ("credit balance is too low" in msg or "upgrade or purchase credits" in msg):
        return True

    # Auth / invalid keys -> non-retryable
    if "unauthorized" in msg or "invalid api key" in msg or "authentication" in msg:
        return True

    # Bad request generally non-retryable (except rate limit)
    if "invalid_request_error" in msg and "rate" not in msg:
        return True

    return False

def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    try:
        enc = tiktoken.encoding_for_model(model)
        return len(enc.encode(text))
    except Exception:
        return max(1, len(text) // 4)

class CostTracker:
    def __init__(self):
        self.total_cost = 0.0
        self.requests = []

    def track_request(self, provider: str, model: str, input_tokens: int, output_tokens: int) -> float:
        pricing = PRICING.get(model, {"input": 3.0, "output": 15.0})
        cost = (input_tokens / 1_000_000) * pricing["input"] + (output_tokens / 1_000_000) * pricing["output"]
        self.total_cost += cost
        self.requests.append({
            "provider": provider,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost": cost,
        })
        return cost

    def get_summary(self):
        total_in = sum(r["input_tokens"] for r in self.requests)
        total_out = sum(r["output_tokens"] for r in self.requests)
        n = max(len(self.requests), 1)
        return {
            "total_requests": len(self.requests),
            "total_cost": self.total_cost,
            "total_input_tokens": total_in,
            "total_output_tokens": total_out,
            "average_cost": self.total_cost / n,
        }

    def check_budget(self, daily_budget: float):
        if self.total_cost >= daily_budget:
            raise RuntimeError(f"Daily budget of ${daily_budget:.2f} exceeded! Current: ${self.total_cost:.2f}")
        pct = (self.total_cost / daily_budget) * 100
        if pct >= 90:
            print(f"⚠️  Warning: {pct:.1f}% of daily budget used")

class LLMProviders:
    """Manage OpenAI + Anthropic with routing, rate limiting, retry, fallback."""

    def __init__(self):
        self.openai_client = OpenAI(api_key=Config.OPENAI_API_KEY)
        self.anthropic_client = Anthropic(api_key=Config.ANTHROPIC_API_KEY)
        self.cost_tracker = CostTracker()

        self.openai_last_call = 0.0
        self.anthropic_last_call = 0.0
        self.openai_interval = 60.0 / max(Config.OPENAI_RPM, 1)
        self.anthropic_interval = 60.0 / max(Config.ANTHROPIC_RPM, 1)
        self.provider_available = {"openai": True, "anthropic": True}


    def _wait_openai(self):
        elapsed = time.time() - self.openai_last_call
        if elapsed < self.openai_interval:
            time.sleep(self.openai_interval - elapsed)
        self.openai_last_call = time.time()

    def _wait_anthropic(self):
        elapsed = time.time() - self.anthropic_last_call
        if elapsed < self.anthropic_interval:
            time.sleep(self.anthropic_interval - elapsed)
        self.anthropic_last_call = time.time()

    def _retry(self, fn, *, provider: str):
        last_err = None
        for attempt in range(1, Config.MAX_RETRIES + 1):
            try:
                return fn()
            except Exception as e:
                last_err = e
                # Exponential backoff + jitter
                backoff = (Config.RETRY_BACKOFF_BASE ** (attempt - 1)) + random.random() * 0.25
                print(f"✗ {provider} error (attempt {attempt}/{Config.MAX_RETRIES}): {e}")
                if attempt < Config.MAX_RETRIES:
                    print(f"  → retrying in {backoff:.2f}s")
                    time.sleep(backoff)
        raise last_err

    def _retry(self, fn, *, provider: str):
        last_err = None
        for attempt in range(1, Config.MAX_RETRIES + 1):
            try:
                return fn()
            except Exception as e:
                last_err = e

                # If non-retryable, mark provider down and stop immediately
                if is_non_retryable_provider_error(provider, e):
                    self.provider_available[provider] = False
                    print(f"⛔ {provider} marked unavailable (non-retryable): {e}")
                    raise

                backoff = (Config.RETRY_BACKOFF_BASE ** (attempt - 1)) + random.random() * 0.25
                print(f"✗ {provider} error (attempt {attempt}/{Config.MAX_RETRIES}): {e}")
                if attempt < Config.MAX_RETRIES:
                    print(f"  → retrying in {backoff:.2f}s")
                    time.sleep(backoff)
        raise last_err

    def ask_openai(self, prompt: str, model: str = None) -> str:
        model = model or Config.OPENAI_MODEL

        def _call():
            self._wait_openai()
            input_tokens = count_tokens(prompt, model)
            resp = self.openai_client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.choices[0].message.content or ""
            output_tokens = count_tokens(text, model)
            self.cost_tracker.track_request("openai", model, input_tokens, output_tokens)
            self.cost_tracker.check_budget(Config.DAILY_BUDGET)
            return text

        return self._retry(_call, provider="openai")

    def ask_anthropic(self, prompt: str, model: str = None) -> str:
        model = model or Config.ANTHROPIC_MODEL

        def _call():
            self._wait_anthropic()
            input_tokens = count_tokens(prompt, model)
            resp = self.anthropic_client.messages.create(
                model=model,
                max_tokens=1200,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.content[0].text if resp.content else ""
            output_tokens = count_tokens(text, model)
            self.cost_tracker.track_request("anthropic", model, input_tokens, output_tokens)
            self.cost_tracker.check_budget(Config.DAILY_BUDGET)
            return text

        return self._retry(_call, provider="anthropic")

    def route(self, tags: list[str]) -> dict:
        """
        Health-aware routing policy:
        - Prefer Claude for high-risk/regulation *if available*
        - Otherwise: OpenAI summary + OpenAI analysis if Claude unavailable
        - Default: OpenAI summary + Claude analysis (if available)
        """
        anthropic_ok = self.provider_available.get("anthropic", True)

        high_risk = any(t in {"regulation", "legal", "brand_safety", "misinfo"} for t in tags)

        if high_risk and anthropic_ok:
            return {"summary": "anthropic", "analysis": "anthropic"}

        if not anthropic_ok:
            return {"summary": "openai", "analysis": "openai"}

        return {"summary": "openai", "analysis": "anthropic"}


    def ask_with_fallback(self, prompt: str, primary: str) -> dict:
        # If primary is marked down, skip straight to secondary
        if not self.provider_available.get(primary, True):
            secondary = "anthropic" if primary == "openai" else "openai"
            return {"provider": secondary, "response": self.ask_openai(prompt) if secondary == "openai" else self.ask_anthropic(prompt)}

        try:
            if primary == "openai":
                return {"provider": "openai", "response": self.ask_openai(prompt)}
            return {"provider": "anthropic", "response": self.ask_anthropic(prompt)}
        except Exception as e:
            print(f"✗ Primary provider failed ({primary}): {e}")
            secondary = "anthropic" if primary == "openai" else "openai"
            print(f"  → Falling back to {secondary}")

            if not self.provider_available.get(secondary, True):
                raise RuntimeError(f"Both providers unavailable: primary={primary}, secondary={secondary}")

            if secondary == "openai":
                return {"provider": "openai", "response": self.ask_openai(prompt)}
            return {"provider": "anthropic", "response": self.ask_anthropic(prompt)}
