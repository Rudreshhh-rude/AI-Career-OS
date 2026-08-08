import asyncio
import aiohttp
import json

async def test_ashby():
    url = "https://api.ashbyhq.com/posting-api/job-board/baseten"
    headers = {"User-Agent": "Mozilla/5.0"}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            data = await response.json()
            jobs = data.get("jobs", [])
            if jobs:
                first_job = jobs[0]
                print("Keys available in Ashby API response for a job:")
                print(list(first_job.keys()))
                print("\nSample values:")
                for k, v in first_job.items():
                    if isinstance(v, str) and len(v) > 200:
                        print(f"{k}: {v[:200]}...")
                    else:
                        print(f"{k}: {v}")

if __name__ == "__main__":
    asyncio.run(test_ashby())
