# milestone3/app/intents.py

from __future__ import annotations

import re
from enum import Enum
from typing import Final


class Intent(Enum):
    """Intent categories for FPL queries."""
    PLAYER_PERFORMANCE = "player_performance"
    PLAYER_RECOMMENDATION = "player_recommendation"
    TEAM_QUERY = "team_query"
    FIXTURE_QUERY = "fixture_query"
    GAMEWEEK_QUERY = "gameweek_query"
    SEASON_QUERY = "season_query"
    STATISTICS_QUERY = "statistics_query"
    COMPARISON_QUERY = "comparison_query"
    ENTITY_SEARCH = "entity_search"
    POSITION_QUERY = "position_query"
    CAPTAIN_QUERY = "captain_query"           # NEW
    SQUAD_BUILDER = "squad_builder"           # NEW


# Keywords for heuristics
FIXTURE_WORDS: Final = [
    "fixture", "fixtures", "schedule", "kickoff", "kick-off",
    "next match", "next game", "play against", "plays against",
    "upcoming",
]

CAPTAIN_WORDS: Final = [
    "captain", "captaincy", "who to captain", "best captain",
    "captain pick", "triple captain", "tc pick",
]

SQUAD_WORDS: Final = [
    "squad", "team", "best team", "build team", "build squad",
    "100m", "budget", "full team", "starting 11", "starting xi",
]

REC_WORDS: Final = [
    "best", "top", "strong", "cheap", "differential", "punt",
    "must own", "must-have", "pick", "picks", "recommend",
    "who should i", "who to", "who are the best", "good option",
    "most",  # Added "most" for queries like "most saves"
]

POSITION_WORDS: Final = [
    "mid", "midfield", "midfielder", "winger",
    "def", "defender", "fullback", "full back", "wingback", "wing-back",
    "striker", "forward", "attacker",
    "goalkeeper", "keeper", "gk", "goalie",
]

PERFORMANCE_WORDS: Final = [
    "how many", "total", "points", "goals", "assists", "saves",
    "clean sheet", "clean sheets", "mins", "minutes", "scored",
]

TEAM_WORDS: Final = [
    "table", "standing", "position in league", "rank", "finish",
]

GAMEWEEK_WORDS: Final = [
    "gameweek", "gw", "this week", "next week", "last 5 gameweeks",
]

PLAYER_SEARCH_WORDS: Final = [
    "which players", "who played", "players for", "players from",
]


def _contains_any(text: str, keywords: list[str]) -> bool:
    t = text.lower()
    return any(k in t for k in keywords)


def classify_intent(query: str) -> Intent:
    """
    Simple rule-based intent classifier.
    """
    text = query.lower().strip()

    # 1) Captain queries (highest priority for specific feature)
    if _contains_any(text, CAPTAIN_WORDS):
        return Intent.CAPTAIN_QUERY

    # 2) Squad builder queries
    if _contains_any(text, SQUAD_WORDS):
        return Intent.SQUAD_BUILDER

    # 3) Explicit fixture / schedule queries
    if _contains_any(text, FIXTURE_WORDS):
        return Intent.FIXTURE_QUERY

    # 4) "Which players" type queries - entity search
    if _contains_any(text, PLAYER_SEARCH_WORDS):
        return Intent.ENTITY_SEARCH

    # 5) Player recommendation (has rec word)
    # This catches: "best", "top", "strong", "most saves", etc.
    if _contains_any(text, REC_WORDS):
        return Intent.PLAYER_RECOMMENDATION

    # 6) Player performance / stats for a specific player
    # "How many goals did Haaland score in 2022/23?"
    if _contains_any(text, PERFORMANCE_WORDS):
        # Check if there's a player name (capitalized word that's not a team/position)
        words = text.split()
        has_potential_player_name = any(
            word[0].isupper() and len(word) > 2 
            for word in words 
            if word not in ["Arsenal", "Liverpool", "Chelsea", "City", "United"]
        )
        if has_potential_player_name:
            return Intent.PLAYER_PERFORMANCE
        else:
            return Intent.PLAYER_RECOMMENDATION

    # 7) Gameweek-focused queries
    if _contains_any(text, GAMEWEEK_WORDS):
        return Intent.GAMEWEEK_QUERY

    # 8) Team-level queries (tables, standings)
    if _contains_any(text, TEAM_WORDS):
        return Intent.TEAM_QUERY

    # 9) Season-level generic stats
    if re.search(r"\b20\d{2}(?:-\d{2})?\b", text) or "season" in text:
        return Intent.SEASON_QUERY

    # 10) Position-only queries
    if _contains_any(text, POSITION_WORDS):
        return Intent.POSITION_QUERY

    # 11) Comparison queries
    if "compare" in text or "vs" in text or "versus" in text:
        return Intent.COMPARISON_QUERY

    # 12) Default: entity search / generic stats
    return Intent.ENTITY_SEARCH