from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app import models, schemas
from app.dependencies import get_db, get_current_user
from app.services import ai_service

router = APIRouter()

SEED_QUIZZES = [
    {
        "title": "JavaScript & React Mastery",
        "category": "Frontend",
        "description": "Test your knowledge of closures, event loop, React hooks, and rendering optimization.",
        "time_limit_seconds": 420,
        "questions": [
            {
                "question": "Which hook should you use to memoize an expensive calculation between renders in React?",
                "options": ["useCallback", "useMemo", "useRef", "useEffect"],
                "correct_answer": 1,
                "explanation": "useMemo caches the computed return value of a function between renders until its dependencies change.",
                "difficulty": "Easy",
            },
            {
                "question": "In the JavaScript event loop, which queue has higher priority after the current call stack clears?",
                "options": ["Macrotask Queue (setTimeout)", "Microtask Queue (Promise.then)", "Animation Frame Queue", "I/O Callback Queue"],
                "correct_answer": 1,
                "explanation": "Microtasks (Promises, queueMicrotask) are drained completely before the next macrotask is executed.",
                "difficulty": "Medium",
            },
            {
                "question": "What is the primary purpose of the key prop when rendering lists in React?",
                "options": ["Styling list items", "Helping React identify which items changed, added, or removed", "Passing data to child components", "Preventing XSS attacks"],
                "correct_answer": 1,
                "explanation": "Keys give elements a stable identity during React's reconciliation diffing algorithm.",
                "difficulty": "Easy",
            },
            {
                "question": "What does a JavaScript closure allow a function to do?",
                "options": ["Run in a separate thread", "Access variables from its outer lexical scope even after the outer function returns", "Bypass strict mode", "Mutate const variables"],
                "correct_answer": 1,
                "explanation": "A closure bundles a function together with references to its surrounding lexical environment.",
                "difficulty": "Medium",
            },
            {
                "question": "When does useEffect with an empty dependency array [] run in React 18 development StrictMode?",
                "options": ["Never", "Once on mount only", "Twice on mount (mount -> cleanup -> remount) to surface side-effect bugs", "On every state update"],
                "correct_answer": 2,
                "explanation": "React 18 StrictMode intentionally double-invokes effects in development to verify cleanup logic.",
                "difficulty": "Hard",
            },
        ],
    },
    {
        "title": "Python & FastAPI Backend",
        "category": "Backend",
        "description": "Assess your understanding of Python internals, async I/O, Pydantic validation, and REST APIs.",
        "time_limit_seconds": 420,
        "questions": [
            {
                "question": "What is the Global Interpreter Lock (GIL) in CPython?",
                "options": ["A database locking mechanism", "A mutex that allows only one thread to execute Python bytecode at a time", "A memory garbage collector", "A security decorator"],
                "correct_answer": 1,
                "explanation": "The GIL protects access to Python objects, preventing multiple native threads from executing Python bytecodes simultaneously.",
                "difficulty": "Medium",
            },
            {
                "question": "In FastAPI, what happens if you define a path operation with `def` (sync) instead of `async def`?",
                "options": ["It crashes the server", "FastAPI runs it in an external threadpool so it doesn't block the event loop", "It blocks all other requests permanently", "It disables Pydantic validation"],
                "correct_answer": 1,
                "explanation": "FastAPI automatically runs synchronous `def` endpoints in AnyIO's worker threadpool.",
                "difficulty": "Medium",
            },
            {
                "question": "Which HTTP status code is most appropriate when a client sends invalid JSON fields that fail schema validation?",
                "options": ["401 Unauthorized", "404 Not Found", "422 Unprocessable Entity", "500 Internal Server Error"],
                "correct_answer": 2,
                "explanation": "FastAPI returns 422 Unprocessable Entity by default when Pydantic request validation fails.",
                "difficulty": "Easy",
            },
            {
                "question": "What is the time complexity of looking up a key in a Python dict on average?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                "correct_answer": 0,
                "explanation": "Python dictionaries are implemented as hash tables, giving O(1) average-case lookup.",
                "difficulty": "Easy",
            },
            {
                "question": "Which SQLAlchemy method is used to avoid the N+1 query problem when loading related objects?",
                "options": ["lazy='select'", "joinedload / selectinload", "autocommit=True", "pool_pre_ping=True"],
                "correct_answer": 1,
                "explanation": "Eager loading via joinedload() or selectinload() fetches relationships in 1-2 queries instead of N+1.",
                "difficulty": "Hard",
            },
        ],
    },
    {
        "title": "Data Structures & Algorithms",
        "category": "DSA",
        "description": "Core algorithmic complexity, trees, graphs, dynamic programming, and sliding window patterns.",
        "time_limit_seconds": 480,
        "questions": [
            {
                "question": "Which data structure is best suited for implementing Breadth-First Search (BFS) on a graph?",
                "options": ["Stack", "Queue (FIFO)", "Priority Queue only", "Binary Search Tree"],
                "correct_answer": 1,
                "explanation": "BFS explores neighbors level by level, which naturally uses a FIFO Queue.",
                "difficulty": "Easy",
            },
            {
                "question": "What is the worst-case time complexity of QuickSort?",
                "options": ["O(n)", "O(n log n)", "O(n^2)", "O(log n)"],
                "correct_answer": 2,
                "explanation": "QuickSort degrades to O(n^2) when pivot selection consistently produces unbalanced partitions.",
                "difficulty": "Medium",
            },
            {
                "question": "Which technique is ideal for finding the longest substring without repeating characters in O(n) time?",
                "options": ["Binary Search", "Sliding Window with a Hash Set/Map", "Recursion with backtracking", "Topological Sort"],
                "correct_answer": 1,
                "explanation": "A two-pointer sliding window tracks character positions in O(1) per step for O(n) total time.",
                "difficulty": "Medium",
            },
            {
                "question": "In a min-heap with n elements, what is the time complexity of extracting the minimum element?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                "correct_answer": 1,
                "explanation": "Removing the root and sifting down to restore the heap property takes O(log n) time.",
                "difficulty": "Easy",
            },
            {
                "question": "Which condition is required to apply Dynamic Programming to a problem?",
                "options": ["Greedy choice property only", "Optimal substructure and overlapping subproblems", "Sorted input array", "Acyclic undirected graph"],
                "correct_answer": 1,
                "explanation": "DP applies when a problem exhibits both optimal substructure and overlapping subproblems.",
                "difficulty": "Medium",
            },
        ],
    },
    {
        "title": "System Design & Databases",
        "category": "System Design",
        "description": "Scalability, caching, indexing, CAP theorem, load balancing, and microservices patterns.",
        "time_limit_seconds": 480,
        "questions": [
            {
                "question": "According to the CAP theorem, during a network partition (P), a distributed data store must choose between:",
                "options": ["Latency and Throughput", "Consistency and Availability", "SQL and NoSQL", "Sharding and Replication"],
                "correct_answer": 1,
                "explanation": "When a partition occurs, a system must trade off Consistency (linearizability) vs Availability.",
                "difficulty": "Medium",
            },
            {
                "question": "What is a 'cache stampede' (thundering herd) and how do you mitigate it?",
                "options": ["Too many DB indexes; drop indexes", "Many requests miss an expired hot key simultaneously and hit the DB; use mutex/locking or probabilistic early expiration", "Memory leak in Redis; restart server", "DNS timeout; increase TTL"],
                "correct_answer": 1,
                "explanation": "Locking/coalescing requests or staggering TTLs prevents simultaneous backend overload when a hot key expires.",
                "difficulty": "Hard",
            },
            {
                "question": "Which SQL index type is most commonly used for range queries (e.g. WHERE created_at > '2025-01-01')?",
                "options": ["Hash Index", "B-Tree Index", "Inverted Index", "Bitmap Index"],
                "correct_answer": 1,
                "explanation": "B-Tree indexes maintain sorted order, making them ideal for equality and range queries.",
                "difficulty": "Medium",
            },
            {
                "question": "What is the main advantage of a Message Queue (e.g. RabbitMQ, Kafka) between microservices?",
                "options": ["Eliminates the need for databases", "Decouples services and buffers traffic spikes asynchronously", "Replaces HTTPS encryption", "Guarantees zero latency"],
                "correct_answer": 1,
                "explanation": "Message queues enable asynchronous decoupling, backpressure handling, and retry resilience.",
                "difficulty": "Easy",
            },
            {
                "question": "Why is consistent hashing used in distributed caches or load balancers?",
                "options": ["To encrypt passwords", "To minimize key remapping when nodes are added or removed", "To compress JSON payloads", "To enforce ACID transactions"],
                "correct_answer": 1,
                "explanation": "Consistent hashing only remaps ~K/N keys when a node joins or leaves the ring.",
                "difficulty": "Hard",
            },
        ],
    },
    {
        "title": "Behavioral & HR Readiness",
        "category": "HR & Soft Skills",
        "description": "Master the STAR method, conflict resolution, ownership, and leadership communication.",
        "time_limit_seconds": 360,
        "questions": [
            {
                "question": "In the STAR interview framework, what does the 'R' stand for?",
                "options": ["Reason", "Result (quantifiable outcome & impact)", "Review", "Responsibility"],
                "correct_answer": 1,
                "explanation": "STAR stands for Situation, Task, Action, Result — always end with measurable results.",
                "difficulty": "Easy",
            },
            {
                "question": "When asked 'Tell me about a weakness', what is the strongest approach?",
                "options": ["Say 'I work too hard'", "Share a genuine, non-fatal skill gap and the concrete steps you are taking to improve it", "Claim you have no weaknesses", "Blame previous teammates"],
                "correct_answer": 1,
                "explanation": "Self-awareness paired with active remediation demonstrates maturity and growth mindset.",
                "difficulty": "Easy",
            },
            {
                "question": "How should you frame a disagreement with a senior engineer or manager in an interview?",
                "options": ["Focus on data, trade-offs, respectful alignment, and what you learned", "Emphasize that you proved them wrong", "Avoid mentioning any disagreements", "Say you always agree immediately"],
                "correct_answer": 0,
                "explanation": "Interviewers look for constructive, data-driven collaboration and 'disagree and commit' maturity.",
                "difficulty": "Medium",
            },
            {
                "question": "What percentage of a STAR answer should typically focus on your own 'Action'?",
                "options": ["10%", "20%", "50–60%", "95%"],
                "correct_answer": 2,
                "explanation": "Keep Situation/Task brief (~20%), spend 50-60% on your specific Actions, and 20% on Results.",
                "difficulty": "Medium",
            },
            {
                "question": "When answering 'Tell me about yourself', what structure works best?",
                "options": ["Recite your entire life chronologically", "Present -> Past -> Future (current role, key past wins, why this role)", "Read your resume word-for-word", "List only your hobbies"],
                "correct_answer": 1,
                "explanation": "The Present-Past-Future pitch keeps your intro under 90 seconds and directly relevant.",
                "difficulty": "Easy",
            },
        ],
    },
]


