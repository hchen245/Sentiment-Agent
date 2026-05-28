from __future__ import annotations

from typing import List

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from .agent import ModelResponseParseError, SentimentAgentError, sentiment_agent
from .config import settings
from .models import (
    AnalyzeRequest,
    AnalyzeResponse,
    BatchAnalyzeRequest,
    BatchAnalyzeResponse,
    ErrorResponse,
)
from .utils import configure_logging, log_structured


configure_logging(settings.log_level)

app = FastAPI(title=settings.app_name)


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    log_structured(
        "http_request",
        method=request.method,
        path=request.url.path,
        client=str(request.client),
    )
    response = await call_next(request)
    log_structured(
        "http_response",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
    )
    return response


@app.get("/health", summary="Health check")
async def health() -> dict:
    return {"status": "ok", "env": settings.environment}


@app.post(
    "/analyze",
    response_model=AnalyzeResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    try:
        result = await sentiment_agent.analyze_text(
            request.text, duplicate_count=request.duplicate_count
        )
        return AnalyzeResponse(**result.dict())
    except ModelResponseParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse model response: {exc}",
        )
    except SentimentAgentError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Upstream model error: {exc}",
        )


@app.post(
    "/batch-analyze",
    response_model=BatchAnalyzeResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def batch_analyze(request: BatchAnalyzeRequest) -> BatchAnalyzeResponse:
    try:
        if request.duplicate_counts is not None and len(request.duplicate_counts) != len(
            request.texts
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="duplicate_counts length must match texts length.",
            )

        results: List[AnalyzeResponse] = []
        for idx, text in enumerate(request.texts):
            duplicate_count = (
                request.duplicate_counts[idx] if request.duplicate_counts else 0
            )
            result = await sentiment_agent.analyze_text(
                text, duplicate_count=duplicate_count
            )
            results.append(AnalyzeResponse(**result.dict()))
        return BatchAnalyzeResponse(results=results)
    except ModelResponseParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse model response: {exc}",
        )
    except SentimentAgentError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Upstream model error: {exc}",
        )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    log_structured(
        "http_exception",
        path=request.url.path,
        status_code=exc.status_code,
        detail=str(exc.detail),
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(detail=str(exc.detail)).dict(),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    log_structured("unhandled_exception", path=request.url.path, error=str(exc))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            detail="Internal server error", error_code="internal_error"
        ).dict(),
    )

