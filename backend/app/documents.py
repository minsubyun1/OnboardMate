"""문서 파싱 → 정규화 → 청킹 → 검색 인덱스.

OnboardMate_AI.ipynb의 섹션 1~5(문서 로드, Document Normalizer, 청킹, 벡터 인덱스, Tool)를
그대로 옮긴 모듈입니다. 사내 문서는 요청마다 바뀌지 않으므로, 서버 시작 시 한 번만
정규화·인덱싱하고 이후 요청들은 완성된 인덱스를 공유합니다.
"""

import os
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pptx import Presentation
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from crewai import Agent, Crew, Process, Task
from crewai.tools import tool

from app.llm import get_llm

DOCS_DIR = Path(__file__).resolve().parent.parent / "onboardmate_docs"
TOP_K = 7

DATE_PATTERN = re.compile(r"(20\d{2})[-./년\s]+(\d{1,2})[-./월\s]+(\d{1,2})")
YEAR_PATTERN = re.compile(r"20\d{2}")
PAGE_MARKER = re.compile(r"<<PAGE (\d+)>>\s*")


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def extract_effective_date(text: str, filename: str) -> str:
    match = DATE_PATTERN.search(text)
    if match:
        y, m, d = match.groups()
        return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    year_match = YEAR_PATTERN.search(filename)
    return f"{year_match.group(0)}-01-01" if year_match else "1900-01-01"


def parse_pdf(path: Path) -> list[dict[str, Any]]:
    reader = PdfReader(str(path))
    full_preview = " ".join((p.extract_text() or "") for p in reader.pages[:2])
    effective_date = extract_effective_date(full_preview, path.name)
    records = []
    for page_no, page in enumerate(reader.pages, start=1):
        text = normalize_text(page.extract_text() or "")
        if text:
            records.append(
                {
                    "source_file": path.name,
                    "source_type": "PDF",
                    "location_type": "페이지",
                    "location_number": page_no,
                    "effective_date": effective_date,
                    "is_legacy": "구버전" in path.name or "2025" in path.name,
                    "text": text,
                }
            )
    return records


def parse_pptx(path: Path) -> list[dict[str, Any]]:
    prs = Presentation(str(path))
    slides_text = []
    for slide in prs.slides:
        parts = [
            shape.text
            for shape in slide.shapes
            if hasattr(shape, "text") and shape.text
        ]
        slides_text.append(normalize_text(" ".join(parts)))
    preview = " ".join(slides_text[:2])
    effective_date = extract_effective_date(preview, path.name)
    return [
        {
            "source_file": path.name,
            "source_type": "PPTX",
            "location_type": "슬라이드",
            "location_number": i,
            "effective_date": effective_date,
            "is_legacy": "구버전" in path.name or "2025" in path.name,
            "text": text,
        }
        for i, text in enumerate(slides_text, start=1)
        if text
    ]


def load_pages() -> pd.DataFrame:
    if not DOCS_DIR.exists():
        raise FileNotFoundError(f"문서 폴더가 없습니다: {DOCS_DIR.resolve()}")

    page_records: list[dict[str, Any]] = []
    for file_path in sorted(DOCS_DIR.iterdir()):
        if file_path.suffix.lower() == ".pdf":
            page_records.extend(parse_pdf(file_path))
        elif file_path.suffix.lower() == ".pptx":
            page_records.extend(parse_pptx(file_path))

    pages_df = pd.DataFrame(page_records)
    if pages_df.empty:
        raise ValueError("분석할 PDF/PPTX 문서가 없습니다.")
    return pages_df


def build_raw_document_bundle(group: pd.DataFrame) -> str:
    parts = []
    for _, row in group.sort_values("location_number").iterrows():
        parts.append(f"<<PAGE {row['location_number']}>>\n{row['text']}")
    return "\n\n".join(parts)


