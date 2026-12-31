"""Title filters for sources whose channels mix interviews and other uploads."""

import re

CLIPS = re.compile(r"\b(?:trailer|teaser|JYLP Clip|compilation|best of|most.watched|highlights?|previously on)\b", re.I)
MENTIONS = re.compile(r"\b(?:reacts? to|reaction to|remembering|tribute to|recap|now trending)\b", re.I)
TOP_RANK_INTERVIEW = re.compile(
    r"\b(?:interview|press conference|media day|media conference call|media scrum|post-fight remarks|media availability)\b", re.I
)
TOP_RANK_FOOTAGE = re.compile(r"\b(?:free fight|knockouts?|training footage|open workout|weigh-in)\b", re.I)
HOT_ONES = re.compile(r"\|\s*Hot Ones\s*$", re.I)
SPICY_WINGS = re.compile(r"\b(?:spicy wings|the wings of death|the heat|truth or dab)\b", re.I)


def eligible_title(handle, title):
    if CLIPS.search(title) or (MENTIONS.search(title) and handle != "@fallontonight"):
        return False
    if handle == "@firstwefeast":
        return bool(HOT_ONES.search(title) and SPICY_WINGS.search(title))
    if handle == "@toprank":
        return bool((TOP_RANK_INTERVIEW.search(title) or TOP_RANK_AND.search(title)) and not TOP_RANK_FOOTAGE.search(title))
    return True

LEADING_INTERVIEW = re.compile(
    r"\b(?:talks?|discusses?|brought|can't figure|makes?|performs?|team up|ruined|reveals?|"
    r"worries|is thankful|takes on|blows|play(?:s)?|addresses?|details?|"
    r"explains?|expresses?|joins?|is back)\b", re.I
)
OXFORD_CONTEXT = re.compile(r"\b(?:Q\s*&\s*A|addresses?|details?|argues?|full address)\b", re.I)
JUNKYARD_EPISODE = re.compile(r"\b(?:episode|ep\.?|JYLP)\b|^\d+\s+with\b", re.I)
TOP_RANK_AND = re.compile(r"\b(?:explain(?:s)? why|post-fight interview)\b", re.I)


def candidates_from_format(handle, title, spans):
    """Return names in known participant slots, or None for the generic reader."""
    if handle == "@firstwefeast" and eligible_title(handle, title):
        lead = re.match(r"^(?:Food Network Stars? )?([A-Z][\w.’'-]+(?: [A-Z][\w.’'-]+){1,2}?) (?=[A-Z][a-z])", title)
        confirmed = [(start, end) for start, end in spans if start == 0]
        action = LEADING_INTERVIEW.search(title)
        if action and not confirmed:
            return [title[start:end] for start, end in spans if end <= action.start()]
        if confirmed:
            _, end = confirmed[0]
            return [title[start:stop] for start, stop in spans if start == 0 or
                    title[end:start].strip().lower() in {"and", "&"}]
        if lead and SPICY_WINGS.search(title) and not title.startswith("Sean Evans"):
            return [lead[1]]
    if handle == "@fallontonight":
        if re.match(r"^(?:Jimmy|Thank You Notes|Hashtags|WePost)\b", title, re.I):
            return []
        direct = re.search(r"\b(?:on|stand-up|didn.t know|thought|reacts to)\b", title, re.I)
        if direct and direct.start() < 65:
            subjects = [title[start:end] for start, end in spans if end <= direct.start()]
            if subjects:
                return subjects
        attributed = re.search(r"\baccording to\s+([^|(]+)", title, re.I)
        if attributed and "(Extended)" in title:
            return [attributed[1].strip()]
        if title.startswith(("Penn & Teller Perform ", "Penn and Teller Perform ")):
            return ["Penn Jillette", "Teller"]
        action = LEADING_INTERVIEW.search(title)
        if action and not title.lower().startswith(("jimmy", "thank you notes", "hashtags")):
            return [title[start:end] for start, end in spans if end <= action.start()]
        if "extended tonight show interview" in title.lower():
            return [title[start:end] for start, end in spans if start == 0]
    if handle == "@oxfordunion" and OXFORD_CONTEXT.search(title):
        return [title[start:end] for start, end in spans if end <= title.lower().find("oxford")
                or "oxford" not in title.lower()]
    if handle == "@thejunkyardlovepodcast" and JUNKYARD_EPISODE.search(title):
        guest = re.search(r"\bw(?:ith)?\s+", title, re.I)
        if "solo with" in title.casefold():
            return []
        if guest:
            field = re.split(r"\s+[-|–—]\s+", title[guest.end():], maxsplit=1)[0]
            nickname = re.fullmatch(r"([\w.-]+)\s+['‘][^'’]+['’]\s+([\w.-]+)", field)
            if nickname:
                return [" ".join(nickname.groups())]
            return [title[start:end] for start, end in spans
                    if start >= guest.end() and end <= guest.end() + len(field)]
    if handle == "@toprank" and "MEDIA CONFERENCE CALL" in title:
        return [title[start:end] for start, end in spans if end <= title.index("|")]
    if handle == "@toprank" and TOP_RANK_AND.search(title):
        marker = TOP_RANK_AND.search(title)
        return [title[start:end] for start, end in spans if end <= marker.start()]
    if handle == "@hooverinstitution":
        on = re.search(r"\bon\b", title, re.I)
        if on and any(start < on.start() for start, _ in spans):
            return [title[start:end] for start, end in spans if end <= on.start()]
    if handle == "@annacramling":
        if re.search(r"\bChess Super League\b", title, re.I):
            return []
        if re.match(r"^GothamChess\s+&\s+I\b", title, re.I):
            return ["GothamChess"]
        if re.match(r"^Hand & Brain Chess with My Mom GM Pia Cramling", title, re.I):
            return ["Pia Cramling"]
        if re.match(r"^I Played\b", title, re.I):
            return []
    if handle == "@onepathnetwork":
        if re.search(r"\b(?:formerly enslaved|African Muslim Slave|WARRIOR of|Mum REACTS)\b", title, re.I):
            return []
        if re.match(r"^(?:(?:British )?Australian Doctor|Muslim student)\b", title, re.I):
            return []
        guest = re.search(r"(?:\||:)\s*(?:Mufti|Shaykha?|Sheikh|Sh\.)\s+([\w’' .-]+)$", title, re.I)
        if guest:
            return [guest[1].strip()]
        if "Full Documentary" in title:
            return []
    if handle == "@thedeenshowtv":
        if re.match(r"^Joe Rogan\s*[-|]", title, re.I) and not re.search(r"\binterview\b", title, re.I):
            return []
        if re.search(r"\bWith Qaida Nuraniyah\s+", title, re.I):
            return [re.split(r"\bWith Qaida Nuraniyah\s+", title, flags=re.I)[-1].strip()]
        if title.lower().startswith("doctor explains"):
            return []
    if handle == "@thedeenshowtv" and re.search(r"\b(?:exposes?|exposed)\b", title, re.I):
        return []
    return None
