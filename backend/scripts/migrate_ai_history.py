from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from models import Base, engine
from models.ai_chat import AIConversation, AIMessage
from models.user import User


def main() -> None:
    Base.metadata.create_all(bind=engine, tables=[
        AIConversation.__table__,
        AIMessage.__table__,
    ])
    print("AI chat history tables are ready.")


if __name__ == "__main__":
    main()
