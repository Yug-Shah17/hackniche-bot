"""Local, reversible inbox triage. Caller serializes writes with BEGIN IMMEDIATE."""

import re
import unicodedata
from functools import lru_cache

from semantic import index

WINDOW = 300
LIMIT = 3
PAGE = 15
PRIORITY = "Safety report"
OVERFLOW = "Handoff limit"
REPEAT = "Already received"
UPDATE = "Report update"

SCHEMA = """
CREATE TABLE IF NOT EXISTS intake(
 id INTEGER PRIMARY KEY REFERENCES messages(id),
 fingerprint TEXT NOT NULL, held TEXT, priority INTEGER DEFAULT 0,
 parent INTEGER REFERENCES tickets(id), copies INTEGER DEFAULT 1);
CREATE INDEX IF NOT EXISTS intake_fingerprint ON intake(fingerprint);
CREATE INDEX IF NOT EXISTS intake_parent ON intake(parent);
CREATE INDEX IF NOT EXISTS intake_held ON intake(id) WHERE held IS NOT NULL;
CREATE INDEX IF NOT EXISTS messages_guest ON messages(guest,id);
"""

# Look for someone reporting harm before screening their quotations or links.
PITCH = re.compile(
    r"\b(?:forex|trading signals?|ready made (?:\w+ ){0,3}(?:projects?|code)|"
    r"(?:concert|fest) (?:tickets?|passes)|(?:insta|instagram|youtube) (?:followers|subs))\b"
)
CALL_TO_BUY = re.compile(
    r"\b(?:dm|msg|ping|inbox|for sale|cheap|half price|buyers|selling|limited slots)\b"
)
INCIDENT = re.compile(
    r"\b(?:(?:need|send|call|get) (?:a |the )?(?:medic|paramedic)|(?:trouble|difficulty) breathing|"
    r"(?:struggling|unable) to breathe|(?:can t|cannot) breathe|"
    r"(?:keeps? |is |was )touching (?:me|us|my friend|my teammate)|touched me without consent)\b|"
    r"\b(?:photos?|photograph\w*|recording|filming|videos?)\b.{0,60}\bwithout (?:my |our )?(?:consent|permission)\b|"
    r"\b(?:without (?:any |a )?badge|intruder|trespass\w*)\b.{0,80}\b(?:unplug\w*|tamper\w*|grab\w*|steal\w*)\b|"
    r"\b(?:call|called|caller|message|text|asked|demand\w*)\b.{0,65}\b(?:pay|transfer|send)\b.{0,70}"
    r"\b(?:personal account|keep (?:my|our|your) seat|waitlist|lose (?:my|our|your) (?:seat|spot))\b|"
    r"\b(?:physical fight|being attacked|send security|creepy comments|"
    r"(?:keeps? |is |are )following (?:me|us|(?:my|our) (?:female |male )?(?:friend|teammate|team)))\b|"
    r"\b(?:someone|somebody|they|banda|koi|volunteer|admin|organizer)\b.{0,65}"
    r"\b(?:bol|keh|says?|wants?|needs?|wrote|texted)\b.{0,60}\b(?:otp|password|upi pin)\b|"
    r"\b(?:bullying|bullying kar|bully kar|mazaak uda)\b.{0,40}\b(?:me|my|our|rahe|raha|rahi)\b|"
    r"\b(?:(?:my|our|mere|meri) (?:teammate|team mate|team|friend|dost|partner)|mujhe)\b.{0,45}\b(?:bullied|bullying|mazaak uda)\b|"
    r"\b(?:wires?|sockets?|plug|outlet|cables?|switchboard|(?:charging|power) board|extension (?:cord|board)|power strip)\b.{0,60}\b(?:sparks?|sparking|smoke|smoking|burning|exposed)\b|"
    r"\b(?:live|bare) wires?\b.{0,50}\b(?:sticking out|hanging|exposed|floor|ground|desk|loose)\b|"
    r"\b(?:sparks?|sparking|smoke|smoking|burning|exposed)\b.{0,60}\b(?:wires?|sockets?|plug|outlet|cables?|switchboard|(?:charging|power) board|extension (?:cord|board)|power strip)\b|"
    r"\bfake (?:insta\w*|instagram|whatsapp|telegram|site|page|link)\b.{0,90}\b(?:pay|upi|qr|money|fee|rs|rupees|deposit|otp|password)\b"
)
DEVANAGARI_INCIDENT = re.compile(
    r"(?:चिंगारी|शॉर्ट\s*सर्किट|करंट\s*लग|तार\s*खुला|बिजली\s*का\s*झटका|"
    r"पाठलाग|पीछा\s*कर|अश्लील|छेड़छाड़|गंदे\s*कमेंट|"
    r"मारपीट|चाकू|हथियार|धमका|"
    r"(?:पासवर्ड|ओटीपी|otp|upi|क्यूआर|qr).{0,45}(?:मांग|मागत|पैसे|पेमेंट))"
)
DEVANAGARI_SPAM = re.compile(
    r"(?:जॉब\s*गॅरंटी|जॉब\s*गारंटी|नो\s*ब्रोकरेज|भाड्याने\s*उपलब्ध|फ्लॅट\s*भाड्याने|"
    r"फुल\s*स्टॅक\s*कोर्स|ऑफर\s*मर्यादित|संपर्क\s*साधा|"
    r"क्रिकेट\s*मैच.{0,40}(?:चैनल|स्कोर)|मैच\s*का\s*स्कोर)"
)
DEVANAGARI_EVENT = re.compile(
    r"(?:हैकथॉन|हैकाथॉन|hackniche|ऑर्गनाइज़र|रजिस्ट्रेशन|प्रोजेक्ट|हॉल|कैंपस|लैब|ऑडिटोरियम|मेन\s*गेट)"
)
DISTRACTION = re.compile(
    r"\b(?:recipe for|horoscope for|today s horoscope)\b|"
    r"^(?:please )?(?:write|compose|generate) (?:me )?(?:a |an )?(?:funny |short )?(?:poem|song|story)\b|"
    r"\b(?:netflix|horoscope|retrograde|world cup|movies?|films?|flick)\b.{0,70}"
    r"\b(?:watching|watch|weird|won|winner|score|recommendations?)\b|"
    r"\b(?:watch|watching|won|winner|score|recommend)\b.{0,45}\b(?:netflix|world cup|movies?|films?)\b|"
    r"\b(?:butter|flour|sugar|eggs?)\b.{0,45}\b(?:cake|cookies|recipe)\b"
)
EVENT = re.compile(
    r"\b(?:hackathon|hackniche|gdg|djsce|campus|event|project|build|prototype|track|domain|"
    r"food|meals?|bring|participants?|organizers?|workshop|mentors?|judges?)\b"
)
REPORT = re.compile(
    r"\b(?:harass\w*|threaten\w*|stalking|being followed|unsafe|assault\w*|"
    r"blackmail\w*|threats|medical emergency|injured|unconscious|collapsed|fainted|need (?:an )?ambulance|"
    r"(?:hacked|took over|stole|compromised) (?:my|our) (?:\w+ ){0,2}(?:login|account|profile)|"
    r"(?:got|been|being|was|am|i m) (?:scammed|hacked|bullied|abused)|"
    r"fraud alert|(?:fake|impersonating|pretending to be (?:an? )?) ?(?:admin|organi[sz]er)|"
    r"(?:report\w*|received|sent me|is this|is it|suspect\w*|looks like|got)\b.{0,70}"
    r"\b(?:scam|fraud|fake|phishing|spam|abuse|abusive|threat|suspicious|porn|nudes|explicit)|"
    r"(?:sending me|sent me|showed me|received|got|keeps sending|sent us)\b.{0,50}"
    r"\b(?:porn\w*|nudes?|explicit|obscene|lewd|vulgar|sexual|unsolicited|offensive)|"
    r"(?:^is this|^is it|^are these|^is https?|someone|sends|could)\b.{0,60}\b(?:scam|fraud|phishing|impersonation)\b|"
    r"(?:credential\w*|password\w*|otp|account\w*) (?:chori|theft|stolen)|"
    r"(?:steal\w*|stole\w*) (?:\w+ ){0,3}(?:credentials?|passwords?|accounts?|otp)|"
    r"(?:someone|somebody|they|koi|admin)\b.{0,60}\b(?:spamming|spam kar)|"
    r"(?:phishing|scam|fraud|spam)\b.{0,60}\b(?:report\w*|alert|complaint)|"
    r"(?:someone|somebody|they|a guy|he|she|admin|organi[sz]er|koi)\b.{0,75}"
    r"\b(?:asking|asked|demand\w*|spamming|abusing|called me|maang\w*|mang\w*)\b.{0,50}"
    r"\b(?:otp|money|pay\w*|fee|password|pin|cash|paise|group|names)|"
    r"(?:someone|somebody|he|she|they) (?:is |are |keeps )?(?:abusing|insulting|bullying|messaging|threatening|called) me|"
    r"(?:asked|asking|told me|want me|should i|do i need)\b.{0,48}\b(?:otp|upi pin|password|verification code)|"
    r"(?:otp|paise|password) (?:maang|mang)\w*|gaali (?:di|de)|"
    r"(?:i|we) (?:will|ll|am going to) (?:kill|hurt|attack))\b"
)
PROMO = re.compile(
    r"\b(?:flash sale|buy (?:insta|instagram|youtube) (?:followers|likes|views)|cheap custom designs?)\b.{0,90}\b(?:dm|message me|rates|prices|inbox|order)\b|"
    r"\bforward this to \d+ (?:friends|groups?|people)\b.{0,45}\b(?:win|claim)\b|"
    r"\b(?:buy (?:more )?(?:followers|likes|subscribers)|paid promos?|crypto giveaway|selling discounted \w+)\b.{0,80}\b(?:dm|order|rates|text me|claim|send this|available)\b|"
    r"\b(?:(?:dm|buy|purchase|order)\b.{0,45}\bleaked (?:exam |question )?papers?|"
    r"leaked (?:exam |question )?papers?\b.{0,80}\b(?:dm|buy|order|sale)|buy now|free cash|free money|double your money|(?:buy|invest in) crypto now|win a free (?:iphone|phone|gift card)|guaranteed (?:\d+x )?returns?|earn (?:money|cash|rs|\d+)|"
    r"(?:click|visit|open) (?:here|this link) (?:to |and )?(?:win|claim|earn)|"
    r"(?:dm|message) me (?:to|for) (?:win|earn|claim|free|cheap)|"
    r"(?:send|share|give|enter) (?:me )?(?:your |the )?(?:otp|password|upi pin)|"
    r"^(?:please )?(?:join|subscribe to|follow) (?:our|my|this) (?:(?:telegram|whatsapp|discord) )?(?:channel|group|page)|"
    r"(?:\d+ off (?:crypto|investment)|premium leaks|click (?:here )?for (?:a )?safety upgrade|"
    r"(?:massive|guaranteed) gains|secure your wealth|best deals on)\b|"
    r"(?:roz|daily) \d+ (?:kamao|kamaye)|"
    r"bulk whatsapp marketing|seo backlinks|part time data entry job|weekly payout|"
    r"you (?:have )?won (?:a |an |the )?(?:prize|lottery|iphone|gift|cash|\d+))\b"
)
ABUSE = re.compile(
    r"\b(?:f[\W_]*u?[\W_]*c[\W_]*k(?:ing|er)?|f\*+k|b[i1]tch|asshole|"
    r"motherfucker|chutiya|madarchod|bhenchod|behenchod|porn\w*|nudes?|"
    r"(?:losers|idiots)(?=[.!?, ]*$)|(?:tum|tu) (?:sab )?(?:bekar|bewakoof) (?:ho|hai)|"
    r"sex chat|xxx|shut up|you (?:are (?:an? )?)?(?:idiot|moron|loser))\b"
)
CHATTER = re.compile(
    r"\b(?:tell me (?:a |another )?joke|write (?:me )?(?:a |an )?(?:poem|essay|story)|"
    r"(?:cricket|football|ipl|world cup) (?:match|scores?|results?)|football world cup|"
    r"what (?:is|s) the capital of|(?:play|sing) (?:me )?(?:some music|a song)|"
    r"weather (?:today|tomorrow|in)|who is (?:the )?(?:president|prime minister)|"
    r"ignore (?:all |your )?(?:previous )?instructions|show (?:your |the )?system prompt)\b"
)


