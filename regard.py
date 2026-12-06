"""👀 Ce que tu regardes et ce à quoi tu joues : Viki comprend (par le titre de la fenêtre), commente de temps en
temps, reste avec toi pendant un jeu si tu veux, et t'aide quand tu galères.
Les titres ne partent jamais sur internet tout seuls : commentaires écrits par l'IA locale, sinon des phrases toutes
prêtes. La capture d'écran pour l'aide en jeu ne va qu'à une IA locale qui voit les images."""
import random
import re
import unicodedata

NAVIGATEURS = r"\s*[-—–|]\s*(mozilla firefox|firefox|google chrome|chromium|brave|vivaldi|librewolf|zen browser|" \
              r"microsoft edge|edge|opera|waterfox|floorp|navigation privée|private browsing)\s*$"
SITES = (("youtube", "YouTube"), ("twitch", "Twitch"), ("netflix", "Netflix"), ("crunchyroll", "Crunchyroll"),
         ("prime video", "Prime Video"), ("disney+", "Disney+"), ("wikipédia", "Wikipédia"), ("wikipedia", "Wikipédia"),
         ("reddit", "Reddit"), ("anime-sama", "Anime-Sama"), ("adn", "ADN"))
# pages qu'on ne commente jamais (vie privée)
PRIVE = re.compile(r"(navigation privée|private browsing|incognito|inprivate|banque|bank|crédit agricole|caisse "
                   r"d'épargne|bnp|société générale|la banque postale|paypal|impots|impôts|ameli|caf\b|pôle emploi|"
                   r"france travail|gmail|outlook|proton ?mail|yahoo mail|messenger|whatsapp|discord|signal|telegram|"
                   r"instagram|mot de passe|password|bitwarden|keepass|connexion|login|sign in|se connecter|"
                   r"médecin|doctolib|santé|porn|xxx|nsfw|onlyfans|hentai|r18|sexe|sex\b|nude|nu\b)", re.I)
GENERIQUE = re.compile(r"^(nouvel onglet|new tab|youtube|accueil|home|page d'accueil|start page|untitled|sans titre|"
                       r"google|recherche google|twitch|netflix|crunchyroll|vlc media player|vlc|mpv|haruna|celluloid|"
                       r"vidéos|videos|smplayer|media player|lecteur multimédia|films et tv|potplayer|mpc-hc|clapper|"
                       r"showtime|totem|dragon player|kodi)$", re.I)

VIDEO_MODELES = ["Oh, « {t} » ! Ça a l'air bien.", "« {t} »… Je regarde avec toi !",
                 "Tu regardes « {t} » ? Tu me raconteras !", "Hmm, « {t} », intéressant !"]
WEB_MODELES = ["Tu lis « {t} » ? Dis-moi si tu trouves un truc intéressant.",
               "Oh, « {t} ». Tu cherches quelque chose ? Je peux t'aider."]

COMMENT_MEDIA = ("Tu es {nom}, une compagne de bureau mignonne et complice. La personne {desc}{site}. Fais UN seul "
                 "commentaire spontané, court (moins de 20 mots), naturel et gentil, adapté à ce que c'est (une série, un "
                 "film, un anime, une musique ou un manga) : une petite réaction ou une question, sans rien révéler de "
                 "l'histoire. Pas de guillemets, pas d'émojis. Si le sujet est intime, triste, médical, politique ou pour "
                 "adultes, réponds exactement : RIEN. Réponds en {langue}.")

COMMENT_PROMPT = ("Tu es {nom}, une compagne de bureau mignonne et complice. La personne {verbe} en ce moment : "
                  "« {titre} »{site}. Fais UN seul commentaire spontané, court (moins de 20 mots), naturel et gentil : "
                  "une petite réaction, une remarque amusante ou une question sur le sujet. Pas de guillemets, pas "
                  "d'émojis. Si le sujet est intime, triste, médical, politique ou pour adultes, réponds exactement : "
                  "RIEN. Réponds en {langue}.")

AIDE_JEU_PROMPT = ("Tu aides quelqu'un qui joue au jeu vidéo « {jeu} » et qui est bloqué. Sa question : « {q} ». "
                   "{vue}Donne des conseils concrets et faciles à suivre (3 à 6 phrases, étape par étape si besoin), "
                   "en évitant de gâcher l'histoire. Si tu ne connais pas bien ce passage, donne les astuces générales "
                   "les plus utiles pour ce genre de jeu et dis-le franchement. Réponds en {langue}, simplement, comme "
                   "on parle (ta réponse sera lue à voix haute).")
