from pydantic import BaseModel
from datetime import datetime

# Модели для запросов
class UserRegistration(BaseModel):
    name: str
    age: int
    password: str # При регистрации

class LoginData(BaseModel):
    name: str
    password: str

class MessageData(BaseModel):
    text: str
    user_id: int
