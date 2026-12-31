"""Read-only local concept index. No prompts, external inference or chat training."""

import logging
import os
from functools import lru_cache

from model_files import assets

# Multiple facets of one fact share an answer. No test data is indexed.
APPLICATION_PROCESS = "Step by step instructions for registering and completing the team signup process"
CONCEPTS = {
    "Registration": [
        "Entry fee and price of joining the hackathon",
        "Does it cost money to take part or is admission free?",
        "Last date to submit an application and sign up before registration closes",
        "How and where to apply for the event",
        APPLICATION_PROCESS,
    ],
    "Eligibility": [
        "Which students qualify for the hackathon?",
        "Do college students pursuing a bachelor degree qualify?",
        "Is participation open to students in every undergraduate year?",
        "Are university undergraduates permitted to enter?",
        "Who is eligible to compete and take part?",
    ],
    "Team size": [
        "How big or small can a group of teammates be?",
        "Maximum number of members in one team",
        "Do I need partners or can I compete by myself?",
        "Can I enter on my own without a team?",
        "Can I compete alone without any teammates?",
    ],
    "Schedule": [
        "When does the hackathon take place and how long does it last?",
        "What day does the event start and finish?",
        "Which dates should I mark on my calendar?",
    ],
    "Venue": [
        "Where is the event taking place? College address and location",
        "Can I attend remotely from home or is attendance in person on campus?",
        "Is this hackathon online or offline?",
        "Will the competition be held virtually or in an auditorium?",
        "Is it possible to participate from home?",
    ],
    "Sponsors": [
        "Which companies and brands sponsored the hackathon?",
        "Who backed and funded this event?",
        "Names of sponsors and industry partners",
    ],
    "Organizers": [
        "Who organized and hosted this hackathon?",
        "Which student clubs ran the event?",
        "Who put the whole thing together?",
        "Who can I reach out to with questions?",
    ],
    "Prizes": [
        "What do the winners walk away with?",
        "Total cash prize pool and awards for the top places",
        "How much money does the runner up receive?",
        "What incentives are awarded to finalists?",
        "What rewards and benefits do the winning teams take home?",
    ],
    "Certificates": [
        "Participation certificates for attendees",
        "Do participants receive merchandise, goodies or swag?",
    ],
    "Selection": [
        "Number of rounds and stages in the competition",
        "How does screening and shortlisting work?",
        "How are teams selected to attend the hackathon?",
        "What is the selection process?",
    ],
    "Judging": [
        "What are the judging criteria?",
        "What qualities are evaluators looking for in a project?",
        "How does the jury evaluate and score projects?",
        "By what criteria are prize winners selected?",
        "How are winning projects chosen by the judges?",
        "What does the judging panel look for in a submission?",
    ],
    "Rules": [
        "Who retains the intellectual property rights to what we build?",
        "Who owns the submitted project and source code?",
        "Do participants need to sign a non disclosure agreement or waiver?",
        "Confidentiality paperwork and legal agreements",
        "What rules and guidelines must we follow?",
    ],
    "Domains": [
        "What themes and technical tracks can we choose from?",
        "Available domains and problem categories",
    ],
    "Participation": [
        "How many participants and teams were shortlisted?",
        "Overall turnout and number of registrations",
    ],
    "Unsupported": [
        "Which team won and what are the names of the winners?",
        "My individual application or payment status",
        "Can I get an exception or change the rules?",
        "Accommodation transport food and travel expenses",
        "Can we modify our team or mix participants from different colleges?",
        "Personal phone number and email address",
        "Future hackathon editions and registration for next year",
        "When is the project submission deadline?",
        "Can we use existing code, AI or external tools?",
        "Do you issue recommendation letters or proof of attendance?",
        "Are there separate awards per track or special category?",
    ],
}


# Resolve the meaning of a short reference *within* the previous fact.
FACETS = {
    "Registration": {
        "cost": "What would I need to pay? Does signing up cost anything?",
        "deadline": "By what date do I have to do that? When is the cutoff?",
    },
    "Team size": {
        "minimum": "Can I do it alone? What is the smallest group allowed?",
        "maximum": "What is the upper limit? How many at most?",
    },
    "Prizes": {
        "total": "How much altogether? What is the grand total?",
        "benefits": "Any extras besides the money? Other perks or goodies?",
    },
    "Schedule": {
        "venue": "Where exactly? At which location does it happen?",
        "length": "How long does it last? When does it finish?",
    },
}


class Index:
    def __init__(self):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tokenizer, model = assets()
        self.np = np
        self.tokenizer = Tokenizer.from_file(tokenizer).compile()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            model, options, providers=["CPUExecutionProvider"]
        )
        self.rows = [
            (topic, text) for topic, items in CONCEPTS.items() for text in items
        ]
        self.matrix = np.stack([self.vector(text) for _, text in self.rows])

        self.facets = {
            topic: [(key, self.vector(value)) for key, value in items.items()]
            for topic, items in FACETS.items()
        }

    def facet(self, topic, text):
        vector = self.vector(text)
        return max(
            (float(embedding @ vector), key) for key, embedding in self.facets[topic]
        )

    def vector(self, text):
        np = self.np
        # Unpadded single sentences: every output token participates in mean pooling.
        ids = np.asarray(
            [self.tokenizer.encode(text, padding=None).ids], dtype=np.int64
        )
        hidden = self.session.run(
            None,
            {
                "input_ids": ids,
                "attention_mask": np.ones_like(ids),
                "token_type_ids": np.zeros_like(ids),
            },
        )[0]
        pooled = hidden[0].mean(axis=0)
        return pooled / max(np.linalg.norm(pooled), 1e-9)

    def rank(self, text):
        scores = self.matrix @ self.vector(text)
        best = {}
        for (topic, concept), score in zip(self.rows, scores, strict=True):
            if topic not in best or score > best[topic]["score"]:
                best[topic] = {
                    "topic": topic,
                    "concept": concept,
                    "score": round(float(score), 4),
                }
        return sorted(best.values(), key=lambda row: row["score"], reverse=True)


@lru_cache(maxsize=1)
def index():
    if os.getenv("RELAY_RULES_ONLY") == "1":
        return None
    try:
        return Index()
    except (ImportError, OSError, ValueError, RuntimeError, AttributeError) as error:
        logging.getLogger(__name__).warning(
            "MiniLM unavailable (%s), using rules only.", type(error).__name__
        )
        return None
