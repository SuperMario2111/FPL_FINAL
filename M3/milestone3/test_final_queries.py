# milestone3/test_final_queries.py
# milestone3/test_final_queries.py

from app.neo4j_client import Neo4jClient

SEASON_21_22 = "2021-22"
SEASON_22_23 = "2022-23"
client = Neo4jClient()


def run_and_print(title: str, question: str, query: str, params: dict):
    print("=" * 80)
    print(f"QUESTION: {question}")
    print(f"TITLE   : {title}")
    print("\nCypher Query:\n")
    print(query)
    print("\nParams:", params)

    # ✅ FIX: use the actual method your client exposes
    rows = client.run(query, params)

    print("\nQuery Result (first 5 rows):")
    if not rows:
        print("[]")
    else:
        for row in rows[:5]:
            # row is a neo4j.Record → make it readable
            print(dict(row))
    print("=" * 80)
    print()



def main():
    # 1) Top forwards in 2022/23 by total points
    q1 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position {name: 'FWD'})
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.total_points IS NOT NULL
    WITH p, sum(r.total_points) AS total_points
    RETURN p.player_name AS player,
           total_points
    ORDER BY total_points DESC
    LIMIT 10
    """
    p1 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q1 - Top forwards by total points (2022/23)",
        "Who are the top forwards in 2022/23 by total points?",
        q1,
        p1,
    )

    # 2) Fixtures for Arsenal in 2022/23
    q2 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (f)-[:HAS_HOME_TEAM]->(home:Team)
    MATCH (f)-[:HAS_AWAY_TEAM]->(away:Team)
    WHERE home.name = $team_name OR away.name = $team_name
    RETURN s.season_name    AS season,
           g.gw_number      AS gameweek,
           f.fixture_number AS fixture_number,
           f.kickoff_time   AS kickoff_time,
           home.name        AS home_team,
           away.name        AS away_team,
           f.team_h_score   AS home_score,
           f.team_a_score   AS away_score
    ORDER BY gameweek, kickoff_time
    LIMIT 20
    """
    p2 = {"season_name": SEASON_22_23, "team_name": "Arsenal"}

    run_and_print(
        "Q2 - Arsenal fixtures (2022/23)",
        "Show me all Arsenal fixtures in the 2022/23 season.",
        q2,
        p2,
    )

    # 3) Haaland goals in 2022/23
    q3 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[r:PLAYED_IN]->(f)
    WHERE toLower(p.player_name) CONTAINS 'haaland'
    WITH p, s,
         sum(coalesce(r.goals_scored, 0)) AS goals,
         sum(coalesce(r.assists, 0))      AS assists,
         sum(coalesce(r.minutes, 0))      AS minutes,
         sum(coalesce(r.total_points, 0)) AS total_points
    RETURN p.player_name AS player,
           s.season_name AS season,
           goals,
           assists,
           minutes,
           total_points
    ORDER BY season DESC
    """
    p3 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q3 - Haaland goals (2022/23)",
        "How many goals did Haaland score during the 2022/23 season?",
        q3,
        p3,
    )

    # 4) Arsenal midfielders in 2022/23
    q4 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position {name: 'MID'})
    MATCH (p)-[r:PLAYED_IN]->(f)-[:HAS_HOME_TEAM|HAS_AWAY_TEAM]->(t:Team)
    WHERE t.name = $team_name
    WITH p, t, pos, sum(coalesce(r.total_points, 0)) AS total_points,
         count(DISTINCT f) AS matches
    RETURN p.player_name AS player,
           t.name        AS team,
           pos.name      AS position,
           matches,
           total_points
    ORDER BY total_points DESC
    """
    p4 = {"season_name": SEASON_22_23, "team_name": "Arsenal"}

    run_and_print(
        "Q4 - Arsenal midfielders (2022/23)",
        "List all Arsenal midfielders who played during the 2022/23 season.",
        q4,
        p4,
    )

    # 5) Team with most goals scored in 2022/23
    q5 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (f)-[:HAS_HOME_TEAM]->(home:Team)
    MATCH (f)-[:HAS_AWAY_TEAM]->(away:Team)
    WITH
      [{team: home, goals: coalesce(f.team_h_score, 0)},
       {team: away, goals: coalesce(f.team_a_score, 0)}] AS rows
    UNWIND rows AS r
    WITH r.team AS team, sum(r.goals) AS total_goals
    RETURN team.name AS team,
           total_goals
    ORDER BY total_goals DESC
    LIMIT 5
    """
    p5 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q5 - Team with most goals (2022/23)",
        "Which Premier League team scored the most goals in 2022/23?",
        q5,
        p5,
    )

    # 6) Defender with most clean sheets in 2022/23
    q6 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position {name: 'DEF'})
    MATCH (p)-[r:PLAYED_IN]->(f)
    WITH p,
         sum(coalesce(r.clean_sheets, 0))   AS clean_sheets,
         sum(coalesce(r.total_points, 0))   AS total_points,
         sum(coalesce(r.minutes, 0))        AS minutes
    RETURN p.player_name AS player,
           clean_sheets,
           minutes,
           total_points
    ORDER BY clean_sheets DESC, total_points DESC
    LIMIT 10
    """
    p6 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q6 - Defenders by clean sheets (2022/23)",
        "Which defender kept the most clean sheets in the 2022/23 season?",
        q6,
        p6,
    )

    # 7) GK with most saves in last 5 GWs of 2022/23
    q7 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(g:Gameweek)
    WITH s, max(g.gw_number) AS max_gw
    MATCH (s)-[:HAS_GW]->(g:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    WHERE g.gw_number > max_gw - 5
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position {name: 'GK'})
    MATCH (p)-[r:PLAYED_IN]->(f)
    WITH p,
         sum(coalesce(r.saves, 0))   AS total_saves,
         sum(coalesce(r.minutes, 0)) AS minutes
    RETURN p.player_name AS player,
           total_saves,
           minutes
    ORDER BY total_saves DESC
    LIMIT 10
    """
    p7 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q7 - Goalkeepers saves last 5 GWs (2022/23)",
        "Which goalkeeper recorded the most saves in the last 5 gameweeks of 2022/23?",
        q7,
        p7,
    )

    # 8) Team with fewest goals conceded in 2022/23
    q8 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (f)-[:HAS_HOME_TEAM]->(home:Team)
    MATCH (f)-[:HAS_AWAY_TEAM]->(away:Team)
    WITH
      [{team: home, conceded: coalesce(f.team_a_score, 0)},
       {team: away, conceded: coalesce(f.team_h_score, 0)}] AS rows
    UNWIND rows AS r
    WITH r.team AS team, sum(r.conceded) AS goals_conceded
    RETURN team.name AS team,
           goals_conceded
    ORDER BY goals_conceded ASC
    LIMIT 5
    """
    p8 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q8 - Best defense (fewest conceded, 2022/23)",
        "Which team had the strongest defense (fewest goals conceded) in 2022/23?",
        q8,
        p8,
    )

      # 9) Compare Salah vs Son in 2022/23
    q9 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[r:PLAYED_IN]->(f)
    WHERE toLower(p.player_name) IN ['mohamed salah', 'son heung-min']
    WITH p, s,
         sum(coalesce(r.total_points, 0)) AS total_points,
         sum(coalesce(r.goals_scored, 0)) AS goals,
         sum(coalesce(r.assists, 0))      AS assists,
         sum(coalesce(r.minutes, 0))      AS minutes
    RETURN p.player_name AS player,
           s.season_name AS season,
           total_points,
           goals,
           assists,
           minutes
    ORDER BY player
    """
    p9 = {"season_name": SEASON_22_23}


    run_and_print(
        "Q9 - Salah vs Son comparison (2022/23)",
        "Compare Salah and Son in the 2022/23 season: goals, assists, minutes played.",
        q9,
        p9,
    )

      # 10) Forwards with highest goal threat in 2022/23
    q10 = """
    MATCH (s:Season {season_name: $season_name})-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position {name: 'FWD'})
    MATCH (p)-[r:PLAYED_IN]->(f)
    WITH p,
         sum(coalesce(toFloat(r.threat), 0))       AS total_threat,
         sum(coalesce(r.minutes, 0))               AS minutes,
         sum(coalesce(r.total_points, 0))          AS total_points
    WHERE minutes > 0
    RETURN p.player_name AS player,
           total_threat,
           minutes,
           total_points
    ORDER BY total_threat DESC
    LIMIT 5
    """
    p10 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q10 - Forwards with highest goal threat (2022/23)",
        "Who are the top 5 forwards by total goal threat in the 2022/23 season?",
        q10,
        p10,
    )

    # 11) Squad Builder Test - Best squad with 100m budget
    q11 = """
    MATCH (s:Season)-[:HAS_GW]->(:Gameweek)-[:HAS_FIXTURE]->(f:Fixture)
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    MATCH (p)-[r:PLAYED_IN]->(f)
    WHERE r.total_points IS NOT NULL
      AND p.now_cost IS NOT NULL
      AND p.now_cost > 0
      AND s.season_name = $season_name
    WITH p, pos,
         sum(r.total_points) AS total_points,
         sum(r.goals_scored) AS goals,
         sum(r.assists) AS assists,
         toFloat(p.now_cost) / 10.0 AS price,
         toFloat(sum(r.total_points)) / (toFloat(p.now_cost) / 10.0) AS value_ratio
    WHERE total_points > 20
    WITH pos.name AS position, p.player_name AS player, total_points, goals, assists, price, value_ratio
    ORDER BY position, value_ratio DESC
    WITH position, 
         collect({
           player: player,
           total_points: total_points,
           goals: goals,
           assists: assists,
           price: price,
           value: value_ratio
         }) AS all_players
    RETURN position,
           CASE position
             WHEN 'GK' THEN all_players[0..2]
             WHEN 'DEF' THEN all_players[0..5]
             WHEN 'MID' THEN all_players[0..5]
             WHEN 'FWD' THEN all_players[0..3]
             ELSE all_players[0..2]
           END AS top_players
    """
    p11 = {"season_name": SEASON_22_23}

    run_and_print(
        "Q11 - Squad Builder (100m budget, 2022/23)",
        "Build me the best squad with 100m budget for 2022-23",
        q11,
        p11,
    )

if __name__ == "__main__":
    try:
        main()
    finally:
        client.close()

