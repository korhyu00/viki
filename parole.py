"""🗣️ Bien prononcer : le texte est préparé pour la voix (Piper, espeak, voix naturelle) avant d'être dit.
Les nombres, heures, dates, sigles, symboles et mots anglais courants sont écrits comme ils se disent,
et la ponctuation est arrangée pour que les pauses tombent au bon endroit.
Ça ne change que ce qu'elle PRONONCE : la bulle garde le texte d'origine.
Aussi : des enchaînements naturels pour lire une liste de titres (l'actu), au lieu de les débiter."""
import random
import re

# ------------------------------------------------------------------ nombres en toutes lettres (français)
_UNITES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze",
           "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", "dix-neuf"]
_DIZAINES = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}
_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
         "décembre"]


def _moins_de_cent(n):
    if n < 20:
        return _UNITES[n]
    d, u = divmod(n, 10)
    if d in (7, 9):
        base = "soixante" if d == 7 else "quatre-vingt"
        reste = n - (60 if d == 7 else 80)
        return base + ("-et-onze" if d == 7 and reste == 11 else "-" + _UNITES[reste])
    if d == 8:
        return "quatre-vingts" if u == 0 else "quatre-vingt-" + _UNITES[u]
    base = _DIZAINES[d]
    return base if u == 0 else base + ("-et-un" if u == 1 else "-" + _UNITES[u])


def nombre_fr(n):
    """1987 -> « mille neuf cent quatre-vingt-sept »."""
    n = int(n)
    if n < 0:
        return "moins " + nombre_fr(-n)
    if n < 100:
        return _moins_de_cent(n)
    if n < 1000:
        c, r = divmod(n, 100)
        tete = "cent" if c == 1 else _UNITES[c] + " cent" + ("s" if r == 0 else "")
        return tete + (" " + _moins_de_cent(r) if r else "")
    for taille, nom in ((10 ** 9, "milliard"), (10 ** 6, "million"), (1000, "mille")):
        if n >= taille:
            q, r = divmod(n, taille)
            if nom == "mille":
                tete = "mille" if q == 1 else nombre_fr(q).replace("vingts", "vingt").replace("cents", "cent") + " mille"
            else:
                tete = nombre_fr(q) + " " + nom + ("s" if q > 1 else "")
            return tete + (" " + nombre_fr(r) if r else "")
    return str(n)


def ordinal_fr(n, feminin=False):
    """2 -> « deuxième », 21 -> « vingt-et-unième », 1 -> « premier » / « première »."""
    n = int(n)
    if n == 1:
        return "première" if feminin else "premier"
    w = nombre_fr(n)
    if w.endswith("cinq"):
        return w + "uième"
    if w.endswith("neuf"):
        return w[:-1] + "vième"
    if w.endswith("s") and (w.endswith("vingts") or w.endswith("cents")):
        w = w[:-1]
    if w.endswith("e"):
        w = w[:-1]
    return w + "ième"


_ROMAINS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def romain(s):
    tot, prec = 0, 0
    for ch in reversed(s.upper()):
        v = _ROMAINS.get(ch, 0)
        if not v:
            return None
        tot = tot - v if v < prec else tot + v
        prec = max(prec, v)
    return tot or None


# ------------------------------------------------------------------ dictionnaires de prononciation
# sigles qu'on épelle (lettre par lettre)
EPELER = {"UE", "USA", "ONG", "SUV", "PME", "RSA", "OMS", "EDF", "IVG", "QG", "HD", "API", "CPU", "GPU", "SSD", "HDD",
          "URL", "PDF", "FAQ", "UI", "VPN", "DNS", "IP", "TV", "BD", "CV", "RH", "PS", "LR", "RN", "LFI", "EELV", "UK",
          "BBC", "CNN", "DJ", "MC", "NBA", "NFL", "PSG", "OM", "OL", "VTC", "PV", "SMS", "MMS", "RIB", "TVA", "IRM",
          "ADN", "ARN", "HTML", "CSS", "SQL", "USB", "HDMI", "LCD", "RGB", "NHK", "CEO", "IUT", "BTS", "CAP", "BAC"}
