"""
apps/recitation/comparaison_warsh.py
Comparaison intelligente Warsh — style Tarteel
"""
import re
from rapidfuzz import fuzz


def normaliser_arabe(texte: str) -> str:
    """
    Normaliser texte arabe :
    - Supprimer harakat (diacritiques)
    - Supprimer tatweel
    - Normaliser alif
    - Supprimer ponctuation
    """
    if not texte:
        return ''

    # Supprimer harakat
    harakat = (
        '\u064B\u064C\u064D\u064E\u064F'
        '\u0650\u0651\u0652\u0653\u0654'
        '\u0655\u0656\u0657\u0658\u0659'
        '\u065A\u065B\u065C\u065D\u065E\u065F'
    )
    texte = re.sub(f'[{harakat}]', '', texte)

    # Supprimer tatweel
    texte = texte.replace('\u0640', '')

    # Normaliser alif
    texte = re.sub('[إأآٱ]', 'ا', texte)

    # Normaliser ya
    texte = texte.replace('ى', 'ي')

    # Normaliser ha
    texte = texte.replace('ة', 'ه')

    # Supprimer ponctuation
    texte = re.sub(r'[^\w\s]', '', texte)

    return texte.strip()


def comparer_mots(mot_ref: str, mot_dit: str) -> dict:
    """
    Comparer deux mots arabes.
    Retourne couleur + score.
    """
    ref_n = normaliser_arabe(mot_ref)
    dit_n = normaliser_arabe(mot_dit)

    if not ref_n or not dit_n:
        return {'couleur': 'rouge', 'score': 0}

    # Score similarité
    score = fuzz.ratio(ref_n, dit_n)

    if score >= 90:
        couleur = 'vert'    # ✅ Correct
    elif score >= 70:
        couleur = 'orange'  # ⚠️ Acceptable
    else:
        couleur = 'rouge'   # ❌ Erreur

    return {
        'couleur': couleur,
        'score':   score,
    }


def comparer_temps_reel(transcription: str, texte_ref: str) -> dict:
    trans_n = normaliser_arabe(transcription)
    ref_n   = normaliser_arabe(texte_ref)

    mots_ref   = texte_ref.split() if texte_ref else []
    mots_dit   = transcription.split() if transcription else []
    mots_ref_n = ref_n.split() if ref_n else []
    mots_dit_n = trans_n.split() if trans_n else []

    if not mots_ref or not mots_dit:
        return {
            'type':                 'resultat_temps_reel',
            'score':                0,
            'nb_corrects':          0,
            'nb_erreurs':           0,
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

    # ✅ Aligner mot par mot
    n = min(len(mots_ref), len(mots_dit_n))

    for i in range(n):
        ref   = mots_ref[i]   if i < len(mots_ref)   else ''
        ref_n = mots_ref_n[i] if i < len(mots_ref_n) else ''
        dit   = mots_dit[i]   if i < len(mots_dit)   else ''
        dit_n = mots_dit_n[i] if i < len(mots_dit_n) else ''

        score_mot = fuzz.ratio(ref_n, dit_n)

        # ✅ mot actuel en lecture
        if i == len(mots_dit_n) - 1 and score_mot >= 40:

            couleur = 'bleu'
            emoji   = '🔵'

        # ✅ correct
        elif score_mot >= 85:

            couleur = 'vert'
            emoji   = '✅'
            nb_corrects += 1

        # ✅ acceptable
        elif score_mot >= 65:

            couleur = 'orange'
            emoji   = '⚠️'
            nb_orange += 1
            nb_corrects += 1

        # ✅ erreur
        else:

            couleur = 'rouge'
            emoji   = '❌'
            nb_erreurs += 1

        mots_analyses.append({
            'index':       i,
            'mot_correct': ref,
            'mot_dit':     dit,
            'couleur':     couleur,
            'score_mot':   score_mot,
            'emoji':       emoji,
        })

    # Mots restants (pas encore dits)
    for i in range(n, len(mots_ref)):
        mots_analyses.append({
            'mot_correct': mots_ref[i],
            'mot_dit':     '',
            'couleur':     'gris',
            'score_mot':   0,
            'emoji':       '⏳',
        })

    # ✅ Score basé sur mots dits vs référence
    total     = len(mots_ref)
    nb_dits   = min(len(mots_dit), total)
    score = round(
        (nb_corrects + nb_orange * 0.5) / total * 100, 1
    ) if total > 0 else 0

    # Niveau
    if score >= 95:   niveau = 'ممتاز 🌟'
    elif score >= 85: niveau = 'جيد جداً 👍'
    elif score >= 70: niveau = 'جيد'
    elif score >= 50: niveau = 'متوسط'
    else:             niveau = 'يحتاج تحسين'

    # Feedback
    mot_err = next(
        (m for m in mots_analyses if m['couleur'] == 'rouge'), None
    )
    if mot_err:
        feedback = {
            'type':       'erreur',
            'message':    f'❌ الكلمة الصحيحة: {mot_err["mot_correct"]}',
            'suggestion': mot_err['mot_correct'],
        }
    elif score >= 90:
        feedback = {'type': 'success', 'message': 'أحسنت 👍 استمر'}
    else:
        feedback = {'type': 'attention', 'message': '⚠️ تمهل في النطق'}

    # ✅ Ayah complète = tous les mots dits avec score acceptable
    ayah_complete = (
        len(mots_dit) >= len(mots_ref) and score >= 60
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
        'progression':          f'{len(mots_dit)}/{len(mots_ref)}',
        'transcription_totale': transcription,
    }