# AI Career OS — Resume & Application Assistance Architecture

## Overview
The Resume and Application Assistance layer generates tailored job application assets using canonical candidate profile data.

---

## 1. Canonical Profile Files
Candidate background information is loaded by `ResumeManager` ([app/resume/manager.py](file:///c:/PROJECTS/AI-Career-OS/app/resume/manager.py#L3)):

- **[config/resume.md](file:///c:/PROJECTS/AI-Career-OS/config/resume.md)**: Contains contact information, education, formal work experience, technical skills, and tools.
- **[config/projects.md](file:///c:/PROJECTS/AI-Career-OS/config/projects.md)**: Contains technical project descriptions, datasets, frameworks, accuracy metrics, engineering challenges, and deployment impacts.

> [!IMPORTANT]
> **Placeholder Profile Protection**: `config/resume.md` and `config/projects.md` currently contain template placeholder data (`John Doe`, `john.doe@example.com`, `University of Technology`).
> 
> Before applying to real jobs, update `config/resume.md` and `config/projects.md` with your real profile details (e.g. your actual degree, graduation year 2028, real GitHub projects, frameworks, and achievements).

---

## 2. Asset Generator (`AssetGenerator`)
`AssetGenerator.generate_all()` ([app/resume/generator.py](file:///c:/PROJECTS/AI-Career-OS/app/resume/generator.py#L17)) creates four application assets for target jobs:

1. **`README.md`**: Master application briefing containing match score, role priority (0-100), competition level, application effort, company summary, skill gaps, learning resources, and interview preparation questions.
2. **`resume_notes.md`**: Tailored resume guidance outlining relevant candidate skills to emphasize, existing projects to highlight, bullet points to refine, keywords to incorporate, and explicit skill gaps.
3. **`cover_letter.md`**: Concise, punchy <250-word cover letter referencing specific real candidate projects.
4. **`cold_email.md`**: Direct 3-sentence outreach message for recruiters or hiring managers.

---

## 3. Safety Controls & Truthfulness Safeguards

### Placeholder Protection
Before calling any LLM, `AssetGenerator` checks the loaded profile context for placeholder string patterns (`"John Doe"`, `"john.doe@example.com"`, `"Your Name"`, `"example.com"`, `"University of Technology"`). If detected:
- Skips asset generation.
- Returns `assets["README"] = "# REAL PROFILE REQUIRED..."`.
- Sets `assets["placeholder_error"] = True`.

### Reject Tier Blocking
Assets are generated **only** for `Strong`, `Good`, and `Possible` recommendation tiers. If a job is classified as `Reject` (e.g. requires 5+ years experience or non-technical role), asset generation is blocked to prevent wasting AI quota.

### Strict Truthfulness Safeguard
System prompts in [app/ai/prompts.py](file:///c:/PROJECTS/AI-Career-OS/app/ai/prompts.py#L65) enforce the **Strict Truthfulness Directive**:
- Prompts explicitly instruct LLMs never to invent projects, internships, employment, technologies, certifications, achievements, metrics, responsibilities, or experience not present in the candidate's resume or projects files.
- Missing skills are explicitly disclosed under Skill Gaps as: `"Missing skill: <skill_name>"`. Missing skills are never converted into fake candidate experience.
