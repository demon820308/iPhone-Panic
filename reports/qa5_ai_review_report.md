# QA5 AI Integration Review

Date: 2026-05-09

## Scope

- `engine/llm_service.py`
- AI integration inside the diagnosis flow
- AI-generated report content and structure
- LLM configuration and environment fallbacks
- Related tests

## Checklist

- `settings.llm_enabled=false` falls back to rules + template only: PASS
- No AI-related error is surfaced when AI is disabled: PASS
- High-confidence diagnosis does not involve AI fallback: PASS
- Low-confidence diagnosis uses AI fallback with a valid category/suspect: PASS
- Unmatched text still receives a heuristic inference instead of a generic failure: PASS
- AI timeout/failure degrades gracefully to rules + template: PASS
- AI report style follows the Apple Genius Bar direction: PASS
- Free report avoids detailed repair steps: PASS
- Full report includes concrete repair suggestions: PASS
- Technician report uses professional terminology: PASS
- DeepSeek provider preset works: PASS
- OpenAI provider preset works: PASS
- Qwen provider preset works: PASS
- API key is not logged: PASS
- Timeout is capped at 30s by default: PASS

## Test Evidence

- `python -m pytest tests/test_llm_service.py tests/test_engine_ai_integration.py -q` -> 21 passed
- `python -m pytest tests/test_engine_boundaries.py tests/test_engine_e2e.py -q` -> 15 passed
- `python -m pytest tests -q` -> 90 passed

## Notes

- The AI service now degrades quietly to the rule/template path when disabled or when the remote call fails.
- Provider selection is driven by DB settings first, with environment variable fallback through `IPANIC_LLM_*`.
