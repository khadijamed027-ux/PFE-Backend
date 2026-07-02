"""
WebSocket Récitation — Mahdara v2.0
"""

import json
import base64
import asyncio
import tempfile
import os
import io
import wave
import time
from channels.generic.websocket import AsyncWebsocketConsumer
from .warsh_data import get_ayat_warsh, get_nom_ar, SOURATES_WARSH
from .comparaison_warsh import comparer_temps_reel
from .vad import VADBuffer
from channels.db import database_sync_to_async
from apps.notifications.models import TypeNotif


MAPPING_SOURATES = {
    'Al-Fatiha':        'Al-Faatiha',
    'Al-Imran':         'Aal-i-Imraan',
    'Al-Nisa':          'An-Nisaa',
    'Al-Maida':         'Al-Maaida',
    "Al-Anam":          "Al-An'aam",
    "Al-Araf":          "Al-A'raaf",
    'Al-Anfal':         'Al-Anfaal',
    'Al-Tawba':         'At-Tawba',
    "Al-Rad":           "Ar-Ra'd",
    'Al-Nahl':          'An-Nahl',
    'Al-Isra':          'Al-Israa',
    'Taha':             'Taa-Haa',
    'Al-Anbiya':        'Al-Anbiyaa',
    'Al-Muminun':       'Al-Muminoon',
    'Al-Nur':           'An-Noor',
    'Al-Furqan':        'Al-Furqaan',
    "Al-Shuara":        "Ash-Shu'araa",
    'Al-Naml':          'An-Naml',
    'Al-Ankabut':       'Al-Ankaboot',
    'Al-Rum':           'Ar-Room',
    'Al-Sajda':         'As-Sajda',
    'Al-Ahzab':         'Al-Ahzaab',
    'Fatir':            'Faatir',
    'Ya-Sin':           'Yaseen',
    'Al-Saffat':        'As-Saaffaat',
    'Sad':              'Saad',
    'Al-Zumar':         'Az-Zumar',
    'Al-Shura':         'Ash-Shura',
    'Al-Zukhruf':       'Az-Zukhruf',
    'Al-Dukhan':        'Ad-Dukhaan',
    'Al-Jathiya':       'Al-Jaathiya',
    'Al-Hujurat':       'Al-Hujuraat',
    'Qaf':              'Qaaf',
    'Al-Dhariyat':      'Adh-Dhaariyat',
    'Al-Tur':           'At-Tur',
    'Al-Najm':          'An-Najm',
    'Al-Rahman':        'Ar-Rahmaan',
    'Al-Waqia':         'Al-Waaqia',
    'Al-Mujadila':      'Al-Mujaadila',
    'Al-Mumtahina':     'Al-Mumtahana',
    'Al-Saff':          'As-Saff',
    "Al-Jumuah":        "Al-Jumu'a",
    'Al-Munafiqun':     'Al-Munaafiqoon',
    'Al-Taghabun':      'At-Taghaabun',
    'Al-Talaq':         'At-Talaaq',
    'Al-Tahrim':        'At-Tahrim',
    'Al-Haqqa':         'Al-Haaqqa',
    "Al-Maarij":        "Al-Ma'aarij",
    'Nuh':              'Nooh',
    'Al-Qiyama':        'Al-Qiyaama',
    'Al-Insan':         'Al-Insaan',
    'Al-Mursalat':      'Al-Mursalaat',
    'Al-Naba':          'An-Naba',
    "Al-Naziat":        "An-Naazi'aat",
    'Al-Takwir':        'At-Takwir',
    'Al-Infitar':       'Al-Infitaar',
    'Al-Inshiqaq':      'Al-Inshiqaaq',
    'Al-Buruj':         'Al-Burooj',
    'Al-Tariq':         'At-Taariq',
    "Al-Ala":           "Al-A'laa",
    'Al-Ghashiya':      'Al-Ghaashiya',
    'Al-Shams':         'Ash-Shams',
    'Al-Layl':          'Al-Lail',
    'Al-Duha':          'Ad-Dhuhaa',
    'Al-Inshirah':      'Ash-Sharh',
    'Al-Tin':           'At-Tin',
    'Al-Zalzala':       'Az-Zalzala',
    'Al-Adiyat':        'Al-Aadiyaat',
    "Al-Qaria":         "Al-Qaari'a",
    'Al-Takathur':      'At-Takaathur',
    'Quraysh':          'Quraish',
    "Al-Maoun":         "Al-Maa'un",
    'Al-Kafiroun':      'Al-Kaafiroon',
    'Al-Nasr':          'An-Nasr',
    'Al-Ikhlas':        'Al-Ikhlaas',
    'Al-Nas':           'An-Naas',
}


def normaliser_nom(nom: str) -> str:
    if nom in MAPPING_SOURATES:
        return MAPPING_SOURATES[nom]
    if nom in SOURATES_WARSH:
        return nom
    for k in SOURATES_WARSH:
        if k.lower() == nom.lower():
            return k
    return nom


# ═══════════════════════════════════════
# Whisper Singleton
# ═══════════════════════════════════════