def seed_quizzes(db: Session):
    """Seed initial quizzes if the quizzes table is empty."""
    if db.query(models.Quiz).count() > 0:
        return
    for q_data in SEED_QUIZZES:
        quiz = models.Quiz(
            title=q_data["title"],
            category=q_data["category"],
            description=q_data["description"],
            time_limit_seconds=q_data["time_limit_seconds"],
            total_questions=len(q_data["questions"]),
        )
        db.add(quiz)
        db.flush()
        for item in q_data["questions"]:
            db.add(
                models.QuizQuestion(
                    quiz_id=quiz.id,
                    question=item["question"],
                    options=item["options"],
                    correct_answer=item["correct_answer"],
                    explanation=item["explanation"],
                    difficulty=item["difficulty"],
                )
            )
    db.commit()


@router.get("/quiz", response_model=List[schemas.quiz.QuizListItem])
def list_quizzes(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    seed_quizzes(db)
    return (
        db.query(models.Quiz)
        .filter(or_(models.Quiz.user_id.is_(None), models.Quiz.user_id == current_user.id))
        .order_by(models.Quiz.is_ai_generated.desc(), models.Quiz.id.asc())
        .all()
    )


@router.post("/quiz/generate", response_model=schemas.quiz.QuizDetail)
def generate_ai_quiz(
    payload: schemas.quiz.QuizGenerateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    topic = payload.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Please enter a quiz topic.")

    resume_text = None
    if payload.use_resume_context:
        latest_resume = (
            db.query(models.Resume)
            .filter(models.Resume.user_id == current_user.id)
            .order_by(models.Resume.created_at.desc())
            .first()
        )
        if latest_resume:
            resume_text = latest_resume.extracted_text

    cfg = ai_service.resolve_ai_config(current_user)
    generated = ai_service.generate_quiz(
        topic=topic,
        category=payload.category or "AI Custom",
        difficulty=payload.difficulty or "Mixed",
        question_count=payload.question_count or 5,
        job_role=current_user.target_role,
        resume_text=resume_text,
        ai_config=cfg,
    )

    quiz = models.Quiz(
        user_id=current_user.id,
        title=generated["title"],
        category=generated["category"],
        description=generated["description"],
        difficulty=generated.get("difficulty", "Mixed"),
        is_ai_generated=True,
        time_limit_seconds=generated["time_limit_seconds"],
        total_questions=len(generated["questions"]),
    )
    db.add(quiz)
    db.flush()

    for item in generated["questions"]:
        db.add(
            models.QuizQuestion(
                quiz_id=quiz.id,
                question=item["question"],
                options=item["options"],
                correct_answer=item["correct_answer"],
                explanation=item["explanation"],
                difficulty=item["difficulty"],
            )
        )

    db.commit()
    db.refresh(quiz)
    return quiz


@router.get("/quiz/attempts", response_model=List[schemas.quiz.QuizAttemptResponse])
def list_quiz_attempts(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    attempts = (
        db.query(models.QuizAttempt)
        .options(joinedload(models.QuizAttempt.quiz))
        .filter(models.QuizAttempt.user_id == current_user.id)
        .order_by(models.QuizAttempt.created_at.desc())
        .all()
    )
    results = []
    for a in attempts:
        results.append(
            schemas.quiz.QuizAttemptResponse(
                id=a.id,
                quiz_id=a.quiz_id,
                quiz_title=a.quiz.title if a.quiz else "Quiz",
                score=a.score,
                total_questions=a.total_questions,
                correct_count=a.correct_count,
                wrong_count=a.wrong_count,
                percentage=a.percentage,
                user_answers=a.user_answers or {},
                category_breakdown=a.category_breakdown or {},
                created_at=a.created_at,
            )
        )
    return results


@router.get("/quiz/{quiz_id}", response_model=schemas.quiz.QuizDetail)
def get_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    quiz = (
        db.query(models.Quiz)
        .options(joinedload(models.Quiz.questions))
        .filter(
            models.Quiz.id == quiz_id,
            or_(models.Quiz.user_id.is_(None), models.Quiz.user_id == current_user.id),
        )
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return quiz


@router.delete("/quiz/{quiz_id}")
def delete_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    quiz = (
        db.query(models.Quiz)
        .filter(models.Quiz.id == quiz_id, models.Quiz.user_id == current_user.id)
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=404, detail="Custom quiz not found")
    db.delete(quiz)
    db.commit()
    return {"message": "Quiz deleted"}


@router.post("/quiz/{quiz_id}/submit")
def submit_quiz(
    quiz_id: int,
    payload: schemas.quiz.QuizSubmit,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> Dict[str, Any]:
    quiz = (
        db.query(models.Quiz)
        .options(joinedload(models.Quiz.questions))
        .filter(
            models.Quiz.id == quiz_id,
            or_(models.Quiz.user_id.is_(None), models.Quiz.user_id == current_user.id),
        )
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    total = len(quiz.questions)
    correct = 0
    review = []

    for q in quiz.questions:
        chosen = payload.answers.get(q.id)
        is_correct = chosen is not None and int(chosen) == q.correct_answer
        if is_correct:
            correct += 1
        review.append({
            "question_id": q.id,
            "question": q.question,
            "options": q.options,
            "chosen_answer": chosen,
            "correct_answer": q.correct_answer,
            "is_correct": is_correct,
            "explanation": q.explanation,
            "difficulty": q.difficulty,
        })

    wrong = total - correct
    percentage = round((correct / total) * 100, 1) if total > 0 else 0.0

    attempt = models.QuizAttempt(
        user_id=current_user.id,
        quiz_id=quiz.id,
        score=percentage,
        total_questions=total,
        correct_count=correct,
        wrong_count=wrong,
        percentage=percentage,
        user_answers={str(k): v for k, v in payload.answers.items()},
        category_breakdown={quiz.category: percentage},
    )
    db.add(attempt)

    # Update Progress.avg_quiz_score
    db.flush()
    all_attempts = db.query(models.QuizAttempt).filter(models.QuizAttempt.user_id == current_user.id).all()
    avg_quiz = round(sum(a.percentage for a in all_attempts) / len(all_attempts), 1)
    progress = db.query(models.Progress).filter(models.Progress.user_id == current_user.id).first()
    if not progress:
        progress = models.Progress(user_id=current_user.id, avg_quiz_score=avg_quiz)
        db.add(progress)
    else:
        progress.avg_quiz_score = avg_quiz

    db.commit()
    db.refresh(attempt)

    return {
        "attempt_id": attempt.id,
        "quiz_id": quiz.id,
        "quiz_title": quiz.title,
        "score": attempt.score,
        "total_questions": total,
        "correct_count": correct,
        "wrong_count": wrong,
        "percentage": percentage,
        "review": review,
        "created_at": attempt.created_at,
    }
