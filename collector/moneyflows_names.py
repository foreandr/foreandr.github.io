"""One spelling per organisation. Matching is by official number first; this is only for records that carry nothing but a name."""
import re, unicodedata
TAIL = set("INC INCORPORATED CORP CORPORATION LLC LLP LP LTD LIMITED PLC CO COMPANY COMPANIES HOLDINGS HOLDING GROUP GRUPPEN THE SA AG NV SPA AS ASA OYJ OY SE GMBH LC PC PLLC USA US NA COMPAY TRUST".split())
# joined by hand: the same company under a subsidiary's, a former or a trading name. (start of the plain name, what to call it)
HAND = [("RAYTHEON", "RTX"), ("RTX", "RTX"), ("ROCKWELL COLLINS", "RTX"), ("PRATT WHITNEY", "RTX"), ("L 3 COMMUNICATIONS", "L3HARRIS TECHNOLOGIES"), ("L3 TECHNOLOGIES", "L3HARRIS TECHNOLOGIES"), ("L3HARRIS", "L3HARRIS TECHNOLOGIES"), ("AEROJET ROCKETDYNE", "L3HARRIS TECHNOLOGIES"), ("NORTHROP GRUMMAN", "NORTHROP GRUMMAN"), ("LOCKHEED MARTIN", "LOCKHEED MARTIN"), ("SIKORSKY AIRCRAFT", "LOCKHEED MARTIN"), ("GENERAL DYNAMICS", "GENERAL DYNAMICS"), ("BATH IRON WORKS", "GENERAL DYNAMICS"), ("ELECTRIC BOAT", "GENERAL DYNAMICS"), ("NATIONAL STEEL AND SHIPBUILDING", "GENERAL DYNAMICS"), ("GULFSTREAM AEROSPACE", "GENERAL DYNAMICS"), ("BOEING", "BOEING"), ("LEIDOS", "LEIDOS"), ("DYNETICS", "LEIDOS"), ("CACI", "CACI INTERNATIONAL"), ("KBR", "KBR"), ("BAE SYSTEMS", "BAE SYSTEMS"), ("BOOZ ALLEN", "BOOZ ALLEN HAMILTON"), ("HUNTINGTON INGALLS", "HII"), ("TITAN II", "HII"), ("HII", "HII"), ("SPACE EXPLORATION TECHNOLOGIES", "SPACEX"), ("SPACEX", "SPACEX"), ("UNITEDHEALTH", "UNITEDHEALTH GROUP"), ("UNITED HEALTH GROUP", "UNITEDHEALTH GROUP"), ("OPTUM", "UNITEDHEALTH GROUP"), ("HUMANA", "HUMANA"), ("CIGNA", "THE CIGNA GROUP"), ("EVERNORTH", "THE CIGNA GROUP"), ("HONEYWELL", "HONEYWELL"), ("GENERAL ELECTRIC", "GE AEROSPACE"), ("GE AEROSPACE", "GE AEROSPACE"), ("GE AVIATION", "GE AEROSPACE"), ("INTERNATIONAL BUSINESS MACHINES", "IBM"), ("IBM", "IBM"), ("SCIENCE APPLICATIONS INTERNATIONAL", "SAIC"), ("SAIC", "SAIC"), ("AMAZON", "AMAZON"), ("GOOGLE", "GOOGLE"), ("ALPHABET", "GOOGLE"), ("MICROSOFT", "MICROSOFT"), ("PALANTIR", "PALANTIR TECHNOLOGIES"), ("ANDURIL", "ANDURIL INDUSTRIES"), ("ORACLE", "ORACLE"), ("DELL", "DELL TECHNOLOGIES"), ("DELOITTE", "DELOITTE"), ("ACCENTURE", "ACCENTURE"), ("CENCORA", "CENCORA"), ("AMERISOURCEBERGEN", "CENCORA"), ("MCKESSON", "MCKESSON"), ("FLUOR", "FLUOR"), ("BECHTEL", "BECHTEL"), ("JACOBS", "JACOBS"), ("PARSONS", "PARSONS"), ("TEXTRON", "TEXTRON"), ("BELL HELICOPTER", "TEXTRON"), ("BELL TEXTRON", "TEXTRON"), ("OSHKOSH", "OSHKOSH"), ("PERATON", "PERATON"), ("AMENTUM", "AMENTUM"), ("V2X", "V2X"), ("VERTEX AEROSPACE", "V2X"), ("VECTRUS", "V2X"), ("BLUE ORIGIN", "BLUE ORIGIN"), ("MAXIMUS", "MAXIMUS"), ("SIERRA NEVADA", "SIERRA NEVADA"), ("GENERAL ATOMICS", "GENERAL ATOMICS"), ("ROLLS ROYCE", "ROLLS-ROYCE"), ("LEONARDO", "LEONARDO"), ("ELBIT", "ELBIT SYSTEMS"), ("AIRBUS", "AIRBUS"), ("THALES", "THALES"), ("RHEINMETALL", "RHEINMETALL"), ("SAAB", "SAAB"), ("SERCO", "SERCO"), ("CGI ", "CGI"), ("GROUPE CGI", "CGI"), ("BABCOCK", "BABCOCK INTERNATIONAL"), ("IRVING SHIPBUILDING", "IRVING SHIPBUILDING"), ("SEASPAN", "SEASPAN"), ("KOCH", "KOCH"), ("AT T", "AT&T"), ("ATT", "AT&T"), ("COMCAST", "COMCAST"), ("VERIZON", "VERIZON"), ("T MOBILE", "T-MOBILE"), ("WALMART", "WALMART"), ("WAL MART", "WALMART"), ("HOME DEPOT", "THE HOME DEPOT"), ("UNITED PARCEL SERVICE", "UPS"), ("FEDERAL EXPRESS", "FEDEX"), ("FEDEX", "FEDEX"), ("PFIZER", "PFIZER"), ("TRIWEST", "TRIWEST HEALTHCARE ALLIANCE"), ("KONGSBERG", "KONGSBERG"), ("AEROVIRONMENT", "AEROVIRONMENT"), ("CARAHSOFT", "CARAHSOFT"), ("TRANSDIGM", "TRANSDIGM"), ("QINETIQ", "QINETIQ"), ("META PLATFORMS", "META"), ("FACEBOOK", "META"), ("META", "META"), ("GOLDMAN SACHS", "GOLDMAN SACHS"), ("JPMORGAN", "JPMORGAN CHASE"), ("JP MORGAN", "JPMORGAN CHASE"), ("CITADEL", "CITADEL"), ("BLACKSTONE", "BLACKSTONE"), ("BLACKROCK", "BLACKROCK")]
EXACT_ONLY = {"META", "IBM", "HII", "SAIC", "KBR", "V2X", "ATT", "AT T", "KOCH", "DELL", "BELL TEXTRON", "PARSONS", "JACOBS", "SAAB", "CITADEL", "AMAZON", "ORACLE", "HUMANA", "BABCOCK", "LEONARDO", "SEASPAN"}   # too short or common to trust as a start alone
def plain(n):
    t = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().upper(); t = re.sub(r"\(.*?\)", " ", t); t = re.sub(r"['’.]", "", t); return re.sub(r"[^A-Z0-9]+", " ", t.replace("&", " ")).strip()
