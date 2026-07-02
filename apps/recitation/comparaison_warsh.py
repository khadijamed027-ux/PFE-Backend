"""
apps/recitation/comparaison_warsh.py
Comparaison intelligente Warsh — alignement souple (style Tarteel)
"""
import re
from rapidfuzz import fuzz


def normaliser_arabe(texte: str) -> str:
    """Normaliser texte arabe : harakat, tatweel, alif, hamza, ya, ha."""
    if not texte:
        return ''

    # Supprimer harakat (diacritiques)
    harakat = (
        '\u064B\u064C\u064D\u064E\u064F'
        '\u0650\u0651\u0652\u0653\u0654'
        '\u0655\u0656\u0657\u0658\u0659'
        '\u065A\u065B\u065C\u065D\u065E\u065F'
        '\u0670'  # alif khanjariya
    )
    texte = re.sub(f'[{harakat}]', '', texte)

    # Supprimer tatweel
    texte = texte.replace('\u0640', '')

    # Normaliser alif (toutes les formes → ا)
    texte = re.sub('[إأآٱ]', 'ا', texte)

    # ✅ Normaliser hamza isolée et sur support
    texte = texte.replace('ؤ', 'و')
    texte = texte.replace('ئ', 'ي')
    texte = texte.replace('ء', '')

    # Normaliser ya
    texte = texte.replace('ى', 'ي')

    # Normaliser ha/ta marbouta
    texte = texte.replace('ة', 'ه')

    # ✅ Supprimer la lettre BOM / caractères invisibles
    texte = texte.replace('\ufeff', '')
    texte = texte.replace('\u200c', '')
    texte = texte.replace('\u200d', '')

    # Supprimer ponctuation
    texte = re.sub(r'[^\w\s]', '', texte)

    # ✅ Normaliser espaces multiples
    texte = re.sub(r'\s+', ' ', texte)

    return texte.strip()


def comparer_mots(mot_ref: str, mot_dit: str) -> dict:
    """Comparer deux mots arabes → couleur + score."""
    ref_n = normaliser_arabe(mot_ref)
    dit_n = normaliser_arabe(mot_dit)

    if not ref_n or not dit_n:
        return {'couleur': 'rouge', 'score': 0}

    score = fuzz.ratio(ref_n, dit_n)

    if score >= 85:
        couleur = 'vert'
    elif score >= 60:
        couleur = 'orange'
    else:
        couleur = 'rouge'

    return {'couleur': couleur, 'score': score}


