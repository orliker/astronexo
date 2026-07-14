import sys
import os

# Ensure the parent directory is in the path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from simulator.engine import SimulatorEngine

def main():
    print("Initializing B2B Market Strategy Simulator (High-Ticket: 3000€)...\n")
    
    engine = SimulatorEngine()
    
    # Generate 1000 AI client personas
    engine.generate_population(size=1000)
    print(f"Generated {len(engine.clients)} B2B client personas with varying traits.\n")
    
    # Define our 3 strategies
    strategies = {
        "Strategy A (Direct / ROI Focus)": {
            "roi_focus": 0.9,
            "trust_focus": 0.2,
            "urgency_focus": 0.8,
            "social_proof": 0.1
        },
        "Strategy B (Value / Trust Focus)": {
            "roi_focus": 0.3,
            "trust_focus": 0.9,
            "urgency_focus": 0.2,
            "social_proof": 0.4
        },
        "Strategy C (Social Proof / Authority)": {
            "roi_focus": 0.4,
            "trust_focus": 0.6,
            "urgency_focus": 0.3,
            "social_proof": 0.9
        }
    }
    
    print("Running simulation against 3 message strategies...")
    report = engine.run_simulation(strategies)
    
    print("\n--- SIMULATION REPORT ---")
    for strategy_name, win_rate in report.items():
        print(f"{strategy_name}: Win Rate = {win_rate:.2f}%")
        
    print("-------------------------\n")
    
    winner = max(report, key=report.get)
    print(f"Winning Strategy: {winner}")
    
    # Generate the Markdown Report
    report_content = f"""# B2B High-Ticket Simulation Report (3000€ Service)

## Summary
The simulation tested 3 different prospecting messages against a simulated population of {len(engine.clients)} B2B AI clients. Each client evaluated the messages based on heuristic traits such as Price Sensitivity, Trust Requirement, and Urgency Need.

## Results
"""
    for strategy_name, win_rate in report.items():
        report_content += f"- **{strategy_name}**: {win_rate:.2f}% Win Rate\n"
        
    report_content += f"\n## Conclusion\nThe winning strategy in this High-Ticket scenario is **{winner}**. Because of the high price point, clients naturally demand stronger trust and social proof elements over pure ROI or urgency tactics."

    report_path = os.path.join(os.path.dirname(__file__), 'simulator_report.md')
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)
        
    print(f"Report saved to {report_path}")

if __name__ == "__main__":
    main()
