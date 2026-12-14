from typing import Literal

from pydantic import BaseModel, Field


class MatchQuery(BaseModel):
    match_id: int = Field(gt=0, description="ID da partida na StatsBomb", examples=[3869685])


class PlayerQuery(MatchQuery):
    player: str = Field(min_length=2, description="Nome do jogador (pode ser parcial)", examples=["Messi"])


class NarrationQuery(MatchQuery):
    style: Literal["formal", "humoristico", "tecnico"] = "formal"


class MatchSummaryResponse(BaseModel):
    match_id: int
    home_team: str
    away_team: str
    home_score: int
    away_score: int
    text: str


class NarrationResponse(BaseModel):
    match_id: int
    style: str
    text: str


class PlayerProfileResponse(BaseModel):
    match_id: int
    jogador: str
    time: str
    camisa: int
    posicoes: list[str]
    minutos: float
    passes: int
    passes_certos: int
    precisao_passes: float
    finalizacoes: int
    no_alvo: int
    gols: int
    assistencias: int
    desarmes: int
    interceptacoes: int
    faltas: int
    xg: float
