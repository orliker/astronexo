import sys
import os

# Add the project dir to path so we can import expansion_marketing
project_dir = r"C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo"
sys.path.insert(0, project_dir)

from expansion_marketing import extraer_leads_gmaps

def run_test(name, nicho, ciudad):
    print(f"\n--- Running Test: {name} ---")
    try:
        leads = extraer_leads_gmaps(nicho, ciudad, max_resultados=2)
        print(f"Result length: {len(leads)}")
        if leads:
            print("First lead:", leads[0].get("nombre", "NO NAME"))
        else:
            print("No leads extracted.")
    except Exception as e:
        print(f"Exception during extraction: {e}")

if __name__ == "__main__":
    print("Starting adversarial tests...")
    # Test 1: Empty strings
    run_test("Empty strings", "", "")
    
    # Test 2: Strange characters that might break URLs
    run_test("Special chars", "Cafés y Restaurantes #!&*()", "Madrid %20 ?q=foo")
    
    # Test 3: Null bytes or non-printable (though python strings handle them, URLs might crash)
    run_test("Null bytes", "B2B\0Leads", "City\x01\x02")
    
    # Test 4: Extremely long query
    run_test("Long query", "Software " * 500, "City " * 500)
    
    print("\nAdversarial tests completed.")
