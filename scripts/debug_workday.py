import requests
import json
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def test_workday():
    print("Testing Nvidia Workday...")
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/json, application/xml',
        'Content-Type': 'application/json'
    })
    
    url = "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs"
    payload = {"appliedFacets":{},"limit":20,"offset":0,"searchText":""}
    
    res = session.post(url, json=payload, verify=False)
    print(f"Status: {res.status_code}")
    print(f"Response: {res.text[:300]}")

def test_workday_get():
    print("\nTesting Nvidia Workday with GET...")
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
    })
    
    url = "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs"
    res = session.get(url, verify=False)
    print(f"Status: {res.status_code}")
    print(f"Response: {res.text[:300]}")

if __name__ == '__main__':
    test_workday()
    test_workday_get()
