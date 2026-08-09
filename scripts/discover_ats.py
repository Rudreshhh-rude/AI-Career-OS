import requests
import json
import urllib3
import concurrent.futures

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Indian Startups, Global Tech with India offices, AI/ML companies
candidates = [
    # Indian / heavily India presence
    "razorpay", "swiggy", "zomato", "meesho", "zepto", "flipkart", "paytm", "freshworks", "zoho", 
    "browserstack", "juspay", "zerodha", "phonepe", "cred", "groww", "curefit", "dream11", 
    "unacademy", "byjus", "ola", "cleartax", "bharatpe", "upstox", "urbancompany", "cars24",
    "mpl", "sharechat", "pine-labs", "pharmeasy", "udaan", "lendingkart", "rupeek", "dunzo",
    "lenskart", "nykaa", "policybazaar", "delhivery", "mindtickle", "postman", "inmobi",
    "glance", "amagi", "hasura", "darwinbox", "leadsquared", "chargebee", "zenoti",
    
    # Global Tech / AI / Remote / India presence
    "stripe", "plaid", "robinhood", "coinbase", "openai", "anthropic", "scaleai", "scale-ai", "scale",
    "huggingface", "databricks", "snowflake", "mongodb", "elastic", "figma", "canva", "vercel", 
    "netlify", "gitlab", "github", "dropbox", "box", "slack", "asana", "notion", "airtable", 
    "retool", "zapier", "discord", "reddit", "pinterest", "snap", "spotify", "uber", "lyft",
    "doordash", "instacart", "databricks", "hashicorp", "twilio", "okta", "cloudflare", "crowdstrike",
    "zscaler", "paloaltonetworks", "fortinet", "rubrik", "nutanix", "cohesity", "purestorage",
    
    # Embedded/Hardware/Robotics/AI
    "anduril", "skydio", "shieldai", "cruise", "waymo", "zoox", "aurora", "nuro", "pony-ai",
    "cerebras", "sambanova", "groq", "graphcore", "tenstorrent", "lightmatter", "astranis",
    "relativityspace", "rocketlab", "amperecomputing", "sifive", "rivian", "lucidmotors",
    "atherenergy", "olanelectric", "greyorange", "ideaforge", "pixxel", "agnikul", "skyroot"
]

ATS_TYPES = {
    "Lever": "https://api.lever.co/v0/postings/{}",
    "Greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs",
    "Ashby": "https://api.ashbyhq.com/posting-api/job-board/{}"
}

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept': 'application/json'
}

def analyze_company(company):
    results = []
    
    for ats, base_url in ATS_TYPES.items():
        url = base_url.format(company)
        try:
            res = requests.get(url, headers=headers, timeout=5, verify=False)
            if res.status_code == 200:
                data = res.json()
                
                jobs = []
                if ats == "Lever":
                    jobs = data
                elif ats == "Greenhouse":
                    jobs = data.get("jobs", [])
                elif ats == "Ashby":
                    jobs = data.get("jobs", [])
                
                if not jobs:
                    continue # Skip empty boards
                
                total_jobs = len(jobs)
                india_jobs = 0
                intern_jobs = 0
                tech_jobs = 0
                ece_jobs = 0
                
                for j in jobs:
                    title = ""
                    loc = ""
                    if ats == "Lever":
                        title = j.get("text", "").lower()
                        loc = j.get("categories", {}).get("location", "").lower()
                    elif ats == "Greenhouse":
                        title = j.get("title", "").lower()
                        loc = j.get("location", {}).get("name", "").lower()
                    elif ats == "Ashby":
                        title = j.get("title", "").lower()
                        loc = j.get("location", "").lower()
                        
                    if 'india' in loc or 'remote' in loc or 'bengaluru' in loc or 'bangalore' in loc or 'noida' in loc or 'hyderabad' in loc or 'pune' in loc or 'delhi' in loc or 'gurugram' in loc or 'gurgaon' in loc or 'chennai' in loc or 'mumbai' in loc:
                        india_jobs += 1
                        
                        if 'intern' in title or 'fresher' in title or 'college' in title or 'grad' in title or 'trainee' in title or 'entry' in title:
                            intern_jobs += 1
                        
                        if 'software' in title or 'ai ' in title or 'machine learning' in title or 'data' in title or 'developer' in title or 'engineer' in title:
                            tech_jobs += 1
                            
                        if 'embedded' in title or 'hardware' in title or 'firmware' in title or 'ece' in title or 'vlsi' in title or 'silicon' in title or 'soc ' in title or 'physical design' in title or 'rtl ' in title or 'asic' in title:
                            ece_jobs += 1
                
                # Check eligibility
                if india_jobs > 0 and (tech_jobs > 0 or ece_jobs > 0 or intern_jobs > 0):
                    results.append({
                        "Company": company,
                        "ATS": ats,
                        "Endpoint": url,
                        "Total Jobs": total_jobs,
                        "India Jobs": india_jobs,
                        "Internship/0-2 YOE": intern_jobs,
                        "AI/SWE": tech_jobs,
                        "ECE/Embedded": ece_jobs,
                        "Direct Apply": "Yes",
                        "Score": india_jobs + (intern_jobs * 5) + (ece_jobs * 3) + tech_jobs
                    })
        except Exception:
            pass # Silently skip errors (timeouts, connection issues)
            
    return results

if __name__ == '__main__':
    all_results = []
    
    # Process in parallel
    print(f"Testing {len(candidates)} candidates against 3 ATS platforms...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(analyze_company, c): c for c in candidates}
        for future in concurrent.futures.as_completed(futures):
            c = futures[future]
            try:
                r = future.result()
                if r:
                    all_results.extend(r)
            except Exception as e:
                pass
                
    # Sort by Score descending
    all_results.sort(key=lambda x: x["Score"], reverse=True)
    
    print("\n\n--- MARKDOWN TABLE ---")
    print("| Company | ATS | Endpoint | Total Jobs | India/Remote Jobs | Internship/Fresher | AI/SWE | ECE/Embedded | Direct Apply |")
    print("| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    
    for r in all_results:
        ep = f"`{r['Endpoint'].split('.com')[0]}.com`"
        print(f"| {r['Company']} | {r['ATS']} | {ep} | {r['Total Jobs']} | {r['India Jobs']} | {r['Internship/0-2 YOE']} | {r['AI/SWE']} | {r['ECE/Embedded']} | {r['Direct Apply']} |")