# sigles et mots dits « en entier » ou avec une prononciation à part (pour une voix française)
DIRE_FR = {
    "IA": "i a", "PC": "pécé", "OK": "okay", "ok": "okay", "Ok": "okay", "BAC": "bac", "CAP": "cap",
    "RAM": "rame", "LED": "lède", "GIF": "guif", "JPEG": "jipègue", "PNG": "pé ène gé", "NASA": "nasa", "ONU": "onu",
    "OTAN": "otan", "COVID": "covid", "Covid": "covid", "SIDA": "sida", "UNESCO": "unesco", "FIFA": "fifa",
    "UEFA": "uéfa", "SNCF": "S N C F", "RATP": "R A T P", "TGV": "T G V", "KDE": "K D E", "AMD": "A M D",
    "Wi-Fi": "wifi", "WiFi": "wifi", "wi-fi": "wifi", "4G": "quatre G", "5G": "cinq G", "4K": "quatre K",
    "YouTube": "you tioube", "Youtube": "you tioube", "youtube": "you tioube", "Google": "gougueule",
    "google": "gougueule", "Windows": "ouinedoze", "windows": "ouinedoze", "Linux": "linuxe", "linux": "linuxe",
    "Bluetooth": "blou tousse", "bluetooth": "blou tousse", "smartphone": "smartefone",
    "smartphones": "smartefones", "email": "i-mèle", "e-mail": "i-mèle", "emails": "i-mèles", "mail": "mèle",
    "mails": "mèles", "Facebook": "fèïsse bouk", "Instagram": "insta gramme", "Twitter": "touiteur",
    "Discord": "discorde", "Steam": "stime", "Spotify": "spotifaille", "Netflix": "nètflixe", "streaming": "strimingue",
    "gaming": "guémingue", "week-end": "ouikènde", "weekend": "ouikènde", "week-ends": "ouikèndes", "bug": "beugue",
    "bugs": "beugues", "live": "laïve", "Live": "laïve", "Ollama": "olama", "Piper": "païpeur", "Bazzite": "bazaïte",
    "CachyOS": "kachi o esse", "Wayland": "ouéilande", "Firefox": "faïre foxe", "Chrome": "crome",
    "Microsoft": "maïcrosofte", "Apple": "apeul", "iPhone": "aïfone", "iPhones": "aïfones", "Android": "androïde",
    "Twitch": "touitche", "Reddit": "rèdite", "GitHub": "guite heub", "Python": "païtone", "Amazon": "amazone",
    "PlayStation": "plé stécheune", "Xbox": "ixe boxe", "Switch": "souitche", "Minecraft": "maïne crafte",
    "Fortnite": "fortenaïte", "WhatsApp": "ouatsape", "TikTok": "tik tok", "Zoom": "zoume", "Thunderbird": "tonneur beurde",
    "Flatpak": "flatte pak", "AppImage": "appe image", "Steam Deck": "stime dèk", "OpenAI": "opène a i",
    "ChatGPT": "tchatte G P T", "Claude": "clode", "Anthropic": "anthropique", "Ko-fi": "ko fi",
}
UNITES_FR = [(r"km/h", "kilomètres heure"), (r"km²", "kilomètres carrés"), (r"m²", "mètres carrés"),
             (r"km", "kilomètres"), (r"kg", "kilos"), (r"cm", "centimètres"), (r"mm", "millimètres"),
             (r"Go", "gigaoctets"), (r"Mo", "mégaoctets"), (r"Ko", "kilooctets"), (r"To", "téraoctets"),
             (r"GB", "gigaoctets"), (r"MB", "mégaoctets"), (r"TB", "téraoctets"),
             (r"Mb/s", "mégabits par seconde"), (r"Mbit/s", "mégabits par seconde"), (r"Gb/s", "gigabits par seconde"),
             (r"GHz", "gigahertz"), (r"MHz", "mégahertz"), (r"kWh", "kilowattheures"), (r"kW", "kilowatts"),
             (r"W", "watts"), (r"ms", "millisecondes"), (r"min", "minutes"), (r"mn", "minutes"), (r"ml", "millilitres"),
             (r"cl", "centilitres"), (r"L", "litres"), (r"l", "litres"), (r"g", "grammes"), (r"kcal", "kilocalories"),
             (r"fps", "images par seconde"), (r"FPS", "images par seconde")]
ABREV_FR = [(r"\bM\.\s(?=[A-ZÉ])", "Monsieur "), (r"\bMM\.\s", "Messieurs "), (r"\bMme\b\.?", "Madame"),
            (r"\bMmes\b", "Mesdames"), (r"\bMlle\b\.?", "Mademoiselle"), (r"\bDr\b\.?(?=\s[A-ZÉ])", "Docteur"),
            (r"\bPr\b\.?(?=\s[A-ZÉ])", "Professeur"), (r"\bSte-", "Sainte-"), (r"\bSt-", "Saint-"),
            (r"\betc\.", "et cetera."), (r"\betc\b", "et cetera"), (r"\bcf\.", "voir"), (r"\bex\.", "par exemple"),
            (r"\benv\.", "environ"), (r"\b[nN]°\s?", "numéro "), (r"\bvs\.?\s", "contre "), (r"\bav\. J\.-C\.", "avant Jésus-Christ"),
            (r"\bapr\. J\.-C\.", "après Jésus-Christ"), (r"\bJ\.-C\.", "Jésus-Christ"), (r"\bc-à-d\b\.?", "c'est-à-dire"),
            (r"\bc\.-à-d\.", "c'est-à-dire"), (r"\bp\.\s?ex\.", "par exemple"), (r"\bqqch\b", "quelque chose"),
            (r"\bqqn\b", "quelqu'un"), (r"\bstp\b", "s'il te plaît"), (r"\bsvp\b", "s'il vous plaît"),
            (r"\bmdr\b", "mort de rire"), (r"\bpcq\b", "parce que"), (r"\bjsp\b", "je sais pas"), (r"\bauj\b", "aujourd'hui")]


def _heure_fr(h, m=None):
    h = int(h)
    mot = "zéro heure" if h == 0 else "une heure" if h == 1 else _feminin(nombre_fr(h)) + " heures"
    if m is None or int(m) == 0:
        return mot
    return mot + " " + nombre_fr(int(m))


