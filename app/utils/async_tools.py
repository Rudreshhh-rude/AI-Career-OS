import asyncio


async def run_parallel(tasks, max_concurrent=None, return_exceptions=False):
    if max_concurrent is None:
        return await asyncio.gather(*tasks, return_exceptions=return_exceptions)
        
    sem = asyncio.Semaphore(max_concurrent)
    
    async def bound_task(task):
        async with sem:
            return await task
            
    bound_tasks = [bound_task(t) for t in tasks]
    return await asyncio.gather(*bound_tasks, return_exceptions=return_exceptions)