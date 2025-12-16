from typing import Dict, Any, Tuple, Optional
from .intents import Intent

"""
===== 10 CYPHER QUERY TEMPLATES FOR FPL GRAPH-RAG =====

This module contains exactly 10 Cypher query templates that the AI uses as reference
for searching and retrieving FPL data from the Neo4j knowledge graph.

Schema Overview:
- (p:Player {player_name})
- (p)-[:PLAYS_AS]->(pos:Position {name})    // GK, DEF, MID, FWD
- (p)-[r:PLAYED_IN]->(f:Fixture)
- (s:Season {season_name})-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
- (f)-[:HAS_HOME_TEAM|:HAS_AWAY_TEAM]->(t:Team {name})

Query Templates:
1. Top Players by Stat - Find best performers by any statistic
2. Team Fixtures - Retrieve match schedule for teams
3. Player Season Stats - Aggregate stats for specific players
4. Captain Recommendation - Best captain choices for gameweeks
5. Squad Builder - Optimal 15-player squad within budget
6. Players by Team & Position - Filter players by team and role
7. Player Comparison - Compare performance metrics between players
8. Form Analysis - Recent performance trends
9. Differential Picks - Low-ownership high-performing players
10. Budget Value Players - Best players under price threshold
"""


# ========== 1) TOP PLAYERS BY STAT + POSITION + SEASON ==========