class _WhisperSingleton:
    _model = None
    _type  = None
    _lock  = asyncio.Lock()

    @classmethod
    async def get(cls):
        async with cls._lock:
            if cls._model is None:
                loop = asyncio.get_event_loop()
                cls._type, cls._model = await loop.run_in_executor(
                    None, cls._load
                )
            return cls._type, cls._model

    @staticmethod
    def _load():
        try:
            from faster_whisper import WhisperModel
            print("[Whisper] Chargement faster-whisper...")
            m = WhisperModel("tiny", device="cpu", compute_type="int8_float32")
            print("[Whisper] OK faster-whisper")
            return "faster", m
        except Exception as e:
            print(f"[Whisper] faster-whisper echoue: {e}")

        try:
            import whisper
            print("[Whisper] Chargement whisper standard...")
            m = whisper.load_model("small")
            print("[Whisper] OK whisper standard")
            return "standard", m
        except Exception as e:
            print(f"[Whisper] whisper echoue: {e}")

        return None, None


# ═══════════════════════════════════════
# RECITATION CONSUMER
# ═══════════════════════════════════════

class RecitationConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user       = self.scope.get("user")
        self.session_id = self.scope["url_route"]["kwargs"].get("session_id")

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        # ✅ استئناف آخر موضع محفوظ (التوقّف/العودة)
        position = await self._charger_position()
        self.sourate        = position['sourate']
        self.ayah_num       = position['ayah']
        self.ayah_debut     = self.ayah_num   # ✅ أول آية في هذه الجلسة
        self.trans_total    = ""
        self.audio_buf      = b""
        self._whisper_model = None
        self._whisper_type  = None

        self.vad = VADBuffer(
            seuil_silence  = 0.015,
            silence_max_ms = 800,
            min_audio_ms   = 200,
        )

        self.stats = {
            "scores":   [],
            "corrects": 0,
            "errors":   0,
            "start":    time.time(),
        }
        self.last_send = 0
        self.mots_errones = []   # ✅ تتبّع الكلمات الخاطئة

        self.whisper_task = asyncio.create_task(self._load_whisper())

        await self.accept()
        await self._send_current_ayah()
        # ✅ إشعار المعلم أن الطالب بدأ التسميع
        await self._notifier_debut_recitation()

    @database_sync_to_async
    def _charger_position(self) -> dict:
        """✅ تحميل آخر سورة وآية للطالب (للاستئناف)."""
        try:
            from apps.memorisation.models import PlanMemorisation
            plan = PlanMemorisation.objects.filter(eleve=self.user).first()
            if plan and plan.sourate_actuelle and plan.sourate_actuelle in SOURATES_WARSH:
                return {
                    'sourate': plan.sourate_actuelle,
                    'ayah':    plan.ayah_actuelle or 1,
                }
        except Exception as e:
            print(f"[Position] {e}")
        return {'sourate': 'Al-Faatiha', 'ayah': 1}

    @database_sync_to_async
    def _notifier_debut_recitation(self):
        try:
            from apps.mahdara.models import MahdaraEleve
            from apps.notifications.models import Notification

            me = MahdaraEleve.objects.filter(
                eleve=self.user
            ).select_related('enseignant').first()

            if me and me.enseignant:
                Notification.objects.create(
                    destinataire=me.enseignant,
                    titre=f"🎤 بدأ {self.user.nom_complet} التسميع",
                    message=(
                        f"الطالب {self.user.nom_complet} "
                        f"بدأ جلسة تسميع جديدة الآن."
                    ),
                    type_notif=TypeNotif.PROGRESSION,
                )
        except Exception as e:
            print(f"[Debut Recitation] {e}")

    @database_sync_to_async
    def _notifier_arret_recitation(self):
        """✅ إشعار المعلم بالمدى المُسمَّع عند التوقّف."""
        try:
            ayah_debut = getattr(self, 'ayah_debut', 1)
            # لا نُشعر إن لم يُسمّع شيئاً (نفس آية البداية)
            if self.ayah_num <= ayah_debut:
                return

            from apps.mahdara.models import MahdaraEleve
            from apps.notifications.models import Notification

            me = MahdaraEleve.objects.filter(
                eleve=self.user
            ).select_related('enseignant').first()

            if me and me.enseignant:
                Notification.objects.create(
                    destinataire=me.enseignant,
                    titre=f"⏸ توقّف {self.user.nom_complet} عن التسميع",
                    message=(
                        f"الطالب {self.user.nom_complet} سمّع سورة "
                        f"{get_nom_ar(self.sourate)} من الآية {ayah_debut} "
                        f"إلى الآية {self.ayah_num - 1}، ثم توقّف."
                    ),
                    type_notif=TypeNotif.PROGRESSION,
                )
        except Exception as e:
            print(f"[Arret Recitation] {e}")

    async def _load_whisper(self):
        self._whisper_type, self._whisper_model = await _WhisperSingleton.get()

    async def disconnect(self, close_code):
        self.audio_buf   = b""
        self.trans_total = ""
        # ✅ حفظ الموضع + إشعار المعلم بالمدى المُسمَّع
        await self._save_progress()
        await self._notifier_arret_recitation()
        if hasattr(self, "whisper_task"):
            self.whisper_task.cancel()

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            data = json.loads(text_data)
            cmd  = data.get("type", "")

            if cmd == "ping":
                now = time.time()
                if now - self.last_send < 0.3:
                    return
                self.last_send = now
                await self.send_json({"type": "pong"})

            elif cmd == "audio_chunk":
                audio = base64.b64decode(data.get("audio", ""))
                audio_ready, _ = self.vad.ajouter(audio)
                if audio_ready:
                    await self._pipeline(audio_ready)

            elif cmd == "fin_chunk":
                reste = self.vad.forcer_traitement()
                if reste:
                    await self._pipeline(reste)

            elif cmd == "set_sourate":
                await self._set_sourate(data.get("sourate", "Al-Faatiha"))

            elif cmd == "set_ayah":
                await self._set_ayah(int(data.get("numero", 1)))

        except Exception as e:
            print(f"[Receive] Erreur: {e}")
            await self.send_json({"type": "error", "error": str(e)})

    async def _pipeline(self, audio_bytes: bytes):
        if not audio_bytes or len(audio_bytes) < 100:
            return

        text = await self._transcribe(audio_bytes)
        text = self._clean(text)

        if not text.strip():
            await self.send_json({
                "type":    "en_attente",
                "message": "تحدث بوضوح..."
            })
            return

        nouveau = (self.trans_total + " " + text).strip()
        nouveau = self._deduplicate_words(nouveau)
        self.trans_total = nouveau

        ayat = get_ayat_warsh(self.sourate)
        idx  = min(self.ayah_num - 1, len(ayat) - 1)
        ref  = ayat[idx] if ayat else ""

        result = comparer_temps_reel(self.trans_total, ref)

        mots_trans = self.trans_total.split()
        mots_ref   = ref.split()
        if (len(mots_trans) > len(mots_ref) and
                result.get("score", 0) < 15):
            self.trans_total = " ".join(mots_trans[-3:])

        self.stats["scores"] = (
            self.stats["scores"][-50:] + [result["score"]]
        )
        self.stats["corrects"] += result["nb_corrects"]
        self.stats["errors"]   += result["nb_erreurs"]

        await self.send_json({
            "type":      "resultat_temps_reel",
            **result,
            "timestamp": time.time(),
            "sourate":   self.sourate,
            "ayah_num":  self.ayah_num,
            "reference": ref,
            "chunk":     text,
            "total":     self.trans_total[-300:],
        })

        if result.get("ayah_complete"):
            await self._next_ayah()

        self.audio_buf = b""

    async def _next_ayah(self):
        ayat = get_ayat_warsh(self.sourate)

        ancienne_transcription = self.trans_total

        idx_courant = min(self.ayah_num - 1, len(ayat) - 1)
        ref_courante = ayat[idx_courant] if ayat else ""
        if ref_courante and ancienne_transcription:
            analyse = comparer_temps_reel(ancienne_transcription, ref_courante)
            for mot in analyse.get("mots_analyses", []):
                couleur = mot.get("couleur")
                correct = mot.get("mot_correct", "")
                score_m = mot.get("score_mot", 100)
                est_erreur = (
                    couleur == "rouge" or
                    couleur == "gris" or
                    (couleur == "orange" and score_m < 70)
                )
                if correct and est_erreur:
                    if correct not in self.mots_errones:
                        self.mots_errones.append(correct)

        self.trans_total = ""
        self.audio_buf   = b""
        self.vad.reset()

        if self.ayah_num < len(ayat):
            self.ayah_num += 1
            idx        = self.ayah_num - 1
            ayah_texte = ayat[idx]

            mots_gris = [
                {"mot_correct": mot, "mot_dit": "",
                 "couleur": "gris", "emoji": "⏳"}
                for mot in ayah_texte.split()
            ]

            await self.send_json({
                "type":    "ayah_suivante",
                "message": "🌟 الآية التالية",
                "ayah": {
                    "numero":     self.ayah_num,
                    "texte":      ayah_texte,
                    "total_ayat": len(ayat),
                },
                "mots_analyses": mots_gris,
            })

            await self._save_progress()
            await self._send_current_ayah()

        else:
            scores = self.stats["scores"]
            avg    = round(sum(scores) / len(scores), 1) if scores else 0

            await self._sauvegarder_et_notifier(avg, ancienne_transcription)

            await self.send_json({
                "type":    "sourate_complete",
                "message": f"مبروك! أتممت سورة {get_nom_ar(self.sourate)} 🎉",
                "score":   avg,
            })

    async def _send_current_ayah(self):
        ayat       = get_ayat_warsh(self.sourate)
        idx        = min(self.ayah_num - 1, len(ayat) - 1)
        ayah_texte = ayat[idx] if ayat else ""

        mots_gris = [
            {"mot_correct": m, "mot_dit": "",
             "couleur": "gris", "emoji": "⏳"}
            for m in ayah_texte.split()
        ]

        toutes_ayat = [
            {"numero": i + 1, "texte": ayah, "active": (i == idx)}
            for i, ayah in enumerate(ayat)
        ]

        await self.send_json({
            "type":       "page_complete",
            "page":       1,
            "message":    "ابدأ التلاوة 🎤",
            "sourate":    self.sourate,
            "nom_ar":     get_nom_ar(self.sourate),
            "toutes_ayat": toutes_ayat,
            "ayah": {
                "numero":     self.ayah_num,
                "texte":      ayah_texte,
                "total_ayat": len(ayat),
            },
            "mots_analyses": mots_gris,
        })

    async def _set_sourate(self, nom: str):
        nom = normaliser_nom(nom)
        self.sourate     = nom
        self.ayah_num    = 1
        self.ayah_debut  = 1   # ✅ إعادة ضبط بداية الجلسة عند تغيير السورة
        self.trans_total = ""
        self.audio_buf   = b""
        self.vad.reset()
        await self._send_current_ayah()

    async def _set_ayah(self, numero: int):
        self.ayah_num    = numero
        self.ayah_debut  = numero   # ✅
        self.trans_total = ""
        self.audio_buf   = b""
        self.vad.reset()
        await self._send_current_ayah()

    async def _transcribe(self, audio_bytes: bytes) -> str:
        if self.whisper_task:
            await self.whisper_task

        def run():
            if not self._whisper_model:
                return ""
            wav = self._to_wav(audio_bytes)
            with tempfile.NamedTemporaryFile(
                    delete=False, suffix=".wav") as f:
                f.write(wav)
                path = f.name
            try:
                if self._whisper_type == "faster":
                    segs, _ = self._whisper_model.transcribe(
                        path, language="ar",
                        initial_prompt="بسم الله الرحمن الرحيم",
                        beam_size=1, best_of=1,
                        temperature=0, vad_filter=True,
                    )
                    return " ".join(s.text for s in segs).strip()
                res = self._whisper_model.transcribe(
                    path, language="ar",
                    initial_prompt="بسم الله الرحمن الرحيم",
                )
                return res.get("text", "").strip()
            except Exception as e:
                print(f"[Whisper] Erreur: {e}")
                return ""
            finally:
                if os.path.exists(path):
                    os.remove(path)

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, run)

    def _to_wav(self, audio_bytes: bytes) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(audio_bytes)
        return buf.getvalue()

    def _clean(self, text: str) -> str:
        import re
        text = text.strip()
        text = re.sub(r'[^\u0600-\u06FF\s]', '', text)
        text = re.sub(r'أعوذ\s+بالله.*', '', text)
        text = re.sub(r'اعوذ\s+بالله.*', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _deduplicate_words(self, text: str) -> str:
        mots     = text.split()
        resultat = []
        for mot in mots:
            if len(resultat) >= 3 and mot == resultat[-1]:
                continue
            resultat.append(mot)
        return " ".join(resultat)

    async def send_json(self, data: dict):
        await self.send(text_data=json.dumps(data, ensure_ascii=False))

    @database_sync_to_async
    def _save_progress(self):
        """✅ حفظ السورة والآية الحاليتين + تحديث SM-2."""
        try:
            from apps.memorisation.models import PlanMemorisation
            PlanMemorisation.objects.update_or_create(
                eleve=self.user,
                defaults={
                    "sourate_actuelle": self.sourate,
                    "ayah_actuelle":    self.ayah_num,
                }
            )
        except Exception as e:
            print(f"[Save] Erreur: {e}")

    @database_sync_to_async
    def _sauvegarder_et_notifier(self, score_moyen: float, transcription: str):
        try:
            from apps.memorisation.models import Session, PlanMemorisation
            from apps.mahdara.models import MahdaraEleve
            from apps.users.models import LienParentEleve
            from apps.recitation.models import Recitation
            from apps.notifications.models import Notification

            erreurs_txt = (
                "، ".join(self.mots_errones[:15])
                if self.mots_errones else "لا أخطاء — ممتاز"
            )

            session = Session.objects.create(
                eleve=self.user,
                sourate=self.sourate,
                statut="MEMORISE" if score_moyen >= 70 else "REVISION",
                commentaire=f"تسميع تلقائي — درجة: {score_moyen}%",
            )

            Recitation.objects.create(
                eleve=self.user,
                session=session,
                transcription=transcription,
                score_ia=score_moyen,
                mots_corrects=self.stats.get("corrects", 0),
                fluidite=score_moyen,
                statut="VALIDEE" if score_moyen >= 70 else "REVISION",
                commentaire_enseignant=f"الأخطاء: {erreurs_txt}",
            )

            # ✅ SM-2 — حساب موعد المراجعة القادمة (répétition espacée)
            try:
                plan, _ = PlanMemorisation.objects.get_or_create(eleve=self.user)
                plan.calculer_prochain_rappel(score_moyen)
            except Exception as e:
                print(f"[SM-2] {e}")

            message_enseignant = (
                f"📖 أنهى الطالب {self.user.nom_complet} "
                f"تسميع سورة {get_nom_ar(self.sourate)} "
                f"بدرجة {score_moyen}%\n"
                f"❌ الأخطاء: {erreurs_txt}"
            )

            message_parent = (
                f"📖 أنهى الطالب {self.user.nom_complet} "
                f"تسميع سورة {get_nom_ar(self.sourate)} "
                f"بدرجة {score_moyen}%"
            )

            me = MahdaraEleve.objects.filter(
                eleve=self.user
            ).select_related('enseignant').first()
            if me and me.enseignant:
                Notification.objects.create(
                    destinataire=me.enseignant,
                    titre=f"نتيجة تسميع {self.user.nom_complet}",
                    message=message_enseignant,
                    type_notif=TypeNotif.PROGRESSION,
                )

            liens = LienParentEleve.objects.filter(
                eleve=self.user, actif=True
            ).select_related('parent')
            for lien in liens:
                Notification.objects.create(
                    destinataire=lien.parent,
                    titre=f"نتيجة تسميع {self.user.nom_complet}",
                    message=message_parent,
                    type_notif=TypeNotif.PROGRESSION,
                )

            self.mots_errones = []

        except Exception as e:
            print(f"[Recitation] Sauvegarde erreur: {e}")


# ═══════════════════════════════════════
# TASBIH CONSUMER
# ═══════════════════════════════════════

class TasbihConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        self.compte   = 0
        self.objectif = 33

        await self.accept()
        await self.send_json({
            "type":     "connected",
            "compte":   self.compte,
            "objectif": self.objectif,
        })

    async def disconnect(self, close_code):
        pass

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or "{}")
            cmd  = data.get("type", "")

            if cmd == "tap":
                self.compte += 1
                await self.send_json({
                    "type":     "tap",
                    "compte":   self.compte,
                    "objectif": self.objectif,
                    "restant":  max(0, self.objectif - self.compte),
                })

            elif cmd == "reset":
                self.compte = 0
                await self.send_json({"type": "reset_ok", "compte": 0})

            elif cmd == "ping":
                await self.send_json({"type": "pong"})

        except Exception as e:
            print(f"[Tasbih] Erreur: {e}")

    async def send_json(self, data: dict):
        await self.send(text_data=json.dumps(data, ensure_ascii=False))


