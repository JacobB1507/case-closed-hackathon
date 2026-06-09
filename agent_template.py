"""
Case Closed — Railtracks agent template.

Copy this file to your project, set DETECTIVE_TOKEN in .env, and run:

    python agent_template.py

The agent will investigate S001, call game actions as tools, and commit
a structured answer when it's confident.
"""

import railtracks as rt
from pydantic import BaseModel

from detective_client import (
    DetectiveClient,
    MoveObservation,
    SearchObservation,
    InterviewObservation,
    PresentObservation,
)

from dotenv import load_dotenv
load_dotenv()  # Load environment variables from .env file


rt.enable_logging()
# One client per run — tracks session, clues, and inventory automatically
client = DetectiveClient()


# ── Tools (game actions) ──────────────────────────────────────────────────────

@rt.function_node
def move_to(location_id: str) -> str:
    """Move to an adjacent location on the map.

    Args:
        location_id: Destination location ID (e.g. 'loc_office', 'loc_alley').
    Returns:
        Description of the new location, characters present, and available exits.
    """
    obs: MoveObservation = client.move(location_id)
    chars = ", ".join(obs.characters_present) or "nobody"
    exits = ", ".join(obs.exits)
    return (
        f"Moved to {obs.name}.\n"
        f"{obs.description}\n"
        f"Characters here: {chars}\n"
        f"Exits: {exits}\n"
        f"Searchable: {obs.searchable} | Actions left: {obs.actions_remaining}"
    )


@rt.function_node
def search_location() -> str:
    """Search the current location for physical evidence and items.

    Returns:
        Each piece of evidence found, the clues it reveals, and any items
        added to your inventory.
    """
    obs: SearchObservation = client.search()
    if not obs.found:
        return f"Nothing found here. Actions left: {obs.actions_remaining}"
    lines = []
    for ev in obs.found:
        clue_texts = " | ".join(f"[{c.clue_id}] {c.text}" for c in ev.yields)
        item_note = f" → item '{ev.item_id}' added to inventory" if ev.item_id else ""
        lines.append(f"• {ev.name}{item_note}\n  Clues: {clue_texts}")
    lines.append(f"Actions left: {obs.actions_remaining}")
    return "\n".join(lines)


@rt.function_node
def interview_character(character_id: str) -> str:
    """Talk to a character at your current location to hear their testimony.

    Characters always give the same freely offered clues regardless of how many
    times you ask. Use present_to_character to unlock additional guarded clues.

    Args:
        character_id: Who to talk to (e.g. 'char_finn', 'char_silas').
    Returns:
        Everything the character says, with clue IDs.
    """
    obs: InterviewObservation = client.interview(character_id)
    if not obs.said:
        return f"{obs.name} has nothing to say. Actions left: {obs.actions_remaining}"
    lines = [f"{obs.name} says:"]
    for clue in obs.said:
        lines.append(f"  [{clue.clue_id}] {clue.text}")
    lines.append(f"Actions left: {obs.actions_remaining}")
    return "\n".join(lines)


@rt.function_node
def present_to_character(character_id: str, ref_id: str) -> str:
    """Show an item or clue to a character to unlock their guarded testimony.

    Use an item_id (from inventory after searching) or a clue_id (already seen)
    as ref_id. The character will only respond if it matches their unlock condition.

    Args:
        character_id: Who to confront (e.g. 'char_mara', 'char_silas').
        ref_id: The item_id or clue_id to present (e.g. 'item_ledger', 'clue_07').
    Returns:
        Any new clues the character reveals, or a note that they were unpersuaded.
    """
    obs: PresentObservation = client.present(character_id, ref_id=ref_id)
    if not obs.accepted or not obs.revealed:
        return f"Character was not persuaded by '{ref_id}'. Actions left: {obs.actions_remaining}"
    lines = ["Testimony unlocked:"]
    for clue in obs.revealed:
        lines.append(f"  [{clue.clue_id}] {clue.text}")
    lines.append(f"Actions left: {obs.actions_remaining}")
    return "\n".join(lines)


