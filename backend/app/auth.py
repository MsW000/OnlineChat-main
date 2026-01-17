import uvicorn
from fastapi import FastAPI, Depends, HTTPException, status, Security
from fastapi_jwt import JwtAccessBearer, JwtAuthorizationCredentials
from pydantic import BaseModel

from .db import get_db, Base, engine
from .models import User, Message

access_security = JwtAccessBearer(secret_key="very_secret_key")


# def login_user(user: User, db: get_db = Depends:(get_db)):
#     user_in_db = db.get_user(user.username, user.password)
#     if user_in_db is None:
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Incorrect username or password",
#             headers={"WWW-Authenticate": "Bearer"},
#         )
#     return access_security.create_access_token(subject=user_in_db.model_dump())