def key(n, hand=True):
    w = plain(n).split()
    if w and w[0] == "THE": w = w[1:]
    while len(w) > 1 and w[-1] in TAIL: w.pop()
    if len(w) > 2 and w[-1] in ("AND", "OF"): w.pop()
    k = " ".join(x for x in w if x not in ("AND",))
    for a, b in HAND if hand else ():
        a = a.strip()
        if k == a or (k.startswith(a + " ") and (a not in EXACT_ONLY or b != a and re.match(rf"{re.escape(a)} (FEDERAL|GOVERNMENT|SERVICES?|SYSTEMS|TECHNOLOGIES|ENGINEERING|MARKETING|AMERICA|HEALTH|ENTERPRISES|INDUSTRIES|INDUSTRIAL|SUPPLY|WEB|COM|FED|SOLUTIONS|WYLE|DRS|PLATFORMS|INTERNATIONAL|AIR|CANADA)\b", k) or k in (a + " COM", a + " COM SERVICES", a + " WEB SERVICES", a + " GOVERNMENT SERVICES", a + " MARKETING", a + " DRS", a + " FEDERAL", a + " INDUSTRIES", a + " GOVERNMENT BUSINESS"))): return b.upper()
    return k
SMALL = {"OF", "AND", "THE", "FOR", "IN", "ON", "AT", "TO", "DE", "DU", "LA", "DES", "LES", "ET"}
KEEP = set("NPR PBS WNET WNYC KQED UNICEF UNOPS WFP FAO IOM UNDP PEPSICO USA US LLC LLP LP PLC AFL CIO PAC UPS IBM HII RTX KBR SAIC CACI BAE V2X UK II III IV VI NYU MIT UCLA AIPAC AARP YMCA YWCA CGI ADS BP GE GEO AECOM UFCW SEIU AFSCME NRECA MITRE JV BAPS TX NY CA HCA WMD AECC AVIC CETC CASC CASIC CSSC CSGC NORINCO PGZ KNDS MBDA CAE CNN MAGA NRA ACLU CARE UJA WGBH KIPP RAND IHC UPMC SSM CHS CSL DTE NRG ITT PNC USC SRI NORC SLS QTC CSI FCN LMI BL RWJ BJC".split())
def nice(n):
    """Tidies names that arrive all in capitals."""
    n = re.sub(r"\s+", " ", str(n)).strip(" ,")
    if n != n.upper() or len(n) < 4 and " " not in n: return n
    o = []
    for i, w in enumerate(n.split(" ")):
        b = re.sub(r"[^A-Z0-9]", "", w)
        if b in KEEP or re.fullmatch(r"([A-Z]\.){2,}", w) or (re.search(r"\d", b) and len(b) < 5): o.append(w)
        elif b in SMALL and i: o.append(w.lower())
        else: o.append(re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?", lambda m: ("Mc" + m[0][2:].capitalize() if re.match(r"MC[A-Z]{3,}", m[0]) else (m[0][:2] + m[0][2:].capitalize() if re.match(r"O'[A-Z]", m[0]) else m[0].capitalize())), w))
    return " ".join(o)
def person(n):
    """LAST, FIRST M. JR. or FIRST M LAST, to one tidy name."""
    n = re.sub(r"\s+", " ", n).strip(" ,.")
    for _ in range(3): n = re.sub(r"(?i)[ ,]+(MD|M\.D|PHD|PH\.D|ESQ|CPA|JD|J\.D|MBA|RN|DO|FACHE|FACS|EDD|MPH|MSN|DDS)\.?$", "", n)
    if "," in n:
        a = [x.strip() for x in n.split(",")]; suf = [x for x in a[1:] if re.fullmatch(r"(?i)(JR|SR|II|III|IV|MD|PHD|ESQ)\.?", x)]; f = [x for x in a[1:] if x not in suf]; n = " ".join(f + [a[0]] + [s for s in suf if re.match(r"(?i)(JR|SR|I)", s)])
    if (m := re.match(r"(?i)^(.*?)\s+(JR|SR|II|III|IV)\.?\s+(\S+)$", n)): n = f"{m[1]} {m[3]} {m[2]}"      # WARREN KENNETH JR PAXTON
    n = re.sub(r"(?i)\b(MR|MRS|MS|DR|HON|PROF|SIR|REV)\b\.?\s*", "", n); n = re.sub(r"\s+", " ", n).strip(" ,.")
    return nice(n) if n == n.upper() else n
def who(n):
    """First and last name only, for comparing people."""
    w = [x for x in plain(person(n)).split() if x not in ("JR", "SR", "II", "III", "IV", "MD", "PHD", "ESQ", "CPA", "DR", "LORD", "BARONESS", "DAME", "SIR", "MR", "MRS", "MS")]
    return (w[0] + " " + w[-1]) if len(w) > 1 else " ".join(w)