def _feminin(mots):
    """« vingt-et-un » -> « vingt-et-une » (devant un nom féminin : heures, minutes, fois, pages…)."""
    return re.sub(r"\bun$", "une", mots)


NOMS_FEMININS = r"(heures?|minutes?|secondes?|fois|personnes?|semaines?|années?|journées?|pages?|étoiles?|choses?|" \
                r"vies?|places?|filles?|femmes?|parties?|cartes?|pièces?|photos?|images?|vidéos?|chansons?|" \
                r"questions?|réponses?|erreurs?|tâches?|notes?|lignes?|nuits?|victoires?|défaites?|manches?|" \
                r"vies|tomates?|fraises?|carottes?|salades?|citrouilles?|graines?|parcelles?|bouteilles?|" \
                r"calories?|portions?|séries?|répétitions?|étapes?|recettes?|idées?|mises? à jour|applis?|" \
                r"applications?|fenêtres?|lettres?|tentatives?|chances?|vies?|cases?|colonnes?|paires?)"


def _date_fr(j, mo, a):
    j, mo = int(j), int(mo)
    if not (1 <= j <= 31 and 1 <= mo <= 12):
        return None
    a = int(a)
    if a < 100:
        a += 2000
    return ("premier" if j == 1 else nombre_fr(j)) + " " + _MOIS[mo - 1] + " " + nombre_fr(a)


def _remplacer_mots(texte, table):
    if not table:
        return texte
    cles = sorted(table, key=len, reverse=True)
    rx = re.compile(r"(?<![\w-])(" + "|".join(re.escape(k) for k in cles) + r")(?![\w-])")
    return rx.sub(lambda m: table[m.group(1)], texte)


