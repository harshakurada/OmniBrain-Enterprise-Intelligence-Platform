import re
import logging
from typing import List, Optional
from pydantic import BaseModel
from backend.app.config.settings import settings
from backend.app.services.pdf_parser import ParsedPage

logger = logging.getLogger("omnibrain.chunking")

# Hard section boundaries: text is never merged across one of these, even if
# the combined result would still fit within chunk_size. "\n\n" separates
# real paragraph/section breaks. Single "\n" is deliberately NOT hard --
# treating every line break as a hard boundary over-fragments normal
# multi-line content (e.g. splitting a section heading like "EDUCATION"
# away from the lines describing that education), so line breaks are
# handled as a *soft* separator instead (see SOFT_SEPARATORS) and
# heading-style lines are promoted to hard breaks explicitly, by
# _insert_heading_breaks.
HARD_SEPARATORS: List[str] = ["\n\n"]

# Soft separators: used both to size-split a single section that is still
# larger than chunk_size, and to merge consecutive pieces of the same
# section back into one coherent chunk. "|" and "•" split on resume-style
# inline field/bullet boundaries, but -- unlike hard separators -- pieces
# on either side still get merged back together (up to chunk_size) by
# _merge_pieces, so a pipe- or bullet-delimited list (e.g. "Python | Java |
# C++") stays one coherent chunk instead of one chunk per item.
SOFT_SEPARATORS: List[str] = ["\n", "|", "•", ". ", " ", ""]

# A heading-style line -- short, no lowercase letters, at least one letter
# (so pure numbers/symbols like "90%" don't count) -- marks the start of a
# new section (e.g. "EDUCATION", "SKILLS & CERTIFICATIONS") even when the
# document has no blank-line/paragraph breaks between sections.
_HEADING_LINE_RE = re.compile(r"^[^a-z\n]{2,40}$")


class TextChunk(BaseModel):
    """A single chunk of text produced by the chunking pipeline."""

    chunk_index: int
    page_number: int
    content: str
    char_count: int