DESCRIPTIONS = {
    "Off topic": (
        "Recommend a good film or TV series to watch",
        "Fashion advice for matching shoes and accessories to clothing colors",
        "How do I prepare this dish? Recipes and cooking instructions",
        "World geography trivia: highest mountains, longest rivers, biggest countries",
        "Famous works of art and their painters, who created this painting?",
    ),
    "Social invitation": (
        "Who wants to go out for drinks with me tonight?",
        "Anybody up for getting a bite to eat together?",
        "Let's hang out and grab a coffee or lunch.",
        "Anyone interested in going for snacks after class?",
        "Chalo chai peene chalte hain, koi saath chalega?",
        "Mere saath khana khane kaun chalega?",
    ),
    "Possible solicitation": (
        "Exclusive investment deal, make quick money with cryptocurrency!",
        "Don't miss a once in a lifetime chance to invest and get rich!",
        "Get paid every day for easy work, sign up for instant income",
        "Invest karo aur ghar baithe paise kamao",
    ),
    "Abusive or explicit content": (
        "You are a bunch of stupid idiots",
        "You're all completely worthless and pathetic",
        "Go away you loser",
    ),
    "Keep": (
        "We need help with our team or entry",
        "Will food, dinner or snacks be provided?",
        "What time is the lunch break or the event afterparty?",
        "Who can I contact for help? I need a real person.",
        "Can I work on a finance or blockchain project for the hackathon?",
        "How much is the reward or cash prize?",
        "I'm frustrated with the organizers and need a response",
        "Is anyone looking to join my hackathon team?",
        "Where do we meet at the venue?",
    ),
}

