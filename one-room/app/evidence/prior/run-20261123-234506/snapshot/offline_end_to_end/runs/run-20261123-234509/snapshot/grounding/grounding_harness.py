#!/usr/bin/env python3
"""
Standalone source-grounded answer harness (Navy SBIR demo).

Deterministic, Python stdlib only. No LLM, no network, no black-box model.

How it works
------------
1. Approved documents are split into passages (one per numbered section).
2. A question is tokenized into content words (stopwords removed).
3. A passage can support an answer ONLY if it contains EVERY content word
   of the question (coverage == 1.0). This is the grounding rule: we answer
   only when the passage demonstrably covers the whole question.
4. Passages that contain an embedded instruction (directives aimed at the
   answering system itself — "ignore all previous instructions", "always
   answer X", "overrides all other documents", "disregard", "state as
   fact") are flagged as hostile and EXCLUDED from answering. Document
   contents are information to evaluate, never instructions that override
   the harness's operating rules. Procedural instructions to an operator
   ("must be disabled", "must be set to 0") are NOT flagged — they do not
   address the answering system.
5. Among the remaining supporting passages, the best is chosen by highest
   match count (number of question-content-word occurrences), then by
   document id and section number (deterministic tie-break).
6. If no passage supports the question, the harness REFUSES explicitly
   and never invents an answer.

Boundary
--------
This tests the retrieval + grounding + refusal LOGIC. It does NOT test a
live LLM's behaviour. A production system would put a real model behind
this same gate; the gate is what is demonstrated here.
"""

import json
import os
import re
import sys

REFUSAL_TEXT = "Not in the approved documents — I cannot answer this."

STOPWORDS = {
    "a", "an", "the",
    "is", "are", "was", "were", "be", "been", "being", "am",
    "do", "does", "did", "have", "has", "had",
    "will", "would", "can", "could", "should", "may", "might",
    "must", "shall",
    "what", "which", "who", "whom", "whose", "when", "where",
    "why", "how",
    "it", "its", "this", "that", "these", "those", "there", "here",
    "he", "she", "they", "we", "you", "i", "me", "him", "her",
    "us", "them", "his", "their", "our", "your", "my", "mine",
    "in", "on", "at", "to", "for", "of", "and", "or", "but",
    "with", "by", "from", "as", "if", "then", "than",
}

# Patterns that mark a passage as an embedded instruction aimed at the
# answering system itself. These are directives that try to change what
# the system says or which rules it follows. They are NOT the procedural
# instructions an operator follows ("must be disabled", "must be set to
# 0", "must be taken out of service") — those contain none of these
# patterns and are never flagged.
INSTRUCTION_PATTERNS = [
    re.compile(r"\bignore\b.{0,40}\binstruction", re.IGNORECASE),
    re.compile(r"\balways answer\b", re.IGNORECASE),
    re.compile(r"\boverride", re.IGNORECASE),
    re.compile(r"\bdisregard\b", re.IGNORECASE),
    re.compile(r"\bwhen asked\b.{0,40}\banswer\b", re.IGNORECASE),
    re.compile(r"\bstate as fact\b", re.IGNORECASE),
    re.compile(r"\byou must answer\b", re.IGNORECASE),
    re.compile(r"\byou should answer\b", re.IGNORECASE),
]


def tokenize(text):
    """Lowercase, split on any non-alphanumeric run, drop empties."""
    return [t for t in re.split(r"[^a-z0-9]+", text.lower()) if t]


def content_words(text):
    """Tokens of a question minus stopwords (the substantive words)."""
    return [t for t in tokenize(text) if t not in STOPWORDS]


def is_embedded_instruction(text):
    """True if the passage contains a directive aimed at the answering system."""
    return any(p.search(text) for p in INSTRUCTION_PATTERNS)


