import sys
import os

# Добавляем путь к app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

def test_env_import():
    """Проверяем загрузку SECRET_KEY из .env"""
    try:
        # Импортируем из app (а не из main)
        from main import SECRET_KEY
        print(f"✓ SECRET_KEY загружен: {SECRET_KEY[:15]}..." if len(SECRET_KEY) > 15 else SECRET_KEY)
        
        # Проверяем что не используется дефолтный ключ
        assert SECRET_KEY != "fallback-insecure-key-change-me", "Используется дефолтный ключ!"
        assert len(SECRET_KEY) >= 32, f"Ключ слишком короткий: {len(SECRET_KEY)} символов"
        
    except ImportError as e:
        # Пробуем другой вариант импорта
        try:
            # Если в app есть файл SECRET_KEY.py
            import SECRET_KEY
            print(f"✓ SECRET_KEY загружен из отдельного файла")
        except:
            print(f"✗ Ошибка импорта: {e}")
            print("Содержимое app/:")
            for file in os.listdir(os.path.join(os.path.dirname(__file__), '..', 'app')):
                print(f"  - {file}")
            raise

def test_simple():
    """Простой тест чтобы убедиться что pytest работает"""
    assert 1 + 1 == 2
    print("✓ Базовый тест проходит")