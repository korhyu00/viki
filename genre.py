"""⚥ Masculin / féminin : Viki accorde ce qu'elle te dit selon qui tu es (« tu es prête », « estás lista »,
« ты готова »…) et parle d'elle-même selon le personnage (une fille par défaut, ou un garçon).
Les phrases de Viki sont écrites au masculin pour « toi » et au féminin pour « elle » : on n'y touche que si
ce n'est pas le bon. Seuls les mots juste après « tu es », « je suis »… sont changés, et seulement ceux qu'on
connaît : on ne risque pas d'abîmer le reste de la phrase."""
import re

# ------------------------------------------------------------------ français
# masculin -> féminin (les irréguliers et les plus courants ; le reste suit les règles plus bas)
FEM_FR = {
    "beau": "belle", "fou": "folle", "mou": "molle", "gentil": "gentille", "pareil": "pareille", "fier": "fière",
    "cher": "chère", "premier": "première", "dernier": "dernière", "léger": "légère", "entier": "entière",
    "prêt": "prête", "complet": "complète", "inquiet": "inquiète", "discret": "discrète", "secret": "secrète",
    "doux": "douce", "roux": "rousse", "faux": "fausse", "vieux": "vieille", "nouveau": "nouvelle", "jaloux": "jalouse",
    "blanc": "blanche", "franc": "franche", "sec": "sèche", "frais": "fraîche", "long": "longue", "gros": "grosse",
    "bas": "basse", "las": "lasse", "épais": "épaisse", "gras": "grasse", "malin": "maligne", "bon": "bonne",
    "mignon": "mignonne", "champion": "championne", "ami": "amie", "copain": "copine", "meilleur": "meilleure",
    "seul": "seule", "nul": "nulle", "pareils": "pareilles", "heureux": "heureuse", "joyeux": "joyeuse",
    "sérieux": "sérieuse", "curieux": "curieuse", "courageux": "courageuse", "nerveux": "nerveuse",
    "paresseux": "paresseuse", "généreux": "généreuse", "amoureux": "amoureuse", "chanceux": "chanceuse",
    "merveilleux": "merveilleuse", "malheureux": "malheureuse", "ambitieux": "ambitieuse", "précieux": "précieuse",
    "travailleur": "travailleuse", "rêveur": "rêveuse", "menteur": "menteuse", "tricheur": "tricheuse",
    "joueur": "joueuse", "blagueur": "blagueuse", "créateur": "créatrice", "sportif": "sportive", "actif": "active",
    "attentif": "attentive", "créatif": "créative", "naïf": "naïve", "vif": "vive", "neuf": "neuve", "sûr": "sûre",
    "mûr": "mûre", "grand": "grande", "petit": "petite", "fort": "forte", "content": "contente", "génial": "géniale",
    "normal": "normale", "loyal": "loyale", "spécial": "spéciale", "brillant": "brillante", "intelligent": "intelligente",
    "patient": "patiente", "impatient": "impatiente", "absent": "absente", "présent": "présente", "certain": "certaine",
    "parti": "partie", "fini": "finie", "ravi": "ravie", "surpris": "surprise", "assis": "assise", "pris": "prise",
    "épuisé": "épuisée", "revenu": "revenue", "venu": "venue", "perdu": "perdue", "déçu": "déçue", "ému": "émue",
    "têtu": "têtue", "chaud": "chaude", "lent": "lente", "rapide": "rapide", "roi": "reine", "prince": "princesse",
    "héros": "héroïne", "chéri": "chérie", "mort": "morte", "allé": "allée", "levé": "levée", "couché": "couchée",
}
MASC_FR = {v: k for k, v in FEM_FR.items() if v != k}
# des mots qui ne changent pas (ou qu'il ne faut pas toucher) : adverbes, prépositions, mots invariables
INVARIABLES = {"là", "ici", "en", "à", "au", "sur", "dans", "chez", "avec", "pour", "de", "du", "des", "le", "la", "les",
               "un", "une", "mon", "ma", "ton", "ta", "son", "sa", "top", "super", "cool", "sympa", "ok", "okay",
               "vers", "devant", "derrière", "encore", "déjà", "toujours", "jamais", "plus", "moins", "pas", "si",
               "bien", "très", "trop", "vraiment", "tellement", "sûrement", "peut-être", "aussi", "enfin", "tout",
               "comme", "en", "occupé·e", "debout", "pro", "boss", "génie", "chef", "ange", "amour", "as", "crack",
               "parfait·e", "là-dessus", "dessus", "dessous", "dedans", "dehors", "partout", "loin", "près"}