def comparer_temps_reel(transcription: str, texte_ref: str) -> dict:
    """
    Comparaison avec ALIGNEMENT SOUPLE.
    Au lieu de comparer mot[i] vs mot[i] (rigide), on cherche pour chaque
    mot de référence le meilleur mot correspondant dans une fenêtre glissante
    de la transcription. Ceci évite que l'ajout/suppression d'un mot par
    Whisper décale tout et fasse échouer des mots corrects.
    """
    trans_n = normaliser_arabe(transcription)
    ref_n   = normaliser_arabe(texte_ref)

    mots_ref    = texte_ref.split() if texte_ref else []
    mots_ref_n  = ref_n.split() if ref_n else []
    mots_dit_n  = trans_n.split() if trans_n else []

    if not mots_ref or not mots_dit_n:
        return {
            'type':                 'resultat_temps_reel',
            'score':                0,
            'nb_corrects':          0,
            'nb_erreurs':           0,
            'nb_orange':            0,
            'niveau':               '',
            'mots_analyses':        [],
            'feedback_immediat':    {'type': 'attente', 'message': '🎤 استمر...'},
            'ayah_complete':        False,
            'transcription_totale': transcription,
        }

    mots_analyses = []
    nb_corrects   = 0
    nb_erreurs    = 0
    nb_orange     = 0

    # ✅ ALIGNEMENT SOUPLE — pour chaque mot de référence, on cherche le
    # meilleur match dans une fenêtre de la transcription autour de sa position.
    idx_dit = 0  # position courante dans la transcription
    nb_dits_total = len(mots_dit_n)

    for i in range(len(mots_ref_n)):
        ref_n_mot = mots_ref_n[i]
        ref_mot   = mots_ref[i] if i < len(mots_ref) else ref_n_mot

        # Le mot de réf n'a pas encore été atteint par la transcription
        if idx_dit >= nb_dits_total:
            # mot pas encore prononcé
            mots_analyses.append({
                'index':       i,
                'mot_correct': ref_mot,
                'mot_dit':     '',
                'couleur':     'gris',
                'score_mot':   0,
                'emoji':       '⏳',
            })
            continue

        # ✅ Fenêtre de recherche : on regarde le mot courant + les 2 suivants
        meilleur_score = 0
        meilleur_offset = 0
        fenetre = min(3, nb_dits_total - idx_dit)
        for offset in range(fenetre):
            cand = mots_dit_n[idx_dit + offset]
            # combiné mais ratio simple dominant (plus strict)
            s_ratio   = fuzz.ratio(ref_n_mot, cand)
            s_partial = fuzz.partial_ratio(ref_n_mot, cand)
            s_sort    = fuzz.token_sort_ratio(ref_n_mot, cand)
            # ratio simple a le poids principal, les autres aident un peu
            s = max(s_ratio, (s_partial + s_sort) / 2)
            # ✅ bonus préfixe seulement si mots assez longs (évite faux positifs)
            if len(ref_n_mot) >= 4 and len(cand) >= 4:
                if ref_n_mot.startswith(cand[:3]) or cand.startswith(ref_n_mot[:3]):
                    s = max(s, s + 5)  # petit bonus seulement
            if s > meilleur_score:
                meilleur_score = s
                meilleur_offset = offset

        score_mot = min(meilleur_score, 100)
        dit_mot   = mots_dit_n[idx_dit + meilleur_offset]

        # ✅ Classification équilibrée
        is_dernier = (idx_dit + meilleur_offset) == nb_dits_total - 1

        if score_mot >= 80:
            couleur = 'vert'
            emoji   = '✅'
            nb_corrects += 1
            idx_dit += meilleur_offset + 1
        elif score_mot >= 60:
            couleur = 'orange'
            emoji   = '⚠️'
            nb_orange += 1
            idx_dit += meilleur_offset + 1
        else:
            if is_dernier and score_mot >= 30:
                couleur = 'bleu'
                emoji   = '🔵'
            else:
                couleur = 'rouge'
                emoji   = '❌'
                nb_erreurs += 1
                idx_dit += 1

        mots_analyses.append({
            'index':       i,
            'mot_correct': ref_mot,
            'mot_dit':     dit_mot,
            'couleur':     couleur,
            'score_mot':   score_mot,
            'emoji':       emoji,
        })

    # ✅ Score = (verts pleins + orange à moitié) / total
    total = len(mots_ref_n)
    score = round(
        (nb_corrects + nb_orange * 0.5) / total * 100, 1
    ) if total > 0 else 0
    score = min(score, 100.0)

    # Niveau
    if score >= 95:   niveau = 'ممتاز 🌟'
    elif score >= 85: niveau = 'جيد جداً 👍'
    elif score >= 70: niveau = 'جيد'
    elif score >= 50: niveau = 'متوسط'
    else:             niveau = 'يحتاج تحسين'

    # Feedback — montrer la première vraie erreur (rouge, pas bleu)
    mot_err = next(
        (m for m in mots_analyses if m['couleur'] == 'rouge'), None
    )
    if mot_err:
        feedback = {
            'type':       'erreur',
            'message':    f'❌ الكلمة الصحيحة: {mot_err["mot_correct"]}',
            'suggestion': mot_err['mot_correct'],
        }
    elif score >= 85:
        feedback = {'type': 'success', 'message': 'أحسنت 👍 استمر'}
    else:
        feedback = {'type': 'attention', 'message': '⚠️ تمهل في النطق'}

    # ✅ Ayah complète — conditions tolérantes :
    # - au moins 75% des mots de référence prononcés
    # - ET score global >= 55%
    nb_mots_prononces = sum(
        1 for m in mots_analyses if m['couleur'] in ('vert', 'orange', 'rouge')
    )
    ratio_prononce = nb_mots_prononces / total if total > 0 else 0

    ayah_complete = (
        ratio_prononce >= 0.70 and score >= 45
    )

    return {
        'type':                 'resultat_temps_reel',
        'score':                score,
        'nb_corrects':          nb_corrects,
        'nb_erreurs':           nb_erreurs,
        'nb_orange':            nb_orange,
        'niveau':               niveau,
        'mots_analyses':        mots_analyses,
        'feedback_immediat':    feedback,
        'ayah_complete':        ayah_complete,
        'progression':          f'{nb_mots_prononces}/{total}',
        'transcription_totale': transcription,
    }