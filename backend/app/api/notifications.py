from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Notification

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _out(n: Notification) -> dict:
    return {"id": n.id, "type": n.type, "title": n.title, "message": n.message,
            "is_read": n.is_read, "is_demo": n.is_demo, "created_at": n.created_at}


@router.get("")
def list_notifications(unread_only: bool = False, page: int = Query(1, ge=1),
                       page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    q = db.query(Notification)
    if unread_only:
        q = q.filter(Notification.is_read.is_(False))
    total = q.count()
    rows = q.order_by(desc(Notification.created_at)).offset((page - 1) * page_size).limit(page_size).all()
    unread = db.query(func.count(Notification.id)).filter(Notification.is_read.is_(False)).scalar() or 0
    return {"items": [_out(n) for n in rows], "total": total, "unread": unread, "page": page, "page_size": page_size}


@router.post("/read-all")
def read_all(db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.post("/{notif_id}/read")
def read_one(notif_id: int, db: Session = Depends(get_db)):
    n = db.get(Notification, notif_id)
    if not n:
        raise HTTPException(404, "Notification not found")
    n.is_read = True
    db.commit()
    return _out(n)