MOTS_OUTILS = {"comment", "maintenant", "avant", "pendant", "souvent", "autant", "tant", "durant", "quand", "dont",
               "sans", "sous", "contre", "entre", "parmi", "depuis", "après", "selon", "hier", "demain", "aujourd'hui",
               "combien", "pourquoi", "où", "alors", "ensuite", "puis", "mais", "ou", "et", "donc", "car", "ni",
               "quoi", "qui", "que", "lui", "elle", "eux", "moi", "toi", "nous", "vous", "rien", "personne", "y",
               "ça", "cela", "ceci", "celui", "ce", "cet", "cette", "ces", "on", "il", "ils", "elles", "leur", "notre",
               "votre", "nos", "vos", "tes", "mes", "ses", "certainement", "devenu", "en train", "train", "bout",
               "fait", "dit", "mis", "avant-hier", "partout", "longtemps", "beaucoup", "autant", "gentiment"}
ADVERBES_FR = r"(?:(?:pas|plus|bien|très|trop|vraiment|si|tellement|encore|déjà|toujours|un peu|assez|super|" \
              r"vachement|hyper|carrément|sûrement|peut-être|aussi|enfin|jamais|tout|toute|complètement|" \
              r"totalement|vraiment pas|presque|à nouveau|quand même|sans doute)\s+)*"
TU_FR = r"\b(tu es|t'es|es-tu|tu étais|tu seras|tu serais|tu sembles|tu as l'air|t'as l'air|tu as été|tu avais l'air|" \
        r"tu restes|tu deviens|tu te sens|te sens-tu|tu te sentais|tu n'es|t'es pas|tu n'étais|tu es resté|" \
        r"tu t'es|tu t'étais|toi qui es|tu te trouves|tu te crois|tu ne te sens)\s+"
JE_FR = r"\b(je suis|j'étais|je serai|je serais|je me sens|je reste|je deviens|je ne suis|suis-je|j'ai été|" \
        r"je me suis|je m'étais|je me sentais|je ne me sens|moi qui suis|je me trouve)\s+"


def fem_fr(w):
    """Le féminin d'un mot (adjectif / participe / nom courant), ou None si on ne sait pas."""
    lw = w.lower()
    if lw in INVARIABLES or lw in MOTS_OUTILS or lw.endswith("ment") or \
            not re.fullmatch(r"[a-zàâäçéèêëîïôöûùüÿœ'-]+", lw) or len(lw) < 2:
        return None
    if lw in FEM_FR:
        f = FEM_FR[lw]
    elif lw in MASC_FR or lw.endswith(("ée", "euse", "ive", "ère", "ienne", "onne", "ette", "trice")):
        return None                                                      # déjà au féminin
    elif lw.endswith("e"):
        return None                                                      # « adorable », « triste » : pareil
    elif lw.endswith(("é", "i", "u", "is", "us", "ant", "ent", "ain", "al", "ard", "ot", "ais", "ois", "in")):
        f = lw + "e"
    elif lw.endswith("eux"):
        f = lw[:-1] + "se"
    elif lw.endswith("if"):
        f = lw[:-1] + "ve"
    elif lw.endswith("ier"):
        f = lw[:-2] + "ère"
    elif lw.endswith(("ien", "en")):
        f = lw + "ne"
    elif lw.endswith("el"):
        f = lw + "le"
    elif lw.endswith("on"):
        f = lw + "ne"
    elif lw.endswith("eur") and lw[:-3] and lw not in ("peur", "coeur", "cœur", "heur", "humeur"):
        f = lw[:-1] + "se"
    else:
        return None
    return f[:1].upper() + f[1:] if w[:1].isupper() else f


def masc_fr(w):
    """Le masculin d'un mot (pour un personnage garçon), seulement si on est sûr."""
    lw = w.lower()
    if lw in INVARIABLES:
        return None
    if lw in MASC_FR:
        m = MASC_FR[lw]
    elif lw.endswith("ée") and len(lw) > 3:
        m = lw[:-1]
    elif lw.endswith("euse") and lw[:-4] + "eux" in FEM_FR:
        m = lw[:-4] + "eux"
    elif lw.endswith("euse") and len(lw) > 5:
        m = lw[:-4] + "eux"
    elif lw.endswith(("ie", "ue")) and len(lw) > 3 and lw not in ("vie", "rue"):
        m = lw[:-1]
    elif lw.endswith("ive") and len(lw) > 4:
        m = lw[:-2] + "f"
    elif lw.endswith("ière"):
        m = lw[:-4] + "ier"
    elif lw.endswith(("ente", "ante", "aine")) and len(lw) > 5:
        m = lw[:-1]
    else:
        return None
    return m[:1].upper() + m[1:] if w[:1].isupper() else m


