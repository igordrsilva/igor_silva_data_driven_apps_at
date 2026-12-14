"""Escolha do modelo de linguagem (LangChain) a partir das variáveis do .env."""
import os

from dotenv import load_dotenv

load_dotenv()

PROVEDORES = {
    "anthropic": ("ANTHROPIC_API_KEY", "claude-haiku-5-5"),
    "openai": ("OPENAI_API_KEY", "gpt-4o-mini"),
    "groq": ("GROQ_API_KEY", "openai/gpt-oss-120b"),
}


class LLMNotConfigured(Exception):
    pass


def llm_available() -> bool:
    provedor = os.getenv("LLM_PROVIDER", "anthropic").lower()
    return provedor in PROVEDORES and bool(os.getenv(PROVEDORES[provedor][0]))


def get_llm(temperature: float = 0.4):
    provedor = os.getenv("LLM_PROVIDER", "anthropic").lower()
    if provedor not in PROVEDORES:
        raise LLMNotConfigured(f"LLM_PROVIDER inválido: '{provedor}'. Use: {', '.join(PROVEDORES)}.")

    variavel_chave, modelo_padrao = PROVEDORES[provedor]
    if not os.getenv(variavel_chave):
        raise LLMNotConfigured(f"Defina {variavel_chave} no arquivo .env para usar o LLM.")
    modelo = os.getenv("LLM_MODEL", modelo_padrao)

    if provedor == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=modelo, temperature=temperature)
    if provedor == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=modelo, temperature=temperature)

    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(model=modelo, temperature=temperature, max_tokens=1024)


def generate(system: str, prompt: str, temperature: float = 0.4) -> str:
    resposta = get_llm(temperature).invoke([("system", system), ("human", prompt)])
    return resposta.text.strip()
