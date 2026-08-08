import asyncio
import aiohttp

async def test_greenhouse():
    url = "https://boards-api.greenhouse.io/v1/boards/vercel/jobs"
    headers = {"User-Agent": "Mozilla/5.0"}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            data = await response.json()
            jobs = data.get("jobs", [])
            if jobs:
                first_job = jobs[0]
                print("Keys available in Greenhouse API list response:")
                print(list(first_job.keys()))
                
                job_id = first_job['id']
                # Check individual endpoint
                detail_url = f"https://boards-api.greenhouse.io/v1/boards/vercel/jobs/{job_id}"
                async with session.get(detail_url, headers=headers) as d_response:
                    d_data = await d_response.json()
                    print("\nKeys available in Greenhouse API detail response:")
                    print(list(d_data.keys()))
                    
                    if 'content' in d_data:
                        print("\nContent excerpt:")
                        print(d_data['content'][:200])

if __name__ == "__main__":
    asyncio.run(test_greenhouse())
