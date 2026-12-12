"""Контракти даних між агентами рев'ю коду: кожен агент повертає JSON за схемою."""

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "major", "minor"]


class Finding(BaseModel):
    line: int = Field(
        ge=1,
        description="Line number in the numbered input code (1-based) where the problem is",
    )
    severity: Severity = Field(
        description="critical = security hole or crash; major = wrong result; minor = style"
    )
    rule: str = Field(
        description="Short rule id, e.g. PEP8-E501, BUG-OFF-BY-ONE, CWE-89"
    )
    message: str = Field(description="What is wrong in this line, one sentence")
    suggestion: str = Field(
        description="Concrete fix for this line, one sentence or a code fragment"
    )


class StyleReview(BaseModel):
    findings: list[Finding] = Field(
        description="0-8 PEP 8 / readability problems, each tied to an existing line"
    )


class BugReview(BaseModel):
    findings: list[Finding] = Field(
        description="0-8 logic errors and runtime failures, each tied to an existing line"
    )


class SecurityReview(BaseModel):
    findings: list[Finding] = Field(
        description="0-8 vulnerabilities with CWE id in rule, each tied to an existing line"
    )


class LeadFinding(Finding):
    source: Literal["style", "bug", "security"] = Field(
        description="Which reviewer reported the finding"
    )
    priority: int = Field(
        ge=1, le=3, description="1 = fix before merge, 2 = fix soon, 3 = nice to have"
    )


class LeadReview(BaseModel):
    decision: Literal["APPROVE", "REVISE"] = Field(
        description="APPROVE = the merged review is consistent and complete; REVISE = reviewers must recheck"
    )
    summary: str = Field(
        description="2-4 sentences: overall quality and main risks of the code"
    )
    findings: list[LeadFinding] = Field(
        description="Deduplicated findings ordered by priority, max 12"
    )
    comments: list[str] = Field(
        description="If REVISE: at most 4 specific requests to the reviewers; else empty"
    )
