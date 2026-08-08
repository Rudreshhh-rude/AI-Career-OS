from app.discord_bot.bot import start_bot

import sys

def check_dependencies():
    missing = []
    try:
        import groq
    except ImportError:
        missing.append("groq")
        
    try:
        import google.generativeai
    except ImportError:
        missing.append("google-generativeai")
        
    if missing:
        print(f"ERROR: Missing provider dependencies: {', '.join(missing)}")
        print("Please install them before starting the Discord Command Center.")
        print(f"Run: pip install {' '.join(missing)}")
        sys.exit(1)

if __name__ == "__main__":
    check_dependencies()
    start_bot()
