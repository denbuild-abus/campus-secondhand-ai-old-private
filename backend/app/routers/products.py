"""分类、商品、收藏、上传。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session, joinedload

from ..ai_client import AiClient, safe_vector_upsert
from ..common import FORBIDDEN, NOT_FOUND, PARAM_ERROR, ApiError
from ..deps import current_user, get_db, optional_user
from ..models import Category, Favorite, Product, User, UserBehavior
from ..serializers import category_to_dict, product_to_dict
from ..sync_worker import wake_worker
from ..uploads import ImageStore, remove_local_file

router = APIRouter(prefix="/api", tags=["商品"])

CONDITIONS = ["全新", "99新", "95新", "9成新", "8成新及以下"]
SORTS = {"latest", "price_asc", "price_desc", "hottest"}


# --------------------------------------------------------------------------- 分类
@router.get("/categories", summary="分类列表")
def list_categories(db: Session = Depends(get_db)):
    rows = db.query(Category).order_by(Category.sort_order.asc(), Category.id.asc()).all()
    on_sale = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.status == "ON_SALE")
        .group_by(Product.category_id)
        .all()
    )
    result = []
    for c in rows:
        d = category_to_dict(c)
        d["productCount"] = int(on_sale.get(c.id, 0))
        result.append(d)
    return result


# --------------------------------------------------------------------------- 上传
class Uploader:
    pass


@router.post("/upload/image", summary="上传图片")
async def upload_image(request: Request, file: UploadFile = File(...), user: User = Depends(current_user)):
    store: ImageStore = request.app.state.image_store
    url, _ = await store.save(file, kind="images")
    return {"url": url}


# --------------------------------------------------------------------------- 商品
class ProductIn(BaseModel):
    title: str = Field(min_length=2, max_length=60)
    description: str = Field(default="", max_length=3000)
    price: float = Field(gt=0, le=9_999_999)
    categoryId: int
    conditionLevel: str = "9成新"
    brand: str | None = Field(default="", max_length=40)
    imageUrls: list[str] = Field(default_factory=list)
    aiGeneratedTitle: str | None = None
    aiGeneratedDescription: str | None = None


def _clean_product_fields(body: ProductIn, db: Session) -> dict[str, Any]:
    title = body.title.strip()
    if len(title) < 2:
        raise ApiError(PARAM_ERROR, "标题至少 2 个字符")
    price = round(float(body.price), 2)
    if price <= 0:
        raise ApiError(PARAM_ERROR, "价格必须大于 0")
    if body.conditionLevel not in CONDITIONS:
        raise ApiError(PARAM_ERROR, "成色取值不合法")
    cat = db.get(Category, body.categoryId)
    if cat is None:
        raise ApiError(PARAM_ERROR, "分类不存在")
    urls: list[str] = []
    for u in body.imageUrls[:9]:
        u = (u or "").strip()
        if u and u not in urls:
            urls.append(u)
    if not urls:
        raise ApiError(PARAM_ERROR, "请至少上传一张商品图片")
    return {
        "title": title,
        "description": (body.description or "").strip(),
        "price": price,
        "category_id": cat.id,
        "condition_level": body.conditionLevel,
        "brand": (body.brand or "").strip(),
        "image_urls": urls,
        "cover_image_url": urls[0],
        "ai_generated_title": (body.aiGeneratedTitle or None),
        "ai_generated_description": (body.aiGeneratedDescription or None),
    }


def _record_behavior(db: Session, user_id: int | None, event_type: str, product: Product, extra: dict | None = None) -> None:
    if user_id is None:
        return
    b = UserBehavior(user_id=user_id, product_id=product.id, event_type=event_type, category_id=product.category_id, extra=str(extra) if extra else None)
    db.add(b)


def _try_sync(ai: AiClient, p: Product) -> bool:
    try:
        return safe_vector_upsert(ai, p)
    except Exception:  # noqa: BLE001
        return False


@router.get("/products", summary="商品列表（分页+筛选+排序）")
def list_products(
    request: Request,
    page: int = Query(1, ge=1),
    pageSize: int = Query(12, ge=1, le=50),
    categoryId: int | None = None,
    keyword: str | None = None,
    minPrice: float | None = Query(None, ge=0),
    maxPrice: float | None = Query(None, ge=0),
    conditionLevel: str | None = None,
    sort: str = "latest",
    sellerId: int | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    viewer: User | None = Depends(optional_user),
):
    if sort not in SORTS:
        sort = "latest"
    q = db.query(Product).options(joinedload(Product.seller), joinedload(Product.category))
    # 可见性规则：
    #  - 非本人视角：一律只能看到 ON_SALE
    #  - 本人视角（带 sellerId=自己 或 status=ALL）：可见全部非 DELETED 状态；可继续用 status 精确筛选
    is_self_view = viewer is not None and sellerId is not None and sellerId == viewer.id
    st = (status or "").upper()
    if is_self_view or st == "ALL":
        if viewer is None or not is_self_view:
            q = q.filter(Product.status == "ON_SALE")
        else:
            q = q.filter(Product.status != "DELETED")
            if st and st != "ALL":
                if st not in ("ON_SALE", "OFF_SHELF", "SOLD"):
                    raise ApiError(PARAM_ERROR, "状态参数不合法")
                q = q.filter(Product.status == st)
    else:
        if st in ("OFF_SHELF", "SOLD"):
            st = "ON_SALE"
        q = q.filter(Product.status == "ON_SALE")
    if sellerId is not None:
        q = q.filter(Product.seller_id == sellerId)
    if categoryId is not None:
        q = q.filter(Product.category_id == categoryId)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        q = q.filter(or_(Product.title.like(kw), Product.description.like(kw), Product.brand.like(kw)))
    if minPrice is not None:
        q = q.filter(Product.price >= minPrice)
    if maxPrice is not None:
        q = q.filter(Product.price <= maxPrice)
    if conditionLevel:
        if conditionLevel not in CONDITIONS:
            raise ApiError(PARAM_ERROR, "成色取值不合法")
        q = q.filter(Product.condition_level == conditionLevel)

    total = q.order_by(None).count()
    if sort == "price_asc":
        q = q.order_by(Product.price.asc(), desc(Product.id))
    elif sort == "price_desc":
        q = q.order_by(Product.price.desc(), desc(Product.id))
    elif sort == "hottest":
        q = q.order_by((func.coalesce(Product.view_count, 0) + 3 * func.coalesce(Product.favorite_count, 0)).desc(), desc(Product.id))
    else:
        q = q.order_by(desc(Product.created_at), desc(Product.id))
    rows = q.offset((page - 1) * pageSize).limit(pageSize).all()

    fav_ids: set[int] = set()
    if viewer is not None and rows:
        fav_ids = {
            fid
            for (fid,) in db.query(Favorite.product_id).filter(Favorite.user_id == viewer.id, Favorite.product_id.in_([r.id for r in rows])).all()
        }
    return {"items": [product_to_dict(r, favorited=r.id in fav_ids) for r in rows], "total": int(total), "page": page, "pageSize": pageSize}


@router.get("/products/{product_id}", summary="商品详情")
def get_product(product_id: int, request: Request, db: Session = Depends(get_db), viewer: User | None = Depends(optional_user)):
    p = db.query(Product).options(joinedload(Product.seller), joinedload(Product.category)).filter(Product.id == product_id).first()
    if p is None or p.status == "DELETED":
        raise ApiError(NOT_FOUND, "商品不存在或已下架")
    if p.status != "ON_SALE" and (viewer is None or viewer.id != p.seller_id):
        raise ApiError(NOT_FOUND, "商品不存在或已下架")
    is_owner = viewer is not None and viewer.id == p.seller_id
    if not is_owner:
        p.view_count = int(p.view_count or 0) + 1
        _record_behavior(db, viewer.id if viewer else None, "VIEW", p)
        db.flush()
    favorited = False
    if viewer is not None:
        favorited = db.query(Favorite.id).filter(Favorite.user_id == viewer.id, Favorite.product_id == p.id).first() is not None
    data = product_to_dict(p, favorited=favorited)
    data["isOwner"] = is_owner
    return data


@router.post("/products", summary="发布商品")
def create_product(body: ProductIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    fields = _clean_product_fields(body, db)
    p = Product(seller_id=user.id, status="ON_SALE", vector_synced=False, **fields)
    db.add(p)
    db.flush()
    p = db.query(Product).options(joinedload(Product.seller), joinedload(Product.category)).filter(Product.id == p.id).first()
    ai: AiClient = request.app.state.ai_client
    if _try_sync(ai, p):
        p.vector_synced = True
    else:
        wake_worker()
    db.flush()
    return product_to_dict(p, favorited=False)


@router.put("/products/{product_id}", summary="编辑商品（仅卖家/管理员）")
def update_product(product_id: int, body: ProductIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None or p.status == "DELETED":
        raise ApiError(NOT_FOUND, "商品不存在")
    if p.seller_id != user.id and user.role != "ADMIN":
        raise ApiError(FORBIDDEN, "无权编辑他人商品")
    fields = _clean_product_fields(body, db)
    old_urls = set(p.get_image_urls())
    for k, v in fields.items():
        if k == "image_urls":
            p.set_image_urls(v)
        else:
            setattr(p, k, v)
    # 已售出的商品不允许重新上架
    if p.status == "SOLD":
        pass
    db.flush()
    p = db.query(Product).options(joinedload(Product.seller), joinedload(Product.category)).filter(Product.id == p.id).first()
    ai: AiClient = request.app.state.ai_client
    if p.status == "ON_SALE" and _try_sync(ai, p):
        p.vector_synced = True
    elif p.status == "ON_SALE":
        p.vector_synced = False
        wake_worker()
    # 清理被移除的本地图片
    uploads_dir = request.app.state.settings.uploads_dir
    for u in old_urls - set(p.get_image_urls()):
        remove_local_file(u, uploads_dir)
    db.flush()
    return product_to_dict(p)


class StatusIn(BaseModel):
    status: str


@router.patch("/products/{product_id}/status", summary="下架/重新上架/标记已售")
def change_status(product_id: int, body: StatusIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.query(Product).options(joinedload(Product.category), joinedload(Product.seller)).filter(Product.id == product_id).first()
    if p is None or p.status == "DELETED":
        raise ApiError(NOT_FOUND, "商品不存在")
    if p.seller_id != user.id and user.role != "ADMIN":
        raise ApiError(FORBIDDEN, "无权操作他人商品")
    st = (body.status or "").upper()
    if st not in ("ON_SALE", "OFF_SHELF", "SOLD"):
        raise ApiError(PARAM_ERROR, "状态不合法")
    if p.status == "SOLD" and st != "SOLD":
        raise ApiError(PARAM_ERROR, "已售出的商品不能重新上架")
    if st == "SOLD" and p.status == "SOLD":
        return product_to_dict(p)
    p.status = st
    ai: AiClient = request.app.state.ai_client
    if st == "ON_SALE":
        p.vector_synced = _try_sync(ai, p)
        if not p.vector_synced:
            wake_worker()
    elif st == "SOLD":
        if ai.enabled:
            res = ai.patch_vector_meta(p.id, {"status": "SOLD"})
            p.vector_synced = bool(res and res.get("ok"))
    else:  # OFF_SHELF：从向量库移除
        if ai.enabled:
            res = ai.delete_vector(p.id)
            # 删除失败也不算致命：检索侧会按本库状态过滤下架商品
            _ = res
        p.vector_synced = False
    db.flush()
    return product_to_dict(p)


@router.delete("/products/{product_id}", summary="删除商品（仅卖家/管理员，从向量库移除）")
def delete_product(product_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if p is None or p.status == "DELETED":
        raise ApiError(NOT_FOUND, "商品不存在")
    if p.seller_id != user.id and user.role != "ADMIN":
        raise ApiError(FORBIDDEN, "无权删除他人商品")
    ai: AiClient = request.app.state.ai_client
    if ai.enabled:
        res = ai.delete_vector(p.id)
        if not res or not res.get("ok"):
            # 删除失败：把状态置为 DELETED 后，检索侧会按本地状态过滤，不会展示
            pass
    old_urls = p.get_image_urls()
    p.status = "DELETED"
    p.vector_synced = False
    db.flush()
    uploads_dir = request.app.state.settings.uploads_dir
    for u in old_urls:
        remove_local_file(u, uploads_dir)
    return {"deleted": True, "id": product_id}


# --------------------------------------------------------------------------- 收藏
@router.post("/products/{product_id}/favorite", summary="收藏")
def favorite(product_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    p = db.get(Product, product_id)
    if p is None or p.status != "ON_SALE":
        raise ApiError(NOT_FOUND, "商品不存在或已下架")
    exists = db.query(Favorite).filter(Favorite.user_id == user.id, Favorite.product_id == product_id).first()
    if exists is None:
        db.add(Favorite(user_id=user.id, product_id=product_id))
        p.favorite_count = int(p.favorite_count or 0) + 1
        _record_behavior(db, user.id, "FAVORITE", p)
        db.flush()
    return {"favorited": True, "favoriteCount": int(p.favorite_count or 0)}


@router.delete("/products/{product_id}/favorite", summary="取消收藏")
def unfavorite(product_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    p = db.get(Product, product_id)
    if p is None:
        raise ApiError(NOT_FOUND, "商品不存在")
    exists = db.query(Favorite).filter(Favorite.user_id == user.id, Favorite.product_id == product_id).first()
    if exists is not None:
        db.delete(exists)
        p.favorite_count = max(0, int(p.favorite_count or 0) - 1)
        db.flush()
    return {"favorited": False, "favoriteCount": int(p.favorite_count or 0)}


@router.get("/favorites", summary="我的收藏")
def list_favorites(
    page: int = Query(1, ge=1),
    pageSize: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    q = (
        db.query(Favorite)
        .options(joinedload(Favorite.product).joinedload(Product.seller), joinedload(Favorite.product).joinedload(Product.category))
        .filter(Favorite.user_id == user.id)
        .order_by(desc(Favorite.created_at), desc(Favorite.id))
    )
    total = q.order_by(None).count()
    rows = q.offset((page - 1) * pageSize).limit(pageSize).all()
    items = []
    for f in rows:
        p = f.product
        if p is None:
            continue
        d = product_to_dict(p, favorited=True)
        d["favoritedAt"] = f.created_at.isoformat() + "Z" if f.created_at else None
        items.append(d)
    return {"items": items, "total": int(total), "page": page, "pageSize": pageSize}


@router.get("/favorites/ids", summary="我的收藏商品 id 列表")
def favorite_ids(db: Session = Depends(get_db), user: User = Depends(current_user)):
    ids = [pid for (pid,) in db.query(Favorite.product_id).filter(Favorite.user_id == user.id).all()]
    return {"ids": ids}
