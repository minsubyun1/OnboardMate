# OnboardMate AI

사내 문서를 근거로 신입사원별 맞춤 답변과 행동 계획을 제공하는 멀티에이전트 온보딩 코파일럿
<p align="center">
    <img width="40%" height="60%" alt="image"  src="https://github.com/user-attachments/assets/576fc92b-be4f-46e1-af93-5d9bb412ac2d" />
</p>



- **Frontend**: [https://onboardmate-sk.vercel.app/](https://onboardmate-sk.vercel.app/) (Vercel)
- **Backend**: FastAPI, Railway 배포 (공개 URL은 배포 환경에서 관리되며 이 문서에는 별도로 기재하지 않습니다)

## 목차

- [프로젝트 소개](#프로젝트-소개)
- [핵심 기능](#핵심-기능)
- [전체 아키텍처](#전체-아키텍처)
- [멀티에이전트 설계](#멀티에이전트-설계)
- [사용자 요청 처리 흐름](#사용자-요청-처리-흐름)
- [기술 스택](#기술-스택)
- [수업 개념과 프로젝트 적용](#수업-개념과-프로젝트-적용)
- [프로젝트 디렉터리 구조](#프로젝트-디렉터리-구조)
- [로컬 실행 방법](#로컬-실행-방법)
- [환경변수](#환경변수)
- [배포 구조](#배포-구조)
- [수행 역할](#수행-역할)
- [한계와 향후 개선 방향](#한계와-향후-개선-방향)

## 프로젝트 소개

신입사원이 참고해야 하는 취업규칙, 복리후생, 보안 가이드, IT 자산 안내 같은 문서는 부서마다,
연도마다 흩어져 있고, 최신 문서와 구버전 문서가 함께 존재하는 경우가 많습니다. 일반적인 RAG
챗봇은 검색된 문서가 최신인지 구버전인지 구분하지 않고 그대로 답변에 사용할 위험이 있고,
같은 질문이라도 부서·고용 형태·근무지·입사일에 따라 실제로 적용되는 정책이 달라질 수 있습니다.

OnboardMate AI는 이 문제를 해결하기 위해 문서 검색과 답변 검증을 분리한 멀티에이전트 구조를
사용합니다. 문서에서 근거를 찾지 못한 내용은 답변을 추정해서 만들어내지 않고, HR에 확인이
필요한 항목으로 분리해서 안내합니다.

## 핵심 기능

- 신입사원 프로필(이름, 부서, 고용 형태, 근무지, 입사일) 기반 질문 입력
- PDF/PPTX 형태의 사내 문서 파싱 (`pypdf`, `python-pptx`)
- LLM 기반 Document Normalizer가 비정형 원문을 페이지/슬라이드 단위 Markdown으로 정규화
- 정규화된 문서를 청킹하고 문서명·시행일 메타데이터를 유지한 검색 인덱스 구성
- 질문과 관련된 정책 검색 및 최신·구버전 정책 비교
- 문서명, 페이지/슬라이드 번호, 시행일 기반 근거 제시
- 사원 프로필에 맞춘 첫날·첫 주·첫 달 체크리스트 생성
- 문서로 판단할 수 없는 항목을 HR 확인 필요 항목으로 분리
- HR 문의 메시지 초안 생성

## 전체 아키텍처

Document Normalizer는 서버가 시작될 때 사내 문서를 대상으로 한 번만 실행되고, Document
Analyst · Policy Validator · Onboarding Coach는 사용자가 질문을 보낼 때마다 새로 크루를
구성해 실행됩니다.

```mermaid
flowchart TB
    subgraph startup["서버 시작 시 1회 실행"]
        DOCS[("사내 문서\nPDF / PPTX")] --> PARSE["문서 파싱\npypdf / python-pptx"]
        PARSE --> NORM["Document Normalizer Agent\nLLM 기반 페이지 단위 Markdown 정규화"]
        NORM --> CHUNK["청킹 + Metadata\n문서명 · 위치 · 시행일"]
        CHUNK --> INDEX[("TF-IDF 검색 인덱스")]
    end

    subgraph request["질문마다 새로 크루 구성 및 실행"]
        FE["Next.js Frontend"] -->|"POST /api/onboard"| API["FastAPI"]
        API --> ANALYST["Document Analyst\n정책 검색 Tool 호출"]
        INDEX -. 검색 .-> ANALYST
        ANALYST --> VALIDATOR["Policy Validator\n근거 검증 + 답변 작성"]
        VALIDATOR --> COACH["Onboarding Coach\n체크리스트 + HR 문의 초안"]
        COACH --> API
        API -->|"Markdown 결과"| FE
    end
```

## 멀티에이전트 설계

| Agent | 실행 시점 | 역할 |
|---|---|---|
| Document Normalizer | 서버 시작 시 1회 (문서 등록·변경 시) | 비정형 PDF/PPTX 원문을 페이지/슬라이드 단위 Markdown으로 정규화 |
| Document Analyst | 사용자 질문마다 | 검색 Tool로 관련 정책을 찾고 문서명·위치·시행일 기준으로 근거 정리 |
| Policy Validator | 사용자 질문마다 | Document Analyst의 근거만으로 답변을 작성하면서 인용 정확성, 최신·구버전 충돌, 근거 없는 추정 여부를 검증 |
| Onboarding Coach | 사용자 질문마다 | 검증된 답변을 최종 안내서(답변, 근거 표, 체크리스트, HR 확인 항목, 문의 초안)로 변환 |

Document Analyst와 Policy Validator는 `search_onboarding_documents`(정책 검색),
`compare_policy_versions`(동일 정책의 최신·구버전 비교) 두 개의 검색 Tool을 공유해서 사용합니다.

## 사용자 요청 처리 흐름

```
프로필 및 질문 입력
→ 관련 정책 검색 (Document Analyst)
→ 근거 기반 답변 작성 및 검증 (Policy Validator)
→ 최종 안내서 생성 (Onboarding Coach)
  ├─ 질문에 대한 답변
  ├─ 문서 근거 표
  ├─ 첫날 · 첫 주 · 첫 달 체크리스트
  ├─ 기한과 담당 부서
  ├─ 문서 충돌 및 적용 기준
  └─ HR 확인 필요 항목 · 문의 메시지 초안
```

## 기술 스택

| 구분 | 기술 |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, react-markdown / remark-gfm |
| Backend | FastAPI, Python |
| AI Orchestration | CrewAI (Sequential Process) |
| LLM | OpenAI API (`openai/gpt-4o-mini` 기본값) |
| Document Parsing | pypdf, python-pptx |
| Retrieval | TF-IDF + 코사인 유사도 (scikit-learn, 기본값), OpenAI Embeddings (`RAG_BACKEND=openai` 선택 시) |
| Data Handling | pandas |
| API 스키마 검증 | Pydantic (FastAPI 요청/응답 모델) |
| Frontend Deployment | Vercel |
| Backend Deployment | Railway |

## 수업 개념과 프로젝트 적용

**실제 적용한 개념**

- **Transformer 기반 LLM**: OpenAI GPT 계열 모델이 검색된 문서 Context와 사용자 질문을 바탕으로 답변을 생성합니다. CrewAI의 Agent는 동일한 기반 모델에 Role·Goal·Task를 부여해 서로 다른 역할(정규화/검색/검증/코칭)을 수행하도록 구성했습니다.
- **Tokenization과 Context 제약**: 문서 전체를 한 번에 LLM에 넣지 않고, 검색으로 상위 관련 청크(`TOP_K=7`)만 Context로 전달해 불필요한 Token 사용과 Context 손실을 줄였습니다.
- **Chunking**: Document Normalizer가 원문을 페이지/슬라이드 경계(`<<PAGE n>>`)를 유지한 채 Markdown으로 정리한 뒤, 850자 단위(120자 오버랩)로 청크를 나눕니다. 각 청크는 문서명, 페이지/슬라이드 번호, 시행일 Metadata를 함께 유지합니다.
- **RAG**: 질문과 관련된 정책 청크를 검색해 LLM Context로 제공합니다. 현재 구현은 **TF-IDF(char n-gram) 기반 코사인 유사도 검색이 기본값**이며, 별도의 Vector DB는 사용하지 않습니다. `RAG_BACKEND=openai`로 전환하면 OpenAI Embedding + 코사인 유사도를 사용할 수 있지만, 이 경우에도 벡터는 메모리 내 배열로만 관리되고 Vector DB는 사용하지 않습니다.
- **ReAct 방식의 Tool 호출**: Document Analyst와 Policy Validator는 CrewAI의 Tool 호출 루프를 통해 정책 검색 Tool과 버전 비교 Tool을 스스로 판단해 호출하고, 검색 결과를 확인한 뒤 결론을 생성하거나 수정합니다.
- **Structured Reasoning**: Task 설명에서 근거를 쟁점·문서명·위치·시행일·핵심 원문·최신/구버전 판단·확인 필요 여부로 나누어 정리하도록 프롬프트 레벨에서 구조화했습니다. (내부 Chain of Thought 전체를 노출하는 기능은 아닙니다.)
- **Self-Consistency / 교차 검증**: Document Analyst가 만든 잠정 근거를 Policy Validator가 별도로 재검증하고, 최신 문서와 구버전 문서를 함께 비교해 충돌 여부를 판단합니다.
- **CrewAI Sequential Process**: `Process.sequential`로 앞 Task(Document Analyst)의 출력을 다음 Task(Policy Validator, Onboarding Coach)의 Context로 전달해, 검색·검증·행동 계획 생성의 책임을 분리했습니다.

**적용하지 않은 개념 — LSTM**

LSTM은 이 프로젝트에 실제로 적용된 기술이 아닙니다. LSTM은 순차 데이터·시계열 분석에 적합한
모델이고, OnboardMate는 긴 문서와 여러 조건(부서·고용 형태·근무지·입사일) 간의 관계를 분석하는
것이 중요했기 때문에 Transformer 기반 LLM을 선택했습니다. 다만 향후 질문량 추이나 온보딩
적응도처럼 시계열 예측이 필요한 기능을 추가한다면 LSTM 계열 모델을 검토할 수 있습니다.

## 프로젝트 디렉터리 구조

```
OnboardMate/
├── backend/                     FastAPI 백엔드
│   ├── app/
│   │   ├── main.py               FastAPI 앱, /api/health · /api/onboard 라우트
│   │   ├── agent.py              Document Analyst / Policy Validator / Onboarding Coach 정의 및 실행
│   │   ├── documents.py          문서 파싱 → Document Normalizer → 청킹 → 검색 인덱스 → 검색 Tool
│   │   └── llm.py                CrewAI LLM 객체 생성
│   ├── onboardmate_docs/         사내 문서 원본 (PDF/PPTX 데모 데이터)
│   ├── requirements.txt          Python Dependency
│   └── Procfile                  Railway 실행 명령
├── frontend/                     Next.js 프론트엔드
│   ├── src/app/                  App Router 페이지 (page.tsx, layout.tsx 등)
│   ├── src/components/           ChatMessage, ProfileBar, LoadingBubble
│   ├── public/                   정적 자산
│   └── package.json
├── .gitignore
└── README.md
```

## 로컬 실행 방법

### Frontend

```bash
cd frontend
npm install
npm run dev
```

필요한 환경변수 (`.env.local`):

| 변수 | 기본값 |
|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://127.0.0.1:8000` |

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

서버 시작 시 사내 문서 정규화(LLM 호출 여러 번)가 일어나므로 최초 기동이 느릴 수 있습니다.

필요한 환경변수 (`.env`)는 [환경변수](#환경변수) 표를 참고하세요.

## 환경변수

실제 값과 예제 파일은 이 저장소에 포함하지 않습니다. 아래는 코드에서 참조하는 변수 이름입니다.

| 변수 | 사용 위치 | 설명 |
|---|---|---|
| `OPENAI_API_KEY` | Backend | OpenAI API 인증 키 |
| `OPENAI_MODEL_NAME` | Backend | CrewAI Agent가 사용할 LLM 모델 (기본값 `openai/gpt-4o-mini`) |
| `RAG_BACKEND` | Backend | 검색 백엔드 선택. `tfidf`(기본값) 또는 `openai` |
| `OPENAI_EMBEDDING_MODEL` | Backend | `RAG_BACKEND=openai`일 때 사용할 Embedding 모델 (기본값 `text-embedding-3-small`) |
| `CORS_ORIGINS` | Backend | 허용할 Origin 목록(콤마 구분). 기본값은 `https://onboardmate-sk.vercel.app` + `localhost:3000` |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend | FastAPI Backend 주소 |

## 배포 구조

- **Frontend**: Vercel에 Next.js 앱을 배포하고, `NEXT_PUBLIC_API_BASE_URL` 환경변수로 Railway에
  배포된 FastAPI Backend 주소를 가리킵니다.
- **Backend**: Railway에 FastAPI 앱을 배포합니다. `Procfile`의
  `web: uvicorn app.main:app --host 0.0.0.0 --port $PORT` 명령으로 실행되며, `OPENAI_API_KEY` 등
  환경변수는 Railway 프로젝트 환경변수로 관리합니다. CrewAI 멀티에이전트 실행이 수십 초~분 단위로
  걸릴 수 있어, 실행 시간 제한이 짧은 서버리스 대신 Railway를 사용합니다.
- **CORS**: FastAPI `CORSMiddleware`는 기본적으로 `https://onboardmate-sk.vercel.app`과
  로컬 개발 Origin(`localhost:3000`)만 허용합니다. 추가 도메인이 필요하면 `CORS_ORIGINS`
  환경변수에 콤마로 구분해 전달하면 기본값을 덮어씁니다.

## 수행 역할

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/minsubyun1">
        <img src="https://avatars.githubusercontent.com/u/75060858?v=4" width="100px;" alt="윤민섭"/>
        <br />
        <sub><b>윤민섭</b></sub>
      </a>
      <br />
      <sub>Full Stack & AI</sub>
    </td>
  </tr>
</table>

- 서비스 기획 및 요구사항 구체화
- Next.js 기반 Frontend 개발
- FastAPI 기반 Backend API 개발
- Frontend–Backend 연동
- CrewAI 멀티에이전트 구조 설계 (Document Normalizer, Document Analyst, Policy Validator, Onboarding Coach)
- PDF/PPTX 문서 Parsing 및 검색 구조 구현
- Vercel Frontend 배포
- Railway Backend 배포
- 전체 시스템 아키텍처 설계
- GitHub Repository 및 기술 문서 정리

## 한계와 향후 개선 방향

아래 항목은 현재 구현된 기능이 아니라 향후 개선 방향입니다.

- 질문 유형에 따라 필요한 Agent만 선택적으로 실행하는 Agent Routing
- 문서 Hash 기반 증분 정규화 (변경된 문서만 다시 정규화)
- 반복 질문 및 검색 결과 Cache
- TF-IDF와 Embedding을 결합한 Hybrid Search
- PostgreSQL과 pgvector 도입
- Redis Queue 기반 비동기 문서 처리
- 규칙 기반 검증과 LLM Validator를 결합한 이중 검증
- Agent별 Latency, Token 사용량, API 비용 Monitoring
- 기업별 Tenant 분리와 RBAC
- HR 문서 승인·버전 관리 Workflow