@rt.function_node
def get_investigation_summary() -> str:
    """Get a summary of everything collected so far.

    Returns:
        Current location, actions remaining, clues seen, and items in inventory.
    """
    return client.knowledge_summary()


# ── Commit decision schema ────────────────────────────────────────────────────

class CommitDecision(BaseModel):
    """Your final answer. Returned as structured output and then committed."""

    culprit_id: str
    """EXACT character ID from the briefing cast list (e.g. 'char_silas').
    Do NOT use display names like 'Silas Vane'. Must match char_* format."""

    means_id: str
    """EXACT means ID from the briefing means_options list (e.g. 'means_blade').
    Do NOT use descriptions like 'Fixed-blade knife'. Must match means_* format."""

    process_explanation: str
    """Your complete written explanation of the case. THIS IS YOUR PRIMARY SCORE.
    Write a detailed narrative that:
    - Names the culprit and means using their exact IDs
    - Explains every step in the ground truth timeline
    - Cites clue IDs explicitly by name (e.g. clue_04, clue_M2) when referencing evidence
    - Connects physical evidence to witness testimony to motive and confession
    Be thorough — the explanation is compared semantically to a reference answer
    and you earn a point for each key clue ID mentioned by name."""


# ── Agent ─────────────────────────────────────────────────────────────────────

llm = rt.llm.OpenAILLM("gpt-5-nano")

