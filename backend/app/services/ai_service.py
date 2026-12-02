import json
import re
from typing import List, Dict, Any, Optional
from app.config import settings

FILLER_WORDS = [
    "um", "uh", "like", "basically", "actually", "you know",
    "sort of", "kind of", "literally", "honestly", "just", "stuff", "things"
]

KNOWN_LANGUAGES = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust",
    "SQL", "HTML", "CSS", "PHP", "Ruby", "Swift", "Kotlin", "Scala", "R"
]

KNOWN_FRAMEWORKS = [
    "React", "Next.js", "Vue", "Angular", "FastAPI", "Django", "Flask",
    "Express", "Node.js", "Spring Boot", "Tailwind CSS", "Bootstrap",
    "TensorFlow", "PyTorch", "Scikit-learn", "Pandas", "GraphQL", "Redux"
]

KNOWN_SKILLS = [
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "PostgreSQL", "MySQL",
    "MongoDB", "Redis", "Git", "CI/CD", "REST API", "Microservices",
    "System Design", "Linux", "Agile", "Unit Testing", "OAuth", "JWT",
    "Machine Learning", "Data Structures", "Algorithms"
]


def _call_llm_json(prompt: str) -> Optional[Dict[str, Any]]:
    """Call configured LLM (Gemini or OpenAI) and parse JSON response, or return None on fallback."""
    if settings.DEMO_MODE:
        return None
    try:
        if settings.AI_PROVIDER == "gemini" and settings.GEMINI_API_KEY:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)
            text = response.text.strip()
        elif settings.AI_PROVIDER == "openai" and settings.OPENAI_API_KEY:
            from openai import OpenAI
            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            completion = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
            )
            text = completion.choices[0].message.content.strip()
        else:
            return None

        # Strip markdown code fences if present
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        return json.loads(text)
    except Exception:
        return None


def analyze_resume(extracted_text: str) -> Dict[str, Any]:
    """Analyze resume text using LLM or intelligent keyword-based evaluator."""
    prompt = (
        "Analyze the following resume text and return ONLY valid JSON with keys: "
        "overall_score (int 0-100), skills (list[str]), programming_languages (list[str]), "
        "frameworks (list[str]), experience_summary (str), education (str), projects (list[str]), "
        "strengths (list[str]), weaknesses (list[str]), missing_skills (list[str]), "
        "suggestions (list[str]), recommended_topics (list[str]).\n\nResume:\n" + extracted_text[:6000]
    )
    llm_result = _call_llm_json(prompt)
    if llm_result and "overall_score" in llm_result:
        return llm_result

    text_lower = extracted_text.lower()
    found_langs = [l for l in KNOWN_LANGUAGES if re.search(rf"\b{re.escape(l.lower())}\b", text_lower)]
    found_frameworks = [f for f in KNOWN_FRAMEWORKS if f.lower() in text_lower]
    found_skills = [s for s in KNOWN_SKILLS if s.lower() in text_lower]

    all_skills = list(dict.fromkeys(found_langs + found_frameworks + found_skills))
    if not all_skills:
        all_skills = ["Communication", "Problem Solving", "Software Development"]

    # Detect education & projects heuristically
    education = "Bachelor's / Technical Degree detected" if any(
        k in text_lower for k in ["b.tech", "b.sc", "bachelor", "university", "college", "degree", "m.sc", "master"]
    ) else "Education details not explicitly parsed — consider adding a dedicated Education section."

    lines = [ln.strip() for ln in extracted_text.splitlines() if ln.strip()]
    project_lines = [ln for ln in lines if any(k in ln.lower() for k in ["project", "built", "developed", "app", "platform", "system"])][:4]
    if not project_lines:
        project_lines = ["Highlight 2-3 key projects with measurable impact and tech stack."]

    word_count = len(extracted_text.split())
    has_metrics = bool(re.search(r"\b\d+%|\b\d+x\b|\b\d+\+", extracted_text))

    score = 55
    score += min(len(all_skills) * 3, 25)
    if word_count >= 150:
        score += 8
    if has_metrics:
        score += 7
    if found_frameworks:
        score += 5
    score = min(max(score, 45), 96)

    missing_candidates = [s for s in ["Docker", "CI/CD", "Unit Testing", "System Design", "AWS", "TypeScript", "SQL"] if s not in all_skills]
    missing_skills = missing_candidates[:4] if missing_candidates else ["Kubernetes", "Observability"]

    strengths = []
    if found_langs:
        strengths.append(f"Solid foundation in {', '.join(found_langs[:4])}")
    if found_frameworks:
        strengths.append(f"Hands-on experience with {', '.join(found_frameworks[:4])}")
    if has_metrics:
        strengths.append("Uses quantifiable metrics to demonstrate impact")
    if not strengths:
        strengths = ["Clear resume structure", "Relevant technical background"]

    weaknesses = []
    if not has_metrics:
        weaknesses.append("Few quantifiable achievements (e.g., latency reduced by 30%, 10k+ users)")
    if word_count < 120:
        weaknesses.append("Resume content is brief; expand on project architecture and ownership")
    if len(missing_skills) >= 3:
        weaknesses.append(f"Missing high-demand production skills such as {', '.join(missing_skills[:2])}")
    if not weaknesses:
        weaknesses = ["Could include more system design trade-offs in project bullets"]

    suggestions = [
        "Start bullet points with strong action verbs (Architected, Optimized, Scaled) and measurable outcomes.",
        f"Consider adding a dedicated Skills section highlighting {', '.join(missing_skills[:2])} if you have exposure.",
        "Tailor your top 3 project bullets to match the target job description."
    ]

    recommended_topics = (missing_skills[:2] + ["System Design & Scalability", "Behavioral STAR Stories", "Data Structures & Algorithms"])[:5]

    return {
        "overall_score": score,
        "skills": all_skills[:12],
        "programming_languages": found_langs[:8] or ["Python", "JavaScript"],
        "frameworks": found_frameworks[:8] or ["React", "FastAPI"],
        "experience_summary": f"Parsed {word_count} words with {len(all_skills)} identified technical competencies.",
        "education": education,
        "projects": project_lines,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "missing_skills": missing_skills,
        "suggestions": suggestions,
        "recommended_topics": recommended_topics,
    }


