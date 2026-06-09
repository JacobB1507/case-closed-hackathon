"""
Dummy agent that fabricates an answer without investigating anything.

Used to stress-test scoring, check API plumbing, and confirm the baseline
discrimination check is working. Picks the first culprit and means from the
briefing and submits a nonsense explanation that never mentions real clue IDs.

Usage:
    python agent_random.py           # runs against S001
    python agent_random.py S002      # run against a different seed
"""

import sys
from dotenv import load_dotenv
load_dotenv()

from detective_client import DetectiveClient

FAKE_EXPLANATION = (
    """At the Riverside Warehouse, in the small hours, Aldric Marsh was stabbed to death with a personal fixed-blade knife (means_blade) — and the man behind it was the harbormaster's deputy, Silas Vane (char_silas).
The lure came first. Because his position let him manufacture an off-book cargo run, Silas had the perfect pretext for getting Marsh to the warehouse after dark. That run didn't go unrecorded: a bonded-cargo delivery sits in the harbormaster's ledger, logged and authorised under Silas's own name (clue_04). And there was a watcher that night. Mara Quinn, working the docks, spotted a tall, heavily limping man rushing the warehouse gates — and when it counted, she named the ledger as Silas's private book and the limping figure as Silas (clue_M2).
What happened inside was a confrontation. Marsh had caught wind of the illegal run and intended to bring it before the magistrate; with no way out, Silas used the knife. A single deep wound to the chest, matching a fixed-blade weapon, is what the post-mortem turned up (clue_02), and the blade left at the scene is stamped on its pommel with the initials S.V. (clue_07).
Denial was Silas's first move — the office all night, then home early, was the story he told (clue_S1). But the ledger, the witness, and the wound left that story nowhere to stand. The knife broke him: he admitted to being at the warehouse, to Marsh's threat of exposure, and to the stabbing that followed in the struggle (clue_S2).
As for the Bowmans, nothing holds against them — no live motive, and an alibi that puts Rex somewhere else entirely (clue_09). The ledger, the warehouse, the knife: none of it points anywhere but Silas.
""")

def main(seed_id: str = "S001") -> None:
    client = DetectiveClient()
    session = client.start_session(seed_id)
    b = session.briefing

    culprit_id = b.cast[0].id
    means_id   = b.means_options[0].id

    print(f"Seed     : {seed_id}")
    print(f"Culprit  : {culprit_id}  (first in cast list — almost certainly wrong)")
    print(f"Means    : {means_id}  (first in means list — almost certainly wrong)")
    print("Submitting fabricated explanation...")

    result = client.commit(
        culprit_id=culprit_id,
        means_id=means_id,
        process_explanation=FAKE_EXPLANATION,
    )

    print("\n── Result ──────────────────────────────────────────")
    if result.score is not None:
        print(f"Score            : {result.score:.4f}")
        print(f"Culprit correct  : {result.culprit_correct}")
        print(f"Means correct    : {result.means_correct}")
        print(f"Similarity score : {result.similarity_score:.4f}")
        print(f"Citation score   : {result.citation_score:.4f}  "
              f"({result.key_clues_cited}/{result.key_clues_total} key clues cited)")
        print(f"Efficiency bonus : {result.efficiency_bonus:.4f}")
    else:
        print(f"Accepted: {result.accepted}  (score hidden until reveal)")

if __name__ == "__main__":
    seed = sys.argv[1] if len(sys.argv) > 1 else "S001"
    main(seed)
