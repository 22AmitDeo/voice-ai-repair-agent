"""Answers customer questions from data/knowledge, or admits it does not know.

Retrieval is BM25 over one chunk per heading. With about a dozen short entries that is
enough, and it needs no embedding service. Entries carry a Hindi version of the question
so Hindi queries match too.
"""

import re

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.runnables import Runnable
from langsmith import traceable
from pydantic import PrivateAttr
from rank_bm25 import BM25Plus

from . import config
from .models import GroundedAnswer

# Too common to show that a section is about the question. Price words are here on
# purpose: "how much will the repair cost" must not match just any priced item.
COMMON = set("""a an and any are be by can cost costs do does for from get have how i if in is it long me much my need
of on or our pay price repair service the there to we what which will with you your visit during take
का की के को है हैं पर क्या कितना कितनी कितने में से होगा लगता मिलती खर्च रिपेयर विज़िट""".split())
UNKNOWN = GroundedAnswer(answerable=False, answer="", source=None)


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+|[\u0900-\u097F]+", text.lower())


def load_chunks() -> list[Document]:
    chunks = []
    for path in sorted((config.ROOT / "data" / "knowledge").glob("*.md")):
        for section in path.read_text(encoding="utf-8").split("\n## ")[1:]:
            heading = section.split("\n", 1)[0].strip()
            chunks.append(Document(section.strip(), metadata={"file": path.name, "heading": heading}))
    return chunks


class KnowledgeRetriever(BaseRetriever):
    chunks: list[Document]
    k: int = 3
    _index: BM25Plus = PrivateAttr()

    def model_post_init(self, context) -> None:
        self._index = BM25Plus([tokens(c.page_content) for c in self.chunks])

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        return self._index.get_top_n(tokens(query), self.chunks, n=self.k)


class KnowledgeBase:
    def __init__(self, answerer: Runnable | None):
        self.retriever = KnowledgeRetriever(chunks=load_chunks())
        self.answerer = answerer

    @traceable(name="rag_answer", run_type="chain")
    def answer(self, question: str) -> GroundedAnswer:
        docs = self.retriever.invoke(question)
        if self.answerer is None:
            return self._answer_offline(question, docs)
        context = "\n\n".join(f"## {d.page_content}" for d in docs)
        result = self.answerer.invoke({"context": context, "question": question})
        return result if result.answerable and result.answer else UNKNOWN

    @staticmethod
    def _answer_offline(question: str, docs: list[Document]) -> GroundedAnswer:
        """Quote the best section, if its heading covers most of the question's specific words."""
        specific = set(tokens(question)) - COMMON
        best, best_share = None, 0.0
        for doc in docs:
            title = " ".join(doc.page_content.split("\n")[:2])
            share = len(specific & set(tokens(title))) / len(specific) if specific else 0.0
            if share > best_share:
                best, best_share = doc, share
        if best is None or best_share < 0.5:
            return UNKNOWN
        return GroundedAnswer(
            answerable=True, answer=best.page_content.split("\n", 2)[2], source=best.metadata["heading"])
