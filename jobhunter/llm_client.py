import os
import logging
from typing import Optional
from jobhunter.config import LLM_PROVIDER, CLAUDE_MODEL, OLLAMA_MODEL, OLLAMA_BASE_URL

logger = logging.getLogger(__name__)

# Initialize clients lazily
_claude_client = None
_openai_client = None

def _get_claude_client():
    global _claude_client
    if _claude_client is None:
        import anthropic
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            logger.warning("ANTHROPIC_API_KEY not found in environment. Claude API calls may fail.")
        _claude_client = anthropic.Anthropic(api_key=api_key)
    return _claude_client

def _get_openai_client():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI
        # Used for Ollama or actual OpenAI if configured
        _openai_client = OpenAI(
            base_url=OLLAMA_BASE_URL,
            api_key="ollama", # Required but unused by ollama
        )
    return _openai_client

def generate_completion(system_prompt: str, user_prompt: str) -> Optional[str]:
    """Generates a completion from the configured LLM provider."""
    try:
        if LLM_PROVIDER.lower() == "claude":
            client = _get_claude_client()
            response = client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=4096,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_prompt}
                ]
            )
            return response.content[0].text
        elif LLM_PROVIDER.lower() == "ollama":
            client = _get_openai_client()
            response = client.chat.completions.create(
                model=OLLAMA_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=4096,
            )
            return response.choices[0].message.content
        else:
            logger.error(f"Unknown LLM_PROVIDER: {LLM_PROVIDER}")
            return None
    except Exception as e:
        logger.error(f"Error generating completion via {LLM_PROVIDER}: {e}")
        return None