def q_top_players_by_stat(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Example questions:
    - "Top forwards in 2022-23 by total points"
    - "Best midfielders this season by goals"
    - "most saves in last 5 gameweeks of 2021-22"
    """
    stat = entities.get("stat") or "total_points"   # total_points, goals_scored, assists, saves...
    position = entities.get("position")            # 'FWD','MID','DEF','GK'
    season = entities.get("season")                # e.g. 2022, or None
    gameweek_start = entities.get("gameweek_start")
    gameweek_end = entities.get("gameweek_end")

    # we will map season integer like 2022 -> '2022-23' if you want
    season_name = None
    if season is not None:
        # naive mapping: 2022 -> "2022-23"
        season_name = f"{season}-{(season + 1) % 100:02d}"

    params: Dict[str, Any] = {}
    where_pos = ""
    where_season = ""
    where_gameweek = ""

    if position:
        where_pos = "AND pos.name = $position"
        params["position"] = position

    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name

    if gameweek_start and gameweek_end:
        where_gameweek = "AND g.gw_number >= $gw_start AND g.gw_number <= $gw_end"
        params["gw_start"] = gameweek_start
        params["gw_end"] = gameweek_end

    # stat is on PLAYED_IN rel: r.<field>
    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.{stat} IS NOT NULL
      {where_pos}
      {where_season}
      {where_gameweek}
    WITH p, pos, 
         sum(r.{stat}) AS stat_sum, 
         sum(r.total_points) AS total_points_sum,
         sum(r.goals_scored) AS goals,
         sum(r.assists) AS assists,
         sum(r.saves) AS saves,
         sum(r.clean_sheets) AS clean_sheets,
         sum(r.minutes) AS minutes
    RETURN p.player_name AS player,
           pos.name AS position,
           stat_sum      AS stat_value,
           total_points_sum AS total_points,
           goals,
           assists,
           saves,
           clean_sheets,
           minutes
    ORDER BY stat_value DESC
    LIMIT 10
    """

    return query, params


# ========== 2) TEAM FIXTURES FOR A SEASON ==========

def q_team_fixtures(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Example question:
    - "Show me the fixtures for Tottenham"
    - "Fixtures for Arsenal in 2022-23"
    - "Liverpool fixtures in 2022-23"
    """
    team_name = entities.get("team_name")
    season = entities.get("season")

    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"

    params: Dict[str, Any] = {}
    where_season = ""
    where_team = ""

    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name

    if team_name:
        # team can be either home or away
        where_team = "AND (home.name = $team_name OR away.name = $team_name)"
        params["team_name"] = team_name

    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (f)-[:HAS_HOME_TEAM]->(home:Team)
    MATCH (f)-[:HAS_AWAY_TEAM]->(away:Team)
    WHERE 1=1
      {where_season}
      {where_team}
    RETURN s.season_name    AS season,
           g.gw_number      AS gameweek,
           f.fixture_number AS fixture_number,
           f.kickoff_time   AS kickoff_time,
           home.name        AS home_team,
           away.name        AS away_team
    ORDER BY season, gameweek, kickoff_time
    LIMIT 20
    """

    return query, params



# ========== 3) BASIC PLAYER SEASON STATS (AGGREGATED) ==========

def q_player_season_stats(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Example:
    - "How many goals did Haaland score in 2022/23?"
    - "Show me Salah season stats in 2021-22"
    """
    player_name = entities.get("player_name")  # we'll fill this later via fuzzy match
    season = entities.get("season")
    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"

    params: Dict[str, Any] = {}
    where_player = ""
    where_season = ""

    if player_name:
        where_player = "AND toLower(p.player_name) CONTAINS toLower($player_name)"
        params["player_name"] = player_name

    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name

    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[r:PLAYED_IN]->(f)
    WHERE 1=1
      {where_player}
      {where_season}
    WITH p, s,
         sum(r.total_points)    AS total_points,
         sum(r.goals_scored)    AS goals,
         sum(r.assists)         AS assists,
         sum(r.minutes)         AS minutes,
         sum(r.clean_sheets)    AS clean_sheets,
         sum(r.goals_conceded)  AS goals_conceded,
         sum(r.saves)           AS saves,
         count(DISTINCT f)      AS games_played
    RETURN p.player_name    AS player,
           s.season_name    AS season,
           total_points,
           goals,
           assists,
           minutes,
           clean_sheets,
           goals_conceded,
           saves,
           games_played,
           round(toFloat(total_points) / CASE WHEN games_played > 0 THEN games_played ELSE 1 END * 10.0) / 10.0 AS points_per_game
    ORDER BY p.player_name, s.season_name DESC
    """

    return query, params


# ========== 4) CAPTAIN RECOMMENDATION FOR GAMEWEEK ==========

def q_captain_recommendation(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Example: "Best captain for gameweek 10 in 2022-23"
    Returns top 5 players by total_points in that gameweek
    """
    gameweek = entities.get("gameweek")
    season = entities.get("season")
    
    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"

    params: Dict[str, Any] = {}
    where_season = ""
    where_gameweek = ""

    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name

    if gameweek:
        where_gameweek = "AND g.gw_number = $gameweek"
        params["gameweek"] = gameweek

    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.total_points > 0
      {where_season}
      {where_gameweek}
    WITH p, pos,
         sum(r.total_points) AS total_points,
         sum(r.goals_scored) AS goals,
         sum(r.assists) AS assists,
         sum(r.minutes) AS minutes
    WHERE minutes > 60
    RETURN p.player_name AS player,
           pos.name AS position,
           total_points,
           goals,
           assists
    ORDER BY total_points DESC
    LIMIT 5
    """

    return query, params


# ========== 5) SQUAD BUILDER (OPTIMAL 15-PLAYER SQUAD) ==========

def q_squad_builder(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Build optimal 15-player squad using actual player values from CSV
    Selects top players by total points that fit within the budget
    """
    season = entities.get("season")
    budget = entities.get("budget") or 100
    
    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"

    params: Dict[str, Any] = {"budget": budget}
    where_season = ""

    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name

    # Value is already stored in millions in the database (converted in create_kg.py)
    # CSV has value in tenths (55 = £5.5m), but it's already divided by 10 when stored
    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.total_points IS NOT NULL 
      AND r.value IS NOT NULL
      {where_season}
    WITH p, pos,
         sum(r.total_points) AS total_points,
         sum(r.goals_scored) AS goals,
         sum(r.assists) AS assists,
         avg(r.value) AS avg_price_millions,
         count(DISTINCT f) AS games_played
    WHERE total_points > 30 
      AND games_played >= 10
      AND avg_price_millions IS NOT NULL
    
    WITH pos.name AS position,
         p.player_name AS player,
         total_points,
         goals,
         assists,
         round(avg_price_millions * 10.0) / 10.0 AS price,
         toFloat(total_points) / avg_price_millions AS value_ratio
    
    RETURN position, player, total_points, goals, assists, price, value_ratio
    ORDER BY position, total_points DESC
    """

    return query, params


# ========== 6) PLAYERS BY TEAM AND POSITION ==========

def q_players_by_team_and_position(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Example: "Which players played for Arsenal as midfielders?"
    """
    team_name = entities.get("team_name")
    position = entities.get("position")

    params: Dict[str, Any] = {}
    where_team = ""
    where_pos = ""

    if team_name:
        where_team = "AND (home.name = $team_name OR away.name = $team_name)"
        params["team_name"] = team_name

    if position:
        where_pos = "AND pos.name = $position"
        params["position"] = position

    query = f"""
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f:Fixture)
    MATCH (f)-[:HAS_HOME_TEAM]->(home:Team)
    MATCH (f)-[:HAS_AWAY_TEAM]->(away:Team)
    WHERE r.minutes > 0
      {where_team}
      {where_pos}
    WITH p, pos, 
         CASE WHEN home.name = $team_name THEN home.name ELSE away.name END AS team,
         sum(coalesce(r.total_points, 0)) AS total_points
    RETURN DISTINCT p.player_name AS player,
           team,
           pos.name      AS position,
           total_points
    ORDER BY total_points DESC
    LIMIT 20
    """

    return query, params



# ========== 7) PLAYER COMPARISON QUERY ==========

def q_player_comparison(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Compare two or more players' performance metrics
    Example: "Compare Salah and Haaland in 2022-23"
    """
    player_names = entities.get("player_names", [])  # List of player names
    season = entities.get("season")
    
    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"
    
    params: Dict[str, Any] = {"player_names": player_names}
    where_season = ""
    
    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name
    
    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE toLower(p.player_name) IN [name IN $player_names | toLower(name)]
      {where_season}
    WITH p, pos, s,
         sum(r.total_points) AS total_points,
         sum(r.goals_scored) AS goals,
         sum(r.assists) AS assists,
         sum(r.minutes) AS minutes,
         count(DISTINCT f) AS games_played
    RETURN p.player_name AS player,
           pos.name AS position,
           s.season_name AS season,
           total_points,
           goals,
           assists,
           minutes,
           games_played,
           round(toFloat(total_points) / CASE WHEN games_played > 0 THEN games_played ELSE 1 END * 10.0) / 10.0 AS points_per_game
    ORDER BY p.player_name, s.season_name DESC
    """
    
    return query, params


# ========== 8) FORM ANALYSIS (RECENT PERFORMANCE) ==========

def q_form_analysis(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Analyze recent form of players (last N gameweeks)
    Example: "Show me players in form in the last 5 gameweeks"
    """
    position = entities.get("position")
    season = entities.get("season")
    last_n_gameweeks = entities.get("last_n_gameweeks", 5)
    
    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"
    
    params: Dict[str, Any] = {"last_n": last_n_gameweeks}
    where_pos = ""
    where_season = ""
    
    if position:
        where_pos = "AND pos.name = $position"
        params["position"] = position
    
    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name
    
    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.total_points IS NOT NULL
      {where_pos}
      {where_season}
    WITH p, pos, g.gw_number AS gw, r.total_points AS pts
    ORDER BY gw DESC
    WITH p, pos, collect(pts)[0..$last_n] AS recent_points
    WHERE size(recent_points) >= 3
    WITH p, pos,
         reduce(sum = 0, x IN recent_points | sum + x) AS form_points,
         size(recent_points) AS games
    RETURN p.player_name AS player,
           pos.name AS position,
           form_points,
           games AS recent_games,
           round(toFloat(form_points) / games * 10.0) / 10.0 AS avg_points_per_game
    ORDER BY form_points DESC
    LIMIT 15
    """
    
    return query, params


# ========== 9) DIFFERENTIAL PICKS (LOW OWNERSHIP HIGH PERFORMANCE) ==========

def q_differential_picks(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Find high-performing players with relatively lower value (budget gems)
    Example: "Show me differential picks under 7m"
    """
    position = entities.get("position")
    season = entities.get("season")
    max_price = entities.get("max_price", 7.0)
    
    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"
    
    params: Dict[str, Any] = {"max_price": max_price}
    where_pos = ""
    where_season = ""
    
    if position:
        where_pos = "AND pos.name = $position"
        params["position"] = position
    
    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name
    
    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.total_points IS NOT NULL 
      AND r.value IS NOT NULL
      {where_pos}
      {where_season}
    WITH p, pos,
         sum(r.total_points) AS total_points,
         avg(r.value) AS avg_price,
         count(DISTINCT f) AS games_played
    WHERE total_points > 50 
      AND games_played >= 10
      AND avg_price <= $max_price
    RETURN p.player_name AS player,
           pos.name AS position,
           total_points,
           round(avg_price * 10.0) / 10.0 AS price,
           round(toFloat(total_points) / avg_price * 10.0) / 10.0 AS value_ratio
    ORDER BY value_ratio DESC
    LIMIT 10
    """
    
    return query, params


# ========== 10) BUDGET VALUE PLAYERS ==========

def q_budget_value_players(entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Find best value players within a specific price range
    Example: "Best midfielders under 6 million"
    """
    position = entities.get("position")
    season = entities.get("season")
    max_price = entities.get("max_price", 6.0)
    min_points = entities.get("min_points", 40)
    
    season_name = None
    if season is not None:
        season_name = f"{season}-{(season + 1) % 100:02d}"
    
    params: Dict[str, Any] = {
        "max_price": max_price,
        "min_points": min_points
    }
    where_pos = ""
    where_season = ""
    
    if position:
        where_pos = "AND pos.name = $position"
        params["position"] = position
    
    if season_name:
        where_season = "AND s.season_name = $season_name"
        params["season_name"] = season_name
    
    query = f"""
    MATCH (s:Season)-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.total_points IS NOT NULL 
      AND r.value IS NOT NULL
      {where_pos}
      {where_season}
    WITH p, pos,
         sum(r.total_points) AS total_points,
         sum(r.goals_scored) AS goals,
         sum(r.assists) AS assists,
         avg(r.value) AS avg_price,
         count(DISTINCT f) AS games_played
    WHERE total_points >= $min_points
      AND games_played >= 10
      AND avg_price <= $max_price
    RETURN p.player_name AS player,
           pos.name AS position,
           total_points,
           goals,
           assists,
           round(avg_price * 10.0) / 10.0 AS price,
           round(toFloat(total_points) / avg_price * 10.0) / 10.0 AS value_ratio
    ORDER BY value_ratio DESC
    LIMIT 10
    """
    
    return query, params


# ========== MASTER DISPATCHER ==========
# Routes user queries to the appropriate Cypher template from the 10 available

def build_baseline_query(intent: Intent, entities: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """
    Master dispatcher that routes queries to one of the 10 Cypher templates.
    
    10 Query Templates Available:
    1. q_top_players_by_stat - Best performers by any metric
    2. q_team_fixtures - Team fixture schedules
    3. q_player_season_stats - Individual player statistics
    4. q_captain_recommendation - Gameweek captain suggestions
    5. q_squad_builder - Optimal 15-player squad within budget
    6. q_players_by_team_and_position - Filtered player lists
    7. q_player_comparison - Multi-player comparisons
    8. q_form_analysis - Recent performance trends
    9. q_differential_picks - Budget-friendly high performers
    10. q_budget_value_players - Best value in price ranges
    
    Args:
        intent: Classified user intent
        entities: Extracted query parameters (season, position, team, etc.)
    
    Returns:
        Tuple of (cypher_query_string, query_parameters)
    """
    intent_value = intent.value if isinstance(intent, Intent) else intent

    # Route to appropriate query template
    if intent_value == "captain_query":
        return q_captain_recommendation(entities)

    if intent_value == "squad_builder":
        return q_squad_builder(entities)

    if intent_value == "player_recommendation":
        # Check if asking for value/differential picks
        if entities.get("max_price") or "value" in str(entities.get("context", "")).lower():
            if entities.get("max_price", 0) < 7:
                return q_differential_picks(entities)
            return q_budget_value_players(entities)
        # Check if asking for form
        if entities.get("last_n_gameweeks") or "form" in str(entities.get("context", "")).lower():
            return q_form_analysis(entities)
        return q_top_players_by_stat(entities)

    if intent_value == "fixture_query":
        return q_team_fixtures(entities)

    if intent_value == "player_performance":
        return q_player_season_stats(entities)

    if intent_value == "comparison_query":
        # Use comparison if multiple players specified
        if entities.get("player_names") and len(entities.get("player_names", [])) > 1:
            return q_player_comparison(entities)
        return q_player_season_stats(entities)

    if intent_value == "entity_search" or intent_value == "position_query":
        return q_players_by_team_and_position(entities)

    if intent_value == "team_query":
        return q_team_fixtures(entities)

    if intent_value == "gameweek_query":
        return q_top_players_by_stat(entities)

    if intent_value == "season_query":
        return q_top_players_by_stat(entities)

    # Final fallback
    return q_generic_player_list()