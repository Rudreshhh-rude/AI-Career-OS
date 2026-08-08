from app.ai.analyzer import JobAnalyzer


sample_job = """
AI Engineer Intern

Company: Example AI Startup

We are looking for an AI Engineering Intern.

Requirements:
- Python programming
- Machine Learning fundamentals
- PyTorch experience
- Knowledge of LLMs preferred

Experience:
0-1 years

Students graduating in 2027 or 2028 are welcome.

Responsibilities:
- Build ML pipelines
- Work with AI models
- Develop backend services

Location:
Remote India

Stipend:
₹30000/month
"""


class TestJob:

    description = sample_job


def main():

    analyzer = JobAnalyzer()

    result = analyzer.analyze(TestJob())

    print("\n========== GEMINI RESULT ==========\n")

    print(result)


if __name__ == "__main__":
    main()