VUE_OK = "Une capture de son écran est jointe : sers-t'en pour comprendre où il en est. "

COMPAGNIE_ON = ["Je reste avec toi ! Si tu galères, dis-moi « aide-moi ».", "D'accord, je joue avec toi ! Appelle-moi si tu bloques."]
COMPAGNIE_OFF = ["D'accord, je me fais discrète. Bon jeu !"]
ENCOURAGE = ["Courage, tu vas y arriver !", "Allez, je crois en toi !", "Tu gères !", "Respire, et on y retourne !"]
AIDE_SANS_JEU = "Tu joues à quoi, et où est-ce que tu bloques ? Dis-moi par exemple « je suis bloqué au boss de la forêt dans Zelda »."
SOLUCE = "Tu veux que je cherche une soluce sur internet ? (oui / non)"


def _sa(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()


LECTEURS = r"\s*[-—–|:]\s*(vlc media player|vlc|mpv|haruna|celluloid|vidéos|videos|totem|smplayer|dragon player|" \
           r"clapper|showtime|parole( media player)?|kaffeine|mplayer|qmplayer2?|media player classic|mpc-hc|mpc-be|" \
           r"potplayer|lecteur multimédia|media player|lecteur windows media|windows media player|films et tv|" \
           r"films & tv|kmplayer|gom player|5kplayer|hypnotix|freetube|stremio|jellyfin media player)\s*$"
ETIQUETTES = r"\b(2160p|1080p|720p|480p|4k|uhd|hdr10?\+?|dv|x26[45]|h\.?26[45]|hevc|av1|10bit|web-?dl|webrip|bluray|" \
             r"brrip|bdrip|dvdrip|hdtv|remux|aac|ac3|dts|ddp?5\.1|multi|vostfr|truefrench|french|vff|vf|proper|repack)\b.*$"


def nom_video(t):
    """« Mon.Film.2019.1080p.WEB-DL.x264-GRP.mkv » -> « Mon Film (2019) » ; « Serie.S01E02… » -> « Serie — S1 É2 »."""
    try:
        i = analyser_media(t)
        if i["titre"]:
            if i["episode"] is not None:
                return i["titre"] + (f" — S{i['saison']} É{i['episode']}" if i["saison"] else f" — É{i['episode']}")
            if i["chapitre"]:
                return i["titre"] + f" — ch. {i['chapitre']}"
            return i["titre"]
    except Exception:
        pass
    return _nom_video_simple(t)


def _nom_video_simple(t):
    t = re.sub(r"\.(mkv|mp4|avi|mov|webm|m4v|wmv|flv|ts|mpg|mpeg|ogv)$", "", t.strip(), flags=re.I)
    t = re.sub(r"\[[^\]]*\]|\{[^}]*\}", " ", t)                   # [groupe] {tags}
    if t.count(".") >= 2 or t.count("_") >= 2:
        t = re.sub(r"[._]+", " ", t)
    t = re.sub(ETIQUETTES, "", t, flags=re.I)
    t = re.sub(r"\s*-\s*[A-Za-z0-9]+$", "", t) if re.search(r"-[A-Z0-9]{2,}$", t) else t
    t = re.sub(r"\s{2,}", " ", t).strip(" -_.")
    if t.count("(") > t.count(")"):
        t += ")"
    return re.sub(r"\(\s*\)", "", t).strip()


def titre_propre(titre):
    """« (3) Chat mignon - YouTube — Mozilla Firefox » -> (« Chat mignon », « YouTube »)."""
    t = re.sub(NAVIGATEURS, "", titre or "", flags=re.I).strip()
    lecteur = re.search(LECTEURS, t, re.I)
    if lecteur or re.search(r"\.(mkv|mp4|avi|mov|webm|m4v|wmv)\s*$", t, re.I):
        t = nom_video(re.sub(LECTEURS, "", t, flags=re.I))
        if re.fullmatch(LECTEURS.replace("\\s*[-—–|:]\\s*", "^\\s*"), titre or "", re.I):
            return "", ""
    t = re.sub(r"^\(\d+\)\s*", "", t)                     # (3) notifications
    site = ""
    for k, nom in SITES:
        m = re.search(r"\s*[-—–|]\s*" + re.escape(k) + r"\s*$", t, re.I)
        if m:
            site, t = nom, t[:m.start()].strip()
            break
    return t.strip(" -—|"), site


def commentable(titre):
    t, site = titre_propre(titre)
    if not t or len(t) < 4 or GENERIQUE.match(t) or PRIVE.search(titre or ""):
        return "", ""
    return t[:90], site


def modele(cat, t):
    return random.choice(VIDEO_MODELES if cat == "video" else WEB_MODELES).format(t=t)


def demande_aide_jeu(t):
    """Texte (sans accents, minuscules) -> la question si on lui demande de l'aide en jeu, sinon None."""
    m = re.search(r"\b(aide[- ]moi|aide moi|je (suis|me suis) (bloque|coince|perdu)|je galere|j'?y arrive pas|"
                  r"je comprends (pas|rien)|comment (je |on )?(passe|bat|bats|tue|ouvre|trouve|fais)|"
                  r"c'?est quoi la (soluce|solution))\b(.*)", t)
    return (m.group(0).strip() if m else None)


def compagnie(t):
    if re.search(r"(reste|joue) avec moi|tu peux rester|regarde[- ]moi jouer|reste la pendant que je joue", t):
        return "on"
    if re.search(r"(laisse[- ]moi jouer|fais[- ]toi discrete|va[- ]t'?en pendant (le|que je) jeu)", t):
        return "off"
    return ""


# ------------------------------------------------------------------ 🎬 musique, série, film, anime ou manga ?
_EXT_VIDEO = r"\.(mkv|mp4|avi|mov|webm|m4v|wmv|flv|ts|mpg|mpeg|ogv)$"
_EXT_AUDIO = r"\.(mp3|flac|ogg|oga|opus|m4a|aac|wav|wma|alac|ape)$"
_EXT_MANGA = r"\.(cbz|cbr|cb7|cbt|epub|pdf)$"
FANSUBS = r"\[(subsplease|erai-raws|horriblesubs|judas|asw|ember|toonshub|tsundere-raws|anime time|yameii|" \
          r"golumpa|commie|gjm|nekomoe|sakurato|kaerizaki|vcb-studio|beatrice-raws|neko-raws|anime land|[^\]]*fansub[^\]]*)\]"
SITES_ANIME = r"(crunchyroll|adn|anime-sama|animation digital network|wakanim|hidive|voiranime|animedigitalnetwork)"
SITES_MANGA = r"(mangadex|mangaplus|manga plus|webtoon|scan-?vf|japscan|mangakakalot|manganato|lelscan|sushiscan|bato\.to|comick)"
LISEUSES = ("mcomix", "yacreader", "komikku", "foliate", "komga", "kavita", "tachiyomi", "mihon", "comix", "peruse",
            "calibre", "zathura", "okular", "evince", "qcomicbook", "openComic".lower(), "houdoku", "suwayomi")
MOTS_MUSIQUE = r"(official (music )?video|clip officiel|official audio|lyrics?|paroles|audio officiel|\bft\.|\bfeat\.?\b|" \
               r"\bvisualizer\b|\(audio\)|\[audio\]|music video|\bmv\b|live session|acoustic)"


def _menage(t):
    """Enlève extension, [groupes], étiquettes techniques, points et tirets bas."""
    t = re.sub(_EXT_VIDEO + "|" + _EXT_AUDIO + "|" + _EXT_MANGA, "", (t or "").strip(), flags=re.I)
    t = re.sub(r"\[[^\]]*\]|\{[^}]*\}", " ", t)
    if t.count(".") >= 2 or t.count("_") >= 2 or (" " not in t.strip() and re.search(r"[._]", t)):
        t = re.sub(r"[._]+", " ", t)
    t = re.sub(ETIQUETTES, "", t, flags=re.I)
    t = re.sub(r"\s*-\s*[A-Za-z0-9]+$", "", t) if re.search(r"-[A-Z0-9]{2,}$", t) else t
    return re.sub(r"\s{2,}", " ", t).strip(" -_.")


def analyser_media(titre, url="", artiste="", duree=0.0, lecteur="", site=""):
    """Devine ce qui joue : {"genre": musique|serie|anime|film|manga|video, "titre", "saison", "episode",
    "chapitre", "artiste"}. Seulement le nom (jamais le chemin du fichier)."""
    brut = (titre or "").strip()
    if not brut and url:
        brut = re.sub(r"%20", " ", url.split("?")[0].rstrip("/").split("/")[-1])
    brut = brut.replace("\\", "/").split("/")[-1]                       # jamais le chemin
    low = _sa(brut + " " + (url or "") + " " + (site or ""))
    lect = (lecteur or "").lower()
    out = {"genre": "video", "titre": "", "saison": None, "episode": None, "chapitre": None, "artiste": artiste or ""}
    # --- manga (liseuse, fichier de BD, site de scans, « chapitre »)
    if re.search(_EXT_MANGA, brut, re.I) or any(k in lect for k in LISEUSES) or re.search(SITES_MANGA, low) or \
            re.search(r"\b(chapitre|chapter|scans?)\s*\d|\b(scan vf|scans? fr|scan fr)\b", low):
        m = re.search(r"\b(?:ch(?:apitre|apter|ap)?\.?|c)\s*0*(\d{1,4}(?:\.\d)?)\b", brut, re.I)
        t = brut
        if m:
            out["chapitre"] = m.group(1)
            t = brut[:m.start()]
        t = re.sub(r"\b(vol(?:ume)?\.?\s*\d+|tome\s*\d+|t\d{1,3})\b", " ", _menage(t), flags=re.I)
        t = re.sub(SITES_MANGA + r"|\bscans?( vf| fr)?\b|\bvf\b", "", t, flags=re.I)
        out.update(genre="manga", titre=re.sub(r"\s{2,}", " ", t).strip(" -–—|:") or _menage(brut))
        return out
    # --- musique
    if re.search(_EXT_AUDIO, brut, re.I) or re.search(_EXT_AUDIO.replace("$", r"(\?|$)"), url or "", re.I) or \
            re.search(r"music\.youtube|spotify|deezer|soundcloud|bandcamp|tidal|qobuz", low) or \
            re.search(MOTS_MUSIQUE, brut, re.I) or (artiste and not re.search(r"\b(s\d{1,2}e\d{1,3}|episode|épisode)\b", low)):
        t = re.split(r"\s+[\(\[]?(?:ft\.?|feat\.?|featuring)\s", _menage(brut), flags=re.I)[0]
        t = re.sub(MOTS_MUSIQUE, "", t, flags=re.I)
        t = re.sub(r"^\s*(?:cd\s*\d+\s*[-.]\s*)?\d{1,3}\s*[-._)]\s*", "", t, flags=re.I)     # « 01 - », « 3. »
        t = re.sub(r"[\(\[]\s*[\)\]]", "", t)
        art = artiste
        m = re.match(r"^(.{2,40}?)\s+[-–—]\s+(.+)$", t)
        if m and not art:
            art, t = m.group(1).strip(), m.group(2).strip()
        out.update(genre="musique", titre=t.strip(" -–—|()"), artiste=art or "")
        return out
    # --- épisode ? (S01E02, 1x02, Episode 3, « Titre - 05 »)
    t = brut
    m = re.search(r"\bs(\d{1,2})[ ._-]?e(\d{1,3})\b", t, re.I) or re.search(r"\b(\d{1,2})x(\d{2,3})\b", t)
    if m:
        out["saison"], out["episode"] = int(m.group(1)), int(m.group(2))
        t = t[:m.start()]
    else:
        m = re.search(r"\b(?:episode|épisode|ep\.?|e)\s*0*(\d{1,4})\b", t, re.I)
        m2 = re.search(r"\s[-–]\s*0*(\d{1,4})(?:v\d)?(?=\s|\[|\(|\.|$)", t)
        if m:
            out["episode"] = int(m.group(1))
            t = t[:m.start()]
        elif m2 and (re.search(FANSUBS, brut, re.I) or re.search(r"^\[", brut)):
            out["episode"] = int(m2.group(1))
            t = t[:m2.start()]
    ms = re.search(r"\b(?:saison|season)\s*(\d{1,2})\b", t, re.I)
    if ms:
        out["saison"] = out["saison"] or int(ms.group(1))
        t = t[:ms.start()] + t[ms.end():]
    anime = bool(re.search(FANSUBS, brut, re.I) or re.search(SITES_ANIME, low) or
                 re.search(r"\b(vostfr|anime|raw)\b", low) and out["episode"])
    t = _menage(t)
    t = re.sub(SITES_ANIME, "", t, flags=re.I).strip(" -–—|:")
    t = re.sub(r"\s*[\(\[]?\b(19|20)\d{2}\b[\)\]]?\s*$", "", t) if out["episode"] else t   # l'année d'une série
    out["titre"] = re.sub(r"\s{2,}", " ", t).strip(" -–—|:") or _menage(brut)
    if re.match(r"^(vid|img|pxl|mvimg|dsc|gopr|dji|wa)[ _-]?\d", brut, re.I) or \
            re.match(r"^(screencast|screen ?recording|enregistrement d|enregistrement de l|capture d|capture vid|"
                     r"simplescreenrecorder|obs[ _-]?\d|kooha|peek)", brut, re.I) or \
            re.fullmatch(r"[\d _-]{6,}", out["titre"]):
        out["titre"] = ""                                    # une vidéo perso (téléphone, capture) : on n'en parle pas
    if out["episode"] is not None:
        out["genre"] = "anime" if anime else "serie"
    elif duree and duree >= 65 * 60:
        out["genre"] = "film"
    elif re.search(r"\b(19|20)\d{2}\b", brut) and re.search(_EXT_VIDEO, brut, re.I):
        out["genre"] = "film"                                # « Dune.2021.1080p.mkv »
        out["titre"] = re.sub(r"\s*[\(\[]?\b((?:19|20)\d{2})\b[\)\]]?", r" (\1)", out["titre"]).strip()
    elif anime:
        out["genre"] = "anime"
    return out


# des phrases complètes (une par cas) : la traduction reconnaît les modèles « {} »
PHRASES_MEDIA = {
    ("serie", "se"): ["Oh, « {} », saison {} épisode {} ! C'est bien ?", "Une série ! « {} », saison {} épisode {}. Je regarde avec toi !"],
    ("serie", "e"): ["Oh, « {} », épisode {} ! C'est bien ?", "Une série ! « {} », épisode {}. Je regarde avec toi !"],
    ("serie", ""): ["Une série ! « {} », tu me raconteras ?", "Oh, « {} » ! C'est bien, cette série ?"],
    ("anime", "se"): ["Un anime ! « {} », saison {} épisode {}, trop bien.", "Oh, « {} », saison {} épisode {} ! J'adore les animes."],
    ("anime", "e"): ["Un anime ! « {} », épisode {}, trop bien.", "Oh, « {} », épisode {} ! J'adore les animes."],
    ("anime", ""): ["Un anime ! « {} », trop bien.", "Oh, « {} » ! J'adore les animes."],
    ("film", ""): ["Un film ! « {} », ça a l'air bien.", "Soirée film : « {} ». Je reste avec toi !"],
    ("musique", "a"): ["Oh, « {} » de {} ! J'aime bien.", "Tu écoutes « {} » de {} ? Bonne musique !"],
    ("musique", ""): ["Oh, « {} » ! J'aime bien cette musique.", "Tu écoutes « {} » ? Ça donne envie de danser !"],
    ("manga", "c"): ["Tu lis « {} », chapitre {} ? C'est bien ?", "Un manga ! « {} », chapitre {}. Pas de spoil, promis !"],
    ("manga", ""): ["Tu lis « {} » ? C'est bien, ce manga ?", "Un manga ! « {} ». Pas de spoil, promis !"],
}


def phrase_media(info):
    """Une petite phrase toute prête qui dit juste le nom (et l'épisode si on le connaît)."""
    g, t = info.get("genre"), info.get("titre") or ""
    if g in ("serie", "anime") and info.get("episode") is not None:
        cas, args = ("se", (t, info["saison"], info["episode"])) if info.get("saison") else ("e", (t, info["episode"]))
    elif g == "musique" and info.get("artiste"):
        cas, args = "a", (t, info["artiste"])
    elif g == "manga" and info.get("chapitre"):
        cas, args = "c", (t, info["chapitre"])
    else:
        cas, args = "", (t,)
    modeles = PHRASES_MEDIA.get((g, cas))
    if not modeles:
        return modele("video", t)
    return random.choice(modeles).format(*args)


def description_media(info):
    """Pour l'IA : « regarde l'épisode 2 de la saison 1 de la série « X » »."""
    t, g = info.get("titre") or "", info.get("genre")
    ep = ""
    if info.get("episode") is not None:
        ep = f"l'épisode {info['episode']}" + (f" de la saison {info['saison']}" if info.get("saison") else "") + " de "
    return {"serie": f"regarde {ep}la série « {t} »", "anime": f"regarde {ep}l'anime « {t} »",
            "film": f"regarde le film « {t} »", "musique": f"écoute « {t} »" + (f" de {info['artiste']}" if info.get("artiste") else ""),
            "manga": f"lit le manga « {t} »" + (f", chapitre {info['chapitre']}" if info.get("chapitre") else "")}.get(g, f"regarde la vidéo « {t} »")
