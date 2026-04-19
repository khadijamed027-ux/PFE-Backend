"""
apps/recitation/services.py
Service IA — Whisper (local, gratuit) pour récitation coranique
"""
import os
import tempfile
import uuid
from django.conf import settings


class ServiceRecitationIA:
    """Service d'analyse de récitation vocale avec Whisper."""

    def __init__(self):
        self.model = None

    def _get_model(self):
        if self.model is None:
            try:
                import whisper
                print("[INFO] Chargement du modèle Whisper...")
                self.model = whisper.load_model("small")
                print("[INFO] Modèle Whisper chargé ✅")
            except Exception as e:
                print(f"[WARN] Whisper non disponible: {e}")
        return self.model

    def transcrire_audio(self, audio_bytes: bytes, langue: str = 'ar') -> dict:
        """Transcrire l'audio en texte avec Whisper local."""
        model = self._get_model()

        if not model:
            # Mode simulation si Whisper non disponible
            return {
                'transcription': 'بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ',
                'confidence':    0.85,
                'mots':          ['بسم', 'الله', 'الرحمن', 'الرحيم'],
                'mode':          'simulation'
            }

        try:
            # Sauvegarder audio temporairement
            with tempfile.NamedTemporaryFile(
                suffix='.webm', delete=False
            ) as f:
                f.write(audio_bytes)
                tmp_path = f.name

            # Transcrire avec Whisper
            result = model.transcribe(
                tmp_path,
                language='ar',
                task='transcribe'
            )
            os.unlink(tmp_path)

            transcription = result.get('text', '').strip()
            mots = transcription.split() if transcription else []

            return {
                'transcription': transcription,
                'confidence':    0.95,
                'mots':          mots,
                'mode':          'whisper'
            }
        except Exception as e:
            return {
                'transcription': '',
                'confidence':    0.0,
                'mots':          [],
                'erreur':        str(e),
                'mode':          'erreur'
            }

    def calculer_score(self, transcription: str, texte_reference: str) -> dict:
        """Comparer la transcription avec le texte coranique de référence."""
        if not transcription or not texte_reference:
            return {
                'score':         0.0,
                'mots_corrects': 0,
                'total_mots':    0,
                'fluidite':      0.0
            }

        mots_reference    = texte_reference.split()
        mots_transcription = transcription.split()
        total_mots    = len(mots_reference)
        mots_corrects = 0

        for mot_ref, mot_trans in zip(mots_reference, mots_transcription):
            if self._normaliser_mot(mot_ref) == self._normaliser_mot(mot_trans):
                mots_corrects += 1

        score    = (mots_corrects / total_mots * 100) if total_mots > 0 else 0
        fluidite = min(100, len(mots_transcription) / total_mots * 100) if total_mots > 0 else 0

        return {
            'score':         round(score, 2),
            'mots_corrects': mots_corrects,
            'total_mots':    total_mots,
            'fluidite':      round(fluidite, 2),
        }

    def _normaliser_mot(self, mot: str) -> str:
        """Normaliser un mot arabe (supprimer diacritiques)."""
        import re
        harakat = '\u064B\u064C\u064D\u064E\u064F\u0650\u0651\u0652'
        return re.sub(f'[{harakat}]', '', mot).strip()

    def uploader_audio_s3(self, audio_bytes: bytes, eleve_id: int) -> str:
        """Uploader l'audio sur AWS S3."""
        if not settings.AWS_ACCESS_KEY_ID:
            # Mode local — sauvegarder dans media/
            import os
            nom_fichier = f"recitations/{eleve_id}_{uuid.uuid4()}.webm"
            chemin = os.path.join(settings.MEDIA_ROOT, nom_fichier)
            os.makedirs(os.path.dirname(chemin), exist_ok=True)
            with open(chemin, 'wb') as f:
                f.write(audio_bytes)
            return f"{settings.MEDIA_URL}{nom_fichier}"
        try:
            import boto3
            s3 = boto3.client(
                's3',
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_S3_REGION_NAME,
            )
            nom_fichier = f"recitations/{eleve_id}/{uuid.uuid4()}.webm"
            s3.put_object(
                Bucket=settings.AWS_STORAGE_BUCKET_NAME,
                Key=nom_fichier,
                Body=audio_bytes,
                ContentType='audio/webm',
            )
            return f"https://{settings.AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com/{nom_fichier}"
        except Exception as e:
            print(f"[WARN] Upload S3 échoué: {e}")
            return ''