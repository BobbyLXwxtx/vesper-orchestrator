"""$0 growth policies — no paid ads, draft-first, approved channels only."""

from __future__ import annotations

from .models import Channel, ContentKind

MAX_DAILY_SPEND_CENTS = 0

ALLOWED_CHANNELS = {
    Channel.linkedin,
    Channel.x,
    Channel.reddit,
    Channel.medium,
    Channel.quora,
    Channel.email,
    Channel.blog,
    Channel.community,
}

AUTO_PUBLISH_CHANNELS: set[Channel] = set()

APPROVED_OUTREACH_FORMULAS = {
    "pain_solution_proof_call",
    "problem_agitate_solve",
    "observation_value_ask",
}

CONTENT_FLYWHEEL: dict[ContentKind, list[ContentKind]] = {
    ContentKind.blog_article: [
        ContentKind.linkedin_post,
        ContentKind.x_thread,
        ContentKind.reddit_post,
        ContentKind.video_script,
    ],
    ContentKind.case_study: [
        ContentKind.linkedin_post,
        ContentKind.email_outreach,
    ],
}


def channel_allowed(channel: Channel) -> bool:
    return channel in ALLOWED_CHANNELS


def may_auto_publish(channel: Channel) -> bool:
    return channel in AUTO_PUBLISH_CHANNELS


def spend_allowed(cents: int) -> bool:
    return cents <= MAX_DAILY_SPEND_CENTS
