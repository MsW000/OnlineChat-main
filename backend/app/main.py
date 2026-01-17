from fastapi import FastAPI, Depends, HTTPException, Security, Response  
#from sqlalchemy import text
from sqlalchemy.orm import Session
from typing import Optional
from fastapi_jwt import JwtAuthorizationCredentials, JwtAccessBearer
from passlib.context import CryptContext
import os
# Загружаем переменные из .env
from dotenv import load_dotenv
load_dotenv()

# Импортируем зависимые файлы
from .db import get_db, Base, engine
from .models import User, Message # SQLAlchemy модели из БД
from .schemas import UserRegistration, LoginData  # Pydantic  модель


app = FastAPI(title="OnlineChat", version="1.0")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Получаем секрет из переменных окружения
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not SECRET_KEY:
    print("ВНИМАНИЕ: JWT_SECRET_KEY не установлен, используем дефолтный ключ")
    SECRET_KEY = "fallback-insecure-key-change-me"

# Инициализируем JWT c ключом из .env
access_security = JwtAccessBearer(
    secret_key=SECRET_KEY,
    auto_error=True
)

# При старте создаём таблицы в БД
@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    print("Таблицы созданы в БД")

@app.get("/")
def root():
    return {"message": "OnlineChat API", "docs": "/docs"}

@app.get("/health")
def health():
    return {"status": "ok"}

# 1. ПОЛУЧЕНИЕ ВСЕХ ПОЛЬЗОВАТЕЛЕЙ
@app.get("/users")
def get_users(db: Session = Depends(get_db)):
    """
    Аналог SQL: SELECT * FROM users
    """
    users = db.query(User).all()
    return [{"id": u.id, "name": u.name, "age": u.age} for u in users]

# 2. СОЗДАНИЕ ПОЛЬЗОВАТЕЛЯ
@app.post("/users")
def create_user(name: str, age: int, db: Session = Depends(get_db)):
    user = User(name=name, age=age)
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return {
        "message": "Пользователь создан",
        "user": {"id": user.id, "name": user.name, "age": user.age}
    }

# 3. ПОЛУЧЕНИЕ СООБЩЕНИЙ
@app.get("/messages")
def get_messages(user_id: Optional[int] = None, db: Session = Depends(get_db)):
    """
    Если user_id указан: SELECT * FROM messages WHERE user_id = ...
    Если не указан: SELECT * FROM messages
    """
    query = db.query(Message)
    
    if user_id:
        query = query.filter(Message.user_id == user_id)
    
    messages = query.order_by(Message.created_at.desc()).all()
    
    return [
        {
            "id": msg.id,
            "text": msg.text,
            "user_id": msg.user_id,
            "created_at": msg.created_at.isoformat(),
            "user_name": msg.user.name  # Берём имя из связанной таблицы
        }
        for msg in messages
    ]

# 4. ОТПРАВКА СООБЩЕНИЯ
@app.post("/messages")
def create_message(text: str, user_id: int, db: Session = Depends(get_db)):
    # Проверяем есть ли пользователь
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # Создаём сообщение
    message = Message(text=text, user_id=user_id)
    db.add(message)
    db.commit()
    db.refresh(message)
    
    return {
        "message": "Сообщение отправлено",
        "id": message.id,
        "text": message.text,
        "user_id": message.user_id,
        "created_at": message.created_at.isoformat()
    }

# 5. Регистрация\логин пользователя
@app.post("/registeration")
def register_user(
    user_data: UserRegistration, 
    db: Session = Depends(get_db)   
):
    # Проверка пользователя на его налчие
    existing = db.query(User).filter(User.name == user_data.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="User already exists")
    
    # Хэшируем пароль
    hashed_password = pwd_context.hash(user_data.password)

    db_user = User(
        name=user_data.name,
        age=user_data.age,
        password_hash=hashed_password  # Сохраняем хэш пароля
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return {"message": "User created", "user_id": db_user.id}

@app.post("/login")
def login_user(
    login_data: LoginData,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.name == login_data.name).first()

    if not user or not pwd_context.verify(login_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentils")

    # TODO: Генерировать JWT token
    return {"message": "Login successful", "user_id": user.id}