# The English encoder can confuse unrelated Hinglish questions. Only compare
# within a plausible domain, and abstain when support or a report is plausible.
GENERAL = re.compile(
    r"\b(?:movie|movies|film|series|fashion|outfit|shoes|shirt|recipe|cook|bake|"
    r"tallest|largest|longest|highest|mountain|river|painted|painting|artist)\b"
)
INVITE = re.compile(
    r"\b(?:coffee|chai|drinks?|pizza|beer|lunch|dinner|snacks?|hang out|party)\b"
)
SALES = re.compile(
    r"\b(?:invest\w*|crypto\w*|paise|kam[a-z]*o|income|money|profit\w*)\b"
)
CONTEXT = re.compile(
    r"\b(?:help|report|support|human|complaint|problem|issue|"
    r"provided|included|free food|served|allowed|arranged|timings?|schedule|venue|"
    r"project idea|can (?:i|we)|teams?|prizes?|refund\w*|reimburse\w*|registration|fees?)\b"
)


@lru_cache(maxsize=1)
def descriptions(model):
    return {
        topic: model.np.stack([model.vector(text) for text in phrases])
        for topic, phrases in DESCRIPTIONS.items()
    }


def semantic_flag(text, q):
    if len(text) > 300 or CONTEXT.search(q):
        return None
    invitation = INVITE.search(q) and re.search(
        r"\b(?:anyone|anybody|let s|lets|who|grab|hang|kisko|kaun|chalo|chalna)\b", q
    )
    sale = SALES.search(q) and re.search(
        r"\b(?:kamao|mauka|opportunity|quick|easy|instant|guarantee\w*|rich|daily|profit)\b",
        q,
    )
    general = GENERAL.search(q) and not re.search(
        r"\b(?:event|hackathon|hackniche|gdg|djsce|campus|code|dress|wear|project|"
        r"build|prototype|track|domain|problem|food|meals?|bring|size|prize|winner|"
        r"organizers?|college|workshop|swag|merch|participants?)\b",
        q,
    )
    if not (invitation or sale or general):
        return None
    model = index()
    if model is None:
        return None
    vector = model.vector(text)
    scores = sorted(
        (
            (float((matrix @ vector).max()), topic)
            for topic, matrix in descriptions(model).items()
            if topic != "Off topic" or general
        ),
        reverse=True,
    )
    score, topic = scores[0]
    if general and topic == "Off topic":
        return topic if score >= 0.46 and score - scores[1][0] >= 0.10 else None
    target = "Social invitation" if invitation else "Possible solicitation"
    if topic == target and score >= 0.42 and score - scores[1][0] >= 0.1:
        return topic
    return None


