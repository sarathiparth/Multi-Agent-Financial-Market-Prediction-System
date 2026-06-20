import structlog

logger = structlog.get_logger("fin_prediction")


class EarningsSummarizer:
    def __init__(self, model_name: str = "ollama:llama3", max_tokens: int = 500) -> None:
        self.model_name = model_name
        self.max_tokens = max_tokens

    def summarize(self, transcript: str, ticker: str = "") -> dict:
        prompt = self._build_prompt(transcript, ticker)
        response = self._call_llm(prompt)
        return self._parse_response(response, ticker)

    def _build_prompt(self, transcript: str, ticker: str) -> str:
        return (
            f"Summarize the following earnings call transcript for {ticker}. "
            f"Extract: (1) key financial metrics and whether they beat/missed estimates, "
            f"(2) management guidance changes, (3) material risks mentioned, "
            f"(4) sentiment (positive/negative/neutral). "
            f"Be concise and factual.\n\n"
            f"Transcript:\n{transcript[:8000]}"
        )

    def _call_llm(self, prompt: str) -> str:
        try:
            from langchain.chat_models import init_chat_model
            model = init_chat_model(self.model_name)
            response = model.invoke(prompt)
            return response.content if hasattr(response, "content") else str(response)
        except Exception:
            logger.warning("earnings_llm_failed", model=self.model_name)
            return ""

    def _parse_response(self, response: str, ticker: str) -> dict:
        if not response:
            return {
                "ticker": ticker,
                "summary": "",
                "sentiment": "unknown",
                "metrics": {},
                "guidance": "",
                "risks": [],
            }

        sentiment = "neutral"
        lower = response.lower()
        if any(w in lower for w in ["beat", "exceeded", "strong", "positive", "upside"]):
            sentiment = "positive"
        elif any(w in lower for w in ["miss", "below", "weak", "negative", "downside"]):
            sentiment = "negative"

        return {
            "ticker": ticker,
            "summary": response[:2000],
            "sentiment": sentiment,
            "metrics": {},
            "guidance": "",
            "risks": [],
        }
