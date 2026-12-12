from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)


def _normalize_url_value(value: Any) -> Any:
    """Accept common host/path input while keeping Pydantic's URL validation."""
    if not isinstance(value, str):
        return value
    value = value.strip()
    if not value:
        return None
    if "://" not in value and not value.startswith(("/", "#")):
        return f"https://{value}"
    return value


class DataStatus(str, Enum):
    COMPLETE = "complete"
    CONFIRMED = "confirmed"
    PARTIAL = "partial"
    MISSING = "missing"
    AMBIGUOUS = "ambiguous"
    CONFLICTING = "conflicting"
    INFERRED = "inferred"
    UNVERIFIED = "unverified"
    REJECTED = "rejected"


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_text: str = Field(min_length=1)
    source_start: int | None = Field(default=None, ge=0)
    source_end: int | None = Field(default=None, ge=0)
    evidence_type: str = "explicit"


class SectionBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: DataStatus = DataStatus.UNVERIFIED
    source_text: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: list[Evidence] = Field(default_factory=list)


class RawDate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_value: str
    normalized_value: date | None = None
    precision: str = "unknown"
    calendar: str = "unknown"
    is_approximate: bool = False


class PersonalInfo(SectionBase):
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    full_name: str | None = Field(default=None, max_length=200)
    birth_date: date | None = None
    birth_date_raw: RawDate | None = None
    gender: str | None = Field(default=None, max_length=50)


class ContactInfo(SectionBase):
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    city: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    linkedin: HttpUrl | None = None
    github: HttpUrl | None = None
    website: HttpUrl | None = None

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("linkedin", "github", "website", mode="before")
    @classmethod
    def normalize_urls(cls, value: Any) -> Any:
        return _normalize_url_value(value)


class WorkExperience(SectionBase):
    company_name: str | None = Field(default=None, max_length=200)
    job_title: str | None = Field(default=None, max_length=200)
    duration: str | None = Field(default=None, max_length=100)
    start_date: date | None = None
    end_date: date | None = None
    start_date_raw: RawDate | None = None
    end_date_raw: RawDate | None = None
    is_current: bool = False
    description: str | None = Field(default=None, max_length=4000)
    key_responsibilities: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_date_range(self) -> "WorkExperience":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        return self


class Internship(SectionBase):
    role: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    duration: str | None = Field(default=None, max_length=100)
    responsibilities: list[str] = Field(default_factory=list)
    key_learnings: list[str] = Field(default_factory=list)


class Education(SectionBase):
    institution_name: str | None = Field(default=None, max_length=200)
    degree: str | None = Field(default=None, max_length=150)
    field_of_study: str | None = Field(default=None, max_length=150)
    start_date: date | None = None
    end_date: date | None = None
    start_date_raw: RawDate | None = None
    end_date_raw: RawDate | None = None
    relevant_courses: list[str] = Field(default_factory=list)
    academic_projects: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)


class Skill(SectionBase):
    name: str = Field(min_length=1, max_length=100)
    level: str | None = Field(default=None, max_length=50)


class LanguageSkill(SectionBase):
    name: str = Field(min_length=1, max_length=100)
    level: str | None = Field(default=None, max_length=50)


class Project(SectionBase):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    role: str | None = Field(default=None, max_length=150)
    problem_statement: str | None = Field(default=None, max_length=4000)
    tech_stack: list[str] = Field(default_factory=list)
    key_features: list[str] = Field(default_factory=list)
    outcomes: list[str] = Field(default_factory=list)
    url: HttpUrl | None = None
    start_date: date | None = None
    end_date: date | None = None
    start_date_raw: RawDate | None = None
    end_date_raw: RawDate | None = None

    @field_validator("url", mode="before")
    @classmethod
    def normalize_url(cls, value: Any) -> Any:
        return _normalize_url_value(value)


class Certificate(SectionBase):
    name: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None
    url: HttpUrl | None = None

    @field_validator("url", mode="before")
    @classmethod
    def normalize_url(cls, value: Any) -> Any:
        return _normalize_url_value(value)


class ResumeSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    personal_info: PersonalInfo = Field(default_factory=PersonalInfo)
    contact_info: ContactInfo = Field(default_factory=ContactInfo)
    professional_summary: str | None = Field(default=None, max_length=4000)
    key_strengths: list[str] = Field(default_factory=list)
    career_objective: str | None = Field(default=None, max_length=2000)
    work_experiences: list[WorkExperience] = Field(default_factory=list)
    internships: list[Internship] = Field(default_factory=list)
    educations: list[Education] = Field(default_factory=list)
    skills: list[Skill] = Field(default_factory=list)
    tools_platforms: list[str] = Field(default_factory=list)
    languages: list[LanguageSkill] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    other_projects: list[Project] = Field(default_factory=list)
    certificates: list[Certificate] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)

    @property
    def education(self) -> list[Education]:
        return self.educations

    def evidence_texts(self) -> list[str]:
        sections: list[Any] = [
            self.personal_info,
            self.contact_info,
            *self.work_experiences,
            *self.internships,
            *self.educations,
            *self.skills,
            *self.languages,
            *self.projects,
            *self.certificates,
        ]
        texts: list[str] = []
        for section in sections:
            if section.source_text:
                texts.append(section.source_text)
            for ev in section.evidence:
                texts.append(ev.source_text)
        return texts

    def to_graph(self) -> "ResumeGraph":
        return ResumeGraph.from_resume(self)


