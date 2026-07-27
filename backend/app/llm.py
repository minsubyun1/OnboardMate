import os

from crewai import LLM

_llm: LLM | None = None


def get_llm() -> LLM:
    global _llm
    if _llm is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY가 설정되어 있지 않습니다.")
        model_name = os.getenv("OPENAI_MODEL_NAME", "openai/gpt-4o-mini")
        _llm = LLM(model=model_name, api_key=api_key, temperature=0.1)
    return _llm
