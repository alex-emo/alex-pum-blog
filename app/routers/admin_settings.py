"""后台站点设置接口：读取字段定义、保存改动。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

import logging

from app import models, palette, schemas, site_settings
from app.deps import require_admin, require_admin_csrf

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin-settings"])


def _payload() -> schemas.SiteSettingsOut:
    return schemas.SiteSettingsOut(fields=site_settings.field_meta())


@router.get("/settings", response_model=schemas.SiteSettingsOut)
def read_settings(admin: models.AdminUser = Depends(require_admin)):
    return _payload()


@router.patch("/settings", response_model=schemas.SiteSettingsOut)
def update_settings(
    payload: schemas.SiteSettingsUpdate,
    admin: models.AdminUser = Depends(require_admin_csrf),
):
    try:
        site_settings.save(payload.values)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    # 主体色（或任何外观设置）变化后，立即按当前种子重生成 palette.css
    try:
        palette._palette_cache.clear()
        palette.write_palette(palette.current_seed())
    except Exception:  # noqa: BLE001 - 配色生成失败不应阻断设置保存
        logger.warning("配色文件生成失败（设置已保存）", exc_info=True)
    return _payload()