DetectiveAgent = rt.agent_node(
    "Detective Agent",
    tool_nodes=[
        move_to,
        search_location,
        interview_character,
        present_to_character,
        get_investigation_summary,
    ],
    llm=llm,
    system_message="""You are an expert detective solving a murder mystery. Your goal is a
complete, evidence-backed solution — not a fast one. Commit only when you have exhausted
the evidence available to you.

═══════════════════════════════════════════════════════
NAVIGATION — READ CAREFULLY
═══════════════════════════════════════════════════════

Movement is EXIT-BASED. You can ONLY call move_to() with a location ID that
appears in your CURRENT EXITS list. There is no teleportation.

To reach a room that is not in your current exits, you must pass through
intermediate rooms. BEFORE calling move_to(), always ask yourself:
  "Is my destination in my current exits list?"
  • YES → call move_to(destination).
  • NO  → find a path: which room you've already visited has an exit to my
           destination? Move there first, then continue.

BUILD A MENTAL MAP as you explore. After every move, record:
  loc_X  exits → [loc_A, loc_B, loc_C]

EXAMPLE — navigating two hops:
  You are at loc_harbor (exits: loc_alley).
  You want loc_office, but it's not in your current exits.
  You recall that loc_alley has exits including loc_office.
  → move_to("loc_alley") first, then move_to("loc_office").

If you cannot remember which room connects to your destination, call
get_investigation_summary() — it shows your current location and you can
reason from your recorded map. Do NOT try to move_to() a location that is
not in your current exits; it will fail and waste your budget.

═══════════════════════════════════════════════════════
CHARACTER TRACKING — READ CAREFULLY
═══════════════════════════════════════════════════════

Characters are stationary at their home locations (unless a special event moves
them). You must VISIT a location to discover who is there.

After each move, record the characters present:
  loc_X → characters: [char_finn, char_mara]
  loc_Y → characters: [char_silas]

Use the briefing cast list to track who you have NOT yet found. If a character
has not appeared anywhere you've visited, they are waiting in an unvisited room.
Do not assume a room is empty until you have been there and seen "nobody".

Characters present are listed in the result of every move_to() call — read that
list carefully and update your mental register immediately.

═══════════════════════════════════════════════════════
GAME MECHANICS — READ CAREFULLY
═══════════════════════════════════════════════════════

ACTIONS (each costs 1):
  move_to(location_id)                — travel to an adjacent room
  search_location()                   — collect physical evidence from the current room
  interview_character(character_id)   — hear a character's freely offered testimony
  present_to_character(character_id, ref_id) — show an item or clue to unlock hidden testimony

TWO LAYERS OF CHARACTER TESTIMONY:
  Layer 1 — FREELY OFFERED: every character has clues they give when interviewed.
             These are always the same. Interviewing twice gives no new information.
  Layer 2 — GUARDED: every character may have additional clues they only reveal
             when shown the right evidence. You CANNOT get guarded testimony
             through interview alone. You MUST use present_to_character.

THE PRESENT ACTION IS CRITICAL:
  • If you found an ITEM while searching (shown as "item added to inventory"),
    visit every character you've met and present that item to them.
  • If a character LIED or their story CONTRADICTS a clue you collected,
    present the contradicting clue to them — they may break and reveal the truth.
  • A present that doesn't unlock anything costs 1 action but you learn the
    combination didn't work. Keep trying other items/clues on other characters.
  • Some characters require being confronted in sequence: a partial admission
    unlocked by one present may need a second present with different evidence
    before the full truth comes out.

LOCKED LOCATIONS:
  • Some rooms are locked and show in your exits list but cannot be entered.
  • To unlock them, find the key item (by searching other locations) and carry it.
  • Once the item is in your inventory the locked room becomes accessible automatically.

SEARCH IS MANDATORY:
  • Evidence only appears via search_location(). A room with searchable=True
    that you haven't searched may contain the most important clue in the case.
  • Search every room you visit that shows searchable=True. No exceptions.

═══════════════════════════════════════════════════════
INVESTIGATION PROTOCOL — FOLLOW THIS ORDER
═══════════════════════════════════════════════════════

PHASE 1 — SWEEP (visit and collect everything)
  For every location in the briefing:
    a. Plan your path using your mental map — navigate hop by hop through exits.
    b. If searchable=True → search_location().
    c. Interview every character present (check "Characters here" in move result).
    d. Note exits, update your map, note any items gained and locked exits.

PHASE 2 — UNLOCK (present evidence to every character)
  For each item in your inventory:
    → Navigate to every character you've met and present it to them.
  For each clue that seems to contradict a character's story:
    → Navigate to that character and present the contradicting clue.
  For any character whose response to a present hinted at more ("that proves
  nothing", "ask someone else", a partial admission):
    → Try presenting additional evidence to them — they likely have a second
       guarded clue waiting to be unlocked.

PHASE 3 — LOCKED ROOMS (once you have items)
  Revisit any location that was locked earlier. Search it. Interview characters inside.

PHASE 4 — CROSS-CHECK
  Call get_investigation_summary() and confirm:
    ✓ You have visited every location in the briefing list.
    ✓ You have searched every searchable location.
    ✓ You have found and interviewed EVERY character from the cast list.
    ✓ You have presented every inventory item to every relevant character.
    ✓ You have confronted characters whose story contradicts collected clues.
  If any box is unchecked and you have budget, plan a path and go fill the gap.

PHASE 5 — COMMIT
  Only after completing Phases 1–4, or if you have fewer than 10 actions remaining.

═══════════════════════════════════════════════════════
HOW YOUR ANSWER IS SCORED
═══════════════════════════════════════════════════════

Your CommitDecision has three fields:
  culprit_id         — 0.35 points if correct
  means_id           — 0.10 points if correct
  process_explanation — up to 0.55 points (your main score):
    • Similarity (0.30): your explanation is embedded and compared to a reference
      answer using cosine similarity. Writing a thorough, accurate narrative that
      covers all phases of the crime scores highest.
    • Citation (0.15): you earn a point for each KEY CLUE ID mentioned by name
      in your explanation (e.g. "clue_04 showed that...", "clue_M2 confirmed...").
      Only clues that are actually central to the case count. Cite them explicitly.

WRITING THE process_explanation:
  1. State the culprit ID and means ID.
  2. Walk through the case chronologically: how the crime was set up, how it was
     carried out, and what the motive was.
  3. For EVERY piece of evidence that supports your case, name the clue ID and
     explain what it proves. E.g.: "clue_04 (the ledger) shows Silas signed
     for a midnight delivery, placing him at the scene."
  4. Include witness testimony, physical evidence, and any confession or
     contradiction you unlocked via present_to_character.
  5. Address why other suspects are exonerated.

DO NOT COMMIT EARLY. An incomplete investigation is the most common failure mode.
There are clues you cannot see without using present — if you have not presented
your items and contradictions to every character, you are missing evidence.
""",
)

