from jobagent.fetchers.ashby import _extract_app_data, _join_location
from jobagent.fetchers.greenhouse import _metadata_to_dict


def test_greenhouse_metadata_to_dict() -> None:
    payload = [
        {"name": "Remote?", "value": "Yes"},
        {"name": "Department", "value": "Strategy"},
        {"name": "Ignored", "value": None},
    ]
    assert _metadata_to_dict(payload) == {"Remote?": "Yes", "Department": "Strategy"}


def test_extract_app_data_from_ashby_html() -> None:
    html = """
    <html>
      <script>
        window.__appData = {"jobBoard":{"jobPostings":[{"id":"abc","title":"AI Strategist","locationName":"Paris","secondaryLocations":[{"locationName":"Remote"}]}]}};
      </script>
    </html>
    """
    payload = _extract_app_data(html)
    posting = payload["jobBoard"]["jobPostings"][0]
    assert posting["title"] == "AI Strategist"
    assert _join_location(posting) == "Paris / Remote"