class RecursiveChunkingService:
    """Splits document text into chunks in two tiers:

    1. Hard-split on section-like boundaries (blank line, line break, pipe,
       bullet) -- each resulting section becomes its own chunk (or chunks)
       and is never merged with a neighboring section, so unrelated content
       never ends up sharing a chunk just because it fits in chunk_size.
    2. Any section still larger than chunk_size is further split using a
       recursive, LangChain-`RecursiveCharacterTextSplitter`-like strategy
       over sentence/word/character separators, then merged back into
       overlapping chunks up to chunk_size -- this tier is where
       chunk_overlap applies.
    """

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        separators: Optional[List[str]] = None,
    ):
        self.chunk_size = chunk_size or settings.DEFAULT_CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.DEFAULT_CHUNK_OVERLAP

        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be a positive integer")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")

        # A caller-supplied `separators` list opts out of the hard/soft
        # section-boundary distinction (back-compat: behaves as one flat
        # separator hierarchy, all of it eligible for merging).
        if separators is not None:
            self.hard_separators: List[str] = []
            self.soft_separators = separators
        else:
            self.hard_separators = list(HARD_SEPARATORS)
            self.soft_separators = list(SOFT_SEPARATORS)

    def chunk_document(self, pages: List[ParsedPage]) -> List[TextChunk]:
        """Chunks every page of a parsed document, preserving page numbers
        and assigning a document-wide sequential chunk index.
        """
        chunks: List[TextChunk] = []
        chunk_index = 0

        for page in pages:
            page_text = (page.text or "").strip()
            if not page_text:
                continue

            for piece in self._split_text(page_text, self.chunk_size):
                cleaned = piece.strip()
                if not cleaned:
                    continue
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_index,
                        page_number=page.page_number,
                        content=cleaned,
                        char_count=len(cleaned),
                    )
                )
                chunk_index += 1

        logger.info(f"Generated {len(chunks)} chunk(s) across {len(pages)} page(s).")
        return chunks

    def _split_text(self, text: str, chunk_size: int) -> List[str]:
        """Splits `text` into chunks: hard-bounded sections first (never
        merged across each other), then any oversized section is further
        split/merged over soft separators.
        """
        if self.hard_separators:
            text = self._insert_heading_breaks(text)
        sections = self._split_on_hard_separators(text) if self.hard_separators else [text]
        if not sections:
            return []

        pieces: List[str] = []
        for section in sections:
            if len(section) <= chunk_size:
                pieces.append(section)
            else:
                atomic = self._recursive_split(section, self.soft_separators)
                pieces.extend(self._merge_pieces(atomic, chunk_size, self.chunk_overlap))
        return pieces

    @staticmethod
    def _insert_heading_breaks(text: str) -> str:
        """Inserts a paragraph break before any heading-style line (see
        `_HEADING_LINE_RE`) so it starts a new hard-split section together
        with the lines that follow it, without requiring the source
        document to already have blank-line separators between sections.
        """
        lines = text.split("\n")
        out: List[str] = [lines[0]] if lines else []
        for line in lines[1:]:
            stripped = line.strip()
            if stripped and any(c.isalpha() for c in stripped) and _HEADING_LINE_RE.match(stripped):
                out.append("\n\n" + line)
            else:
                out.append(line)
        return "\n".join(out)

    def _split_on_hard_separators(self, text: str) -> List[str]:
        """Cascades through `self.hard_separators`, splitting every current
        section on each in turn, and returns the final, stripped, non-empty
        sections. Separator characters are discarded (each section becomes
        a standalone chunk, so nothing needs to be reassembled later).
        """
        sections = [text]
        for separator in self.hard_separators:
            next_sections: List[str] = []
            for section in sections:
                next_sections.extend(section.split(separator))
            sections = next_sections
        return [s.strip() for s in sections if s.strip()]

    def _recursive_split(self, text: str, separators: List[str]) -> List[str]:
        """Breaks `text` down using the first usable separator; recurses
        into any resulting piece that is still larger than chunk_size,
        with the remaining (narrower) separators.
        """
        if len(text) <= self.chunk_size:
            return [text] if text else []

        if not separators:
            # Base case: no separators left, hard-slice by character count.
            return [
                text[i : i + self.chunk_size] for i in range(0, len(text), self.chunk_size)
            ]

        separator, remaining_separators = separators[0], separators[1:]

        if separator == "":
            return [
                text[i : i + self.chunk_size] for i in range(0, len(text), self.chunk_size)
            ]

        parts = text.split(separator)
        pieces: List[str] = []
        for idx, part in enumerate(parts):
            # Re-attach the separator except on the very last part.
            fragment = part + separator if idx < len(parts) - 1 else part
            if not fragment:
                continue
            if len(fragment) > self.chunk_size:
                pieces.extend(self._recursive_split(fragment, remaining_separators))
            else:
                pieces.append(fragment)
        return pieces

    def _merge_pieces(self, pieces: List[str], chunk_size: int, overlap: int) -> List[str]:
        """Greedily merges small atomic pieces into chunks up to `chunk_size`,
        carrying `overlap` trailing characters from one chunk into the next.
        """
        if not pieces:
            return []

        chunks: List[str] = []
        current = ""

        for piece in pieces:
            if not current:
                current = piece
                continue

            if len(current) + len(piece) <= chunk_size:
                current += piece
            else:
                chunks.append(current)
                # Carry over trailing characters for continuity, but never let
                # the overlap push the new chunk past chunk_size -- atomic
                # pieces are already <= chunk_size, so the overlap budget
                # simply shrinks (down to zero) to make room for a large piece.
                tail_budget = max(0, chunk_size - len(piece))
                tail_len = min(overlap, tail_budget)
                tail = current[-tail_len:] if tail_len > 0 else ""
                current = self._trim_leading_partial_word(tail) + piece

        if current:
            chunks.append(current)

        return chunks

    @staticmethod
    def _trim_leading_partial_word(tail: str) -> str:
        """Drops a leading partial word from an overlap tail so the next
        chunk starts on a whole word instead of mid-word (character-based
        overlap slicing has no notion of word boundaries otherwise).
        """
        if not tail or tail[0].isspace():
            return tail
        space_idx = tail.find(" ")
        return tail[space_idx + 1 :] if space_idx != -1 else tail
