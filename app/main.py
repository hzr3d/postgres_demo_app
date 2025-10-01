# main.py

from fastapi import FastAPI, HTTPException, Request, Body
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from typing import Optional, List
from psycopg.types.json import Json
from db import get_conn, ensure_schema
from decimal import Decimal

app = FastAPI(title="Postgres Demo (FastAPI + psycopg3)")

# ---------- MODELS ----------
class UserIn(BaseModel):
    name: str
    email: str
    balance: Decimal = Field(default=Decimal('0'), max_digits=12, decimal_places=2)
    meta: dict = Field(default_factory=dict)

class UserOut(UserIn):
    id: int

class UserPatch(BaseModel):
    name: Optional[str] = None
    balance: Optional[Decimal] = Field(default=None, max_digits=12, decimal_places=2)
    meta: Optional[dict] = None

# ---------- CONVENIENCE ----------
@app.get("/")
def root():
    return RedirectResponse(url="/docs")

@app.get("/health")
def health():
    return {"status": "ok"}

# ---------- CRUD ----------
@app.post("/users", response_model=UserOut)
def create_user(payload: UserIn):
    ensure_schema()
    sql = """
    INSERT INTO users (name, email, balance, meta)
    VALUES (%s, %s, %s, %s)
    RETURNING id, name, email, balance, meta
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(sql, (payload.name, payload.email, payload.balance, Json(payload.meta)))
                row = cur.fetchone()
                conn.commit()
                return {"id": row[0], "name": row[1], "email": row[2], "balance": row[3], "meta": row[4]}
            except Exception as e:
                conn.rollback()
                raise HTTPException(status_code=400, detail=str(e))

@app.get("/users", response_model=List[UserOut])
def list_users(q: Optional[str] = None, limit: int = 50, offset: int = 0):
    ensure_schema()
    params = []
    base = "SELECT id, name, email, balance, meta FROM users"
    if q:
        base += " WHERE name ILIKE %s OR email ILIKE %s"
        params.extend([f"%{q}%", f"%{q}%"])
    base += " ORDER BY id ASC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(base, params)
            rows = cur.fetchall()
            return [
                {"id": r[0], "name": r[1], "email": r[2], "balance": r[3], "meta": r[4]}
                for r in rows
            ]

@app.get("/users/by_meta", response_model=List[UserOut])
def users_by_meta(key: str, value: str):
    ensure_schema()
    sql = "SELECT id, name, email, balance, meta FROM users WHERE meta ->> %s = %s"
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (key, value))
            rows = cur.fetchall()
            return [
                {"id": r[0], "name": r[1], "email": r[2], "balance": r[3], "meta": r[4]}
                for r in rows
            ]

@app.get("/users/{user_id}", response_model=UserOut)
def get_user(user_id: int):
    ensure_schema()
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, email, balance, meta FROM users WHERE id = %s", (user_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "User not found")
            return {"id": row[0], "name": row[1], "email": row[2], "balance": row[3], "meta": row[4]}

@app.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, patch: UserPatch):
    ensure_schema()
    fields, vals = [], []
    if patch.name is not None:
        fields.append("name=%s"); vals.append(patch.name)
    if patch.balance is not None:
        fields.append("balance=%s"); vals.append(patch.balance)
    if patch.meta is not None:
        fields.append("meta=%s"); vals.append(Json(patch.meta))
    if not fields:
        raise HTTPException(400, "No fields to update")
    sql = f"UPDATE users SET {', '.join(fields)} WHERE id=%s RETURNING id,name,email,balance,meta"
    vals.append(user_id)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(vals))
            row = cur.fetchone()
            if not row:
                conn.rollback()
                raise HTTPException(404, "User not found")
            conn.commit()
            return {"id": row[0], "name": row[1], "email": row[2], "balance": row[3], "meta": row[4]}

@app.delete("/users/{user_id}")
def delete_user(user_id: int):
    ensure_schema()
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id=%s RETURNING id", (user_id,))
            row = cur.fetchone()
            if not row:
                conn.rollback()
                raise HTTPException(404, "User not found")
            conn.commit()
            return {"deleted": row[0]}

# ---------- UPSERT ----------
@app.put("/users/upsert", response_model=UserOut)
def upsert_user(payload: UserIn):
    ensure_schema()
    sql = """
    INSERT INTO users (name, email, balance, meta)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (email)
    DO UPDATE SET name = EXCLUDED.name,
                  balance = EXCLUDED.balance,
                  meta = EXCLUDED.meta
    RETURNING id, name, email, balance, meta
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (payload.name, payload.email, payload.balance, Json(payload.meta)))
            row = cur.fetchone()
            conn.commit()
            return {"id": row[0], "name": row[1], "email": row[2], "balance": row[3], "meta": row[4]}

# ---------- TRANSFER ----------
@app.post("/transfer")
def transfer(
    from_id: int = Body(...),
    to_id:   int = Body(...),
    amount:  Decimal = Body(..., max_digits=12, decimal_places=2)
):
    ensure_schema()
    if amount <= 0:
        raise HTTPException(400, "Amount must be positive")
    if from_id == to_id:
        raise HTTPException(400, "from_id and to_id must be different")
    ids_sorted = sorted([from_id, to_id])
    with get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, balance FROM users WHERE id = ANY(%s) FOR UPDATE", (ids_sorted,))
                rows = cur.fetchall()
                if len(rows) != 2:
                    raise HTTPException(404, "One or both users not found")
                balances = {int(r[0]): r[1] for r in rows}
                if balances[from_id] < amount:
                    raise HTTPException(400, "Insufficient funds")
                cur.execute("UPDATE users SET balance = balance - %s WHERE id = %s", (amount, from_id))
                cur.execute("UPDATE users SET balance = balance + %s WHERE id = %s", (amount, to_id))
            conn.commit()
            return {"status": "ok", "transferred": amount, "from_id": from_id, "to_id": to_id}
        except HTTPException:
            conn.rollback()
            raise
        except Exception as e:
            conn.rollback()
            raise HTTPException(400, str(e))

# ---------- STATS & QUERIES ----------

@app.get("/stats/total_balance")
def total_balance():
    ensure_schema()
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT fn_total_balance()")
            (total,) = cur.fetchone()
            return {"total_balance": total}
