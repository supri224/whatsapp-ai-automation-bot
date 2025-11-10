import os
from typing import Literal
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from utils import logger


# ============= API KEYS (Hardcoded) =============
# ⚠️ WARNING: For development only! Never commit to production!
OPENAI_API_KEY = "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"  # 👈 REPLACE WITH YOUR VALID KEY
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")


def _get_llm():
    """
    Initialize and return the appropriate LLM based on environment configuration.
    
    Supports: openai, gemini
    
    Returns:
        ChatOpenAI or ChatGoogleGenerativeAI instance
    
    Raises:
        RuntimeError: If required API key is not set
        ValueError: If LLM_PROVIDER is invalid
    """
    llm_provider = os.getenv("LLM_PROVIDER", "openai").lower().strip()
    
    if llm_provider == "openai":
        # Use hardcoded API key instead of .env
        api_key = OPENAI_API_KEY
        
        if not api_key or api_key == "sk-proj-YOUR_VALID_KEY_HERE":
            raise RuntimeError(
                "OPENAI_API_KEY not set! "
                "Edit llm.py and replace OPENAI_API_KEY with your valid key from: "
                "https://platform.openai.com/api-keys"
            )
        
        model = OPENAI_MODEL
        logger.info(f"Using OpenAI model: {model}")
        return ChatOpenAI(model=model, temperature=0.4, api_key=api_key)
    
    elif llm_provider == "gemini":
        api_key = GOOGLE_API_KEY
        if not api_key:
            raise RuntimeError(
                "GOOGLE_API_KEY not set in .env. "
                "Get one at: https://aistudio.google.com/app/apikey"
            )
        model = GEMINI_MODEL
        logger.info(f"Using Gemini model: {model}")
        return ChatGoogleGenerativeAI(model=model, temperature=0.4, google_api_key=api_key)
    
    else:
        raise ValueError(
            f"Invalid LLM_PROVIDER: {llm_provider}. "
            f"Supported: 'openai', 'gemini'"
        )


def compose_whatsapp_reply(intent: str, tone: str = "concise, polite") -> str:
    """
    Compose a WhatsApp-appropriate message using LLM based on intent.
    
    Args:
        intent: User intent or message to respond to
        tone: Desired tone of the message (default: "concise, polite")
    
    Returns:
        str: Composed message (1-3 sentences, WhatsApp optimized)
    
    Raises:
        RuntimeError: If LLM invocation fails
    
    Example:
        reply = compose_whatsapp_reply("I need help with my order")
        # Returns something like: "I'd be happy to help! Please share your order ID."
    """
    try:
        llm = _get_llm()
    except Exception as e:
        logger.exception("Failed to initialize LLM")
        raise RuntimeError(f"LLM initialization error: {str(e)}")
    
    system_prompt = (
        "You are a WhatsApp assistant. Write SHORT, clear messages: 1-3 sentences max. "
        "Avoid fluff and corporate language. Be friendly and actionable. "
        "Output ONLY the final message text, no explanations."
    )
    
    user_message = (
        f"Intent/User Message: {intent}\n"
        f"Tone: {tone}\n"
        f"Write a WhatsApp reply:"
    )
    
    try:
        response = llm.invoke([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ])
        
        reply = (getattr(response, "content", "") or "").strip()
        
        if not reply:
            logger.warning("LLM returned empty response")
            return "Thanks for your message. How can I help?"
        
        logger.info(f"✅ LLM composed: {reply[:50]}...")
        return reply
    
    except Exception as e:
        logger.exception(f"LLM compose error: {str(e)}")
        raise RuntimeError(f"LLM error: {str(e)}")


def compose_whatsapp_reply_streaming(intent: str, tone: str = "concise, polite"):
    """
    Compose a WhatsApp message with streaming support (for real-time UI updates).
    
    Args:
        intent: User intent or message
        tone: Desired tone
    
    Yields:
        str: Message chunks as they arrive from LLM
    """
    try:
        llm = _get_llm()
    except Exception as e:
        logger.exception("Failed to initialize LLM for streaming")
        raise RuntimeError(f"LLM initialization error: {str(e)}")
    
    system_prompt = (
        "You are a WhatsApp assistant. Write SHORT, clear messages: 1-3 sentences max. "
        "Avoid fluff. Be friendly and actionable."
    )
    
    user_message = (
        f"Intent: {intent}\nTone: {tone}\nReply:"
    )
    
    try:
        for chunk in llm.stream([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]):
            if hasattr(chunk, "content"):
                yield chunk.content
    except Exception as e:
        logger.exception("Streaming error")
        raise RuntimeError(f"Stream error: {str(e)}")