"""
Smart budget optimizer: Pick best players first, fill gaps with budget options
"""

from typing import List, Dict, Any
import random


def optimize_squad_budget(
    all_players: List[Dict[str, Any]], 
    budget: float = 100.0
) -> Dict[str, List[Dict[str, Any]]]:
    """
    OPTIMIZED STRATEGY:
    Select the top players by total points that fit within the £100m budget
    Uses a greedy approach to maximize total points while respecting:
    - Budget constraint (£100m)
    - Position requirements (2 GK, 5 DEF, 5 MID, 3 FWD)
    
    Adds randomization to generate different squads each time while maintaining quality
    """
    
    print(f"\n{'='*70}")
    print(f"[OPTIMIZER] Starting with {len(all_players)} players, Budget: £{budget}m")
    print(f"{'='*70}")
    
    # Group players by position and sort by total points (highest first)
    players_by_position = {
        "GK": [],
        "DEF": [],
        "MID": [],
        "FWD": []
    }
    
    for player in all_players:
        pos = player.get("position")
        if pos in players_by_position:
            players_by_position[pos].append(player)
    
    # Sort by total_points (best performers first)
    for pos in players_by_position:
        players_by_position[pos].sort(
            key=lambda x: x.get("total_points", 0), 
            reverse=True
        )
    
    # Add randomization: select from top performers with some variation
    # Take top 60% of players by points, then shuffle for variety
    for pos in players_by_position:
        if len(players_by_position[pos]) > 5:
            # Keep top 60% of players to maintain quality
            top_percentage = int(len(players_by_position[pos]) * 0.6)
            top_players = players_by_position[pos][:top_percentage]
            # Shuffle to create variation
            random.shuffle(top_players)
            players_by_position[pos] = top_players
    
    print(f"\n[AVAILABLE PLAYERS (sorted by points)]")
    for pos, plist in players_by_position.items():
        print(f"  {pos}: {len(plist)} players")
        if plist:
            top = plist[0]
            print(f"    Top: {top.get('player')} ({top.get('total_points', 0)} pts, £{top.get('price')}m)")
    
    # Squad requirements
    requirements = {
        "GK": 2,
        "DEF": 5,
        "MID": 5,
        "FWD": 3
    }
    
    selected_squad = {
        "GK": [],
        "DEF": [],
        "MID": [],
        "FWD": []
    }
    
    remaining_budget = budget
    
    # ==========================================
    # GREEDY SELECTION: Pick top players by points that fit budget
    # ==========================================
    print(f"\n{'='*70}")
    print(f"[GREEDY SELECTION] Picking top players by points within budget...")
    print(f"{'='*70}")
    
    # First pass: Try to fill all positions greedily
    for position in ["GK", "DEF", "MID", "FWD"]:
        required_count = requirements[position]
        available = players_by_position[position]
        
        print(f"\n[{position}] Need {required_count} player(s)...")
        
        for player in available:
            if len(selected_squad[position]) >= required_count:
                break
            
            player_price = player.get("price", 0)
            player_points = player.get("total_points", 0)
            
            # Calculate how many more players we need after this one
            current_total = sum(len(selected_squad[p]) for p in selected_squad)
            slots_after_this = 15 - current_total - 1
            
            if slots_after_this <= 0:
                # This is the last player
                if player_price <= remaining_budget:
                    selected_squad[position].append(player)
                    remaining_budget -= player_price
                    print(f"  ✅ {player.get('player')} - {player_points} pts, £{player_price}m")
                    print(f"     Budget left: £{remaining_budget:.1f}m")
                else:
                    print(f"  ⚠️ Skipping {player.get('player')} (£{player_price}m) - exceeds budget")
                continue
            
            # Find the cheapest available players for remaining positions
            min_budget_for_remaining = 0.0
            temp_requirements = {}
            for pos_name, req_count in requirements.items():
                remaining_needed = req_count - len(selected_squad[pos_name])
                # Don't count current position if we're filling it now
                if pos_name == position:
                    remaining_needed -= 1
                if remaining_needed > 0:
                    temp_requirements[pos_name] = remaining_needed
            
            # For each remaining position, find cheapest players
            for pos_name, count_needed in temp_requirements.items():
                pos_players = players_by_position[pos_name]
                # Sort by price and get cheapest available
                cheapest_prices = sorted([p.get("price", 0) for p in pos_players])[:count_needed]
                if len(cheapest_prices) == count_needed:
                    min_budget_for_remaining += sum(cheapest_prices)
                else:
                    # Fallback: use estimate
                    min_budget_for_remaining += count_needed * 4.5
            
            # Check if we can afford this player and still fill remaining slots
            if player_price + min_budget_for_remaining <= remaining_budget:
                selected_squad[position].append(player)
                remaining_budget -= player_price
                print(f"  ✅ {player.get('player')} - {player_points} pts, £{player_price}m")
                print(f"     Budget left: £{remaining_budget:.1f}m")
            else:
                print(f"  ⚠️ Skipping {player.get('player')} (£{player_price}m) - would leave £{remaining_budget - player_price:.1f}m, need £{min_budget_for_remaining:.1f}m minimum for remaining {slots_after_this} slot(s)")
    
    # ==========================================
    # FALLBACK: Fill any remaining slots with cheapest available players
    # ==========================================
    total_selected = sum(len(selected_squad[pos]) for pos in selected_squad)
    if total_selected < 15:
        print(f"\n{'='*70}")
        print(f"[FALLBACK] Only {total_selected}/15 players selected. Filling gaps with budget players...")
        print(f"{'='*70}")
        
        for position in ["FWD", "MID", "DEF", "GK"]:  # Prioritize unfilled positions
            needed = requirements[position] - len(selected_squad[position])
            if needed > 0:
                print(f"\n[{position}] Need {needed} more player(s)...")
                # Sort by price (cheapest first)
                available = [p for p in players_by_position[position] 
                           if p not in selected_squad[position]]
                available.sort(key=lambda x: x.get("price", 999))
                
                for player in available:
                    if len(selected_squad[position]) >= requirements[position]:
                        break
                    
                    player_price = player.get("price", 0)
                    player_points = player.get("total_points", 0)
                    
                    if player_price <= remaining_budget:
                        selected_squad[position].append(player)
                        remaining_budget -= player_price
                        print(f"  ✅ {player.get('player')} - {player_points} pts, £{player_price}m (BUDGET PICK)")
                        print(f"     Budget left: £{remaining_budget:.1f}m")
                    else:
                        print(f"  ❌ Cannot afford {player.get('player')} (£{player_price}m) - budget exhausted")
    
    # ==========================================
    # FINAL SUMMARY
    # ==========================================
    total_selected = sum(len(selected_squad[pos]) for pos in selected_squad)
    total_cost = budget - remaining_budget
    total_points = sum(
        p.get("total_points", 0) 
        for pos in selected_squad 
        for p in selected_squad[pos]
    )
    
    print(f"\n{'='*70}")
    print(f"[FINAL SQUAD SUMMARY]")
    print(f"{'='*70}")
    print(f"  ✅ Players Selected: {total_selected}/15")
    print(f"  💰 Total Cost: £{total_cost:.1f}m / £{budget}m")
    print(f"  💵 Remaining Budget: £{remaining_budget:.1f}m")
    print(f"  ⚽ Total Points: {total_points}")
    print(f"\n  Formation (2-5-5-3):")
    
    for pos in ["GK", "DEF", "MID", "FWD"]:
        count = len(selected_squad[pos])
        req = requirements[pos]
        status = "✅" if count == req else "❌"
        pos_points = sum(p.get("total_points", 0) for p in selected_squad[pos])
        pos_cost = sum(p.get("price", 0) for p in selected_squad[pos])
        print(f"    {status} {pos}: {count}/{req} players | {pos_points} pts | £{pos_cost:.1f}m")
    
    if total_selected == 15 and total_cost <= budget:
        print(f"\n  🎉 SUCCESS! Complete 15-player squad within £{budget}m budget!")
    elif total_selected < 15:
        print(f"\n  ⚠️ WARNING: Only {total_selected} players selected (need 15)")
    elif total_cost > budget:
        print(f"\n  ⚠️ WARNING: Squad exceeds budget (£{total_cost:.1f}m > £{budget}m)")
    
    print(f"{'='*70}\n")
    
    return selected_squad


def format_squad_for_render(squad: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """
    Convert squad dict to UI format
    """
    result = []
    
    for position in ["GK", "DEF", "MID", "FWD"]:
        if position in squad and squad[position]:
            result.append({
                "position": position,
                "top_players": squad[position]
            })
    
    print(f"[FORMAT] Prepared {len(result)} position groups for rendering")
    return result