class PersonalInfoGraph(BaseModel):
    basic_details: dict[str, Any]
    summary: dict[str, Any]
    core_skills: dict[str, Any]
    additional_info: dict[str, Any]


class EducationGraph(BaseModel):
    degrees: list[Education]
    relevant_courses: list[str]
    academic_projects: list[str]
    achievements: list[str]


class WorkExperienceGraph(BaseModel):
    experiences: list[WorkExperience]
    internships: list[Internship]


class ProjectsGraph(BaseModel):
    projects: list[Project]
    other_projects: list[Project]


class InteractiveSkillsGraph(BaseModel):
    technical_skills: list[Skill]
    tools_platforms: list[str]
    key_questions: list[str]
    live_interaction: list[str]


class ResumeGraph(BaseModel):
    personal_info: PersonalInfoGraph
    education: EducationGraph
    work_experience: WorkExperienceGraph
    projects: ProjectsGraph
    interactive_skills: InteractiveSkillsGraph

    @classmethod
    def from_resume(cls, resume: ResumeSchema) -> "ResumeGraph":
        courses = [
            course
            for edu in resume.educations
            for course in edu.relevant_courses
        ]
        academic_projects = [
            proj
            for edu in resume.educations
            for proj in edu.academic_projects
        ]
        achievements = [
            ach
            for edu in resume.educations
            for ach in edu.achievements
        ]
        return cls(
            personal_info=PersonalInfoGraph(
                basic_details={
                    "full_name": resume.personal_info.full_name,
                    "first_name": resume.personal_info.first_name,
                    "last_name": resume.personal_info.last_name,
                    "location": resume.contact_info.city or resume.contact_info.country,
                    "phone": resume.contact_info.phone,
                    "email": str(resume.contact_info.email) if resume.contact_info.email else None,
                    "linkedin": str(resume.contact_info.linkedin) if resume.contact_info.linkedin else None,
                    "github": str(resume.contact_info.github) if resume.contact_info.github else None,
                },
                summary={
                    "professional_summary": resume.professional_summary,
                    "key_strengths": resume.key_strengths,
                    "career_objective": resume.career_objective,
                },
                core_skills={
                    "skills": resume.skills,
                    "tools_platforms": resume.tools_platforms,
                },
                additional_info={
                    "languages": resume.languages,
                    "certificates": resume.certificates,
                    "interests": resume.interests,
                },
            ),
            education=EducationGraph(
                degrees=resume.educations,
                relevant_courses=courses,
                academic_projects=academic_projects,
                achievements=achievements,
            ),
            work_experience=WorkExperienceGraph(
                experiences=resume.work_experiences,
                internships=resume.internships,
            ),
            projects=ProjectsGraph(
                projects=resume.projects,
                other_projects=resume.other_projects,
            ),
            interactive_skills=InteractiveSkillsGraph(
                technical_skills=resume.skills,
                tools_platforms=resume.tools_platforms,
                key_questions=[
                    "خودتان را معرفی کنید.",
                    "چرا برای این نقش مناسب هستید؟",
                    "نقاط قوت و ضعف شما چیست؟",
                    "چطور مسئله‌ها را حل می‌کنید؟",
                    "پروژه عمیق یا مهم شما کدام است؟",
                ],
                live_interaction=[
                    "مصاحبه آزمایشی هوش مصنوعی",
                    "پرسش و پاسخ رزومه",
                    "پیشنهادهای بهبود",
                    "بهبود تعاملی رزومه",
                ],
            ),
        )


# =============================================================
# Request / Response Endpoint Schemas
# =============================================================
class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_text: Optional[str] = Field(default=None)
    resume_id: Optional[int] = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_source(self) -> "CreateSessionRequest":
        has_text = bool(self.raw_text and self.raw_text.strip())
        if not has_text and self.resume_id is None:
            raise ValueError("ارسال raw_text یا resume_id الزامی است.")
        return self


class SubmitAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(..., min_length=1)

    @model_validator(mode="before")
    @classmethod
    def accept_message_alias(cls, data: Any) -> Any:
        if isinstance(data, dict) and "answer" not in data and "message" in data:
            copied = dict(data)
            copied["answer"] = copied.pop("message")
            return copied
        return data

    @field_validator("answer")
    @classmethod
    def strip_and_require_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("متن پاسخ نمی‌تواند خالی باشد.")
        return stripped


class FinalizeSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, max_length=120)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None
