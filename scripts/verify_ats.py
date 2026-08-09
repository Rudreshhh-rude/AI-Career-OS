import requests
import json
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, application/xml',
    'Content-Type': 'application/json'
}

targets = [
    # Workday Targets
    {"company": "Nvidia", "ats": "Workday", "endpoint": "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs"},
    {"company": "Intel", "ats": "Workday", "endpoint": "https://intel.wd1.myworkdayjobs.com/wday/cxs/intel/External/jobs"},
    {"company": "Qualcomm", "ats": "Workday", "endpoint": "https://qualcomm.wd5.myworkdayjobs.com/wday/cxs/qualcomm/External/jobs"},
    {"company": "Adobe", "ats": "Workday", "endpoint": "https://adobe.wd5.myworkdayjobs.com/wday/cxs/adobe/external_career_site/jobs"},
    {"company": "Atlassian", "ats": "Workday", "endpoint": "https://atlassian.wd5.myworkdayjobs.com/wday/cxs/atlassian/Careers/jobs"},
    {"company": "Mastercard", "ats": "Workday", "endpoint": "https://mastercard.wd1.myworkdayjobs.com/wday/cxs/mastercard/CorporateCareers/jobs"},
    {"company": "Visa", "ats": "Workday", "endpoint": "https://visa.wd1.myworkdayjobs.com/wday/cxs/visa/visa_careers/jobs"},
    {"company": "Arm", "ats": "Workday", "endpoint": "https://arm.wd3.myworkdayjobs.com/wday/cxs/arm/Arm/jobs"},
    {"company": "HPE", "ats": "Workday", "endpoint": "https://hpe.wd5.myworkdayjobs.com/wday/cxs/hpe/Jobsathpe/jobs"},
    {"company": "NXP", "ats": "Workday", "endpoint": "https://nxp.wd3.myworkdayjobs.com/wday/cxs/nxp/careers/jobs"},
    {"company": "Synopsys", "ats": "Workday", "endpoint": "https://synopsys.wd1.myworkdayjobs.com/wday/cxs/synopsys/synopsys_careers/jobs"},
    {"company": "Cadence", "ats": "Workday", "endpoint": "https://cadence.wd1.myworkdayjobs.com/wday/cxs/cadence/External_Careers/jobs"},
    {"company": "Applied Materials", "ats": "Workday", "endpoint": "https://appliedmaterials.wd5.myworkdayjobs.com/wday/cxs/appliedmaterials/External/jobs"},
    {"company": "Micron", "ats": "Workday", "endpoint": "https://micron.wd1.myworkdayjobs.com/wday/cxs/micron/External/jobs"},
    {"company": "GE", "ats": "Workday", "endpoint": "https://ge.wd5.myworkdayjobs.com/wday/cxs/ge/ge_careers/jobs"},
    {"company": "TCS", "ats": "Workday", "endpoint": "https://tcs.wd3.myworkdayjobs.com/wday/cxs/tcs/TCS_Careers/jobs"}, # guess
    
    # SmartRecruiters Targets
    {"company": "Rubrik", "ats": "SmartRecruiters", "endpoint": "https://api.smartrecruiters.com/v1/companies/rubrik/postings"},
    {"company": "Nutanix", "ats": "SmartRecruiters", "endpoint": "https://api.smartrecruiters.com/v1/companies/nutanix/postings"},
    {"company": "Ubisoft", "ats": "SmartRecruiters", "endpoint": "https://api.smartrecruiters.com/v1/companies/ubisoft2/postings"},
    {"company": "BrowserStack", "ats": "SmartRecruiters", "endpoint": "https://api.smartrecruiters.com/v1/companies/browserstack/postings"},
    {"company": "Chargebee", "ats": "SmartRecruiters", "endpoint": "https://api.smartrecruiters.com/v1/companies/chargebee/postings"},
    {"company": "Blinkit", "ats": "SmartRecruiters", "endpoint": "https://api.smartrecruiters.com/v1/companies/blinkit/postings"},
    {"company": "Upstox", "ats": "SmartRecruiters", "endpoint": "https://api.smartrecruiters.com/v1/companies/upstox/postings"}
]

