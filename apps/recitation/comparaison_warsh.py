"""
مقارنة ذكية مع مصحف ورش — Style Tarteel
"""
import re
from typing import Dict


def supprimer_tashkil(texte: str) -> str:
    """إزالة التشكيل الكامل"""
    if not texte:
        return ''
    harakat = (
        '\u064B\u064C\u064D\u064E\u064F'
        '\u0650\u0651\u0652\u0653\u0654'
        '\u0655\u0670\u06D6\u06D7\u06D8'
        '\u06D9\u06DA\u06DB\u06DC\u06DD'
        '\u06DE\u06DF\u06E0\u06E1\u06E2'
        '\u06E3\u06E4\u06E5\u06E6\u06E7'
        '\u06E8\u06E9\u06EA\u06EB\u06EC\u06ED'
    )
    return ''.join(c for c in texte if c not in harakat)


def normaliser_warsh(mot: str) -> str:
    """تطبيع الكلمة لمقارنة ذكية"""
    if not mot:
        return ''
    mot = supprimer_tashkil(mot)
    mot = mot.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')
    mot = mot.replace('ء', '').replace('ئ', 'ي').replace('ؤ', 'و')
    mot = mot.replace('ة', 'ه').replace('ى', 'ي')
    mot = re.sub(r'(.)\1+', r'\1', mot)
    mot = re.sub(r'[^\u0600-\u06FF]', '', mot)
    return mot.strip()


def distance_levenshtein(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return distance_levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)
    row_prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        row_curr = [i + 1]
        for j, c2 in enumerate(s2):
            row_curr.append(min(
                row_prev[j + 1] + 1,
                row_curr[j] + 1,
                row_prev[j] + (c1 != c2)
            ))
        row_prev = row_curr
    return row_prev[-1]


def similarite_mot(mot1: str, mot2: str) -> float:
    n1 = normaliser_warsh(mot1)
    n2 = normaliser_warsh(mot2)
    if not n1 or not n2:
        return 0.0
    if n1 == n2:
        return 1.0
    dist  = distance_levenshtein(n1, n2)
    max_l = max(len(n1), len(n2))
    return round(1.0 - (dist / max_l), 3)


SEUIL_CORRECT    = 0.85
SEUIL_ACCEPTABLE = 0.65


def comparer_temps_reel(
    transcription: str,
    texte_reference: str,
) -> Dict:
    """
    🎤 مقارنة فورية كلمة بكلمة — Style Tarteel
    """
    mots_dits = transcription.strip().split() if transcription else []
    mots_ref  = texte_reference.strip().split() if texte_reference else []

    if not mots_dits:
        return {
            'type':          'en_attente',
            'message':       'في انتظار الكلام... 🎤',
            'mots_analyses': [],
            'score':         0,
            'nb_corrects':   0,
            'nb_acceptables': 0,
            'nb_erreurs':    0,
            'avancement':    0,
            'ayah_complete': False,
        }

    resultats   = []
    corrects    = 0
    acceptables = 0
    erreurs     = []

    for i, mot_dit in enumerate(mots_dits):
        if i >= len(mots_ref):
            break
        mot_ref = mots_ref[i]
        sim     = similarite_mot(mot_dit, mot_ref)

        if sim >= SEUIL_CORRECT:
            statut  = 'صحيح'
            couleur = 'vert'
            emoji   = '✅'
            corrects += 1
        elif sim >= SEUIL_ACCEPTABLE:
            statut  = 'مقبول'
            couleur = 'orange'
            emoji   = '🟡'
            acceptables += 1
        else:
            statut  = 'خطأ'
            couleur = 'rouge'
            emoji   = '❌'
            erreurs.append({
                'position':    i + 1,
                'mot_dit':     mot_dit,
                'mot_correct': mot_ref,
                'suggestion':  f'قل: {mot_ref}',
            })

        resultats.append({
            'position':    i + 1,
            'mot_dit':     mot_dit,
            'mot_correct': mot_ref,
            'similarite':  sim,
            'statut':      statut,
            'couleur':     couleur,
            'emoji':       emoji,
            'correct':     sim >= SEUIL_CORRECT,
            'acceptable':  sim >= SEUIL_ACCEPTABLE,
            'suggestion':  f'قل: {mot_ref}' if sim < SEUIL_ACCEPTABLE else None,
        })

    total_dit = len(mots_dits)
    total_ref = len(mots_ref)
    score     = ((corrects + acceptables * 0.7) / total_dit * 100) if total_dit > 0 else 0
    avancement = (total_dit / total_ref * 100) if total_ref > 0 else 0

    ayah_complete = (total_dit >= total_ref and score >= 75)

    if erreurs:
        feedback = {
            'type':       'erreur',
            'position':   erreurs[-1]['position'],
            'mot_dit':    erreurs[-1]['mot_dit'],
            'mot_correct': erreurs[-1]['mot_correct'],
            'suggestion': erreurs[-1]['suggestion'],
        }
    else:
        feedback = {
            'type':    'correct',
            'message': 'أحسنت ! استمر... 👍',
        }

    return {
        'type':             'resultat_temps_reel',
        'score':            round(score, 1),
        'avancement':       round(avancement, 1),
        'ayah_complete':    ayah_complete,
        'mots_analyses':    resultats,
        'nb_corrects':      corrects,
        'nb_acceptables':   acceptables,
        'nb_erreurs':       len(erreurs),
        'mots_erreur':      erreurs,
        'feedback_immediat': feedback,
        'niveau': (
            'ممتاز 🌟'       if score >= 90 else
            'جيد جداً ✅'    if score >= 75 else
            'جيد 👍'         if score >= 60 else
            'يحتاج تحسين ⚠️' if score >= 40 else
            'أعد المحاولة 🔄'
        ),
    }