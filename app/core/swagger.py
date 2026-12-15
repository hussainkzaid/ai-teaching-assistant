from fastapi import FastAPI

OPENAPI_TAGS = [
    {"name": "system", "description": "فحص حالة خدمة المساعد التعليمي."},
    {"name": "auth", "description": "تسجيل المستخدمين وإصدار وتحديث وإلغاء رموز الدخول."},
    {"name": "courses", "description": "إنشاء المقررات الدراسية وإدارتها."},
    {"name": "files", "description": "رفع ملفات المقرر واستعراضها."},
    {"name": "content", "description": "إنشاء المحتوى التعليمي واستعراضه وحذفه."},
    {
        "name": "reviews",
        "description": "مراجعة المحتوى المُنشأ وتعديله واعتماده أو رفضه.",
    },
    {"name": "submissions", "description": "إرسال إجابات الطلاب واستعراضها."},
    {
        "name": "grading",
        "description": "اقتراح الدرجات واعتمادها واستعراض نتائج الطلاب.",
    },
]


def configure_swagger(app: FastAPI, *, title: str) -> None:
  app.title = title
  app.description = (
      "توثيق واجهة برمجة تطبيقات المساعد التعليمي. "
      "استخدم Swagger لتجربة المسارات ومراجعة بيانات الطلب والاستجابة."
  )
  app.version = "1.0.0"
  app.openapi_tags = OPENAPI_TAGS