# ------------------------------------------------------------------ préparer le texte pour la voix
def pour_la_voix(texte, langue="fr", perso=None):
    """Le texte tel qu'il doit être PRONONCÉ. perso : {mot: façon de le dire} appris de l'utilisateur."""
    t = texte or ""
    if perso:                                                       # ce que tu lui as appris passe avant tout
        t = re.sub(r"(?<![\w-])(" + "|".join(re.escape(k) for k in sorted(perso, key=len, reverse=True)) + r")(?![\w-])",
                   lambda m: next((v for k, v in perso.items() if k.lower() == m.group(1).lower()), m.group(1)), t,
                   flags=re.I)
    langue = (langue or "fr")[:2]
    t = re.sub(r"```.*?```", " ", t, flags=re.S)                    # pas de bloc de code lu à voix haute
    t = re.sub(r"`([^`]{1,60})`", r"\1", t)
    t = re.sub(r"https?://(?:www\.)?([\w.-]+)\S*", r"\1", t)        # un lien : on dit juste le site
    t = re.sub(r"\bwww\.", "", t)
    t = re.sub(r"[\U0001F000-\U0001FAFF☀-➿️‍]", "", t)
    t = re.sub(r"[*_#~>\[\]|]", " ", t)
    t = re.sub(r"^\s*[-•·▪]\s+", "", t, flags=re.M)                   # puces de liste
    t = re.sub(r"\s*\n+\s*", ". ", t.strip())                         # une ligne = une phrase (une pause)
    t = re.sub(r"\.{3,}", "…", t)
    t = re.sub(r"([!?])\1+", r"\1", t)
    t = re.sub(r"\s+[–—-]\s+", ", ", t)                               # tirets d'incise : une petite pause
    t = re.sub(r"\(([^()]{1,120})\)", r", \1,", t)                    # parenthèses : comme des virgules
    t = re.sub(r"[«»“”\"]", "", t)
    t = interjections(t, langue)
    if langue == "fr":
        t = _fr(t)
    elif langue == "en":
        t = _en(t)
    elif langue in AUTRES:
        t = AUTRES[langue](t)
    t = re.sub(r"\s+([,.;:!?…])", r"\1", t)
    t = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", t)
    t = re.sub(r"\.\s*,", ".", t)
    t = re.sub(r",\s*\.", ".", t)
    t = re.sub(r"^[\s,.;:]+", "", t)
    t = re.sub(r"\.(?:\s*\.)+", ".", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip()


# ------------------------------------------------------------------ « hmmm », « pfff », « hihi »… dits comme des sons
INTERJ_FR = [
    (r"\bm+h+m+\b", "heum heum"),                                   # « mhm » (oui oui)
    (r"\bh*m{2,}h*\b|\bhm+\b|\bh+m+\b", "heum"),                       # « hmmm », « mmmh », « hm »
    (r"\bh+m+p+f+\b", "eumf"),
    (r"\b(?:hi){2,}\b|\bhi-hi\b", "hi hi"),
    (r"\b(?:h[eé]){2,}\b", "hé hé"),
    (r"\b(?:ha){2,}h?\b|\bahah\b|\bmdr+\b|\blol+\b", "ha ha"),
    (r"\b(?:ho){2,}\b", "ho ho"),
    (r"\bpf+t*\b", "pfeuh"),
    (r"\bbr{2,}\b", "breu"),
    (r"\bgr{2,}\b", "greu"),
    (r"\bts{2,}\b", "tsse"),
    (r"\b[cs]h{2,}\b|\bchut+\b", "chut"),
    (r"\bz{3,}\b", ""),                                              # « zzz » : elle dort, on ne le lit pas
    (r"\bbeurk+\b", "beurque"),
    (r"\bouh+\b", "ouh"),
    (r"\bmiam+\b", "miam"),
]
INTERJ_AUTRES = [(r"\bh*m{2,}h*\b", "hmm"), (r"\bz{3,}\b", ""), (r"\bp+f{2,}\b", "pff")]


def interjections(t, langue="fr"):
    """Les petits sons (hmmm, pfff, hihi, brrr…) : prononcés comme des sons, pas lettre par lettre."""
    for rx, rep in (INTERJ_FR if langue == "fr" else INTERJ_AUTRES):
        t = re.sub(rx, rep, t, flags=re.I)
    t = re.sub(r"([a-zà-ÿ])\1{2,}", r"\1", t)                     # « nooon », « ouiii », « ahhh » -> non, oui, ah
    return t


def _fr(t):
    for rx, rep in ABREV_FR:
        t = re.sub(rx, rep, t)
    # adresses mail et sites : « arobase », « point »
    t = re.sub(r"\b([\w.+-]+)@([\w-]+)\.([a-z]{2,4})\b",
               lambda m: m.group(1).replace(".", " point ") + " arobase " + m.group(2) + " point " + m.group(3), t)
    t = re.sub(r"\b([a-z0-9-]{2,})\.(fr|com|org|net|io|be|ch|ca|eu|info|tv|gg|ai)\b", r"\1 point \2", t)
    # dates et heures
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b", lambda m: _date_fr(*m.groups()) or m.group(0), t)
    t = re.sub(r"\b([01]?\d|2[0-3])\s?[hH]\s?([0-5]\d)\b", lambda m: _heure_fr(m.group(1), m.group(2)), t)
    t = re.sub(r"\b([01]?\d|2[0-3])\s?[hH]\b", lambda m: _heure_fr(m.group(1)), t)
    t = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b(?!:)", lambda m: _heure_fr(m.group(1), m.group(2)), t)
    # siècles, rois et papes en chiffres romains
    t = re.sub(r"\b([IVXLC]{1,6})(?:e|ème|er|re)\s+(siècles?|millénaire|arrondissement|république|empire|édition|"
               r"régiment|round|étage)", lambda m: (ordinal_fr(romain(m.group(1))) if romain(m.group(1)) else m.group(1))
               + " " + m.group(2), t, flags=re.I)
    t = re.sub(r"\b([A-ZÉ][a-zéèëï-]+) (XVIII|XVII|XIII|VIII|XVI|XIV|XII|XIX|III|VII|II|IV|VI|IX|XI|XV|XX)\b",
               lambda m: m.group(1) + " " + nombre_fr(romain(m.group(2))), t)
    t = re.sub(r"\b([A-ZÉ][a-zéèëï-]+) Ier\b", r"\1 premier", t)
    # ordinaux : 1er, 2e, 3ème…
    t = re.sub(r"\b1(?:er)\b", "premier", t)
    t = re.sub(r"\b1(?:re|ère)\b", "première", t)
    t = re.sub(r"\b(\d+)(?:e|è|ème|eme)\b", lambda m: ordinal_fr(m.group(1)), t)
    # « 21 minutes » -> « vingt-et-une minutes », « 1 fois » -> « une fois »
    def fem_nombre(m):
        n = int(m.group(1))
        if n % 10 == 1 and n % 100 != 11 and n < 1000000:
            return _feminin(nombre_fr(n)) + " " + m.group(2)
        return m.group(0)
    t = re.sub(r"\b(\d+)\s+" + NOMS_FEMININS + r"\b", fem_nombre, t)
    # grands nombres écrits avec des espaces ou des points (1 000 000), et décimales
    t = re.sub(r"\b\d{1,3}(?:[   .]\d{3})+\b(?!\.\d)", lambda m: re.sub(r"\D", "", m.group(0)), t)
    t = re.sub(r"\b(\d+),(\d{2})\s?€", lambda m: m.group(1) + " euros " + m.group(2), t)
    t = re.sub(r"\b(\d+),(\d+)\b", lambda m: m.group(1) + " virgule " +
               (" ".join(m.group(2)) if m.group(2).startswith("0") else m.group(2)), t)
    t = re.sub(r"(?<![\d.])(\d+)\.(\d{1,2})\b(?!\.\d)", r"\1 virgule \2", t)
    # symboles et monnaies
    t = re.sub(r"(\d)\s?%", r"\1 pour cent", t)
    t = re.sub(r"(\d)\s?€", r"\1 euros", t)
    t = re.sub(r"€\s?(\d[\d ]*)", r"\1 euros", t)
    t = re.sub(r"\$\s?(\d[\d ]*)", r"\1 dollars", t)
    t = re.sub(r"(\d)\s?\$", r"\1 dollars", t)
    t = re.sub(r"(\d)\s?£", r"\1 livres", t)
    t = re.sub(r"(\d)\s?°\s?C\b", r"\1 degrés", t)
    t = re.sub(r"(\d)\s?°", r"\1 degrés", t)
    t = re.sub(r"(\d)\s?[x×]\s?(\d)", r"\1 fois \2", t)
    t = re.sub(r"(\d)\s?\+\s?(\d)", r"\1 plus \2", t)
    t = re.sub(r"(\d)\s?=\s?(\d)", r"\1 égal \2", t)
    t = re.sub(r"\+\s?(\d)", r"plus \1", t)
    t = re.sub(r"(\d)\s?/\s?(\d+)\b", lambda m: m.group(1) + " sur " + m.group(2), t)
    for unite, mot in UNITES_FR:                                     # unités après un nombre
        t = re.sub(r"(\d)\s?" + re.escape(unite) + r"(?![\wÀ-ÿ/²])", r"\1 " + mot, t)
    t = t.replace("&", " et ").replace("→", ", ").replace("≈", " environ ").replace("≠", " différent de ")
    t = re.sub(r"(?<=\w)/(?=\w)", " ou ", t)                          # « et/ou », « oui/non »
    # MOTS EN MAJUSCULES : les titres qui crient redeviennent normaux, les sigles s'épellent
    t = re.sub(r"\b(?:[A-ZÉÈÀÇ'’-]{2,}[\s,]+){2,}[A-ZÉÈÀÇ'’-]{2,}\b", lambda m: m.group(0).lower(), t)   # phrase criée

    def maj(m):
        w = m.group(0)
        if w in DIRE_FR:
            return w
        if w in EPELER or (len(w) <= 5 and not re.search(r"[AEIOUYÉÈ]", w)):
            return " ".join(w)
        return w.lower() if len(w) >= 4 else w
    t = re.sub(r"\b[A-ZÉÈÀ]{2,}\b", maj, t)
    t = _remplacer_mots(t, DIRE_FR)
    return t


def _unites(t, table):
    for unite, mot in table:
        t = re.sub(r"(\d)\s?" + re.escape(unite) + r"(?![\w/²])", r"\1 " + mot, t)
    return t


def _en(t):
    t = re.sub(r"\bMr\.\s", "Mister ", t)
    t = re.sub(r"\bMrs\.\s", "Missus ", t)
    t = re.sub(r"\bDr\.\s(?=[A-Z])", "Doctor ", t)
    t = re.sub(r"\$\s?(\d[\d,]*(?:\.\d+)?)", r"\1 dollars", t)
    t = re.sub(r"£\s?(\d[\d,]*)", r"\1 pounds", t)
    t = re.sub(r"€\s?(\d[\d,]*)", r"\1 euros", t)
    t = re.sub(r"\b([01]?\d|2[0-3])h([0-5]\d)\b", r"\1:\2", t)
    t = _unites(t, [("km/h", "kilometers per hour"), ("mph", "miles per hour"), ("km", "kilometers"),
                    ("kg", "kilograms"), ("cm", "centimeters"), ("mm", "millimeters"), ("GB", "gigabytes"),
                    ("MB", "megabytes"), ("TB", "terabytes"), ("Go", "gigabytes"), ("Mo", "megabytes"),
                    ("GHz", "gigahertz"), ("MHz", "megahertz"), ("Mb/s", "megabits per second"), ("ms", "milliseconds"),
                    ("min", "minutes"), ("lbs", "pounds"), ("lb", "pounds"), ("ft", "feet"), ("fps", "frames per second")])
    t = re.sub(r"\b(AI|PC|CPU|GPU|USB|PDF|URL|SSD|RAM)\b", lambda m: {"RAM": "ram"}.get(m.group(1), " ".join(m.group(1))), t)
    t = t.replace("+", " plus ") if re.search(r"\d\s?\+\s?\d", t) else t
    t = re.sub(r"(?<=\w)/(?=\w)", " or ", t)
    t = re.sub(r"(\d)\s?%", r"\1 percent", t)
    t = re.sub(r"(\d)\s?€", r"\1 euros", t)
    t = re.sub(r"(\d)\s?°\s?C\b", r"\1 degrees Celsius", t)
    t = re.sub(r"(\d)\s?°\s?F\b", r"\1 degrees Fahrenheit", t)
    t = re.sub(r"(\d)\s?°", r"\1 degrees", t)
    t = re.sub(r"\be\.g\.", "for example", t)
    t = re.sub(r"\bi\.e\.", "that is", t)
    t = re.sub(r"\bvs\.?\s", "versus ", t)
    t = re.sub(r"\betc\.", "et cetera.", t)
    t = t.replace("&", " and ").replace("→", ", ")
    t = re.sub(r"\b([a-z0-9-]{2,})\.(com|org|net|io|uk|ai)\b", r"\1 dot \2", t)
    return t


# ------------------------------------------------------------------ les autres langues
_ORD_ES = {1: "primer", 2: "segund", 3: "tercer", 4: "cuart", 5: "quint", 6: "sext", 7: "séptim", 8: "octav",
           9: "noven", 10: "décim"}


def _es(t):
    t = re.sub(r"\bEE\.\s?UU\.", "Estados Unidos", t)
    t = re.sub(r"\bSr\.\s", "señor ", t)
    t = re.sub(r"\bSra\.\s", "señora ", t)
    t = re.sub(r"\bSrta\.\s", "señorita ", t)
    t = re.sub(r"\bDr\.\s", "doctor ", t)
    t = re.sub(r"\bDra\.\s", "doctora ", t)
    t = re.sub(r"\bp\.\s?ej\.", "por ejemplo", t)
    t = re.sub(r"\betc\.", "etcétera.", t)
    t = re.sub(r"\b(\d{1,2})\s?[ºo°]\b(?!C)", lambda m: (_ORD_ES.get(int(m.group(1)), "") + "o") if int(m.group(1))
               in _ORD_ES else m.group(0), t)
    t = re.sub(r"\b(\d{1,2})\s?ª", lambda m: (_ORD_ES.get(int(m.group(1)), "") + "a") if int(m.group(1)) in _ORD_ES
               else m.group(0), t)
    t = re.sub(r"(\d)\s?%", r"\1 por ciento", t)
    t = re.sub(r"(\d)\s?€", r"\1 euros", t)
    t = re.sub(r"€\s?(\d+)", r"\1 euros", t)
    t = re.sub(r"\$\s?(\d+)", r"\1 dólares", t)
    t = re.sub(r"(\d)\s?\$", r"\1 dólares", t)
    t = re.sub(r"(\d)\s?°\s?C\b", r"\1 grados", t)
    t = re.sub(r"(\d)\s?°", r"\1 grados", t)
    t = _unites(t, [("km/h", "kilómetros por hora"), ("km", "kilómetros"), ("kg", "kilos"), ("cm", "centímetros"),
                    ("GB", "gigas"), ("Go", "gigas"), ("MB", "megas"), ("GHz", "gigahercios"), ("min", "minutos")])
    t = t.replace("&", " y ")
    t = re.sub(r"(\d)\s?\+\s?(\d)", r"\1 más \2", t)
    t = re.sub(r"\b([a-z0-9-]{2,})\.(com|es|org|net|mx|ar)\b", r"\1 punto \2", t)
    t = re.sub(r"\b(IA|PC|CPU|USB|PDF|GPU)\b", lambda m: " ".join(m.group(1)), t)
    return t


def plur_ru(n, formes):
    """1 процент, 2 процента, 5 процентов."""
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return formes[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return formes[1]
    return formes[2]


def _ru(t):
    def avec(rx, formes):
        nonlocal t

        def r(m):
            dec = m.group(2) or ""
            return m.group(1) + dec + " " + (formes[1] if dec else plur_ru(m.group(1), formes))
        t = re.sub(r"(\d+)([.,]\d+)?\s?" + rx, r, t)
    avec(r"%", ("процент", "процента", "процентов"))
    avec(r"°\s?C\b", ("градус Цельсия", "градуса Цельсия", "градусов Цельсия"))
    avec(r"°", ("градус", "градуса", "градусов"))
    avec(r"км/ч", ("километр в час", "километра в час", "километров в час"))
    avec(r"км\b", ("километр", "километра", "километров"))
    avec(r"кг\b", ("килограмм", "килограмма", "килограммов"))
    avec(r"(?:руб\.|₽)", ("рубль", "рубля", "рублей"))
    avec(r"\$", ("доллар", "доллара", "долларов"))
    avec(r"€", ("евро", "евро", "евро"))
    avec(r"ГБ\b", ("гигабайт", "гигабайта", "гигабайт"))
    avec(r"мин\.?(?=\s|$)", ("минута", "минуты", "минут"))
    t = re.sub(r"\bт\.\s?е\.", "то есть", t)
    t = re.sub(r"\bи\s?т\.\s?д\.", "и так далее.", t)
    t = re.sub(r"\bи\s?т\.\s?п\.", "и тому подобное.", t)
    t = re.sub(r"\b([вВ])\s(\d{4})\s?г\.(?=\s+[А-ЯЁA-Z]|\s*$)", r"\1 \2 году.", t)
    t = re.sub(r"\b([вВ])\s(\d{4})\s?г\.", r"\1 \2 году", t)
    t = re.sub(r"(\d{4})\s?г\.(?=\s+[А-ЯЁA-Z]|\s*$)", r"\1 год.", t)
    t = re.sub(r"(\d{4})\s?г\.", r"\1 год", t)
    t = re.sub(r"(\d)\s?млн\b", r"\1 миллионов", t)
    t = re.sub(r"(\d)\s?млрд\b", r"\1 миллиардов", t)
    t = re.sub(r"(\d)\s?тыс\.", r"\1 тысяч", t)
    t = t.replace("&", " и ")
    t = re.sub(r"\b([a-z0-9-]{2,})\.(ru|com|org|net)\b", r"\1 точка \2", t)
    return t


def _zh(t):
    t = re.sub(r"(\d+(?:\.\d+)?)\s?%", r"百分之\1", t)
    t = re.sub(r"(\d)\s?°\s?C|(\d)\s?℃", lambda m: (m.group(1) or m.group(2)) + "摄氏度", t)
    t = re.sub(r"(\d)\s?°", r"\1度", t)
    t = re.sub(r"\$\s?(\d+(?:\.\d+)?)", r"\1美元", t)
    t = re.sub(r"(\d)\s?€|€\s?(\d+)", lambda m: (m.group(1) or m.group(2)) + "欧元", t)
    t = _unites(t, [("km/h", "公里每小时"), ("km", "公里"), ("kg", "公斤"), ("cm", "厘米"), ("GB", "G"),
                    ("MB", "兆"), ("GHz", "吉赫兹"), ("min", "分钟")])
    t = t.replace("&", "和")
    t = re.sub(r"(?<![a-z0-9-])([a-z0-9-]{2,})\.(com|cn|org|net)(?![a-z])", r"\1点\2", t)
    return t


def _ja(t):
    t = re.sub(r"(\d)\s?%", r"\1パーセント", t)
    t = re.sub(r"(\d)\s?(?:°\s?C|℃)", r"\1度", t)
    t = re.sub(r"(\d)\s?°", r"\1度", t)
    t = re.sub(r"\$\s?(\d+(?:\.\d+)?)", r"\1ドル", t)
    t = re.sub(r"(\d)\s?€|€\s?(\d+)", lambda m: (m.group(1) or m.group(2)) + "ユーロ", t)
    t = re.sub(r"(\d)\s?円", r"\1円", t)
    t = _unites(t, [("km/h", "キロメートル毎時"), ("km", "キロメートル"), ("kg", "キログラム"), ("cm", "センチ"),
                    ("GB", "ギガバイト"), ("MB", "メガバイト"), ("GHz", "ギガヘルツ"), ("min", "分")])
    t = t.replace("&", "と")
    t = re.sub(r"(?<![a-z0-9-])([a-z0-9-]{2,})\.(com|jp|org|net)(?![a-z])", r"\1ドット\2", t)
    return t


def _hi(t):
    t = re.sub(r"(\d)\s?%", r"\1 प्रतिशत", t)
    t = re.sub(r"(\d)\s?°\s?C\b", r"\1 डिग्री सेल्सियस", t)
    t = re.sub(r"(\d)\s?°", r"\1 डिग्री", t)
    t = re.sub(r"₹\s?(\d[\d,]*)", r"\1 रुपये", t)
    t = re.sub(r"(\d)\s?(?:रु\.|Rs\.?)", r"\1 रुपये", t)
    t = re.sub(r"\$\s?(\d+)", r"\1 डॉलर", t)
    t = re.sub(r"(\d)\s?€|€\s?(\d+)", lambda m: (m.group(1) or m.group(2)) + " यूरो", t)
    t = _unites(t, [("km/h", "किलोमीटर प्रति घंटा"), ("km", "किलोमीटर"), ("kg", "किलो"), ("cm", "सेंटीमीटर"),
                    ("GB", "जीबी"), ("min", "मिनट")])
    t = t.replace("&", " और ")
    t = re.sub(r"\b([a-z0-9-]{2,})\.(com|in|org|net)\b", r"\1 डॉट \2", t)
    return t


AUTRES = {"es": _es, "ru": _ru, "zh": _zh, "ja": _ja, "hi": _hi}


# ------------------------------------------------------------------ lire l'actu comme on raconte
PREFIXES_TITRE = r"^(?:(?:VID[ÉE]O|DIRECT|EN DIRECT|LIVE|INFO [A-Z ]+|INFOS?|PHOTOS?|REPLAY|EXCLUSIF|ALERTE|" \
                 r"TÉMOIGNAGE|TRIBUNE|ENQU[ÊE]TE|ANALYSE|R[ÉE]CIT|INTERVIEW|PODCAST|BREAKING|UPDATE|WATCH|OPINION)" \
                 r"\s*[.:\-–—|]\s*)+"


def titre_naturel(titre, source="", langue="fr"):
    """Un titre prêt à être dit : sans « VIDÉO. », sans « - Le Monde » à la fin, sans MAJUSCULES qui crient."""
    t = (titre or "").strip()
    t = re.sub(PREFIXES_TITRE, "", t, flags=re.I)
    if source:
        t = re.sub(r"\s*[-–—|:]\s*" + re.escape(source) + r"\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*[|–—]\s*[^|–—]{2,40}$", "", t) if re.search(r"\s[|]\s", t) else t
    t = re.sub(r"\s+", " ", t).strip(" .;:-–—")
    if t and t == t.upper() and len(t) > 12:                       # tout en majuscules : on le remet en phrase
        t = t[:1] + t[1:].lower()
    cjk = (langue or "")[:2] in ("zh", "ja")
    if t and t[-1] not in "!?…。！？":
        t += "。" if cjk else "."
    return t


ENCHAINEMENTS = {
    "fr": {"premier": ["", "", "Pour commencer, "],
           "suite": ["Ensuite, ", "Autre info : ", "On continue. ", "Et aussi : ", "Pendant ce temps, ", "Par ailleurs, ",
                     "Autre sujet : ", ""],
           "dernier": ["Et pour finir, ", "Enfin, ", "Dernière info : "],
           "source": ["{t} C'est {s} qui en parle.", "Selon {s} : {t}", "D'après {s} : {t}", "{s} titre : {t}",
                      "Sur {s} : {t}", "{t}"],
           "fin": ["Voilà pour l'essentiel ! Clique sur un titre si tu veux en savoir plus.",
                   "C'est tout pour l'instant. Un titre t'intéresse ? Clique dessus.",
                   "Voilà ! Si tu veux lire un article en entier, clique sur son titre."]},
    "en": {"premier": ["", "First up, "],
           "suite": ["Next, ", "Also, ", "Meanwhile, ", "In other news, ", "Moving on. ", ""],
           "dernier": ["And finally, ", "Lastly, ", "One last story: "],
           "source": ["According to {s}: {t}", "{s} reports: {t}", "From {s}: {t}", "{t}"],
           "fin": ["That's the gist! Click a headline if you want to know more.",
                   "That's all for now. Click any story to read it."]},
    "es": {"premier": ["", "Para empezar, "],
           "suite": ["Después, ", "Otra noticia: ", "Además, ", "Mientras tanto, ", ""],
           "dernier": ["Y para terminar, ", "Por último, "],
           "source": ["Según {s}: {t}", "{s} informa: {t}", "{t}"],
           "fin": ["¡Eso es lo esencial! Haz clic en un titular si quieres saber más."]},
    "ru": {"premier": ["", "Для начала. "],
           "suite": ["Далее. ", "Ещё новость: ", "Кроме того, ", ""],
           "dernier": ["И напоследок. ", "И последнее: "],
           "source": ["Как пишет {s}: {t}", "{s}: {t}", "{t}"],
           "fin": ["Вот главное! Нажми на заголовок, если хочешь узнать больше."]},
    "zh": {"premier": ["", "首先，"],
           "suite": ["接下来，", "另外，", "还有，", "同时，", ""],
           "dernier": ["最后，"],
           "source": ["据{s}报道：{t}", "{s}：{t}", "{t}"],
           "fin": ["以上就是主要新闻！想了解更多，就点一下标题吧。"]},
    "ja": {"premier": ["", "まずは、"],
           "suite": ["続いて、", "次に、", "また、", "一方、", ""],
           "dernier": ["最後に、"],
           "source": ["{s}によると、{t}", "{s}より：{t}", "{t}"],
           "fin": ["以上、主なニュースでした！詳しく知りたいときは見出しをクリックしてね。"]},
    "hi": {"premier": ["", "सबसे पहले, "],
           "suite": ["इसके बाद, ", "साथ ही, ", "एक और खबर: ", "इधर, ", ""],
           "dernier": ["और आखिर में, "],
           "source": ["{s} के अनुसार: {t}", "{s}: {t}", "{t}"],
           "fin": ["ये रहीं मुख्य खबरें! ज़्यादा जानना हो तो किसी शीर्षक पर क्लिक करो।"]},
}


def annonce(i, n, titre, source="", langue="fr", rnd=None):
    """La phrase pour le titre n° i (sur n), avec un enchaînement et la source dite de façon variée."""
    rnd = rnd or random
    e = ENCHAINEMENTS.get((langue or "fr")[:2])
    t = titre_naturel(titre, source, langue)
    if not e:                                                      # (autres langues : simple, mais propre)
        return (f"{source}: " if source else "") + t
    choix = e["premier"] if i == 0 else e["dernier"] if i == n - 1 and n > 2 else e["suite"]
    lien = rnd.choice([c for c in choix if not c or c not in _DERNIERS] or choix)    # pas deux fois le même
    _DERNIERS[:] = ([lien] + _DERNIERS)[:3]
    if source:
        modeles = e["source"]
        if lien.rstrip().endswith(":"):                            # pas « Et aussi : selon X : … »
            modeles = [m for m in modeles if not m.startswith(_PREPOS)] or modeles
        modele = rnd.choice(modeles)
        phrase = modele.format(s=source, t=t)
    else:
        phrase = t
    if lien.rstrip().endswith((",", ":")) and phrase[:1].isupper() and not modele_commence_par_source(phrase, source):
        phrase = phrase[:1].lower() + phrase[1:] if _minuscule_ok(phrase) else phrase
    return lien + phrase


_DERNIERS = []
_PREPOS = ("Selon", "D'après", "Sur", "According", "From", "Según", "Как")


def modele_commence_par_source(phrase, source):
    return bool(source) and phrase.startswith(source)


def _minuscule_ok(phrase):
    """« Ensuite, selon… » oui ; « Ensuite, emmanuel Macron… » non : on ne touche qu'aux mots outils."""
    premier = re.split(r"[\s:,]", phrase, 1)[0]
    return premier in ("Selon", "D'après", "Sur", "According", "From", "Según", "Как")


def fin_lecture(langue="fr", rnd=None):
    e = ENCHAINEMENTS.get((langue or "fr")[:2])
    return (rnd or random).choice(e["fin"]) if e else ""


def enchainer(articles, langue="fr", intro=""):
    """[(source, titre), …] -> un seul texte qui se lit comme une petite revue de presse."""
    n = len(articles)
    phrases = [annonce(i, n, titre, src, langue) for i, (src, titre) in enumerate(articles)]
    return (intro + " " if intro else "") + " ".join(phrases)
