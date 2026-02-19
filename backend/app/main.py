from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, Security, Response
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
#from sqlalchemy import text
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from typing import Optional
from fastapi_jwt import JwtAuthorizationCredentials, JwtAccessBearer
from passlib.context import CryptContext
import os
import jwt
import functools
# Загружаем переменные из .env
from dotenv import load_dotenv

load_dotenv()

# Импортируем зависимые файлы
from .db import get_db, Base, engine
from .models import User, Message # SQLAlchemy модели из БД
from .schemas import UserRegistration, LoginData  # Pydantic  модель

# Получаем секрет из переменных окружения
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 120 # Время жизни токена


if not SECRET_KEY:
    print("ВНИМАНИЕ: JWT_SECRET_KEY не установлен, используем дефолтный ключ")
    SECRET_KEY = "fallback-insecure-key-change-me"

# Инициализация OAuth2
oauth2_sceme = OAuth2PasswordBearer(tokenUrl="login")

app = FastAPI(title="OnlineChat", version="1.0")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ______________Временное решение и знакомство с websocket


class ConnectionManager:

    def __init__(self):
        self.active_connections = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

html = """

<!DOCTYPE html>

<html>
    <head>
        <title>FastAPI WebSocket Test</title>
    </head>

    <body>

        <h1>WebSocket Test Client</h1>

        <div id="messages"></div>
        <input type="text" id="messageText" placeholder="Type a message...">
        <button onclick="sendMessage()">Send</button>
        <script>
            var ws = new WebSocket("ws://localhost:8000/ws");
            ws.onmessage = function(event) {

                var messages = document.getElementById('messages');
                var message = document.createElement('div');
                message.textContent = event.data;
                messages.appendChild(message);
            };

            function sendMessage() {
                var input = document.getElementById('messageText');
                ws.send(input.value);
                input.value = '';

            }

        </script>

    </body>

</html>

"""

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            await manager.broadcast(f"Someone said: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        print("Client disconnected")

@app.get("/")

async def get():

    return HTMLResponse(html)
#Ниже старый код. Трогаю пока websocket

# # Инициализируем JWT c ключом из .env
# access_security = JwtAccessBearer(
#     secret_key=SECRET_KEY,
#     auto_error=True
# )

# для работы с jwt
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired"
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTOTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )


# Зависимость для получения текущего пользователя
async def get_current_user(
    token: str = Depends(oauth2_sceme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = verify_token(token)
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except HTTPException:
        raise credentials_exception
    
    user = db.query(User).filter(User.name == username).first()
    if user is None:
        raise credentials_exception
    
    return user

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
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.name == form_data.username).first()

    if not user or not pwd_context.verify(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # TODO: Генерировать JWT token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.name},  # subject = username
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.name
    }

@app.get("/me")
def get_current_user_info(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "age": current_user.age
    }


# 8. Проверка токена
@app.get("/verify-token")
def verify_token_endpoint(current_user: User = Depends(get_current_user)):
    return {
        "valid": True,
        "user": {
            "id": current_user.id,
            "name": current_user.name
        }
    }