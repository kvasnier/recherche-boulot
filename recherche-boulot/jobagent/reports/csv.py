from __future__ import annotations

import csv
import io

from jobagent.models import JobPosting


def render_csv(jobs: list[JobPosting]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "title",
            "company",
            "location",
            "url",
            "fit_score",
            "recommendation",
            "category",
            "fit_reasons",
            "red_flags",
            "suggested_application_angle",
        ]
    )
    for job in jobs:
        writer.writerow(
            [
                job.title,
                job.company,
                job.location or "",
                job.url,
                job.fit_score or "",
                job.recommendation.value if job.recommendation else "",
                job.category or "",
                " | ".join(job.fit_reasons),
                " | ".join(job.red_flags),
                job.suggested_application_angle or "",
            ]
        )
    return buffer.getvalue()
