from app.intents import classify_intent
from app.entities import extract_entities

examples = [
    'Recommend me a team for GW10 with the best midfielders from Liverpool and Arsenal',
    'Top forwards in 2023 by total points',
    'Show me the fixtures for Tottenham in the next gameweeks',
    'Compare Salah vs Son for this season',
    'How many goals did Haaland score in 2022/23?',
]

for q in examples:
    intent = classify_intent(q)
    ents = extract_entities(q)
    print('Q:', q)
    print('  Intent :', intent)
    print('  Ents   :', ents)
    print('-' * 60)