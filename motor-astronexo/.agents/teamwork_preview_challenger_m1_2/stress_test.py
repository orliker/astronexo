import sys
import json
from pathlib import Path

# Add project root to sys.path to import expansion_marketing
project_dir = Path(r"C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo")
sys.path.append(str(project_dir))

from expansion_marketing import extraer_leads_gmaps

def run_stress_test():
    tests = [
        {"nicho": "dentistas", "ciudad": "Zaragoza", "max": 2, "desc": "Normal query"},
        {"nicho": "restaurante ñandú & café", "ciudad": "Málaga", "max": 2, "desc": "Special characters"},
        {"nicho": "asdfghjklqwerty", "ciudad": "AtlantisUnderwaterCity", "max": 2, "desc": "Gibberish / No results expected"},
        {"nicho": "a"*500, "ciudad": "b"*500, "max": 1, "desc": "Very long string to trigger error or truncation"}
    ]

    for t in tests:
        print(f"--- Running Test: {t['desc']} ---")
        print(f"Query: {t['nicho']} en {t['ciudad']}")
        try:
            leads = extraer_leads_gmaps(t['nicho'], t['ciudad'], t['max'])
            print(f"Result count: {len(leads)}")
            for l in leads:
                print(f" - {l.get('nombre')} | Tel: {l.get('telefono')} | Web: {l.get('web')}")
        except Exception as e:
            print(f"Exception caught: {e}")
        print("\n")

if __name__ == "__main__":
    run_stress_test()