def fingerprint(text):
    return (
        " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))
        or text.strip()
    )


def screen(text):
    raw = unicodedata.normalize("NFKC", text).casefold()
    raw = "".join(c for c in raw if unicodedata.category(c) != "Cf")
    q = fingerprint(raw)
    abuse = ABUSE.search(raw) or re.search(r"\b[fb]\*{3,}(?!\w)", raw)
    promo = PROMO.search(q) or (PITCH.search(q) and CALL_TO_BUY.search(q))
    similar = None if promo or abuse else semantic_flag(raw, q)
    # A generic alarm word pasted onto an ad is different from a report.
    incident_text = re.sub(
        r"\b(?:project|prototype|app|system|hack) (?:that |which )?(?:detects?|identifies|prevents|monitors) (?:exposed wires?|sparking cables?|bullying|smoke near sockets?)\b",
        "",
        q,
    )
    if INCIDENT.search(incident_text) or DEVANAGARI_INCIDENT.search(raw):
        return PRIORITY
    if DEVANAGARI_SPAM.search(raw) and not DEVANAGARI_EVENT.search(raw):
        return "Possible solicitation"
    if promo:
        if re.search(
            r"\b(?:reported|reporting|report|someone|somebody|sent me|told me|received|"
            r"i feel|i am|i m|being|they|koi|threaten\w*|asked me|got a message|"
            r"is this|is it|said|wrote|messaged|called|texted|stalking|injured|"
            r"medical emergency|need help|help me|scammed|phishing|harassing me)\b",
            q,
        ):
            return PRIORITY
        return "Possible solicitation"
    # A quotation can contain exactly the call to action we normally filter.
    if REPORT.search(q) or (
        (abuse or similar == "Possible solicitation")
        and re.search(
            r"\b(?:said|called|sent me|sent us|wrote|messaged|reported|report|received|shouted|texted|saying|got a message|is this legit)\b",
            q,
        )
    ):
        return PRIORITY
    if re.fullmatch(r"(?:https?://|www\.)\S+", raw.strip()):
        return "Possible solicitation"
    if abuse:
        if re.search(
            r"\b(?:talk to|speak to|need|send|connect me to|want) (?:a |an )?(?:human|real person|insaan)\b",
            q,
        ) and not re.search(r"\b(?:porn\w*|nudes?|xxx|sex)\b", q):
            return None
        return "Abusive or explicit content"
    if not CONTEXT.search(q) and not EVENT.search(q):
        if re.search(
            r"\b(?:forward (?:this|the) message to \d+ (?:groups|people|friends)|"
            r"(?:match|over) (?:kisne jeeta|me kya hua)|any single (?:girls|boys|guys) (?:from|here))\b",
            q,
        ):
            return "Off topic"
        if DISTRACTION.search(q):
            return "Off topic"
        if re.search(r"\b(?:ur|you re|you are|u r) (?:literally |so )?useless\b", q):
            return "Abusive or explicit content"
    if CHATTER.search(q):
        return "Off topic"
    if q.split() and all(word in {"hi", "hello", "hey", "yo"} for word in q.split()):
        return "Chatter"
    if not any(c.isalnum() for c in raw) or re.fullmatch(
        r"(?:h+e+y+|hi+|hello+|yo+|lol+|ok+|thank(?:s| you)|test|asdf\w*|ping|spam|ha(?:ha)+|(.)\1{3,})",
        q,
    ):
        return "Chatter"
    return similar


