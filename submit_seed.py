"""
Runs a single scored seed (H001-H005) and commits for real.
Usage: py submit_seed.py H001
"""
import sys
from agent_template import flow

if __name__ == "__main__":
    seed_id = sys.argv[1] if len(sys.argv) > 1 else "H001"
    print(f"\n{'='*60}\nSUBMITTING SEED: {seed_id}\n{'='*60}\n")
    result = flow.invoke(seed_id)
    print("\n\nFull result object:")
    print(result)