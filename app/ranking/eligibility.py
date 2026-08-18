import re
from datetime import datetime

def is_job_closed(job_title: str = "", description: str = "", url_status: str = "", deadline_str: str = "") -> bool:
    """
    Detects if a job is explicitly closed/expired based on title, description, url_status, or past deadline.
    Returns True ONLY if explicitly closed.
    Returns False if active or unknown (does NOT assume closed if unknown).
    """
    if url_status in ("closed", "expired", "404", "dead"):
        return True

    text = ((job_title or "") + " " + (description or "")).lower()

    closure_patterns = [
        r"\bapplications closed\b",
        r"\bapplication closed\b",
        r"\bposition closed\b",
        r"\bjob closed\b",
        r"\brequisition closed\b",
        r"\bno longer accepting applications\b",
        r"\bthis position is no longer available\b",
        r"\bapplications are no longer being accepted\b",
        r"\bjob listing has expired\b",
        r"\bposting expired\b",
        r"\brole has been filled\b",
    ]
    for pattern in closure_patterns:
        if re.search(pattern, text):
            return True

    # Explicit deadline check
    if deadline_str and deadline_str != "Unknown":
        match = re.search(r"\b(202[0-9])-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])\b", str(deadline_str))
        if match:
            try:
                deadline_dt = datetime.strptime(match.group(0), "%Y-%m-%d")
                if deadline_dt.date() < datetime.now().date():
                    return True
            except Exception:
                pass

    return False


def is_explicitly_non_india(location: str = "", text: str = "") -> bool:
    """
    Determines if a job is explicitly restricted to a non-India region or requires non-India work authorization.
    Returns True ONLY if explicitly ineligible for India candidates.
    Returns False for India, Remote-India, Remote-Global, Worldwide, or Unknown/blank locations.
    """
    loc = (location or "").lower()
    t = (text or "").lower()
    combined = loc + " " + t

    # 1. Explicit India / Indian Tech Hubs in Location -> NOT non-India (KEEP)
    if re.search(r"\bindia\b|\bbengaluru\b|\bbangalore\b|\bhyderabad\b|\bmumbai\b|\bpune\b|\bnoida\b|\bgurgaon\b|\bgurugram\b|\bchennai\b|\bkolkata\b|\bdelhi\b|\bncr\b", loc):
        return False

    # 2. Explicit non-India work authorization / citizenship restriction -> REJECT
    if re.search(r"\b(us citizen|green card|us work authorization required|authorized to work in the us|must reside in the us|must be located in the us|us-only|us only|remote \(us\)|remote us)\b", combined):
        return True

    # 3. Genuine job-level contradictory evidence -> KEEP
    # Must be explicitly about the role, not just the company. 
    # "open to candidates in india" overrides physical locations.
    if re.search(r"\bopen to candidates in india\b", combined):
        return False

    # 4. Explicit non-India geographic locations
    is_us = bool(re.search(r"\b(united states|us|usa|san francisco|new york|california|seattle|austin|boston|chicago|los angeles|denver|atlanta|dallas|houston|washington|dc|nc|tx|ca|ny)\b", loc))
    is_foreign_country = bool(re.search(r"\b(uk|united kingdom|london|germany|berlin|france|paris|canada|toronto|vancouver|australia|sydney|singapore|japan|tokyo|zürich|ch|mexico|amsterdam|dublin|hungary|budapest|ireland)\b", loc))
    
    is_remote_loc = bool(re.search(r"\bremote\b|\banywhere\b", loc))
    has_global_keywords = bool(re.search(r"\bworldwide\b|\bremote-global\b|\bwork from anywhere\b", combined))

    if is_us or is_foreign_country:
        if is_remote_loc and has_global_keywords:
            # E.g. "Remote - US" but description says "work from anywhere worldwide" -> Potentially India-eligible (Unknown)
            return False
        # Otherwise, physical job location restriction is authoritative.
        # "Company has offices in India" + "San Francisco" -> REJECT
        return True

    # 5. Generic Remote-Global / Worldwide / Anywhere -> NOT non-India (KEEP)
    if has_global_keywords or is_remote_loc:
        return False

    return False

