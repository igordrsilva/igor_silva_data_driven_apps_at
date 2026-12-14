"""API do projeto. Para rodar: uvicorn app.api.main:app --reload"""
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

from app.core import analysis, text
from app.core.data import MatchNotFound
from app.core.llm import LLMNotConfigured, llm_available

from .schemas import (MatchQuery, MatchSummaryResponse, NarrationQuery, NarrationResponse,
                      PlayerProfileResponse, PlayerQuery)

app = FastAPI(
    title="Football Match Analysis API",
    description="Dados da StatsBomb + LLM: resumo, perfil de jogador e narração de partidas.",
)

# erros conhecidos viram respostas HTTP com mensagem clara
ERROS_HTTP = {MatchNotFound: 404, analysis.PlayerNotFound: 404, LLMNotConfigured: 503}
for erro, status in ERROS_HTTP.items():
    app.add_exception_handler(
        erro, lambda request, exc, status=status: JSONResponse({"detail": str(exc)}, status_code=status)
    )


@app.get("/health")
def health():
    return {"status": "ok", "llm_configured": llm_available()}


@app.get("/match_summary", response_model=MatchSummaryResponse)
def match_summary(q: Annotated[MatchQuery, Query()]):
    placar = analysis.score(q.match_id)
    return {
        "match_id": q.match_id,
        "home_team": placar["home"],
        "away_team": placar["away"],
        "home_score": placar["goals"][placar["home"]],
        "away_score": placar["goals"][placar["away"]],
        "text": text.summarize_match(q.match_id),
    }


@app.get("/player_profile", response_model=PlayerProfileResponse)
def player_profile(q: Annotated[PlayerQuery, Query()]):
    return analysis.player_profile(q.match_id, q.player)


@app.get("/match_narration", response_model=NarrationResponse)
def match_narration(q: Annotated[NarrationQuery, Query()]):
    return {"match_id": q.match_id, "style": q.style, "text": text.narrate_match(q.match_id, q.style)}
