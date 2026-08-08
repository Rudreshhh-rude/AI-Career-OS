from app.models import Job

def get_jobs():
    jobs = [
        Job(
            title="AI Engineer Intern",
            company="Example AI",
            location="Remote",
            url="https://example.com",
            source="Demo"
        )
    ]

    return jobs