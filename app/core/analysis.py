import unicodedata

import pandas as pd

from .data import get_raw_match

CHUTES_NO_ALVO = ["Goal", "Saved", "Saved to Post"]
CARTOES = {"Yellow Card": "Cartão amarelo", "Second Yellow": "Segundo amarelo", "Red Card": "Cartão vermelho"}
TIPOS_EVENTO = ["Gol", "Cartão", "Substituição"]
PERIODOS = {1: "1º tempo", 2: "2º tempo", 3: "Prorrogação (1º)", 4: "Prorrogação (2º)", 5: "Pênaltis"}

ESTATISTICAS = {
    "minutos": "Minutos", "passes": "Passes", "passes_certos": "Passes certos",
    "precisao_passes": "Precisão de passes (%)", "finalizacoes": "Finalizações", "no_alvo": "Chutes no alvo",
    "gols": "Gols", "assistencias": "Assistências", "desarmes": "Desarmes",
    "interceptacoes": "Interceptações", "faltas": "Faltas cometidas", "xg": "xG",
}


class PlayerNotFound(Exception):
    pass


def get_teams(match_id: int) -> tuple[str, str]:
    """(mandante, visitante). O primeiro 'Starting XI' da partida é o do mandante."""
    ev = get_raw_match(match_id)["events"]
    mandante, visitante = ev.loc[ev["type"] == "Starting XI", "team"].tolist()
    return mandante, visitante


def filter_period(df: pd.DataFrame, period: int | None) -> pd.DataFrame:
    """period=None é o jogo todo (sem pênaltis); 1 e 2 são os tempos."""
    if period is None:
        return df[df["period"] <= 4]
    return df[df["period"] == period]


def key_events(match_id: int) -> pd.DataFrame:
    """Gols (com assistência e xG), cartões e substituições em ordem cronológica."""
    ev = get_raw_match(match_id)["events"]
    mandante, visitante = get_teams(match_id)
    autores_passe = ev[ev["type"] == "Pass"].set_index("id")["player"]

    linhas = []
    for _, e in ev.iterrows():
        linha = {"minute": e["minute"], "second": e["second"], "period": e["period"],
                 "team": e["team"], "player": e["player"], "assist": None, "xg": None}

        if e["type"] == "Shot" and e["shot_outcome"] == "Goal":
            linha.update(tipo="Gol", detalhe=e["shot_type"], xg=e["shot_statsbomb_xg"],
                         assist=autores_passe.get(e["shot_key_pass_id"]))
        elif e["type"] == "Own Goal Against":
            linha.update(tipo="Gol", detalhe="Gol contra",
                         team=visitante if e["team"] == mandante else mandante)
        elif pd.notna(e["foul_committed_card"]) or pd.notna(e["bad_behaviour_card"]):
            cartao = e["foul_committed_card"] if pd.notna(e["foul_committed_card"]) else e["bad_behaviour_card"]
            linha.update(tipo="Cartão", detalhe=CARTOES.get(cartao, cartao))
        elif e["type"] == "Substitution":
            linha.update(tipo="Substituição", detalhe=f"entra {e['substitution_replacement']}")
        else:
            continue
        linhas.append(linha)

    return pd.DataFrame(linhas).sort_values(["period", "minute", "second"]).reset_index(drop=True)


def score(match_id: int) -> dict:
    """Placar do jogo (com prorrogação) e dos pênaltis, se houver."""
    mandante, visitante = get_teams(match_id)
    ke = key_events(match_id)
    gols = ke[ke["tipo"] == "Gol"]

    jogo = gols[gols["period"] <= 4]
    penaltis = gols[gols["period"] == 5]

    return {
        "home": mandante,
        "away": visitante,
        "goals": {t: int((jogo["team"] == t).sum()) for t in (mandante, visitante)},
        "shootout": {t: int((penaltis["team"] == t).sum()) for t in (mandante, visitante)} if len(penaltis) else None,
    }


def minutes_played(match_id: int) -> dict[str, float]:
    """Minutos de cada jogador, calculados a partir das escalações."""
    raw = get_raw_match(match_id)
    ev = raw["events"]
    fim = (ev[ev["period"] <= 4]["minute"] + ev[ev["period"] <= 4]["second"] / 60).max()

    def para_minutos(relogio):
        if relogio is None:
            return fim
        minuto, segundo = relogio.split(":")
        return int(minuto) + int(segundo) / 60

    minutos = {}
    for lineup in raw["lineups"].values():
        for _, jogador in lineup.iterrows():
            total = sum(para_minutos(p["to"]) - para_minutos(p["from"]) for p in jogador["positions"])
            minutos[jogador["player_name"]] = round(total, 1)
    return minutos


