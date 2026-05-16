from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from collections import defaultdict
from xml.etree import ElementTree
from zipfile import ZipFile

import faiss
from sklearn.feature_extraction.text import TfidfVectorizer
from sentence_transformers import SentenceTransformer


@dataclass
class FAQEntry:
    id: int
    category: str
    question: str
    answer: str

    @property
    def combined_text(self) -> str:
        return f"{self.category}. {self.question} {self.answer}"


class FAQRetriever:
    def __init__(self, faq_path: str | Path, model_name: str = "all-MiniLM-L6-v2") -> None:
        self.faq_path = Path(faq_path)
        self.model_name = model_name
        self.entries: list[FAQEntry] = []
        self.categories: dict[str, list[dict[str, str]]] = {}
        self.encoder = SentenceTransformer(model_name)
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.question_vectors = None
        self.semantic_embeddings = None
        self.index = None
        self.reload()

    def reload(self) -> None:
        self.categories = self.load_faq_file(self.faq_path)

        entries: list[FAQEntry] = []
        idx = 0
        for category, items in self.categories.items():
            for item in items:
                entries.append(
                    FAQEntry(
                        id=idx,
                        category=category,
                        question=item["question"],
                        answer=item["answer"],
                    )
                )
                idx += 1

        self.entries = entries
        documents = [entry.combined_text for entry in self.entries]
        self.question_vectors = self.vectorizer.fit_transform(documents)
        self.semantic_embeddings = self.encoder.encode(
            documents,
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")
        dimension = int(self.semantic_embeddings.shape[1])
        self.index = faiss.IndexFlatIP(dimension)
        self.index.add(self.semantic_embeddings)

    def load_faq_file(self, path: str | Path) -> dict[str, list[dict[str, str]]]:
        file_path = Path(path)
        suffix = file_path.suffix.lower()
        if suffix == ".json":
            with file_path.open("r", encoding="utf-8") as file:
                return json.load(file)
        if suffix == ".docx":
            return self.parse_docx_faq(file_path)
        raise ValueError("Unsupported FAQ file type. Please use JSON or DOCX.")

    def parse_docx_faq(self, path: Path) -> dict[str, list[dict[str, str]]]:
        with ZipFile(path) as archive:
            xml_bytes = archive.read("word/document.xml")

        root = ElementTree.fromstring(xml_bytes)
        namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        table_categories = self._parse_docx_tables(root, namespace)
        if table_categories:
            return table_categories

        paragraphs: list[str] = self._extract_paragraph_lines(root, namespace)
        categories: dict[str, list[dict[str, str]]] = {}
        current_category = "General"
        pending_question: str | None = None
        pending_answer: list[str] = []

        def commit_pending() -> None:
            nonlocal pending_question, pending_answer
            if pending_question:
                categories.setdefault(current_category, []).append(
                    {
                        "question": pending_question.strip(),
                        "answer": " ".join(part.strip() for part in pending_answer if part.strip()).strip(),
                    }
                )
            pending_question = None
            pending_answer = []

        for line in paragraphs:
            stripped = line.strip()
            lower = stripped.lower()

            if lower.startswith("category:"):
                commit_pending()
                current_category = stripped.split(":", 1)[1].strip() or "General"
                categories.setdefault(current_category, [])
                continue

            if lower.startswith("q:") or lower.startswith("question:"):
                commit_pending()
                pending_question = stripped.split(":", 1)[1].strip()
                continue

            if lower.startswith("a:") or lower.startswith("answer:"):
                answer_text = stripped.split(":", 1)[1].strip()
                pending_answer.append(answer_text)
                continue

            if stripped.endswith("?"):
                commit_pending()
                pending_question = stripped
                continue

            pending_answer.append(stripped)

        commit_pending()
        parsed = {category: items for category, items in categories.items() if items}
        if not parsed:
            raise ValueError(
                "Could not detect FAQs in the DOCX file. Use lines like 'Category: HR', 'Question: ...', and 'Answer: ...'."
            )
        return parsed

    def _extract_paragraph_lines(
        self, root: ElementTree.Element, namespace: dict[str, str]
    ) -> list[str]:
        paragraphs: list[str] = []
        for paragraph in root.findall(".//w:body/w:p", namespace):
            texts = [node.text for node in paragraph.findall(".//w:t", namespace) if node.text]
            line = "".join(texts).strip()
            if line:
                paragraphs.append(line)
        return paragraphs

    def _parse_docx_tables(
        self, root: ElementTree.Element, namespace: dict[str, str]
    ) -> dict[str, list[dict[str, str]]]:
        categories: dict[str, list[dict[str, str]]] = defaultdict(list)
        tables = root.findall(".//w:tbl", namespace)
        for table in tables:
            rows = table.findall(".//w:tr", namespace)
            current_category = None
            for row in rows:
                cells = []
                for cell in row.findall("./w:tc", namespace):
                    texts = [node.text for node in cell.findall(".//w:t", namespace) if node.text]
                    value = " ".join(part.strip() for part in texts if part.strip()).strip()
                    cells.append(value)

                cells = [cell for cell in cells if cell]
                if len(cells) < 2:
                    continue

                normalized = [cell.lower() for cell in cells]
                if any("question" == item or "answer" == item or "category" == item for item in normalized):
                    continue

                if len(cells) >= 3:
                    category_candidate, question_candidate, answer_candidate = cells[0], cells[1], cells[2]
                    if self._looks_like_question(question_candidate) and answer_candidate:
                        current_category = category_candidate or current_category or "General"
                        categories[current_category].append(
                            {
                                "question": question_candidate.strip(),
                                "answer": answer_candidate.strip(),
                            }
                        )
                        continue

                if len(cells) == 2 and current_category:
                    question_candidate, answer_candidate = cells[0], cells[1]
                    if self._looks_like_question(question_candidate):
                        categories[current_category].append(
                            {
                                "question": question_candidate.strip(),
                                "answer": answer_candidate.strip(),
                            }
                        )

        return dict(categories)

    def _looks_like_question(self, text: str) -> bool:
        stripped = text.strip()
        lower = stripped.lower()
        question_starters = (
            "what",
            "when",
            "where",
            "who",
            "why",
            "how",
            "is",
            "are",
            "can",
            "does",
            "do",
            "will",
            "should",
        )
        return stripped.endswith("?") or lower.startswith(question_starters)

    def get_categories(self) -> list[str]:
        return list(self.categories.keys())

    def get_questions(self, category: str) -> list[dict[str, str]]:
        return self.categories.get(category, [])

    def search(self, query: str, top_k: int = 3) -> dict[str, Any]:
        if not query.strip():
            return {
                "query": query,
                "match_type": "empty",
                "answer": None,
                "category": None,
                "question": None,
                "related_questions": [],
            }

        query_tfidf = self.vectorizer.transform([query])
        lexical_scores = (query_tfidf @ self.question_vectors.T).toarray().flatten()

        query_embedding = self.encoder.encode(
            [query],
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")
        semantic_scores, semantic_indices = self.index.search(query_embedding, min(top_k, len(self.entries)))
        semantic_map = {
            int(index): float(score)
            for score, index in zip(semantic_scores[0], semantic_indices[0])
            if index >= 0
        }

        combined = []
        for idx, entry in enumerate(self.entries):
            semantic_score = semantic_map.get(idx, 0.0)
            lexical_score = float(lexical_scores[idx])
            exact_question = entry.question.strip().lower() == query.strip().lower()
            total_score = (0.45 * lexical_score) + (0.55 * semantic_score) + (2.0 if exact_question else 0.0)
            combined.append(
                {
                    "entry": entry,
                    "lexical_score": lexical_score,
                    "semantic_score": semantic_score,
                    "score": total_score,
                    "exact_question": exact_question,
                }
            )

        combined.sort(key=lambda item: item["score"], reverse=True)
        best = combined[0] if combined else None
        related = [
            {
                "category": item["entry"].category,
                "question": item["entry"].question,
                "answer": item["entry"].answer,
                "score": round(item["score"], 4),
            }
            for item in combined[:top_k]
            if item["score"] > 0.15
        ]

        if best and (best["exact_question"] or best["score"] >= 0.5):
            return {
                "query": query,
                "match_type": "exact" if best["exact_question"] else "semantic",
                "category": best["entry"].category,
                "question": best["entry"].question,
                "answer": best["entry"].answer,
                "related_questions": related[1:] if len(related) > 1 else [],
            }

        if related:
            return {
                "query": query,
                "match_type": "related",
                "category": None,
                "question": None,
                "answer": None,
                "related_questions": related,
            }

        return {
            "query": query,
            "match_type": "none",
            "category": None,
            "question": None,
            "answer": None,
            "related_questions": [],
        }
