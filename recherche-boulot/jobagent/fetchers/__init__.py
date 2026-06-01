from jobagent.fetchers.ashby import AshbyFetcher
from jobagent.fetchers.generic_html import GenericHTMLFetcher
from jobagent.fetchers.greenhouse import GreenhouseFetcher
from jobagent.fetchers.lever import LeverFetcher
from jobagent.fetchers.linkedin_email import LinkedInEmailFetcher
from jobagent.fetchers.rss import RSSFetcher

FETCHER_REGISTRY = {
    "ashby": AshbyFetcher,
    "generic_html": GenericHTMLFetcher,
    "greenhouse": GreenhouseFetcher,
    "lever": LeverFetcher,
    "linkedin_email": LinkedInEmailFetcher,
    "rss": RSSFetcher,
}
