import requests
import json
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/html, application/xhtml+xml, application/xml;q=0.9, */*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9'
}

endpoints = {
    "Instahyre (HTML)": "https://www.instahyre.com/jobs-for-fresher/",
    "Hirist (API)": "https://www.hirist.tech/api/jobfeed/v1/jobfeed?page=1&jobTypes=2",
    "Cuvette Tech (HTML)": "https://cuvette.tech/jobs/india",
    "Workday (Nvidia API)": "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs",
    "Workday (Intel API)": "https://intel.wd1.myworkdayjobs.com/wday/cxs/intel/External/jobs",
    "Wellfound (GraphQL)": "https://wellfound.com/graphql",
    "HackerEarth (Jobs)": "https://www.hackerearth.com/api/recruit/v2/opportunities/",
    "Arbeitnow": "https://www.arbeitnow.com/api/job-board-api",
    "Himalayas": "https://himalayas.app/jobs/api"
}

def verify():
    for name, url in endpoints.items():
        print(f"\n--- Checking {name} ---")
        try:
            if "myworkdayjobs" in url:
                payload = {"appliedFacets":{},"limit":20,"offset":0,"searchText":""}
                res = requests.post(url, headers=headers, json=payload, timeout=10, verify=False)
            else:
                res = requests.get(url, headers=headers, timeout=10, verify=False)
            
            print(f"Status Code: {res.status_code}")
            print(f"Content Type: {res.headers.get('content-type', '')}")
            
            if res.status_code == 200:
                if 'application/json' in res.headers.get('content-type', ''):
                    try:
                        data = res.json()
                        print(f"JSON Keys: {list(data.keys())[:10]}")
                        if isinstance(data, dict):
                            for k, v in data.items():
                                if isinstance(v, list) and len(v) > 0:
                                    print(f"Found list in '{k}' with {len(v)} items. First item keys: {list(v[0].keys())[:10]}")
                        elif isinstance(data, list) and len(data) > 0:
                            print(f"Root is list with {len(data)} items. First item keys: {list(data[0].keys())[:10]}")
                    except json.JSONDecodeError:
                        print("Failed to decode JSON")
                else:
                    text = res.text
                    print(f"HTML size: {len(text)} chars")
                    if 'cloudflare' in text.lower():
                        print("WARNING: Cloudflare detected in HTML.")
                    if 'captcha' in text.lower():
                        print("WARNING: Captcha detected in HTML.")
            else:
                print(f"Failed or Blocked. Snippet: {res.text[:100]}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == '__main__':
    verify()
