"""
WebSocket Récitation — Tarteel Production Ready
"""
 
import json
import base64
import asyncio
import tempfile
import os
import io
import wave
import time
from .page_mapping import get_page 
from channels.generic.websocket import AsyncWebsocketConsumer
from .warsh_data import get_ayat_warsh, get_nom_ar, SOURATES_WARSH
from .comparaison_warsh import comparer_temps_reel
from .vad import VADBuffer
from .models import RecitationProgress 
from asgiref.sync import sync_to_async 
from channels.db import database_sync_to_async
MAPPING_SOURATES = {
    'Al-Fatiha':      'Al-Faatiha',
    'Al-Imran':       'Aal-Imran',
    'Al-Nisa':        'An-Nisa',
    'Al-Nur':         'An-Nur',
    'Al-Nahl':        'An-Nahl',
    'Al-Naml':        'An-Naml',
    'Al-Rum':         'Ar-Rum',
    'Al-Rad':         'Ar-Rad',
    'Al-Saffat':      'As-Saffat',
    'Al-Sajda':       'As-Sajda',
    'Al-Shura':       'Ash-Shura',
    'Al-Shuara':      'Ash-Shuara',
    'Al-Shams':       'Ash-Shams',
    'Al-Zumar':       'Az-Zumar',
    'Al-Zukhruf':     'Az-Zukhruf',
    'Al-Zalzala':     'Az-Zalzala',
    'Al-Dhariyat':    'Adh-Dhariyat',
    'Al-Dukhan':      'Ad-Dukhan',
    'Al-Duha':        'Ad-Duha',
    'Al-Tawba':       'At-Tawba',
    'Al-Takwir':      'At-Takwir',
    'Al-Takathur':    'At-Takathur',
    'Al-Talaq':       'At-Talaq',
    'Al-Tahrim':      'At-Tahrim',
    'Al-Taghabun':    'At-Taghabun',
    'Al-Tariq':       'At-Tariq',
    'Al-Tin':         'At-Tin',
    'Al-Rahman':      'Ar-Rahman',
    'Al-Naziat':      'An-Naziat',
    'Al-Inshirah':    'Ash-Sharh',
    'Al-Kafiroun':    'Al-Kafirun',
    'Al-Maoun':       'Al-Maun',
    'Al-Muzzammil':   'Al-Muzzammil',
    'Al-Muddaththir': 'Al-Muddaththir',
    'Al-Mursalat':    'Al-Mursalat',
    'Al-Mutaffifin':  'Al-Mutaffifin',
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
            m = WhisperModel(
                "tiny",
                device="cpu",
                compute_type="int8"
            )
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
        self.user = self.scope.get("user")

        self.session_id = self.scope["url_route"]["kwargs"]["session_id"]
 
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return
 
        self.sourate        = "Al-Faatiha"
        self.ayah_num       = 1
        self.trans_total    = ""
        self.audio_buf      = b""
        self._whisper_model = None
        self._whisper_type  = None
 
        self.vad = VADBuffer(
            seuil_silence  = 0.008,
            silence_max_ms = 500,
            min_audio_ms   = 200,
        )
 
        self.stats = {
            "scores":   [],
            "corrects": 0,
            "errors":   0,
            "start":    time.time(),
        }
 
        self.whisper_task = asyncio.create_task(
            self._load_whisper()
        )
 
        await self.accept()
        await self._send_current_ayah()
 
    async def _load_whisper(self):
        self._whisper_type, self._whisper_model = await _WhisperSingleton.get()
 
    async def disconnect(self, close_code):

        self.audio_buf = b""
        self.trans_total = ""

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
                self.audio_buf += audio
                audio_ready, _ = self.vad.ajouter(audio)
                if audio_ready:
                    await self._pipeline(audio_ready)
 
            elif cmd == "fin_chunk":
                reste = self.vad.forcer_traitement()
                if reste:
                    await self._pipeline(reste)
                elif self.audio_buf:
                    await self._pipeline(self.audio_buf)
                    self.audio_buf = b""
 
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

        # ✅ éviter répétition des mots
        mots = nouveau.split()

        nettoyes = []

        for mot in mots:

            if not nettoyes or nettoyes[-1] != mot:
                nettoyes.append(mot)

        ancien = self.trans_total.split()

        fusion = ancien[:]

        for mot in nettoyes[len(ancien):]:
            fusion.append(mot)

        self.trans_total = " ".join(fusion)
 
        ayat = get_ayat_warsh(self.sourate)
        idx  = min(self.ayah_num - 1, len(ayat) - 1)
        ref  = ayat[idx] if ayat else ""
 
        result = comparer_temps_reel(self.trans_total, ref)
 
        self.stats["scores"] = (
            self.stats["scores"][-50:]
            + [result["score"]]
        )
        self.stats["corrects"] += result["nb_corrects"]
        self.stats["errors"]   += result["nb_erreurs"]
 
        await self.send_json({
            "type": "resultat_temps_reel",
            **result,
            "timestamp": time.time(),
            "sourate":   self.sourate,
            "ayah_num":  self.ayah_num,
            "reference": ref,
            "chunk":     text,
            "total":     self.trans_total,
        })
 
        if result.get("ayah_complete"):
            await self._next_ayah()
            
        self.audio_buf = b""    
 
    async def _next_ayah(self):

        ayat = get_ayat_warsh(self.sourate)

        # reset buffers
        self.trans_total = ""
        self.audio_buf = b""
        self.vad.reset()

        # ✅ Ayah suivante
        if self.ayah_num < len(ayat):

            self.ayah_num += 1

            idx = self.ayah_num - 1
            ayah_texte = ayat[idx]

            mots_gris = [
                {
                    "mot_correct": mot,
                    "mot_dit": "",
                    "couleur": "gris",
                    "emoji": "⏳"
                }
                for mot in ayah_texte.split()
            ]

            # ✅ envoyer événement spécial Flutter
            await self.send_json({

                "type": "ayah_suivante",

                "message": "🌟 الآية التالية",

                "ayah": {
                    "numero": self.ayah_num,
                    "texte": ayah_texte,
                    "total_ayat": len(ayat),
                },

                "mots_analyses": mots_gris,
            })

            await self._save_progress()

            # ✅ recharger page complète
            await self._send_current_ayah()

        else:

            scores = self.stats["scores"]

            avg = sum(scores) / len(scores) if scores else 0

            await self.send_json({

                "type": "sourate_complete",

                "message": f"مبروك! أتممت سورة {get_nom_ar(self.sourate)} 🎉",

                "score": round(avg, 1),

            })
        
    async def _send_current_ayah(self):

        ayat = get_ayat_warsh(self.sourate)

        idx = min(self.ayah_num - 1, len(ayat) - 1)

        ayah_texte = ayat[idx] if ayat else ""

        mots_gris = [
            {
                "mot_correct": m,
                "mot_dit": "",
                "couleur": "gris",
                "emoji": "⏳"
            }
            for m in ayah_texte.split()
        ]

        toutes_ayat = []

        for i, ayah in enumerate(ayat):

            toutes_ayat.append({
                "numero": i + 1,
                "texte": ayah,
                "active": (i == idx)
            })

        await self.send_json({

            "type": "page_complete",

            "page": get_page(self.sourate, self.ayah_num),

            "message": "ابدأ التلاوة 🎤",

            "sourate": self.sourate,

            "nom_ar": get_nom_ar(self.sourate),

            "toutes_ayat": toutes_ayat,

            "ayah": {
                "numero": self.ayah_num,
                "texte": ayah_texte,
                "total_ayat": len(ayat),
            },

            "mots_analyses": mots_gris,
        })

    async def _set_sourate(self, nom: str):
        nom = normaliser_nom(nom)
 
        self.sourate     = nom
        self.ayah_num    = 1
        self.trans_total = ""
        self.audio_buf   = b""
        self.vad.reset()
 
        await self._send_current_ayah()
 
    async def _set_ayah(self, numero: int):
        self.ayah_num    = numero
        self.trans_total = ""
        self.audio_buf   = b""
        self.vad.reset()
        await self._send_current_ayah()
 
    async def _transcribe(self, audio_bytes: bytes) -> str:
        def run():
            if not self._whisper_model:
                return ""
 
            wav = self._to_wav(audio_bytes)
 
            with tempfile.NamedTemporaryFile(
                delete=False, suffix=".wav"
            ) as f:
                f.write(wav)
                path = f.name
 
            try:
                if self._whisper_type == "faster":
                    segs, _ = self._whisper_model.transcribe(
                        path,
                        language="ar",
                        initial_prompt="بسم الله الرحمن الرحيم",
                        beam_size=3,
                        vad_filter=True,
                    )
                    return " ".join(s.text for s in segs).strip()
 
                res = self._whisper_model.transcribe(
                    path,
                    language="ar",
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
        text = re.sub(r'أعوذ\s+بالله.*', '', text)
        text = re.sub(r'اعوذ\s+بالله.*', '', text)
        return text.strip()
 
    async def send_json(self, data: dict):
        await self.send(
            text_data=json.dumps(data, ensure_ascii=False)
        )

    @database_sync_to_async
    def _save_progress(self):

        try:

            RecitationProgress.objects.update_or_create(

                user=self.user,

                sourate=self.sourate,

                defaults={

                    "ayah_num": self.ayah_num,

                    "score": (
                        sum(self.stats["scores"]) / len(self.stats["scores"])
                        if self.stats["scores"] else 0
                    )

                }

            )

        except Exception as e:

            print("Erreur save progress:", e)    
    
 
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
                await self.send_json({
                    "type":   "reset_ok",
                    "compte": 0,
                })
 
            elif cmd == "ping":
                await self.send_json({"type": "pong"})
 
        except Exception as e:
            print(f"[Tasbih] Erreur: {e}")
 
    async def send_json(self, data: dict):
        await self.send(
            text_data=json.dumps(data, ensure_ascii=False)
        )


# ══════════════════════════════════════════════════════
# 📖 KhatmaConsumer — ختمة القرآن الكريم
# ══════════════════════════════════════════════════════

class KhatmaConsumer(AsyncWebsocketConsumer):
    """
    الطالب يتلو القرآن بمفرده.
    النظام يتابع:
    - الآية الحالية
    - الحزب الحالي
    - الختمة الحالية
    - عدد الختمات المنجزة
    عند إكمال الختمة → يُرسَل إشعار للمعلم والوالد.
    """

    async def connect(self):
        self.user = self.scope.get("user")

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        # تحميل بيانات الختمة من قاعدة البيانات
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
            seuil_silence  = 0.008,
            silence_max_ms = 600,
            min_audio_ms   = 200,
        )

        self.whisper_task = asyncio.create_task(
            self._load_whisper()
        )
        await self.accept()

        # إرسال الحالة الحالية
        await self._envoyer_etat()

    async def _load_whisper(self):
        self._whisper_type, self._whisper_model = \
            await _WhisperSingleton.get()

    async def disconnect(self, close_code):
        # حفظ التقدم عند الخروج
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
                self.audio_buf += audio
                audio_ready, _ = self.vad.ajouter(audio)
                if audio_ready:
                    await self._pipeline(audio_ready)

            elif cmd == "fin_chunk":
                reste = self.vad.forcer_traitement()
                if reste:
                    await self._pipeline(reste)
                elif self.audio_buf:
                    await self._pipeline(self.audio_buf)
                    self.audio_buf = b""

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

        # تحويل الصوت إلى نص
        text = await self._transcribe(audio_bytes)
        text = self._clean(text)
        if not text.strip():
            return

        self.trans_total = (self.trans_total + " " + text).strip()

        # النص المرجعي (ورش)
        ayat = get_ayat_warsh(self.sourate)
        idx  = min(self.ayah_num - 1, len(ayat) - 1)
        ref  = ayat[idx] if ayat else ""

        # المقارنة
        result = comparer_temps_reel(self.trans_total, ref)

        await self.send_json({
            "type": "resultat_temps_reel",
            **result,
            "sourate":     self.sourate,
            "ayah_num":    self.ayah_num,
            "hizb_actuel": self.hizb_actuel,
            "nb_khatmat":  self.nb_khatmat,
            "reference":   ref,
            "total":       self.trans_total,
        })

        # الآية مكتملة → الانتقال للتالية
        if result.get("ayah_complete"):
            self.trans_total = ""
            self.audio_buf   = b""
            self.vad.reset()
            await self._prochaine_ayah(ayat)

    async def _prochaine_ayah(self, ayat: list):
        """الانتقال إلى الآية التالية مع تحديث الحزب."""

        # حساب رقم الحزب (كل سورة لها حزب تقريبي)
        self.hizb_actuel = await self._calculer_hizb()

        if self.ayah_num < len(ayat):
            # الآية التالية في نفس السورة
            self.ayah_num += 1
            await self._sauvegarder_progression()
            await self._envoyer_etat()

        else:
            # السورة منتهية → السورة التالية
            await self._prochaine_sourate()

    async def _prochaine_sourate(self):
        """الانتقال إلى السورة التالية."""
        sourates = list(SOURATES_WARSH.keys())
        idx_courant = sourates.index(self.sourate) \
            if self.sourate in sourates else 0

        if idx_courant < len(sourates) - 1:
            # سورة تالية
            self.sourate    = sourates[idx_courant + 1]
            self.ayah_num   = 1
            self.trans_total = ""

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
            # ✅ الختمة مكتملة !
            self.nb_khatmat += 1
            self.sourate    = "Al-Faatiha"
            self.ayah_num   = 1
            self.hizb_actuel = 1
            self.trans_total = ""

            await self._sauvegarder_khatma_complete()
            await self._notifier_enseignant_parent()

            await self.send_json({
                "type":       "khatma_complete",
                "message":    f"مبروك ! أتممت الختمة رقم {self.nb_khatmat} 🎉🌟",
                "nb_khatmat": self.nb_khatmat,
            })

    async def _envoyer_etat(self):
        """إرسال الحالة الحالية للختمة."""
        ayat       = get_ayat_warsh(self.sourate)
        idx        = min(self.ayah_num - 1, len(ayat) - 1)
        ayah_texte = ayat[idx] if ayat else ""

        mots_gris = [
            {"mot_correct": m, "mot_dit": "", "couleur": "gris"}
            for m in ayah_texte.split()
        ]

        await self.send_json({
            "type":        "etat_khatma",
            "sourate":     self.sourate,
            "nom_ar":      get_nom_ar(self.sourate),
            "ayah_num":    self.ayah_num,
            "total_ayat":  len(ayat),
            "ayah_texte":  ayah_texte,
            "hizb_actuel": self.hizb_actuel,
            "nb_khatmat":  self.nb_khatmat,
            "mots_analyses": mots_gris,
            # نسبة الإنجاز (114 سورة)
            "progression_pct": round(
                (list(SOURATES_WARSH.keys()).index(self.sourate)
                 if self.sourate in SOURATES_WARSH else 0)
                / 114 * 100, 1
            ),
        })

    async def _set_sourate(self, nom: str):
        """تغيير السورة يدوياً."""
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
        self.stats = {
            "scores": [],
            "corrects": 0,
            "errors": 0,
            "start": time.time(),
        }

    # ══════════════════════════════
    # قاعدة البيانات
    # ══════════════════════════════

    @database_sync_to_async
    def _charger_khatma(self) -> dict:
        """تحميل تقدم الطالب من قاعدة البيانات."""
        try:
            from apps.memorisation.models import KhattmaEleve, PlanMemorisation
            # الختمة الحالية
            khatma = KhattmaEleve.objects.filter(
                eleve=self.user, complete=False
            ).order_by('-date_debut').first()

            nb_khatmat = KhattmaEleve.objects.filter(
                eleve=self.user, complete=True
            ).count()

            # الحزب الحالي
            hizb = 1
            try:
                plan     = PlanMemorisation.objects.get(eleve=self.user)
                hizb     = plan.hizb_actuel
            except Exception:
                pass

            # السورة والآية الحاليتان
            sourate   = "Al-Faatiha"
            ayah_num  = 1

            if khatma:
                # يمكن تخزين السورة في حقل score_moyen كـ JSON
                pass  # نبدأ من الفاتحة إذا لم يُحفظ التقدم

            return {
                "sourate":    sourate,
                "ayah_num":   ayah_num,
                "hizb_actuel": hizb,
                "nb_khatmat":  nb_khatmat,
            }
        except Exception as e:
            print(f"[Khatma] Charger erreur: {e}")
            return {
                "sourate":    "Al-Faatiha",
                "ayah_num":   1,
                "hizb_actuel": 1,
                "nb_khatmat":  0,
            }

    @database_sync_to_async
    def _sauvegarder_progression(self):
        """حفظ التقدم الحالي."""
        try:
            from apps.memorisation.models import PlanMemorisation
            PlanMemorisation.objects.update_or_create(
                eleve=self.user,
                defaults={"hizb_actuel": self.hizb_actuel}
            )
        except Exception as e:
            print(f"[Khatma] Sauvegarde erreur: {e}")

    @database_sync_to_async
    def _sauvegarder_khatma_complete(self):
        """تسجيل ختمة مكتملة."""
        try:
            from apps.memorisation.models import KhattmaEleve, Badge, TypeBadge
            from django.utils import timezone

            # إغلاق الختمة الحالية
            KhattmaEleve.objects.filter(
                eleve=self.user, complete=False
            ).update(complete=True, date_fin=timezone.now().date())

            # إنشاء ختمة جديدة
            KhattmaEleve.objects.create(
                eleve=self.user,
                numero_khattma=self.nb_khatmat,
                complete=False,
            )

            # شارة الختمة
            Badge.objects.get_or_create(
                eleve=self.user,
                type_badge=TypeBadge.KHATMA,
                defaults={"description": f"أتم الختمة رقم {self.nb_khatmat}"}
            )
        except Exception as e:
            print(f"[Khatma] Khatma complete erreur: {e}")

    @database_sync_to_async
    def _notifier_enseignant_parent(self):
        """إرسال إشعار للمعلم والوالد."""
        try:
            from apps.notifications.models import Notification
            from apps.mahdara.models import MahdaraEleve
            from apps.users.models import LienParentEleve

            message = (
                f"🎉 أتم الطالب {self.user.nom_complet} "
                f"ختمة القرآن الكريم كاملة ! "
                f"(الختمة رقم {self.nb_khatmat})"
            )

            # إشعار المعلم
            me = MahdaraEleve.objects.filter(
                eleve=self.user
            ).select_related('enseignant').first()
            if me and me.enseignant:
                Notification.objects.create(
                    destinataire=me.enseignant,
                    titre="ختمة مكتملة 🎉",
                    message=message,
                    type_notification="KHATMA",
                )

            # إشعار الوالدين
            liens = LienParentEleve.objects.filter(
                eleve=self.user, actif=True
            ).select_related('parent')
            for lien in liens:
                Notification.objects.create(
                    destinataire=lien.parent,
                    titre="ختمة مكتملة 🎉",
                    message=message,
                    type_notification="KHATMA",
                )

        except Exception as e:
            print(f"[Khatma] Notification erreur: {e}")

    @database_sync_to_async
    def _calculer_hizb(self) -> int:
        """حساب رقم الحزب بناءً على السورة الحالية."""
        # تقريب بسيط: 60 حزب / 114 سورة
        sourates = list(SOURATES_WARSH.keys())
        idx = sourates.index(self.sourate) if self.sourate in sourates else 0
        return max(1, round(idx / 114 * 60))

    async def _transcribe(self, audio_bytes: bytes) -> str:
        def run():
            if not self._whisper_model:
                return ""
            wav = self._to_wav(audio_bytes)
            with tempfile.NamedTemporaryFile(
                    delete=False, suffix=".wav") as f:
                f.write(wav); path = f.name
            try:
                if self._whisper_type == "faster":
                    segs, _ = self._whisper_model.transcribe(
                        path, language="ar",
                        initial_prompt="بسم الله الرحمن الرحيم",
                        beam_size=3, vad_filter=True)
                    return " ".join(s.text for s in segs).strip()
                res = self._whisper_model.transcribe(
                    path, language="ar",
                    initial_prompt="بسم الله الرحمن الرحيم")
                return res.get("text", "").strip()
            except Exception as e:
                print(f"[Khatma Whisper] {e}")
                return ""
            finally:
                if os.path.exists(path): os.remove(path)

        return await asyncio.get_event_loop().run_in_executor(None, run)

    def _to_wav(self, audio_bytes: bytes) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2)
            wf.setframerate(16000); wf.writeframes(audio_bytes)
        return buf.getvalue()

    def _clean(self, text: str) -> str:
        import re
        text = re.sub(r'أعوذ\s+بالله.*', '', text)
        text = re.sub(r'اعوذ\s+بالله.*', '', text)
        return text.strip()

    async def send_json(self, data: dict):
        await self.send(
            text_data=json.dumps(data, ensure_ascii=False))        