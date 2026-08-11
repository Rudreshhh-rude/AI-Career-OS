import re
import functools

@functools.lru_cache(maxsize=1024)
def normalize_company_name(name: str) -> str:
    """
    Normalizes a company name into a standard slug.
    Removes common suffixes like Inc., LLC, Corp, etc.
    """
    if not name:
        return ""
        
    name = name.lower()
    
    # Remove common suffixes
    suffixes = [r"\binc\b\.?", r"\bllc\b\.?", r"\bcorp\b\.?", r"\bcorporation\b", r"\bltd\b\.?", r"\blimited\b", r"\bresearch\b"]
    for suffix in suffixes:
        name = re.sub(suffix, "", name)
        
    # Remove all non-alphanumeric characters
    name = re.sub(r"[^a-z0-9]", "", name)
    
    return name

@functools.lru_cache(maxsize=1024)
def normalize_title(title: str) -> str:
    """
    Normalizes a job title for robust semantic deduplication.
    Lowercases, removes trailing punctuation/symbols (-, :, |, /), and collapses whitespace.
    """
    if not title:
        return ""
    title = title.lower()
    # Strip leading/trailing non-alphanumeric chars (dashes, colons, pipes, slashes)
    title = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", title)
    # Collapse multiple punctuation separators into a single clean space
    title = re.sub(r"[\s\-_:|\/]+", " ", title).strip()
    return title

def sanitize_for_prompt(text: str) -> str:
    """Removes potential XML injection tags from untrusted user input."""
    if not text:
        return ""
    text = text.replace("<untrusted_job_description>", "")
    text = text.replace("</untrusted_job_description>", "")
    return text

def clean_url(url: str) -> str:
    """Removes tracking parameters, trailing slashes, and normalizes URLs."""
    from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
    if not url:
        return ""
    
    url = url.strip()
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    
    # Parameters to remove
    to_remove = ["gh_src", "gh_jid", "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "ref", "refid", "source", "_kx", "trk", "s"]
    
    for param in to_remove:
        qs.pop(param, None)
        
    new_query = urlencode(qs, doseq=True)
    path = parsed.path.rstrip("/") if len(parsed.path) > 1 else parsed.path
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, parsed.params, new_query, parsed.fragment))
