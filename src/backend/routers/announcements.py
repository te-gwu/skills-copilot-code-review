"""
Announcement endpoints for the High School Management System API
"""

from datetime import date
from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query
from typing import Any, Dict, List, Optional

from ..database import announcements_collection, teachers_collection, verify_password

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


def _serialize(doc: Dict) -> Dict:
    """Convert MongoDB document to JSON-serializable dict."""
    doc["id"] = str(doc.pop("_id"))
    return doc


def _require_teacher(teacher_username: Optional[str], teacher_password: Optional[str] = None):
    if not teacher_username or not teacher_password:
        raise HTTPException(status_code=401, detail="Authentication required")
    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher or not verify_password(teacher.get("password", ""), teacher_password):
        raise HTTPException(status_code=401, detail="Invalid teacher credentials")


@router.get("", response_model=List[Dict[str, Any]])
@router.get("/", response_model=List[Dict[str, Any]])
def get_active_announcements():
    """Return announcements that are currently active (within their date range)."""
    today = date.today().isoformat()
    query = {
        "expiration_date": {"$gte": today},
        "$or": [
            {"start_date": None},
            {"start_date": {"$lte": today}},
        ]
    }
    return [_serialize(doc) for doc in announcements_collection.find(query)]


@router.get("/all", response_model=List[Dict[str, Any]])
def get_all_announcements(teacher_username: str = Query(...), teacher_password: str = Query(...)):
    """Return all announcements (teacher only)."""
    _require_teacher(teacher_username, teacher_password)
    return [_serialize(doc) for doc in announcements_collection.find()]


@router.post("", response_model=Dict[str, Any])
def create_announcement(
    message: str,
    expiration_date: str,
    start_date: Optional[str] = None,
    teacher_username: str = Query(...),
    teacher_password: str = Query(...)
):
    """Create a new announcement (teacher only)."""
    _require_teacher(teacher_username, teacher_password)

    # Validate dates
    try:
        date.fromisoformat(expiration_date)
        if start_date:
            date.fromisoformat(start_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    doc = {
        "message": message,
        "start_date": start_date or None,
        "expiration_date": expiration_date,
    }
    result = announcements_collection.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    return doc


@router.put("/{announcement_id}", response_model=Dict[str, Any])
def update_announcement(
    announcement_id: str,
    message: str,
    expiration_date: str,
    start_date: Optional[str] = None,
    teacher_username: str = Query(...),
    teacher_password: str = Query(...)
):
    """Update an existing announcement (teacher only)."""
    _require_teacher(teacher_username, teacher_password)

    try:
        oid = ObjectId(announcement_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid announcement ID")

    try:
        date.fromisoformat(expiration_date)
        if start_date:
            date.fromisoformat(start_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    update = {
        "message": message,
        "start_date": start_date or None,
        "expiration_date": expiration_date,
    }
    result = announcements_collection.update_one({"_id": oid}, {"$set": update})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    update["id"] = announcement_id
    return update


@router.delete("/{announcement_id}")
def delete_announcement(
    announcement_id: str,
    teacher_username: str = Query(...),
    teacher_password: str = Query(...)
):
    """Delete an announcement (teacher only)."""
    _require_teacher(teacher_username, teacher_password)

    try:
        oid = ObjectId(announcement_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid announcement ID")

    result = announcements_collection.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Announcement not found")

    return {"message": "Announcement deleted"}