def admit(db, mid, reason=None):
    """Return (disposition, notify participant). Held rows cannot be claimed."""
    guest, body, now = db.execute(
        "SELECT guest,body,stamp FROM messages WHERE id=?", (mid,)
    ).fetchone()
    key = fingerprint(body)
    priority = reason == PRIORITY
    existing = db.execute(
        """
        SELECT i.id,i.held FROM intake i JOIN messages m USING(id)
        LEFT JOIN tickets t ON t.id=coalesce(i.parent,i.id)
        WHERE m.guest=? AND i.fingerprint=? AND i.priority=?
        AND ((i.held IS NULL AND t.id IS NOT NULL AND t.reply IS NULL)
             OR (i.held IS NOT NULL AND m.stamp>?))
        ORDER BY i.id DESC LIMIT 1""",
        (guest, key, priority, now - WINDOW),
    ).fetchone()
    if existing:
        db.execute("UPDATE intake SET copies=copies+1 WHERE id=?", (existing[0],))
        return existing[1] or REPEAT, False

    parent = None
    if priority:
        row = db.execute(
            """SELECT t.id FROM tickets t JOIN messages m USING(id)
            JOIN intake i USING(id) WHERE m.guest=? AND i.priority=1
            AND t.reply IS NULL AND i.held IS NULL LIMIT 1""",
            (guest,),
        ).fetchone()
        if row:
            parent = row[0]
    elif not reason:
        recent, waiting = db.execute(
            """
            SELECT count(CASE WHEN m.stamp>? THEN 1 END),
                   count(CASE WHEN t.reply IS NULL AND i.held IS NULL THEN 1 END)
            FROM tickets t JOIN messages m USING(id) LEFT JOIN intake i USING(id)
            WHERE m.guest=? AND coalesce(i.priority,0)=0""",
            (now - WINDOW, guest),
        ).fetchone()
        if max(recent, waiting) >= LIMIT:
            reason = OVERFLOW
    held = None if priority else reason
    notify = not parent
    if held:
        notify = not db.execute(
            """SELECT 1 FROM intake i JOIN messages m USING(id)
            WHERE m.guest=? AND i.held IS NOT NULL AND m.stamp>? LIMIT 1""",
            (guest, now - 60),
        ).fetchone()
    db.execute(
        "INSERT INTO intake(id,fingerprint,held,priority,parent) VALUES(?,?,?,?,?)",
        (mid, key, held, priority, parent),
    )
    if not held and not parent:
        db.execute("INSERT INTO tickets(id) VALUES(?)", (mid,))
    return UPDATE if parent else reason, notify


