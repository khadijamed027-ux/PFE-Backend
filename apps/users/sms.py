# ══════════════════════════════════════════════════════
# apps/users/sms.py
# إرسال OTP عبر SMS — خدمة Chinguisoft
#
# آمن تماماً: إن فشل الإرسال أو كان معطّلاً، لا يتعطّل
# تسجيل الدخول — الرمز يبقى يُولَّد ويُحفظ كالمعتاد.
# ══════════════════════════════════════════════════════
import requests
from django.conf import settings


def envoyer_otp_sms(telephone, code, lang='ar'):
    """
    يرسل رمز OTP عبر SMS إلى الرقم المعطى.

    - telephone : رقم الهاتف (مع أو بدون +222)
    - code      : رمز التحقق (نفس الذي ولّده Django ويحفظه)
    - lang      : لغة الرسالة ('ar' أو 'fr')

    يُرجِع True عند النجاح، False عند الفشل.
    لا يرمي استثناءً أبداً — حتى لا يتعطّل تسجيل الدخول.
    """

    # تنظيف الرقم: إزالة +222 والمسافات
    tel = str(telephone).replace('+222', '').replace(' ', '').strip()

    # ✅ يُطبع دائماً في الـ terminal (مفيد للتطوير والتتبّع)
    print(f"[OTP] الرمز {code} للرقم {tel}")

    # ✅ إن كان SMS معطّلاً (وضع التطوير) → اطبع فقط ولا ترسل
    if not getattr(settings, 'CHINGUISOFT_ENABLED', False):
        print("[OTP] SMS معطّل (CHINGUISOFT_ENABLED=False) — طُبع فقط، لم يُرسَل.")
        return False

    # ✅ الإرسال الفعلي عبر Chinguisoft
    try:
        validation_key = settings.CHINGUISOFT_VALIDATION_KEY
        token          = settings.CHINGUISOFT_TOKEN

        url = f"https://chinguisoft.com/api/sms/validation/{validation_key}"
        headers = {
            "Validation-token": token,
            "Content-Type":     "application/json",
        }
        body = {
            "phone": tel,     # 8 أرقام، يبدأ بـ 2/3/4
            "lang":  lang,    # 'ar' أو 'fr'
            "code":  str(code),   # نرسل رمزنا (يُحافظ على منطق Django)
        }

        resp = requests.post(url, json=body, headers=headers, timeout=15)

        if resp.status_code == 200:
            data = resp.json()
            print(f"[OTP] تم إرسال SMS ✅ — الرصيد المتبقي: {data.get('balance', '؟')}")
            return True
        else:
            # خطأ من Chinguisoft (رصيد، مفتاح، رقم...) — نطبعه فقط
            print(f"[OTP] فشل إرسال SMS ❌ — كود {resp.status_code}: {resp.text}")
            return False

    except Exception as e:
        # أي خطأ (شبكة، مهلة...) → لا نُعطّل الدخول
        print(f"[OTP] خطأ في إرسال SMS ❌ — {e}")
        return False