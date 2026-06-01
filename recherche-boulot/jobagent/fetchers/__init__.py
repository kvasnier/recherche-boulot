from jobagent.fetchers.ashby import AshbyFetcher
from jobagent.fetchers.generic_html import GenericHTMLFetcher
from jobagent.fetchers.greenhouse import GreenhouseFetcher
from jobagent.fetchers.lever import LeverFetcher
from jobagent.fetchers.linkedin_email import LinkedInEmailFetcher
from jobagent.fetchers.mbda import MBDACareersFetcher
from jobagent.fetchers.recruitee import RecruiteeFetcher
from jobagent.fetchers.rss import RSSFetcher
from jobagent.fetchers.smartrecruiters import SmartRecruitersFetcher
from jobagent.fetchers.teamtailor import TeamtailorFetcher
from jobagent.fetchers.thales import ThalesSitemapFetcher

FETCHER_REGISTRY = {
    "ashby": AshbyFetcher,
    "generic_html": GenericHTMLFetcher,
    "greenhouse": GreenhouseFetcher,
    "lever": LeverFetcher,
    "linkedin_email": LinkedInEmailFetcher,
    "mbda_careers": MBDACareersFetcher,
    "recruitee": RecruiteeFetcher,
    "rss": RSSFetcher,
    "smartrecruiters": SmartRecruitersFetcher,
    "teamtailor": TeamtailorFetcher,
    "thales_sitemap": ThalesSitemapFetcher,
}
