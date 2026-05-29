import os
from langchain_huggingface import HuggingFaceEmbeddings
from config.settings import HF_MIRROR, HF_EMBEDDING_MODEL

os.environ["HF_MIRROR"] = HF_MIRROR
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

def get_embeddings():
    model_path = os.getenv(
        "HF_EMBEDDING_MODEL_PATH",
        HF_EMBEDDING_MODEL,
    )
    return HuggingFaceEmbeddings(
        model_name=model_path,
        model_kwargs={"local_files_only": os.getenv("HF_HUB_OFFLINE") == "1"},
        encode_kwargs={"normalize_embeddings": True},
    )


# e = get_embeddings()
# v = e.embed_query("测试")
# print(len(v))
