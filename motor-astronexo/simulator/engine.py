import random

class B2BClient:
    def __init__(self, name, price_sensitivity, trust_requirement, urgency_need, threshold=0.5):
        self.name = name
        # All traits are between 0.0 and 1.0
        self.price_sensitivity = price_sensitivity
        self.trust_requirement = trust_requirement
        self.urgency_need = urgency_need
        self.threshold = threshold

    def evaluate_message(self, message_features):
        """
        message_features is a dict with:
        - roi_focus (0.0 - 1.0)
        - trust_focus (0.0 - 1.0)
        - urgency_focus (0.0 - 1.0)
        - social_proof (0.0 - 1.0)
        """
        # Calculate alignment score based on client's specific needs
        roi_match = (1.0 - abs(self.price_sensitivity - message_features.get('roi_focus', 0.0)))
        
        # For high-ticket items, trust is extremely important
        trust_supplied = max(message_features.get('trust_focus', 0.0), message_features.get('social_proof', 0.0))
        trust_match = (1.0 - abs(self.trust_requirement - trust_supplied))
        
        urgency_match = (1.0 - abs(self.urgency_need - message_features.get('urgency_focus', 0.0)))
        
        # Base score is weighted towards trust since it's a 3000€ service
        base_score = (roi_match * 0.3) + (trust_match * 0.5) + (urgency_match * 0.2)
        
        # Add some noise (market unpredictability)
        noise = random.uniform(-0.1, 0.1)
        
        final_score = base_score + noise
        
        return final_score > self.threshold

class SimulatorEngine:
    def __init__(self):
        self.clients = []

    def generate_population(self, size=100):
        """Generate a diverse population of B2B clients for high-ticket services (3000€)."""
        self.clients = []
        for i in range(size):
            # High-ticket items generally require higher trust, but there's variation
            client = B2BClient(
                name=f"Client_{i}",
                # They care about ROI but varies
                price_sensitivity=random.uniform(0.4, 0.9),
                # They absolutely need high trust for a 3000€ purchase
                trust_requirement=random.uniform(0.7, 1.0),
                # Urgency can vary a lot
                urgency_need=random.uniform(0.1, 0.9),
                threshold=0.75 # High threshold to buy
            )
            self.clients.append(client)
        return self.clients

    def run_simulation(self, strategies):
        """
        strategies is a dict: { "Strategy_Name": { features... } }
        Returns a report with Win Rates.
        """
        report = {}
        for name, features in strategies.items():
            wins = 0
            for client in self.clients:
                if client.evaluate_message(features):
                    wins += 1
            win_rate = (wins / len(self.clients)) * 100 if self.clients else 0
            report[name] = win_rate
            
        return report
