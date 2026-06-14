# Phase 4: Sentiment Analysis Agent - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-14
**Phase:** 4-Sentiment Analysis Agent
**Areas discussed:** News API source, FinBERT deployment, LLM role, Article storage

---

## News API Source

| Option | Description | Selected |
|--------|-------------|----------|
| NewsAPI (Recommended) | Free tier: 100 req/day, broad coverage, simple query param filtering | ✓ |
| Financial Modeling Prep | Free tier: 250 req/day, dedicated stock-news endpoint, also provides financial statements | |
| Polygon.io | Free tier: 5 req/min, ticker-specific endpoint, very limited free tier | |

**Q: How many articles per ticker?**
| Option | Description | Selected |
|--------|-------------|----------|
| Top 10 (Recommended) | 10 most relevant articles — keeps API usage low | ✓ |
| Top 5 | Fewer articles, faster processing | |
| Top 20 | Broader coverage, higher API cost | |

**Q: Free tier handling?**
| Option | Description | Selected |
|--------|-------------|----------|
| Free tier is fine | 5-10 tickers at 1-2 calls stays under 100/day | ✓ |
| Upgrade to paid | Paid starts at $449/month — skip for MVP | |
| Add caching | Cache articles per ticker for N hours | |

**Q: Article date range?**
| Option | Description | Selected |
|--------|-------------|----------|
| Last 24 hours (Recommended) | Freshest news, 1 API call | ✓ |
| Last 7 days | Broader context, may need pagination | |
| Custom per ticker | Configurable in YAML | |

**Q: API key location?**
| Option | Description | Selected |
|--------|-------------|----------|
| Environment variable (Recommended) | NEWSAPI_KEY env var, not in git | ✓ |
| .env file | Simple but needs python-dotenv | |
| config/local.yaml | Consistent with existing config pattern | |

**Q: Restrict to financial sources?**
| Option | Description | Selected |
|--------|-------------|----------|
| Yes — financial sources (Recommended) | Bloomberg, CNBC, Reuters, FT, etc. | ✓ |
| No — all sources | Catch all, more noise | |

**User's choice:** NewsAPI, top 10 articles, last 24 hours, financial sources only, free tier, env var for API key.
**Notes:** User wants to stay on free tier for now. Can upgrade later if needed.

---

## FinBERT Deployment

| Option | Description | Selected |
|--------|-------------|----------|
| Local via HuggingFace transformers (Recommended) | Download model once (~500MB), offline inference, no ongoing costs | ✓ |
| HuggingFace Inference API | Cloud API, pay-per-use, no download | |
| ONNX-optimized local | Smaller (~200MB), faster, more complex setup | |

**Q: FinBERT model variant?**
| Option | Description | Selected |
|--------|-------------|----------|
| ProsusAI/finbert (Recommended) | Most popular, 3 labels, well-tested | ✓ |
| yiyanghkust/finbert-fls | FLS variant, slightly smaller | |
| finbert-tone | 4 labels (includes uncertain) | |

**Q: Per-article or batch classification?**
| Option | Description | Selected |
|--------|-------------|----------|
| Per-article (Recommended) | Individual scores, transparent | ✓ |
| Batch all articles | Faster but loses granularity | |

**Q: Model download timing?**
| Option | Description | Selected |
|--------|-------------|----------|
| First run auto-download (Recommended) | HuggingFace downloads on first inference | ✓ |
| Requirements/docker | Pin model version, download at build time | |

**Q: Aggregate confidence method?**
| Option | Description | Selected |
|--------|-------------|----------|
| Average confidence (Recommended) | Simple average of all article sentiments | ✓ |
| Weighted by recency | Newer articles weighted higher | |
| Weighted by source reliability | Requires source trust scores | |

**User's choice:** Local HuggingFace, ProsusAI/finbert, per-article, auto-download, average confidence.
**Notes:** No cloud dependency for core sentiment classification. FinBERT handles the primary workload.

---

## LLM Role

| Option | Description | Selected |
|--------|-------------|----------|
| No LLM — pure FinBERT | Deterministic, no LLM dependency, fully reproducible | |
| FinBERT + LLM reasoning | LLM writes reasoning/summary text | |
| LLM as fallback | LLM re-evaluates when FinBERT confidence is low | ✓ |

**Q: Confidence threshold for fallback?**
| Option | Description | Selected |
|--------|-------------|----------|
| < 0.4 (Recommended) | Only when FinBERT is genuinely uncertain | ✓ |
| < 0.5 | More conservative, more LLM calls | |
| < 0.3 | Aggressive FinBERT, minimal LLM usage | |

**Q: Which LLM for fallback?**
| Option | Description | Selected |
|--------|-------------|----------|
| fast_model (Recommended) | Uses configured fast_model (llama3), simple task | ✓ |
| reasoning_model | Heavier model (phi3), overkill for sentiment | |
| No LLM fallback | Pure FinBERT only | |

**User's choice:** LLM as fallback when FinBERT < 0.4, using fast_model from config.
**Notes:** LLM fallback is optional — disabled if no ModelRouter configured. Maintains FinBERT as primary (SENT-02).

---

## Article Storage

| Option | Description | Selected |
|--------|-------------|----------|
| In-memory only (Recommended) | Fresh each cycle, discarded after report | ✓ |
| TimescaleDB — persist articles | Audit trail, replay, historical analysis | |
| Dual: cache + report | In-memory cache with TTL, report in blackboard snapshot | |
| Persist summaries only | Store direction/URL only in TimescaleDB | |

**User's choice:** In-memory only.
**Notes:** Audit trail preserved via PredictionBlackboard snapshot (Phase 2 persistence). No new DB tables needed.

---

## the agent's Discretion

- NewsAPI endpoint construction (everything vs top-headlines)
- FinBERT inference implementation (pipeline lifecycle, cache location)
- LLM fallback prompt template for re-evaluation
- AgentReport.reasoning text format (headlines, scores, URLs structure)
- Error handling for API failures, missing articles, FinBERT load failures
- NewsAPI source list (which financial sources to include)

## Deferred Ideas

None — discussion stayed within phase scope.
