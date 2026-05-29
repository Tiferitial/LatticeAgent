from dotenv import load_dotenv
load_dotenv()

import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# deepseek API
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY")
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEEPSEEK_MODEL = "deepseek-chat"

# Hugginface
HF_MIRROR = "https://hf-mirror.com"
HF_EMBEDDING_MODEL = "BAAI/bge-large-zh-v1.5"

# Chroma
CHROMA_PERSIST_DIR = os.path.join(PROJECT_ROOT, "rag", "chroma_db")
CHROMA_COLLECTION = "lattice_kb"
# 知识库PDF路径
# KNOWLEDGE_PDF_PATH = "./data/点阵结构知识库.pdf"
KNOWLEDGE_MD_PATH = os.path.join(PROJECT_ROOT, "data", "点阵结构知识库.md")
