"""山野智行 ES 索引初始化"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.es_service import create_all_indexes

if __name__ == "__main__":
    print("Creating ES indexes...")
    create_all_indexes()
    print("Done! Created: routes, products, qa, hiking_buddies")
