import os


DURATION_WEIGHT = float(os.getenv("ZOOP_SCORE_DURATION_WEIGHT", "0.6"))
DISTANCE_WEIGHT = float(os.getenv("ZOOP_SCORE_DISTANCE_WEIGHT", "0.4"))


def score_and_rank_routes(routes: list[dict]) -> list[dict]:
    """
    Takes a list of parsed route dicts (each with total_distance_meters and
    total_duration_seconds) and returns them sorted best-first, with 'score'
    and 'score_breakdown' fields added.

    Uses min-max normalization within the candidate set so that the best
    available route always scores close to 1.0.
    """
    if not routes:
        return routes

    if len(routes) == 1:
        routes[0]["score"] = 1.0
        routes[0]["score_breakdown"] = {
            "duration_weight": DURATION_WEIGHT,
            "distance_weight": DISTANCE_WEIGHT,
            "normalized_duration": 1.0,
            "normalized_distance": 1.0,
        }
        return routes

    durations = [r["total_duration_seconds"] for r in routes]
    distances = [r["total_distance_meters"] for r in routes]

    min_dur, max_dur = min(durations), max(durations)
    min_dist, max_dist = min(distances), max(distances)

    for route in routes:
        # Invert: shorter = higher score
        norm_dur = (
            (max_dur - route["total_duration_seconds"]) / (max_dur - min_dur)
            if max_dur != min_dur else 0.5
        )
        norm_dist = (
            (max_dist - route["total_distance_meters"]) / (max_dist - min_dist)
            if max_dist != min_dist else 0.5
        )
        score = DURATION_WEIGHT * norm_dur + DISTANCE_WEIGHT * norm_dist
        route["score"] = round(score, 4)
        route["score_breakdown"] = {
            "duration_weight": DURATION_WEIGHT,
            "distance_weight": DISTANCE_WEIGHT,
            "normalized_duration": round(norm_dur, 4),
            "normalized_distance": round(norm_dist, 4),
        }

    return sorted(routes, key=lambda r: r["score"], reverse=True)