def _accorder(texte, declencheur, adverbes, change, mots_max=2):
    """Change le (ou les deux) mot(s) juste après le déclencheur (« tu es vraiment XXX et YYY »)."""
    rx = re.compile(declencheur + "(" + adverbes + r")([^\W\d_][\w'’-]*)((?:\s+(?:et|y|и)\s+[^\W\d_][\w'’-]*)?)", re.I)

    def rep(m):
        mot = m.group(3)
        if "'" in mot or "’" in mot:
            return m.group(0)
        nouveau = change(mot) or mot
        suite = m.group(4)
        if suite and mots_max > 1:
            m2 = re.match(r"(\s+(?:et|y|и)\s+)(\S+)", suite)
            if m2:
                suite = m2.group(1) + (change(m2.group(2)) or m2.group(2))
        return m.group(1) + " " + m.group(2) + nouveau + suite
    return rx.sub(rep, texte)


NOMS_FR = {"champion": "championne", "ami": "amie", "copain": "copine", "héros": "héroïne", "roi": "reine",
           "prince": "princesse", "chéri": "chérie", "meilleur": "meilleure", "chou": "chou", "grand": "grande",
           "petit": "petite", "beau gosse": "belle gosse", "dieu": "déesse", "maître": "maîtresse", "artiste": "artiste",
           "joueur": "joueuse", "gagnant": "gagnante", "vainqueur": "gagnante", "cuisinier": "cuisinière",
           "pêcheur": "pêcheuse", "jardinier": "jardinière", "lecteur": "lectrice", "élève": "élève"}


def feminiser_toi_fr(t):
    t = _accorder(t, TU_FR, ADVERBES_FR, fem_fr)
    # « tu es un vrai champion », « tu es le meilleur », « mon ami », « cher ami », « bien joué, champion ! »
    def art(m):
        avant, det, adj, nom = m.group(1) or "", m.group(2), m.group(3) or "", m.group(4)
        f = NOMS_FR.get(nom.lower())
        if not f:
            return m.group(0)
        voy = re.match(r"[aeiouhéè]", (adj or f).lower())
        det2 = {"un": "une", "le": "la", "mon": "mon" if voy else "ma", "Un": "Une", "Le": "La",
                "Mon": "Mon" if voy else "Ma", "cher": "chère", "Cher": "Chère", "mon cher": "ma chère",
                "Mon cher": "Ma chère"}.get(det, det)
        adj2 = {"vrai ": "vraie ", "petit ": "petite ", "grand ": "grande ", "super ": "super ", "bon ": "bonne ",
                "meilleur ": "meilleure "}.get(adj.lower(), adj)
        return avant + det2 + " " + adj2 + f
    noms = r"(champion|ami|copain|héros|roi|prince|chéri|meilleur|joueur|gagnant|vainqueur|cuisinier|pêcheur|" \
           r"jardinier|lecteur)\b"
    t = re.sub(r"(\b(?:es|t'es|es-tu|étais|seras|serais|deviens|restes) )(un|le|mon|Un|Le|Mon) "
               r"((?:vrai|petit|grand|super|bon|meilleur) )?" + noms, art, t)
    t = re.sub(r"()\b(mon cher|Mon cher|cher|Cher) ()(ami|copain)\b", art, t)
    t = re.sub(r"()\b(mon|Mon) ()(chéri)\b", art, t)
    t = re.sub(r"([,!]\s*)(champion|mon grand|mon petit|mon ami|mon pote)(\s*[!.,?])",
               lambda m: m.group(1) + {"champion": "championne", "mon grand": "ma grande", "mon petit": "ma petite",
                                       "mon ami": "mon amie", "mon pote": "ma copine"}[m.group(2)] + m.group(3), t)
    t = re.sub(r"\b(B|b)ienvenu\b(?!e)", r"\1ienvenue", t)
    return t


SOI_FR = {"Désolée": "Désolé", "désolée": "désolé", "Contente": "Content", "Ravie": "Ravi", "Fière": "Fier",
          "Prête": "Prêt", "Pardon, désolée": "Pardon, désolé"}