def players_table(match_id: int, period: int | None = None) -> pd.DataFrame:
    """Estatísticas de todos os jogadores da partida (uma linha por jogador)."""
    raw = get_raw_match(match_id)
    ev = filter_period(raw["events"], period)
    time_do_jogador = {p: t for t, lineup in raw["lineups"].items() for p in lineup["player_name"]}

    passes = ev[ev["type"] == "Pass"]
    chutes = ev[ev["type"] == "Shot"]

    ke = key_events(match_id)
    gols = filter_period(ke[ke["tipo"] == "Gol"], period)

    contagens = {
        "passes": passes.groupby("player").size(),
        "passes_certos": passes[passes["pass_outcome"].isna()].groupby("player").size(),
        "finalizacoes": chutes.groupby("player").size(),
        "no_alvo": chutes[chutes["shot_outcome"].isin(CHUTES_NO_ALVO)].groupby("player").size(),
        "gols": chutes[chutes["shot_outcome"] == "Goal"].groupby("player").size(),
        "assistencias": gols.groupby("assist").size(),
        "desarmes": ev[(ev["type"] == "Duel") & (ev["duel_type"] == "Tackle")].groupby("player").size(),
        "interceptacoes": ev[ev["type"] == "Interception"].groupby("player").size(),
        "faltas": ev[ev["type"] == "Foul Committed"].groupby("player").size(),
    }

    tabela = pd.DataFrame({"jogador": list(time_do_jogador)})
    tabela["time"] = tabela["jogador"].map(time_do_jogador)
    tabela["minutos"] = tabela["jogador"].map(minutes_played(match_id)).fillna(0.0)
    for coluna, serie in contagens.items():
        tabela[coluna] = tabela["jogador"].map(serie).fillna(0).astype(int)

    tabela["xg"] = tabela["jogador"].map(chutes.groupby("player")["shot_statsbomb_xg"].sum()).fillna(0).round(2)
    tabela["precisao_passes"] = (tabela["passes_certos"] / tabela["passes"].where(tabela["passes"] > 0) * 100).fillna(0).round(1)

    return tabela.sort_values(["time", "minutos"], ascending=[True, False]).reset_index(drop=True)


def _sem_acento(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def find_player(match_id: int, name: str) -> str:
    """Acha o nome completo do jogador a partir de um nome parcial (ignora acento e maiúsculas)."""
    busca = _sem_acento(name).strip()
    lineups = get_raw_match(match_id)["lineups"]
    todos = [p for lineup in lineups.values() for p in lineup["player_name"]]

    exatos = [n for n in todos if _sem_acento(n) == busca]
    if exatos:
        return exatos[0]

    parecidos = [n for n in todos if all(palavra in _sem_acento(n) for palavra in busca.split())]
    if len(parecidos) == 1:
        return parecidos[0]
    if len(parecidos) > 1:
        raise PlayerNotFound(f"Nome ambíguo '{name}'. Opções: {', '.join(parecidos)}")
    raise PlayerNotFound(f"Jogador '{name}' não encontrado nesta partida.")


def player_profile(match_id: int, name: str, period: int | None = None) -> dict:
    """Perfil de um jogador: dados da escalação + estatísticas da partida."""
    jogador = find_player(match_id, name)
    perfil = players_table(match_id, period).set_index("jogador").loc[jogador].to_dict()

    for lineup in get_raw_match(match_id)["lineups"].values():
        linha = lineup[lineup["player_name"] == jogador]
        if not linha.empty:
            perfil["camisa"] = int(linha.iloc[0]["jersey_number"])
            perfil["posicoes"] = sorted({p["position"] for p in linha.iloc[0]["positions"]})

    return {"match_id": match_id, "jogador": jogador, **perfil}


def compare_players(match_id: int, player_a: str, player_b: str) -> pd.DataFrame:
    """Tabela com uma linha por estatística e uma coluna por jogador."""
    perfis = [player_profile(match_id, nome) for nome in (player_a, player_b)]
    comparacao = pd.DataFrame({p["jogador"]: {c: p[c] for c in ESTATISTICAS} for p in perfis})
    comparacao.index.name = "estatística"
    return comparacao


def query_events(match_id: int, event_type: str | None = None, player: str | None = None,
                 team: str | None = None, period: int | None = None) -> pd.DataFrame:
    """Filtra os eventos brutos por tipo (ex.: Pass, Shot), jogador, time e período."""
    ev = get_raw_match(match_id)["events"]
    if event_type:
        ev = ev[ev["type"].str.lower() == event_type.lower()]
    if player:
        ev = ev[ev["player"] == find_player(match_id, player)]
    if team:
        ev = ev[ev["team"].str.lower() == team.lower()]
    if period:
        ev = ev[ev["period"] == period]
    return ev[["minute", "second", "period", "type", "team", "player", "position"]].reset_index(drop=True)
