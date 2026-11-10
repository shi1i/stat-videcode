from pydantic import BaseModel


class ReportSection(BaseModel):
    """Секция отчёта: заголовок, тип содержимого, данные."""


class Report(BaseModel):
    """Полный отчёт: метаданные, контекст, данные S2–S3, кандидаты, оценки, критерии, выбор, выводы."""
