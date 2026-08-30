import json
import time
from typing import List, Optional
import uuid

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from sqlalchemy.orm import Session

from src.services.prompt import INSTRUCTIONS
from src.repositories.history_repository import HistoryRepository
from src.repositories.models.history import History
from src.utils.environment import (
    HISTORY_LIMIT,
    OPENAI_API_KEY,
    OPENAI_MODEL,
    QDRANT_URL,
    QDRANT_API_KEY,
    QDRANT_COLLECTION_NAME,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

ASSISTANT_NAME = "Chef Bot"
TOP_K = 15  # suficiente para cubrir consultas cruzadas entre todas las recetas
MIN_SCORE = 0.40  # umbral bajo: el prompt es la barrera contra hallucinaciones


class AgentService:
    def __init__(self, db: Session) -> None:
        self._repo = HistoryRepository(db)
        self._llm = ChatOpenAI(model=OPENAI_MODEL, api_key=OPENAI_API_KEY, temperature=0.7)
        embeddings = OpenAIEmbeddings(model="text-embedding-3-small", api_key=OPENAI_API_KEY)
        qdrant_client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
        self._vectorstore = QdrantVectorStore(
            client=qdrant_client,
            collection_name=QDRANT_COLLECTION_NAME,
            embedding=embeddings,
        )

    async def chat(self, question: str, user: str, session_id: Optional[str]) -> dict:
        is_new_session = not session_id
        if is_new_session:
            logger.info("Creando nueva sesión")
            session_id = str(uuid.uuid4())

        trace_id = str(uuid.uuid4())

        logger.info(
            "Iniciando chat",
            extra={"session_id": session_id, "trace_id": trace_id, "user": user},
        )

        t0 = time.perf_counter()
        history_records = [] if is_new_session else self._repo.get_by_session_id(session_id, limit=HISTORY_LIMIT)
        t_history = time.perf_counter() - t0

        history_messages: List[BaseMessage] = []
        for record in history_records:
            history_messages.append(HumanMessage(content=record.question))
            history_messages.append(AIMessage(content=record.answer))

        t0 = time.perf_counter()

        # Recuperar contexto relevante de Qdrant filtrando por score mínimo
        retrieved_pairs = await self._vectorstore.asimilarity_search_with_score(question, k=TOP_K)
        relevant_pairs = [(doc, score) for doc, score in retrieved_pairs if score >= MIN_SCORE]

        if not relevant_pairs:
            result = {
                "answer": "Lo siento, no tengo información sobre ese tema en mi base de recetas.",
                "input_tokens": 0,
                "output_tokens": 0,
            }
            retrieved_contexts = []
        else:
            retrieved_contexts = [doc.page_content for doc, _ in relevant_pairs]
            context = "\n\n".join(retrieved_contexts)

            system_prompt = INSTRUCTIONS.format(
                assistant_name=ASSISTANT_NAME,
                question=question,
                context=context,
            )

            messages: List[BaseMessage] = (
                [SystemMessage(content=system_prompt)] + history_messages + [HumanMessage(content=question)]
            )

            response = await self._llm.ainvoke(messages)

            result = {
                "answer": response.content,
                "input_tokens": (response.usage_metadata or {}).get("input_tokens", 0),
                "output_tokens": (response.usage_metadata or {}).get("output_tokens", 0),
            }

        t_agent = time.perf_counter() - t0

        t0 = time.perf_counter()
        self._repo.save(
            History(
                trace_id=trace_id,
                session_id=session_id,
                question=question,
                answer=result["answer"],
                input_tokens=result["input_tokens"],
                output_tokens=result["output_tokens"],
                user=user,
                retrieved_contexts=json.dumps(retrieved_contexts, ensure_ascii=False) if retrieved_contexts else None,
            )
        )
        t_save = time.perf_counter() - t0

        logger.info(
            "Chat finalizado",
            extra={
                "trace_id": trace_id,
                "session_id": session_id,
                "t_history_ms": round(t_history * 1000, 2),
                "t_agent_ms": round(t_agent * 1000, 2),
                "t_save_ms": round(t_save * 1000, 2),
                "retrieved_contexts_count": len(retrieved_contexts or []),
            },
        )

        return {
            "user": user,
            "answer": result["answer"],
            "session_id": session_id,
            "trace_id": trace_id,
            "retrieved_contexts": retrieved_contexts,
        }

    
