import requests
import json
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

def check_arbeitnow():
    print("\n--- Arbeitnow ---")
    res = requests.get("https://www.arbeitnow.com/api/job-board-api", headers=headers)
    if res.status_code == 200:
        data = res.json().get('data', [])
        india_roles = [j for j in data if 'india' in (j.get('location') or '').lower()]
        intern_roles = [j for j in data if 'intern' in j.get('title', '').lower() or 'fresher' in j.get('title', '').lower()]
        print(f"Total jobs in first page: {len(data)}")
        print(f"India-specific roles: {len(india_roles)}")
        print(f"Intern/Fresher roles: {len(intern_roles)}")
        
def check_himalayas():
    print("\n--- Himalayas ---")
    res = requests.get("https://himalayas.app/jobs/api?limit=50", headers=headers)
    if res.status_code == 200:
        data = res.json().get('jobs', [])
        intern_roles = [j for j in data if 'intern' in j.get('title', '').lower() or 'fresher' in j.get('title', '').lower()]
        print(f"Total jobs in first page: {len(data)}")
        print(f"Intern/Fresher roles: {len(intern_roles)}")

def check_workday(company, url):
    print(f"\n--- Workday ({company}) ---")
    payload = {"appliedFacets":{},"limit":50,"offset":0,"searchText":""}
    res = requests.post(url, headers=headers, json=payload, verify=False)
    if res.status_code == 200:
        data = res.json().get('jobPostings', [])
        india_roles = [j for j in data if 'india' in (j.get('locationsText') or '').lower()]
        intern_roles = [j for j in data if 'intern' in j.get('title', '').lower() or 'college' in j.get('title', '').lower() or 'fresher' in j.get('title', '').lower()]
        print(f"Total jobs fetched: {len(data)}")
        print(f"India-specific roles: {len(india_roles)}")
        print(f"Intern/College roles: {len(intern_roles)}")
    else:
        print(f"Error {res.status_code}: {res.text[:100]}")

if __name__ == '__main__':
    check_arbeitnow()
    check_himalayas()
    check_workday("Nvidia", "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs")
    check_workday("Intel", "https://intel.wd1.myworkdayjobs.com/wday/cxs/intel/External/jobs")
