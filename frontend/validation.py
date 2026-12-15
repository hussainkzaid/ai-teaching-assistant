"""Client-side checks run before the doctor approves a draft.

They mirror the rules of backend/app/agents/schemas.py so the doctor gets a
clear message in the UI instead of an API error.
"""
import math


def question_problems(q: dict) -> list[str]:
    out = []
    qt = q["question_type"]
    if len(q["question_text"].strip()) < 10:
        out.append("نص السؤال قصير جدًا (١٠ حروف على الأقل).")
    if not q["model_answer"].strip():
        out.append("الإجابة النموذجية فاضية.")
    if qt == "mcq":
        opts = [o.strip() for o in q["options"]]
        if len(opts) != 4 or len(set(opts)) != 4 or any(not o for o in opts):
            out.append("سؤال الاختيار من متعدد لازم يكون فيه ٤ اختيارات مختلفة وغير فاضية.")
        if q["model_answer"] not in opts:
            out.append("الإجابة الصحيحة لازم تكون واحدة من الاختيارات.")
    if qt == "true_false" and q["model_answer"] not in ("True", "False"):
        out.append("إجابة صح/غلط لازم تكون True أو False.")
    if qt == "sql" and not q["model_answer"].strip().lower().startswith(("select", "with")):
        out.append("إجابة SQL لازم تكون استعلام SELECT واحد.")
    if not q["rubric"]:
        out.append("لازم معيار تصحيح واحد على الأقل.")
    elif any(r["points"] <= 0 or len(r["criterion"].strip()) < 3 for r in q["rubric"]):
        out.append("كل معيار لازم يكون له نص ودرجة أكبر من صفر.")
    total = sum(r["points"] for r in q["rubric"])
    if not math.isclose(total, q["points"], abs_tol=0.01):
        out.append(f"مجموع درجات المعايير ({total:g}) لازم يساوي درجة السؤال ({q['points']:g}).")
    if q["points"] <= 0:
        out.append("درجة السؤال لازم تكون أكبر من صفر.")
    return out


def slide_problems(s: dict) -> list[str]:
    out = []
    if len(s["title"].strip()) < 3:
        out.append("عنوان الشريحة قصير جدًا.")
    if not 2 <= len(s["bullets"]) <= 6:
        out.append("الشريحة لازم يكون فيها من ٢ لـ ٦ نقاط.")
    return out


def draft_problems(kind: str, draft: dict) -> dict[str, list[str]]:
    """{item label: [problems]} for every item that has at least one problem."""
    result = {}
    items = draft["questions"] if kind == "content" else draft["slides"]
    if not items:
        result["المسودة"] = ["المسودة فاضية: مفيش " + ("أسئلة" if kind == "content" else "شرائح") + "."]
    for i, item in enumerate(items, 1):
        p = question_problems(item) if kind == "content" else slide_problems(item)
        if p:
            result[("سؤال " if kind == "content" else "شريحة ") + str(i)] = p
    return result


import re as _re


def signup_problems(username: str, name: str, password: str, confirm: str,
                    role: str = "student", invite_code: str = "") -> list[str]:
    """Client-side checks for the sign-up form. The backend must re-check everything."""
    out = []
    if not _re.fullmatch(r"[A-Za-z0-9_]{3,30}", username or ""):
        out.append("اسم المستخدم لازم يكون من 3 لـ 30 حرف إنجليزي أو أرقام أو _ بدون مسافات.")
    if not (name or "").strip():
        out.append("اكتب اسمك.")
    if len(password or "") < 6:
        out.append("كلمة المرور لازم تكون 6 حروف على الأقل.")
    if password != confirm:
        out.append("كلمتين المرور مش متطابقين.")
    if role in ("doctor", "ta") and not (invite_code or "").strip():
        out.append("حسابات الدكتور والمعيد محتاجة كود دعوة.")
    return out


def backend_signup_problems(email: str, phone: str, password: str) -> list[str]:
    """Extra checks in real mode: the Backend needs an email, a phone and a strong password."""
    out = []
    if not _re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""):
        out.append("اكتب إيميل صحيح.")
    if not _re.fullmatch(r"\+?\d{10,15}", phone or ""):
        out.append("رقم التليفون لازم يكون من 10 لـ 15 رقم، وممكن يبدأ بـ +.")
    if not _re.fullmatch(r"(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%?.&-])[A-Za-z\d@$!%?.&-]{8,}", password or ""):
        out.append("كلمة المرور لازم تكون 8 حروف على الأقل وفيها حرف صغير وحرف كبير ورقم وعلامة من @$!%?.&-")
    return out
