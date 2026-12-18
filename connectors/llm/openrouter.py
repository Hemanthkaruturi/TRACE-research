import time

import httpx

from config.teachers import OPENROUTER_URL, TEACHER_PROVIDER, HostedTeacher

# A deliberately high token estimate per character, so the reservation is a worst case.
_TOKENS_PER_CHAR = 0.5
# Seconds to wait after successive 429 responses (without Retry-After) or dropped connections.
_RATE_LIMIT_WAITS = (5.0, 15.0, 30.0, 60.0, 120.0)


class SpendCapError(Exception):
    pass


class SpendCap:
    def __init__(self, limit_usd: float) -> None:
        self.limit_usd = limit_usd
        self.spent_usd = 0.0

    def check(self, worst_case_usd: float) -> None:
        if self.spent_usd + worst_case_usd > self.limit_usd:
            raise SpendCapError(
                f"Next request could cost US${worst_case_usd:.4f}; "
                f"US${self.spent_usd:.4f} of US${self.limit_usd:.2f} already spent"
            )

    def charge(self, cost_usd: float) -> None:
        self.spent_usd += cost_usd


class OpenRouterChat:
    def __init__(
        self,
        teacher: HostedTeacher,
        key: str,
        cap: SpendCap,
        transport: httpx.BaseTransport | None = None,
        reasoning: bool = False,
    ) -> None:
        self.teacher = teacher
        self.cap = cap
        self.reasoning = reasoning
        self.client = httpx.Client(
            base_url=OPENROUTER_URL,
            headers={"Authorization": f"Bearer {key}"},
            timeout=180,
            transport=transport,
        )
        try:
            response = self.client.get(f"/models/{teacher.route}/endpoints")
            response.raise_for_status()
            endpoints = response.json()["data"]["endpoints"]
            pinned = [item for item in endpoints if item.get("tag") == TEACHER_PROVIDER]
            if not pinned:
                raise ValueError(f"{teacher.route} is not served by {TEACHER_PROVIDER}")
            pricing = pinned[0]["pricing"]
            self.prompt_price = float(pricing["prompt"])
            self.completion_price = float(pricing["completion"])
            self.quantization = str(pinned[0].get("quantization", "unreported"))
        except (KeyError, ValueError, httpx.HTTPError):
            self.client.close()
            raise
        self.served: set[tuple[str, str]] = set()

    def _post(self, payload: dict[str, object]) -> httpx.Response:
        """Post a completion, waiting out rate limits and dropped connections; a request that
        still fails after the last wait raises, so the stage stops instead of skipping questions."""
        for wait in _RATE_LIMIT_WAITS:
            try:
                response = self.client.post("/chat/completions", json=payload)
            except httpx.TransportError:
                # A stalled or dropped connection is retried like a rate limit.
                time.sleep(wait)
                continue
            if response.status_code != 429:
                break
            after = response.headers.get("retry-after", "")
            time.sleep(float(after) if after.replace(".", "", 1).isdigit() else wait)
        else:
            response = self.client.post("/chat/completions", json=payload)
        response.raise_for_status()
        return response

    def complete(self, instruction: str, text: str, limit: int) -> str:
        estimate = (len(instruction) + len(text)) * _TOKENS_PER_CHAR
        self.cap.check(estimate * self.prompt_price + limit * self.completion_price)
        response = self._post(
            {
                "model": self.teacher.route,
                "temperature": 0,
                "seed": 13,
                "max_tokens": limit,
                "reasoning": {"enabled": self.reasoning},
                "provider": {
                    "order": [TEACHER_PROVIDER],
                    "allow_fallbacks": False,
                    "require_parameters": True,
                },
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": text},
                ],
            }
        )
        body = response.json()
        usage = body["usage"]
        cost = usage.get("cost")
        if not isinstance(cost, float | int):
            cost = (
                usage["prompt_tokens"] * self.prompt_price
                + usage["completion_tokens"] * self.completion_price
            )
        self.cap.charge(float(cost))
        self.served.add((str(body.get("provider", "unreported")), str(body.get("model", ""))))
        content = body["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"{self.teacher.route} returned empty text")
        return content.strip()

    def close(self) -> None:
        self.client.close()
