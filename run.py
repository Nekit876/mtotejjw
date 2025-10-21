import subprocess
import sys
import os

def install_requirements():
    print("📦 Устанавливаю зависимости...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])

def main():
    print("🚀 Запуск бота трансляции Max → Telegram")
    print("=" * 50)
    
    install_requirements()
    
    print("🎯 Запускаю основного бота...")
    print("👑 Админ: 5879544164")
    print("🤖 Токен: 8230223600:AAHjguSZXzEG1bNX0WIPX7scTddSVdc5SFU")
    print("\n🛑 Для остановки: Ctrl+C")
    
    os.execv(sys.executable, [sys.executable, "main_bot.py"])

if __name__ == "__main__":
    main()