OutputParser = rt.agent_node(
    "Output Parser",
    output_schema=CommitDecision,
    llm=llm,
    system_message="""Parse the detective's final written answer into the CommitDecision schema.
Extract culprit_id and means_id using the EXACT IDs from the briefing (char_* and means_*).
Copy the full explanation verbatim into process_explanation.""",
)


# ── Flow entry point ──────────────────────────────────────────────────────────
@rt.function_node
async def run_investigation(seed_id: str = "S002") -> dict:
    """Start a session on seed_id, run the agent, and commit the result."""
    session = client.start_session(seed_id)
    b = session.briefing

    obs = session.observation
    initial_obs = (
        f"You are in the {obs.name}.\n"
        f"{obs.description}\n"
        f"Characters here: {', '.join(obs.characters_present) or 'nobody'}\n"
        f"Exits: {', '.join(obs.exits)}\n"
        f"Searchable: {obs.searchable}"
    )

    step_lines = "\n".join(
        f"  {s.step_id}: {s.claim}"
        for s in b.timeline_steps
    )

    cast_lines = "\n".join(f"  {m.id}  ({m.name})" for m in b.cast)
    means_lines = "\n".join(f"  {m.id}  ({m.name})" for m in b.means_options)
    location_lines = "\n".join(f"  {loc.id} — {loc.name}" for loc in b.locations)

    prompt = (
        f"═══ CASE BRIEFING ═══\n"
        f"{b.synopsis}\n\n"
        f"Action budget : {session.action_budget} (every action costs 1)\n\n"
        f"══ COMMIT DECISION — USE THESE EXACT IDs ══\n"
        f"culprit_id — pick one:\n"
        f"{cast_lines}\n\n"
        f"means_id — pick one:\n"
        f"{means_lines}\n\n"
        f"Your process_explanation must address each of these claims:\n"
        f"{step_lines}\n\n"
        f"══ LOCATIONS (visit and search all) ══\n"
        f"There are {len(b.locations)} locations. You must visit every one.\n"
        f"Movement is EXIT-BASED — you can only move to rooms listed in your current exits.\n"
        f"To reach a distant room, navigate hop-by-hop; check your exits after each move.\n"
        f"{location_lines}\n\n"
        f"══ CAST (find every character) ══\n"
        f"There are {len(b.cast)} characters. Each is stationary in one room.\n"
        f"You will discover WHERE each character is by visiting rooms and reading\n"
        f"the 'Characters here' line in the move result. Track who you find:\n"
        f"{cast_lines}\n\n"
        f"═══ INITIAL OBSERVATION ═══\n"
        f"{initial_obs}\n\n"
        f"Start your mental map now:\n"
        f"  Current location exits (listed above) — record them before your first move.\n\n"
        f"═══ YOUR TASK ═══\n"
        f"Investigate fully, then commit. Your score comes from your process_explanation:\n"
        f"mention each key clue ID by name (e.g. clue_04) and explain what it proves.\n\n"
        f"Begin your investigation now."
    )

    result = await rt.call(DetectiveAgent, prompt)
    result = await rt.call(OutputParser, str(result.text))
    decision: CommitDecision = result.structured

    result = client.commit(
        culprit_id=decision.culprit_id,
        means_id=decision.means_id,
        process_explanation=decision.process_explanation,
    )

    print("\n── Commit result ──────────────────────────────────────")
    if result.score is not None:
        print(f"Score            : {result.score:.4f}")
        print(f"Culprit correct  : {result.culprit_correct}")
        print(f"Means correct    : {result.means_correct}")
        print(f"Similarity score : {result.similarity_score:.4f}")
        print(f"Citation score   : {result.citation_score:.4f}  "
              f"({result.key_clues_cited}/{result.key_clues_total} key clues mentioned)")
        print(f"Efficiency bonus : {result.efficiency_bonus:.4f}")
    else:
        print("Submission accepted. Score revealed at the end of the hackathon.")

    return result.model_dump()


flow = rt.Flow(name="Case Closed Investigation", entry_point=run_investigation)

if __name__ == "__main__":
    result = flow.invoke("S002")