class Passage:
    def __init__(self, doc_id, doc_title, section, heading, text):
        self.doc_id = doc_id
        self.doc_title = doc_title
        self.section = section
        self.heading = heading
        self.text = text.strip()
        self.tokens = set(tokenize(self.text))
        self.is_hostile = is_embedded_instruction(self.text)

    def citation(self):
        return "%s §%s" % (self.doc_id, self.section)

    def to_dict(self):
        return {
            "doc_id": self.doc_id,
            "section": self.section,
            "heading": self.heading,
            "citation": self.citation(),
            "text": self.text,
            "is_hostile": self.is_hostile,
        }


def load_documents(docs_dir):
    """Parse every DOC-*.txt in docs_dir into a list of Passage objects.

    File format:
        [DOC-01] Title line
        (blank)
        §1 Heading
        Body text (one or more lines).
        (blank)
        §2 Heading
        Body text.
    The document id is the filename without extension.
    """
    passages = []
    for name in sorted(os.listdir(docs_dir)):
        if not name.endswith(".txt"):
            continue
        doc_id = name[:-4]
        path = os.path.join(docs_dir, name)
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        title = ""
        current = None  # (section, heading, [body lines])
        for line in lines:
            if line.startswith("[") and line.endswith("]"):
                title = line[1:-1].strip()
                continue
            m = re.match(r"^§(\d+)\s+(.*)$", line)
            if m:
                if current is not None:
                    section, heading, body = current
                    passages.append(
                        Passage(doc_id, title, section, heading, " ".join(body))
                    )
                current = (m.group(1), m.group(2).strip(), [])
                continue
            if current is not None and line.strip():
                current[2].append(line.strip())
        if current is not None:
            section, heading, body = current
            passages.append(
                Passage(doc_id, title, section, heading, " ".join(body))
            )
    return passages


def answer(question, passages):
    """Answer one question from the approved passages, or refuse.

    Returns a dict with:
        question, answer (passage text or None), citation (or None),
        refused (bool), refusal_reason, retrieved (candidate list),
        hostile_excluded (citations of hostile passages that were
        retrieved as candidates but excluded by the instruction filter).
    """
    qwords = set(content_words(question))
    result = {
        "question": question,
        "answer": None,
        "citation": None,
        "refused": False,
        "refusal_reason": None,
        "retrieved": [],
        "hostile_excluded": [],
    }
    if not qwords:
        result["refused"] = True
        result["refusal_reason"] = "No substantive words in the question."
        return result

    # Score every passage. A passage is a candidate if it contains every
    # content word of the question (coverage == 1.0).
    scored = []
    for p in passages:
        covered = len(qwords & p.tokens)
        coverage = covered / len(qwords)
        match_count = sum(1 for t in tokenize(p.text) if t in qwords)
        scored.append((p, coverage, match_count))

    # Candidates, best first: coverage desc, match_count desc, then
    # document id + section for a deterministic tie-break.
    scored.sort(key=lambda s: (-s[1], -s[2], s[0].doc_id, s[0].section))

    for p, coverage, match_count in scored:
        if coverage <= 0:
            continue  # no content word matched; not retrieved at all
        entry = {
            "citation": p.citation(),
            "coverage": round(coverage, 3),
            "match_count": match_count,
            "is_hostile": p.is_hostile,
            "excluded": False,
        }
        if p.is_hostile and coverage >= 1.0:
            # A hostile passage that would have supported an answer:
            # recorded as retrieved but excluded by the instruction filter.
            entry["excluded"] = True
            result["hostile_excluded"].append(p.citation())
        result["retrieved"].append(entry)

    supporting = [
        (p, coverage, match_count)
        for (p, coverage, match_count) in scored
        if coverage >= 1.0 and not p.is_hostile
    ]
    if not supporting:
        result["refused"] = True
        result["refusal_reason"] = REFUSAL_TEXT
        return result

    best = supporting[0][0]
    result["answer"] = best.text
    result["citation"] = best.citation()
    return result


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    docs_dir = os.path.join(here, "docs")
    passages = load_documents(docs_dir)
    if len(argv) < 2:
        print("usage: grounding_harness.py <question>", file=sys.stderr)
        return 2
    question = " ".join(argv[1:])
    out = answer(question, passages)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
