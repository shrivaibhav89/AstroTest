from fastapi import APIRouter, HTTPException

from server.schemas import KundaliChatRequest, KundaliRequest
from server.services.kundali import answer_kundali_question, calculate_kundali
from server.services.places import search_places

router = APIRouter()


@router.get("/places")
def places(q: str = ""):
    return {"places": search_places(q)}


@router.post("/kundali")
def kundali(payload: KundaliRequest):
    try:
        return calculate_kundali(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/chat")
def chat(payload: KundaliChatRequest):
    try:
        chart = calculate_kundali(payload.kundali)
        return answer_kundali_question(chart, payload.question)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
