"""Concept-first RM creative routing. No network, paid services or publishing."""
from collections import Counter
TREATMENTS = {
    "product_3d": "3D product and object studio",
    "character_film": "Cinematic Animated Video Creator",
    "visual_metaphor": "Visual storytelling studio",
    "animated_infographic": "Motion design studio",
    "hybrid": "Hybrid creative studio",
    "editorial_carousel": "Editorial design studio",
    "real_footage": "Owner footage and edit studio",
    "owner_photography": "Owner photography",
    "screen_demo": "Evidence and screen demonstration studio",
}

def choose_creative(idea):
    """Select the concept-specific editorial decision; never default to characters."""
    d = idea.get("creative_direction")
    if not d:
        return {"treatment": "unclassified", "route": "creative_director_review",
                "character": False, "reason": "Compare at least two treatments first.",
                "offline_ready": False}
    preferred, alternative = d["preferred"], d["alternative"]
    if preferred == alternative or preferred not in TREATMENTS or alternative not in TREATMENTS:
        raise ValueError("Compare two distinct supported treatments")
    if not d.get("rationale"):
        raise ValueError("Creative direction needs a concept-specific reason")
    if preferred == "character_film" and not (d.get("character_adds_story") and d.get("character_action")):
        raise ValueError("Character film requires meaningful action and narrative value")
    if idea["format"] == "photo_essay" and preferred != "owner_photography":
        raise ValueError("Photo essay requires owner photography")
    if idea["format"] == "carousel" and preferred != "editorial_carousel":
        raise ValueError("Carousel requires editorial design; plan format changes explicitly")
    offline_ready = idea["format"] == "carousel" and preferred == "editorial_carousel"
    return {
        "treatment": preferred, "alternative": alternative, "reason": d["rationale"],
        "character": preferred == "character_film", "character_action": d.get("character_action", ""),
        "specialist": TREATMENTS[preferred], "evidence_required": bool(d.get("evidence_required")),
        "offline_ready": offline_ready,
        "route": "offline_carousel" if offline_ready else "specialist_production",
        "quality_gate": [
            "Preserve original RM logo, bottle green, paper, charcoal and Inter from brand.yml.",
            "Compare opening visual and narrative payoff with the alternative treatment.",
            "Use actual authorized footage or verified experiment outputs when required.",
            "Reject generic avatars, repetitive layouts, fake evidence and slideshow substitutes.",
            "For films verify actual motion, framing, native resolution, captions and audio.",
            "For explanatory Reels require natural beat-aligned spoken narration, with music subordinate; listen to the final mix and hold if unavailable. Music-only or silent exceptions require explicit owner approval.",
            "Apply editorial/MOTION_DIRECTION.md: purpose-led motion beats, eased reblocking, selective focus and readable transitions; avoid text/object overlap.",
            "Review representative beats and transitions at phone size; preserve approved originals and version any upgrade separately.",
            "Owner reviews actual media; no paid-service activation or automatic publication.",
        ],
    }

def routing_summary(posts):
    return dict(Counter(p["creative_decision"]["treatment"] for p in posts))
