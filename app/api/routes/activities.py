from fastapi import APIRouter, HTTPException, Query
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any

router = APIRouter(prefix="/api/v1/activities", tags=["activities"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


_base_now = _now()

_ACTIVITIES: List[Dict[str, Any]] = [
    {
        "id": 1,
        "title": "建筑大赛：未来城市",
        "description": "发挥你的创造力，设计一个富有未来感的城市建筑群。",
        "location": "线上 Creative 服务器",
        "startTime": _iso(_base_now + timedelta(hours=6)),
        "endTime": _iso(_base_now + timedelta(hours=12)),
        "maxParticipants": 50,
        "currentParticipants": 18,
        "participantCount": 18,
        "points": 150,
        "image": "https://picsum.photos/seed/activity1/600/300",
    },
    {
        "id": 2,
        "title": "PvP 挑战赛",
        "description": "组建你的最佳阵容，参加紧张刺激的 PvP 对战。",
        "location": "线下活动室 A3 / 线上直播",
        "startTime": _iso(_base_now - timedelta(hours=1)),
        "endTime": _iso(_base_now + timedelta(hours=2)),
        "maxParticipants": 32,
        "currentParticipants": 28,
        "participantCount": 28,
        "points": 200,
        "image": "https://picsum.photos/seed/activity2/600/300",
    },
    {
        "id": 3,
        "title": "服务器生存周挑战",
        "description": "一周限时活动，完成指定任务即可领取限定称号与奖励。",
        "location": "生存服务器主世界",
        "startTime": _iso(_base_now - timedelta(days=5)),
        "endTime": _iso(_base_now - timedelta(days=2)),
        "maxParticipants": 999,
        "currentParticipants": 240,
        "participantCount": 240,
        "points": 120,
        "image": "https://picsum.photos/seed/activity3/600/300",
    },
]


def _calc_status(activity: Dict[str, Any]) -> str:
    now = _now()
    start = datetime.fromisoformat(activity["startTime"])
    end = datetime.fromisoformat(activity["endTime"])
    if end < now:
        return "ended"
    if start > now:
        return "upcoming"
    return "ongoing"


@router.get("", summary="活动列表")
async def list_activities(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50, alias="pageSize"),
    status: str | None = Query(None),
    search: str | None = Query(None),
):
    items = []
    for activity in _ACTIVITIES:
        computed_status = _calc_status(activity)
        if status and status.lower() not in {computed_status, "all"}:
            continue
        if search:
            keyword = search.lower()
            if keyword not in activity["title"].lower() and keyword not in activity["description"].lower():
                continue
        data = dict(activity)
        data["participantCount"] = data.get("participantCount", data.get("currentParticipants", 0))
        data.setdefault("currentParticipants", data.get("participantCount", 0))
        items.append(data)

    total = len(items)
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    paginated = items[start_idx:end_idx]

    return {
        "code": 0,
        "message": "OK",
        "data": {
            "list": paginated,
            "pagination": {
                "page": page,
                "pageSize": page_size,
                "total": total,
                "totalPages": (total + page_size - 1) // page_size,
            },
        },
    }


@router.post("/{activity_id}/register", summary="报名活动")
async def register_activity(activity_id: int):
    if not any(act["id"] == activity_id for act in _ACTIVITIES):
        raise HTTPException(status_code=404, detail="Activity not found")
    return {"code": 0, "message": "报名成功", "data": {"activityId": activity_id}}
