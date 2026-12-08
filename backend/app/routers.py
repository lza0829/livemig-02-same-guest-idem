from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app import service

api = APIRouter(prefix="/api")


class 开迁体(BaseModel):
    机号: str = "机甲"
    源宿: str = "宿甲"
    对端宿: str = "宿乙"
    请求键: str | None = None


class 程号体(BaseModel):
    程号: str | None = None


class 废程体(BaseModel):
    程号: str | None = None
    机号: str | None = None


class 撕证体(BaseModel):
    机号: str | None = None
    证号: str | None = None


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "活迁"}


@api.get("/总览")
def 总览():
    return service.总览()


@api.get("/迁成核")
def 迁成核():
    return service.迁成核()


@api.get("/幂迁证")
def 幂迁证(机号: str | None = None):
    return service.幂迁证导出(机号)


@api.get("/双活巡检")
def 双活巡检():
    return service.双活巡检(画红帘=True)


@api.post("/迁面卸净")
def 迁面卸净():
    return service.迁面卸净()


@api.post("/纳入客机")
def 纳入客机():
    return service.纳入客机()


@api.post("/开迁程")
def 开迁程(body: 开迁体):
    return service.开迁程(body.机号, body.源宿, body.对端宿, body.请求键)


@api.post("/废程")
def 废程(body: 废程体):
    return service.废迁程(body.程号, body.机号)


@api.post("/撕幂迁证")
def 撕幂迁证(body: 撕证体):
    return service.撕幂迁证(body.机号, body.证号)


@api.post("/清半截证")
def 清半截证():
    return service.清半截证()


@api.post("/追赶一轮")
def 追赶一轮(body: 程号体 = 程号体()):
    return service.追赶一轮(body.程号)


@api.post("/开窗切轨")
def 开窗切轨(body: 程号体 = 程号体()):
    return service.开窗切轨(body.程号)


@api.post("/对端认领起卷")
def 对端认领起卷(body: 程号体 = 程号体()):
    return service.对端认领起卷(body.程号)


@api.post("/零一主链")
def 零一主链():
    return service.零一主链()