def generate_interview_questions(
    interview_type: str,
    job_role: str,
    experience_level: str,
    question_count: int = 5,
    resume_text: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Generate structured interview questions tailored to type, role, level, and optional resume."""
    prompt = (
        f"Generate {question_count} {interview_type} interview questions for a {experience_level} {job_role}. "
        + (f"Use this resume context:\n{resume_text[:2000]}\n" if resume_text else "")
        + "Return ONLY valid JSON with key 'questions': a list of objects with "
        "question (str), category (str), difficulty (Easy|Medium|Hard), expected_concepts (list[str])."
    )
    llm_result = _call_llm_json(prompt)
    if llm_result and isinstance(llm_result.get("questions"), list) and llm_result["questions"]:
        return llm_result["questions"][:question_count]

    tech_bank = [
        {
            "question": f"As a {experience_level} {job_role}, how do you design a scalable REST API that handles high concurrent traffic without degrading latency?",
            "category": "System Design",
            "difficulty": "Medium" if experience_level != "Senior" else "Hard",
            "expected_concepts": ["caching", "rate limiting", "database indexing", "load balancing", "async"],
        },
        {
            "question": "Explain the difference between authentication and authorization. How would you securely implement JWT-based auth in a web application?",
            "category": "Security & Backend",
            "difficulty": "Medium",
            "expected_concepts": ["jwt", "hashing", "expiration", "refresh token", "rbac", "https"],
        },
        {
            "question": "How do you diagnose and fix a slow database query in production? Walk through your step-by-step approach.",
            "category": "Databases",
            "difficulty": "Medium",
            "expected_concepts": ["explain", "index", "n+1", "query plan", "pagination", "caching"],
        },
        {
            "question": "What happens in the browser and on the server when a user enters a URL and presses Enter, up to rendering a React SPA?",
            "category": "Web Architecture",
            "difficulty": "Easy" if experience_level == "Intern" else "Medium",
            "expected_concepts": ["dns", "tls", "http", "dom", "bundle", "hydration"],
        },
        {
            "question": "Describe a time you had to optimize an algorithm or data structure to improve time or space complexity.",
            "category": "Algorithms & DSA",
            "difficulty": "Medium",
            "expected_concepts": ["big o", "hash map", "time complexity", "space complexity", "trade-off"],
        },
        {
            "question": "How do you structure automated testing (unit, integration, end-to-end) in a CI/CD pipeline to ship confidently?",
            "category": "Testing & DevOps",
            "difficulty": "Medium",
            "expected_concepts": ["unit test", "integration", "mocking", "ci/cd", "coverage"],
        },
        {
            "question": "Explain how state management and re-rendering work in modern frontend frameworks like React, and how you prevent unnecessary renders.",
            "category": "Frontend Engineering",
            "difficulty": "Medium",
            "expected_concepts": ["virtual dom", "memo", "usememo", "state", "reconciliation"],
        },
    ]

    hr_bank = [
        {
            "question": "Tell me about yourself and what motivates you to pursue this role.",
            "category": "Introduction & Motivation",
            "difficulty": "Easy",
            "expected_concepts": ["background", "experience", "motivation", "alignment", "impact"],
        },
        {
            "question": "Describe a challenging technical or team conflict you faced. How did you resolve it and what was the outcome?",
            "category": "Conflict Resolution (STAR)",
            "difficulty": "Medium",
            "expected_concepts": ["situation", "task", "action", "result", "communication", "empathy"],
        },
        {
            "question": "Tell me about a time you missed a deadline or made a mistake in production. How did you handle it?",
            "category": "Accountability & Growth",
            "difficulty": "Medium",
            "expected_concepts": ["ownership", "root cause", "communication", "fix", "lesson learned"],
        },
        {
            "question": "How do you prioritize competing tasks when multiple stakeholders mark their requests as urgent?",
            "category": "Prioritization",
            "difficulty": "Medium",
            "expected_concepts": ["impact", "urgency", "stakeholder", "trade-offs", "deadline"],
        },
        {
            "question": "Where do you see your career growing over the next 2 to 3 years, and how does this role fit into that plan?",
            "category": "Career Vision",
            "difficulty": "Easy",
            "expected_concepts": ["growth", "skills", "leadership", "long-term", "alignment"],
        },
        {
            "question": "Describe a project you are most proud of. What was your specific contribution and what would you do differently today?",
            "category": "Ownership & Reflection",
            "difficulty": "Medium",
            "expected_concepts": ["ownership", "architecture", "metrics", "reflection", "impact"],
        },
    ]

    resume_bank = []
    if resume_text:
        analysis = analyze_resume(resume_text)
        top_skills = analysis.get("skills", ["Python", "React"])[:3]
        for skill in top_skills:
            resume_bank.append({
                "question": f"Your resume highlights experience with {skill}. Can you walk through a real project where you used {skill} and a tough problem you solved with it?",
                "category": f"Resume Deep Dive ({skill})",
                "difficulty": "Medium",
                "expected_concepts": [skill.lower(), "architecture", "challenge", "solution", "impact"],
            })
        resume_bank.append({
            "question": "Looking at your past projects on your resume, how would you redesign your most complex project to handle 100x more users?",
            "category": "Resume Scalability",
            "difficulty": "Hard",
            "expected_concepts": ["scalability", "bottleneck", "caching", "database", "monitoring"],
        })

    if interview_type == "hr":
        pool = hr_bank
    elif interview_type == "resume_based":
        pool = resume_bank + tech_bank + hr_bank
    elif interview_type in ("mixed", "voice"):
        # Interleave technical and behavioral
        pool = []
        for i in range(max(len(tech_bank), len(hr_bank))):
            if i < len(tech_bank):
                pool.append(tech_bank[i])
            if i < len(hr_bank):
                pool.append(hr_bank[i])
    else:
        pool = tech_bank

    return pool[:question_count]


def evaluate_answer(
    question: str,
    expected_concepts: List[str],
    user_answer: str,
    answer_type: str = "typed",
    audio_duration_seconds: float = 0.0,
) -> Dict[str, Any]:
    """Evaluate a candidate's answer with detailed rubric scores and actionable feedback."""
    prompt = (
        f"Evaluate the following interview answer.\nQuestion: {question}\n"
        f"Expected concepts: {expected_concepts}\nAnswer ({answer_type}): {user_answer}\n"
        "Return ONLY valid JSON with keys: score (0-10 float), correctness (0-10), technical_depth (0-10), "
        "clarity (0-10), confidence (0-10), professionalism (0-10), grammar_score (0-10), "
        "strengths (list[str]), weaknesses (list[str]), missing_points (list[str]), "
        "filler_words (list[str]), ideal_answer (str), improvement_tip (str)."
    )
    llm_result = _call_llm_json(prompt)
    if llm_result and "score" in llm_result:
        return llm_result

    answer_clean = user_answer.strip()
    answer_lower = answer_clean.lower()
    words = re.findall(r"\b\w+\b", answer_lower)
    word_count = len(words)

    # Detect filler words
    found_fillers = []
    for fw in FILLER_WORDS:
        if re.search(rf"\b{re.escape(fw)}\b", answer_lower):
            found_fillers.append(fw)

    # Concept coverage
    matched_concepts = [c for c in expected_concepts if c.lower() in answer_lower]
    missing_concepts = [c for c in expected_concepts if c.lower() not in answer_lower]
    concept_ratio = (len(matched_concepts) / len(expected_concepts)) if expected_concepts else 0.7

    # Length & depth heuristics
    if word_count < 10:
        depth_base = 3.0
    elif word_count < 30:
        depth_base = 5.5
    elif word_count < 70:
        depth_base = 7.5
    else:
        depth_base = 8.8

    correctness = round(min(10.0, max(2.0, 4.0 + concept_ratio * 5.5 + (0.5 if word_count >= 25 else 0))), 1)
    technical_depth = round(min(10.0, max(2.0, depth_base * 0.7 + concept_ratio * 3.0)), 1)
    clarity = round(min(10.0, max(3.0, 8.2 - len(found_fillers) * 0.5 + (0.8 if word_count >= 25 else -1.5))), 1)
    confidence = round(min(10.0, max(3.5, 8.5 - len(found_fillers) * 0.6 - (1.5 if word_count < 15 else 0))), 1)
    professionalism = round(min(10.0, max(5.0, 8.8 - len(found_fillers) * 0.3)), 1)
    grammar_score = round(min(10.0, max(4.5, 8.6 - (1.5 if word_count < 10 else 0))), 1)

    overall_score = round(
        (correctness * 0.3 + technical_depth * 0.25 + clarity * 0.2 + confidence * 0.15 + professionalism * 0.1),
        1,
    )

    strengths = []
    if matched_concepts:
        strengths.append(f"Covered key concepts: {', '.join(matched_concepts[:4])}")
    if word_count >= 35:
        strengths.append("Provided a detailed, well-elaborated response")
    if not found_fillers and word_count >= 15:
        strengths.append("Clean delivery with minimal filler words")
    if not strengths:
        strengths.append("Attempted to address the core question directly")

    weaknesses = []
    if word_count < 25:
        weaknesses.append("Answer is too brief — expand with concrete examples or trade-offs")
    if missing_concepts:
        weaknesses.append(f"Missed important concepts: {', '.join(missing_concepts[:3])}")
    if found_fillers:
        weaknesses.append(f"Detected filler words ({', '.join(found_fillers[:4])}) that reduce perceived confidence")
    if not weaknesses:
        weaknesses.append("Could quantify impact or edge cases even further")

    is_behavioral = any(
        k in question.lower()
        for k in ["tell me about a time", "tell me about yourself", "conflict", "deadline", "mistake", "proud of", "weakness", "career", "prioritize"]
    )
    concepts_str = ", ".join(expected_concepts[:4]) if expected_concepts else "clear structure and concrete examples"
    if is_behavioral:
        ideal_answer = (
            f"A strong behavioral response should cover {concepts_str}. "
            f"Use the STAR framework: briefly set the Situation and Task, spend most of your time on the specific Actions you took, "
            f"and finish with a measurable Result."
        )
        improvement_tip = (
            f"Try incorporating {', '.join(missing_concepts[:2])} and structure your story using Situation -> Task -> Action -> Result."
            if missing_concepts
            else "Great storytelling! Keep your Situation brief and highlight your specific Actions and quantifiable Result."
        )
    else:
        ideal_answer = (
            f"A strong technical response should clearly address {concepts_str}. "
            f"Start with a concise definition/approach, explain how it works under the hood, "
            f"discuss trade-offs or edge cases, and give a real production example."
        )
        improvement_tip = (
            f"Try incorporating {', '.join(missing_concepts[:2])} and back up your explanation with a concrete production example or trade-off."
            if missing_concepts
            else "Solid technical coverage! Practice delivering this concisely in 60-90 seconds with measurable impact."
        )

    return {
        "score": overall_score,
        "correctness": correctness,
        "technical_depth": technical_depth,
        "clarity": clarity,
        "confidence": confidence,
        "professionalism": professionalism,
        "grammar_score": grammar_score,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "missing_points": missing_concepts,
        "filler_words": found_fillers,
        "ideal_answer": ideal_answer,
        "improvement_tip": improvement_tip,
    }


def generate_final_report(
    job_role: str,
    interview_type: str,
    questions_and_evals: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Aggregate individual evaluations into a 0-100 FinalReport."""
    if not questions_and_evals:
        return {
            "overall_score": 0.0,
            "technical_knowledge": 0.0,
            "communication": 0.0,
            "problem_solving": 0.0,
            "confidence": 0.0,
            "answer_quality": 0.0,
            "strengths": ["Completed session"],
            "weaknesses": ["No answers submitted"],
            "questions_answered_well": [],
            "questions_answered_poorly": [],
            "recommended_topics": ["Core Fundamentals"],
            "personalized_improvement_plan": ["Answer all questions to receive detailed feedback."],
            "ai_final_feedback": "No answers were recorded for this session.",
        }

    n = len(questions_and_evals)
    avg_score = sum(item["eval"].score for item in questions_and_evals) / n * 10
    avg_tech = sum((item["eval"].correctness + item["eval"].technical_depth) / 2 for item in questions_and_evals) / n * 10
    avg_comm = sum((item["eval"].clarity + item["eval"].grammar_score + item["eval"].professionalism) / 3 for item in questions_and_evals) / n * 10
    avg_prob = sum(item["eval"].correctness for item in questions_and_evals) / n * 10
    avg_conf = sum(item["eval"].confidence for item in questions_and_evals) / n * 10

    well = [item["question"] for item in questions_and_evals if item["eval"].score >= 7.0]
    poor = [item["question"] for item in questions_and_evals if item["eval"].score < 6.0]

    all_strengths = []
    all_weaknesses = []
    all_missing = []
    for item in questions_and_evals:
        all_strengths.extend(item["eval"].strengths or [])
        all_weaknesses.extend(item["eval"].weaknesses or [])
        all_missing.extend(item["eval"].missing_points or [])

    unique_strengths = list(dict.fromkeys(all_strengths))[:4] or ["Consistent effort across questions"]
    unique_weaknesses = list(dict.fromkeys(all_weaknesses))[:4] or ["Expand answers with concrete examples"]
    recommended_topics = list(dict.fromkeys(all_missing))[:5] or ["System Design", "STAR Behavioral Method"]

    plan = [
        f"Review missing concepts: {', '.join(recommended_topics[:3])}.",
        "Practice 2–3 mock questions daily using a 90-second timer to sharpen conciseness.",
        "Use concrete metrics and architecture trade-offs in every technical explanation.",
    ]

    overall_rounded = round(avg_score, 1)
    tier = "strong" if overall_rounded >= 75 else "solid" if overall_rounded >= 60 else "developing"
    feedback = (
        f"You demonstrated a {tier} performance in this {interview_type} interview for {job_role} "
        f"with an overall score of {overall_rounded}/100. Focus on {', '.join(recommended_topics[:2])} "
        f"to push your readiness to the next level."
    )

    return {
        "overall_score": overall_rounded,
        "technical_knowledge": round(avg_tech, 1),
        "communication": round(avg_comm, 1),
        "problem_solving": round(avg_prob, 1),
        "confidence": round(avg_conf, 1),
        "answer_quality": overall_rounded,
        "strengths": unique_strengths,
        "weaknesses": unique_weaknesses,
        "questions_answered_well": well,
        "questions_answered_poorly": poor,
        "recommended_topics": recommended_topics,
        "personalized_improvement_plan": plan,
        "ai_final_feedback": feedback,
    }


def generate_followup_question(question: str, user_answer: str) -> str:
    """Generate a contextual follow-up question."""
    return (
        f"Building on your point about \"{user_answer[:60].strip()}...\", "
        "what edge cases or scalability bottlenecks would you expect, and how would you monitor them in production?"
    )


def improve_answer(question: str, user_answer: str) -> Dict[str, str]:
    """Provide a polished STAR/technical rewrite of a candidate's answer."""
    improved = (
        f"Here is a more structured way to frame your response:\n\n"
        f"1. **Direct Thesis:** Start by summarizing your core approach clearly.\n"
        f"2. **Technical / STAR Detail:** {user_answer.strip() or 'Explain the specific architecture, tools, and trade-offs you chose.'}\n"
        f"3. **Measurable Outcome:** Conclude with the concrete impact (e.g., latency, reliability, or user adoption)."
    )
    return {
        "improved_answer": improved,
        "tip": "Lead with the conclusion first, then support it with 2 concrete details and a measurable result.",
    }