def analyze_target(target):
    company = target['company']
    ats = target['ats']
    url = target['endpoint']
    
    result = {
        "Company": company,
        "ATS": ats,
        "Endpoint": url,
        "Total Jobs": 0,
        "India Jobs": 0,
        "Internship/0-2 YOE": 0,
        "AI/SWE": 0,
        "ECE/Embedded/Hardware": 0,
        "Direct Apply": "N/A",
        "Accessible": "No",
        "Verdict": "REJECT"
    }
    
    try:
        session = requests.Session()
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json, application/xml',
            'Content-Type': 'application/json'
        })
        
        if ats == "Workday":
            payload = {"appliedFacets":{},"limit":50,"offset":0,"searchText":""}
            res = session.post(url, json=payload, verify=False, timeout=10)
        elif ats == "SmartRecruiters":
            res = session.get(url, verify=False, timeout=10)
            
        if res.status_code == 200:
            result["Accessible"] = "Yes"
            data = res.json()
            jobs = []
            
            if ats == "Workday":
                jobs = data.get("jobPostings", [])
                result["Total Jobs"] = data.get("total", 0)
                if jobs:
                    base_url = url.split('/wday/')[0]
                    result["Direct Apply"] = "Yes" # Workday usually provides /job/id URLs
            elif ats == "SmartRecruiters":
                jobs = data.get("content", [])
                result["Total Jobs"] = data.get("totalFound", 0)
                if jobs:
                    result["Direct Apply"] = "Yes"
                    
            for j in jobs:
                title = ""
                loc = ""
                if ats == "Workday":
                    title = j.get("title", "").lower()
                    loc = j.get("locationsText", "").lower()
                elif ats == "SmartRecruiters":
                    title = j.get("name", "").lower()
                    loc = j.get("location", {}).get("country", "").lower() + " " + j.get("location", {}).get("city", "").lower()
                
                if 'india' in loc or 'remote' in loc or 'bengaluru' in loc or 'bangalore' in loc or 'noida' in loc or 'hyderabad' in loc or 'pune' in loc or 'delhi' in loc or 'gurugram' in loc or 'gurgaon' in loc or 'chennai' in loc or 'mumbai' in loc:
                    result["India Jobs"] += 1
                    
                    if 'intern' in title or 'fresher' in title or 'college' in title or 'grad' in title or 'trainee' in title or 'entry' in title:
                        result["Internship/0-2 YOE"] += 1
                    
                    if 'software' in title or 'ai ' in title or 'machine learning' in title or 'data' in title or 'developer' in title or 'engineer' in title:
                        result["AI/SWE"] += 1
                        
                    if 'embedded' in title or 'hardware' in title or 'firmware' in title or 'ece' in title or 'vlsi' in title or 'silicon' in title or 'soc ' in title or 'physical design' in title or 'rtl ' in title or 'asic' in title:
                        result["ECE/Embedded/Hardware"] += 1
            
            if result["India Jobs"] > 0 and (result["Internship/0-2 YOE"] > 0 or result["ECE/Embedded/Hardware"] > 0 or result["AI/SWE"] > 0):
                result["Verdict"] = "IMPLEMENT"
            elif result["India Jobs"] > 0:
                result["Verdict"] = "INVESTIGATE"
        else:
            result["Verdict"] = f"REJECT ({res.status_code})"
    except Exception as e:
        result["Verdict"] = f"REJECT (Error)"
        
    return result

if __name__ == '__main__':
    results = []
    for t in targets:
        print(f"Analyzing {t['company']} ({t['ats']})...")
        results.append(analyze_target(t))
    
    print("\n\n--- MARKDOWN TABLE ---")
    print("| Company | ATS | Endpoint | Total Jobs | India Jobs (Sample) | Internship/0–2 YOE | AI/SWE | ECE/Hardware | Direct Apply | Accessible | Verdict |")
    print("| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for r in results:
        ep = r['Endpoint'].split('/wday')[0] if r['ATS'] == 'Workday' else r['Endpoint'].split('/postings')[0]
        print(f"| {r['Company']} | {r['ATS']} | {ep} | {r['Total Jobs']} | {r['India Jobs']} | {r['Internship/0-2 YOE']} | {r['AI/SWE']} | {r['ECE/Embedded/Hardware']} | {r['Direct Apply']} | {r['Accessible']} | {r['Verdict']} |")

