from __future__ import annotations

from html import escape

from jobagent.models import JobPosting


def render_html(jobs: list[JobPosting]) -> str:
    rows = []
    for job in jobs:
        rows.append(
            "<tr>"
            f"<td>{escape(job.title)}</td>"
            f"<td>{escape(job.company)}</td>"
            f"<td>{escape(job.location or '')}</td>"
            f"<td>{escape(str(job.fit_score or ''))}</td>"
            f"<td>{escape(job.recommendation.value if job.recommendation else '')}</td>"
            f"<td><a href=\"{escape(job.url)}\">link</a></td>"
            "</tr>"
        )
    return (
        "<html><head><meta charset='utf-8'><title>Job Search Report</title></head><body>"
        "<h1>Job Search Report</h1>"
        "<table border='1' cellspacing='0' cellpadding='6'>"
        "<thead><tr><th>Title</th><th>Company</th><th>Location</th><th>Score</th>"
        "<th>Recommendation</th><th>URL</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></body></html>"
    )
