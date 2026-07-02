"""
Runs the Detective Agent across all 6 practice seeds and prints a
summary comparison table. Retries transient network/LLM errors.
"""

import time
from agent_template import flow

PRACTICE_SEEDS = ["S001", "S002", "S003", "S004", "S005", "S006"]
MAX_RETRIES = 2
RETRY_DELAY = 10  # seconds

results = []

for seed in PRACTICE_SEEDS:
    print(f"\n{'='*60}\nRunning seed: {seed}\n{'='*60}")
    start = time.time()
    last_error = None

    for attempt in range(1, MAX_RETRIES + 2):  # e.g. 1 try + 2 retries = 3 attempts
        try:
            result = flow.invoke(seed)
            elapsed = time.time() - start
            results.append({
                "seed": seed,
                "score": result.get("score"),
                "culprit_correct": result.get("culprit_correct"),
                "means_correct": result.get("means_correct"),
                "notes_score": result.get("notes_score"),
                "explanation_score": result.get("explanation_score"),
                "efficiency_score": result.get("efficiency_score"),
                "time_sec": round(elapsed, 1),
                "attempts": attempt,
            })
            break  # success, stop retrying
        except Exception as e:
            last_error = str(e)
            print(f"Attempt {attempt} failed for {seed}: {last_error[:200]}")
            if attempt <= MAX_RETRIES:
                print(f"Retrying in {RETRY_DELAY}s...")
                time.sleep(RETRY_DELAY)
    else:
        elapsed = time.time() - start
        results.append({"seed": seed, "score": None, "error": last_error, "time_sec": round(elapsed, 1)})

print("\n\n" + "=" * 90)
print("SUMMARY — ALL PRACTICE SEEDS")
print("=" * 90)
header = f"{'Seed':<6}{'Score':<9}{'Culprit':<9}{'Means':<8}{'Notes':<8}{'Expl':<8}{'Eff':<8}{'Time(s)':<8}"
print(header)
print("-" * len(header))

valid_scores = []
for r in results:
    if r.get("score") is None:
        print(f"{r['seed']:<6}{'ERROR':<9}{(r.get('error') or '')[:60]}")
        continue
    valid_scores.append(r["score"])
    print(
        f"{r['seed']:<6}{r['score']:<9.4f}{str(r['culprit_correct']):<9}"
        f"{str(r['means_correct']):<8}{r['notes_score']:<8.4f}"
        f"{r['explanation_score']:<8.4f}{r['efficiency_score']:<8.4f}{r['time_sec']:<8}"
    )

if valid_scores:
    print(f"\nAverage score across {len(valid_scores)} seeds: {sum(valid_scores)/len(valid_scores):.4f}")
    print(f"Min: {min(valid_scores):.4f}  Max: {max(valid_scores):.4f}")