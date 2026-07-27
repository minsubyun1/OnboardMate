"""질문마다 실행되는 3개 Agent: Document Analyst → Policy Validator → Onboarding Coach.

OnboardMate_AI.ipynb 섹션 7~9를 옮긴 모듈입니다. Document Normalizer는 문서 준비
단계(app/documents.py)에서 서버 시작 시 1회만 실행되므로 여기서는 다루지 않습니다.
"""

import json

from crewai import Agent, Crew, Process, Task

from app.documents import HRDocumentIndex, build_search_tools
from app.llm import get_llm


def build_crew(index: HRDocumentIndex) -> Crew:
    llm = get_llm()
    tools = build_search_tools(index)

    document_analyst = Agent(
        role="사내 문서 분석 및 지식 관리 담당자",
        goal=(
            "질문과 사원 프로필에 관련된 규정·절차·신청 방법을 검색하고, "
            "문서명·페이지/슬라이드·시행일을 근거로 구조화한다."
        ),
        backstory=(
            "당신은 기업 HR 지식베이스를 관리하는 문서 분석가입니다. "
            "검색 Tool을 사용해 근거를 찾고, 최신 문서와 구버전을 구분합니다. "
            "근거를 찾지 못한 내용은 추측하지 않고 '확인 필요'로 표시합니다."
        ),
        llm=llm,
        tools=tools,
        allow_delegation=False,
        verbose=True,
    )

    policy_validator = Agent(
        role="규정 검증 및 신입사원 안내 담당자",
        goal=(
            "Document Analyst가 찾은 근거만 사용해 신입사원이 이해하기 쉬운 답변을 작성하는 동시에 "
            "근거 오류, 구버전 사용, 정책 충돌과 모호성을 찾아 수정한다."
        ),
        backstory=(
            "당신은 답변 작성과 품질 검증을 함께 담당하는 Policy Validator입니다. "
            "규정, 적용 대상, 신청 절차, 예외와 기한을 분리해 설명하며 각 핵심 문장 뒤에 문서 인용을 붙입니다. "
            "동일 정책의 여러 버전을 반드시 비교하고 시행일이 최신인 문서를 우선합니다. "
            "문서에 없는 일할 계산, 예외 적용, 승인 가능 여부는 임의로 만들지 않고 HR 문의 대상으로 분류합니다."
        ),
        llm=llm,
        tools=tools,
        allow_delegation=False,
        verbose=True,
    )

    onboarding_coach = Agent(
        role="신입사원 온보딩 코치",
        goal=(
            "검증된 답변을 사원 프로필에 맞춰 첫날·첫 주·첫 달 행동 계획과 HR 문의 문구로 변환한다."
        ),
        backstory=(
            "당신은 신입사원이 문서를 읽는 데서 끝나지 않고 실제 행동하도록 돕는 코치입니다. "
            "사실 답변, 근거, 체크리스트, 기한·담당부서, 확인 필요 항목을 하나의 최종 보고서로 통합합니다."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )

    document_task = Task(
        description=(
            "사원 프로필: {employee_profile}\n"
            "질문: {question}\n\n"
            "검색 Tool을 사용해 질문의 각 하위 항목에 관련된 문서를 찾으세요. "
            "복지포인트처럼 연도별로 바뀔 수 있는 항목은 정책 버전 비교 Tool을 반드시 사용하세요.\n"
            "각 근거를 다음 형식으로 정리하세요.\n"
            "- 쟁점\n- 문서명\n- 페이지/슬라이드\n- 시행일\n- 핵심 원문\n- 최신/구버전 판단\n- 추가 확인 필요 여부"
        ),
        expected_output=(
            "질문의 모든 쟁점을 포괄하는 근거 목록. 각 항목에 [문서명, 페이지 N] 또는 "
            "[문서명, 슬라이드 N] 인용과 시행일이 포함되어야 한다."
        ),
        agent=document_analyst,
    )

    validation_task = Task(
        description=(
            "사원 프로필: {employee_profile}\n"
            "질문: {question}\n\n"
            "Document Analyst의 근거만 사용해 질문에 직접 답하면서 동시에 다음을 검증하세요.\n"
            "1. 답변의 각 사실이 인용 원문과 일치하는지 확인\n"
            "2. 2025/2026 문서처럼 정책 충돌이 있는지 확인\n"
            "3. 최신 시행일의 문서를 최종 기준으로 선택\n"
            "4. 문서에 없는 일할 계산·예외·금액을 만들어내지 않았는지 확인\n"
            "5. HR 추가 문의가 필요한 내용을 분리\n"
            "노트북 수령, 보안교육, 복지포인트를 구분하고 적용 대상·시점·장소·담당부서를 설명하세요. "
            "근거가 없는 내용은 단정하지 마세요. 필요하면 Tool로 원문을 다시 검색하고, "
            "핵심 문장마다 문서 인용을 붙인 승인 가능한 답변을 작성하세요."
        ),
        expected_output=(
            "검증을 통과한 신입사원용 답변. 규정 설명과 신청/행동 절차가 구분되고, "
            "채택한 최신 기준과 이유, 발견된 충돌, 삭제/수정한 주장, HR 문의 필요 항목이 포함되어야 한다."
        ),
        agent=policy_validator,
        context=[document_task],
    )

    onboarding_task = Task(
        description=(
            "사원 프로필: {employee_profile}\n"
            "질문: {question}\n\n"
            "앞선 검색·검증 결과를 종합해 최종 온보딩 안내서를 작성하세요. "
            "정확성이 자연스러움보다 우선입니다.\n\n"
            "최종 형식:\n"
            "# OnboardMate 최종 안내\n"
            "## 1. 질문에 대한 답변\n"
            "## 2. 문서 근거 표 (쟁점/결론/문서/위치/시행일)\n"
            "## 3. 맞춤형 체크리스트 (첫날/첫 주/첫 달)\n"
            "## 4. 기한과 담당 부서\n"
            "## 5. 문서 충돌 및 적용 기준\n"
            "## 6. HR 확인 필요 항목\n"
            "## 7. HR 문의 메시지 초안\n\n"
            "구버전과 최신 문서가 충돌했다면 두 값을 모두 공개하고 최신 문서를 선택한 이유를 밝히세요."
        ),
        expected_output=(
            "근거 인용, 개인화 체크리스트, 기한·담당부서, 충돌 설명, HR 문의 초안을 포함한 "
            "실행 가능한 한국어 Markdown 보고서"
        ),
        agent=onboarding_coach,
        context=[document_task, validation_task],
    )

    return Crew(
        agents=[document_analyst, policy_validator, onboarding_coach],
        tasks=[document_task, validation_task, onboarding_task],
        process=Process.sequential,
        verbose=True,
    )


async def run_onboardmate(
    index: HRDocumentIndex, employee_profile: dict, question: str
) -> str:
    crew = build_crew(index)
    result = await crew.kickoff_async(
        inputs={
            "employee_profile": json.dumps(employee_profile, ensure_ascii=False),
            "question": question,
        }
    )
    return result.raw
