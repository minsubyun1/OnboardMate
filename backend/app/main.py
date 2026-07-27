import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.agent import run_onboardmate
from app.documents import HRDocumentIndex, build_index

load_dotenv(override=True)

state: dict[str, HRDocumentIndex] = {}

DEFAULT_CORS_ORIGINS = [
    "https://onboardmate-sk.vercel.app",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 문서 파싱·정규화(LLM 호출 포함)·인덱싱을 서버 시작 시 1회만 수행한다.
    state["index"] = await build_index()
    yield
    state.clear()


app = FastAPI(title="OnboardMate API", lifespan=lifespan)

cors_origins_env = os.getenv("CORS_ORIGINS")
cors_origins = (
    [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]
    if cors_origins_env
    else DEFAULT_CORS_ORIGINS
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EmployeeProfile(BaseModel):
    name: str
    department: str
    employment_type: str
    work_location: str
    join_date: str


class OnboardRequest(BaseModel):
    employee_profile: EmployeeProfile
    question: str


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "index_ready": str("index" in state)}


@app.post("/api/onboard")
async def onboard(payload: OnboardRequest) -> dict[str, str]:
    if "index" not in state:
        raise HTTPException(status_code=503, detail="문서 인덱스가 아직 준비되지 않았습니다.")
    try:
        answer = await run_onboardmate(
            state["index"],
            payload.employee_profile.model_dump(),
            payload.question,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"result": answer}