def parse_normalized_bundle(raw_output: str) -> dict[int, str]:
    matches = list(PAGE_MARKER.finditer(raw_output))
    pages = {}
    for i, match in enumerate(matches):
        page_no = int(match.group(1))
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw_output)
        pages[page_no] = raw_output[start:end].strip()
    return pages


async def normalize_pages(pages_df: pd.DataFrame) -> pd.DataFrame:
    llm = get_llm()

    document_normalizer = Agent(
        role="비정형 사내 문서 정규화 담당자",
        goal=(
            "PDF/PPTX에서 추출한 정돈되지 않은 원문을 페이지/슬라이드 구조를 유지한 채 "
            "AI가 검색·인용하기 쉬운 Markdown으로 표준화한다."
        ),
        backstory=(
            "당신은 어색한 줄바꿈, 뒤섞인 표, 반복되는 머리글/꼬리글처럼 형식이 제각각인 "
            "사내 문서를 정리하는 정규화 담당자입니다. 내용을 새로 만들거나 추측하지 않고 "
            "원문의 의미를 유지한 채 제목, 목록, 표 구조만 Markdown 문법으로 다시 정리합니다. "
            "각 페이지/슬라이드 경계 표시(`<<PAGE n>>`)는 절대 지우거나 합치지 않습니다."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )

    normalize_task = Task(
        description=(
            "문서명: {source_file}\n\n"
            "다음은 PDF/PPTX에서 그대로 추출한 원문입니다. 페이지/슬라이드 경계는 "
            "`<<PAGE n>>` 형식으로 표시되어 있습니다.\n\n"
            "{raw_document}\n\n"
            "정리 규칙:\n"
            "1. 각 `<<PAGE n>>` 마커를 동일한 순서와 번호로 출력에 그대로 남기세요.\n"
            "2. 마커 사이의 본문만 Markdown으로 정리하세요 (제목은 `##`, 목록은 `-`, 표는 Markdown 표 문법).\n"
            "3. 원문에 없는 내용을 추가하거나 숫자·날짜·금액을 바꾸지 마세요.\n"
            "4. 문장이 끊겼거나 줄바꿈이 어색하면 자연스러운 문장으로만 이어붙이세요.\n"
            "5. 페이지를 합치거나 생략하지 마세요."
        ),
        expected_output=(
            "입력과 동일한 개수의 `<<PAGE n>>` 마커를 포함하고, 각 마커 아래에 "
            "정리된 Markdown 본문이 있는 문서 전체"
        ),
        agent=document_normalizer,
    )

    normalizer_crew = Crew(
        agents=[document_normalizer],
        tasks=[normalize_task],
        process=Process.sequential,
        verbose=False,
    )

    normalized_records = []
    for source_file, group in pages_df.groupby("source_file", sort=False):
        raw_bundle = build_raw_document_bundle(group)
        normalize_result = await normalizer_crew.kickoff_async(
            inputs={"source_file": source_file, "raw_document": raw_bundle}
        )
        normalized_pages = parse_normalized_bundle(normalize_result.raw)

        for _, row in group.iterrows():
            cleaned_text = normalized_pages.get(row["location_number"], "").strip()
            record = row.to_dict()
            record["text"] = cleaned_text if cleaned_text else row["text"]
            normalized_records.append(record)

    return pd.DataFrame(normalized_records)


def split_text(text: str, max_chars: int = 850, overlap: int = 120) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = max(0, end - overlap)
    return chunks


def build_chunks(normalized_pages_df: pd.DataFrame) -> pd.DataFrame:
    chunk_records = []
    for _, row in normalized_pages_df.iterrows():
        for chunk_index, chunk_text in enumerate(split_text(row["text"]), start=1):
            chunk_records.append(
                {
                    **row.to_dict(),
                    "chunk_index": chunk_index,
                    "chunk_id": f'{row["source_file"]}::{row["location_number"]}::{chunk_index}',
                    "chunk_text": chunk_text,
                    "search_text": (
                        f'문서 {row["source_file"]} 시행일 {row["effective_date"]} '
                        f'{row["location_type"]} {row["location_number"]} {chunk_text}'
                    ),
                }
            )
    return pd.DataFrame(chunk_records)


class HRDocumentIndex:
    def __init__(self, chunks: pd.DataFrame, backend: str = "tfidf"):
        self.chunks = chunks.reset_index(drop=True).copy()
        self.backend = backend
        self.vectorizer = None
        self.matrix = None
        self.client = None

        if backend == "tfidf":
            self.vectorizer = TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(2, 5),
                min_df=1,
                sublinear_tf=True,
            )
            self.matrix = self.vectorizer.fit_transform(self.chunks["search_text"])
        elif backend == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OpenAI Embeddings를 사용하려면 OPENAI_API_KEY가 필요합니다.")
            from openai import OpenAI

            self.embedding_model = os.getenv(
                "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
            )
            self.client = OpenAI(api_key=api_key)
            response = self.client.embeddings.create(
                model=self.embedding_model,
                input=self.chunks["search_text"].tolist(),
            )
            self.matrix = np.array([item.embedding for item in response.data])
        else:
            raise ValueError("RAG_BACKEND는 tfidf 또는 openai만 지원합니다.")

    def search(self, query: str, top_k: int = TOP_K) -> pd.DataFrame:
        if self.backend == "tfidf":
            query_vec = self.vectorizer.transform([query])
            scores = cosine_similarity(query_vec, self.matrix).ravel()
        else:
            response = self.client.embeddings.create(
                model=self.embedding_model,
                input=[query],
            )
            query_vec = np.array(response.data[0].embedding).reshape(1, -1)
            scores = cosine_similarity(query_vec, self.matrix).ravel()

        result = self.chunks.copy()
        result["similarity"] = scores
        result = result.sort_values(
            ["similarity", "effective_date"], ascending=[False, False]
        )
        return result.head(top_k).reset_index(drop=True)


