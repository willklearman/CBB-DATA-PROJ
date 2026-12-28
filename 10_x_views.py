"""Add up the views on every post on X. For now: see the numbers Buffer has."""
import importlib
from datetime import datetime, timezone
tweet = importlib.import_module("08_tweet")
channel = tweet.x_account(); print("NOW", datetime.now(timezone.utc))
def ask(what, q, **v):
    try: print(what, tweet.buffer(q, **v))
    except BaseException as e: print(what, "Error", repr(e)[:600])
for group in tweet.buffer("{ account { organizations { id } } }")["account"]["organizations"]:
    ask("POSTS", "query($in: PostsInput!) { posts(first: 50, input: $in) { edges { node { text externalLink sentAt metricsUpdatedAt metrics { type name value unit } } } pageInfo { hasNextPage endCursor } } }", **{"in": {"organizationId": group["id"], "filter": {"channelIds": [channel], "status": ["sent"]}}})
    ask("ALL", "query($in: AggregatedPostMetricsInput!) { aggregatedPostMetrics(input: $in) { metricsUpdatedAt metrics { type name value unit } } }", **{"in": {"organizationId": group["id"], "channelIds": [channel], "startDateTime": "2026-12-01T00:00:00.000Z", "endDateTime": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}})
