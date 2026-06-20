import structlog

logger = structlog.get_logger("fin_prediction")


class SECFilingExtractor:
    def __init__(self, model_name: str = "ollama:llama3") -> None:
        self.model_name = model_name

    def extract(self, filing_text: str, ticker: str = "", filing_type: str = "10-K") -> dict:
        prompt = self._build_prompt(filing_text, ticker, filing_type)
        response = self._call_llm(prompt)
        return self._parse_response(response, ticker)

    def _build_prompt(self, text: str, ticker: str, filing_type: str) -> str:
        return (
            f"Extract key information from this {filing_type} SEC filing for {ticker}. "
            f"Provide: (1) revenue and revenue growth, (2) net income and EPS, "
            f"(3) risk factors (top 3), (4) any material changes or litigation, "
            f"(5) forward-looking statements. Be factual and concise.\n\n"
            f"Filing text (truncated):\n{text[:10000]}"
        )

    def _call_llm(self, prompt: str) -> str:
        try:
            from langchain.chat_models import init_chat_model
            model = init_chat_model(self.model_name)
            response = model.invoke(prompt)
            return response.content if hasattr(response, "content") else str(response)
        except Exception:
            logger.warning("sec_llm_failed", model=self.model_name)
            return ""

    def _parse_response(self, response: str, ticker: str) -> dict:
        if not response:
            return {
                "ticker": ticker,
                "extracted": False,
                "revenue": None,
                "net_income": None,
                "eps": None,
                "risk_factors": [],
                "material_changes": [],
                "forward_looking": "",
            }

        return {
            "ticker": ticker,
            "extracted": True,
            "raw_extraction": response[:3000],
            "revenue": None,
            "net_income": None,
            "eps": None,
            "risk_factors": [],
            "material_changes": [],
            "forward_looking": "",
        }