def masculiniser_moi_fr(t):
    t = _accorder(t, JE_FR, ADVERBES_FR, masc_fr)
    # « Désolée ! », « Contente de te voir », « Ravie de t'aider » : c'est d'elle qu'on parle
    t = re.sub(r"(^|[.!?…]\s+|,\s+)(Désolée|désolée|Contente|Ravie|Fière|Prête)(?=[\s!,.…]|$)",
               lambda m: m.group(1) + SOI_FR[m.group(2)], t)
    t = re.sub(r"\b(toute)(\s+seul)\b", r"tout\2", t)
    return t


def inclusif_fr(t, genre):
    """« connecté(e) », « prêt·e » : on choisit selon le genre (rien de choisi : on garde)."""
    if genre not in ("m", "f"):
        return t
    t = re.sub(r"(\w)\((e|es|ne|le|se)\)", lambda m: m.group(1) + (m.group(2) if genre == "f" else ""), t)
    t = re.sub(r"(\w)·(e|es|ne|le|se)\b", lambda m: m.group(1) + (m.group(2) if genre == "f" else ""), t)
    return t


# ------------------------------------------------------------------ espagnol
TU_ES = r"\b(estás|eres|pareces|te ves|te sientes|estabas|serás|has estado|estarás|no estás|no eres|estés|seas)\s+"
YO_ES = r"\b(estoy|soy|me siento|estaba|estaré|he estado|no estoy|no soy)\s+"
ADV_ES = r"(?:(?:muy|tan|bien|más|un poco|ya|todavía|demasiado|súper|bastante|realmente|algo|super)\s+)*"
FEM_ES = {"campeón": "campeona", "listo": "lista", "solo": "sola", "bueno": "buena", "malo": "mala", "trabajador": "trabajadora",
          "bienvenido": "bienvenida", "querido": "querida", "amigo": "amiga", "seguro": "segura"}


NE_PAS_ES = {"como", "tanto", "mucho", "poco", "algo", "todo", "cuando", "pero", "claro", "solo?", "mismo", "nuevo?",
             "otro", "hecho", "eso", "esto", "aquello", "caso", "rato", "año", "momento", "lado", "medio", "tipo"}


def fem_es(w):
    lw = w.lower()
    if lw in NE_PAS_ES or lw.endswith(("ando", "iendo", "yendo", "ndo")):
        return None
    if lw in FEM_ES:
        f = FEM_ES[lw]
    elif lw.endswith("o") and len(lw) > 2:
        f = lw[:-1] + "a"
    elif lw.endswith("os") and len(lw) > 3:
        f = lw[:-2] + "as"
    elif lw.endswith(("dor", "ón")):
        f = (lw[:-2] + "ona") if lw.endswith("ón") else lw + "a"
    else:
        return None
    return f[:1].upper() + f[1:] if w[:1].isupper() else f


def masc_es(w):
    lw = w.lower()
    inv = {v: k for k, v in FEM_ES.items()}
    if lw in inv:
        m = inv[lw]
    elif lw.endswith(("ada", "ida", "ita", "osa", "ica", "ista")) and not lw.endswith("ista"):
        m = lw[:-1] + "o"
    elif lw in ("contenta", "lista", "orgullosa", "segura", "cansada", "preparada", "sola", "emocionada",
                "encantada", "sorprendida", "ocupada", "tranquila", "feliz"):
        m = {"lista": "listo", "feliz": "feliz"}.get(lw, lw[:-1] + "o")
    else:
        return None
    return m[:1].upper() + m[1:] if w[:1].isupper() else m


# ------------------------------------------------------------------ russe
FEM_RU = {"готов": "готова", "уверен": "уверена", "прав": "права", "рад": "рада", "занят": "занята",
          "подключён": "подключена", "подключен": "подключена", "один": "одна", "свободен": "свободна",
          "должен": "должна", "дорогой": "дорогая", "молодой": "молодая", "сам": "сама", "умный": "умная",
          "доволен": "довольна", "голоден": "голодна", "болен": "больна", "силён": "сильна", "добр": "добра"}


def fem_ru(w):
    lw = w.lower()
    if lw in FEM_RU:
        f = FEM_RU[lw]
    elif re.fullmatch(r"[а-яё]+л", lw) and len(lw) > 2:              # passé : устал -> устала
        f = lw + "а"
    elif re.fullmatch(r"[а-яё]+лся", lw):
        f = lw[:-3] + "лась"
    elif lw.endswith(("ый", "ий", "ой")) and len(lw) > 3 and lw not in ("мой", "твой", "свой", "этой", "той",
                                                                         "какой-то", "другой?"):
        f = lw[:-2] + "ая"
    else:
        return None
    return f[:1].upper() + f[1:] if w[:1].isupper() else f