# ══════════════════════════════════════════════════════
# KhatmaConsumer — ختمة القرآن الكريم
# ══════════════════════════════════════════════════════

class KhatmaConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        khatma_data = await self._charger_khatma()

        self.sourate        = khatma_data['sourate']
        self.ayah_num       = khatma_data['ayah_num']
        self.hizb_actuel    = khatma_data['hizb_actuel']
        self.nb_khatmat     = khatma_data['nb_khatmat']
        self.trans_total    = ""
        self.audio_buf      = b""
        self._whisper_model = None
        self._whisper_type  = None

        self.vad = VADBuffer(
            seuil_silence  = 0.015,
            silence_max_ms = 800,
            min_audio_ms   = 200,
        )

        self.whisper_task = asyncio.create_task(self._load_whisper())
        await self.accept()
        await self._envoyer_etat()

    async def _load_whisper(self):
        self._whisper_type, self._whisper_model = await _WhisperSingleton.get()

    async def disconnect(self, close_code):
        await self._sauvegarder_progression()
        if hasattr(self, "whisper_task"):
            self.whisper_task.cancel()

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            data = json.loads(text_data)
            cmd  = data.get("type", "")

            if cmd == "ping":
                await self.send_json({"type": "pong"})

            elif cmd == "audio_chunk":
                audio = base64.b64decode(data.get("audio", ""))
                audio_ready, _ = self.vad.ajouter(audio)
                if audio_ready:
                    await self._pipeline(audio_ready)

            elif cmd == "fin_chunk":
                reste = self.vad.forcer_traitement()
                if reste:
                    await self._pipeline(reste)

            elif cmd == "set_sourate":
                await self._set_sourate(data.get("sourate", self.sourate))

            elif cmd == "get_etat":
                await self._envoyer_etat()

        except Exception as e:
            print(f"[Khatma] Erreur: {e}")
            await self.send_json({"type": "error", "error": str(e)})

    async def _pipeline(self, audio_bytes: bytes):
        if not audio_bytes or len(audio_bytes) < 100:
            return

        text = await self._transcribe(audio_bytes)
        text = self._clean(text)
        if not text.strip():
            return

        self.trans_total = (self.trans_total + " " + text).strip()

        ayat = get_ayat_warsh(self.sourate)
        idx  = min(self.ayah_num - 1, len(ayat) - 1)
        ref  = ayat[idx] if ayat else ""

        result = comparer_temps_reel(self.trans_total, ref)

        mots_trans = self.trans_total.split()
        mots_ref   = ref.split()
        if (len(mots_trans) > len(mots_ref) and
                result.get("score", 0) < 15):
            self.trans_total = " ".join(mots_trans[-3:])

        await self.send_json({
            "type":        "resultat_temps_reel",
            **result,
            "sourate":     self.sourate,
            "ayah_num":    self.ayah_num,
            "hizb_actuel": self.hizb_actuel,
            "nb_khatmat":  self.nb_khatmat,
            "reference":   ref,
            "total":       self.trans_total[-300:],
        })

        if result.get("ayah_complete"):
            self.trans_total = ""
            self.audio_buf   = b""
            self.vad.reset()
            await self._prochaine_ayah(ayat)

    async def _prochaine_ayah(self, ayat: list):
        self.hizb_actuel = await self._calculer_hizb()

        if self.ayah_num < len(ayat):
            self.ayah_num += 1
            await self._sauvegarder_progression()
            await self._envoyer_etat()
        else:
            await self._prochaine_sourate()

    async def _prochaine_sourate(self):
        sourates    = list(SOURATES_WARSH.keys())
        idx_courant = sourates.index(self.sourate) \
            if self.sourate in sourates else 0

        if idx_courant < len(sourates) - 1:
            self.sourate     = sourates[idx_courant + 1]
            self.ayah_num    = 1
            self.trans_total = ""

            await self._sauvegarder_progression()

            await self.send_json({
                "type":        "sourate_suivante",
                "message":     f"أحسنت ! انتقل إلى سورة {get_nom_ar(self.sourate)} 🌟",
                "sourate":     self.sourate,
                "nom_ar":      get_nom_ar(self.sourate),
                "ayah_num":    1,
                "hizb_actuel": self.hizb_actuel,
                "nb_khatmat":  self.nb_khatmat,
            })
        else:
            self.nb_khatmat  += 1
            self.sourate      = "Al-Faatiha"
            self.ayah_num     = 1
            self.hizb_actuel  = 1
            self.trans_total  = ""

            await self._sauvegarder_khatma_complete()
            await self._notifier_enseignant_parent()

            await self.send_json({
                "type":       "khatma_complete",
                "message":    f"مبروك ! أتممت الختمة رقم {self.nb_khatmat} 🎉🌟",
                "nb_khatmat": self.nb_khatmat,
            })

    async def _envoyer_etat(self):
        ayat       = get_ayat_warsh(self.sourate)
        idx        = min(self.ayah_num - 1, len(ayat) - 1)
        ayah_texte = ayat[idx] if ayat else ""

        mots_gris = [
            {"mot_correct": m, "mot_dit": "", "couleur": "gris"}
            for m in ayah_texte.split()
        ]

        sourates = list(SOURATES_WARSH.keys())
        idx_s    = sourates.index(self.sourate) if self.sourate in sourates else 0

        await self.send_json({
            "type":            "etat_khatma",
            "sourate":         self.sourate,
            "nom_ar":          get_nom_ar(self.sourate),
            "ayah_num":        self.ayah_num,
            "total_ayat":      len(ayat),
            "ayah_texte":      ayah_texte,
            "hizb_actuel":     self.hizb_actuel,
            "nb_khatmat":      self.nb_khatmat,
            "mots_analyses":   mots_gris,
            "progression_pct": round(idx_s / 114 * 100, 1),
        })

    async def _set_sourate(self, nom: str):
        nom = normaliser_nom(nom)
        if nom not in SOURATES_WARSH:
            return
        self.sourate     = nom
        self.ayah_num    = 1
        self.trans_total = ""
        self.audio_buf   = b""
        self.vad.reset()
        await self._sauvegarder_progression()
        await self._envoyer_etat()

    @database_sync_to_async
    def _charger_khatma(self) -> dict:
        try:
            from apps.memorisation.models import KhattmaEleve, PlanMemorisation

            nb_khatmat = KhattmaEleve.objects.filter(
                eleve=self.user, complete=True
            ).count()

            sourate  = "Al-Faatiha"
            ayah_num = 1
            hizb     = 1

            try:
                plan     = PlanMemorisation.objects.get(eleve=self.user)
                hizb     = plan.hizb_actuel
                if plan.sourate_actuelle and plan.sourate_actuelle in SOURATES_WARSH:
                    sourate  = plan.sourate_actuelle
                    ayah_num = plan.ayah_actuelle or 1
            except PlanMemorisation.DoesNotExist:
                pass

            return {
                "sourate":     sourate,
                "ayah_num":    ayah_num,
                "hizb_actuel": hizb,
                "nb_khatmat":  nb_khatmat,
            }
        except Exception as e:
            print(f"[Khatma] Charger erreur: {e}")
            return {
                "sourate":     "Al-Faatiha",
                "ayah_num":    1,
                "hizb_actuel": 1,
                "nb_khatmat":  0,
            }

    @database_sync_to_async
    def _sauvegarder_progression(self):
        try:
            from apps.memorisation.models import PlanMemorisation
            PlanMemorisation.objects.update_or_create(
                eleve=self.user,
                defaults={
                    "hizb_actuel":      self.hizb_actuel,
                    "sourate_actuelle": self.sourate,
                    "ayah_actuelle":    self.ayah_num,
                }
            )
        except Exception as e:
            print(f"[Khatma] Sauvegarde erreur: {e}")

    @database_sync_to_async
    def _sauvegarder_khatma_complete(self):
        try:
            from apps.memorisation.models import KhattmaEleve, Badge, TypeBadge
            from django.utils import timezone

            KhattmaEleve.objects.filter(
                eleve=self.user, complete=False
            ).update(complete=True, date_fin=timezone.now().date())

            KhattmaEleve.objects.create(
                eleve=self.user,
                numero_khattma=self.nb_khatmat,
                complete=False,
            )

            Badge.objects.get_or_create(
                eleve=self.user,
                type_badge=TypeBadge.KHATMA,
                defaults={"description": f"أتم الختمة رقم {self.nb_khatmat}"}
            )
        except Exception as e:
            print(f"[Khatma] Khatma complete erreur: {e}")

    @database_sync_to_async
    def _notifier_enseignant_parent(self):
        try:
            from apps.notifications.models import Notification
            from apps.mahdara.models import MahdaraEleve
            from apps.users.models import LienParentEleve

            message = (
                f"🎉 أتم الطالب {self.user.nom_complet} "
                f"ختمة القرآن الكريم كاملة ! "
                f"(الختمة رقم {self.nb_khatmat})"
            )

            me = MahdaraEleve.objects.filter(
                eleve=self.user
            ).select_related('enseignant').first()
            if me and me.enseignant:
                Notification.objects.create(
                    destinataire=me.enseignant,
                    titre="ختمة مكتملة 🎉",
                    message=message,
                    type_notif=TypeNotif.BADGE,
                )

            liens = LienParentEleve.objects.filter(
                eleve=self.user, actif=True
            ).select_related('parent')
            for lien in liens:
                Notification.objects.create(
                    destinataire=lien.parent,
                    titre="ختمة مكتملة 🎉",
                    message=message,
                    type_notif=TypeNotif.BADGE,
                )

        except Exception as e:
            print(f"[Khatma] Notification erreur: {e}")

    @database_sync_to_async
    def _calculer_hizb(self) -> int:
        sourates = list(SOURATES_WARSH.keys())
        idx = sourates.index(self.sourate) if self.sourate in sourates else 0
        return max(1, round(idx / 114 * 60))

    async def _transcribe(self, audio_bytes: bytes) -> str:
        if self.whisper_task:
            await self.whisper_task

        def run():
            if not self._whisper_model:
                return ""
            wav = self._to_wav(audio_bytes)
            with tempfile.NamedTemporaryFile(
                    delete=False, suffix=".wav") as f:
                f.write(wav)
                path = f.name
            try:
                if self._whisper_type == "faster":
                    segs, _ = self._whisper_model.transcribe(
                        path, language="ar",
                        initial_prompt="بسم الله الرحمن الرحيم",
                        beam_size=1, best_of=1,
                        temperature=0, vad_filter=True)
                    return " ".join(s.text for s in segs).strip()
                res = self._whisper_model.transcribe(
                    path, language="ar",
                    initial_prompt="بسم الله الرحمن الرحيم")
                return res.get("text", "").strip()
            except Exception as e:
                print(f"[Khatma Whisper] {e}")
                return ""
            finally:
                if os.path.exists(path):
                    os.remove(path)

        return await asyncio.get_event_loop().run_in_executor(None, run)

    def _to_wav(self, audio_bytes: bytes) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(audio_bytes)
        return buf.getvalue()

    def _clean(self, text: str) -> str:
        import re
        text = text.strip()
        text = re.sub(r'[^\u0600-\u06FF\s]', '', text)
        text = re.sub(r'أعوذ\s+بالله.*', '', text)
        text = re.sub(r'اعوذ\s+بالله.*', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    async def send_json(self, data: dict):
        await self.send(text_data=json.dumps(data, ensure_ascii=False))


# ══════════════════════════════════════════════════════
# TestEnseignantConsumer
# ══════════════════════════════════════════════════════

import random

class TestEnseignantConsumer(AsyncWebsocketConsumer):

    POOL_THOUMN = [
        {"sourate": "Al-Baqara",    "debut": 1,  "fin": 20},
        {"sourate": "Al-Baqara",    "debut": 21, "fin": 40},
        {"sourate": "Aal-i-Imraan", "debut": 1,  "fin": 18},
        {"sourate": "Maryam",       "debut": 1,  "fin": 15},
        {"sourate": "Yaseen",       "debut": 1,  "fin": 12},
    ]

    async def connect(self):
        self.trans_total    = ""
        self.audio_buf      = b""
        self._whisper_model = None
        self._whisper_type  = None

        self.thoumn_test  = random.choice(self.POOL_THOUMN)
        self.sourate_test = self.thoumn_test["sourate"]
        self.ayat_test    = [
            (self.sourate_test, n)
            for n in range(
                self.thoumn_test["debut"],
                self.thoumn_test["fin"] + 1
            )
        ]
        self.idx_test = 0
        self.scores   = []

        self.vad = VADBuffer(
            seuil_silence  = 0.015,
            silence_max_ms = 800,
            min_audio_ms   = 200,
        )

        self.whisper_task = asyncio.create_task(self._load_whisper())
        await self.accept()
        await self._envoyer_ayah_test()

    async def _load_whisper(self):
        self._whisper_type, self._whisper_model = await _WhisperSingleton.get()

    async def disconnect(self, close_code):
        if hasattr(self, "whisper_task"):
            self.whisper_task.cancel()

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            data = json.loads(text_data)
            cmd  = data.get("type", "")

            if cmd == "ping":
                await self.send_json({"type": "pong"})
            elif cmd == "audio_chunk":
                audio = base64.b64decode(data.get("audio", ""))
                audio_ready, _ = self.vad.ajouter(audio)
                if audio_ready:
                    await self._pipeline(audio_ready)
            elif cmd == "fin_chunk":
                reste = self.vad.forcer_traitement()
                if reste:
                    await self._pipeline(reste)
            elif cmd == "ayah_suivante":
                await self._ayah_suivante(score_force=40)

        except Exception as e:
            print(f"[TestEnseignant] Erreur: {e}")

    async def _pipeline(self, audio_bytes: bytes):
        if not audio_bytes or len(audio_bytes) < 100:
            return

        text = await self._transcribe(audio_bytes)
        text = self._clean(text)
        if not text.strip():
            return

        self.trans_total = (self.trans_total + " " + text).strip()

        sourate, ayah_num = self.ayat_test[self.idx_test]
        ayat = get_ayat_warsh(sourate)
        if not ayat or ayah_num > len(ayat):
            return

        ref    = ayat[ayah_num - 1]
        result = comparer_temps_reel(self.trans_total, ref)

        await self.send_json({
            "type":          "resultat_temps_reel",
            **result,
            "sourate":       sourate,
            "ayah_num":      ayah_num,
            "reference":     ref,
            "total":         self.trans_total[-300:],
            "test_progress": f"{self.idx_test + 1}/{len(self.ayat_test)}",
        })

        if result.get("ayah_complete"):
            await self._ayah_suivante(score_force=result["score"])

    async def _ayah_suivante(self, score_force: float = 0):
        self.scores.append(score_force)
        self.trans_total = ""
        self.audio_buf   = b""
        self.vad.reset()
        self.idx_test   += 1

        if self.idx_test < len(self.ayat_test):
            await self.send_json({
                "type":             "ayah_test_suivante",
                "message":          f"أحسنت ! ({self.idx_test + 1}/{len(self.ayat_test)}) 🌟",
                "score_precedent":  round(score_force, 1),
            })
            await self._envoyer_ayah_test()
        else:
            score_moyen = round(
                sum(self.scores) / len(self.scores), 1
            ) if self.scores else 0

            niveau = (
                "ممتاز 🌟"       if score_moyen >= 90 else
                "جيد جداً 👍"    if score_moyen >= 75 else
                "جيد"            if score_moyen >= 60 else
                "يحتاج تحسين"
            )

            await self.send_json({
                "type":        "test_termine",
                "message":     f"انتهى الاختبار ! النتيجة: {score_moyen}%",
                "score_moyen": score_moyen,
                "niveau":      niveau,
                "scores":      self.scores,
                "admis":       score_moyen >= 50,
            })
            await self._notifier_gerant_test(score_moyen)

    async def _envoyer_ayah_test(self):
        sourate, ayah_num = self.ayat_test[self.idx_test]
        ayat = get_ayat_warsh(sourate)
        if not ayat or ayah_num > len(ayat):
            return

        ayah_texte = ayat[ayah_num - 1]
        mots_gris  = [
            {"mot_correct": m, "mot_dit": "", "couleur": "gris"}
            for m in ayah_texte.split()
        ]

        await self.send_json({
            "type":          "ayah_test",
            "message":       f"اتل هذه الثمن ({self.idx_test + 1}/{len(self.ayat_test)})",
            "sourate":       sourate,
            "nom_ar":        get_nom_ar(sourate),
            "ayah_num":      ayah_num,
            "ayah_texte":    ayah_texte,
            "mots_analyses": mots_gris,
            "test_progress": f"{self.idx_test + 1}/{len(self.ayat_test)}",
        })

    async def _transcribe(self, audio_bytes: bytes) -> str:
        if self.whisper_task:
            await self.whisper_task

        def run():
            if not self._whisper_model:
                return ""
            wav = self._to_wav(audio_bytes)
            with tempfile.NamedTemporaryFile(
                    delete=False, suffix=".wav") as f:
                f.write(wav)
                path = f.name
            try:
                if self._whisper_type == "faster":
                    segs, _ = self._whisper_model.transcribe(
                        path, language="ar",
                        initial_prompt="بسم الله الرحمن الرحيم",
                        beam_size=1, best_of=1,
                        temperature=0, vad_filter=True)
                    return " ".join(s.text for s in segs).strip()
                res = self._whisper_model.transcribe(
                    path, language="ar",
                    initial_prompt="بسم الله الرحمن الرحيم")
                return res.get("text", "").strip()
            except Exception as e:
                print(f"[Test Whisper] {e}")
                return ""
            finally:
                if os.path.exists(path):
                    os.remove(path)

        return await asyncio.get_event_loop().run_in_executor(None, run)

    def _to_wav(self, audio_bytes: bytes) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(audio_bytes)
        return buf.getvalue()

    def _clean(self, text: str) -> str:
        import re
        text = text.strip()
        text = re.sub(r'[^\u0600-\u06FF\s]', '', text)
        text = re.sub(r'أعوذ\s+بالله.*', '', text)
        text = re.sub(r'اعوذ\s+بالله.*', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    @database_sync_to_async
    def _notifier_gerant_test(self, score_moyen: float):
        try:
            from apps.notifications.models import Notification
            from apps.users.models import Utilisateur, RoleChoices

            message = (
                f"📝 تقدم معلم جديد لاختبار التلاوة\n"
                f"درجة الاختبار: {score_moyen}%\n"
                f"الحالة: {'مقبول ✅' if score_moyen >= 50 else 'مرفوض ❌'}"
            )

            gerants = Utilisateur.objects.filter(
                role=RoleChoices.GERANT, actif=True)
            for gerant in gerants:
                Notification.objects.create(
                    destinataire=gerant,
                    titre="طلب تسجيل معلم جديد",
                    message=message,
                    type_notif=TypeNotif.MESSAGE,
                )
        except Exception as e:
            print(f"[Test] Notification erreur: {e}")

    async def send_json(self, data: dict):
        await self.send(text_data=json.dumps(data, ensure_ascii=False))