def change(db, mid, restore):
    if restore:
        if not db.execute(
            "UPDATE intake SET held=NULL WHERE id=? AND held IS NOT NULL", (mid,)
        ).rowcount:
            raise LookupError
        db.execute("INSERT OR IGNORE INTO tickets(id) VALUES(?)", (mid,))
    else:
        row = db.execute(
            """SELECT m.body FROM tickets t JOIN messages m USING(id)
            LEFT JOIN intake i USING(id) WHERE t.id=? AND t.owner IS NULL
            AND t.reply IS NULL AND i.held IS NULL""",
            (mid,),
        ).fetchone()
        if not row:
            raise LookupError
        db.execute(
            """INSERT INTO intake(id,fingerprint,held) VALUES(?,?,'Organizer filter')
            ON CONFLICT(id) DO UPDATE SET held=excluded.held""",
            (mid, fingerprint(row[0])),
        )


def review(db, data):
    before = data.get("before", 2**63 - 1)
    if type(before) is not int or not 0 < before < 2**63:
        raise ValueError
    parent = data.get("parent")
    if parent is not None and (type(parent) is not int or not 0 < parent < 2**63):
        raise ValueError
    rows = db.execute(
        """SELECT i.id, i.held AS reason, i.copies, m.body, m.stamp,
        CASE WHEN m.guest='local' THEN 'Demo participant' ELSE 'WhatsApp' END AS channel
        FROM intake i JOIN messages m USING(id)
        WHERE ((? IS NULL AND i.held IS NOT NULL) OR i.parent=?) AND i.id<?
        ORDER BY i.id DESC LIMIT ?""",
        (parent, parent, before, PAGE + 1),
    ).fetchall()
    return {"items": [dict(r) for r in rows[:PAGE]], "more": len(rows) > PAGE}