def masc_ru(w):
    lw = w.lower()
    inv = {v: k for k, v in FEM_RU.items()}
    if lw in inv:
        m = inv[lw]
    elif re.fullmatch(r"[а-яё]+ла", lw) and len(lw) > 3:
        m = lw[:-1]
    elif lw.endswith("лась"):
        m = lw[:-4] + "лся"
    elif lw.endswith("ая") and len(lw) > 4:
        m = lw[:-2] + "ый"
    else:
        return None
    return m[:1].upper() + m[1:] if w[:1].isupper() else m


TU_RU = r"\b(ты|Ты)\s+"
YA_RU = r"\b(я|Я)\s+"
ADV_RU = r"(?:(?:не|уже|очень|так|совсем|ещё|точно|вроде|тоже|всё|наверное|сегодня|опять|правда|же)\s+)*"


# ------------------------------------------------------------------ hindi (verbes accordés)
def fem_hi(t):
    t = re.sub(r"गए(\s+हो)", r"गई\1", t)
    t = re.sub(r"हुए(\s+हो)", r"हुई\1", t)
    t = re.sub(r"(तुम(?:\s+\S+){0,3}?\s+)(\S+?)े(\s+हो)", lambda m: m.group(1) + m.group(2) + "ी" + m.group(3), t)
    t = re.sub(r"ोगे(?=[\s?!।.,]|$)", "ोगी", t)
    return t


def masc_hi(t):
    t = re.sub(r"गई(\s+हूँ)", r"गया\1", t)
    t = re.sub(r"(मैं(?:\s+\S+){0,3}?\s+)(\S+?)ी(\s+हूँ)", lambda m: m.group(1) + m.group(2) + "ा" + m.group(3), t)
    t = re.sub(r"ूँगी(?=[\s?!।.,]|$)", "ूँगा", t)
    return t


# ------------------------------------------------------------------ tout ensemble
def accorder(texte, langue="fr", toi="", moi="f"):
    """toi : genre de l'utilisateur (« m », « f » ou « » si non dit) ; moi : genre du personnage (« f » / « m »)."""
    if not texte:
        return texte
    langue = (langue or "fr")[:2]
    t = texte
    try:
        if langue == "fr":
            t = inclusif_fr(t, toi)
            if toi == "f":
                t = feminiser_toi_fr(t)
            if moi == "m":
                t = masculiniser_moi_fr(t)
        elif langue == "es":
            if toi == "f":
                t = _accorder(t, TU_ES, ADV_ES, fem_es)
                t = re.sub(r"\b(B|b)ienvenido\b", r"\1ienvenida", t)
                t = re.sub(r"\b(campeón)\b", "campeona", t)
            if moi == "m":
                t = _accorder(t, YO_ES, ADV_ES, masc_es)
        elif langue == "ru":
            if toi == "f":
                t = _accorder(t, TU_RU, ADV_RU, fem_ru)
                t = re.sub(r"\b(такая|какая|самая)\s+([а-яё]+)(ый|ий|ой)\b", r"\1 \2ая", t)
            if moi == "m":
                t = _accorder(t, YA_RU, ADV_RU, masc_ru)
        elif langue == "hi":
            if toi == "f":
                t = fem_hi(t)
            if moi == "m":
                t = masc_hi(t)
    except Exception:
        return texte
    return t


def genre_du_persona(persona):
    """« un jeune homme », « a boy »… -> « m » ; sinon « f » (Viki et ses amies sont des filles)."""
    p = (persona or "").lower()
    if re.search(r"\b(un (jeune |grand |petit )?(homme|garçon|gars|mec|monsieur)|jeune homme|un prince|"
                 r"a (young )?(man|boy|guy)|\bhe\b|\bhim\b|un chevalier|un roi)\b", p):
        return "m"
    return "f"


CONSIGNE_IA = {
    "f": "L'utilisateur est une femme : quand tu lui parles de lui-même, accorde au féminin (tu es prête, contente, "
         "fatiguée…) et dans les autres langues aussi.",
    "m": "L'utilisateur est un homme : quand tu lui parles de lui-même, accorde au masculin (tu es prêt, content…).",
}
CONSIGNE_PERSO = {
    "m": "Tu es un garçon : parle de toi au masculin (je suis content, prêt, désolé…).",
    "f": "Tu es une fille : parle de toi au féminin (je suis contente, prête, désolée…).",
}