def format_search_results(df: pd.DataFrame) -> str:
    if df.empty:
        return "검색 결과가 없습니다."
    blocks = []
    for i, row in df.iterrows():
        citation = f'[{row["source_file"]}, {row["location_type"]} {row["location_number"]}]'
        blocks.append(
            f"결과 {i + 1}\n"
            f"- 인용: {citation}\n"
            f"- 시행일: {row['effective_date']}\n"
            f"- 구버전 여부: {'예' if row['is_legacy'] else '아니오'}\n"
            f"- 유사도: {row['similarity']:.4f}\n"
            f"- 내용: {row['chunk_text']}"
        )
    return "\n\n".join(blocks)


def build_search_tools(index: HRDocumentIndex) -> list:
    """인덱스를 클로저로 캡처한 crewai Tool 두 개를 생성한다."""

    @tool("search_onboarding_documents")
    def search_onboarding_documents(query: str) -> str:
        """신입사원 질문과 관련된 사내 규정, 복리후생, IT·보안 문서를 검색한다."""
        return format_search_results(index.search(query, top_k=TOP_K))

    @tool("compare_policy_versions")
    def compare_policy_versions(keyword: str) -> str:
        """동일 정책 키워드에 대한 최신 문서와 구버전 문서를 함께 찾아 시행일과 내용을 비교한다."""
        result = index.search(keyword, top_k=max(12, TOP_K))
        result = result.drop_duplicates(subset=["source_file", "location_number"])
        result = result.sort_values("effective_date", ascending=False)
        return format_search_results(result.head(10))

    return [search_onboarding_documents, compare_policy_versions]


async def build_index() -> HRDocumentIndex:
    """서버 시작 시 1회 호출: 파싱 → 정규화(LLM) → 청킹 → 인덱스 생성."""
    pages_df = load_pages()
    normalized_pages_df = await normalize_pages(pages_df)
    chunks_df = build_chunks(normalized_pages_df)
    backend = os.getenv("RAG_BACKEND", "tfidf").lower()
    return HRDocumentIndex(chunks_df, backend=backend)
