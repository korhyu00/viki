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
                       r"google|recherche google|twitch|netflix|crunchyroll)$", re.I)

VIDEO_MODELES = ["Oh, « {t} » ! Ça a l'air bien.", "« {t} »… Je regarde avec toi !",
                 "Tu regardes « {t} » ? Tu me raconteras !", "Hmm, « {t} », intéressant !"]
WEB_MODELES = ["Tu lis « {t} » ? Dis-moi si tu trouves un truc intéressant.",
               "Oh, « {t} ». Tu cherches quelque chose ? Je peux t'aider."]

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


def titre_propre(titre):
    """« (3) Chat mignon - YouTube — Mozilla Firefox » -> (« Chat mignon », « YouTube »)."""
    t = re.sub(NAVIGATEURS, "", titre or "", flags=re.I).strip()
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
